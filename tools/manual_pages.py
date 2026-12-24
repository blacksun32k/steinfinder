# Reads which parts each page of a LEGO manual (PDF) needs: "2x" labels in the light blue boxes, the picture above each label is
# matched with the parts list at the back of a manual, whose element numbers BrickLink translates into part and colour.
#   python tools/manual_pages.py <pcc.txt> <out.json> <manual with parts list.pdf> <page,page> <manual.pdf>...
# pcc.txt: part;colour name;quantity;element[ or element...]
import collections, json, re, sys
import cv2, numpy as np, pymupdf
Z = 5  # pixels per point
SCALE = 1.32  # the pictures in the boxes are this much bigger than those in the parts list


def page_items(page, boxes_only):
    pm = page.get_pixmap(matrix=pymupdf.Matrix(Z, Z)); im = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width, pm.n)[:, :, :3].copy()
    words = page.get_text('words'); nx = [w for w in words if re.fullmatch(r'\d+x', w[4])]
    areas = [pymupdf.Rect(0, 0, page.rect.width, page.rect.height)]
    if boxes_only:
        areas = []
        for q in page.get_drawings():
            f, r = q['fill'], q['rect']
            if f and abs(f[0] - .697) < .02 and abs(f[1] - .843) < .02 and abs(f[2] - .954) < .02 and r.width > 25 and r.height > 15 and not any(abs(r.x0 - a.x0) < 3 and abs(r.y0 - a.y0) < 3 for a in areas): areas.append(r)
    out = []
    for a in areas:
        L = [w for w in nx if a.x0 <= (w[0] + w[2]) / 2 <= a.x1 and a.y0 <= (w[1] + w[3]) / 2 <= a.y1]
        if not L: continue
        x0, y0, x1, y1 = [int(v * Z) for v in (a.x0 + 1.5, a.y0 + 1.5, a.x1 - 1.5, a.y1 - 1.5)]; c = im[max(0, y0):y1, max(0, x0):x1].copy(); x0 = max(0, x0); y0 = max(0, y0)
        bg = np.array([int(v) for v in collections.Counter(map(tuple, c[::7, ::7].reshape(-1, 3))).most_common(1)[0][0]])
        for w in words: cv2.rectangle(c, (int(w[0] * Z) - x0 - 1, int(w[1] * Z) - y0 + 4), (int(w[2] * Z) - x0 + 1, int(w[3] * Z) - y0 - 4), bg.tolist(), -1)
        m = (np.abs(c.astype(int) - bg).max(2) > 12).astype(np.uint8); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8); own = collections.defaultdict(list)
        for i in range(1, n):
            bx, by, bw, bh, ar = st[i]
            if ar < 60 or bw > 0.9 * c.shape[1] and bh < 12: continue
            cand = [(max(0, w[1] * Z - y0 - by - bh) + abs(w[0] * Z - x0 - bx), k) for k, w in enumerate(L) if w[1] * Z - y0 > by + bh * .5 and abs(w[0] * Z - x0 - bx) < 14 * Z and w[1] * Z - y0 - by - bh < 12 * Z]
            if cand: own[min(cand)[1]].append(i)
        for k, w in enumerate(L):
            if not own[k]: out.append({'n': int(w[4][:-1]), 'at': (w[0], w[1]), 'img': None}); continue
            main = max(own[k], key=lambda i: st[i][4]); mm = (lab == main).astype(np.uint8); bx, by, bw, bh = st[main][:4]
            out.append({'n': int(w[4][:-1]), 'at': (w[0], w[1]), 'img': c[by:by + bh, bx:bx + bw], 'm': mm[by:by + bh, bx:bx + bw], 'w': bw / Z, 'h': bh / Z})
    return out, words


def norm(it, N=72):
    s = N / max(it['w'], it['h']) / Z; im = it['img'].astype(np.float32); m = it['m'].astype(np.float32)[..., None]; im = im * m + 128 * (1 - m)
    w, h = max(1, round(im.shape[1] * s)), max(1, round(im.shape[0] * s)); q = np.full((N, N, 3), 128, np.float32); q[(N - h) // 2:(N - h) // 2 + h, (N - w) // 2:(N - w) // 2 + w] = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(q, (0, 0), 1)


def main():
    pcc, out, inv, pages, *books = sys.argv[1:]
    el = {}
    for l in open(pcc, encoding='utf-8'):
        p, c, q, e = l.rstrip('\n').split(';')
        for x in e.split(' or '): el[x] = (p, c, int(q))
    ref = []
    d = pymupdf.open(inv)
    for pg in map(int, pages.split(',')):
        its, words = page_items(d[pg - 1], False); ids = [w for w in words if re.fullmatch(r'\d{6,8}', w[4])]
        for it in its:
            i = min(ids, key=lambda w: abs(w[0] - it['at'][0]) + abs(w[1] - it['at'][1] - 7)); it['el'] = i[4]; it['part'] = el.get(i[4])
            if it['part'] is None: print('Element ohne BrickLink-Teil:', i[4], it['n'])
            elif it['part'][2] != it['n']: print('Menge weicht ab:', i[4], it['part'], it['n'])
            if it['img'] is None: print('kein Bild:', i[4])
            else: ref.append(it)
    print(len(ref), 'Listenbilder, Teile zusammen', sum(r['n'] for r in ref)); R = np.stack([norm(r) for r in ref]); res = []
    for b in books:
        d = pymupdf.open(b)
        for i in range(len(d)):
            if b == inv and str(i + 1) in pages.split(','): continue
            for it in page_items(d[i], True)[0]:
                r = {'book': b.replace('\\', '/').split('/')[-1][:-4], 'page': i + 1, 'n': it['n'], 'at': [round(v) for v in it['at']]}
                if it['img'] is not None:
                    e = np.abs(R - norm(it)).mean((1, 2, 3)) + 40 * np.abs(np.log(np.array([max(it['w'], it['h']) / max(x['w'], x['h']) for x in ref]) / SCALE)); o = e.argsort()[:3]
                    r.update(cand=[[ref[k]['el'], list(ref[k]['part'][:2]), round(float(e[k]), 1), round(it['w'] / ref[k]['w'], 2)] for k in o], w=round(it['w'], 1), h=round(it['h'], 1))
                res.append(r)
    json.dump(res, open(out, 'w', encoding='utf-8'), indent=0, ensure_ascii=False); print(len(res), 'Kästchen-Einträge,', sum('cand' not in r for r in res), 'ohne Bild')


if __name__ == '__main__': main()
