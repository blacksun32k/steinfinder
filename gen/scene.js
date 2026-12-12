// Synthetic pile generator: physics-dropped toy-brick piles, rendered with
// randomized lighting / floors / cameras. Labels: visible bboxes of red 2x4 bricks.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import * as CANNON from 'cannon-es';

const P = 8, BH = 9.6, PH = 3.2, SR = 2.4, SH = 1.8, SEG = 14;

// ---------- RNG ----------
function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
let R = Math.random;
const rnd = (a = 0, b = 1) => a + (b - a) * R();
const ri = (a, b) => Math.floor(rnd(a, b + 1));
const pick = a => a[Math.floor(R() * a.length)];
function wpick(items) { let s = 0; for (const it of items) s += it[it.length - 1]; let r = R() * s; for (const it of items) { if ((r -= it[it.length - 1]) <= 0) return it; } return items[items.length - 1]; }

// ---------- geometry ----------
const box = (sx, sy, sz, x, y, z) => { const g = new THREE.BoxGeometry(sx, sy, sz); g.translate(x, y, z); return g; };
const cyl = (rt, rb, h, x, y, z, seg = SEG) => { const g = new THREE.CylinderGeometry(rt, rb, h, seg); g.translate(x, y, z); return g; };
function tube(ro, rin, h, x, y, z) {
  const outer = new THREE.CylinderGeometry(ro, ro, h, SEG, 1, true); outer.translate(x, y + h / 2, z);
  const inner = new THREE.CylinderGeometry(rin, rin, h, SEG, 1, true); inner.scale(-1, 1, 1); inner.translate(x, y + h / 2, z);
  const ring = new THREE.RingGeometry(rin, ro, SEG); ring.rotateX(Math.PI / 2); ring.translate(x, y, z);
  return [outer, inner, ring];
}
function addStuds(parts, w, l, top, zOff = 0, rows = null) {
  for (let i = 0; i < w; i++) for (let j = 0; j < l; j++) {
    if (rows && !rows.includes(j)) continue;
    parts.push(cyl(SR, SR, SH, (i + 0.5 - w / 2) * P, top + SH / 2, (j + 0.5 - l / 2) * P + zOff));
  }
}
function finish(parts) {
  const flat = parts.flat().map(p => {
    let q = p.index ? p.toNonIndexed() : p;
    for (const k of Object.keys(q.attributes)) if (k !== 'position' && k !== 'normal') q.deleteAttribute(k);
    return q;
  });
  const g = mergeGeometries(flat);
  g.computeBoundingBox(); const c = new THREE.Vector3(); g.boundingBox.getCenter(c);
  g.translate(-c.x, -c.y, -c.z); g.computeBoundingBox(); g.computeBoundingSphere();
  return g;
}
function brick(w, l, h, studs = true) {
  const X = w * P - 0.2, Z = l * P - 0.2, t = 1.2, top = 1.0, wall = h - top, parts = [];
  parts.push(box(X, top, Z, 0, h - top / 2, 0));
  parts.push(box(X, wall, t, 0, wall / 2, Z / 2 - t / 2), box(X, wall, t, 0, wall / 2, -Z / 2 + t / 2),
    box(t, wall, Z - 2 * t, X / 2 - t / 2, wall / 2, 0), box(t, wall, Z - 2 * t, -X / 2 + t / 2, wall / 2, 0));
  if (w >= 2 && l >= 2) { for (let i = 1; i < w; i++) for (let j = 1; j < l; j++) parts.push(tube(3.25, 2.4, wall, (i - w / 2) * P, 0, (j - l / 2) * P)); }
  else if (Math.max(w, l) >= 2) {
    const n = Math.max(w, l);
    for (let k = 1; k < n; k++) parts.push(cyl(1.6, 1.6, wall, w > 1 ? (k - w / 2) * P : 0, wall / 2, l > 1 ? (k - l / 2) * P : 0, 8));
  }
  if (studs) addStuds(parts, w, l, h);
  return finish(parts);
}
function slope(w, d) {
  const D = d * P - 0.2, X = w * P - 0.2, s = new THREE.Shape();
  s.moveTo(0, 0); s.lineTo(D, 0); s.lineTo(D, BH); s.lineTo(D - P + 0.1, BH); s.lineTo(0, 2.0); s.lineTo(0, 0);
  const g = new THREE.ExtrudeGeometry(s, { depth: X, bevelEnabled: false });
  g.rotateY(Math.PI / 2); g.translate(-X / 2, 0, D / 2);
  const parts = [g];
  for (let i = 0; i < w; i++) parts.push(cyl(SR, SR, SH, (i + 0.5 - w / 2) * P, BH + SH / 2, -D / 2 + P / 2 - 0.1));
  return finish(parts);
}
function beam(n) {
  const L = (n - 1) * P, r = 3.6, s = new THREE.Shape();
  s.absarc(0, 0, r, Math.PI / 2, 3 * Math.PI / 2, false); s.lineTo(L, -r);
  s.absarc(L, 0, r, -Math.PI / 2, Math.PI / 2, false); s.lineTo(0, r);
  for (let i = 0; i < n; i++) { const h = new THREE.Path(); h.absarc(i * P, 0, 2.4, 0, Math.PI * 2, true); s.holes.push(h); }
  return finish([new THREE.ExtrudeGeometry(s, { depth: 7.2, bevelEnabled: false, curveSegments: 6 })]);
}
function round(rad, h, studs) {
  const parts = [cyl(rad, rad, h, 0, h / 2, 0, 20)];
  if (studs === 1) parts.push(cyl(SR, SR, SH, 0, h + SH / 2, 0));
  if (studs === 4) addStuds(parts, 2, 2, h);
  return finish(parts);
}
function cone() { return finish([cyl(2.4, 3.9, BH, 0, BH / 2, 0, 18), cyl(SR, SR, SH, 0, BH + SH / 2, 0)]); }
function tire() { const g = new THREE.TorusGeometry(8, 4, 8, 20); return finish([g]); }
function bar() { return finish([cyl(1.6, 1.6, pick([16, 24, 32, 48]), 0, 0, 0, 8)]); }
function headPiece() { return finish([cyl(4.8, 4.8, 8.5, 0, 4.25, 0, 18), cyl(3.0, 3.0, 1.6, 0, 9.3, 0, 12)]); }
// lattice fence 1x4x2: real photos showed a red lattice fence marked as a 2x4
function fence() {
  const X = 4 * P - 0.2, Y = 2 * BH, s = new THREE.Shape();
  s.moveTo(-X / 2, 0); s.lineTo(X / 2, 0); s.lineTo(X / 2, Y); s.lineTo(-X / 2, Y); s.lineTo(-X / 2, 0);
  const n = 5, c = 3.2;
  for (let i = 0; i < n; i++) for (let j = 0; j < 3; j++) {
    const cx = -X / 2 + 2.5 + (i + 0.5) * (X - 5) / n, cy = 2.5 + (j + 0.5) * (Y - 5) / 3, h = new THREE.Path();
    h.moveTo(cx, cy - c); h.lineTo(cx + c, cy); h.lineTo(cx, cy + c); h.lineTo(cx - c, cy); h.lineTo(cx, cy - c); s.holes.push(h);
  }
  const g = new THREE.ExtrudeGeometry(s, { depth: 1.6, bevelEnabled: false }); g.translate(0, 0, -0.8);
  return finish([g, box(X, PH, P - 0.2, 0, PH / 2, 0)]);
}
// big flat base plate (studs only on top, no tubes): lies flush on the floor under some piles
function basePlate(w, l) {
  const X = w * P - 0.2, Z = l * P - 0.2, parts = [box(X, PH, Z, 0, PH / 2, 0)];
  addStuds(parts, w, l, PH);
  return finish(parts);
}

