# Run a model on real photos exactly like the web app does (whole image + 4 overlapping tiles, same NMS)
# and draw the hits with their scores.
#   python tools/realtest.py <model.onnx> <out_dir> <photo> [<photo> ...]   (env THR=0.35, MIN=0.15)
import sys, os
import numpy as np, onnxruntime as ort
from PIL import Image, ImageDraw, ImageFont

onnx_path, out_dir, photos = sys.argv[1], sys.argv[2], sys.argv[3:]
THR, MIN, S = float(os.environ.get('THR', 0.35)), float(os.environ.get('MIN', 0.15)), int(os.environ.get('S', 512))
DEEP = os.environ.get('DEEP', '1') == '1'
sess = ort.InferenceSession(onnx_path, providers=['CPUExecutionProvider'])
os.makedirs(out_dir, exist_ok=True)

def detect(im, sx, sy, sw, sh):
    sc = min(S / sw, S / sh); nw, nh = round(sw * sc), round(sh * sc); px, py = (S - nw) >> 1, (S - nh) >> 1
    canvas = Image.new('RGB', (S, S), (0x72, 0x72, 0x72))
    canvas.paste(im.crop((round(sx), round(sy), round(sx + sw), round(sy + sh))).resize((nw, nh), Image.BILINEAR), (px, py))
    x = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / 255
    o = sess.run(None, {sess.get_inputs()[0].name: x})[0][0]  # [5, N]
    out = []
    for cx, cy, w, h, s in o.T[o[4] >= MIN]:
        out.append(dict(x=(cx - w / 2 - px) / sc + sx, y=(cy - h / 2 - py) / sc + sy, w=w / sc, h=h / sc, s=float(s)))
    return out

def overlap(a, b):
    ix = max(0, min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x'])); iy = max(0, min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y'])); I = ix * iy
    return max(I / (a['w'] * a['h'] + b['w'] * b['h'] - I), I / min(a['w'] * a['h'], b['w'] * b['h']) * 0.75)

def analyse(im):
    W, H = im.size; tw, th = W * 0.6, H * 0.6
    jobs = [(0, 0, W, H)] + ([(fx * (W - tw), fy * (H - th), tw, th) for fy in (0, 1) for fx in (0, 1)] if DEEP else [])
    allb = []
    for i, (x, y, w, h) in enumerate(jobs):
        bs = detect(im, x, y, w, h)
        if i: m = 3; bs = [b for b in bs if (x <= 0 or b['x'] > x + m) and (y <= 0 or b['y'] > y + m) and (x + w >= W - 1 or b['x'] + b['w'] < x + w - m) and (y + h >= H - 1 or b['y'] + b['h'] < y + h - m)]
        allb += bs
    keep = []
    for b in sorted(allb, key=lambda b: -b['s']):
        if not any(overlap(k, b) > 0.45 for k in keep): keep.append(b)
    return keep

try: font = ImageFont.truetype('DejaVuSans-Bold.ttf', 34)
except OSError: font = ImageFont.load_default()
crops = []
for p in photos:
    im = Image.open(p).convert('RGB'); k = min(1, 2048 / max(im.size))
    if k < 1: im = im.resize((round(im.width * k), round(im.height * k)), Image.BILINEAR)
    c = analyse(im); hits = [b for b in c if b['s'] >= THR]
    for n, b in enumerate(sorted([b for b in c if b['s'] >= 0.2], key=lambda b: -b['s']), 1):
        pad = 0.25 * max(b['w'], b['h']); cr = im.crop((b['x'] - pad, b['y'] - pad, b['x'] + b['w'] + pad, b['y'] + b['h'] + pad))
        cr.thumbnail((260, 260)); crops.append((os.path.basename(p)[:4], n, b['s'], cr))
    d = ImageDraw.Draw(im)
    for b in c:
        if b['s'] < THR and b['s'] >= 0.2: d.rectangle([b['x'], b['y'], b['x'] + b['w'], b['y'] + b['h']], outline=(0, 200, 255), width=3)
    for n, b in enumerate(sorted(hits, key=lambda b: -b['s']), 1):
        d.rectangle([b['x'], b['y'], b['x'] + b['w'], b['y'] + b['h']], outline=(255, 230, 0), width=7)
        d.text((b['x'] + 6, b['y'] + 4), f"{n}:{b['s']:.2f}", fill=(255, 230, 0), font=font, stroke_width=3, stroke_fill=(0, 0, 0))
    name = os.path.splitext(os.path.basename(p))[0]
    im.save(os.path.join(out_dir, name + '.jpg'), quality=88)
    print(name, 'hits', len(hits), 'scores', ' '.join(f"{b['s']:.2f}" for b in sorted(hits, key=lambda b: -b['s'])), '| below thr (>=0.2):', sum(1 for b in c if 0.2 <= b['s'] < THR))
if crops:  # one sheet with every candidate >= 0.2, to judge them up close
    T, cols = 270, 8; sheet = Image.new('RGB', (cols * T, -(-len(crops) // cols) * (T + 30)), 'white'); d = ImageDraw.Draw(sheet)
    try: f2 = ImageFont.truetype('DejaVuSans-Bold.ttf', 20)
    except OSError: f2 = ImageFont.load_default()
    for i, (ph, n, sc, cr) in enumerate(crops):
        x, y = (i % cols) * T, (i // cols) * (T + 30); sheet.paste(cr, (x + 5, y + 28))
        d.text((x + 5, y + 4), f'{ph} #{n} {sc:.2f}', fill=(0, 0, 0) if sc >= THR else (0, 120, 200), font=f2)
    sheet.save(os.path.join(out_dir, 'kandidaten.jpg'), quality=90)
