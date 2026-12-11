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

## Zweiter Schritt (9.12.2026): `s2b`, halb verdeckte Steine ausgeblendet

- Generator (Modus `all` und `set`): Zielsteine, die weniger als 70 % sichtbar oder am Bildrand angeschnitten sind
  (weniger als 75 % im Bild), werden aus der Ansicht **entfernt**, statt unmarkiert oder als falsche Länge markiert
  im Bild zu bleiben. Danach werden die Rahmen der übrigen Steine neu berechnet.
- 6000 neue Bilder (`work/data_s2b`), 50 Epochen ab `s2a`.
- Auf denselben Prüfbildern (`data_s2b`-Validierung): mAP50 **0,834** (s2a: 0,776).
  Längenverwechslung etwa halbiert: 1×8 als 1×6 von 21 auf 10 %, 2×8 als 2×6 von 17 auf 7 %, 2×3 als 2×2 von 16 auf 9 %,
  1×4 als 1×3 von 15 auf 9 % (jeweils auf den eigenen Prüfbildern; die von s2a enthielten noch halb verdeckte Steine,
  der Vergleich ist deshalb etwas zu günstig für s2b).
- Echte Fotos, Form 2×4 plus Farbe Rot: bei 0,5 **34/38**, 4 falsch (s2a 33/38, 5; Runde 4 33/38, 2);
  bei 0,4 37/38, 5 falsch.

## Nächste Schritte

1. Andere Formen an echten Fotos messen: Dafür braucht es beschriftete Fotos mit gemischten Steinen
   (Jan: ein paar Fotos von ausgebreiteten Grundsteinen, verschiedene Farben).
2. Längenverwechslung: mit `s2b` etwa halbiert (siehe oben); weiter mit mehr Bildern oder `yolo11s` statt `yolo11n`.
3. Farbliste: die häufigen Farben (Rot, Gelb, Blau, Grün, Schwarz, Weiß, Hell-/Dunkelgrau, Braun, Orange, Beige)
   aus den Pixeln bestimmen und an echten Fotos prüfen.
4. App: Anleitung 1 (eigene kleine Bauanleitung mit den 11 Formen) als Teileliste, Live-Bild markiert nur
   fehlende Teile (Form und Farbe passend).

## Erste echte Anleitung: Set 71780 „Kai's Ninja Race Car EVO“ (ab 9.12.2026)

Jan hat 71780 als erste Anleitung gewählt. Teileliste von BrickLink (lokal `work/sets/71780-1.tsv`):
42 Teilearten, 90 Teile, dazu eine Minifigur. **Keiner** der 11 Grundsteine kommt darin vor. Das Set besteht aus
Platten, Schrägen, Keilen, Halterungen und Technic-Kleinteilen.

- **Geometrie aus LDraw** (library.ldraw.org, `complete.zip` vom 29.11.2026, 130,7 MB, CC BY 4.0, entpackt nach
  `work/ldraw`). `tools/ldraw2mesh.py` macht daraus Dreiecksnetze in mm (`gen/ldraw/*.bin` + `index.json`,
  nicht im Repo; neu erzeugen mit dem Aufruf unten). Farben und Kantenlinien werden ignoriert, beide Seiten gezeichnet.
- **Generator-Modus `MODE=set`:** 16 Zielklassen aus den größeren Teilen (`SET_CLASSES` in `gen/scene.js`):
  Fahrzeug-Grundplatte 28324, Windschutzscheibe 23448 (immer durchsichtig), Platten 3031/3020/3710,
  Keilplatte 43719, Keil 3×2 (6564 und 6565 als eine Klasse, weil das Training Bilder spiegelt), Stufenkeil 66955,
  Bögen 93606/93273/15068/37352, Platte 2×4 mit Löchern 26599, runder Stein 2×2 mit Pinlöchern 17485,
  Platte 2×2 mit seitlichen Noppen 99206, Stein 1×2×1⅔ mit seitlichen Noppen 22885.
  Die übrigen Kleinteile des Sets (Pins, Achsen, Clips, Schwerter …) liegen als unmarkierte Störteile im Haufen,
  dazu die handgebauten Teile ohne die gleich aussehenden (p1x4, p2x4, p4x4, r2x2).
- Fehlt in LDraw: Rad 2148 (37 mm, 5 Speichen). Räder sind im Haufen ohnehin leicht zu sehen.
- Kleinteile (Pins, runde 1×1, Clips) sucht man anfangs noch selbst. Sie kommen, wenn die großen Teile sitzen.

```
python tools/ldraw2mesh.py work/ldraw gen/ldraw 28324 23448 3031 3020 3710 43719 6564 6565 66955 93606 93273 15068 26599 17485 99206 37352 22885 3023 4073 3673 32556 4519 6553 99780 28802 30383 11477 61409 2432 2412b 44861 4085c 18654 15461 32064 3829c01 32952 21459 76919 62462
cd gen && MODE=set GPU=1 HEADLESS=1 node run.cjs ../work/data_set1 50001 1000 4 6
```

### Erstes Set-Modell `set1a` (9.12.2026)

- 6000 Bilder (`work/data_set1`), 50 Epochen ab `s2b` (Kopf mit 16 statt 11 Klassen neu), RTX 2070, zusammen etwa 50 min.
  Modell nur lokal: `work/runs/set1a/weights/best.pt`, `work/models/set1a.onnx`.
- Gerenderte Prüfbilder: mAP50 **0,77** über alle 16 Klassen.

  | sehr gut (mAP50 ≥ 0,9) | mittel (0,7–0,9) | schwach (< 0,7) |
  |---|---|---|
  | Grundplatte 0,98, Scheibe 0,97, Platte 4×4 0,94, rund 2×2 0,93, Stufenkeil 0,91 | Platte 2×4 mit Löchern 0,88, Keil 3×2 0,81, Keilplatte 0,81, Bogen 4×2 0,76, Bogen 4×1 0,73 | Stein 1×2 seitl. 0,69, Platte 2×4 0,65, Platte 2×2 seitl. 0,61, Platte 1×4 0,59, Bogen 2×2 0,57, Bogen 1×2 0,50 |

  Häufigste Verwechslungen: Bogen 2×2 als Bogen 1×2 (13 %), Stein 1×2 mit seitl. Noppen als Platte 2×2 mit seitl.
  Noppen (10 %), Platte 2×4 als Platte 2×4 mit Löchern (7 %). Die schwachen Klassen sind die kleinen und flachen
  Teile; viele davon werden eher übersehen als verwechselt.