// [key, builder, weight]
const CAT = [
  ['b2x4', () => brick(2, 4, BH), 12],
  ['b1x1', () => brick(1, 1, BH), 4], ['b1x2', () => brick(1, 2, BH), 6], ['b1x3', () => brick(1, 3, BH), 3],
  ['b1x4', () => brick(1, 4, BH), 5], ['b1x6', () => brick(1, 6, BH), 3], ['b1x8', () => brick(1, 8, BH), 2],
  ['b2x2', () => brick(2, 2, BH), 6], ['b2x3', () => brick(2, 3, BH), 11], ['b2x6', () => brick(2, 6, BH), 4],
  ['b2x8', () => brick(2, 8, BH), 2], ['b2x10', () => brick(2, 10, BH), 1],
  ['p1x1', () => brick(1, 1, PH), 3], ['p1x2', () => brick(1, 2, PH), 5], ['p1x3', () => brick(1, 3, PH), 2],
  ['p1x4', () => brick(1, 4, PH), 4], ['p1x6', () => brick(1, 6, PH), 2], ['p1x8', () => brick(1, 8, PH), 1],
  ['p2x2', () => brick(2, 2, PH), 4], ['p2x3', () => brick(2, 3, PH), 3], ['p2x4', () => brick(2, 4, PH), 6],
  ['p2x6', () => brick(2, 6, PH), 3], ['p2x8', () => brick(2, 8, PH), 2], ['p4x4', () => brick(4, 4, PH), 2],
  ['p4x6', () => brick(4, 6, PH), 2], ['p6x8', () => brick(6, 8, PH), 1],
  ['t1x2', () => brick(1, 2, PH, false), 3], ['t1x4', () => brick(1, 4, PH, false), 2],
  ['t2x2', () => brick(2, 2, PH, false), 3], ['t2x4', () => brick(2, 4, PH, false), 2],
  ['s1x2', () => slope(1, 2), 3], ['s2x2', () => slope(2, 2), 3], ['s4x2', () => slope(4, 2), 2], ['s2x3', () => slope(2, 3), 2],
  ['r1x1', () => round(3.9, BH, 1), 2], ['rp1x1', () => round(3.9, PH, 1), 2], ['r2x2', () => round(7.9, BH, 4), 2],
  ['cone', cone, 1], ['beam5', () => beam(5), 2], ['beam7', () => beam(7), 1], ['beam9', () => beam(9), 1],
  ['tire', tire, 1], ['bar', bar, 1], ['head', headPiece, 0.6], ['fence', fence, 1.5],
];
// Stufe 2, mode 'all': every full-height brick of these shapes is labelled, class = index here, any colour
const SHAPES = ['b1x1', 'b1x2', 'b1x3', 'b1x4', 'b1x6', 'b1x8', 'b2x2', 'b2x3', 'b2x4', 'b2x6', 'b2x8'];
const DISTRACT = CAT.filter(c => !SHAPES.includes(c[0]));
// Stufe 2, mode 'set': parts of a real set from LDraw (tools/ldraw2mesh.py -> gen/ldraw/*.bin, not in git).
// First set: 71780 (only the larger parts are targets; mirror-image wedges share one class because training flips images)
let SET_CLASSES = [['28324'], ['23448'], ['3031'], ['3020'], ['3710'], ['43719'], ['6564', '6565'], ['66955'], ['93606'],
  ['93273'], ['15068'], ['26599'], ['17485'], ['99206'], ['37352'], ['22885'],
  // stage set2: medium parts
  ['28802'], ['76919'], ['21459'], ['15461'], ['3829c01'], ['32952'], ['32064'], ['62462'], ['11477'], ['61409'], ['3023'], ['99780']];
let SET_KEYS = SET_CLASSES.flat().map(k => 'ld' + k);
let SET_SMALL = ['4073', '3673', '32556', '4519', '6553', '30383', '2432', '2412b', '44861', '4085c', '18654']
  .map(k => 'ld' + k).filter(k => !SET_CLASSES.flat().includes(k.slice(2)));
