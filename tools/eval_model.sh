#!/bin/sh
# Full check of a trained model against the app model on the held-out photos work/real4:
# export to work/model_<name>.json (the app stays as it is), offline numbers, then the real app with Brickognize
# (cached, throttled) and the comparison with the baseline run work/real4/base_nacht.json.
#   sh tools/eval_model.sh <run name>
set -e
cd "$(dirname "$0")/.."
N=$1; PY=.venv/Scripts/python.exe; export PYTHONIOENCODING=utf-8
$PY tools/export.py work/runs/$N/weights/best.pt 512 ../work/model_$N.json 2>&1 | tail -1
(cd tools && ../$PY offline_eval.py ../work/real4 ../work/real4/app_cands.json,../work/real4/app_cands_neu.json,../work/real4/base_nacht.json ../work/runs/$N/weights/best.pt 2>&1 | grep -a "Fotos\|^$N")
$PY -c "
from ultralytics import YOLO
for y in ['work/val_real2.yaml', 'work/val_cp2.yaml']:
    r = YOLO('work/runs/$N/weights/best.pt').val(data=y, imgsz=512, batch=16, verbose=False, plots=False, workers=0, project='work/runs/_val', name='x', exist_ok=True)
    print(y, 'P %.3f R %.3f mAP50 %.3f' % (r.box.mp, r.box.mr, r.box.map50))
" 2>&1 | grep -a "^work"
PATH="$LOCALAPPDATA/Programs/nodejs:$PATH" MODEL=work/model_$N.json BGCACHE=work/multicrop/bg_cache_app.json BGGAP=900 \
  node tools/appcands.cjs "$PWD/gen/node_modules/playwright" "$PWD/app" work/real4/$N.json work/real4/*.jpg > work/real4/$N.log 2>&1
$PY tools/compare_cands.py work/real4/base_nacht.json work/real4/$N.json
