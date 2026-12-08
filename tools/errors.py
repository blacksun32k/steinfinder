# Run a model over val images, match to ground truth, and draw a sheet of the worst images.
# green = ground truth, yellow = correct prediction, magenta = false positive, red = missed
# usage: python errors.py <weights> <images_dir> <out.jpg> [conf] [n]
import sys, os, glob
from PIL import Image, ImageDraw
from ultralytics import YOLO

w, img_dir, out = sys.argv[1:4]
conf = float(sys.argv[4]) if len(sys.argv) > 4 else 0.4
n = int(sys.argv[5]) if len(sys.argv) > 5 else 12
lab_dir = img_dir.replace('images', 'labels')
model = YOLO(w)
files = sorted(glob.glob(os.path.join(img_dir, '*.jpg')))

def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    I = ix * iy; U = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - I
    return I / U if U else 0

rows, TP, FP, FN = [], 0, 0, 0
for f in files:
    im = Image.open(f).convert('RGB'); W, H = im.size
    gt = []
    lf = os.path.join(lab_dir, os.path.basename(f)[:-4] + '.txt')
    for line in open(lf) if os.path.exists(lf) else []:
        p = line.split()
        if len(p) >= 5:
            x, y, bw, bh = map(float, p[1:5]); gt.append([(x-bw/2)*W, (y-bh/2)*H, (x+bw/2)*W, (y+bh/2)*H])
    r = model.predict(f, imgsz=512, conf=conf, verbose=False)[0]
    pr = [(list(map(float, b)), float(s)) for b, s in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist())]
    used, tp, fp = set(), [], []
    for b, s in sorted(pr, key=lambda t: -t[1]):
        j = max(range(len(gt)), key=lambda k: iou(b, gt[k]) if k not in used else -1, default=None)
        if j is not None and j not in used and iou(b, gt[j]) >= 0.4: used.add(j); tp.append((b, s))
        else: fp.append((b, s))
    fn = [g for k, g in enumerate(gt) if k not in used]
    TP += len(tp); FP += len(fp); FN += len(fn)
    rows.append((len(fp) + len(fn), f, gt, tp, fp, fn))

print(f'conf {conf}: TP {TP} FP {FP} FN {FN}  precision {TP/max(1,TP+FP):.2f} recall {TP/max(1,TP+FN):.2f}  images {len(files)}')
rows.sort(key=lambda r: -r[0])
T, cols = 480, 3
sel = rows[:n]
sheet = Image.new('RGB', (cols * T, ((len(sel) + cols - 1) // cols) * T), 'white')
for k, (_, f, gt, tp, fp, fn) in enumerate(sel):
    im = Image.open(f).convert('RGB'); d = ImageDraw.Draw(im)
    for g in gt: d.rectangle(g, outline=(0, 255, 0), width=2)
    for b, s in tp: d.rectangle(b, outline=(255, 220, 0), width=3); d.text((b[0]+3, b[1]+2), f'{s:.2f}', fill=(255, 220, 0))
    for b, s in fp: d.rectangle(b, outline=(255, 0, 255), width=3); d.text((b[0]+3, b[1]+2), f'FP {s:.2f}', fill=(255, 0, 255))
    for g in fn: d.rectangle(g, outline=(255, 0, 0), width=3)
    im.thumbnail((T, T)); sheet.paste(im, ((k % cols) * T, (k // cols) * T))
sheet.save(out, quality=90); print(out)
