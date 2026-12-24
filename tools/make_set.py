# Prepares a new set for the Steinfinder from its BrickLink inventory (tab-separated: quantity, part, colour, name):
#  - one row per part shape (all colours together), part numbers brought to LDraw names, missing meshes converted
#  - <out>/setcfg.json for the scene generator (gen/scene.js, MODE=set with SETCFG): classes, the set colours of each class
#  - <out>/set_rows.js: the parts list for app/index.html (order = model classes, then parts only Brickognize knows)
#   python tools/make_set.py <inventory.tsv> <set no> <out dir> [--mesh-dir work/ldraw_bin]
import argparse, collections, json, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LD = ROOT / 'work' / 'ldraw'
# BrickLink colour -> (sRGB hex, transparent, metal, German name)
COLOURS = {
    'Black': (0x1B2A34, 0, 0, 'Schwarz'), 'White': (0xF4F4F4, 0, 0, 'Weiß'), 'Red': (0xC91A09, 0, 0, 'Rot'), 'Blue': (0x0055BF, 0, 0, 'Blau'),
    'Yellow': (0xF2CD37, 0, 0, 'Gelb'), 'Green': (0x237841, 0, 0, 'Grün'), 'Tan': (0xE4CD9E, 0, 0, 'Beige'), 'Dark Tan': (0x958A73, 0, 0, 'Dunkelbeige'),
    'Reddish Brown': (0x582A12, 0, 0, 'Rotbraun'), 'Dark Brown': (0x352100, 0, 0, 'Dunkelbraun'), 'Light Bluish Gray': (0xA0A5A9, 0, 0, 'Hellgrau'),
    'Dark Bluish Gray': (0x6C6E68, 0, 0, 'Dunkelgrau'), 'Bright Light Orange': (0xF8BB3D, 0, 0, 'Hellorange'), 'Orange': (0xFE8A18, 0, 0, 'Orange'), 'Dark Orange': (0xA95500, 0, 0, 'Dunkelorange'),
    'Bright Green': (0x4B9F4A, 0, 0, 'Hellgrün'), 'Lime': (0xBBE90B, 0, 0, 'Limette'), 'Bright Light Blue': (0x9FC3E9, 0, 0, 'Hellblau'),
    'Medium Azure': (0x36AEBF, 0, 0, 'Mittelazur'), 'Dark Azure': (0x078BC9, 0, 0, 'Dunkelazur'), 'Medium Blue': (0x5A93DB, 0, 0, 'Mittelblau'),
    'Dark Blue': (0x0A3463, 0, 0, 'Dunkelblau'), 'Dark Turquoise': (0x008F9B, 0, 0, 'Dunkeltürkis'), 'Bright Pink': (0xE4ADC8, 0, 0, 'Rosa'),
    'Dark Pink': (0xC870A0, 0, 0, 'Dunkelpink'), 'Magenta': (0x923978, 0, 0, 'Magenta'), 'Coral': (0xFF698F, 0, 0, 'Koralle'),
    'Dark Purple': (0x3F3691, 0, 0, 'Dunkellila'), 'Medium Lavender': (0xAC78BA, 0, 0, 'Lavendel'), 'Lavender': (0xE1D5ED, 0, 0, 'Hell-Lavendel'), 'Satin Trans-Clear': (0xE8E8E8, 1, 0, 'Satin-Transparent'), 'Medium Nougat': (0xAA7D55, 0, 0, 'Nougat'),
    'Pearl Gold': (0xAA7F2E, 0, 1, 'Perlgold'), 'Chrome Gold': (0xBBA53D, 0, 1, 'Chromgold'), 'Flat Silver': (0x898788, 0, 1, 'Silber'),
    'Pearl Dark Gray': (0x575857, 0, 1, 'Perl-Dunkelgrau'), 'Trans-Clear': (0xFCFCFC, 1, 0, 'Transparent'),
    'Trans-Dark Pink': (0xDF6695, 1, 0, 'Transparent-Pink'), 'Trans-Light Blue': (0xAEEFEC, 1, 0, 'Transparent-Hellblau'),
    'Trans-Neon Green': (0xF8F184, 1, 0, 'Transparent-Neongrün'), 'Trans-Neon Orange': (0xFF800D, 1, 0, 'Transparent-Neonorange'),
    'Trans-Green': (0x84B68D, 1, 0, 'Transparent-Grün'), 'Trans-Red': (0xC91A09, 1, 0, 'Transparent-Rot'), 'Trans-Yellow': (0xF5CD2F, 1, 0, 'Transparent-Gelb'),
    'Trans-Bright Green': (0xD9E4A7, 1, 0, 'Transparent-Hellgrün'),
}
# not useful as a part to find with the camera
SKIP = re.compile(r'Sticker|Plastic Sheet|String with|in Bag|Chain 21', re.I)
WORDS = [  # English catalogue name -> German, first match wins (applied to the start of the name)
    (r'^Plate, Round Corner', 'Runde Eckplatte'), (r'^Plate, Round Half', 'Halbrunde Platte'), (r'^Plate, Round', 'Rundplatte'),
    (r'^Plate, Modified', 'Platte'), (r'^Plate', 'Platte'), (r'^Tile, Round Corner', 'Runde Eckfliese'), (r'^Tile, Round', 'Runde Fliese'),
    (r'^Tile, Modified', 'Fliese'), (r'^Tile', 'Fliese'), (r'^Brick, Round Corner', 'Runder Eckstein'), (r'^Brick, Round', 'Rundstein'),
    (r'^Brick, Modified', 'Stein'), (r'^Brick', 'Stein'), (r'^Slope, Curved, Inverted', 'Bogen umgedreht'), (r'^Slope, Curved', 'Bogen'),
    (r'^Slope, Inverted', 'Schräge umgedreht'), (r'^Slope', 'Schräge'), (r'^Wedge, Plate', 'Keilplatte'), (r'^Wedge', 'Keil'),
    (r'^Technic, Axle Connector', 'Technic-Achsverbinder'), (r'^Technic, Axle and Pin Connector', 'Technic-Verbinder'), (r'^Technic, Axle', 'Technic-Achse'),
    (r'^Technic, Pin Connector', 'Technic-Pinverbinder'), (r'^Technic, Pin', 'Technic-Pin'), (r'^Technic, Liftarm, Modified Bent Thick', 'Technic-Winkelbalken'), (r'^Technic, Liftarm Thick', 'Technic-Lochbalken'),
    (r'^Technic, Liftarm', 'Technic-Lochbalken'), (r'^Technic, Brick Modified', 'Technic-Stein'), (r'^Technic, Brick', 'Technic-Stein'), (r'^Technic, Plate', 'Technic-Platte'), (r'^Technic, Gear Rack', 'Zahnstange'),
    (r'^Technic, Universal Joint', 'Kardangelenk'), (r'^Technic Bush', 'Technic-Buchse'), (r'^Technic Ball Joint', 'Technic-Kugelgelenk'),
    (r'^Technic, ', 'Technic-'), (r'^Hinge Brick', 'Scharnierstein'), (r'^Hinge Plate', 'Scharnierplatte'), (r'^Bracket', 'Winkel'),
    (r'^Arch', 'Bogenstein'), (r'^Panel', 'Paneel'), (r'^Dish', 'Schüssel'), (r'^Cone Half', 'Halbkegel'), (r'^Cone', 'Kegel'),
    (r'^Cylinder Half', 'Halbzylinder'), (r'^Turntable', 'Drehteller'), (r'^Door, Frame', 'Türrahmen'), (r'^Door', 'Tür'),
    (r'^Window', 'Fenster'), (r'^Glass for Window', 'Fensterscheibe'), (r'^Pane for Window', 'Fenstergitter'), (r'^Fence', 'Zaun'),
    (r'^Support', 'Säule'), (r'^Bar Holder', 'Stangenhalter'), (r'^Barb / Claw / Horn / Tooth', 'Horn/Zahn'), (r'^Bar\b', 'Stange'), (r'^Minifigure, Utensil ', ''), (r'^Minifigure, Weapon ', ''),
    (r'^Minifigure, Headgear Crown', 'Krone'), (r'^Brick and Axle Separator', 'Steinetrenner'), (r'^Plant Plate, Round', 'Pflanze rund'), (r'^Plant Flower Stem', 'Blumenstiel'), (r'^Minifigure, Head', 'Kopf'), (r'^Minifigure, ', ''), (r'^Train, Track Roller Coaster', 'Achterbahn-Schiene'), (r'^Vehicle, Base 4 x 5 Roller Coaster Car', 'Achterbahnwagen'),
    (r'^Wheel Roller Coaster', 'Achterbahnrad'), (r'^Container, ', ''), (r'^Boat, ', ''), (r'^Plant Sea Grass / Seaweed', 'Seegras'), (r'^Plant ', 'Pflanze'), (r'^Dinosaur Tail End Section / Horn, Small', 'Schwanzspitze/Horn klein'), (r'^Flag', 'Flagge'), (r'^Chain 5 Links', 'Kette 5 Glieder'), (r'^Rock 1 x 1 Jewel', 'Edelstein 1×1'),
]
DETAILS = [(r' with Rounded Corners at the Bottom', ' mit runden Ecken'), (r'Rounded Bottom', 'rundem Boden'), (r'with Pin Hole on Top', 'mit Pinloch oben'), (r'Studs? with Groove', 'Noppen mit Rille'), (r' and Bottom Stud Holder', ''),
           (r'Bottom Stud Holder', 'Noppenhalter unten'), (r'Studs on (\d) Sides?', r'Noppen an \1 Seite(n)'), (r', Adjacent', ' über Eck'), (r'Studs on Edge', 'Noppen am Rand'), (r'on End', 'am Ende'), (r'on Side$', 'an der Seite'),
           (r'Small Tow Ball Socket', 'kleiner Kugelpfanne'), (r'Rotation Joint Disk', 'Drehgelenk-Scheibe'), (r'Rotation Joint Socket', 'Drehgelenk-Pfanne'), (r'Rotation Joint Pin', 'Drehgelenk-Pin'), (r'Large Pin', 'großem Pin'),
           (r'Half Circle Extended', 'halbrund verlängert'), (r'Corner Round', 'runde Ecke'), (r'Hollow Stud', 'hohler Noppe'), (r'Recessed Studs?', 'versenkter Noppe'), (r'Cutout', 'Ausschnitt'), (r'Headlight', 'Scheinwerferloch'),
           (r'Log Profile', 'Balkenmuster'), (r'Claws / Rock Fingers', 'Krallen'), (r'3 Layered Leaves', 'Blättern'), (r'^Microphone', 'Mikrofon'), (r'Notched', 'mit Kerben'), (r'Triple', 'dreifach'), (r'Macaroni', 'Bogen'),
           (r'^Goblet', 'Kelch'), (r'^Ingot', 'Goldbarren'), (r'\bLeft\b', 'links'), (r'\bRight\b', 'rechts'), (r'\bTeeth\b', 'Zähnen'), (r'\bTooth\b', 'Zahn'), (r'Tow Ball Socket', 'Kugelpfanne'), (r'Tow Ball', 'Kugel'), (r'Bar Handles?', 'Griff'), (r'No Studs', 'ohne Noppen'), (r'Open Studs', 'offenen Noppen'), (r' with ', ' mit '), (r' and ', ' und '), (r'Studs on Side', 'seitlichen Noppen'), (r'Stud on Side', 'seitlicher Noppe'),
           (r'Open Stud', 'offener Noppe'), (r'Pin Hole', 'Pinloch'), (r'Axle Hole', 'Achsloch'), (r'Holes', 'Löchern'), (r'Hole', 'Loch'),
           (r'Clip', 'Clip'), (r'Inverted', 'umgedreht'), (r'Double', 'doppelt'), (r'Curved', 'gebogen'), (r'Bottom', 'unten'), (r'Top', 'oben'),
           (r'Flower Edge \(5 Petals\)', 'Blütenrand'), (r'Heart', 'Herz'), (r'Quarter', 'Viertel'), (r'Corner', 'Ecke'), (r'Rounded Corners', 'runden Ecken'),
           (r'Friction Ridges', 'Reibung'), (r'without', 'ohne'), (r'Short', 'kurz'), (r'Straight', 'gerade'), (r'Curve', 'Kurve'), (r'Ramp', 'Rampe')]