// hand-built pieces with the same shape as a set target must not appear unlabelled
const SET_DISTRACT = CAT.filter(c => !['p1x2', 'p1x4', 'p2x4', 'p4x4', 'r2x2'].includes(c[0]));
// another set (run.cjs with SETCFG=<setcfg.json from tools/make_set.py>): its classes, and the set colours of each class
let CFG = null;
try { const r = await fetch('setcfg.json'); if (r.ok) CFG = await r.json(); } catch (e) {}
if (CFG) { SET_CLASSES = CFG.classes; SET_KEYS = SET_CLASSES.flat().map(k => 'ld' + k); SET_SMALL = []; }
const LGEO = {}, MODE_HINT = true;
try {
  const index = await (await fetch('ldraw/index.json')).json();
  await Promise.all(Object.keys(index).map(async k => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(await (await fetch(`ldraw/${k}.bin`)).arrayBuffer()), 3));
    g.computeVertexNormals(); g.computeBoundingBox(); g.computeBoundingSphere();
    LGEO['ld' + k] = g;
  }));
} catch (e) { if (MODE_HINT) console.error('ldraw', e.message); }
const targetKeys = () => MODE === 'set' ? SET_KEYS : SHAPES;
// mode 'any': every part is a target, one class ("some part"), for a class-agnostic detector
const isTarget = key => MODE === 'any' || targetKeys().includes(key);
const classOf = key => MODE === 'any' ? 0 : MODE === 'set' ? SET_CLASSES.findIndex(c => c.includes(key.slice(2))) : SHAPES.indexOf(key);
let MODE = 'red';
const GEO = {};
const geo = key => key.startsWith('ld') ? LGEO[key] : GEO[key] || (GEO[key] = CAT.find(c => c[0] === key)[1]());

// ---------- colours (sRGB hex, weight) ----------
const RED = 0xC91A09;
// target reds: real photos show LEGO red as a saturated, slightly crimson red, renders drifted to orange
const REDS = [[0xC91A09, 3], [0xD0101B, 3], [0xB40A14, 2], [0xE3141E, 2], [0xCC0A1E, 2]];
const PAL = [
  [0x05131D, 10], [0xF4F4F4, 7], [0xA0A5A9, 10], [0x6C6E68, 8], [0x0055BF, 6], [0xF2CD37, 6],
  [0xE4CD9E, 4], [0x582A12, 4], [0x237841, 3], [0x720E0F, 2], [0xFE8A18, 3], [0xBBE90B, 2],
  [0x0A3463, 2], [0x36AEBF, 2], [0x958A73, 2], [0x4B9F4A, 2], [0xFF698F, 1], [0xC870A0, 1],
  [0xE4ADC8, 1], [0x923978, 1], [0xAC78BA, 1], [0xA0BCAC, 1], [0x9B9A5A, 1], [0x184632, 1],
  [0xD09168, 1], [0xAA7D55, 1], [0x5A93DB, 2], [0xA95500, 1], [0xF8BB3D, 2], [0x9BA19D, 1], [0x078BC9, 1],
];
const HARD = [[0x720E0F, 5], [0xFE8A18, 4], [0xA95500, 3], [0xFF698F, 1], [0x582A12, 3], [0x923978, 1], [0xD09168, 1], [0xF8BB3D, 1], [0xE4ADC8, 1], [0xC870A0, 1]];
const TRANS = [[0xEEEEEE, 3], [0xC91A09, 2], [0xF08F1C, 1], [0x0020A0, 1], [0xF5CD2F, 1], [0x84B68D, 1]];

// ---------- renderer / scene ----------
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environment = envTex;
const camera = new THREE.PerspectiveCamera(50, 4 / 3, 5, 5000);
const hemi = new THREE.HemisphereLight(0xffffff, 0x444444, 0.6); scene.add(hemi);
const sun = new THREE.DirectionalLight(0xffffff, 2); sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); scene.add(sun, sun.target);
const fill = new THREE.DirectionalLight(0xffffff, 0.5); scene.add(fill);
const lamp = new THREE.PointLight(0xffffff, 0, 0, 2); scene.add(lamp);
const floorMat = new THREE.MeshStandardMaterial({ roughness: 0.8 });
const floor = new THREE.Mesh(new THREE.PlaneGeometry(4000, 4000), floorMat);
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
const floorCanvas = document.createElement('canvas'); floorCanvas.width = floorCanvas.height = 512;
const floorTex = new THREE.CanvasTexture(floorCanvas); floorTex.colorSpace = THREE.SRGBColorSpace;
floorTex.wrapS = floorTex.wrapT = THREE.RepeatWrapping; floorTex.anisotropy = 4; floorMat.map = floorTex;
const idRT = new THREE.WebGLRenderTarget(16, 16);
const post = document.createElement('canvas'); const pctx = post.getContext('2d', { willReadFrequently: true });