- **Noch nicht an echten Fotos gemessen.** Dafür braucht es Fotos von Jans Set 71780 (Teile ausgebreitet und im
  Haufen), die dann beschriftet werden wie `work/real2`.

### Zweites Set-Modell `set1b` (9.12.2026)

- Weitere 6000 Bilder (Seeds 60001–61000) zu `work/data_set1` (jetzt 12000, Validierung 1200 Bilder),
  80 Epochen ab `set1a`.
- Fairer Vergleich auf derselben Validierung: mAP50 **0,861** (`set1a`: 0,756). Alle 16 Klassen besser.
- Je Klasse (mAP50): Grundplatte 1,00, Scheibe 0,99, Stufenkeil 0,96, Rundstein 0,96, Platte 4×4 0,95,
  Platte 2×4 mit Loch 0,92, Keilplatte 0,90, Keil 3×2 0,88, Bogen 4×2 0,88, Bogen 4×1 0,84, Stein 1×2 seitlich 0,84,
  Platte 2×2 seitlich 0,79, Platte 2×4 0,75, Platte 1×4 0,73, Bogen 2×2 0,71, Bogen 1×2 0,68.
- Schwach bleiben flache Platten und die kleinen Bögen. Nächster Hebel: echte Fotos von 71780.
- In der App als `app/model_71780.json` (source `set1b`).

### App: Set-Modus (9.12.2026)

- Oben in der App: „Roter 2×4“ oder „Set 71780 · Kais Ninja-Rennwagen“. Die Wahl wird im Browser gespeichert.
- Set-Modus lädt `app/model_71780.json` (Export mit `python tools/export.py <best.pt> 512 model_71780.json`,
  Klassen kommen aus dem Modell), zeigt die Teileliste mit Farbe, Anzahl und Teilenummer und schreibt den
  Kurznamen unter jede Markierung.
- **Abhaken:** Der Knopf je Teil zählt 0/4 → 1/4 → … weiter; volle Teile werden nicht mehr markiert.
  Stand bleibt im Browser (localStorage), „Alles zurücksetzen“ löscht ihn.
- **Farbe prüfen** (an, abschaltbar): Die Mitte des Rahmens muss zur Farbe aus der Teileliste passen
  (einfache HSV-Regeln für Rot, Schwarz, Hellorange, Hellgrau, Beige; Scheibe ohne Prüfung). Auf einem gerenderten
  Prüfbild mit Teilen in Zufallsfarben (25 Zielteile): mit `set1b` 21 Treffer ohne, 9 mit Farbprüfung. An echten Fotos und Kunstlicht noch nicht geprüft.
- Getestet lokal (Playwright, WASM): Umschalten, Bild, Abhaken, Live, Neuladen, keine Fehler.

### Mittlere Teile: Modell `set2a` mit 28 Teilearten (9.12.2026)

- Neu als Klassen: Halter 1×4 (28802), Klinge (76919), Katana (21459), Technic-Verbinder 3L (15461),
  Lenkrad (3829c01), Stein 1×1 seitlich (32952), Technikstein 1×2 (32064), Rundverbinder (62462), Bogen 2×1 (11477),
  Gitterschräge (61409), Platte 1×2 (3023), Winkel 1×2 (99780). Teileliste in der App: 28 Arten, 54 Teile.
- Noch nicht: Pins, Achsen, 1×1-Rundplatten, Clips, Fliesen (kommen mit der Lupe).
- Generator: Waffen zur Hälfte perlgold mit Metallglanz; handgebaute Platte 1×2 nicht mehr als unbeschrifteter Verwechsler.
- Daten `work/data_set2` (12000 Bilder, Seeds 70001–72000), 80 Epochen ab `set1b`, mAP50 0,80 über alle 28.
- Die alten 16 Klassen auf der `set1`-Validierung: 0,866 (`set1b`: 0,861), also nicht schlechter geworden.
- Neue Klassen (mAP50): Klinge 0,94, Verbinder 0,86, Rundverbinder 0,83, Halter 0,82, Lenkrad 0,81, Katana 0,78,
  Technikstein 0,76, Gitterschräge 0,69, Stein 1×1 seitlich 0,68, Winkel 0,62, Bogen 2×1 0,55, **Platte 1×2 0,34**.
  Die Platte 1×2 ist zu unauffällig; die Farbprüfung (Rotbraun) hilft etwas, sicher ist sie nicht.

### App: Teile zählen per Kamera (9.12.2026)

- Knopf „Gefundene Teile zählen“ (bzw. „Zählen“ im Live-Bild): Teil nah in den gestrichelten Rahmen in der Bildmitte halten.
  Größter sicherer Treffer in der Mitte (mind. 2,5 % der Bildfläche, Sicherheit ≥ 50 %), 0,9 s ruhig → +1 in der Teileliste,
  Vibration, Meldung mit „Rückgängig“. Ist das Teil schon komplett: Hinweis „wird nicht mehr gebraucht“.
- Doppelzählung: dasselbe Teil zählt erst wieder, wenn 0,7 s nichts im Rahmen war; ein anderes Teil sofort.
- Getestet mit künstlichem Kamerabild (gehaltene Scheibe): zählen, rückgängig, erneut, „schon alle“. Mit echter Hand ungetestet.
- Namensschilder dicht beieinanderliegender Treffer rutschen jetzt untereinander statt sich zu überdecken.

### Echte Fotos: Fehlalarme im Haufen (9.12.2026 abends)

- Jans Handytest: im echten Haufen fast nur falsche Treffer (Scheibe auf allem Durchsichtigen, Keile/Bögen auf fremden Teilen).
- Neuer Prüfsatz `work/real3`: 65 Fotos von Jan (Haufen auf Teppich, in der Klarsicht-Kiste, sortierte Kisten), nur lokal.
- `tools/evalfalse.py` zählt, wie viele Set-Teile ein Modell auf solchen Fotos meldet (App-Kachelung, Schwellen 65 %/85 %),
  mit `COL=1` wie in der App mit Farbprüfung, und schreibt einen Kontaktbogen der Treffer zum Ansehen.
- `set2a` auf `real3`: ohne Farbprüfung 8,2 Treffer pro Foto, mit Farbprüfung 1,9 – fast alle falsch
  (Ausnahme: echte Gold-Klingen in Jans Gold-Kiste).
