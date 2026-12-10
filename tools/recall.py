# How many set parts does the app miss in real piles? Candidates as in the app (set model, >= 30 %, colour check) plus every
# "some part" box (teil detector) in a set colour; every candidate is named by Brickognize (cached, 1 request per second).
# A Brickognize answer that is on the set list in the right colour counts as a real set part. Then: which of them did the
# app's candidates contain, which only the teil detector?
#   python tools/recall.py <set.onnx> <teil.pt> <out dir> <photo>...
import sys, os, re, json, time, io, colorsys, types, hashlib
import requests
from PIL import Image, ImageDraw, ImageOps
from ultralytics import YOLO
E = types.SimpleNamespace()
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'evalshape.py'), encoding='utf-8').read().split(chr(10) + 'for folder in folders:')[0]
sys_argv = sys.argv; sys.argv = [sys.argv[0], sys.argv[1]]; exec(_src, E.__dict__); sys.argv = sys_argv
teil = YOLO(sys.argv[2]); out = sys.argv[3]; photos = sys.argv[4:]
os.makedirs(out, exist_ok=True)
CACHE = os.path.join(out, 'brickognize_cache.json')
cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
# set list as in app/index.html (part no, colour key)
PARTS = [('28324', 'black'), ('23448', 'trans'), ('3031', 'orange'), ('3020', 'black'), ('3710', 'orange'), ('43719', 'red'), ('6564/6565', 'red'),
         ('66955', 'red'), ('93606', 'red'), ('93273', 'orange'), ('15068', 'red'), ('26599', 'grey'), ('17485', 'red'), ('99206', 'red'), ('37352', 'red'),
         ('22885', 'tan'), ('28802', 'black'), ('76919', 'gold'), ('21459', 'gold'), ('15461', 'brown'), ('3829c01', 'red'), ('32952', 'black'),
         ('32064', 'red'), ('62462', 'black'), ('11477', 'black'), ('61409', 'black'), ('3023', 'brown'), ('99780', 'black')]
ALT = {'28802': ['2436b', '2436'], '32064': ['32064a', '32064b'], '3023': ['3023b'], '3829c01': ['3829']}
BL = {'black': ['Black'], 'red': ['Red'], 'orange': ['Bright Light Orange', 'Orange', 'Medium Orange'], 'grey': ['Light Bluish Gray', 'Light Gray'],
      'tan': ['Tan'], 'brown': ['Reddish Brown'], 'gold': ['Pearl Gold', 'Metallic Gold', 'Flat Dark Gold']}
def set_part(pid):
    b = re.sub(r'(pb|pr|px|ps|pat)\d+[a-z]?$', '', str(pid).lower())
    for i, (no, _) in enumerate(PARTS):
        for n in no.split('/'):
            ids = [x.lower() for x in [n] + ALT.get(n, [])]
            if b in ids or re.sub(r'[a-z]$', '', b) in ids: return i
    return -1
TEST = {'black': lambda h, s, v: v < 0.3 and s < 0.5, 'red': lambda h, s, v: (h < 13 or h > 338) and s > 0.5 and v > 0.3,
        'orange': lambda h, s, v: 28 <= h <= 55 and s > 0.4 and v > 0.5, 'grey': lambda h, s, v: s < 0.18 and 0.35 < v < 0.92,
        'tan': lambda h, s, v: 25 <= h <= 58 and 0.12 <= s <= 0.5 and v > 0.5,
        'brown': lambda h, s, v: (h < 40 or h > 345) and s > 0.3 and 0.1 < v < 0.55, 'gold': lambda h, s, v: 25 <= h <= 60 and s > 0.25 and v > 0.25}
def colours_in(im, b):
    cx, cy = b[0] + b[2] / 2, b[1] + b[3] / 2
    c = im.crop((int(cx - b[2] * 0.2), int(cy - b[3] * 0.2), int(cx + b[2] * 0.2) + 1, int(cy + b[3] * 0.2) + 1)).resize((12, 12))
    hsv = [colorsys.rgb_to_hsv(r / 255, g / 255, bl / 255) for r, g, bl in c.getdata()]
    return {k for k, t in TEST.items() if sum(t(h * 360, s, v) for h, s, v in hsv) > 0.3 * len(hsv)}
def iou(a, b):
    ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])); iy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    I = ix * iy; return I / (a[2] * a[3] + b[2] * b[3] - I + 1e-9)
def crop(im, b):
    m = max(b[2], b[3]) * 0.15
    c = im.crop((max(0, int(b[0] - m)), max(0, int(b[1] - m)), min(im.width, int(b[0] + b[2] + m)), min(im.height, int(b[1] + b[3] + m))))
    c.thumbnail((400, 400)); return c
