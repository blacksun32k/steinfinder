# Turns the result of tools/manual_pages.py into the page data of a set in app/index.html and the picture list for extra colours.
#   python tools/pages_js.py <raw.json> <set_rows.js> <pics.json> <out dir> <title>...   (one title per manual, in the order of the file)
import collections, json, sys
from pathlib import Path
import make_set
raw, rows, pics, out, *titles = sys.argv[1:]
R = json.load(open(raw, encoding='utf-8')); P = [json.loads(l.strip().rstrip(',')) for l in open(rows, encoding='utf-8') if l.startswith('  [')]
ci = {n: i for i, p in enumerate(P) for n in p[0].split('/')}; books = list(dict.fromkeys(r['book'] for r in R)); js = []
for b, t in zip(books, titles, strict=True):
    pg = collections.defaultdict(collections.Counter)
    for r in R:
        if r['book'] == b and 'cand' in r: no, col = r['cand'][0][1]; c = ci[no]; pg[r['page']][(c, P[c][3].index(col))] += r['n']
    js.append(f"  {{ t: {json.dumps(t, ensure_ascii=False)}, p: {{ " + ', '.join(f"{k}: [{','.join(f'[{c},{q},{n}]' for (c, q), n in v.items())}]" for k, v in sorted(pg.items())) + ' } },')
    print(b, t, len(pg), 'Seiten', sum(sum(v.values()) for v in pg.values()), 'Teile')
Path(out, 'pages.js').write_text('\n'.join(js) + '\n', encoding='utf-8')
ld = {p['no']: p['ld'] for p in json.load(open(pics))}; ex = []
for p in P:
    no = p[0].split('/')[0]
    if no in ld:
        for q, col in enumerate(p[3]):
            if q and col in make_set.COLOURS: h = make_set.COLOURS[col]; ex.append({'no': f'{no}_{q}', 'ld': ld[no], 'hex': h[0], 'trans': h[1], 'metal': h[2]})
json.dump(ex, open(Path(out, 'pics_colours.json'), 'w')); print(len(ex), 'Bilder in weiteren Farben')