- Generator `MODE=set` (für `set2b`): 94 weitere LDraw-Teile (`gen/ldraw_parts.txt`) als unbeschriftete Störteile, durchsichtige
  Kistenwände und Kuppeln (im ID-Pass ausgeblendet), mehr durchsichtige und weiße runde Nicht-Ziele.

### Prüfung mit Brickognize (9.12.2026)

- Brickognize (brickognize.com, Piotr Rybak) erkennt ein einzelnes Teil auf einem Bild (rund 85 000 Teile), kostenlos für
  private Nutzung, nur als Dienst im Netz (`https://api.brickognize.com/predict/parts/`, CORS offen). Ein ganzes Haufenfoto
  taugt nicht: es nennt nur das größte Teil.
- Test mit 20 Ausschnitten aus `real3` (Kandidaten von `set2a`): rund 15–17 nach Augenschein richtig benannt (bis zur
  Druckvariante, z. B. 66955pb006), je ~0,5 s. Von 20 vermeintlichen Set-Teilen hätte es genau die 3 echten bestätigt.
  Ausschnitte und Antworten: `work/brickognize_test`.
- App (Set-Modus, Schalter „Mit Brickognize prüfen“, an): Foto → lokales Modell liefert bis zu 40 Kandidaten ab 30 %
  (nach lokaler Farbprüfung) → je Ausschnitt eine Anfrage (4 parallel) → nur Teile, deren Nummer (ohne Druck-Suffix, plus
  andere Formen wie 2436b für 28802) auf der Teileliste steht und deren Farbe passt, werden markiert. Brickognizes eigener
  Rahmen ersetzt den Kandidatenrahmen; doppelte Treffer desselben Teils werden zusammengefasst.
  Zwei echte Fotos: 11 bzw. 16 Kandidaten → 1 Stufenkeil (der echte) bzw. 3 Klingen (Gold-Kiste), je ~3 s.
- Zählen: das lokale Modell merkt nur „es wird etwas gehalten“; Brickognize prüft den ganzen Rahmen in der Bildmitte und nimmt
  das größte Teil darin. Antippen des Bildes prüft sofort. Meldungen: gezählt / „Gehört nicht zum Set“ / „…, aber falsche Farbe“ /
  „Nicht sicher erkannt“ (ohne Brickognizes englische Teilenamen). Ohne Internet: Foto zeigt Treffer ohne Prüfung, Zählen zählt nach dem lokalen Modell.
- Live-Bild bleibt lokal (zu langsam für Anfragen je Bild).


### set2b: Training mit Störteilen und Glas (9.12.2026 nachts)

- 12 000 Bilder `MODE=set` mit dem neuen Generator (94 LDraw-Störteile, Kistenwände, Kuppeln), Start von `set2a`, 60 Epochen.
- Echte Fotos `real3` (65 Stück, `tools/evalfalse.py`), Set-Teile-Meldungen pro Foto:

  | Modell | ohne Farbprüfung | mit Farbprüfung (wie App) |
  |---|---|---|
  | set2a | 8,23 | 1,94 |
  | set2b | 7,09 | 2,05 |

  Die Windschutzscheibe wird ohne Farbprüfung viel seltener gemeldet (80 → 31), mit Farbprüfung bleibt es gleich.
- Mit Brickognize an drei Fotos mit echten Set-Teilen: beide finden Stufenkeil, drei Klingen und Lochplatte; set2b meldet
  zusätzlich einen roten Stufenkeil (oben links in `PXL_20261209_201732145.jpg`, nicht sicher bestätigt).

### Teilebilder, Brickognize im Live-Bild (10.12.2026)

- Jans Handytest (Live-Bild, nur lokales Modell): echte Treffer (Stufenkeil mit Flammen, Gold-Klingen, Technikstein) neben klaren
  Fehlern (Keil 3×2 auf rotem Stein, Rundstein auf braunem Teil, Doppelbogen auf gelbem Bogen). Wunsch: in der Liste ein Bild
  des Teils, „sonst weiß man nicht, wonach man suchen muss“; lange Namen liefen auf dem Handy aus dem Bild.
- `gen/partpic.cjs` rendert aus den LDraw-Formen je Set-Teil ein WebP (192 px, Set-Farbe, Ansicht von vorn rechts oben,
  Kanten betont) nach `app/parts/<nr>.webp` (28 Bilder, zusammen ~170 KB). Bilder in der Teileliste (statt Farbquadrat),
  in den Trefferkarten und am Namensschild der Rahmen (Foto, Live, Zählen). Namen brechen um statt abgeschnitten zu werden.
- Live-Bild mit Brickognize (Schalter wie bei Foto): jeder neue Kandidat ab 35 % wird einmal angefragt (2 gleichzeitig, höchstens
  2 neue pro Sekunde, bei „nicht sicher“ ein zweiter Versuch), gezeigt wird nur Bestätigtes. Antworten werden für dieselbe Stelle
  2,5 s wiederverwendet, weil die lokale Vermutung auf einem Teil zwischen Klassen springt. Statuszeile: „Brickognize bestätigt/gefragt“.
  Nach 3 Fehlern in Folge zeigt das Live-Bild wieder die lokalen Treffer.
  Test (Schwenk über Jans Gold-Foto, 14 s): 28 Anfragen, gezeigt nur die echten Klingen.
- Farbprüfung Rot strenger (Farbton < 13° oder > 338°, Sättigung > 0,5, Helligkeit > 0,3): warm beleuchtetes Rotbraun lief als Rot durch.

### Zählen: Vibration und Animation (10.12.2026)

- Jans Wunsch: richtiges Teil in der Hand → Vibration und eine Animation „wird weggepackt“; falsches Teil → rotes Ausrufezeichen
  („zurück in die Kiste“).
- Richtig: 120 ms Vibration, das gerenderte Teilebild erscheint mit grünem Haken und fliegt in eine Kiste, die kurz wackelt;
  „Rückgängig“ erscheint erst danach. Falsch (nicht im Set / falsche Farbe): drei kurze Vibrationen, der Kamera-Ausschnitt mit
  rotem „!“, wackelt. Schon komplett: oranges „!“ („wird nicht mehr gebraucht“). Nicht erkannt: graues „?“, keine Vibration.
  Mit „weniger Bewegung“ (Systemeinstellung) ohne Flug und Wackeln.