last = [0.0]
def ask(c):
    buf = io.BytesIO(); c.save(buf, 'JPEG', quality=90); data = buf.getvalue(); key = hashlib.md5(data).hexdigest()
    if key in cache: return cache[key]
    for attempt in range(3):
        wait = 1.0 - (time.time() - last[0])
        if wait > 0: time.sleep(wait)
        last[0] = time.time()
        try:
            r = requests.post('https://api.brickognize.com/predict/parts/?top_k_items=3&predict_color=true&top_k_colors=2',
                              files={'query_image': ('teil.jpg', data, 'image/jpeg')}, timeout=30)
            if r.status_code == 200:
                j = r.json(); res = {'items': [[i['id'], i['name'], i['score']] for i in j.get('items', [])], 'colors': [[c_['name'], c_['score']] for c_ in j.get('colors', [])]}
                cache[key] = res; json.dump(cache, open(CACHE, 'w')); return res
            print('  HTTP', r.status_code); time.sleep(5 * (attempt + 1))
        except Exception as e: print('  Fehler', e); time.sleep(5 * (attempt + 1))
    return None
def verdict(res):
    if not res or not res['items'] or res['items'][0][2] < 0.5: return -1, ''
    ci = set_part(res['items'][0][0])
    if ci < 0: return -1, res['items'][0][0]
    want = BL.get(PARTS[ci][1])
    if want and not any(c[0] in want and c[1] >= 0.25 for c in res['colors'][:2]): return -1, res['items'][0][0] + ' Farbe'
    return ci, res['items'][0][0]
SET_COLS = {k for _, k in PARTS} - {'trans'}
report, sheet_items, n_ask = [], [], 0
for f in photos:
    im = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
    if max(im.size) > 1600: im.thumbnail((1600, 1600))
    sc = []  # set model, as the app: >= 30 %, colour check, at most 40 by score
    for b in E.analyse(im):
        if b[4] >= 0.3 and (PARTS[b[5]][1] == 'trans' or PARTS[b[5]][1] in colours_in(im, b)): sc.append(b)
    sc = sorted(sc, key=lambda b: -b[4])[:40]
    r = teil.predict(im, imgsz=1024, conf=0.25, verbose=False, max_det=800)[0]
    tc = []
    for x0, y0, x1, y1 in r.boxes.xyxy.tolist():
        b = [x0, y0, x1 - x0, y1 - y0]
        if b[2] < 12 or b[3] < 12 or any(iou(b, s) > 0.5 for s in sc): continue
        if colours_in(im, b) & SET_COLS: tc.append(b)
    tc = sorted(tc, key=lambda b: -b[2] * b[3])[:60]
    found = []
    for src, boxes in (('S', sc), ('T', tc)):
        for b in boxes:
            c = crop(im, b); res = ask(c); n_ask += 1
            ci, pid = verdict(res)
            if ci >= 0:
                if any(ci == g[0] and iou(b, g[1]) > 0.3 for g in found): continue
                found.append((ci, b, src, pid)); sheet_items.append((c, f'{src} {PARTS[ci][0]} {pid}', os.path.basename(f)))
    nS, nT = sum(g[2] == 'S' for g in found), sum(g[2] == 'T' for g in found)
    report.append((os.path.basename(f), len(sc), len(tc), nS, nT, [PARTS[g[0]][0] + g[2] for g in found]))
    print(os.path.basename(f), f'Kandidaten Set {len(sc)}, Teil {len(tc)} | echte Set-Teile: {nS} über Set-Modell, {nT} nur über Teil-Erkenner', [PARTS[g[0]][0] + '/' + g[2] for g in found], flush=True)
S, T = sum(r[3] for r in report), sum(r[4] for r in report)
print(f'Summe: {S + T} echte Set-Teile gefunden, davon {S} über das Set-Modell (heute in der App), {T} nur über den Teil-Erkenner; Anfragen {n_ask}')
json.dump(report, open(os.path.join(out, 'report.json'), 'w'), indent=1)
cols = 8; rows = max(1, (len(sheet_items) + cols - 1) // cols)
sh = Image.new('RGB', (cols * 170, rows * 200), (30, 30, 30)); d = ImageDraw.Draw(sh)
for i, (c, t, f) in enumerate(sheet_items):
    c = c.copy(); c.thumbnail((160, 160)); x, y = i % cols * 170, i // cols * 200
    sh.paste(c, (x + 5, y + 5)); d.text((x + 5, y + 168), t[:26], fill=(255, 220, 60)); d.text((x + 5, y + 183), f[-12:], fill=(200, 200, 200))
sh.save(os.path.join(out, 'gefunden.jpg'))
