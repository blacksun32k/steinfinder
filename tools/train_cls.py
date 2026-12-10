# Part classifier ("which part is on this crop?") from the real photos of "LEGO bricks for training classification network"
# (TU Gdańsk, 447 parts, CC BY 4.0), as hard links in work/data_cls/{train,val}/<part no>/.
# Backbone weights are taken over from a detector of this project, so nothing is downloaded.
#   python tools/train_cls.py <data dir> <name> <init .pt> [epochs] [imgsz]
import sys, os
from ultralytics import YOLO
if __name__ == '__main__':
    data, name, init = sys.argv[1], sys.argv[2], sys.argv[3]
    epochs = int(sys.argv[4]) if len(sys.argv) > 4 else 20; imgsz = int(sys.argv[5]) if len(sys.argv) > 5 else 160
    m = YOLO('yolo11n-cls.yaml').load(init)
    m.train(data=data, epochs=epochs, imgsz=imgsz, batch=128, project=os.path.abspath('work/runs'), name=name, exist_ok=True, amp=False, plots=False,
            workers=4, patience=50, hsv_h=0.015, hsv_s=0.5, hsv_v=0.4, degrees=180, fliplr=0.5, erasing=0.3)
