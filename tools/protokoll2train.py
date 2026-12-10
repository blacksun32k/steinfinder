# Real training images from Jan's protocols and photo checks (YOLO format, classes of the set model).
#
# What Brickognize confirmed becomes a label, what it rejected stays in the picture as background (a "hard negative":
# the model fired there, but it is another part), and candidates without a clear verdict are painted over with a flat
# colour, so they teach neither "part" nor "no part". Set parts the model never proposed cannot be known and stay
# unlabelled; that is the weak spot of this data, so it is mixed with the rendered data rather than used alone.
#
#   python tools/protokoll2train.py <out dir> --proto <protocol file>... --cands <app cands json>... --photos <dir>...
#       [--val 0.15] [--skip <photo name>...]
#
# Protocol files: "Protokoll teilen" of the app (live and counting frames with the tracked boxes and their verdicts,
# photos with all candidates). Cands files: tools/appcands.cjs output (photo name -> candidates with Brickognize verdict).
import argparse, base64, hashlib, io, json, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def classes():
    m = json.load(open(ROOT / 'app' / 'model_71780.json', encoding='utf-8'))
    names = m['classes']
    return names, {n.split('_')[0]: i for i, n in enumerate(names)}


NAMES, IDX = classes()


def cls_of(pn):
    """class index of a set part number as the app writes it ('6564/6565', '28802'), or -1"""
    return IDX.get(str(pn).split('/')[0], -1)


def decode(d):
    return Image.open(io.BytesIO(base64.b64decode(d.split(',', 1)[1]))).convert('RGB')


def iou(a, b):
    ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])); iy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    i = ix * iy; return i / (a[2] * a[3] + b[2] * b[3] - i + 1e-9)


def inside(p, b):  # centre of p inside b
    cx, cy = p[0] + p[2] / 2, p[1] + p[3] / 2
    return b[0] <= cx <= b[0] + b[2] and b[1] <= cy <= b[1] + b[3]


def paint_unknown(im, unknown, keep):
    """flat median colour over candidates without verdict (not over confirmed or rejected boxes)"""
    a = np.asarray(im); med = tuple(int(v) for v in np.median(a.reshape(-1, 3), axis=0))
    g = ImageDraw.Draw(im); n = 0
    for u in unknown:
        if any(iou(u, k) > 0.3 or inside(k, u) or inside(u, k) for k in keep): continue
        m = 0.05 * max(u[2], u[3]); g.rectangle((u[0] - m, u[1] - m, u[0] + u[2] + m, u[1] + u[3] + m), fill=med); n += 1
    return n


def miner(weights, conf=0.3, amax=0.2):
    """the model's own guesses (conf >= 0.3, smaller than 20 % of the picture) on a picture, as the app tiles it: there may be a set part that nobody
    checked, so these spots are painted over too, unless a verdict covers them"""
    from ultralytics import YOLO
    m = YOLO(weights)

    def run(im, photo):
        out = []; A = im.size[0] * im.size[1]
        for vx, vy, vw, vh in views(*im.size, photo):
            r = m.predict(im.crop((round(vx), round(vy), round(vx + vw), round(vy + vh))), imgsz=512, conf=conf, verbose=False)[0]
            out += [[vx + x0, vy + y0, x1 - x0, y1 - y0] for x0, y0, x1, y1 in r.boxes.xyxy.tolist() if (x1 - x0) * (y1 - y0) < amax * A]
        return out
    return run


def too_patchy(im, before):
    """more than 40 % of the picture painted over: not worth learning from"""
    return (np.asarray(im) != before).any(axis=2).mean() > 0.4


def views(W, H, photo):
    """the picture as the app looks at it: whole, plus (photos) the 4 corner tiles at 60 % or (live) two squares"""
    v = [(0, 0, W, H)]
    if photo:
        tw, th = W * 0.6, H * 0.6
        v += [(fx * (W - tw), fy * (H - th), tw, th) for fx in (0, 1) for fy in (0, 1)]
    else:  # live view with WebGPU: two squares at the ends of the long side, as the app does
        s = min(W, H); v += [(0, 0, s, s), (W - s, H - s, s, s)]
    return v


def save(out, split, key, im, pos, stats):
    """write every view of one picture with the labels that lie at least 60 % inside it"""
    W, H = im.size
    for k, (vx, vy, vw, vh) in enumerate(views(W, H, stats['photo'])):
        lines = []
        for c, (x, y, w, h) in pos:
            x0, y0, x1, y1 = max(x, vx), max(y, vy), min(x + w, vx + vw), min(y + h, vy + vh)
            if x1 <= x0 or y1 <= y0 or (x1 - x0) * (y1 - y0) < 0.6 * w * h: continue
            lines.append(f"{c} {((x0 + x1) / 2 - vx) / vw:.6f} {((y0 + y1) / 2 - vy) / vh:.6f} {(x1 - x0) / vw:.6f} {(y1 - y0) / vh:.6f}")
        name = f"{key}_{k}"
        crop = im.crop((round(vx), round(vy), round(vx + vw), round(vy + vh)))
        if max(crop.size) > 1280: crop.thumbnail((1280, 1280))
        crop.save(out / 'images' / split / f"{name}.jpg", quality=92)
        (out / 'labels' / split / f"{name}.txt").write_text('\n'.join(lines) + ('\n' if lines else ''))
        stats['img'] += 1; stats['lab'] += len(lines)


def split_of(key, val):
    if key.startswith('val:'): return 'val'
    return 'val' if int(hashlib.md5(key.encode()).hexdigest(), 16) % 1000 < val * 1000 else 'train'


