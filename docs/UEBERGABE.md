# Übergabe: Stand und nächste Schritte

Für eine neue Claude-Sitzung (oder jeden, der hier weitermacht). Stand: 8. Dezember 2026.

## Ziel

Bauanleitung oder Setnummer eingeben, Handykamera über die Teile halten, und die App markiert **live im Kamerabild**
die Teile, die gebraucht werden. Im Haufen, in einer vollen Kiste oder ausgebreitet, auch wenn sich die Kamera bewegt.
Live-Erkennung ist der Kern. Der Besitzer schreibt Deutsch: bitte auf Deutsch antworten.

## Stand

- Ein Teil: roter 2×4-Stein. Modell aus Runde 4 in `weights/rot2x4_v4.pt`, als ONNX in `app/model.json`.
  Runde 2 und 3 bleiben als `weights/rot2x4_v2.pt` und `weights/rot2x4_v3.pt` zum Vergleich.
- Runde 4 (9.12.2026, lokal auf der RTX 2070): 6000 neue Renderbilder in 16 min, 30 Epochen ab Runde 3 in 12,5 min.
  Generator-Änderungen in `gen/scene.js`, gezielt nach den Fehlern auf echten Fotos:
  - 40 % der Haufen außerhalb von Kisten sind lockere Einzellagen, oft flach von der Seite (20–42°) fotografiert.
  - Grüne/graue 16×16-Grundplatten unter manchen Haufen, neuer Boden „woven“ (Schlingenteppich in Teppichgröße).
  - Mehr Steine von unten (23 % statt 15 %), mehr 2×3; rote Verwechsler jetzt auch Dachsteine und ein Gitterzaun.
- Messung an echten Fotos mit `tools/evaltest.py` (Labels lokal in `work/real1` (6 Fotos, 15 rote 2×4)
  und `work/real2` (16 Fotos, 23 rote 2×4), „unklar“ zählt weder als Treffer noch als Fehler):

  | Schwelle | Runde 3 gefunden | Runde 3 falsch | Runde 4 gefunden | Runde 4 falsch |
  |---|---|---|---|---|
  | 0,4 | 33/38 | 4 | 35/38 | 6 |
  | 0,5 | 30/38 | 3 | 33/38 | 2 |
  | 0,6 | 24/38 | 1 | 33/38 | 2 |

  Von Hand nachgesehen bei 0,5 sind bei Runde 4 drei Treffer wirklich falsch: ein roter 2×6, das rote Gitter, ein roter 2×3 von unten.
  Die Labels entstanden aus Vorschlägen von Runde 3; was Runde 4 neu findet, kann als „falsch“ oder „unklar“ zählen.
  Gerenderte Prüfbilder von Runde 4 (neue Daten): mAP50 0,74.
- Die App in `app/` zeigt das Live-Kamerabild mit Markierungen (siehe README „App“) und kann einzelne Fotos
  gründlich durchsuchen (ganzes Bild plus 4 Ausschnitte). Standard-Schwelle 50 %.
  Eine Kopie läuft als Claude-Artifact, dort ist die Kamera gesperrt, deshalb dort nur der Foto-Modus.
- Test auf 6 echten Handyfotos (volle Kiste, Teppich), Foto-Modus bei 50 %, beide Modelle nach denselben Regeln gezählt:
  - Runde 2: 20 Markierungen, 14 richtig, 3 falsch, 3 unklar.
  - Runde 3: 14 Markierungen, 12 richtig, 1 falsch, 1 unklar.
  - „Unklar“ heißt: Stein liegt auf der Seite, 1×4 oder 2×4 ist nicht zu unterscheiden.
  - Neu gefunden: der große rote 2×4 mit Noppen nach oben, schräg auf Teppich (Runde 2 unter 0,1, Runde 3 0,73).
  - Noch falsch: rote 2×3 von unten (2 Röhren statt 3).
  - Neu übersehen: 3 Steine in der vollen Kiste, die Runde 2 fand (Runde 3: 0,23 bis 0,43).
  - Die Fotos gehören dem Besitzer und liegen nicht im Repository. Für Tests lokal nach `work/real/` legen
    und `python tools/realtest.py <model.onnx> work/real/out <fotos...>` laufen lassen.
- Gerenderte Prüfbilder (mAP50):

  | Modell | Kisten-Daten (Runde 3) | Haufen-Daten (Runde 2) |
  |---|---|---|
  | Runde 2 | 0,57 | 0,78 |
  | Runde 3 | 0,65 | 0,72 |