- Auslöser mit Brickognize: (1) das lokale Modell sieht etwas in der Bildmitte (Schwelle beim Zählen 0,2 statt 0,35, Brickognize
  prüft ja); (2) neu: ein neues Bild im Rahmen, das 0,8 s still bleibt (24×24-Graubild, Abstand zum letzten geprüften Bild und
  zum leeren Start-Hintergrund) – das lokale Modell übersah große Nahaufnahmen. Von selbst ausgelöst wird „falsch“ nur bei
  Brickognize-Sicherheit ≥ 65 %, „nicht erkannt“ gar nicht. Ist Brickognize beim ganzen Rahmen unsicher, zweiter Versuch mit
  dem engen Kasten des lokalen Modells (nur eine Bestätigung wird übernommen).
- Live-Leiste auf schmalen Bildschirmen in einer Reihe statt drei volle Breiten übereinander (verdeckten das Bild).
- Test (Hoch- und Querformat, Video aus Jans Fotos): Stufenkeil gezählt 1/2 → Gitter „Falsches Teil“ → Stufenkeil 2/2 komplett →
  Stufenkeil „schon alle 2“; leerer Hintergrund ohne Meldung.

### Erkenner „irgendein Teil“ teil1 (10.12.2026)

- Eine Klasse „Teil“, Start von set2b, 40 Epochen auf `work/data_teil` (6000 Renderbilder `MODE=any` + 2933 Danziger Fotos,
  Hardlinks). Eigene Prüfmenge: mAP50 0,897, mAP50-95 0,752.
- Auf Jans Fotos (Augenschein, 6 Bilder, 1024 px, ab 30 %): ausgebreitete Teile auf dem Teppich sehr gut (180 Rahmen, fast
  jedes Teil), lockerer Haufen ordentlich (25–40), aber dichte einfarbige Haufen (Gold-Kiste: 1) und Fotos durch die
  Klarsicht-Kiste (5–8) schwach; der Stufenkeil mit Flammen wurde übersehen (das Set-Modell findet ihn).
- Noch nicht in der App. Idee: Kandidaten = Set-Modell ∪ („irgendein Teil“ in einer Set-Farbe), dann Brickognize.
- Live-Bild: nach 3 Brickognize-Fehlern in Folge 15 s Pause mit lokalen Treffern („nicht erreichbar, neuer Versuch gleich“),
  danach wieder Prüfung (vorher blieb das Live-Bild bis zum Neustart ohne Prüfung). Test mit 8 s künstlichem Ausfall: erholt sich.

### Wie viele Set-Teile übersieht die App? (`tools/recall.py`, 10.12.2026)

Kandidaten wie in der App (Set-Modell set2a ab 30 %, Farbprüfung, höchstens 40) plus alle Rahmen des Erkenners teil1 (ab 25 %)
in einer Set-Farbe, höchstens 60 nach Größe. Jeder Ausschnitt geht an Brickognize (gedrosselt auf 1/s, Antworten im Zwischenspeicher
`work/recallN/brickognize_cache.json`). Ein Ausschnitt zählt als echtes Set-Teil, wenn Brickognize ein Teil der Liste mit ≥ 50 %
und passender Farbe nennt. Es gibt keine vollständigen Labels: Teile, die keiner der beiden Wege vorschlägt, fehlen auch hier.

| Fotos | Anfragen | echte Set-Teile | über Set-Modell (App heute) | nur über teil1 |
|---|---|---|---|---|
| 8 aus real3 (`work/recall1`) | 329 | 5 | 3 (76919, 66955 ×2) | 2 (28802, 3020) |
| 8 weitere (`work/recall2`) | 343 | 9 | 4 (61409, 37352, 15068, 76919) | 5 (6564/6565 ×2, 3020 ×2, 15068); 6564 auf 062650067 sieht nach Augenschein falsch aus |

- 3020 (schwarze Platte 2×4): Set-Modell sieht dort nichts, teil1 auf Platz 8 nach Größe (Sicherheit 0,82).
- 28802: Set-Modell hat den Rahmen (59 %), Brickognize erkennt das Teil, nennt aber unsicher Grau (40 %/38 %) → verworfen.
  Der etwas andere teil1-Ausschnitt wird als schwarz erkannt. Platz 43 nach Größe.
- Brickognizes Farburteil ist verlässlich: von 25 wegen Farbe verworfenen Set-Teil-Antworten hatten 23 sichtbar die falsche Farbe
  (weiß, beige, grau statt schwarz/rot). Die Farbregel bleibt.

**Einbauversuch (nicht übernommen):** teil1 als `weights/teil_v2.pt`, in der App bei eingeschalteter Brickognize-Prüfung nach dem
Set-Modell (5 Kacheln à 512), Rahmen in einer Set-Farbe, sortiert nach dem schwächsten Set-Signal an der Stelle (Set-Modell ab 8 %),
höchstens 8 zusätzliche Anfragen. In der Nachrechnung (Python, gleiche Kachelung) lagen 4 der 7 zusätzlichen Funde unter den ersten 8.
In der echten App auf denselben 16 Fotos: **0 zusätzliche Funde** bei etwa 7 Anfragen mehr pro Foto (8 Treffer mit und ohne Zusatz).
Grund: Brickognize antwortet auf leicht verschobene Ausschnitte desselben Teils oft anders (Beispiel 3020 auf …201824643: App-Rahmen
mit 84 % Überlappung zum „Fund“, Brickognize nennt aber das goldene Teil daneben). Die zusätzlichen Funde der Messung waren also
zum Teil glückliche Ausschnitte; das gilt vermutlich auch für einen Teil der Funde über das Set-Modell.
Code liegt in `work/index_mit_teil.html`, Modell in `work/models/model_teil_v2.json` bzw. `teil_v2.pt`.
Folgerung: Mehr Kandidaten bringen wenig, solange die Antwort am Ausschnitt hängt. Ansatzpunkte wären mehrere Ausschnitte je Kandidat
(Rand 5 % und 15 %) oder eine eigene, lokale Prüfung.

### Eigener Prüfer aus den TU-Fotos (`tools/train_cls.py`, `tools/evalcls.py`, 10.12.2026)

- yolo11n-cls, 374 Teile aus „LEGO bricks for training classification network“ (TU Danzig, CC BY 4.0, nur die echten Fotos,
  46 514 / 5 149), Rückgrat von set2b übernommen (kein Download), 20 Epochen, 160 px: auf TU-Prüffotos top-1 0,58, top-5 0,85.
- Auf 564 echten Ausschnitten aus Jans Haufen (Kandidaten der Messung oben, Brickognize als Vergleich): **1 von 325** gleich auf
  Platz 1, 7 unter den ersten 5; keines der 34 Set-Teile erkannt. Unbrauchbar.
