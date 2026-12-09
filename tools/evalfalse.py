# Set mode on real piles: how many set parts does a model claim (same tiling, class-agnostic NMS and thresholds as the app)?
# Most of Jan's piles hold few or no parts of the set, so fewer hits mostly means fewer false alarms. A contact sheet of the
# hits is written for checking by eye.
#   python tools/evalfalse.py <model.onnx> <sheet.jpg> <folder>...   (env MIN=0.65 floor, SCHEIBE=0.85 for class 1)
import sys, os, glob, collections
from PIL import Image, ImageDraw, ImageOps
import types
E = types.SimpleNamespace()   # reuse detect/analyse from evalshape.py (everything before its main loop)
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'evalshape.py'), encoding='utf-8').read().split(chr(10) + 'for folder in folders:')[0]
exec(_src, E.__dict__)
MIN, SCH = float(os.environ.get('MIN', 0.65)), float(os.environ.get('SCHEIBE', 0.85))
sheet_path, folders = sys.argv[2], sys.argv[3:]
# colour check as in the app (env COL=1): the middle 40 % of the box must match the colour of the part in the set list
KEYS = ['black', 'trans', 'orange', 'black', 'orange', 'red', 'red', 'red', 'red', 'orange', 'red', 'grey', 'red', 'red', 'red', 'tan',
        'black', 'gold', 'gold', 'brown', 'red', 'black', 'red', 'black', 'black', 'black', 'brown', 'black']
TEST = {'black': lambda h, s, v: v < 0.3 and s < 0.5, 'red': lambda h, s, v: (h < 16 or h > 340) and s > 0.45 and v > 0.22,
        'orange': lambda h, s, v: 28 <= h <= 55 and s > 0.4 and v > 0.5, 'grey': lambda h, s, v: s < 0.18 and 0.35 < v < 0.92,
        'tan': lambda h, s, v: 25 <= h <= 58 and 0.12 <= s <= 0.5 and v > 0.5, 'trans': lambda h, s, v: True,
        'brown': lambda h, s, v: (h < 40 or h > 345) and s > 0.3 and 0.1 < v < 0.55, 'gold': lambda h, s, v: 25 <= h <= 60 and s > 0.25 and v > 0.25}
import colorsys
def colour_ok(im, b):
    k = KEYS[b[5]] if b[5] < len(KEYS) else 'trans'
    if k == 'trans': return True
    cx, cy = b[0] + b[2] / 2, b[1] + b[3] / 2
    c = im.crop((int(cx - b[2] * 0.2), int(cy - b[3] * 0.2), int(cx + b[2] * 0.2) + 1, int(cy + b[3] * 0.2) + 1)).resize((12, 12))
    px = list(c.getdata()); ok = 0
    for r, g, bl in px:
        h, s_, v = colorsys.rgb_to_hsv(r / 255, g / 255, bl / 255)
        ok += TEST[k](h * 360, s_, v)
    return ok > 0.3 * len(px)
USE_COL = os.environ.get('COL') == '1'
files = sorted(f for d in folders for f in glob.glob(os.path.join(d, '*.jpg')))
per_cls, crops, total = collections.Counter(), [], 0
for f in files:
    im = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
    if max(im.size) > 1600: im.thumbnail((1600, 1600))
    hits = [b for b in E.analyse(im) if b[4] >= (SCH if b[5] == 1 else MIN) and (not USE_COL or colour_ok(im, b))]
    total += len(hits); per_cls.update(b[5] for b in hits)
    for b in hits:
        m = max(b[2], b[3]) * 0.3
        c = im.crop((int(b[0] - m), int(b[1] - m), int(b[0] + b[2] + m), int(b[1] + b[3] + m))); c.thumbnail((140, 140))
        crops.append((c, f'{b[5]} {int(b[4]*100)}'))
    print(os.path.basename(f), len(hits))
print('photos', len(files), 'hits', total, 'per photo', round(total / max(1, len(files)), 2))
print('per class', dict(sorted(per_cls.items())))
cols = 10; rows = (len(crops) + cols - 1) // cols
sheet = Image.new('RGB', (cols * 150, max(1, rows) * 160), (30, 30, 30)); d = ImageDraw.Draw(sheet)
for i, (c, t) in enumerate(crops):
    x, y = i % cols * 150, i // cols * 160; sheet.paste(c, (x + 5, y + 5)); d.text((x + 5, y + 146), t, fill=(255, 220, 60))
sheet.save(sheet_path)
