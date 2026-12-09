# Converts the real photos of "Tagged images with LEGO bricks" (Gdańsk University of Technology, CC BY 4.0,
# DOI 10.34808/anq4-rn44, https://mostwiedzy.pl/en/open-research-data/tagged-images-with-lego-bricks,202309140833448152311-0)
# into a one-class YOLO dataset ("some part"). Reads straight from the downloaded zip, nothing is unpacked.
#
#   python tools/gdansk.py <02 - tagged1.zip | unpacked folder> <out dir> [max side, default 1280]
#
# Photos only (the renders in the zip are single bricks on white). Labels are PASCAL VOC boxes from labelImg.
# The split into train/val is fixed by a hash of the file name, so it stays the same on every machine.
import sys, os, io, zipfile, hashlib, collections
import xml.etree.ElementTree as ET
from PIL import Image, ImageOps

zpath, out = sys.argv[1], sys.argv[2]
MAX = int(sys.argv[3]) if len(sys.argv) > 3 else 1280
class Folder:   # the same data already unpacked: a folder that holds photos/ (and renders/)
    def __init__(self, root): self.root = root
    def namelist(self):
        return [os.path.relpath(os.path.join(d, f), self.root).replace(os.sep, '/') for d, _, fs in os.walk(self.root) for f in fs]
    def read(self, n): return open(os.path.join(self.root, n), 'rb').read()
z = Folder(zpath) if os.path.isdir(zpath) else zipfile.ZipFile(zpath)
names = z.namelist()
xmls = {n[:-4]: n for n in names if n.lower().endswith('.xml') and '/photos/' in '/' + n.lower()}
imgs = [n for n in names if n.lower().endswith(('.jpg', '.jpeg', '.png')) and n.rsplit('.', 1)[0] in xmls]
print(len(imgs), 'photos with labels,', len(xmls), 'label files')
for s in ('train', 'val'):
    for k in ('images', 'labels'): os.makedirs(os.path.join(out, k, s), exist_ok=True)

classes, rotated, boxes, skipped = collections.Counter(), 0, 0, 0
for i, n in enumerate(sorted(imgs)):
    root = ET.fromstring(z.read(xmls[n.rsplit('.', 1)[0]]))
    sz = root.find('size'); xw, xh = int(sz.find('width').text), int(sz.find('height').text)
    im = Image.open(io.BytesIO(z.read(n)))
    raw = im.size
    # labelImg boxes refer to the picture as it was shown; if the raw pixels are stored sideways, the EXIF
    # orientation decides. Use whichever orientation matches the size written in the label file.
    if raw != (xw, xh):
        im = ImageOps.exif_transpose(im); rotated += 1
        if im.size != (xw, xh): skipped += 1; continue
    im = im.convert('RGB'); W, H = im.size
    rows = []
    for o in root.iter('object'):
        classes[o.find('name').text] += 1
        b = o.find('bndbox'); x0, y0, x1, y1 = (float(b.find(k).text) for k in ('xmin', 'ymin', 'xmax', 'ymax'))
        x0, x1 = max(0, min(x0, x1)), min(W, max(x0, x1)); y0, y1 = max(0, min(y0, y1)), min(H, max(y0, y1))
        if x1 - x0 < 2 or y1 - y0 < 2: continue
        rows.append(f'0 {(x0 + x1) / 2 / W:.6f} {(y0 + y1) / 2 / H:.6f} {(x1 - x0) / W:.6f} {(y1 - y0) / H:.6f}')
    k = min(1, MAX / max(W, H))
    if k < 1: im = im.resize((round(W * k), round(H * k)), Image.LANCZOS)
    split = 'val' if int(hashlib.md5(n.encode()).hexdigest(), 16) % 100 < 15 else 'train'
    stem = 'gd_' + hashlib.md5(n.encode()).hexdigest()[:12]
    im.save(os.path.join(out, 'images', split, stem + '.jpg'), quality=90)
    open(os.path.join(out, 'labels', split, stem + '.txt'), 'w').write('\n'.join(rows) + ('\n' if rows else ''))
    boxes += len(rows)
    if i % 250 == 0: print(i, n, len(rows), 'boxes', flush=True)
print('boxes', boxes, '| EXIF-rotated', rotated, '| skipped (size mismatch)', skipped)
print('label names:', dict(classes.most_common(20)))
