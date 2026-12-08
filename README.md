# Steinfinder

Ziel: Du gibst eine Bauanleitung oder eine Setnummer ein, hältst die Handykamera über deine Teile,
und die App markiert **live im Kamerabild** die Teile, die du brauchst. Egal ob im Haufen, in einer vollen Kiste
oder ausgebreitet, auch wenn sich die Kamera bewegt.

Aktueller Stand: Machbarkeitstest mit einem Teil, dem **roten 2×4-Stein**, auf einzelnen Fotos.
Das Modell aus Runde 2 liegt in `weights/rot2x4_v2.pt`.
- Auf gerenderten Prüfbildern: mAP50 0,78.
- Auf 6 echten Handyfotos (volle Kiste und Teppich), bei 50 % Mindest-Sicherheit: 20 Markierungen, davon 13 richtig, 5 falsch, 2 unklar.
  Falsch markiert werden vor allem rote 2×3-Steine von unten sowie rote 1×4- und 1×2-Steine.

Fahrplan:
1. Live-Version mit dem roten 2×4 (Kamera-Livebild, läuft im Handy-Browser über GitHub Pages).
2. 10 bis 20 häufige Teile in allen Farben: erst „wo ist ein Teil?", dann „welches Teil, welche Farbe?".
3. Set-Modus: Setnummer eingeben, Teileliste von Rebrickable, nur diese Teile werden markiert.
4. Katalog Schritt für Schritt erweitern, mit echter Teilegeometrie aus der LDraw-Bibliothek.

So funktioniert es:

1. **Bilder rendern** (`gen/`): Ein Browser-Skript baut mit Three.js und einer Physik-Engine zufällige Teilehaufen.
   Es variiert Licht, Untergrund, Kamerawinkel und Bildrauschen und speichert jedes Bild mit den Positionen
   aller sichtbaren roten 2×4-Steine (YOLO-Format). Rote 2×4-Steine, die nicht eindeutig sichtbar sind,
   werden vor dem Rendern umgefärbt. So gibt es keine roten 2×4-Steine im Bild, die nicht markiert sind.
2. **Trainieren** (`tools/train.py`): Ein kleines YOLO-Netz (yolo11n) lernt auf diesen Bildern.
3. **Exportieren** (`tools/export.py`): Das Netz wird als ONNX-Datei in die Web-App gepackt (`app/model.json`).
4. **App** (`app/`): Eine einzelne Webseite. Sie zeigt das **Live-Kamerabild** mit Markierungen
   oder nimmt ein Foto auf bzw. lädt eines. Das Netz läuft mit onnxruntime-web direkt im Browser:
   mit WebGPU, wenn das Gerät es kann, sonst mit WASM. Es wird nichts hochgeladen.
   - Live: ein Erkennungsdurchgang auf dem jeweils neuesten Kamerabild. Ein einfaches Tracking glättet die Markierungen
     und schiebt sie in Bewegungsrichtung voraus. Ein Stein erscheint erst nach 2 Treffern (oder ab 85 %).
   - Mit WebGPU und „Gründlich suchen“ zusätzlich zwei quadratische Ausschnitte pro Durchgang.
   - „Anhalten“ hält das Bild fest und sucht darin gründlich (ganzes Bild plus 4 Ausschnitte).
   - Gemessen auf dem Desktop (RTX 2070, Chromium): WebGPU ca. 32 Durchgänge/s (gründlich ca. 11/s), WASM ca. 5/s.
   - Die Kamera braucht eine sichere Adresse: `https://…` oder `http://localhost`.
   - Veröffentlicht wird `app/` über GitHub Pages (`.github/workflows/pages.yml`).

## Lokal trainieren

Voraussetzungen: Python 3.10+, Node.js 18+, idealerweise eine Grafikkarte (NVIDIA mit CUDA oder ein Apple-Silicon-Mac).

