# Converts LDraw parts (https://library.ldraw.org, CC BY 4.0) into flat triangle meshes for gen/scene.js.
#   python tools/ldraw2mesh.py <ldraw dir> <out dir> <part> [part ...]
# Writes <out>/<part>.bin (float32 x,y,z per vertex, 3 vertices per triangle, millimetres, y up, centred on the
# bounding box like the hand-built pieces) and <out>/index.json. Colours and edge lines are ignored; the generator
# draws both faces, so LDraw winding (BFC) does not matter.
import sys, os, json
import numpy as np

root, out, parts = sys.argv[1], sys.argv[2], sys.argv[3:]
DIRS = [os.path.join(root, d) for d in ('parts', 'p', 'models')]
_cache = {}

def find(name):
    name = name.strip().replace('\\', '/').lower()
    for d in DIRS:
        f = os.path.join(d, name)
        if os.path.exists(f): return f
    raise FileNotFoundError(name)

def tris(name):
    """Triangles of an LDraw file in its own coordinates, as an (n, 3, 3) array (cached per file)."""
    key = name.strip().replace('\\', '/').lower()
    if key in _cache: return _cache[key]
    acc = []
    for line in open(find(key), encoding='utf-8', errors='replace'):
        t = line.split()
        if not t: continue
        if t[0] == '1' and len(t) >= 15:
            v = list(map(float, t[2:14])); sub = tris(' '.join(t[14:]))
            if len(sub):
                M = np.array([[v[3], v[4], v[5]], [v[6], v[7], v[8]], [v[9], v[10], v[11]]]); o = np.array(v[0:3])
                acc.append(sub @ M.T + o)
        elif t[0] == '3' and len(t) >= 11:
            acc.append(np.array(list(map(float, t[2:11]))).reshape(1, 3, 3))
        elif t[0] == '4' and len(t) >= 14:
            q = np.array(list(map(float, t[2:14]))).reshape(4, 3)
            acc.append(np.stack([q[[0, 1, 2]], q[[0, 2, 3]]]))
    r = np.concatenate(acc) if acc else np.zeros((0, 3, 3))
    _cache[key] = r
    return r

os.makedirs(out, exist_ok=True)
idx_path = os.path.join(out, 'index.json')
index = json.load(open(idx_path)) if os.path.exists(idx_path) else {}
for p in parts:
    f = find(p + '.dat')
    title = open(f, encoding='utf-8', errors='replace').readline()[2:].strip()
    t = tris(p + '.dat').reshape(-1, 3) * 0.4          # 1 LDU = 0.4 mm
    t[:, 1] *= -1                                       # LDraw: -y is up
    lo, hi = t.min(0), t.max(0); t -= (lo + hi) / 2
    t.astype(np.float32).tofile(os.path.join(out, p + '.bin'))
    index[p] = {'name': title, 'tris': len(t) // 3, 'size_mm': [round(float(x), 1) for x in hi - lo]}
    print(f'{p:10s} {len(t) // 3:7d} Dreiecke  {index[p]["size_mm"]}  {title}')
json.dump(index, open(idx_path, 'w'), indent=1)
