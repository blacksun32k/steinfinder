// Drives scene.html in headless Chromium and writes a YOLO dataset.
// usage: node run.cjs <outDir> <startSeed> <numPiles> [workers] [views]   (env MODE=all: 11 brick shapes; MODE=set: set parts from gen/ldraw; MODE=any: every part, one class)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');

const [, , outDir = '../data', start = '1', count = '4', workers = '2', views = '4'] = process.argv;
const ROOT = __dirname;
const TYPES = { '.html': 'text/html', '.js': 'application/javascript', '.mjs': 'application/javascript', '.json': 'application/json' };

(async () => {
  // GPU=1 uses the real graphics card (much faster on a desktop); default is software rendering (works everywhere)
  const args = process.env.GPU === '1' ? ['--ignore-gpu-blocklist', '--enable-gpu'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
  const browser = await chromium.launch({ args, headless: process.env.GPU !== '1' || process.env.HEADLESS === '1' });
  for (const s of ['train', 'val']) for (const k of ['images', 'labels']) fs.mkdirSync(path.join(outDir, k, s), { recursive: true });
  let next = +start; const end = +start + +count; let done = 0, boxes = 0; const t0 = Date.now();
  async function worker(id) {
    const page = await browser.newPage();
    page.on('pageerror', e => console.error('pageerror', id, e.message));
    page.on('console', m => { if (m.type() === 'error') console.error('console', id, m.text()); });
    await page.route('http://gen.local/**', route => {
      // LDRAW: another mesh folder (tools/ldraw2mesh.py); SETCFG: another set (tools/make_set.py)
      const u = decodeURIComponent(new URL(route.request().url()).pathname);
      const f = u === '/setcfg.json' ? (process.env.SETCFG || path.join(ROOT, 'none'))
        : process.env.LDRAW && u.startsWith('/ldraw/') ? path.join(process.env.LDRAW, u.slice(7)) : path.join(ROOT, u);
      if (!fs.existsSync(f)) return route.fulfill({ status: 404, body: '' });
      route.fulfill({ status: 200, body: fs.readFileSync(f), contentType: TYPES[path.extname(f)] || 'application/octet-stream' });
    });
    await page.goto('http://gen.local/scene.html');
    await page.waitForFunction('window.ready === true', null, { timeout: 60000 });
    while (next < end) {
      const seed = next++;
      const r = await page.evaluate(([s, v, m]) => window.genPile(s, v, m), [seed, +views, process.env.MODE || 'red']);
      const split = seed % 10 === 0 ? 'val' : 'train';
      r.views.forEach((v, i) => {
        const name = `p${String(seed).padStart(6, '0')}_${i}`;
        fs.writeFileSync(path.join(outDir, 'images', split, name + '.jpg'), Buffer.from(v.jpg.split(',')[1], 'base64'));
        fs.writeFileSync(path.join(outDir, 'labels', split, name + '.txt'), v.labels.map(l => l.slice(0, 5).map((x, j) => j ? x.toFixed(6) : x).join(' ')).join('\n') + (v.labels.length ? '\n' : ''));
        boxes += v.labels.length;
      });
      done++;
      if (process.env.DEBUG) console.log('pile', seed, 'n', r.n, 'box', r.inBox, 'labels', r.views.map(v => v.labels.length).join(','), 'targets', r.views.map(v => v.nTargets).join(','), 'recol', r.views.map(v => v.recoloured).join(','));
      if (done % 10 === 0 || done === +count) console.log(`piles ${done}/${count} imgs ${done * +views} boxes ${boxes} | last: n=${r.n} phys=${r.tPhys.toFixed(0)}ms total=${r.tTotal.toFixed(0)}ms | ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
  }
  await Promise.all(Array.from({ length: +workers }, (_, i) => worker(i)));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