- Grund: Die TU-Fotos zeigen ein einzelnes Teil vor weißem/grauem Grund, meist in einer Farbe pro Teil; in Jans Ausschnitten liegt
  ringsum der Haufen. Für einen Offline-Prüfer bräuchte es Lernbilder mit Gewühl drumherum (z. B. freigestellte TU-Teile auf
  Haufen-Hintergründe kleben oder Ausschnitte aus dem Generator).
- Gewichte: `work/runs/cls1/weights/best.pt` (nicht im Repo).

### Ausschnittgröße für Brickognize (`tools/multicrop.py`, `tools/appcands.cjs`, 10.12.2026)

Frage: Hilft es, Brickognize denselben Kandidaten mit anderen Ausschnitten zu zeigen? Grundlage sind die echten Kandidaten der App
(mit `appcands.cjs` aus der App ausgelesen); `multicrop.py` fragt sie mit anderen Rändern erneut (1 Anfrage/s, Cache).

| | Rand 15 % (bisher) | Rand 5 % | Rand 35 % |
|---|---|---|---|
| Stichprobe 1: 16 Fotos der Messung oben, Nachrechnung Python | 9 | **12** | 9 |
| Stichprobe 1, echte App | 7 (163 Anfragen) | **12** (163 Anfragen) | – |
| Stichprobe 2: 17 andere Fotos aus real3 (jedes dritte), echte App | 7 (160 Anfragen) | 7 (194 Anfragen, mit Nachfrage) | – |

Gezählt sind verschiedene Set-Teile je Foto (bestätigt von Brickognize, richtige Farbe).
- Je Kandidat über beide Stichproben: 11 nur mit 5 % bestätigt, 3 nur mit 15 %, 13 mit beiden.
- Alle neu bestätigten Teile im Bild nachgesehen (Katana, Bogen 1×2, Rundstein, Klinge, Stufenkeil): kein zusätzlicher Fehltreffer.
- Schon derselbe Rand mit anders gerechnetem Bild (Python statt Browser) ändert Antworten: 9 statt 7. Ein Teil der Unterschiede ist Zufall.
- Vermuteter Grund für 5 %: Im engen Ausschnitt sieht Brickognize weniger Nachbarteile und nennt seltener das Teil daneben.
- Stichprobe 2 zeigt aber keinen Gewinn (7 und 7). Zusammen 14 → 19 Teile; der echte Vorteil ist also deutlich kleiner als in
  Stichprobe 1, an der die Idee entstand, und mit 33 Fotos nicht sicher belegt. Schaden war keiner zu sehen.
- 35 % bringt nichts zusätzlich; mehrere Ausschnitte je Kandidat (alle Ränder zusammen) fanden in Stichprobe 1 nicht mehr als 5 % allein.

**Übernommen:** Fotoprüfung mit 5 % Rand (`BG.M`). Ist Brickognize unsicher (unter 50 %), fragt die App einmal mit 15 % nach.
In Stichprobe 1 hätte das ein weiteres Teil gebracht (Gitterschräge, sehr kleiner Rahmen). Kosten: etwa 20 % mehr Anfragen.
Ausfall geprüft (Brickognize gesperrt, immer unsicher, unsicher und dann gesperrt): Treffer ohne Prüfung bzw. 0 bestätigt, keine Fehler.
Live-Bild und Zählen bleiben bei 15 %; dort sind die Rahmen ungenauer.
Messdaten: `work/multicrop/` (Kandidaten `app_cands.json`, `app05_cands.json`, `chk15_cands.json`, `chk05_cands.json`).

### Mehr Kandidaten prüfen? (10.12.2026 nachmittags, 33 Fotos: die 16 oben plus Stichprobe 2)

Vergleich in der echten App; Brickognize-Antworten zwischengespeichert, damit gleiche Ausschnitte nicht doppelt gefragt werden
(`appcands.cjs` mit `BGCACHE=…`, neue Anfragen höchstens alle 0,8 s). Ausgangspunkt: 20 verschiedene Set-Teile je Foto, 317 geprüfte Kandidaten.

| Variante | Set-Teile | geprüfte Kandidaten / Anfragen |
|---|---|---|
| bisher (Set-Modell ab 30 %, 5 % Rand) | 20 | 317 |
| plus Erkenner „irgendein Teil“, 8 Ausschnitte je Foto | 21 (Bogen 2×2 auf …201851880) | etwa 300 Anfragen mehr, 14 MB mehr Download |
| Set-Modell ab 15 % | 22 | 563 |
| davon ab 25 % | 22 | etwa 65 mehr (2 je Foto) |

- Der Zusatz-Erkenner bleibt draußen, auch mit engem Ausschnitt.
- Die beiden zusätzlichen Funde des Set-Modells lagen bei 25 % und 27 %, im Bild nachgesehen: Stufenkeil mit Flammendruck am
  Bildrand, Bogen 2×2. Zwischen 15 % und 25 % (181 Kandidaten) kein einziger Fund. **Übernommen: `BG.MIN` 0,25.**
  Die Schwelle ist an denselben Fotos gewählt, an denen gemessen wurde.
- Bei den Testläufen antwortete Brickognize zweimal mit „Too Many Requests“ (HTTP 429). Die Fotoprüfung wartet jetzt in dem Fall
  2 s und fragt einmal nach (mit nachgestellten Antworten geprüft: Ausfall, unsicher, unsicher dann Ausfall, 429).

### Recherche: weitere Lernquellen und Wege zu besserer Erkennung (10.12.2026 abends)

**Datenquellen**
- TU Danzig, schon lokal (`F:\Claude Ki\Steinefinder\Bilder TU`): Klassifikationsfotos mit 447 Teilen (`05 - dataset`), davon
  17 der 28 Set-Teile, aber einzeln vor weißem Grund; dazu die beschrifteten Haufenfotos (`photos/1…29`, für teil1 genutzt).
  Es fehlen 28324, 23448, 6564/6565, 66955, 26599, 37352, 28802, 76919, 21459, 3829c01, 32952 (Stufenkeil, Klinge, Katana, Halter …).
- Hugging Face `pvrancx/legobricks`: 1000 häufige Teile als LDraw-Renderbilder (Apache-2.0, 13 GB). Bringt nichts Neues,
  Renderbilder machen wir selbst.