- Runde 3 lief in der Cloud auf der CPU und stoppte nach 14 Epochen am Zeitlimit, mAP50 stieg da noch.
  Generator-Änderungen dafür sind in `gen/scene.js`:
  - Zielrot aus mehreren echten Rottönen (`REDS`), weniger ACES-Tonemapping (das schob Rot nach Orange).
  - Fehler behoben: Alle 2×4 wurden zuerst gespawnt und lagen deshalb immer ganz unten im Haufen.
  - 40 % der Haufen sind dicht gepackte Kisten (`inBox`), von oben fotografiert.
  - Verwechsler (2×3, 1×4, 1×2, 2×2, 2×4-Platten …) sind oft rot (`LOOKALIKE`).
- Runde 3b (nur in der Cloud, `work/runs/v3b`, nicht im Repository): von Runde 3 aus 11 Epochen auf den Bildern
  von Runde 2 und 3 zusammen weitertrainiert.
  - Gerenderte Prüfbilder besser als alle bisherigen: Kisten-Daten 0,67, Haufen-Daten 0,80.
  - Echte Fotos bei 50 %: 21 Markierungen, 14 richtig, 3 falsch, 4 unklar. Also wieder wie Runde 2.
  - Den 2×4 mit Noppen nach oben auf dem Teppich übersieht 3b wieder (unter 0,05).
  - Deshalb bleibt Runde 3 in der App.
- Handy-Messung (09.12.2026, Live-Kamera, „Gründlich suchen“ an): WebGPU, 3,6–4,7 Erkennungen/s, 212–275 ms.
  Volle Kiste aus großer Entfernung: 0 Treffer, die Steine sind dann zu klein. Näher rangehen.
- Zweiter echter Testsatz (16 Fotos, nur lokal in `work/real2/`, YOLO-Labels in `labels/`): 23 rote 2×4, 23 unklare Stellen
  (zählen nicht). Runde 3 bei 0,5: 18 von 23 gefunden, 2 falsch; bei 0,4: 20 von 23, 2 falsch.
  Die Labels entstanden aus Modellvorschlägen ab 12 % plus Suche nach roten Flächen, ganz übersehene Steine können fehlen.
- Lehre daraus: Bessere Werte auf Renderbildern sagen wenig über echte Fotos.
  Mit nur 6 echten Fotos lässt sich zwischen zwei Modellen kaum sicher entscheiden.
  Nächster Schritt: mehr echte Testfotos (20 bis 30, mit und ohne roten 2×4, Kiste von oben, Teppich schräg,
  Noppen oben und unten), dann gezielt am Generator arbeiten:
  - mehr schräge, flache Blicke auf Steine mit Noppen nach oben auf strukturiertem Boden;
  - mehr rote 2×3 von unten als Verwechsler.

## Einrichten auf dem Desktop (Windows 11, RTX 2070 mit 8 GB)

- Git, Python 3.12, Node.js (LTS) und ein aktueller NVIDIA-Treiber.
- PyTorch mit CUDA zuerst installieren, den Befehl von https://pytorch.org/get-started/locally/ nehmen
  (Windows, Pip, CUDA). Danach `pip install -r requirements.txt`.
- Die Befehle in der README sind für bash. In PowerShell: `.venv\Scripts\activate`,
  Umgebungsvariablen als `$env:GPU="1"; node run.cjs ../work/data4 1 600 4 6`.
- Mit `GPU=1` rendert der Generator auf der Grafikkarte, dabei öffnet sich ein Browserfenster.
- Training: `python tools/train.py --data work/data3 --name v4 --init weights/rot2x4_v3.pt --epochs 40`.
  Auf der RTX 2070 geht auch `--batch 32` und ein größeres Modell (z. B. `--init yolo11s.pt`).

## Nächste Schritte (Fahrplan)

