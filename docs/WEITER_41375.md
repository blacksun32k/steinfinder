# Übergabe: Set 41375 weiterbauen (für Codex oder eine andere KI)

Aktualisiert 12.12.2026. Rendern, Fotobeschriftung, beide Trainingsstufen, Export
und lokaler Fototest sind abgeschlossen. Messwerte stehen in SET41375.md.
Als Nächstes auf dem Handy mit neuen Haufen prüfen. Vor einem Push Jans Freigabe einholen.
Die folgenden Befehle dokumentieren den alten Lauf. Für einen neuen Lauf frische Zielordner wählen.

Ursprüngliche Übergabe vom 11.12.2026. Hintergrund: `docs/SET41375.md`. Arbeitsordner `F:\Claude Ki\steinfinder`.
Regeln aus `F:\Claude Ki\CLAUDE.md` gelten: auf Deutsch antworten, nichts löschen (stattdessen in `_archiv`),
keine Passwörter oder Tokens in Dateien, **nicht pushen ohne Jans ausdrückliches Ja** (jedes Ja gilt für einen
Push), Fotos und große Daten nur in `work/` (nicht im Git). Brickognize höchstens eine Anfrage pro Sekunde
**nur für Massenläufe am PC** (`bg_label.py` usw.), nicht in der App: Dort gelten `BG.PAR` und `BGL`.
Jeden erledigten Schritt in `F:\Claude Ki\STAND.md` eintragen.

Python: `.venv\Scripts\python.exe`. Node: `%LOCALAPPDATA%\Programs\nodejs\node.exe`. GPU: RTX 2070 8 GB.
Befehle unten für Git Bash, aus `F:\Claude Ki\steinfinder` heraus.

## 1. Angehaltene Läufe fortsetzen (beide im Hintergrund, zusammen etwa 45 min)

```bash
# Brickognize benennt die restlichen 12 von 19 Fotos (fertige werden übersprungen)
cd tools && ../.venv/Scripts/python.exe bg_label.py ../work/s41375/bg41375.json ../work/runs/teil1/weights/best.pt $(ls ../work/s41375/PXL_*.jpg) >> ../work/s41375/bg_label.log 2>&1; cd ..

# Renderbilder: 740 von 1500 Haufen sind fertig, die restlichen Seeds
cd gen && PATH="$LOCALAPPDATA/Programs/nodejs:$PATH" MODE=set GPU=1 HEADLESS=1 SETCFG="F:/Claude Ki/steinfinder/work/s41375/setcfg.json" LDRAW="F:/Claude Ki/steinfinder/work/ldraw_bin" node run.cjs ../work/data_41375 80745 760 4 6 >> ../work/s41375/gen.log 2>&1; cd ..
```

Die Datei `work/s41375/brickognize_cache.json` nicht öffnen, solange `bg_label.py` läuft (Windows sperrt sonst das Speichern).

## 2. Echte Lernbilder bauen (erst wenn alle 19 Fotos benannt sind)

```bash
.venv/Scripts/python.exe tools/bg2yolo.py work/data_41375_real --bg work/s41375/bg41375.json --photos work/s41375 --setcfg work/s41375/setcfg.json --test PXL_20261211_055437942.jpg PXL_20261211_055445481.jpg PXL_20261211_055450465.jpg PXL_20261211_055456050.jpg
```

## 3. Trainieren

**Achtung (13.12.2026):** 30 + 15 Epochen reichen für 252 Klassen bei Weitem nicht (mAP50 0,050 und 0,084). Die App nutzt
deshalb wieder den Teile-Finder teil1, siehe SET41375.md. Ein neuer Versuch braucht ein Mehrfaches an Epochen.

```bash
N=$(.venv/Scripts/python.exe -c "import json;print(','.join(c[0] for c in json.load(open('work/s41375/setcfg.json'))['classes']))")
# Stufe 1: nur Renderbilder, Start vom allgemeinen Teile-Finder
.venv/Scripts/python.exe tools/train.py --data work/data_41375 --name s41375a --init work/runs/teil1/weights/best.pt --names "$N" --epochs 30 --batch 32
# Stufe 2: dazu Jans Fotos (8-fach), Start von Stufe 1
.venv/Scripts/python.exe tools/train.py --data work/data_41375 --name s41375b --init work/runs/s41375a/weights/best.pt --names "$N" --epochs 15 --batch 32 --extra work/data_41375_real:8
```

## 4. Prüfen und in die App

```bash
.venv/Scripts/python.exe tools/eval_set_photos.py work/s41375/bg41375.json work/s41375 work/s41375/setcfg.json work/runs/s41375b/weights/best.pt PXL_20261211_055437942.jpg PXL_20261211_055445481.jpg PXL_20261211_055450465.jpg PXL_20261211_055456050.jpg
.venv/Scripts/python.exe tools/export.py work/runs/s41375b/weights/best.pt 512 model_41375.json   # schreibt app/model_41375.json
```

- In `app/index.html` steht `SET41375` mit `minS: 0.5`. Den Wert an der Prüfung ausrichten: Die Schwelle soll
  viele richtige Treffer bringen und wenige falsche Marken.
- Die App im Browser testen: Modus „Set 41375“, ein zurückgehaltenes Foto laden, schauen, ob Treffer erscheinen
  und die Teileliste zählt. Lokal z. B. mit `python -m http.server` im Ordner `app/`.
- Den Stand-Satz in `app/index.html` („Stand der App: …“) und `docs/SET41375.md` um die Ergebnisse ergänzen.
- Committen mit `git -c user.name=… commit` (nur Code, Doku, `app/model_41375.json`, `app/parts/41375/`).
  Dann **Jan fragen**, ob hochgeladen werden soll. Nach dem Push den Link schicken:
  https://blacksun32k.github.io/steinfinder/

## Später

- Datensatz des allgemeinen Teile-Erkenners (927 Teile) war angefangen und ist unvollständig. Neu bauen, Befehl
  siehe Kopf von `tools/make_cls_data.py`, dann `tools/train_cls.py`, prüfen mit `tools/eval_cls.py`.
- Jans Idee: Teile der aktuellen Anleitungsseite finden (siehe Ende von `docs/SET41375.md`).