- Kaggle B200C / B200: 200 Teile, gerendert (64×64), nicht echt. York „Lego Dataset“: gerenderte Einzelsteine.
- Roboflow Universe: viele kleine Projekte mit echten Fotos, aber fast nur Grundsteine (1×2, 2×4 …) als Klassen.
- Keine öffentliche Quelle mit echten Fotos der Ninjago-Sonderteile (Stufenkeil, Klinge, Katana) gefunden.
- Einige Seiten (mostwiedzy.pl, PMC) sperren automatische Abrufe; die Klassenlisten dort sind ungeprüft.

**Wege zu besserer Erkennung**
- Brickognize-Artikel (Vidal u. a., Sensors 2023, 23(4), 1898): Mask R-CNN, Renderbilder mit Blender/Cycles (Physik-Fall,
  PBR-Böden, zufälliges Licht, 20 000 Bilder). Nur Renderbilder: 83 % AP50 in echten Wohnungsszenen; plus **20 echte Fotos**
  zum Nachlernen: 91 %. Bei etwa 20 Fotos ist Schluss, mehr bringt kaum noch etwas. Fehler vor allem bei sich berührenden
  gleichfarbigen Teilen und bei Teilen, die sich nur in der Länge unterscheiden.
- Für uns heißt das: 20–30 echte Fotos mit den Set-Teilen, die Jan schon gefunden hat, in einem kleinen Haufen, verschiedene
  Untergründe und Licht. Beschriften geht leichter als im Artikel, weil Jan weiß, welche Teile drinliegen und das Modell plus
  Brickognize vorschlagen.
- Ohne Jans Zutun: TU-Fotos der 17 vorhandenen Set-Teile freistellen und auf Jans Haufenfotos kleben (Copy-Paste), als
  echt aussehende Lernbilder mit bekannten Rahmen. Messbar ohne Brickognize: Findet das Modell an den bisher bestätigten
  Fundstellen einen Kandidaten?

### Protokoll für die Fehlersuche, Jans Fotos vom 10.12. abends

**Protokoll (Einstellung „Protokoll für die Fehlersuche“, Standard aus):** speichert auf dem Gerät (IndexedDB, höchstens 800
Einträge, älteste fliegen raus): jedes analysierte Foto verkleinert (1024 px) mit allen Kandidaten ab 10 % und dem
Brickognize-Urteil; jede Brickognize-Anfrage mit Ausschnitt (200 px), Rand und Antwort (oder Fehler); im Live-Bild und beim
Zählen alle 4 s ein Bild (640 px) mit den verfolgten Rahmen; jedes Zählergebnis mit Auslöser (Modell, Tipp, Bildwechsel).
„Protokoll teilen“ gibt eine Textdatei (JSON, `steinfinder-protokoll-JJJJMMTT-HHMM.txt`) über das Teilen-Menü weiter, z. B.
in OneDrive; ohne Teilen-Menü wird sie heruntergeladen. Auswerten: `python tools/logview.py <datei> <ordner>` (Bilder mit
Rahmen: grün bestätigt, rot abgelehnt, gelb nicht geprüft; `report.html`).
Getestet mit nachgestellter Handykamera: Foto, 9 s Live, 14 s Zählen → 49 Einträge, 0,7 MB, nach Neuladen bleibt die Einstellung.
Echtes Mitschauen in Echtzeit bräuchte einen Empfänger auf dem PC (offener Port, Zertifikat); erst nach Jans Entscheidung.

**Jans 21 Fotos (`work/real4`, Tisch und Kiste):** Jan berichtete, im Live-Bild sei nur das Katana erkannt worden, der Rest erst
beim Zählen in der Hand. Die Fotoprüfung am PC (gleiche App) findet auf 6 der 21 Fotos Set-Teile, im Bild nachgesehen alle
plausibel: auf dem Tischfoto …200910305 Katana, Bogen 2×2 und Lenkrad (alle drei), in der Kiste der Stufenkeil (4 Fotos),
Bogen 1×2 (2) und die orange Platte 4×4. Das Foto (2048 px, 5 Kacheln) ist also deutlich stärker als das Live-Bild
(Video 1280×720, ohne WebGPU nur 1 Durchgang, Brickognize erst ab 35 %, 15 % Rand). Für den Haufen: Foto oder „Anhalten“.

### Markierungen auffälliger (10.12.2026 abends)

Jan: Die Markierungen hat er im Haufen zum Teil nicht wahrgenommen. Im Handyformat nachgestellt (Kistenfoto …200924468):
gelbe Eckwinkel gehen zwischen gelben und orangen Teilen unter, ein Namensschild lag unter dem Nachbarrahmen („ogen 1×2“),
das Schild am unteren Bildrand fehlte ganz.
- Foto: Bei Treffern wird der Rest des Bildes grau und dunkel (Canvas-Filter, sonst 50 % Abdunkeln), die Treffer bleiben farbig.
- Rahmen: zusätzlich ein durchgehender gelber Rahmen mit dunklem Rand, stärker pulsierender Schein, größere Nummer.
- Namensschilder: tragen die Nummer ihres Rahmens, werden zuletzt gezeichnet, suchen unter, über, rechts, links vom Rahmen
  einen freien Platz (frei von anderen Rahmen und Schildern) und bleiben im Bild.
- Live-Bild: Sind Teile markiert, wird das Video ringsum sanft abgedunkelt (ein- und ausgeblendet, damit es nicht flackert).
  Nur im Ablauftest geprüft (keine Fehler), nicht als Bild.

### Jans erstes echtes Protokoll und die Prüfkarte (10.12.2026, 22:13–22:24)

**Protokoll** (`work/protokoll_2224`, 381 Einträge, Pixel mit WebGPU, Schwelle 75 %): 2 Fotos, ~10 min Live und Zählen,
50 Zählprüfungen, davon 12 gezählt. Auffällig:
- **Antippen beim Zählen prüfte den ganzen Führungsrahmen** (immer dieselbe Box, 367×653 px vom 720×1280-Bild). Lagen mehrere
  Teile darin, nannte Brickognize das größte: angetippt war z. B. das Katana, geantwortet hat es „Brick 1×2×5“ (2454, zweimal),
  „Plate 2×8“, „Brick 2×4“. Das sind die „richtiges Teil angetippt, aber falsch“-Fälle, die Jan beschreibt.
- Platte 1×4 (3710): Form erkannt, Farbe laut Brickognize „Yellow“ statt Hellorange → dreimal „falsche Farbe“, einmal gezählt.
- Die Handy-Erkennung tippt beim Zählen oft auf Windschutzscheibe (23448), Brickognize sieht dann etwas anderes.
- Echte Set-Teile in der Hand wurden zuverlässig gezählt: Stufenkeil, Klinge, Katana, Lenkrad, Halter, Technikstein, Bogen 2×2.

