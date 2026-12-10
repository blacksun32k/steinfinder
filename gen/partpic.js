// Renders one picture per set part from the LDraw meshes (gen/ldraw/*.bin), for the part list in the app.
// Driven by partpic.cjs: window.pic(keys, colour, trans, metal) -> data URL (WebP, transparent background)
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
const S = 192;
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setSize(S, S); renderer.setPixelRatio(2); renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.45;
const sun = new THREE.DirectionalLight(0xffffff, 1.5); sun.position.set(-50, 120, -70); scene.add(sun);
scene.add(new THREE.HemisphereLight(0xffffff, 0x333333, 0.35));
const cam = new THREE.PerspectiveCamera(22, 1, 1, 5000);
async function geo(k) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(await (await fetch(`ldraw/${k}.bin`)).arrayBuffer()), 3));
  g.computeVertexNormals(); return g;
}
window.pic = async (keys, col, trans, metal, yaw, rx = 0, rz = 0) => {
  const grp = new THREE.Group();
  const c = new THREE.Color(col), hsl = {}; c.getHSL(hsl);
  const mat = new THREE.MeshPhysicalMaterial({ color: c, roughness: metal ? 0.3 : 0.35, metalness: metal ? 0.5 : 0, clearcoat: metal ? 0 : 0.25,
    transparent: !!trans, opacity: trans ? 0.6 : 1, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
  const edge = new THREE.LineBasicMaterial({ color: hsl.l < 0.18 ? 0x6b7680 : new THREE.Color(col).multiplyScalar(0.45), transparent: true, opacity: 0.8 });
  let x = 0;
  for (const k of keys) {
    const g = await geo(k); g.computeBoundingBox(); const w = g.boundingBox.max.x - g.boundingBox.min.x;
    const m = new THREE.Mesh(g, mat), e = new THREE.LineSegments(new THREE.EdgesGeometry(g, 35), edge);
    const o = new THREE.Group(); o.add(m, e); o.position.x = x + w / 2; x += w + 6; grp.add(o);
  }
  grp.position.x = -(x - 6) / 2;
  const tilt = new THREE.Group(); tilt.add(grp); tilt.rotation.set(rx, 0, rz);
  const holder = new THREE.Group(); holder.add(tilt); holder.rotation.y = yaw; scene.add(holder);
  const box = new THREE.Box3().setFromObject(holder), sph = box.getBoundingSphere(new THREE.Sphere());
  const dir = new THREE.Vector3(-0.9, 1.0, -1.35).normalize(), dist = sph.radius / Math.sin(THREE.MathUtils.degToRad(cam.fov / 2)) * 1.02;
  cam.position.copy(sph.center).addScaledVector(dir, dist); cam.lookAt(sph.center); cam.near = dist / 10; cam.far = dist * 10; cam.updateProjectionMatrix();
  renderer.setClearColor(0x000000, 0); renderer.render(scene, cam);
  const url = renderer.domElement.toDataURL('image/webp', 0.92);
  scene.remove(holder); return url;
};
window.ready = true;
