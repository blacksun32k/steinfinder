# Like offline_eval.py, but on the live and counting frames of Jan's protocols that the training left out (the val share of
# tools/protokoll2train.py, split by 10-second blocks). Scores are put on the app scale first (s^gamma from the model file).
#
#   python tools/live_eval.py <protocol>... [--min <YYYYMMDDHHMM>...] -- <weights.pt>[:gamma] ...
# --min: the minutes given to protokoll2train.py as --valmin (held out on purpose)
import json, sys
import protokoll2train as P


def main():
    i = sys.argv.index('--'); protos, models = sys.argv[1:i], sys.argv[i + 1:]
    mins = protos[protos.index('--min') + 1:] if '--min' in protos else []
    protos = protos[:protos.index('--min')] if '--min' in protos else protos
    frames, seen = [], set()
    for f in protos:
        d = json.load(open(f, encoding='utf-8'))
        for e in d['entries'] if isinstance(d, dict) else d:
            if e.get('t') in seen or e['type'] not in ('live-bild', 'zaehlen-bild'): continue
            seen.add(e.get('t'))
            key = 'p' + ''.join(ch for ch in e['t'] if ch.isdigit())[:17]
            if key[1:13] not in mins and P.split_of(key[:13], 0.15) != 'val': continue
            boxes = [(t['box'], t.get('bg') or '') for t in e.get('tracks', [])]
            ok = [(P.cls_of(v.split(' ')[1]), b) for b, v in boxes if v.startswith('ok') and P.cls_of(v.split(' ')[1]) >= 0]
            rej = [b for b, v in boxes if v.startswith('notset')]
            if ok or rej: frames.append((P.decode(e['pic']), e['W'], ok, rej))
    print(f"{len(frames)} Bilder, {sum(len(f[2]) for f in frames)} bestätigte Teile, {sum(len(f[3]) for f in frames)} abgelehnte Stellen")
    from ultralytics import YOLO
    for spec in models:
        w, _, g = spec.partition(':'); g = float(g or 1); m = YOLO(w); res = []
        for im, W, ok, rej in frames:
            k = W / im.width; bs = []
            for vx, vy, vw, vh in P.views(*im.size, False):
                r = m.predict(im.crop((round(vx), round(vy), round(vx + vw), round(vy + vh))), imgsz=512, conf=0.02, verbose=False)[0]
                for (x0, y0, x1, y1), s, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist()):
                    bs.append(([(vx + x0) * k, (vy + y0) * k, (x1 - x0) * k, (y1 - y0) * k], s ** g, int(c)))
            res.append((bs, ok, rej))
        line = []
        for thr in (0.25, 0.35, 0.5, 0.65):
            found = sum(1 for bs, ok, _ in res for c, b in ok if any(s >= thr and k == c and P.iou(b, pb) > 0.3 for pb, s, k in bs))
            fp = sum(1 for bs, _, rej in res for r in rej if any(s >= thr and P.iou(r, pb) > 0.3 for pb, s, k in bs))
            nb = sum(1 for bs, _, _ in res for pb, s, k in bs if s >= thr) / len(res)
            line.append(f"ab {thr}: Teile {found}, abgelehnte Stellen {fp}, Rahmen je Bild {nb:.1f}")
        print(w.split('/')[-3], f'(gamma {g})', '|', ' | '.join(line))


if __name__ == '__main__':
    main()
