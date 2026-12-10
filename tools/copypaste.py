# Real part photos pasted onto Jan's real pile pictures ("copy-paste", see docs/STUFE2.md, Recherche).
#
# Part photos: TU Gdańsk classification set (one part per photo, in front of a white or grey sheet, CC BY 4.0), 16 of the
# 28 set shapes. The part is cut out against the sheet colour; cut-outs that look wrong (too small, too large, touching the
# frame all round) are skipped. Backgrounds: the labelled pictures of tools/protokoll2train.py (Brickognize-confirmed parts
# stay labelled, unchecked candidates are painted over), so the model sees real piles, real light and real camera noise.
#
#   python tools/copypaste.py <out dir> --per 4 --proto ... --cands ... --photos ... --skip <held-out photo names>
#   python tools/copypaste.py <out dir> --sheet sheet.jpg      (only draws the cut-outs, to check them)
import argparse, glob, json, math, random
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
import protokoll2train as P

TU = Path('F:/Claude Ki/Steinefinder/Bilder TU/05 - dataset/photos')
# longest side of the part seen from above, in studs (8 mm); the scale of a pasted part is set from it
STUDS = {'3031': 4, '3020': 4, '3710': 4, '43719': 4, '93606': 4, '93273': 4, '15068': 2, '17485': 2, '99206': 2,
         '22885': 2, '15461': 3, '62462': 2, '11477': 2, '61409': 2, '3023': 2, '99780': 2}
# further set shapes, only to read the scale off parts Brickognize confirmed in a picture
SIZE = {**STUDS, '28802': 4, '66955': 4, '37352': 2, '32064': 2, '6564': 3, '26599': 4, '23448': 4}


def cutout(path):
    """RGBA cut-out of the part, or None"""
    im = cv2.imread(str(path))
    if im is None or min(im.shape[:2]) < 60: return None
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
    h, w = im.shape[:2]; b = max(2, min(h, w) // 40)
    border = np.concatenate([lab[:b].reshape(-1, 3), lab[-b:].reshape(-1, 3), lab[:, :b].reshape(-1, 3), lab[:, -b:].reshape(-1, 3)])
    d = np.linalg.norm(lab - np.median(border, axis=0), axis=2)
    d8 = np.clip(d * 3, 0, 255).astype(np.uint8)
    t, m = cv2.threshold(cv2.GaussianBlur(d8, (5, 5), 0), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if t < 25: return None  # part and sheet nearly the same colour (white part on white sheet)
    k = np.ones((5, 5), np.uint8)
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k, iterations=2)
    n, lb, stats, _ = cv2.connectedComponentsWithStats(m)
    if n < 2: return None
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA])); m = np.where(lb == i, 255, 0).astype(np.uint8)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); m = np.zeros_like(m); cv2.drawContours(m, cs, -1, 255, -1)  # fill holes
    frac = m.mean() / 255
    edge = np.concatenate([m[0], m[-1], m[:, 0], m[:, -1]]).mean() / 255
    if not 0.12 < frac < 0.9 or edge > 0.25: return None
    hull = cv2.contourArea(cv2.convexHull(max(cs, key=cv2.contourArea)))
    if m.sum() / 255 < 0.5 * hull: return None  # a ragged piece: light part, only partly cut out
    x, y, bw, bh = cv2.boundingRect(m)
    rgba = np.dstack([cv2.cvtColor(im, cv2.COLOR_BGR2RGB), m])[y:y + bh, x:x + bw]
    return Image.fromarray(rgba, 'RGBA')


def load_parts(per_class=60, seed=0):
    rnd = random.Random(seed); parts = {}
    for pn in STUDS:
        c = P.cls_of(pn); fs = sorted(glob.glob(str(TU / pn / '*'))); rnd.shuffle(fs); got = []
        for f in fs:
            co = cutout(f)
            if co is not None: got.append(co)
            if len(got) >= per_class: break
        parts[c] = (pn, got)
    return parts