const hsl = (h, s, l) => `hsl(${h},${s}%,${l}%)`;
function paintFloor() {
  const c = floorCanvas.getContext('2d'), S = 512;
  const kind = wpick([['solid', 3], ['wood', 3], ['carpet', 2.5], ['woven', 3], ['tiles', 1], ['fabric', 2], ['dark', 1.5], ['play', 1], ['paper', 1.5]])[0];
  let h = rnd(0, 360), s = rnd(0, 40), l = rnd(30, 85);
  if (kind === 'wood') { h = rnd(20, 45); s = rnd(25, 60); l = rnd(25, 70); }
  if (kind === 'dark') { l = rnd(4, 18); }
  if (kind === 'play') { h = pick([120, 210, 0, 50, 280]); s = rnd(40, 80); l = rnd(35, 60); }
  if (kind === 'paper') { s = rnd(0, 8); l = rnd(80, 96); }
  // keep floors from being saturated red very often (would be an unfair confound)
  if (h < 20 || h > 340) { if (R() < 0.7) h = rnd(30, 330); }
  c.fillStyle = hsl(h, s, l); c.fillRect(0, 0, S, S);
  if (kind === 'wood') {
    for (let y = 0; y < S; y += 2) { const v = Math.sin(y * 0.05 + Math.sin(y * 0.013) * 4) * 8 + rnd(-3, 3); c.fillStyle = hsl(h, s, Math.max(5, l + v)); c.fillRect(0, y, S, 2); }
    for (let k = 0; k < 6; k++) { c.fillStyle = 'rgba(0,0,0,0.25)'; c.fillRect(0, ri(0, S), S, 1); }
  } else if (kind === 'carpet' || kind === 'fabric') {
    const n = kind === 'carpet' ? 60000 : 25000;
    for (let i = 0; i < n; i++) { c.fillStyle = hsl(h + rnd(-15, 15), s + rnd(-10, 10), l + rnd(-15, 15)); c.fillRect(rnd(0, S), rnd(0, S), kind === 'carpet' ? 2 : 3, kind === 'carpet' ? 2 : 1); }
    if (kind === 'carpet' && R() < 0.4) for (let i = 0; i < 4000; i++) { c.fillStyle = hsl(rnd(0, 360), rnd(30, 80), rnd(30, 70)); c.fillRect(rnd(0, S), rnd(0, S), 2, 2); }
  } else if (kind === 'woven') {
    // looped two-tone carpet (like the blue/beige one in the real photos): rows of small offset loops
    const h2 = R() < 0.5 ? rnd(35, 60) : h + rnd(-40, 40), s2 = rnd(10, 45), l2 = Math.min(92, l + rnd(10, 35));
    const step = pick([5, 6, 8, 10]);
    for (let y = 0; y < S; y += step) for (let x = (y / step) % 2 ? step / 2 : 0; x < S; x += step) {
      c.fillStyle = R() < rnd(0.3, 0.6) ? hsl(h2, s2, l2 + rnd(-8, 8)) : hsl(h + rnd(-8, 8), s + rnd(-8, 8), l + rnd(-10, 6));
      c.beginPath(); c.ellipse(x, y, step * 0.42, step * 0.3, rnd(-0.4, 0.4), 0, Math.PI * 2); c.fill();
    }
  } else if (kind === 'tiles') {
    const t = pick([64, 128, 256]); c.strokeStyle = hsl(h, s, l - 20); c.lineWidth = rnd(1, 5);
    for (let x = 0; x <= S; x += t) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, S); c.stroke(); c.beginPath(); c.moveTo(0, x); c.lineTo(S, x); c.stroke(); }
  }
  const img = c.getImageData(0, 0, S, S), d = img.data, amp = rnd(2, 14);
  for (let i = 0; i < d.length; i += 4) { const n = (R() - 0.5) * amp; d[i] += n; d[i + 1] += n; d[i + 2] += n; }
  c.putImageData(img, 0, 0);
  floorTex.needsUpdate = true;
  // woven loops must stay carpet-sized (about 4-8 mm), the other textures may scale freely
  if (kind === 'woven') { const r = rnd(9, 18); floorTex.repeat.set(r, r * rnd(0.85, 1.15)); }
  else floorTex.repeat.set(rnd(2, 12), rnd(2, 12));
  floorTex.rotation = rnd(0, Math.PI); floorTex.offset.set(R(), R());
  floorMat.roughness = rnd(0.45, 1); floorMat.color.setRGB(1, 1, 1);
}

// ---------- pile ----------
let pieces = []; // {key, mesh, mat}
let plates = []; // base plates under the pile: visible, occlude in the ID pass, never targets
function clearPile() {
  for (const p of pieces) { scene.remove(p.mesh); p.mat.dispose(); } pieces = [];
  for (const m of plates) { scene.remove(m); m.material.dispose(); } plates = [];
  for (const m of glass) { scene.remove(m); m.material.dispose(); if (m.userData.ownGeo) m.geometry.dispose(); } glass = [];
}
// see-through things that are no parts (set mode, phone test 9.12.2026: the windscreen was "found" on box walls,
// clear plant parts and an orange dome): visible in the photo, left out of the ID pass so nothing behind them is lost
let glass = [];
const GLASS_COLS = [[0xEEEEEE, 4], [0xF08F1C, 2], [0xC91A09, 1], [0x84B68D, 1], [0x0020A0, 1], [0xF5CD2F, 1], [0x9A6B3C, 1]];
function glassMat() {
  return new THREE.MeshPhysicalMaterial({ color: wpick(GLASS_COLS)[0], transparent: true, opacity: rnd(0.12, 0.5), roughness: rnd(0.05, 0.4),
    clearcoat: rnd(0.3, 1), side: THREE.DoubleSide, depthWrite: false });
}
const domeGeo = new THREE.SphereGeometry(1, 28, 14, 0, Math.PI * 2, 0, Math.PI / 2);
function addGlass(inBox, hx, hz, Rp) {
  if (inBox && R() < 0.8) { // walls of a clear storage box
    const hgt = rnd(60, 160), th = 2.5;
    for (const [x, z, ex, ez] of [[hx + 5, 0, th, 2 * hz + 10], [-hx - 5, 0, th, 2 * hz + 10], [0, hz + 5, 2 * hx + 10, th], [0, -hz - 5, 2 * hx + 10, th]]) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(ex, hgt, ez), glassMat()); m.userData.ownGeo = true;
      m.position.set(x, hgt / 2, z); scene.add(m); glass.push(m);
    }
  }
  const nd = R() < 0.5 ? ri(1, 4) : 0; // domes, cups, clear blobs lying around
  for (let i = 0; i < nd; i++) {
    const r = rnd(8, 35), a = rnd(0, 6.28), d = Math.sqrt(R()) * Rp;
    const m = new THREE.Mesh(domeGeo, glassMat()); m.scale.set(r, r * rnd(0.5, 1.2), r * rnd(0.8, 1.2));
    m.position.set(Math.cos(a) * d, rnd(0, 6), Math.sin(a) * d);
    if (R() < 0.4) m.rotation.set(rnd(-1.6, 1.6), rnd(0, 6.28), rnd(-1.6, 1.6));
    scene.add(m); glass.push(m);
  }
}
const PLATE_COLS = [[0x237841, 5], [0x4B9F4A, 3], [0xA0A5A9, 2], [0x6C6E68, 1], [0x0055BF, 0.5], [0xE4CD9E, 0.5]];
let plateGeo = null;
function addBasePlates(Rp) {
  if (!plateGeo) plateGeo = basePlate(16, 16);
  const n = ri(1, 4), side = 16 * P, ox = rnd(-side, 0), oz = rnd(-side, 0), rot = rnd(0, Math.PI);
  for (let i = 0; i < n; i++) {
    const m = new THREE.Mesh(plateGeo, new THREE.MeshPhysicalMaterial({ roughness: rnd(0.35, 0.7), clearcoat: 0.2 }));
    m.material.color.set(wpick(PLATE_COLS)[0]);
    const gx = i % 2, gz = Math.floor(i / 2), x = ox + gx * side + side / 2, z = oz + gz * side + side / 2;
    m.position.set(x * Math.cos(rot) - z * Math.sin(rot), -0.7, x * Math.sin(rot) + z * Math.cos(rot)); // top surface at y=0
    m.rotation.y = rot; m.receiveShadow = true; m.castShadow = false;
    scene.add(m); plates.push(m);
  }
}