**Änderungen** (Jans Wunsch: markiertes Teil antippen, sehen was die App meint, selbst entscheiden; Hand-Zählen zurücknehmen):
- **Prüfkarte**: Antippen eines markierten Teils (Foto, Trefferliste oder Live-Bild) zeigt das Teil im Bild neben dem Bild des
  Set-Teils, Name, Farbe, Nummer, wie viele schon gefunden, und was Brickognize gesagt hat. „Richtig“ zählt (wie beim Zählen,
  mit Rückgängig) und nimmt die Markierung weg, „Falsch“ nimmt nur die Markierung weg (im Live-Bild 20 s für diese Stelle).
- **Antippen einer unmarkierten Stelle** (Foto und Live, mit Brickognize): Brickognize prüft genau diese Stelle (kleinster
  Kandidat unter dem Finger, sonst ein Quadrat); ein Set-Teil öffnet die Prüfkarte, sonst kommt „Brickognize: … gehört nicht
  zum Set“.
- **Zählen**: Antippen prüft die Stelle unter dem Finger statt des ganzen Rahmens. Passt die Form, aber nicht die Farbe,
  entscheidet Jan auf der Prüfkarte statt automatisch „falsch“. Bei „falsches Teil“ steht dabei, was Brickognize gesehen hat.
  Das automatische Zählen beim Hinhalten bleibt, ist aber nicht mehr der Hauptweg.
- Jedes Urteil kommt mit Bild ins Protokoll (`type: urteil`): Jans Entscheidungen sind beschriftete Fotos für späteres Training.
- **Teileliste vollständig**: die 12 fehlenden Teilearten der BrickLink-Liste (Rad 2148, Gelenkplatte 30383, Rundplatte 1×1
  4073, Pins 3673/32556, Hebelverbinder 6553, Griff-Fliese 2432, Gitterfliese 2412b, Clipplatten 44861/4085d, Lochring 18654,
  Achse 3L 4519), jetzt 40 Einträge (6564/6565 zusammen) mit 89 Teilen. Das Handy-Modell kennt sie nicht; sie werden nur über
  Brickognize erkannt (Kandidat oder angetippte Stelle), in der Liste steht „nur über Brickognize“. Bilder mit
  `gen/partpic.cjs … <teile>` (neu: Teileauswahl, Farbe Gelb, 4085d mit der LDraw-Form 4085c); das Rad fehlt in LDraw und ist
  gezeichnet. Auf Jans 21 Fotos ändert das nichts an den Treffern (gleiche Ergebnisse).
- Getestet im Handyformat (Foto, Trefferliste, freie Stelle, Live, Zählen; Protokoll, Brickognize-Ausfälle): keine Fehler.

### Jans Einsatz mit der Prüfkarte (10.12.2026, 22:59–23:08) und Änderungen in der Nacht

**Protokolle** `steinfinder-protokoll-20261210-2303.txt` und `-2308.txt` (überlappen, zusammengeführt in
`work/protokoll_2308/merged.json`): App-Stand `10.12.2026-2`, nur Live-Bild, 9 Minuten.
- **12 Urteile auf der Prüfkarte, alle „Richtig“**, alle im Bild nachgesehen und plausibel: Klinge 2×, Platte 2×4 4×,
  Katana 2×, Bogen 1×2, Lenkrad, Halter, Technikstein. „Falsch“ wurde nie gewählt: was markiert war, stimmte.
- 550 automatische Brickognize-Anfragen im Live-Bild (140 unsicher), häufigste Antworten: Platte 2×4 (Set), Keilplatte 4859
  (nicht Set, das Modell meint 43719), Platten 2×3/2×2 (nicht Set). Die Keilplatte hat Jan selbst kurz für das Set-Teil
  gehalten; die Formen 43719 und 4859 unterscheiden sich nur in der Länge (gerendert verglichen), Brickognize lag richtig.
- 16 angetippte freie Stellen: 6 davon verwackelt (das Antippen bewegt das Handy). Bei einer gehaltenen Platte war das
  abgefragte Quadrat (20 % der Bildbreite) kleiner als das Teil; Brickognize sah nur einen Teil und sagte 2×3 bzw. 2×2.
  Erst ein scharfes, ganzes Bild ergab 3020.

**Änderungen (Commit 7a224c2, lokal):**
- Antippen im Live-Bild und beim Zählen: die App nimmt das schärfste von 4 Bildern kurz nach dem Tippen (Laplace-Varianz der
  Stelle). Ein Schärfe-Grenzwert allein taugt nicht: ein dünnes Katana in der Hand war „unscharf“ (6) und wurde trotzdem erkannt.
- Freie Stelle: Quadrat 30 % statt 20 %; ragt das von Brickognize gefundene Teil aus dem Ausschnitt, wird mit größerem Ausschnitt
  um das Teil nochmal gefragt.
- Ist Brickognizes zweite oder dritte Vermutung ein Set-Teil (in den Protokollen 17 von 608 Antworten), zeigt die Prüfkarte
  nach dem Antippen dieses Teil mit dem Hinweis „Brickognize ist unsicher“; Jan entscheidet.
- Zählen: dasselbe Teil innerhalb von 4 s wird nicht doppelt gezählt (Antippen direkt nach dem automatischen Zählen).
- Protokoll: Bild alle 2 s mit 960 px (statt 4 s, 640 px), Brickognize-Ausschnitte 320 px, Fotos 2048 px, bis 3000 Einträge.
  Etwa 3 MB pro Minute Live-Bild. `tools/logview.py` zeigt jetzt auch die Urteile mit Bild.

### Nachtraining mit echten Bildern (Nacht 10./11.12.2026)

Bisher lernte das Modell nur aus Renderbildern (`work/data_set2`, 12 000 Bilder). Jetzt kommen Jans echte Bilder dazu.

**Echte Bilder mit Brickognize-Urteil** (`tools/protokoll2train.py`):
- Quellen: Live- und Zählbilder aus den Protokollen (2224, 2303/2308) und die Fotos aus `real`, `real1`, `real2`, `real3`
  (dazu 61 Fotos neu durch die App mit Brickognize geprüft: `work/multicrop/more_cands.json`, `more2_cands.json`).
  `real4` (21 Fotos) bleibt draußen, daran wird verglichen.