def paste(bg, parts, pos, rnd, pps, n, live=False):
    """paste n random parts onto bg (PIL RGB, changed in place); returns their labels"""
    W, H = bg.size; out = []; taken = [b for _, b in pos]
    arr = np.asarray(bg).astype(np.float32)
    for _ in range(n * 4):
        if len(out) >= n: break
        c = rnd.choice([c for c in parts if parts[c][1]]); pn, cos = parts[c]; co = rnd.choice(cos)
        co = co.rotate(rnd.uniform(0, 360), expand=True, resample=Image.BICUBIC)
        a = np.asarray(co)[:, :, 3]; ys, xs = np.nonzero(a > 128)
        if not len(xs): continue
        co = co.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        L = STUDS[pn] * 8 * pps * rnd.uniform(0.75, 1.1)  # pps: pixels per mm in this picture
        s = L / max(co.size); w, h = max(8, round(co.size[0] * s)), max(8, round(co.size[1] * s))
        if w >= W * 0.6 or h >= H * 0.6: continue
        co = co.resize((w, h), Image.LANCZOS)
        x, y = rnd.randint(0, W - w), rnd.randint(0, H - h); box = [x, y, w, h]
        if any(P.iou(box, t) > 0.05 or P.inside(box, t) or P.inside(t, box) for t in taken): continue
        if arr[y:y + h, x:x + w].std() < 12: continue  # a painted patch or an empty table: parts lie in the pile
        # light: pull the part's brightness a little towards the spot it lands on, soften the edge, add the photo's grain
        rgb = np.asarray(co.convert('RGB')).astype(np.float32); al = np.asarray(co)[:, :, 3].astype(np.float32) / 255
        al = cv2.GaussianBlur(al, (3, 3), 0)
        spot = arr[y:y + h, x:x + w]
        g = (spot.mean() + 1) / (rgb[al > 0.5].mean() + 1) if (al > 0.5).any() else 1
        rgb = rgb * (g ** rnd.uniform(0.15, 0.4)) * rnd.uniform(0.85, 1.1)
        if live or rnd.random() < 0.5: rgb = cv2.GaussianBlur(rgb, (0, 0), rnd.uniform(0.8, 2.2) if live else rnd.uniform(0.4, 1.2))
        rgb += np.random.default_rng(rnd.randint(0, 1 << 30)).normal(0, rnd.uniform(1, 5), rgb.shape)
        # a soft shadow below and to one side
        sh = np.zeros((h, w), np.float32); dx, dy = rnd.randint(-3, 3), rnd.randint(1, 5)
        sh[max(0, dy):h, max(0, dx):w - max(0, -dx)] = al[:h - max(0, dy), max(0, -dx):w - max(0, dx)] if dx >= 0 else al[:h - max(0, dy), :w + dx]
        sh = cv2.GaussianBlur(sh, (0, 0), 3) * rnd.uniform(0.2, 0.45)
        spot = spot * (1 - sh[..., None])
        arr[y:y + h, x:x + w] = spot * (1 - al[..., None]) + np.clip(rgb, 0, 255) * al[..., None]
        taken.append(box); out.append((c, box))
    bg.paste(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)))
    return out


def sheet(parts, path):
    tiles = []
    for c, (pn, cos) in parts.items():
        for co in cos[:8]:
            t = Image.new('RGB', (130, 130), (60, 90, 60)); co = co.copy(); co.thumbnail((120, 120)); t.paste(co, (5, 5), co); tiles.append(t)
    cols = 16; sh = Image.new('RGB', (cols * 130, math.ceil(len(tiles) / cols) * 130))
    for i, t in enumerate(tiles): sh.paste(t, (i % cols * 130, i // cols * 130))
    sh.save(path, quality=85)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--sheet', default='')
    ap.add_argument('--per', type=int, default=3, help='pictures made from each background')
    ap.add_argument('--proto', nargs='*', default=[]); ap.add_argument('--cands', nargs='*', default=[])
    ap.add_argument('--photos', nargs='*', default=[]); ap.add_argument('--skip', nargs='*', default=[])
    ap.add_argument('--val', type=float, default=0.15); ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--mine', default='', help='weights, see protokoll2train.py')
    ap.add_argument('--valmin', nargs='*', default=[], help='see protokoll2train.py')
    a = ap.parse_args()
    parts = load_parts(seed=a.seed)
    print('Ausschnitte je Teil:', ', '.join(f'{pn} {len(cos)}' for pn, cos in parts.values()))
    if a.sheet: sheet(parts, a.sheet); return
    out = Path(a.out); P.mkdirs(out); rnd = random.Random(a.seed); st = {'img': 0, 'lab': 0, 'photo': False}; per = {}
    for key, sk, im, pos, rej, _, photo in P.items(a.proto, a.cands, a.photos, a.skip, P.miner(a.mine) if a.mine else None, a.valmin):
        # scale: confirmed parts in the picture tell how big a stud is; else the rejected candidates (other parts of the
        # pile, typically 2 to 3 studs long); else a typical value for the picture size
        known = [max(b[2], b[3]) / (8 * SIZE[P.NAMES[c].split('_')[0]]) for c, b in pos if P.NAMES[c].split('_')[0] in SIZE]
        base = (float(np.median(known)) if known else float(np.median([max(b[2], b[3]) for b in rej])) / 20 if len(rej) >= 3
                else max(im.size) / 2048 * 6.5)
        for r in range(a.per):
            bg = im.copy(); pps = base * rnd.uniform(0.7, 1.3)
            new = paste(bg, parts, pos, rnd, pps, rnd.randint(3, 8), live=not photo)
            for c, _ in new: per[c] = per.get(c, 0) + 1
            st['photo'] = photo; P.save(out, P.split_of(sk, a.val), f'{key}_cp{r}', bg, pos + new, st)
    print(f"{st['img']} Bilder, {st['lab']} Rahmen; eingeklebt je Teil:", ', '.join(f"{P.NAMES[c].split('_')[1]} {n}" for c, n in sorted(per.items())))


if __name__ == '__main__':
    main()
