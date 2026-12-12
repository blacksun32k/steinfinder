# Training pictures (YOLO format, classes of a set from tools/make_set.py) from photos labelled by tools/bg_label.py.
# Meant for photos of one whole set: every spot Brickognize names surely as a set part becomes a label; every other spot the
# finder marked (unsure, or named as a part not in the set, which in a pile of one set is mostly a Brickognize mistake) is
# painted over, so it teaches neither "part" nor "background". Parts the finder missed stay unlabelled (the weak spot).
# Each photo is written whole, as 4 corner tiles (60 %) and as 9 smaller tiles (44 %), so small parts are big enough.
#   python tools/bg2yolo.py <out dir> --bg <bg_label json> --photos <dir> --setcfg <setcfg.json> [--test <photo>...] [--min 0.6]
import argparse, json, os, random, sys
from pathlib import Path
from PIL import Image, ImageOps
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import protokoll2train as P
from make_set import LDraw


def views(W, H):
    v = [(0, 0, W, H)] + [(fx * W * 0.4, fy * H * 0.4, W * 0.6, H * 0.6) for fx in (0, 1) for fy in (0, 1)]
    tw, th = W * 0.44, H * 0.44
    return v + [(i * (W - tw) / 2, j * (H - th) / 2, tw, th) for i in range(3) for j in range(3)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--bg', required=True); ap.add_argument('--photos', required=True)
    ap.add_argument('--setcfg', required=True); ap.add_argument('--test', nargs='*', default=[]); ap.add_argument('--min', type=float, default=0.6)
    ap.add_argument('--val', nargs='*', default=[], help='photos for the validation split (default: hold out 20 percent of source photos)')
    a = ap.parse_args(); out = Path(a.out); ld = LDraw()
    cls = {c[0]: i for i, c in enumerate(json.load(open(a.setcfg))['classes'])}
    for s in ('train', 'val'):
        for k in ('images', 'labels'): (out / k / s).mkdir(parents=True, exist_ok=True)
    data = json.load(open(a.bg)); tot = {'pos': 0, 'paint': 0, 'img': 0}; per = {}
    test = set(a.test)
    validation = set(a.val)
    if (test | validation) - data.keys() or test & validation:
        ap.error("Test and validation photos must exist and be disjoint")
    available = sorted(data.keys() - test)
    if not validation and len(available) > 1:
        validation = set(random.Random(41375).sample(available, max(1, len(available) // 5)))
    if not set(available) - validation:
        ap.error("No photos left for training")
    # Refuse stale output from a previous split, including former test photos.
    for split in ('train', 'val'):
        for kind, suffix in (('images', '.jpg'), ('labels', '.txt')):
            for existing in (out / kind / split).glob('*' + suffix):
                name = existing.stem.rsplit('_', 1)[0] + '.jpg'
                if name not in available or (name in validation) != (split == 'val'):
                    ap.error(f"Existing split conflicts with {existing}. Choose a fresh output directory.")
    for name, d in data.items():
        if name in a.test: continue
        im = ImageOps.exif_transpose(Image.open(Path(a.photos) / name)).convert('RGB').resize((d['W'], d['H']), Image.LANCZOS)
        pos, unk = [], []
        for c in d['cands']:
            b = [c['x'], c['y'], c['w'], c['h']]; bg = c.get('bg')
            k = ld(bg['id']) if bg and bg['score'] >= a.min else None
            if k in cls: pos.append((cls[k], b)); per[k] = per.get(k, 0) + 1
            else: unk.append(b)
        tot['paint'] += P.paint_unknown(im, unk, [b for _, b in pos]); tot['pos'] += len(pos)
        W, H = im.size
        for j, (vx, vy, vw, vh) in enumerate(views(W, H)):
            split = 'val' if name in validation else 'train'
            lines = []
            for c, (x, y, w, h) in pos:
                x0, y0, x1, y1 = max(x, vx), max(y, vy), min(x + w, vx + vw), min(y + h, vy + vh)
                if x1 <= x0 or y1 <= y0 or (x1 - x0) * (y1 - y0) < 0.6 * w * h: continue
                lines.append(f"{c} {((x0 + x1) / 2 - vx) / vw:.6f} {((y0 + y1) / 2 - vy) / vh:.6f} {(x1 - x0) / vw:.6f} {(y1 - y0) / vh:.6f}")
            crop = im.crop((round(vx), round(vy), round(vx + vw), round(vy + vh)))
            if max(crop.size) > 1280: crop.thumbnail((1280, 1280))
            stem = f"{Path(name).stem}_{j:02d}"
            crop.save(out / 'images' / split / f'{stem}.jpg', quality=92)
            (out / 'labels' / split / f'{stem}.txt').write_text('\n'.join(lines) + ('\n' if lines else '')); tot['img'] += 1
    print(f"{len(data) - len(set(a.test) & set(data))} Fotos: {tot['pos']} Teile benannt ({len(per)} Teilearten), {tot['paint']} Stellen übermalt, {tot['img']} Bilder")


if __name__ == '__main__':
    main()
