# Stufe 2: mehr Teile (Plan, Stand 9. Dezember 2026)

Ziel: Die App findet nicht nur den roten 2×4, sondern die Teile einer kleinen Bauanleitung.
Wir fangen klein an und lassen den Katalog mit jeder neuen Anleitung wachsen.

## Grundidee: nicht jedes Teil einzeln trainieren

- **Form und Farbe getrennt.** Das Modell lernt nur die Form (2×4, 2×3, 1×4 …), in allen Farben gemischt.
  Die Farbe bestimmt die App danach aus den Pixeln im gefundenen Rahmen und vergleicht sie mit einer Farbliste.
  „Roter 2×4“ ist dann Form 2×4 + Farbe Rot. Damit braucht keine Form-Farb-Kombination eigenes Training.
- **Ausbaustufe A: ein Detektor mit wenigen Formklassen.** Ein YOLO-Modell mit einer Klasse je Form.
  Das ist für die ersten 10 bis 30 Formen am einfachsten und läuft wie bisher in einem Durchgang am Handy.
  Neue Formen heißen: Form in den Generator, neu rendern, nachtrainieren (auf der RTX 2070 unter einer Stunde).
- **Ausbaustufe B: Detektor „irgendein Teil“ + Ähnlichkeitssuche.** Ab einigen Dutzend Formen, oder wenn
  Teile ohne Nachtraining dazukommen sollen: Ein Detektor findet jedes Teil, ein zweites kleines Netz macht aus dem
  Ausschnitt einen Merkmalsvektor, der mit Referenzbildern verglichen wird. Neues Teil = Referenzbilder rendern.
  Teilegeometrie dann aus der LDraw-Bibliothek (CC BY 4.0, three.js hat `LDrawLoader`).

## Langsam steigern: Anleitungen als Lernstufen

1. **Anleitung 1 „Grundsteine“:** nur Steine in voller Höhe, 11 Formen:
   1×1, 1×2, 1×3, 1×4, 1×6, 1×8, 2×2, 2×3, 2×4, 2×6, 2×8. Dazu eine eigene kleine Bauanleitung
   (etwa 15 bis 25 Steine, z. B. ein kleines Haus), die nur diese Formen braucht.
   Die Formen gibt es schon im Generator (`gen/scene.js`, handgebaute Geometrie).
2. **Anleitung 2 „Platten“:** zusätzlich flache Platten (1×2, 1×4, 2×2, 2×4 …). Schwer: Platte und Stein
   sehen von oben gleich aus, nur die Höhe unterscheidet sie.
3. **Anleitung 3 „Dachsteine und Sonderteile“:** Dachsteine, Rundsteine, Fliesen. Spätestens hier echte
   LDraw-Geometrie statt handgebauter Klötzchen.
4. **Echte Sets** über die Teilelisten von Rebrickable (nur mit passender Lizenz, siehe Übergabe „Quellen“).

Jede Stufe wird an echten Fotos gemessen, bevor die nächste kommt. Dafür reichen ein paar gemischte Haufen
je Stufe, nicht Fotos pro Teil.

## Was die App dafür braucht

- Anleitung wählen → Teileliste mit Anzahl und Farbe, abhaken wenn gefunden.
- Live-Bild markiert nur Teile, die laut Liste noch fehlen. Farbe und Form müssen beide passen.
- Später: Bestätigt der Nutzer einen Treffer („ja, das ist er“), kann das Bild als echtes Trainingsbeispiel
  gespeichert werden (nur lokal, nur mit Zustimmung). So lernt die App mit jeder Aufgabe dazu.

## Schwierige Fälle (bekannt aus Stufe 1)

- 1×4 und 2×4 von der Seite, 2×3 und 2×4 von unten (2 statt 3 Röhren), 2×4 und 2×6.
- Farben unter Kunstlicht: Rot gegen Orange und Dunkelrot, Hell- gegen Dunkelgrau, Weiß gegen Beige.
- Rechenzeit am Handy: Mehr Klassen kosten in YOLO kaum Zeit; die Farbbestimmung ist billig.

## Erster Schritt (9.12.2026): Formen-Modell `s2a`

- Generator: Modus `all` (`MODE=all node run.cjs …`) markiert alle Steine der 11 Formen in allen Farben,
  Klasse = Index in `SHAPES` (`gen/scene.js`). Sichtbar ab 45 %, sonst bleibt der Stein unmarkiert im Bild.
- 6000 Bilder (`work/data_s2`, 119 595 Rahmen, 20 min), Training 50 Epochen ab Runde 4 (22 min), RTX 2070:
  `python tools/train.py --data work/data_s2 --name s2a --init weights/rot2x4_v4.pt --names 1x1,1x2,1x3,1x4,1x6,1x8,2x2,2x3,2x4,2x6,2x8 --epochs 50 --batch 32`
- Gerenderte Prüfbilder: mAP50 0,63 über alle Formen (1×2 0,50 schwächste, 2×8 0,75 beste).
  Die Breite (1 oder 2) wird fast nie verwechselt, die **Länge** mit dem Nachbarn schon:
  1×8 als 1×6 21 %, 2×8 als 2×6 17 %, 2×3 als 2×2 16 %, 1×4 als 1×3 15 %.
  Teils liegt das an den Daten: Ein halb verdeckter 2×8 sieht aus wie ein 2×6.
- **Echte Fotos** (`python tools/evalshape.py work/models/s2a.onnx work/real1 work/real2`): Klasse 2×4 und
  Farbe Rot aus den Pixeln (HSV-Test in der Rahmenmitte) findet die roten 2×4 fast so gut wie das Spezialmodell:

  | Schwelle | s2a (Form + Farbe) gefunden | falsch | Runde 4 (nur roter 2×4) gefunden | falsch |
  |---|---|---|---|---|
  | 0,4 | 36/38 | 5 | 35/38 | 6 |
  | 0,5 | 33/38 | 5 | 33/38 | 2 |

  Nur einmal wurde ein echter roter 2×4 als andere Form erkannt. Die Labels stammen aus Vorschlägen von Runde 3,
  „falsch“ ist deshalb eine obere Grenze. Damit trägt der Ansatz „Form lernen, Farbe messen“.

## Nächste Schritte

1. Andere Formen an echten Fotos messen: Dafür braucht es beschriftete Fotos mit gemischten Steinen
   (Jan: ein paar Fotos von ausgebreiteten Grundsteinen, verschiedene Farben).
2. Längenverwechslung angehen: Labels nur für Steine, die zu mindestens 70 % sichtbar sind, halb verdeckte
   beim Training ausblenden (Bildbereich grau oder Gewicht 0); mehr Bilder; ggf. `yolo11s` statt `yolo11n`.
3. Farbliste: die häufigen Farben (Rot, Gelb, Blau, Grün, Schwarz, Weiß, Hell-/Dunkelgrau, Braun, Orange, Beige)
   aus den Pixeln bestimmen und an echten Fotos prüfen.
4. App: Anleitung 1 (eigene kleine Bauanleitung mit den 11 Formen) als Teileliste, Live-Bild markiert nur
   fehlende Teile (Form und Farbe passend).
