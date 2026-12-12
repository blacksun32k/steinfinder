# Labels pile photos with Brickognize: the class-agnostic part finder (teil1) marks every part it sees, each spot is cut out as
# the app does (15 % margin) and Brickognize names it. Output has the same form as tools/appcands.cjs ({photo: {W, H, cands:
# [{x, y, w, h, s, bg: {id, name, score, colors}}]}}), so tools/protokoll2train.py and tools/make_cls_data.py can read it.
#   python tools/bg_label.py <out.json> <finder weights.pt> <photo>... [--max 160] [--conf 0.25]
# Brickognize: private use, crops only, at most one request per second, answers cached next to out.json (brickognize_cache.json).
# A stopped run can be started again: photos already in out.json are skipped.
import argparse, hashlib, io, json, os, time
import numpy as np, requests, torch, torchvision
from PIL import Image, ImageOps
from ultralytics import YOLO


def tiles(W, H):
    """whole picture + 3 x 3 overlapping tiles (44 % of each side): small parts in a dense pile need the closer look"""
    out = [(0, 0, W, H)]; tw, th = int(W * 0.44), int(H * 0.44)
    for i in range(3):
        for j in range(3):
            out.append((round(i * (W - tw) / 2), round(j * (H - th) / 2), tw, th))
    return out


def find(m, im, conf):
    W, H = im.size; boxes, scores = [], []
    for x, y, w, h in tiles(W, H):
        r = m.predict(im.crop((x, y, x + w, y + h)), imgsz=512, conf=conf, verbose=False)[0]
        for (x1, y1, x2, y2), s in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()):
            # parts cut by the tile edge are left to the tile that sees them whole
            if w < W and ((x1 < 3 and x > 0) or (y1 < 3 and y > 0) or (x2 > w - 3 and x + w < W) or (y2 > h - 3 and y + h < H)): continue
            boxes.append([x1 + x, y1 + y, x2 + x, y2 + y]); scores.append(s)
    if not boxes: return []
    b, s = torch.tensor(np.array(boxes)), torch.tensor(np.array(scores))
    keep = torchvision.ops.nms(b, s, 0.5).numpy()
    return [(b[k].tolist(), float(s[k])) for k in keep]


class Brickognize:
    def __init__(self, path):
        self.path = path; self.cache = json.load(open(path)) if os.path.exists(path) else {}; self.last = 0.0; self.asked = 0

    def __call__(self, crop):
        buf = io.BytesIO(); crop.save(buf, 'JPEG', quality=90); data = buf.getvalue(); key = hashlib.md5(data).hexdigest()
        if key in self.cache: return self.cache[key]
        for attempt in range(3):
            wait = 1.0 - (time.time() - self.last)
            if wait > 0: time.sleep(wait)
            self.last = time.time()
            try:
                r = requests.post('https://api.brickognize.com/predict/parts/?top_k_items=3&predict_color=true&top_k_colors=2',
                                  files={'query_image': ('teil.jpg', data, 'image/jpeg')}, timeout=30)
                if r.status_code == 200:
                    j = r.json(); self.asked += 1
                    res = {'items': [[i['id'], i['name'], i['score']] for i in j.get('items', [])], 'colors': [[c['name'], c['score']] for c in j.get('colors', [])]}
                    self.cache[key] = res
                    if self.asked % 20 == 0: self.save()
                    return res
                print('  HTTP', r.status_code, flush=True); time.sleep(10 * (attempt + 1))
            except Exception as e:
                print('  Fehler', str(e)[:80], flush=True); time.sleep(10 * (attempt + 1))
        return None

    def save(self):
        json.dump(self.cache, open(self.path + '.tmp', 'w')); os.replace(self.path + '.tmp', self.path)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('weights'); ap.add_argument('photos', nargs='+')
    ap.add_argument('--max', type=int, default=160, help='most spots per photo (the surest first)'); ap.add_argument('--conf', type=float, default=0.25)
    a = ap.parse_args()
    out = json.load(open(a.out)) if os.path.exists(a.out) else {}
    bg = Brickognize(os.path.join(os.path.dirname(os.path.abspath(a.out)), 'brickognize_cache.json')); m = YOLO(a.weights)
    for f in a.photos:
        name = os.path.basename(f)
        if name in out: continue
        im = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
        k = min(1, 2048 / max(im.size)); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        spots = sorted(find(m, im, a.conf), key=lambda t: -t[1])[:a.max]
        cands = []; t0 = time.time()
        for (x1, y1, x2, y2), s in spots:
            w, h = x2 - x1, y2 - y1; mg = max(w, h) * 0.15
            c = im.crop((int(max(0, x1 - mg)), int(max(0, y1 - mg)), int(round(min(im.width, x2 + mg))), int(round(min(im.height, y2 + mg)))))
            c.thumbnail((400, 400)); res = bg(c)
            it = res['items'][0] if res and res['items'] else None
            cands.append({'x': x1, 'y': y1, 'w': w, 'h': h, 's': round(s, 3),
                          'bg': {'id': it[0], 'name': it[1], 'score': it[2], 'colors': res['colors'], 'items': res['items']} if it else None})
        out[name] = {'W': im.width, 'H': im.height, 'cands': cands}
        json.dump(out, open(a.out, 'w')); bg.save()
        sure = sum(1 for c in cands if c['bg'] and c['bg']['score'] >= 0.6)
        print(f'{name}: {len(spots)} Stellen, Brickognize sicher (ab 0,6): {sure}, {time.time() - t0:.0f} s', flush=True)


if __name__ == '__main__':
    main()
