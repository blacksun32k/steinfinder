# Export trained weights to ONNX and pack them into the web app (app/model.json).
# The artifact host does not serve raw .onnx/.bin files, so the model ships base64-encoded in JSON.
#
#   python tools/export.py work/runs/v2/weights/best.pt [imgsz] [out name, default model.json]
#   e.g. python tools/export.py work/runs/set1b/weights/best.pt 512 model_71780.json   (Set-Modus)
import sys, json, base64, hashlib, shutil
from pathlib import Path
from ultralytics import YOLO

root = Path(__file__).resolve().parent.parent
pt = Path(sys.argv[1]).resolve()
imgsz = int(sys.argv[2]) if len(sys.argv) > 2 else 512
yolo = YOLO(str(pt))
onnx = Path(yolo.export(format='onnx', imgsz=imgsz, simplify=True, opset=17, dynamic=False))
b = onnx.read_bytes()
out = root / 'app' / (sys.argv[3] if len(sys.argv) > 3 else 'model.json')
classes = [yolo.names[i] for i in sorted(yolo.names)]
out.write_text(json.dumps({"format": "onnx", "encoding": "base64", "imgsz": imgsz, "classes": classes,
                           "source": pt.parent.parent.name, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(),
                           "data": base64.b64encode(b).decode()}))
print(f'{onnx} ({len(b)/1e6:.1f} MB) -> {out}')
# the app also needs the onnxruntime-web files next to index.html (installed by `npm install` in gen/)
dist = root / 'gen' / 'node_modules' / 'onnxruntime-web' / 'dist'
# WASM build for all browsers, WebGPU build (jsep) for the live camera where navigator.gpu exists
for f in ['ort.bundle.min.mjs', 'ort-wasm-simd-threaded.wasm', 'ort.webgpu.bundle.min.mjs', 'ort-wasm-simd-threaded.jsep.wasm']:
    if not (root / 'app' / f).exists() and (dist / f).exists():
        shutil.copy(dist / f, root / 'app' / f); print('copied', f, '-> app/')
