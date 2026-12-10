# Check the part classifier against Brickognize on real crops from Jan's piles.
#   python tools/evalcls.py dump <set.onnx> <teil.pt> <recall dir> <photo>...   -> <recall dir>/crops/*.jpg + crops.json (answers from the cache)
#   python tools/evalcls.py eval <cls.pt> <recall dir>...                         -> agreement with Brickognize, set part yes/no
import sys, os, io, re, json, hashlib
from PIL import Image, ImageOps
def norm(pid):  # '3023b' -> '3023', '32064a' -> '32064', '6541pb01' -> '6541'
    b = re.sub(r'(pb|pr|px|ps|pat)\d+[a-z]?$', '', str(pid).lower())
    return re.sub(r'(?<=\d)[a-z]$', '', b)
SET17 = {'3031', '3020', '3710', '43719', '93606', '93273', '15068', '17485', '99206', '22885', '15461', '32064', '62462', '11477', '61409', '3023', '99780'}
if __name__ == '__main__' and sys.argv[1] == 'dump':
    setm, teilm, out, photos = sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'recall.py'), encoding='utf-8').read().split('report, sheet_items, n_ask')[0]
    sys.argv = ['x', setm, teilm, out]
    G = {'__file__': os.path.join(os.path.dirname(os.path.abspath(__file__)), 'recall.py'), '__name__': 'recall'}; exec(src, G)
    os.makedirs(os.path.join(out, 'crops'), exist_ok=True); rows = {}
    for f in photos:
        im = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
        if max(im.size) > 1600: im.thumbnail((1600, 1600))
        boxes = [b[:4] for b in G['E'].analyse(im) if b[4] >= 0.3]
        r = G['teil'].predict(im, imgsz=1024, conf=0.25, verbose=False, max_det=800)[0]
        boxes += [[x0, y0, x1 - x0, y1 - y0] for x0, y0, x1, y1 in r.boxes.xyxy.tolist()]
        for b in boxes:
            if b[2] < 12 or b[3] < 12: continue
            c = G['crop'](im, b); buf = io.BytesIO(); c.save(buf, 'JPEG', quality=90); k = hashlib.md5(buf.getvalue()).hexdigest()
            res = G['cache'].get(k)
            if res is None or k in rows: continue
            open(os.path.join(out, 'crops', k + '.jpg'), 'wb').write(buf.getvalue())
            rows[k] = {'photo': os.path.basename(f), 'items': res['items'], 'colors': res['colors']}
    json.dump(rows, open(os.path.join(out, 'crops.json'), 'w'), indent=0); print('Ausschnitte mit Antwort:', len(rows))
if __name__ == '__main__' and sys.argv[1] == 'eval':
    from ultralytics import YOLO
    m = YOLO(sys.argv[2]); names = m.names; cls_norm = {i: norm(n) for i, n in names.items()}
    known = set(cls_norm.values())
    tot = agree1 = agree5 = 0; conf_rows = []
    for d in sys.argv[3:]:
        rows = json.load(open(os.path.join(d, 'crops.json')))
        for k, r in rows.items():
            if not r['items'] or r['items'][0][2] < 0.5: continue
            bg = norm(r['items'][0][0])
            p = m.predict(os.path.join(d, 'crops', k + '.jpg'), verbose=False)[0].probs
            top5 = [cls_norm[i] for i in p.top5]; pr = float(p.top1conf)
            if bg in known:
                tot += 1; agree1 += top5[0] == bg; agree5 += bg in top5
            conf_rows.append((bg in SET17, top5[0] in SET17, pr, bg, top5[0]))
    print(f'Brickognize sicher (>= 0,5) und Teil dem Prüfer bekannt: {tot}; Prüfer gleich auf Platz 1: {agree1} ({agree1 / max(1, tot):.0%}), unter den ersten 5: {agree5} ({agree5 / max(1, tot):.0%})')
    pos = sum(r[0] for r in conf_rows)
    print(f'Ausschnitte gesamt {len(conf_rows)}, davon laut Brickognize eines der 17 Set-Teile: {pos}')
    for t in (0.3, 0.5, 0.7, 0.9):
        tp = sum(1 for r in conf_rows if r[0] and r[1] and r[3] == r[4] and r[2] >= t)
        fp = sum(1 for r in conf_rows if r[1] and r[2] >= t and not (r[0] and r[3] == r[4]))
        print(f'  Prüfer sagt Set-Teil ab {t:.0%}: richtig {tp} von {pos}, falsch {fp}')