1. **Live-Version mit dem roten 2×4** (gebaut am 8.12.2026, online seit 9.12.2026 unter
   https://blacksun32k.github.io/steinfinder/, am Handy gemessen: WebGPU, gründlich 3,6–4,7 Erkennungen/s)
   - Kamera per `getUserMedia`, ein Erkennungsdurchgang pro Bild.
   - onnxruntime-web mit WebGPU, WASM als Rückfall.
   - Markierungen mit einfachem Tracking von Bild zu Bild glätten.
   - Bilder pro Sekunde auf dem Handy messen.
   - Veröffentlichen über GitHub Pages, z. B. mit einem GitHub-Actions-Workflow, der `app/` ausliefert.
2. **Mehr Teile** (begonnen am 9.12.2026, Plan und Stand in [`docs/STUFE2.md`](STUFE2.md): Formen-Modell für 11 Grundsteine,
   Farbe aus den Pixeln; findet rote 2×4 auf echten Fotos fast so gut wie das Spezialmodell)
   - Ablauf: zuerst ein Detektor für „irgendein Teil“, dann Erkennung, welches Teil und welche Farbe.
   - Farbe getrennt von der Form bestimmen, z. B. über die Rebrickable-Farbwerte. Spart viele Trainingsdaten.
   - Für die Teile-Erkennung lieber Ähnlichkeitssuche (Embeddings) als feste Klassen:
     Neue Teile brauchen dann nur Referenzbilder, kein neues Training.
3. **Set-Modus:** Setnummer, Teileliste über die Rebrickable-Daten, nur diese Teile markieren.
   Schritt für Schritt über LDraw-Modelle der Sets.
4. **Katalog erweitern** mit echter Teilegeometrie aus der LDraw-Bibliothek (three.js hat `LDrawLoader`).
5. **Laser-Zeiger** (Idee vom 9.12.2026): Ein Lichtpunkt zeigt auf den gefundenen Stein und bleibt drauf.
   - Erst angehen, wenn die Erkennung verlässlicher ist (heute bei 0,5: 18 von 23 echten 2×4).
     Ein Zeiger, der sicher auf den falschen Stein zeigt, hilft nicht.
   - Aufbau: feste Kamera über der Fläche (altes Handy oder USB-Kamera am Stativ), daneben ein
     Schwenk-Neige-Kopf mit Laser. Mit der Kamera in der Hand geht es nicht, weil die Lage von Laser
     zu Kamera bekannt sein muss.
   - Teileliste (zusammen etwa 15–25 €):

     | Teil | Wofür | ca. Preis |
     |---|---|---|
     | ESP32-Entwicklungsboard (z. B. ESP32-DevKitC) | steuert die Servos, Bluetooth zur Web-App | 6–8 € |
     | 2 Mikroservos SG90 + Schwenk-Neige-Halterung (Pan-Tilt-Kit) | richtet den Laser aus | 5–8 € |
     | Laser-Diodenmodul 5 V, **Klasse 1 oder 2 (höchstens 1 mW)**, rot oder grün | Lichtpunkt | 2–4 € |
     | Steckbrett, Steckkabel, USB-Netzteil 5 V/2 A | Verbindung, Strom für Servos | 3–5 € |
     | Schalter oder Taster | Laser aus | 1 € |

     Statt Laser geht auch eine helle LED mit kleiner Linse: größerer Fleck, aber völlig harmlos.
   - Ablauf in der App: Die App findet den Stein und schickt per Web Bluetooth (Chrome, auch von GitHub Pages aus)
     Zielwinkel an den ESP32. Der Laser springt per Knopf zum nächsten Stein.
   - Kalibrierung: Der Laser fährt 4–9 Punkte an, die Kamera findet den Lichtpunkt, daraus entsteht
     die Zuordnung Bildpunkt → Servowinkel (Homographie). Im Betrieb regelt die App nach: Sie sieht den Punkt
     und schiebt ihn auf die Steinmitte.
   - Sicherheit (Kinder spielen auf der Fläche): nur Klasse 1 oder 2, ein in der ESP32-Firmware fest
     begrenzter Neigungsbereich, sodass der Laser nur auf die Fläche zeigen kann und nie auf Augenhöhe.
     Laser geht aus, sobald kein Stein erkannt ist oder die App die Verbindung verliert. Aus-Schalter am Gerät.

## Quellen (nur mit passender Lizenz)

| Quelle | Wofür | Lizenz |
|---|---|---|
| LDraw-Teilebibliothek (library.ldraw.org) | echte 3D-Formen fast aller Teile | CC BY 2.0 / 4.0 |
| Rebrickable-Datenbank (CSV-Downloads) | Teile, Farben, Sets, Teilelisten | Nutzungsbedingungen von Rebrickable prüfen |
| „Tagged images with LEGO bricks“, TU Danzig | echte Fotos mit Kästen (ausgebreitete Steine) | CC BY 4.0 |
| „LEGO bricks for training classification network“, TU Danzig | 447 Teile, echte Fotos und Renderbilder | CC BY 4.0 |
| B200 / B200C (Ronan Pickell) | gerenderte Haufen und Einzelteile | CC BY-SA 4.0 |

- Nicht verwenden: Bilder aus Shops (BrickLink, LEGO Pick a Brick) und Modelle aus LEGO-Spielen.
  Diese sind urheberrechtlich geschützt.
- Verwandte Projekte: [BrickFinder](https://github.com/Agwe422/BrickFinder) (gleiches Ziel, 10 Teile, nur Form),
  [brick-sorter](https://github.com/cjaystein/brick-sorter) (Brickognize, Inventar, Set-Abgleich; sein Detektor fand in
  einer vollen Kiste nur 16 von mehreren hundert Teilen),
  [legoin-ml](https://github.com/al-dioooo/legoin-ml) (Detektor, dann Teil, dann Farbe).
  Keines davon hat eine Lizenzdatei: Code nicht übernehmen, ohne zu fragen.