```bash
# einmalig: Python-Umgebung
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# NVIDIA unter Windows/Linux: vorher die CUDA-Version von PyTorch installieren, siehe https://pytorch.org/get-started/locally/
#   (getestet: Windows 11, RTX 2070, Python 3.14, torch 2.14.1+cu130: pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130)
# Windows-PowerShell: blockiert die Ausführungsrichtlinie npm.ps1/npx.ps1, stattdessen npm.cmd / npx.cmd aufrufen

# einmalig: Renderer
cd gen
npm install
npx playwright install chromium
cd ..
```

### 1. Bilder rendern

```bash
cd gen
# node run.cjs <Zielordner> <Start-Seed> <Anzahl Haufen> <parallele Fenster> <Ansichten pro Haufen>
node run.cjs ../work/data 1 600 4 6          # 600 Haufen x 6 Ansichten = 3600 Bilder
GPU=1 node run.cjs ../work/data 1 600 4 6    # mit Grafikkarte (öffnet ein Browserfenster), deutlich schneller
cd ..
```

Kontrolle (zeichnet die Markierungen ein): `python tools/sheet.py work/data/images/train work/check.jpg 16`

### 2. Trainieren

```bash
python tools/train.py --data work/data --name v1 --epochs 40
# weitertrainieren auf neuen Daten:
python tools/train.py --data work/data2 --name v3 --init weights/rot2x4_v2.pt --epochs 30
```

Ergebnisse stehen in `work/runs/<name>/`. Wichtigste Zahl ist `metrics/mAP50(B)` in `results.csv`.
Fehleranalyse auf den Prüfbildern: `python tools/errors.py work/runs/v1/weights/best.pt work/data/images/val work/fehler.jpg 0.4 12`
(grün = richtig markiert, gelb = gefunden, magenta = falscher Treffer, rot = übersehen).

### 3. In die App packen

```bash
python tools/export.py work/runs/v1/weights/best.pt
```

Danach liegt das neue Modell in `app/model.json`. Fehlen in `app/` die Dateien von onnxruntime-web, kopiert das Skript sie aus `gen/node_modules`. Die App lässt sich lokal testen mit
`python -m http.server -d app 8000` und http://localhost:8000.

## Hinweise

- Die Physik-Simulation ist der langsamste Teil beim Rendern (1 bis 8 Sekunden pro Haufen). Darum wird jeder Haufen aus 6 Blickwinkeln mit neuen Farben fotografiert.
- Die Farbaugmentation beim Training ist absichtlich klein (`hsv_h=0.008`), damit Rot nicht zu Orange wird.
- Der Artifact-Host von Claude liefert keine rohen `.onnx`-Dateien aus. Darum steckt das Modell base64-kodiert in `model.json`.

## Nächste Schritte zum kompletten Katalog

1. Mit echten Fotos testen: Klappt Lernen an gerenderten Bildern bei echten Fotos?
2. Echte Teilegeometrie aus der LDraw-Bibliothek laden (Three.js hat einen `LDrawLoader`) statt der handgebauten Klötzchen in `gen/scene.js`.
3. Zweistufiger Aufbau: ein Detektor für „irgendein Teil" plus ein Erkenner für Form und Farbe.
4. Set-Modus: Setnummer eingeben, Teileliste von Rebrickable laden, nur diese Teile suchen.

## Rechtliches

- Lizenz: [GNU AGPL-3.0](LICENSE). Wer eine veränderte Version weitergibt oder als Webdienst anbietet, muss deren Quellcode ebenfalls unter AGPL-3.0 offenlegen.
- LEGO® ist eine Marke der LEGO Gruppe, die dieses Projekt weder sponsert noch unterstützt.
- Training und Export nutzen [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) (AGPL-3.0).
- Die App nutzt [onnxruntime-web](https://github.com/microsoft/onnxruntime) (MIT), der Generator [three.js](https://threejs.org) (MIT) und [cannon-es](https://github.com/pmndrs/cannon-es) (MIT).