- Was Brickognize als Set-Teil bestätigt hat, wird beschriftet. Was es abgelehnt hat („nicht im Set“), bleibt als
  Hintergrund im Bild: genau dort hat sich das Modell bisher geirrt. Kandidaten ohne klares Urteil werden mit einer
  einheitlichen Farbe übermalt, damit sie weder als Teil noch als Hintergrund gelernt werden. Bilder, die zu mehr als 40 %
  übermalt wären, fallen weg.
- Schwachstelle: Set-Teile, die das Modell gar nicht vorgeschlagen hat, sind unbeschriftet und gelten damit als
  Hintergrund. Variante B übermalt deshalb zusätzlich alle sicheren Vermutungen des alten Modells (≥ 0,3) ohne Urteil.
- Ergebnis A: 612 Bilder (mit Ausschnitten wie in der App), 255 bestätigte Teile (Klinge 38, Stufenkeil 12, Platte 2×4 11 …),
  1921 abgelehnte Stellen. Variante B: 474 Bilder.

**Eingeklebte echte Teilfotos** (`tools/copypaste.py`, Empfehlung aus der Recherche oben):
- 16 der 28 Set-Formen gibt es als echte Fotos der TU Danzig (einzeln vor hellem Grund). Das Teil wird gegen die
  Hintergrundfarbe ausgeschnitten (Otsu, größte Fläche, Löcher gefüllt), zerfranste oder randberührende Ausschnitte fallen weg
  (je Form bis 60 Ausschnitte, 62462 nur 19). Weiße Teile auf weißem Grund lassen sich so nicht ausschneiden.
- Eingeklebt in Jans Bilder (dieselben wie oben), gedreht, mit weichem Rand, Schatten, angepasster Helligkeit und Rauschen,
  bei Live-Bildern etwas unscharf. Die Größe kommt aus bestätigten Teilen im Bild (Noppenmaß), sonst aus der typischen Größe
  der abgelehnten Kandidaten (etwa 2–3 Noppen). Nicht auf übermalte Flächen oder leeren Tisch.
- 1836 Bilder (A) bzw. 1422 (B), je Form 90–170 eingeklebte Teile.

**Training** (`tools/train.py` kann jetzt `--extra DIR:N` und `--fraction`): Start vom App-Modell set2a, 40 % der
Renderbilder, echte Bilder 3-fach, eingeklebte 1-fach, 30 Durchläufe. set3a = Variante A, set3b = Variante B.

**Ergebnisse an den 21 zurückgehaltenen Fotos (`work/real4`, App mit Brickognize, `tools/compare_cands.py`):**

| Modell | Set-Teile bestätigt | Brickognize-Anfragen | abgelehnte Stellen vorgeschlagen (offline, ab 0,05) |
|---|---|---|---|
| set2a (bisher) | 10 | 189 | 145 von 145 |
| set3a, Rohwerte | 8 | 15 | 31 |
| set3a, Werte angepasst (γ 0,463) | 9 | 47 | – |
| set3b, Werte angepasst (γ 0,602) | **10** | **85** | 81 |
| set3c (wie B, 3 Minuten Live-Bilder zurückgehalten, γ 0,602) | – | – | 111 von 177, nur 7 Teile offline |
| set3d (alle Renderbilder statt 40 %, echte 2-fach, γ 0,602) | 9 (1 neues, 2 verloren) | 111 | 109 von 177 |

- Die nachtrainierten Modelle sind vorsichtiger: Ihre Werte liegen insgesamt niedriger, deshalb fanden sie mit den Schwellen
  der App (z. B. Brickognize ab 0,25) weniger. Die Reihenfolge stimmt aber: bei gleicher Trefferzahl schlagen sie viel weniger
  falsche Stellen vor. Neu in der App: Das Modell-JSON kann `gamma` enthalten, die App rechnet dann `s^gamma` (unter 0,02
  verworfen), damit alle Schwellen der App gleich bleiben. Ohne `gamma` ändert sich nichts.
- γ ist so gewählt, dass die Schwelle, an der das neue Modell offline so viele bestätigte Teile findet wie set2a (0,05 bzw. 0,1),
  auf 0,25 abgebildet wird.
- set3a verlor einen roten Bogen 2×2, den set2a fand: In den Trainingsbildern liegen Set-Teile ohne Beschriftung (nie vorgeschlagen
  oder nie geprüft) und wurden als Hintergrund gelernt. set3b übermalt die sicheren Vermutungen des alten Modells ohne Urteil und
  behält alle 10 Teile.
- Die Vergleichsmenge ist klein (10 bestätigte Teile). Sicher ist der Rückgang der Fehlvorschläge; ob das neue Modell Teile
  findet, die set2a nie vorgeschlagen hat, zeigt erst der Einsatz.

**Weitere Läufe und Entscheidung (11.12.2026, nachts):**
- Zwischen zwei Läufen mit fast gleichen Daten schwankt das Ergebnis deutlich (set3b 10 Teile, set3c offline nur 7).
  Bei 10 bestätigten Teilen in der Vergleichsmenge ist ein Teil mehr oder weniger Zufall; sicher und in allen Läufen gleich
  ist nur: die nachtrainierten Modelle schlagen 40–60 % weniger falsche Stellen vor.
- Schwäche aller nachtrainierten Modelle: ein nah gehaltener roter Stufenkeil (Bild füllend) bekommt viel niedrigere Werte
  (set2a 0,9; set3b 0,12–0,35; set3d 0,15–0,24). Mit γ liegt er in der App noch über der Brickognize-Schwelle.
- Live-Vergleich an den zurückgehaltenen Minuten 22:05–22:07 UTC (`tools/live_eval.py`, 18 Bilder, 3 bestätigte Teile,
  27 abgelehnte Stellen): set2a schlägt ab 0,25 14 abgelehnte Stellen vor, set3c 5, set3d 2; gefunden wird je 1 der 3 Teile
  (die Rahmen der Live-Spuren hinken dem Bild hinterher). Sehr kleine Menge.
- **Entscheidung:** set3b kommt als zweites Modell in die App (`app/model_71780_neu.json`, mit `gamma` 0,602), das bisherige
  set2a bleibt Standard. Einstellung „Neues Modell testen“ schaltet um (bleibt gespeichert, Protokoll vermerkt `model`).
  So zeigt Jans Einsatz am echten Haufen, ob das neue Modell besser ist; erst dann wird es Standard.
- Geprüft: Umschalten, Foto mit beiden Modellen, Neuladen, Live-Bild, Protokoll, Prüfkarte, keine Fehler.
