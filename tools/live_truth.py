# Are the names in the live view right? A simulated camera pan over one of Jan's 41375 photos, for which every spot has a Brickognize name.
#   python tools/live_truth.py make <pan.y4m>          writes the camera film
#   node tools/live_truth.cjs <playwright dir> <app dir> <index.html> <model json> <pan.y4m> <rec.json>    records 34 s of the live view
#   python tools/live_truth.py <rec.json>...           right, wrong and unknown labels per picture
import base64, io, json, math, re, sys
import numpy as np
from PIL import Image, ImageOps
src = open('app/index.html', encoding='utf-8').read(); blk = src[src.index('const SET41375'):]; blk = blk[:blk.index('\n] };')]
rows = [json.loads(l.strip().rstrip(',')) for l in blk.split('\n') if l.startswith('  [')]
im = ImageOps.exif_transpose(Image.open('work/s41375/PXL_20261211_055445481.jpg')).convert('L'); W, H, n = 1280, 720, 225
im = im.resize((2600, round(im.height * 2600 / im.width)), Image.LANCZOS); P = []
for i in range(n):
    u = 0.5 - 0.5 * math.cos(2 * math.pi * i / n); P.append((int(u * (im.width - W)), int((im.height - H) * (0.5 + 0.35 * math.sin(2 * math.pi * i / n)))))
F = np.stack([np.asarray(im.crop((x, y, x + W, y + H)).resize((160, 90), Image.BILINEAR), np.float32) for x, y in P])
ref = json.load(open('work/s41375/bg41375.json', encoding='utf-8'))['PXL_20261211_055445481.jpg']; R = [c for c in ref['cands'] if (c.get('bg') or {}).get('id') and c['bg']['score'] >= .5]; kr = ref['W'] / 2600
base = lambda s: re.sub(r'[a-z]$', '', re.sub(r'(pb|pr|px|ps|pat)\d+[a-z]?$', '', s.lower()))
def iou(a, b):
    ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])); iy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])); i = ix * iy; return i / (a[2] * a[3] + b[2] * b[3] - i + 1e-9)
if sys.argv[1] == 'make':
    col = ImageOps.exif_transpose(Image.open('work/s41375/PXL_20261211_055445481.jpg')).convert('RGB').resize(im.size, Image.LANCZOS)
    with open(sys.argv[2], 'wb') as out:
        out.write(f'YUV4MPEG2 W{W} H{H} F15:1 Ip A1:1 C420jpeg\n'.encode())
        for x, y in P:
            Y, Cb, Cr = [np.asarray(c) for c in col.crop((x, y, x + W, y + H)).convert('YCbCr').split()]
            out.write(b'FRAME\n' + Y.tobytes() + Cb[::2, ::2].tobytes() + Cr[::2, ::2].tobytes())
    sys.exit()
for f in sys.argv[1:]:
    rec = json.load(open(f)); ok = bad = unk = 0; seen = set(); err = []
    for r in rec[4:]:
        g = np.asarray(Image.open(io.BytesIO(base64.b64decode(r['pic'].split(',')[1]))).convert('L').resize((160, 90), Image.BILINEAR), np.float32)
        d = np.abs(F - g).mean((1, 2)); i = int(d.argmin()); err.append(d[i]); X, Y = P[i]
        for t in r['tr']:
            b = ((t['x'] + X) * kr, (t['y'] + Y) * kr, t['w'] * kr, t['h'] * kr); o = max(((iou(b, (c['x'], c['y'], c['w'], c['h'])), c) for c in R), key=lambda q: q[0])
            if o[0] < .3: unk += 1
            elif base(o[1]['bg']['id']) in [base(x) for x in rows[t['c']][0].split('/')]: ok += 1; seen.add((round(o[1]['x']), round(o[1]['y'])))
            else: bad += 1
    m = len(rec) - 4; print(f.split('/')[-1].ljust(28), f'{m} Bilder | je Bild richtig {ok/m:.2f}  falsch {bad/m:.2f}  ohne Vergleich {unk/m:.2f} | verschiedene richtige Stellen {len(seen)} | Bildzuordnung {np.mean(err):.1f}')
