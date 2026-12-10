# Does it help to ask Brickognize about the same candidate with several crops? Takes the app's own candidates (dumped with
# Playwright: W, H, boxes and the app's Brickognize verdict for its crop with 15 % margin) and asks again with other margins.
#   python tools/multicrop.py <app_cands.json> <out dir> <margin>... -- <photo>...
# Brickognize: 1 request per second, answers cached in <out dir>/brickognize_cache.json.
import sys, os, re, json, time, io, hashlib
import requests
from PIL import Image, ImageDraw, ImageOps
a = sys.argv[1:]; cut = a.index('--')
dump = json.load(open(a[0])); out = a[1]; margins = [float(m) for m in a[2:cut]]; photos = a[cut + 1:]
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
def crop(im, b, mf):
    m = max(b['w'], b['h']) * mf
    sx, sy = max(0, b['x'] - m), max(0, b['y'] - m); ex, ey = min(im.width, b['x'] + b['w'] + m), min(im.height, b['y'] + b['h'] + m)
    c = im.crop((int(sx), int(sy), int(round(ex)), int(round(ey)))); c.thumbnail((400, 400)); return c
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
rows, sheet = [], []
for f in photos:
    name = os.path.basename(f); d = dump[name]
    im = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
    k = min(1, 2048 / max(im.size)); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    if im.size != (d['W'], d['H']): print('  Größe weicht ab', im.size, d['W'], d['H'])
    for i, b in enumerate(d['cands']):
        if not b['bg']: continue  # the app did not ask Brickognize about it
        app = b['bg']['ci'] if b['bg']['ok'] else -1
        vs = []
        for mf in margins:
            c = crop(im, b, mf); ci, pid = verdict(ask(c)); vs.append((ci, pid))
            if ci >= 0: sheet.append((c, f'{mf:.2f} {PARTS[ci][0]}', name))
        rows.append({'photo': name, 'i': i, 'box': [round(b[k_]) for k_ in 'xywh'], 's': round(b['s'], 3), 'app': app, 'app_id': b['bg'].get('id') or b['bg'].get('why'),
                     'vars': [[mf, ci, pid] for mf, (ci, pid) in zip(margins, vs)]})
        r = rows[-1]
        if app >= 0 or any(ci >= 0 for ci, _ in vs):
            print(name[-14:], i, 'App:', PARTS[app][0] if app >= 0 else '-', '|', ' '.join(f'{mf}:{PARTS[ci][0] if ci >= 0 else "-"}({pid})' for mf, (ci, pid) in zip(margins, vs)), flush=True)
json.dump(rows, open(os.path.join(out, 'rows.json'), 'w'), indent=0)
def hits(sel):
    # one hit per candidate; same part on overlapping candidates of a photo counts once (like the app's 'dup' rule, roughly)
    got = {}
    for r in rows:
        ci = sel(r)
        if ci >= 0: got.setdefault((r['photo'], ci), []).append(r['box'])
    return got
appH = hits(lambda r: r['app'])
anyH = hits(lambda r: r['app'] if r['app'] >= 0 else next((ci for _, ci, _ in r['vars'] if ci >= 0), -1))
print(f'Kandidaten {len(rows)}, Anfragen zusätzlich {len(rows) * len(margins)}')
print('Set-Teile je Foto (Teil einmal je Foto): App', len(appH), '| mit allen Ausschnitten', len(anyH))
print('neu:', sorted(set(anyH) - set(appH)))
print('per Ausschnitt einzeln:', {mf: len(hits(lambda r, j=j: r['vars'][j][1])) for j, mf in enumerate(margins)})
cols = 8; n = len(sheet); rws = max(1, (n + cols - 1) // cols)
sh = Image.new('RGB', (cols * 170, rws * 200), (30, 30, 30)); dr = ImageDraw.Draw(sh)
for i, (c, t, f) in enumerate(sheet):
    c = c.copy(); c.thumbnail((160, 160)); x, y = i % cols * 170, i // cols * 200
    sh.paste(c, (x + 5, y + 5)); dr.text((x + 5, y + 168), t[:26], fill=(255, 220, 60)); dr.text((x + 5, y + 183), f[-12:], fill=(200, 200, 200))
sh.save(os.path.join(out, 'gefunden.jpg'))
