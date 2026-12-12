# Checks a set model on held-out photos of a whole set, against what Brickognize named there (tools/bg_label.py).
# Truth: spots Brickognize named surely (>= 0.6) as a set part. The model looks at each photo as the app does (whole + 4
# corner tiles at 60 %). Per threshold: how many of the named parts it finds with the right part number, how many it marks
# as another part, and how many of its marks lie on a named part with another number (sure mistakes). Marks elsewhere cannot
# be judged (Brickognize only saw the spots the finder chose), so they are only counted.
#   python tools/eval_set_photos.py <bg_label json> <photo dir> <setcfg.json> <weights.pt> <photo>...
import json, os, sys
import numpy as np, torch, torchvision
from PIL import Image, ImageOps
from ultralytics import YOLO
sys.path.insert(0, os.path.dirname(__file__))
from make_set import LDraw


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1])); i = ix * iy
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i + 1e-9)


def predict(m, im):
    W, H = im.size; bs, ss, cs = [], [], []
    for vx, vy, vw, vh in [(0, 0, W, H)] + [(fx * W * 0.4, fy * H * 0.4, W * 0.6, H * 0.6) for fx in (0, 1) for fy in (0, 1)]:
        r = m.predict(im.crop((round(vx), round(vy), round(vx + vw), round(vy + vh))), imgsz=512, conf=0.05, verbose=False, max_det=600)[0]
        for (x1, y1, x2, y2), s, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist()):
            bs.append([x1 + vx, y1 + vy, x2 + vx, y2 + vy]); ss.append(s); cs.append(int(c))
    if not bs: return []
    keep = torchvision.ops.batched_nms(torch.tensor(bs), torch.tensor(ss), torch.tensor(cs), 0.5).tolist()
    return [(bs[k], ss[k], cs[k]) for k in keep]


def main():
    bgf, pdir, cfgf, wf, *photos = sys.argv[1:]
    data = json.load(open(bgf)); ld = LDraw(); cls = {c[0]: i for i, c in enumerate(json.load(open(cfgf))['classes'])}
    m = YOLO(wf); THR = (0.15, 0.25, 0.35, 0.5, 0.65); res = {t: [0, 0, 0, 0] for t in THR}; ngt = 0
    for name in photos:
        d = data[name]; im = ImageOps.exif_transpose(Image.open(os.path.join(pdir, name))).convert('RGB').resize((d['W'], d['H']), Image.LANCZOS)
        gt = []
        for c in d['cands']:
            bg = c.get('bg'); k = ld(bg['id']) if bg and bg['score'] >= 0.6 else None
            if k in cls: gt.append(([c['x'], c['y'], c['x'] + c['w'], c['y'] + c['h']], cls[k]))
        ngt += len(gt); pr = predict(m, im)
        for t in THR:
            p = [x for x in pr if x[1] >= t]; right = other = wrong = 0
            for g, gc in gt:
                hit = [x for x in p if iou(x[0], g) >= 0.4]
                if any(x[2] == gc for x in hit): right += 1
                elif hit: other += 1
            for b, s, c in p:
                if any(iou(b, g) >= 0.4 and c != gc for g, gc in gt) and not any(iou(b, g) >= 0.4 and c == gc for g, gc in gt): wrong += 1
            r = res[t]; r[0] += right; r[1] += other; r[2] += wrong; r[3] += len(p)
    print(f'{len(photos)} Fotos, {ngt} von Brickognize sicher benannte Set-Teile')
    for t in THR:
        r = res[t]; print(f'  ab {t:.2f}: richtig gefunden {r[0]} ({r[0] / max(1, ngt):.0%}), als anderes Teil markiert {r[1]}, falsche Marken auf benannten Teilen {r[2]}, Marken insgesamt {r[3]}')


if __name__ == '__main__':
    main()
