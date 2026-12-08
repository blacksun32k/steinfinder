# Contact sheet of dataset images with label boxes drawn (for eyeballing).
# usage: python sheet.py <images_dir> <out.jpg> [max] [labels_dir]
import sys, os, glob
from PIL import Image, ImageDraw

img_dir, out = sys.argv[1], sys.argv[2]
mx = int(sys.argv[3]) if len(sys.argv) > 3 else 16
lab_dir = sys.argv[4] if len(sys.argv) > 4 else img_dir.replace('images', 'labels')
files = sorted(glob.glob(os.path.join(img_dir, '*.jpg')))[:mx]
T = 400
cols = 4
rows = (len(files) + cols - 1) // cols
sheet = Image.new('RGB', (cols * T, rows * T), 'white')
for k, f in enumerate(files):
    im = Image.open(f).convert('RGB')
    W, H = im.size
    d = ImageDraw.Draw(im)
    lf = os.path.join(lab_dir, os.path.basename(f)[:-4] + '.txt')
    if os.path.exists(lf):
        for line in open(lf):
            p = line.split()
            if len(p) < 5:
                continue
            c, x, y, w, h = int(p[0]), *map(float, p[1:5])
            col = (0, 255, 0) if len(p) < 6 else (255, 255, 0)
            d.rectangle([(x - w / 2) * W, (y - h / 2) * H, (x + w / 2) * W, (y + h / 2) * H], outline=col, width=3)
            if len(p) >= 6:
                d.text(((x - w / 2) * W + 3, (y - h / 2) * H + 2), p[5][:4], fill=col)
    im.thumbnail((T, T))
    sheet.paste(im, ((k % cols) * T + (T - im.width) // 2, (k // cols) * T + (T - im.height) // 2))
sheet.save(out, quality=88)
print(out, len(files))
