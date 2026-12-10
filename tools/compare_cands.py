# Compares two app runs on the same photos (tools/appcands.cjs output, e.g. old and new model):
# how many different set parts Brickognize confirmed per photo, how many candidates it had to check,
# and whether the new run still has a candidate where the old one found a part.
#
#   python tools/compare_cands.py <old cands.json> <new cands.json>
import json, sys


def parts(v):
    return {c['bg']['ci'] for c in v['cands'] if (c.get('bg') or {}).get('ok')}


def asked(v):
    return sum(1 for c in v['cands'] if c.get('bg') and c['bg'].get('why') != 'dup')


def iou(a, b):
    ix = max(0, min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x'])); iy = max(0, min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y']))
    i = ix * iy; return i / (a['w'] * a['h'] + b['w'] * b['h'] - i + 1e-9)


def main():
    A, B = (json.load(open(f, encoding='utf-8')) for f in sys.argv[1:3])
    names = sorted(set(A) & set(B))
    pa = pb = qa = qb = kept = lost_n = 0; gained, lost = [], []
    for n in names:
        a, b = parts(A[n]), parts(B[n]); pa += len(a); pb += len(b); qa += asked(A[n]); qb += asked(B[n])
        gained += [(n, c) for c in b - a]; lost += [(n, c) for c in a - b]
        for c in A[n]['cands']:  # spots where the old run found a part: does the new one have any candidate there?
            if (c.get('bg') or {}).get('ok'):
                if any(iou(c, d) > 0.3 for d in B[n]['cands']): kept += 1
                else: lost_n += 1
    print(f'{len(names)} Fotos')
    print(f'Set-Teile bestätigt (verschiedene je Foto): alt {pa}, neu {pb}')
    print(f'Brickognize-Anfragen: alt {qa}, neu {qb}')
    print(f'Fundstellen von alt, an denen neu einen Kandidaten hat: {kept} von {kept + lost_n}')
    print('nur neu:', gained)
    print('nur alt:', lost)


if __name__ == '__main__':
    main()
