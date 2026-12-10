# Unpacks a protocol from the app ("Protokoll teilen", steinfinder-protokoll-….txt) into a folder:
# one JPEG per photo / live / counting picture with the boxes drawn in, the Brickognize crops, report.html, and a text summary.
#   python tools/logview.py <protocol file> <out dir>
import sys, os, json, base64, io, collections, datetime
from PIL import Image, ImageDraw
src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
d = json.load(open(src, encoding='utf-8')); E = d['entries']
def img(u): return Image.open(io.BytesIO(base64.b64decode(u.split(',', 1)[1]))).convert('RGB')
def boxes(e, items, key):
    im = img(e['pic']); k = im.width / e['W']; dr = ImageDraw.Draw(im)
    for it in items:
        x, y, w, h = [v * k for v in it['box']]; bg = it.get('bg') or ''
        col = (60, 220, 60) if bg.startswith('ok') else (255, 200, 0) if not bg else (230, 60, 60)
        dr.rectangle((x, y, x + w, y + h), outline=col, width=2); dr.text((x + 2, y + 2), f"{it['c']} {it['s']:.2f} {bg}"[:40], fill=col)
    return im
print(json.dumps(d['head'], ensure_ascii=False))
print('Einträge:', dict(collections.Counter(e['type'] for e in E)))
html = ['<!doctype html><meta charset="utf-8"><title>Protokoll</title><style>body{font:14px sans-serif;background:#222;color:#eee}img{max-width:100%}.c{display:inline-block;width:210px;vertical-align:top;margin:4px}</style>']
for i, e in enumerate(E):
    t = datetime.datetime.fromisoformat(e['t'].replace('Z', '+00:00')).astimezone().strftime('%H:%M:%S') if e.get('t') else ''
    if e['type'] in ('foto', 'live-bild', 'zaehlen-bild'):
        items = e.get('cands') or e.get('tracks') or []
        f = f"{i:04d}_{e['type']}.jpg"; boxes(e, items, 'cands').save(os.path.join(out, f), quality=85)
        okn = sum(1 for it in items if (it.get('bg') or '').startswith('ok'))
        line = f"{t} {e['type']}: {len(items)} Rahmen, {okn} bestätigt" + (f", Treffer {e.get('hits')}, {e.get('note')}" if e['type'] == 'foto' else f", {e.get('fps')} Bilder/s")
        html.append(f'<h3>{line}</h3><img src="{f}">'); print(line)
    elif e['type'] == 'bg':
        if 'err' in e: html.append(f'<div class="c">{t} {e["ctx"]}: Fehler {e["err"]}</div>'); print(t, 'Brickognize-Fehler', e['ctx'], e['err']); continue
        f = f"{i:04d}_bg.jpg"; img(e['crop']).save(os.path.join(out, f), quality=85)
        it = e['items'][0] if e['items'] else ['-', '-', 0]; cl = e['colors'][0] if e['colors'] else ['-', 0]
        html.append(f'<div class="c"><img src="{f}"><br>{t} {e["ctx"]} Rand {e["mf"]}<br>{it[0]} {it[1]} {it[2]:.2f}<br>{cl[0]} {cl[1]:.2f}</div>')
    elif e['type'] == 'urteil':  # Jan's decision on the check card, with the picture he saw
        f = f"{i:04d}_urteil.jpg"; img(e['crop']).save(os.path.join(out, f), quality=85)
        word = 'Richtig' if e.get('ok') else 'Falsch'
        html.append(f'<div class="c"><img src="{f}"><br>{t} {e.get("ctx")}: <b>{word}</b> {e.get("part")}<br>Brickognize {e.get("bg")} {e.get("score")}</div>')
        print(t, 'Urteil:', word, e.get('part'), '| Brickognize', e.get('bg'), e.get('score'), '|', e.get('ctx'))
    else:
        html.append(f'<p>{t} {e["type"]}: {json.dumps({k: v for k, v in e.items() if k not in ("t", "type", "ua")}, ensure_ascii=False)}</p>')
        if e['type'] == 'zaehlen': print(t, 'Zählen:', e.get('res'), e.get('score'), 'Vermutung', e.get('guess'), 'Auslöser', e.get('trigger', 'automatisch' if e.get('auto') else '?'))
open(os.path.join(out, 'report.html'), 'w', encoding='utf-8').write('\n'.join(html))
