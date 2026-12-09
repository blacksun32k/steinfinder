# Score a model on labelled real photos, the same way the web app searches a photo (realtest.analyse).
#   python tools/evaltest.py <model.onnx> <folder> [<folder> ...]
# A folder holds NN.jpg, labels/NN.txt (YOLO, class 0 = red 2x4) and optionally labels_review.json
# with "unclear" boxes [x, y, w, h] in pixels: detections on those count neither as hit nor as false alarm.
import sys, os, glob, json
model, folders = sys.argv[1], sys.argv[2:]
sys.argv = ['realtest', model, os.devnull]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('MIN', '0.2')
import realtest
from PIL import Image

def iou(a, b):
    ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])); iy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    I = ix * iy; return I / (a[2] * a[3] + b[2] * b[3] - I + 1e-9)

THRS = [0.3, 0.4, 0.5, 0.6]
# DUMP=<file.jpg> writes crops of every false / unclear detection at threshold DUMP_T (default 0.5) for review
DUMP, DUMP_T = os.environ.get('DUMP'), float(os.environ.get('DUMP_T', 0.5)); dump = []
for folder in folders:
    review = json.load(open(os.path.join(folder, 'labels_review.json'))) if os.path.exists(os.path.join(folder, 'labels_review.json')) else {}
    tot = {t: [0, 0, 0] for t in THRS}; npos = 0; missed = {t: [] for t in THRS}
    for p in sorted(glob.glob(os.path.join(folder, '[0-9][0-9].jpg'))):
        name = os.path.basename(p)[:2]
        im = Image.open(p).convert('RGB'); W, H = im.size
        gt = []
        lf = os.path.join(folder, 'labels', name + '.txt')
        for line in open(lf).read().split('\n') if os.path.exists(lf) else []:
            if line.strip():
                _, cx, cy, w, h = map(float, line.split()); gt.append([(cx - w / 2) * W, (cy - h / 2) * H, w * W, h * H])
        unc = review.get(name, {}).get('unclear', [])
        npos += len(gt)
        dets = sorted(([float(b['x']), float(b['y']), float(b['w']), float(b['h']), b['s']] for b in realtest.analyse(im)), key=lambda d: -d[4])
        for t in THRS:
            used = set(); tp = fp = un = 0
            for d in (d for d in dets if d[4] >= t):
                best, bi = 0, -1
                for i, g in enumerate(gt):
                    if i not in used and iou(d, g) > best: best, bi = iou(d, g), i
                if best >= 0.4: used.add(bi); tp += 1; kind = None
                elif any(iou(d, u) >= 0.3 for u in unc) or best >= 0.15: un += 1; kind = 'unklar'   # unclear stone, or a loose box on a real one
                else: fp += 1; kind = 'falsch'
                if kind and DUMP and t == DUMP_T: dump.append((kind, os.path.basename(folder)[-1] + '-' + name, d, im))
            tot[t][0] += tp; tot[t][1] += fp; tot[t][2] += un
            missed[t] += [f'{name}#{i}' for i in range(len(gt)) if i not in used]
    print(f'== {folder}  ({npos} rote 2x4)')
    for t in THRS:
        tp, fp, un = tot[t]
        print(f'  Schwelle {t:.1f}: {tp}/{npos} gefunden ({tp / max(1, npos):.0%}), {fp} falsch, {un} unklar | verpasst: {" ".join(missed[t])}')

if DUMP and dump:
    from PIL import ImageDraw
    tiles = []
    for kind, name, d, im in dump:
        m = max(d[2], d[3]) * 0.4
        c = im.crop((int(d[0] - m), int(d[1] - m), int(d[0] + d[2] + m), int(d[1] + d[3] + m))); c.thumbnail((200, 200))
        tl = Image.new('RGB', (210, 230), (30, 30, 30)); tl.paste(c, (5, 25)); g = ImageDraw.Draw(tl); sc = c.size[0] / (d[2] + 2 * m)
        g.rectangle((5 + m * sc, 25 + m * sc, 5 + (m + d[2]) * sc, 25 + (m + d[3]) * sc), outline=(255, 60, 60) if kind == 'falsch' else (255, 160, 0), width=2)
        g.text((6, 6), f'{name} {kind} {d[4]:.2f}', fill=(255, 255, 255)); tiles.append(tl)
    cols = 8; rows = (len(tiles) + cols - 1) // cols; sheet = Image.new('RGB', (cols * 210, rows * 230))
    for i, tl in enumerate(tiles): sheet.paste(tl, ((i % cols) * 210, (i // cols) * 230))
    sheet.save(DUMP, quality=88); print('crops ->', DUMP)
