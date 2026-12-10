# Train the brick detector on a rendered dataset (YOLO format).
# Picks the GPU automatically (NVIDIA: cuda, Apple Silicon: mps), else CPU.
#
#   python tools/train.py --data work/data2 --name v2
#   python tools/train.py --data work/data2 --name v2 --init work/runs/v1/weights/best.pt --hours 1.5
#   real pictures mixed in, 6 times as often as the rendered ones (tools/protokoll2train.py makes them):
#   python tools/train.py --data work/data_set2 --extra work/data_real1:6 --name set3a --init work/runs/set2a/weights/best.pt ...
import argparse, os, sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True, help='dataset folder with images/{train,val} and labels/{train,val}')
    ap.add_argument('--name', default='run', help='run name, results go to work/runs/<name>')
    ap.add_argument('--init', default='yolo11n.pt', help='start weights (pretrained yolo11n.pt or an earlier best.pt)')
    ap.add_argument('--names', default=None, help='comma-separated class names, e.g. 1x1,1x2,...,2x8 (default: rot_2x4)')
    ap.add_argument('--imgsz', type=int, default=512)
    ap.add_argument('--epochs', type=int, default=40)
    ap.add_argument('--hours', type=float, default=None, help='time budget; overrides --epochs')
    ap.add_argument('--batch', type=int, default=16)
    ap.add_argument('--device', default=None, help='cuda / mps / cpu (default: auto)')
    ap.add_argument('--extra', default='', help='more datasets, DIR or DIR:N (N = how often its train images are used), comma-separated')
    ap.add_argument('--fraction', type=float, default=1.0, help='share of the --data train images to use')
    ap.add_argument('--lr0', type=float, default=None)
    a = ap.parse_args()

    import torch
    from ultralytics import YOLO

    root = Path(__file__).resolve().parent.parent
    data = Path(a.data).resolve()
    # Stufe 2 (gen MODE=all): one class per brick shape, same order as SHAPES in gen/scene.js
    names = dict(enumerate(a.names.split(','))) if a.names else {0: 'rot_2x4'}
    yaml = data / 'data.yaml'
    train, val = [str(data / 'images' / 'train')], [str(data / 'images' / 'val')]
    if a.fraction < 1:  # a subset of the rendered images, as a list file
        import random
        ims = sorted((data / 'images' / 'train').glob('*.*')); random.Random(0).shuffle(ims)
        lst = data / f'train_{a.fraction:g}.txt'; lst.write_text('\n'.join(str(p) for p in ims[:int(len(ims) * a.fraction)]) + '\n'); train = [str(lst)]
    for x in filter(None, a.extra.split(',')):
        d, _, n = x.partition(':'); d = Path(d).resolve()
        train += [str(d / 'images' / 'train')] * int(n or 1); val.append(str(d / 'images' / 'val'))
    yaml.write_text(f"path: {data}\ntrain: {train}\nval: {val}\nnames: {names}\n")
    device = a.device or ('0' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu')
    print('device:', device)

    model = YOLO(a.init)
    kw = dict(data=str(yaml), imgsz=a.imgsz, batch=a.batch, device=device, workers=min(8, os.cpu_count() or 2),
              epochs=a.epochs, patience=100, cache='ram', close_mosaic=max(1, a.epochs // 10),
              # colour is the whole point: keep hue augmentation tiny so red stays red
              hsv_h=0.008, hsv_s=0.5, hsv_v=0.35, degrees=0, fliplr=0.5, flipud=0.3, scale=0.5, translate=0.1, mosaic=1.0,
              project=str(root / 'work' / 'runs'), name=a.name, exist_ok=True, plots=True)
    if a.hours:
        kw['time'] = a.hours
    if a.lr0:
        kw['lr0'] = a.lr0
    model.train(**kw)


# Windows starts DataLoader workers with "spawn": they re-import this file, so only the main process may train.
if __name__ == '__main__':
    main()