let pileInBox = false, pileScatter = false;
function buildPile() {
  clearPile();
  const inBox = R() < 0.35; pileInBox = inBox;
  // loose single layer on the floor, filmed from a flat angle (real photos: carpet, baseplates)
  const scatter = !inBox && R() < 0.4; pileScatter = scatter;
  const N = inBox ? ri(110, 240) : scatter ? ri(15, 70) : ri(25, 190);
  const layers = inBox ? rnd(3, 5) : scatter ? rnd(0.25, 0.6) : rnd(0.5, 2.6);
  let Rp = Math.sqrt(N * 330 / (Math.PI * layers)); // mm
  let hx = 0, hz = 0;
  if (inBox) { const A = N * 330 / layers, asp = rnd(1.1, 1.6); hx = Math.sqrt(A * asp) / 2; hz = hx / asp; Rp = Math.max(hx, hz); }
  const keys = [];
  if (MODE === 'set') {
    // other LDraw parts (gen/ldraw_parts.txt) as unlabelled look-alikes: real piles are full of parts that are not in the set
    const other = Object.keys(LGEO).filter(k => !SET_KEYS.includes(k) && !SET_SMALL.includes(k));
    // a whole set on the floor: mostly its own parts; no hand-built bricks, many of them have the shape of a set part
    if (CFG) while (keys.length < N) keys.push(R() < 0.82 || !other.length ? pick(SET_KEYS) : pick(other));
    while (keys.length < N) {
      const r = R();
      keys.push(r < 0.45 ? pick(SET_KEYS) : r < 0.55 ? pick(SET_SMALL) : r < 0.8 && other.length ? pick(other) : wpick(SET_DISTRACT)[0]);
    }
  } else if (MODE === 'any') {
    // hand-built catalogue plus every LDraw part that is loaded (gen/ldraw), all labelled as one class
    const L = Object.keys(LGEO);
    while (keys.length < N) keys.push(L.length && R() < 0.45 ? pick(L) : wpick(CAT)[0]);
  } else if (MODE === 'all') {
    // balanced shapes, the rest plates / slopes / technic etc. as unlabelled distractors
    while (keys.length < N) keys.push(R() < 0.65 ? pick(SHAPES) : wpick(DISTRACT)[0]);
  } else {
    const n24 = inBox ? ri(7, 14) : scatter ? ri(2, 5) : ri(3, 8);
    for (let i = 0; i < n24; i++) keys.push('b2x4');
  }
  while (keys.length < N) keys.push(wpick(CAT)[0]);
  // shuffle: otherwise every 2x4 spawns in the bottom layer and ends up buried
  for (let i = keys.length - 1; i > 0; i--) { const j = Math.floor(R() * (i + 1)); [keys[i], keys[j]] = [keys[j], keys[i]]; }
  // physics in cm
  const world = new CANNON.World({ gravity: new CANNON.Vec3(0, -981, 0) });
  world.broadphase = new CANNON.SAPBroadphase(world); world.allowSleep = true;
  world.defaultContactMaterial.friction = 0.35; world.defaultContactMaterial.restitution = 0.05;
  world.solver.iterations = 6;
  const ground = new CANNON.Body({ mass: 0, shape: new CANNON.Plane() });
  ground.quaternion.setFromEuler(-Math.PI / 2, 0, 0); world.addBody(ground);
  if (inBox) for (const [x, z, ex, ez] of [[hx, 0, 1, hz], [-hx, 0, 1, hz], [0, hz, hx, 1], [0, -hz, hx, 1]]) {
    const w = new CANNON.Body({ mass: 0, shape: new CANNON.Box(new CANNON.Vec3(ex / 10 + 0.5, 15, ez / 10 + 0.5)) });
    w.position.set((x + Math.sign(x) * 5) / 10, 15, (z + Math.sign(z) * 5) / 10); world.addBody(w);
  }
  const perLayer = Math.max(4, Math.floor((inBox ? 4 * hx * hz : Math.PI * Rp * Rp) / 900));
  const bodies = [];
  keys.forEach((key, i) => {
    const g = geo(key), bb = g.boundingBox, sz = new THREE.Vector3(); bb.getSize(sz);
    const he = new CANNON.Vec3(sz.x / 20, sz.y / 20, sz.z / 20);
    const b = new CANNON.Body({ mass: Math.max(0.2, sz.x * sz.y * sz.z / 1000), shape: new CANNON.Box(he), linearDamping: 0.08, angularDamping: 0.15 });
    b.sleepSpeedLimit = 0.6; b.sleepTimeLimit = 0.25;
    const a = rnd(0, Math.PI * 2), r = Math.sqrt(R()) * Rp / 10;
    const y = 1.5 + Math.floor(i / perLayer) * 2.6 + rnd(0, 1.2);
    if (inBox) b.position.set(rnd(-hx, hx) * 0.085, y, rnd(-hz, hz) * 0.085); else b.position.set(Math.cos(a) * r, y, Math.sin(a) * r);
    // bias: most pieces land flat (studs up / down), some on their sides
    const mode = R();
    // upside down more often than before: red 2x3 / 2x4 seen from below were frequent in real photos
    if (mode < 0.45) b.quaternion.setFromEuler(rnd(-0.3, 0.3), rnd(0, 6.28), rnd(-0.3, 0.3));
    else if (mode < 0.68) b.quaternion.setFromEuler(Math.PI + rnd(-0.3, 0.3), rnd(0, 6.28), rnd(-0.3, 0.3));
    else b.quaternion.setFromEuler(rnd(0, 6.28), rnd(0, 6.28), rnd(0, 6.28));
    b.velocity.set(rnd(-5, 5), rnd(-10, 0), rnd(-5, 5));
    world.addBody(b); bodies.push(b);
  });
  for (let s = 0; s < 600; s++) {
    world.step(1 / 100);
    if (s % 30 === 29 && bodies.every(b => b.sleepState === CANNON.Body.SLEEPING)) break;
  }
  keys.forEach((key, i) => {
    const b = bodies[i];
    // LDraw winding is not consistent: draw both faces (three.js flips the normal for back faces)
    const mat = new THREE.MeshPhysicalMaterial({ roughness: 0.3, clearcoat: 0.5, clearcoatRoughness: 0.2, side: key.startsWith('ld') ? THREE.DoubleSide : THREE.FrontSide });
    const mesh = new THREE.Mesh(geo(key), mat);
    mesh.position.set(b.position.x * 10, b.position.y * 10, b.position.z * 10);
    mesh.quaternion.set(b.quaternion.x, b.quaternion.y, b.quaternion.z, b.quaternion.w);
    mesh.castShadow = mesh.receiveShadow = true;
    scene.add(mesh);
    pieces.push({ key, mesh, mat });
  });
  if (!inBox && R() < (scatter ? 0.5 : 0.25)) addBasePlates(Rp);
  if (MODE === 'set') addGlass(inBox, hx, hz, Rp);
  return Rp;
}