def german(name):
    n = re.sub(r'\s+', ' ', name).strip(); de = None
    for pat, rep in WORDS:
        if re.match(pat, n): de = (rep + ' ' + re.sub(pat, '', n).lstrip(' ,')).strip(); break
    de = de or n
    de = re.sub(r'(\d+(?:/\d+)?) x (?=\d)', r'\1×', de).replace(' 2/3', ' ⅔').replace('1 1/3', '1⅓').replace('1 2/3', '1⅔').replace('×2/3', '×⅔')
    for pat, rep in DETAILS: de = re.sub(pat, rep, de)
    de = re.sub(r'\s*\((?:[^()]*)\)', '', de).replace(' - ', ' ').strip()
    return de[0].upper() + de[1:] if de else n


def tag_of(de):
    m = re.match(r'^(.*?\d[\d×⅓⅔/.]*L?)(?:\s|$)', de); t = m.group(1) if m else ' '.join(de.split()[:2])
    side = ' links' if re.search(r'\blinks\b', de) else ' rechts' if re.search(r'\brechts\b', de) else ''  # mirrored pairs need the side on the marker
    if side and side.strip() not in t: return t + side
    t = re.sub(r' mit$', '', t)
    return t if len(t) <= 20 else t[:19] + '…'


class LDraw:
    def __init__(self):
        self.have = {f[:-4].lower() for f in os.listdir(LD / 'parts') if f.endswith('.dat')}

    def moved(self, k):
        line = open(LD / 'parts' / f'{k}.dat', encoding='utf-8', errors='replace').readline()
        m = re.search(r'~Moved to (\S+)', line); return m.group(1).lower() if m else None

    def __call__(self, i):
        i = i.lower(); j = re.sub(r'(pb|pr|pat|px|ps|pf)\d+[a-z]*$', '', i)
        for k in (i, j, re.sub(r'[a-z]$', '', j), j + 'b', j + 'a', j + 'c', re.sub(r'c\d\d$', '', j), j + 'c01'):
            if k in self.have:
                for _ in range(3):
                    t = self.moved(k)
                    if not t or t not in self.have: break
                    k = t
                return k
        return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('inv'); ap.add_argument('setno'); ap.add_argument('out')
    ap.add_argument('--mesh-dir', default=str(ROOT / 'work' / 'ldraw_bin')); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); ld = LDraw()
    rows = [l.rstrip('\n').split('\t') for l in open(a.inv, encoding='utf-8') if l.strip() and not l.startswith('#')]
    shapes = collections.OrderedDict()
    for q, no, col, name in rows:
        if SKIP.search(name): continue
        key = re.sub(r'(pb|pr|px|ps|pat)\d+[a-z]*$', '', no.lower())  # prints count as the plain part
        s = shapes.setdefault(key, {'no': key, 'bl': [], 'name': name, 'q': 0, 'cols': collections.Counter(), 'ld': ld(no)})
        s['q'] += int(q); s['cols'][col] += int(q)
        if no.lower() not in s['bl']: s['bl'].append(no.lower())
        if len(name) < len(s['name']): s['name'] = name
    miss_col = {c for s in shapes.values() for c in s['cols'] if c not in COLOURS}
    if miss_col: sys.exit(f'Farben fehlen in COLOURS: {miss_col}')
    with_mesh = [s for s in shapes.values() if s['ld']]; without = [s for s in shapes.values() if not s['ld']]
    need = sorted({s['ld'] for s in with_mesh if not (Path(a.mesh_dir) / f"{s['ld']}.bin").exists()})
    if need: subprocess.run([sys.executable, str(ROOT / 'tools' / 'ldraw2mesh.py'), str(LD), a.mesh_dir, *need], check=True, stdout=subprocess.DEVNULL)
    idx = json.load(open(Path(a.mesh_dir) / 'index.json'))
    # model classes: parts with a mesh, big ones first; the rest only via Brickognize
    with_mesh.sort(key=lambda s: -max(idx[s['ld']]['size_mm']))
    order = with_mesh + without
    cfg = {'set': a.setno, 'classes': [[s['ld']] for s in with_mesh],
           'colours': {s['ld']: [[COLOURS[c][0], COLOURS[c][1], COLOURS[c][2], n] for c, n in s['cols'].most_common()] for s in with_mesh}}
    json.dump(cfg, open(out / 'setcfg.json', 'w'), indent=0)
    js = [f"// {len(order)} Teilearten aus dem BrickLink-Inventar {a.setno}-1, {len(with_mesh)} davon Klassen des Set-Modells (tools/make_set.py)"]
    for s in order:
        de = german(s['name']); cols = [c for c, _ in s['cols'].most_common()]
        cname = ', '.join(f"{COLOURS[c][3]} {n}" if len(cols) > 1 else COLOURS[c][3] for c, n in s['cols'].most_common())
        no = '/'.join(dict.fromkeys([s['no']] + [b for b in s['bl'] if b != s['no']]))
        js.append('  [' + ', '.join(json.dumps(v, ensure_ascii=False) for v in [no, de, cname, cols, s['q'], tag_of(de)]) + '],')
    open(out / 'set_rows.js', 'w', encoding='utf-8').write('\n'.join(js) + '\n')
    json.dump([{'no': s['no'], 'ld': s['ld'], 'col': s['cols'].most_common(1)[0][0], 'hex': COLOURS[s['cols'].most_common(1)[0][0]][0],
                'trans': COLOURS[s['cols'].most_common(1)[0][0]][1], 'metal': COLOURS[s['cols'].most_common(1)[0][0]][2]} for s in with_mesh],
              open(out / 'pics.json', 'w'), indent=0)
    print(f'{len(shapes)} Teilearten ({sum(s["q"] for s in shapes.values())} Teile), mit LDraw-Form: {len(with_mesh)}, ohne: {len(without)}',
          [s['no'] for s in without])
    print('neu umgewandelt:', len(need))


if __name__ == '__main__':
    main()