def items(proto=(), cands=(), photos=(), skip=(), mine=None, valmin=()):
    """every labelled picture: (key, split key, image, [(class, box)], [rejected boxes], number painted, photo?)"""
    # ---- protocols: live and counting frames, photos ----
    seen = set()
    for f in proto:
        d = json.load(open(f, encoding='utf-8'))
        for e in d['entries'] if isinstance(d, dict) else d:
            if e.get('t') in seen: continue
            seen.add(e.get('t'))
            if e['type'] in ('live-bild', 'zaehlen-bild'):
                boxes = [(t['box'], t.get('bg') or '') for t in e.get('tracks', [])]
            elif e['type'] == 'foto' and e.get('cands') and max(e.get('W', 0), e.get('H', 0)) > 1000:  # the demo picture (640 px) is left out
                boxes = [(c['box'], c.get('bg') or '') for c in e['cands']]
            else: continue
            if not any(v.startswith(('ok', 'notset')) for _, v in boxes): continue
            im = decode(e['pic']); k = im.width / e['W']
            sc = lambda b: [b[0] * k, b[1] * k, b[2] * k, b[3] * k]
            pos = [(cls_of(v.split(' ')[1]), sc(b)) for b, v in boxes if v.startswith('ok') and cls_of(v.split(' ')[1]) >= 0]
            rej = [sc(b) for b, v in boxes if v.startswith('notset')]
            unk = [sc(b) for b, v in boxes if not v.startswith(('ok', 'notset'))]
            if mine: unk += mine(im, e['type'] == 'foto')
            before = np.asarray(im).copy(); n = paint_unknown(im, unk, [p for _, p in pos] + rej)
            if too_patchy(im, before): continue
            key = 'p' + re.sub(r'\D', '', e['t'])[:17]
            # split by minute (neighbouring frames are nearly the same picture); minutes in valmin are always held out
            yield key, ('val:' if key[1:13] in valmin else '') + key[:13], im, pos, rej, n, e['type'] == 'foto'

    # ---- photo checks (tools/appcands.cjs) ----
    # camera photos only (PXL_… or renamed 01.jpg …), not the check pictures that earlier tests left in the same folders
    files = {p.name: p for d in photos for p in Path(d).glob('*.jpg') if re.fullmatch(r'(PXL_.*|\d+)\.jpg', p.name)}
    done = set(); C = [json.load(open(f, encoding='utf-8')) for f in cands]
    for cf in C:
        for name, v in cf.items():
            if name in skip or name in done or name not in files: continue
            done.add(name)
            im = ImageOps.exif_transpose(Image.open(files[name])).convert('RGB')
            if abs(v['W'] / im.width - 1) > 1e-3: im = im.resize((v['W'], v['H']))
            # verdicts of the same photo in other cands files (other margins or thresholds) count too
            cs = [c for g in C for c in (g.get(name) or {}).get('cands', []) if g[name]['W'] == v['W']]
            box = lambda c: [c['x'], c['y'], c['w'], c['h']]
            pos, rej, unk = [], [], []
            for c in cs:
                bg = c.get('bg') or {}
                if bg.get('ok') and 0 <= bg.get('ci', -1) < len(NAMES): pos.append((bg['ci'], box(c)))
                elif bg.get('why') == 'notset': rej.append(box(c))
                elif bg.get('why') != 'dup': unk.append(box(c))
            # the same part confirmed in several files: keep one box
            uniq = []
            for c, b in pos:
                if not any(c == c2 and iou(b, b2) > 0.5 for c2, b2 in uniq): uniq.append((c, b))
            pos = uniq
            unk = [u for u in unk if not any(iou(u, r) > 0.5 for r in rej)]
            if mine: unk += mine(im, True)
            before = np.asarray(im).copy(); n = paint_unknown(im, unk, [p for _, p in pos] + rej)
            if too_patchy(im, before): continue
            yield 'f' + Path(name).stem, name, im, pos, rej, n, True


def mkdirs(out):
    for s in ('train', 'val'):
        (out / 'images' / s).mkdir(parents=True, exist_ok=True); (out / 'labels' / s).mkdir(parents=True, exist_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--proto', nargs='*', default=[])
    ap.add_argument('--cands', nargs='*', default=[])
    ap.add_argument('--photos', nargs='*', default=[], help='folders with the photos named in the cands files')
    ap.add_argument('--skip', nargs='*', default=[], help='photo names kept out (held out for testing)')
    ap.add_argument('--val', type=float, default=0.15)
    ap.add_argument('--mine', default='', help='weights: paint over unchecked weak guesses of this model as well')
    ap.add_argument('--valmin', nargs='*', default=[], help='protocol minutes (UTC, YYYYMMDDHHMM) always held out, for tools/live_eval.py')
    a = ap.parse_args()
    out = Path(a.out); mkdirs(out)
    per = {}; neg = 0; painted = 0; st = {'img': 0, 'lab': 0, 'photo': False}
    for key, sk, im, pos, rej, npaint, photo in items(a.proto, a.cands, a.photos, a.skip, miner(a.mine) if a.mine else None, a.valmin):
        for c, _ in pos: per[c] = per.get(c, 0) + 1
        neg += len(rej); painted += npaint
        st['photo'] = photo; save(out, split_of(sk, a.val), key, im, pos, st)

    print(f"{st['img']} Bilder (mit Ausschnitten), {st['lab']} Rahmen; bestätigte Teile je Klasse:")
    print('  ', ', '.join(f"{NAMES[c].split('_')[1]} {n}" for c, n in sorted(per.items(), key=lambda x: -x[1])))
    print(f"   abgelehnte Kandidaten (bleiben Hintergrund): {neg}, übermalte ohne Urteil: {painted}")


if __name__ == '__main__':
    main()