const LOOKALIKE = new Set(['b2x3', 'b1x4', 'b1x2', 'b2x2', 'b1x6', 'b2x6', 'p2x4', 'p2x3', 's2x2', 's4x2', 's2x3', 'fence']);
const ROUND_WHITE = new Set(['ld6141', 'ld4073', 'ld3062b', 'ld4032', 'ld3941', 'ld14769', 'ld4070', 'ld98138', 'ld85861', 'ld2654', 'ld4589', 'ld3960', 'ld4740']);
function colourAll() {
  // every shape brick is a target in any solid colour; reds as often as in real collections
  const targets = [];
  pieces.forEach((p, i) => {
    let col, trans = false;
    if (R() < 0.1) col = wpick(REDS)[0];
    else if (!isTarget(p.key) && R() < (MODE === 'set' ? 0.12 : 0.04)) { col = wpick(TRANS)[0]; trans = true; }
    else if (MODE === 'set' && ROUND_WHITE.has(p.key) && R() < 0.35) col = 0xF4F4F4;
    else col = R() < 0.15 ? wpick(HARD)[0] : wpick(PAL)[0];
    if (p.key.startsWith('beam') && R() < 0.7) col = pick([0x05131D, 0xA0A5A9, 0x6C6E68]);
    if (p.key === 'tire') col = 0x1B1B1B;
    setColour(p, col, trans);
    if (p.key === 'ld23448') setColour(p, wpick(TRANS)[0], true);   // windscreens are always transparent
    if ((p.key === 'ld76919' || p.key === 'ld21459') && R() < 0.5) { setColour(p, pick([0xAA7F2E, 0xB08A3C, 0x9C7428])); p.mat.metalness = rnd(0.4, 0.8); }
    // set parts mostly in their colours from the inventory
    const sc = CFG && CFG.colours[p.key.slice(2)];
    if (sc && R() < 0.85) { const [c, tr, me] = wpick(sc); setColour(p, c, !!tr); if (me) { p.mat.metalness = rnd(0.4, 0.8); p.mat.roughness = rnd(0.2, 0.4); } }
    if (isTarget(p.key)) targets.push(i);
  });
  return targets;
}
function colourPile() {
  if (MODE === 'all' || MODE === 'set' || MODE === 'any') return colourAll();
  const redHeavy = R() < 0.15;
  const idx24 = pieces.map((p, i) => p.key === 'b2x4' ? i : -1).filter(i => i >= 0);
  // how many red 2x4 in this view
  let k = R() < 0.12 ? 0 : Math.min(idx24.length, wpick([[1, 4], [2, 4], [3, 3], [4, 2], [5, 1], [6, 1]])[0]);
  const shuffled = idx24.slice().sort(() => R() - 0.5), redSet = new Set(shuffled.slice(0, k));
  const targets = [];
  pieces.forEach((p, i) => {
    let col, trans = false;
    if (p.key === 'b2x4') {
      if (redSet.has(i)) { col = wpick(REDS)[0]; targets.push(i); }
      else col = R() < 0.45 ? wpick(HARD)[0] : wpick(PAL)[0];
    } else {
      // real photos: red 2x3 (seen from below), 1x4, 1x2 and 2x2 bricks are the usual mix-ups, so make them red often
      const redP = LOOKALIKE.has(p.key) ? (redHeavy ? 0.6 : 0.3) : redHeavy ? 0.35 : 0.07;
      if (R() < redP) col = wpick(REDS)[0];
      else if (R() < 0.04) { col = wpick(TRANS)[0]; trans = true; }
      else col = wpick(PAL)[0];
      if (p.key.startsWith('beam') && R() < 0.7) col = pick([0x05131D, 0xA0A5A9, 0x6C6E68]);
      if (p.key === 'tire') col = 0x1B1B1B;
    }
    setColour(p, col, trans);
  });
  return targets;
}
function setColour(p, col, trans = false) {
  const m = p.mat, c = new THREE.Color(col);
  const hs = {}; c.getHSL(hs);
  c.setHSL((hs.h + rnd(-0.012, 0.006) + 1) % 1, THREE.MathUtils.clamp(hs.s + rnd(-0.06, 0.04), 0, 1), THREE.MathUtils.clamp(hs.l + rnd(-0.04, 0.04), 0, 1));
  m.color.copy(c);
  m.metalness = 0; m.roughness = rnd(0.18, 0.5); m.clearcoat = rnd(0, 0.45); m.clearcoatRoughness = rnd(0.08, 0.4);
  if (m.transparent !== trans) { m.transparent = trans; m.needsUpdate = true; }
  m.opacity = trans ? rnd(0.45, 0.7) : 1;
  p.colour = col; p.trans = trans;
}
// fraction of the object's projected bounding box that lies inside the frame
const _v = new THREE.Vector3();
function inFrame(mesh) {
  const bb = mesh.geometry.boundingBox; let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (let i = 0; i < 8; i++) {
    _v.set(i & 1 ? bb.max.x : bb.min.x, i & 2 ? bb.max.y : bb.min.y, i & 4 ? bb.max.z : bb.min.z).applyMatrix4(mesh.matrixWorld).project(camera);
    if (_v.z > 1) return 0;
    x0 = Math.min(x0, _v.x); x1 = Math.max(x1, _v.x); y0 = Math.min(y0, _v.y); y1 = Math.max(y1, _v.y);
  }
  const A = (x1 - x0) * (y1 - y0); if (A <= 0) return 0;
  return Math.max(0, Math.min(x1, 1) - Math.max(x0, -1)) * Math.max(0, Math.min(y1, 1) - Math.max(y0, -1)) / A;
}

