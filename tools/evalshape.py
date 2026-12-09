# Stufe 2 check on real photos: a multi-shape model + colour from pixels must find the labelled red 2x4.
#   python tools/evalshape.py <model.onnx> <folder> [...]   (env CLS=8 for 2x4, same tiling and NMS as the app)
# A detection counts as "red 2x4" when its class is CLS and the box centre is red (HSV test below).
import sys, os, glob, json
import numpy as np, onnxruntime as ort
from PIL import Image
model, folders = sys.argv[1], sys.argv[2:]
CLS, S = int(os.environ.get('CLS', 8)), 512
sess = ort.InferenceSession(model, providers=['CPUExecutionProvider'])

def detect(im, sx, sy, sw, sh, MIN=0.2):
    sc = min(S / sw, S / sh); nw, nh = round(sw * sc), round(sh * sc); px, py = (S - nw) >> 1, (S - nh) >> 1
    canvas = Image.new('RGB', (S, S), (0x72, 0x72, 0x72))
    canvas.paste(im.crop((round(sx), round(sy), round(sx + sw), round(sy + sh))).resize((nw, nh), Image.BILINEAR), (px, py))
    x = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / 255
    o = sess.run(None, {sess.get_inputs()[0].name: x})[0][0]   # [4 + nc, N]
    cls = o[4:].argmax(0); s = o[4:].max(0)
    out = []
    for k in np.where(s >= MIN)[0]:
        cx, cy, w, h = o[:4, k]
        out.append([(cx - w / 2 - px) / sc + sx, (cy - h / 2 - py) / sc + sy, w / sc, h / sc, float(s[k]), int(cls[k])])
    return out

def ov(a, b):
    ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])); iy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])); I = ix * iy
    return max(I / (a[2] * a[3] + b[2] * b[3] - I), I / min(a[2] * a[3], b[2] * b[3]) * 0.75)

def analyse(im):
    W, H = im.size; tw, th = W * 0.6, H * 0.6
    jobs = [(0, 0, W, H)] + [(fx * (W - tw), fy * (H - th), tw, th) for fy in (0, 1) for fx in (0, 1)]
    allb = []
    for i, (x, y, w, h) in enumerate(jobs):
        bs = detect(im, x, y, w, h)
        if i: m = 3; bs = [b for b in bs if (x <= 0 or b[0] > x + m) and (y <= 0 or b[1] > y + m) and (x + w >= W - 1 or b[0] + b[2] < x + w - m) and (y + h >= H - 1 or b[1] + b[3] < y + h - m)]
        allb += bs
    keep = []
    for b in sorted(allb, key=lambda b: -b[4]):
        if not any(ov(k, b) > 0.45 for k in keep): keep.append(b)   # class-agnostic NMS: one shape per stone
    return keep

def is_red(hsv, b):
    x0, y0 = int(b[0] + b[2] * 0.3), int(b[1] + b[3] * 0.3); x1, y1 = int(b[0] + b[2] * 0.7) + 1, int(b[1] + b[3] * 0.7) + 1
    p = hsv[max(0, y0):y1, max(0, x0):x1].reshape(-1, 3).astype(int)
    if len(p) == 0: return False
    red = ((p[:, 0] < 9) | (p[:, 0] > 240)) & (p[:, 1] > 120) & (p[:, 2] > 60)
    return red.mean() > 0.35

def iou(a, b):
    ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])); iy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])); I = ix * iy
    return I / (a[2] * a[3] + b[2] * b[3] - I + 1e-9)

THRS = [0.3, 0.4, 0.5]
for folder in folders:
    review = json.load(open(os.path.join(folder, 'labels_review.json'))) if os.path.exists(os.path.join(folder, 'labels_review.json')) else {}
    tot = {t: [0, 0, 0] for t in THRS}; npos = 0; wrongshape = {t: 0 for t in THRS}
    for p in sorted(glob.glob(os.path.join(folder, '[0-9][0-9].jpg'))):
        name = os.path.basename(p)[:2]; im = Image.open(p).convert('RGB'); W, H = im.size
        hsv = np.asarray(im.convert('HSV'))
        gt = []
        for line in open(os.path.join(folder, 'labels', name + '.txt')).read().split('\n'):
            if line.strip(): _, cx, cy, w, h = map(float, line.split()); gt.append([(cx - w / 2) * W, (cy - h / 2) * H, w * W, h * H])
        unc = review.get(name, {}).get('unclear', []); npos += len(gt)
        dets = analyse(im)
        for t in THRS:
            used = set(); tp = fp = un = 0
            for d in (d for d in dets if d[4] >= t and is_red(hsv, d)):
                best, bi = 0, -1
                for i, g in enumerate(gt):
                    if i not in used and iou(d, g) > best: best, bi = iou(d, g), i
                if d[5] != CLS:
                    if best >= 0.4: wrongshape[t] += 1          # real red 2x4, but called another shape
                    continue
                if best >= 0.4: used.add(bi); tp += 1
                elif any(iou(d, u) >= 0.3 for u in unc) or best >= 0.15: un += 1
                else: fp += 1
            tot[t][0] += tp; tot[t][1] += fp; tot[t][2] += un
    print(f'== {folder}  ({npos} rote 2x4)')
    for t in THRS:
        tp, fp, un = tot[t]
        print(f'  Schwelle {t:.1f}: {tp}/{npos} gefunden, {fp} falsch, {un} unklar, {wrongshape[t]}x roter 2x4 als andere Form erkannt')
