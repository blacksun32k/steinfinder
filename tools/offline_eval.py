# Quick comparison of detector weights on held-out photos, without asking Brickognize again: the verdicts already known for
# these photos (tools/appcands.cjs output) say where set parts are (confirmed) and where the old model was wrong (rejected).
#
#   python tools/offline_eval.py <photo dir> <cands.json,...> <weights.pt> [<weights.pt> ...]
#
# Per threshold: share of the confirmed parts found with the right class, rejected spots still proposed, boxes per photo.
# The confirmed parts were found by the old model, so this favours it; parts only a new model finds show up in appcands.cjs.
import json, sys
from pathlib import Path
from PIL import Image, ImageOps
import protokoll2train as P


def boxes_of(m, im):
    out = []
    for vx, vy, vw, vh in P.views(*im.size, True):
        r = m.predict(im.crop((round(vx), round(vy), round(vx + vw), round(vy + vh))), imgsz=512, conf=0.05, verbose=False)[0]
        for (x0, y0, x1, y1), s, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist()):
            out.append(([vx + x0, vy + y0, x1 - x0, y1 - y0], s, int(c)))
    # same part seen in the whole picture and in a tile: keep the stronger one
    out.sort(key=lambda o: -o[1]); keep = []
    for o in out:
        if not any(P.iou(o[0], k[0]) > 0.5 for k in keep): keep.append(o)
    return keep


def main():
    from ultralytics import YOLO
    d = Path(sys.argv[1]); C = [json.load(open(f, encoding='utf-8')) for f in sys.argv[2].split(',')]
    truth = {}
    for name in sorted(set().union(*C)):
        ok, rej = [], []
        for g in C:
            v = g.get(name)
            if not v: continue
            for c in v['cands']:
                b = [c['x'], c['y'], c['w'], c['h']]; bg = c.get('bg') or {}
                if bg.get('ok') and not any(bg['ci'] == k and P.iou(b, kb) > 0.5 for k, kb in ok): ok.append((bg['ci'], b))
                elif bg.get('why') == 'notset' and not any(P.iou(b, r) > 0.5 for r in rej): rej.append(b)
        truth[name] = (v['W'], v['H'], ok, rej)
    print(f"{len(truth)} Fotos, {sum(len(t[2]) for t in truth.values())} bestätigte Teile, {sum(len(t[3]) for t in truth.values())} abgelehnte Stellen")
    for w in sys.argv[3:]:
        m = YOLO(w); res = []
        for name, (W, H, ok, rej) in truth.items():
            im = ImageOps.exif_transpose(Image.open(d / name)).convert('RGB')
            if im.size != (W, H): im = im.resize((W, H))
            res.append((boxes_of(m, im), ok, rej))
        line = []
        for thr in (0.05, 0.1, 0.15, 0.25, 0.4):
            found = sum(1 for bs, ok, _ in res for c, b in ok if any(s >= thr and k == c and P.iou(b, pb) > 0.3 for pb, s, k in bs))
            anyc = sum(1 for bs, ok, _ in res for c, b in ok if any(s >= thr and P.iou(b, pb) > 0.3 for pb, s, k in bs))
            fp = sum(1 for bs, _, rej in res for r in rej if any(s >= thr and P.iou(r, pb) > 0.3 for pb, s, k in bs))
            nb = sum(1 for bs, _, _ in res for pb, s, k in bs if s >= thr) / len(res)
            line.append(f"ab {thr}: Teile {found}/{anyc} (richtige Klasse/irgendeine), abgelehnte Stellen {fp}, Rahmen je Foto {nb:.0f}")
        print(Path(w).parent.parent.name, '|', ' | '.join(line))


if __name__ == '__main__':
    main()