function setupView(Rp) {
  const landscape = R() < 0.5;
  const W = landscape ? 640 : 480, H = landscape ? 480 : 640;
  renderer.setSize(W, H, false);
  camera.aspect = W / H; camera.fov = rnd(38, 62); camera.updateProjectionMatrix();
  // look at a point in the pile
  const a = rnd(0, 6.28), r = Math.sqrt(R()) * Rp * 0.7;
  const tgt = new THREE.Vector3(Math.cos(a) * r, rnd(0, 15), Math.sin(a) * r);
  const er = R();
  const elev = THREE.MathUtils.degToRad(pileInBox ? rnd(62, 89.5)
    : pileScatter ? (er < 0.45 ? rnd(20, 42) : er < 0.8 ? rnd(42, 70) : rnd(70, 89.5))
    : er < 0.35 ? rnd(72, 89.5) : er < 0.85 ? rnd(35, 72) : rnd(22, 35)), az = rnd(0, 6.28);
  const viewH = rnd(110, Math.max(160, Math.min(650, Rp * 2.6)));
  const dist = (viewH / 2) / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  camera.position.set(tgt.x + dist * Math.cos(elev) * Math.cos(az), tgt.y + dist * Math.sin(elev), tgt.z + dist * Math.cos(elev) * Math.sin(az));
  camera.up.set(0, 1, 0); camera.lookAt(tgt);
  camera.rotateZ(THREE.MathUtils.degToRad(rnd(-180, 180) * (elev > 1.2 ? 1 : 0.1)));
  // lights
  const warm = rnd(0, 1), tint = new THREE.Color().setRGB(1, 0.86 + 0.14 * (1 - warm) * 0.9, 0.68 + 0.32 * (1 - warm));
  hemi.color.copy(tint); hemi.groundColor.setHSL(rnd(0, 1), rnd(0, 0.2), rnd(0.1, 0.4)); hemi.intensity = rnd(0.1, 0.8);
  const se = THREE.MathUtils.degToRad(rnd(25, 88)), sa = rnd(0, 6.28);
  sun.position.set(Math.cos(se) * Math.cos(sa) * 900, Math.sin(se) * 900, Math.cos(se) * Math.sin(sa) * 900);
  sun.target.position.set(0, 0, 0); sun.color.copy(tint); sun.intensity = rnd(0.4, 2.4);
  const sc = sun.shadow.camera, ext = Rp * 1.6 + 120; sc.left = sc.bottom = -ext; sc.right = sc.top = ext; sc.near = 100; sc.far = 2500; sc.updateProjectionMatrix();
  sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.4;
  fill.position.set(rnd(-1, 1) * 500, rnd(200, 800), rnd(-1, 1) * 500); fill.intensity = rnd(0, 0.8); fill.color.setHSL(rnd(0.05, 0.6), rnd(0, 0.3), 0.8);
  lamp.intensity = R() < 0.25 ? rnd(2e4, 2e5) : 0; lamp.position.set(rnd(-300, 300), rnd(150, 500), rnd(-300, 300)); lamp.color.copy(tint);
  scene.environmentIntensity = rnd(0.1, 0.75);
  scene.background = new THREE.Color().setHSL(rnd(0, 1), rnd(0, 0.3), rnd(0.05, 0.8));
  renderer.toneMapping = R() < 0.25 ? THREE.ACESFilmicToneMapping : THREE.NeutralToneMapping;
  renderer.toneMappingExposure = rnd(0.55, 1.1);
  return [W, H];
}

