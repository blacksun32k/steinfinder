# Ausbaustufe B: Detektor für „irgendein Teil“ (Stand 9. Dezember 2026)

Die Idee: Ein Detektor kennt nur eine Klasse, „teil“. Er sagt, *wo* Teile liegen, nicht *welche*. Eine zweite Stufe bestimmt
dann für jeden Ausschnitt, welches Teil es ist. Heute ist das Brickognize (siehe [`STUFE2.md`](STUFE2.md)), später soll es eine
lokale Ähnlichkeitssuche (Embeddings) werden.

Vorteil: Der Detektor hängt nicht am Set. Er muss nicht neu lernen, wenn eine andere Anleitung gewählt wird. Er liefert
auch die Teile, die ein Set-Modell gar nicht erst vorschlägt.

## Daten

| Datensatz | Inhalt | Lernen / Prüfen |
|---|---|---|
| `work/data_any` | Renderbilder, Generator `MODE=any` (Seeds 70001–70600): jedes Teil ist Ziel, eine Klasse; LDraw-Teile und die 11 Grundsteine gemischt; 149 155 Rahmen | 3240 / 360 |
| `work/data_gd` | echte Fotos „Tagged images with LEGO bricks“ (TU Danzig, siehe unten), 4780 Rahmen, meist 1–3 Teile auf vielen Untergründen | 2512 / 421 |
| `work/data_anymix` | beides zusammen (Hardlinks) | 5752 / 781 |

Die Aufteilung der Danziger Fotos ist fest: `md5(Dateiname) % 100 < 15` kommt in die Prüfung.

Nachbauen:

```bash
# Renderbilder (MODE=any)
(cd gen && MODE=any node run.cjs ../work/data_any 70001 600 4 6)   # 600 Haufen × 6 Ansichten
# Danziger Fotos aus dem Zip (2933 Fotos, VOC-Rahmen → YOLO, längste Seite 1280 px)
python tools/gdansk.py "work/ext/gdansk_tagged/tagged1.zip" work/data_gd 1280
# Lernen
python tools/train.py --data work/data_any    --name any_syn --init weights/rot2x4_v4.pt --names teil --hours 1.5 --epochs 20
python tools/train.py --data work/data_anymix --name any_mix --init work/runs/any_syn/weights/best.pt --names teil --hours 1.2 --epochs 15
```

Beide Läufe auf der CPU in der Cloud: `any_syn` 13 Epochen in 1,5 h, `any_mix` 5 Epochen in 1,2 h.

## Ergebnisse

| Modell | gelernt aus | echte Danziger Prüffotos (421) | Renderbilder (360) |
|---|---|---|---|
| `any_syn` | nur Renderbilder | mAP50 0,634 · P 0,61 · R 0,78 | mAP50 0,852 · P 0,83 · R 0,79 |
| `any_mix` = **`weights/teil_v1.pt`** | Renderbilder + echte Fotos | mAP50 **0,963** · P **0,92** · R **0,93** | mAP50 0,855 · P 0,84 · R 0,78 |

- Auf den Renderbildern ändert sich nichts, auf echten Fotos ist der Sprung groß.
- Vorsicht: Die Danziger Prüffotos stammen aus derselben Aufnahmereihe wie die Lernfotos (gleiche Leute, ähnliche Untergründe).
  0,96 ist darum zu optimistisch für fremde Fotos.

Jans 6 Fotos (Haufen auf Teppich, Klarsicht-Kiste; `tools/realtest.py`, App-Kachelung, Schwelle 0,35):

| Foto | `any_syn` | `any_mix` |
|---|---|---|
| 43b2c976 | 142 | 89 |
| 55918bb2 | 161 | 94 |
| 56707a2b | 122 | 54 |
| 6144ea8d | 178 | 159 |
| 89daef0e | 165 | 91 |
| ad970fd9 (großer Haufen) | 197 | 178 |

Nach Augenschein:

- Beide finden alle losen Teile auf dem Teppich, auch kleine (Platte 1×2, Fliese, Bogen).
- `any_syn` zerlegt Teile oft in mehrere Rahmen und setzt ein paar schwache Rahmen auf leeren Teppich. Das ist bei
  `any_mix` fast weg.
- `any_mix` findet in dichtem Gewühl weiter hinten (Kiste im Hintergrund, gebautes Auto) weniger und legt dort manchmal einen
  großen Rahmen über eine ganze Baugruppe.
- Im großen Haufen umrahmen beide fast jedes sichtbare Teil.

Die Zahlen auf Jans Fotos sind nur gezählt, nicht nachgeprüft (dafür fehlen Rahmen für *alle* Teile, `real1`–`real3` sind nur
für Set-Teile bzw. rote 2×4 beschriftet).

## Vorschlag für die App

- **Kandidaten für die Brickognize-Prüfung:** Heute schlägt das Set-Modell die Ausschnitte vor. Was es nicht kennt oder
  übersieht, kommt nie bei Brickognize an. `teil_v1` liefert stattdessen alle Teile im Bild. Die Teileliste und die
  Farbprüfung entscheiden dann, was markiert wird.
- Für mehr Treffer eine niedrigere Schwelle (etwa 0,25) und nach Größe sortieren (große, nahe Teile zuerst).
- **Zählen:** Der größte `teil`-Rahmen in der Bildmitte ist genau das gehaltene Teil.
- Einbau: `python tools/export.py weights/teil_v1.pt 512 model_teil.json`. Die App ist noch nicht angepasst, weil die
  Desktop-Sitzung gerade am Set-Modus arbeitet.

## Nächste Schritte

1. Rahmen für *alle* Teile auf ein paar echten Haufen-Fotos ziehen (z. B. 10 aus `real3`), dann `any_syn`/`any_mix` dort zählen.
2. Mehr echte Haufen ins Lernen: Die Danziger Fotos zeigen kaum Haufen, die liefern bisher nur die Renderbilder.
3. Lokale zweite Stufe (ohne Internet): Ausschnitt → Embedding → Vergleich mit Referenzbildern der Teile auf der Teileliste.
   Rückweisung, wenn nichts ähnlich genug ist. Lerndaten:
   - Ausschnitte aus dem Generator (`MODE=any` kennt das Teil jedes Rahmens);
   - „LEGO bricks for training classification network“ (TU Danzig, 447 Teile, echte Fotos und Renderbilder, CC BY 4.0, 6 GB).

## Quellenangabe

„Tagged images with LEGO bricks“, Zawora, Zaraziński, Śledź, Łobacz, Boiński, Technische Universität Danzig (Politechnika
Gdańska), Most Wiedzy, DOI [10.34808/anq4-rn44](https://doi.org/10.34808/anq4-rn44), Lizenz
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Geändert: auf höchstens 1280 px verkleinert, Rahmen aus VOC in das YOLO-Format mit einer Klasse umgewandelt.
Die Fotos selbst liegen nicht im Repository. `weights/teil_v1.pt` ist zum Teil aus ihnen gelernt.

Nicht verwendet: die Danziger Datensätze unter CC BY-NC bzw. CC BY-NC-SA (Förderband, „Bricks“, „Wedged“, „Technic“),
weil sie nicht zur AGPL-Freigabe passen.