// ---------- ID pass for labels ----------
const idMats = [];
const occluder = new THREE.MeshBasicMaterial({ toneMapped: false, color: 0x000000 });
function idMat(i) { if (!idMats[i]) idMats[i] = new THREE.MeshBasicMaterial({ toneMapped: false, side: THREE.DoubleSide, color: new THREE.Color().setRGB(((i + 1) & 255) / 255, ((i + 1) >> 8) / 255, 1, THREE.LinearSRGBColorSpace) }); return idMats[i]; }
function idRender(W, H, only = -1) {
  idRT.setSize(W, H);
  const bg = scene.background, env = scene.environment;
  scene.background = null; scene.environment = null; floor.visible = false;
  pieces.forEach((p, i) => { p.mesh.material = idMat(i); p.mesh.visible = !p.hide && (only < 0 || only === i); });
  // base plates occlude (their studs can hide brick edges) but never count; hidden in the solo pass
  const plateMats = plates.map(m => m.material);
  plates.forEach(m => { m.material = occluder; m.visible = only < 0; });
  glass.forEach(m => { m.visible = false; });
  renderer.setRenderTarget(idRT); renderer.setClearColor(0x000000, 0); renderer.clear(); renderer.render(scene, camera);
  const buf = new Uint8Array(W * H * 4); renderer.readRenderTargetPixels(idRT, 0, 0, W, H, buf);
  renderer.setRenderTarget(null);
  pieces.forEach(p => { p.mesh.material = p.mat; p.mesh.visible = !p.hide; });
  plates.forEach((m, i) => { m.material = plateMats[i]; m.visible = true; });
  glass.forEach(m => { m.visible = true; });
  scene.background = bg; scene.environment = env; floor.visible = true;
  return buf;
}
function stats(buf, W, H, ids) {
  const want = new Map(ids.map(i => [i + 1, { n: 0, x0: 1e9, y0: 1e9, x1: -1, y1: -1 }]));
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const o = (y * W + x) * 4; if (buf[o + 2] !== 255) continue;
    const s = want.get(buf[o] + (buf[o + 1] << 8)); if (!s) continue;
    const yy = H - 1 - y; s.n++; if (x < s.x0) s.x0 = x; if (x > s.x1) s.x1 = x; if (yy < s.y0) s.y0 = yy; if (yy > s.y1) s.y1 = yy;
  }
  return want;
}

function postprocess(W, H) {
  post.width = W; post.height = H;
  const blur = R() < 0.5 ? 0 : rnd(0, 1.3);
  pctx.filter = `blur(${blur.toFixed(2)}px) brightness(${rnd(0.85, 1.15).toFixed(2)}) contrast(${rnd(0.85, 1.15).toFixed(2)}) saturate(${rnd(0.85, 1.2).toFixed(2)})`;
  pctx.drawImage(renderer.domElement, 0, 0); pctx.filter = 'none';
  const sig = rnd(0, 9);
  if (sig > 1) {
    const img = pctx.getImageData(0, 0, W, H), d = img.data;
    for (let i = 0; i < d.length; i += 4) { const n = (R() + R() + R() - 1.5) * sig; d[i] += n + (R() - 0.5) * sig * 0.6; d[i + 1] += n; d[i + 2] += n + (R() - 0.5) * sig * 0.6; }
    pctx.putImageData(img, 0, 0);
  }
  return post.toDataURL('image/jpeg', rnd(0.6, 0.95));
}

window.genPile = function (seed, views = 4, mode = 'red') {
  R = mulberry32(seed); MODE = mode;
  const t0 = performance.now();
  const Rp = buildPile();
  const tPhys = performance.now() - t0;
  const out = [];
  for (let v = 0; v < views; v++) {
    const targets = colourPile();
    paintFloor();
    const [W, H] = setupView(Rp);
    scene.updateMatrixWorld(true);
    const labels = []; let recoloured = 0;
    pieces.forEach(p => { p.hide = false; p.mesh.visible = true; });
    if (MODE === 'any' && targets.length) {
      // label every part that is at least 30 % visible; less visible parts stay in the heap unlabelled
      const all = stats(idRender(W, H), W, H, targets);
      for (const t of targets) {
        const s = all.get(t + 1); if (s.n < 30) continue;
        const fr = inFrame(pieces[t].mesh); if (fr < 0.5) continue;
        const vis = s.n / Math.max(1, stats(idRender(W, H, t), W, H, [t]).get(t + 1).n);
        if (vis >= 0.3) labels.push([0, (s.x0 + s.x1 + 1) / 2 / W, (s.y0 + s.y1 + 1) / 2 / H, (s.x1 - s.x0 + 1) / W, (s.y1 - s.y0 + 1) / H, +vis.toFixed(2)]);
      }
    } else if ((MODE === 'all' || MODE === 'set') && targets.length) {
      // a half-hidden or frame-cut 2x8 looks like a 2x6: such pieces are removed from the view, not left unlabelled
      let all = stats(idRender(W, H), W, H, targets); const keep = [];
      for (const t of targets) {
        const s = all.get(t + 1); if (s.n < 40) continue;
        const fr = inFrame(pieces[t].mesh);
        const vis = s.n / Math.max(1, stats(idRender(W, H, t), W, H, [t]).get(t + 1).n);
        if (fr >= 0.75 && vis >= 0.7) keep.push([t, vis]); else { pieces[t].hide = true; recoloured++; }
      }
      if (recoloured) { pieces.forEach(p => { p.mesh.visible = !p.hide; }); all = stats(idRender(W, H), W, H, keep.map(k => k[0])); }
      for (const [t, vis] of keep) {
        const s = all.get(t + 1);
        labels.push([classOf(pieces[t].key), (s.x0 + s.x1 + 1) / 2 / W, (s.y0 + s.y1 + 1) / 2 / H, (s.x1 - s.x0 + 1) / W, (s.y1 - s.y0 + 1) / H, +vis.toFixed(2)]);
      }
    } else if (targets.length) {
      const all = stats(idRender(W, H), W, H, targets);
      for (const t of targets) {
        const s = all.get(t + 1); if (s.n === 0) continue;
        const solo = stats(idRender(W, H, t), W, H, [t]).get(t + 1);
        const vis = s.n / Math.max(1, solo.n), fr = inFrame(pieces[t].mesh);
        if (vis >= 0.5 && fr >= 0.6 && s.n >= 40) {
          labels.push([0, (s.x0 + s.x1 + 1) / 2 / W, (s.y0 + s.y1 + 1) / 2 / H, (s.x1 - s.x0 + 1) / W, (s.y1 - s.y0 + 1) / H, +vis.toFixed(2)]);
        } else { // not clearly a visible red 2x4: make it another colour so the image has no unlabeled red 2x4
          setColour(pieces[t], R() < 0.5 ? wpick(HARD)[0] : wpick(PAL)[0]); recoloured++;
        }
      }
    }
    renderer.render(scene, camera);
    const jpg = postprocess(W, H);
    out.push({ jpg, labels, W, H, nTargets: targets.length, recoloured });
  }
  return { inBox: pileInBox, views: out, n: pieces.length, tPhys, tTotal: performance.now() - t0 };
};
window.ready = true;
