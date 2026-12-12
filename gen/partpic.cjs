// node partpic.cjs <app/index.html> <out dir> [part,part,...]: one WebP per part of SET71780 (or only the listed ones), named after the part number
// node partpic.cjs <pics.json from tools/make_set.py> <out dir>: the same for another set (meshes from env LDRAW, default ldraw/)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const [, , html, out, only] = process.argv;
const TYPES = { '.html': 'text/html', '.js': 'application/javascript', '.json': 'application/json' };
const fromJson = html.endsWith('.json'), list = fromJson ? JSON.parse(fs.readFileSync(html, 'utf8')) : [];
const src = fromJson ? '' : fs.readFileSync(html, 'utf8'), blk = src.slice(src.indexOf('const SET71780'), src.indexOf(']}', src.indexOf('const SET71780')));
const parts = fromJson ? list.map(o => [o.no, o]) : [...blk.matchAll(/\['([^']+)',\s*'[^']+',\s*'[^']+',\s*'(\w+)'/g)].map(m => [m[1], m[2]]).filter(([no]) => !only || only.split(',').includes(no));
const C = { black: [0x2A2A2A], trans: [0x7A5A3A, 1], orange: [0xF8BB3D], red: [0xC91A09], grey: [0xA0A5A9], tan: [0xE4CD9E], brown: [0x582A12], gold: [0xD9B25A, 0, 1], yellow: [0xF2CD37] };
const LD = { '4085d': ['4085c'] }; // LDraw has the older mould of the same shape
const YAW = { '28324': 0.3, '23448': 0.3, '76919': 0, '21459': 0, '3829c01': 3.6 };
(async () => {
  const b = await chromium.launch({ args: ['--ignore-gpu-blocklist', '--enable-gpu'] });
  const p = await b.newPage(); p.on('pageerror', e => console.error('pageerror', e.message));
  await p.route('http://gen.local/**', r => { const u = decodeURIComponent(new URL(r.request().url()).pathname);
    const f = process.env.LDRAW && u.startsWith('/ldraw/') ? path.join(process.env.LDRAW, u.slice(7)) : path.join(__dirname, u);
    if (!fs.existsSync(f)) return r.fulfill({ status: 404, body: '' }); r.fulfill({ status: 200, body: fs.readFileSync(f), contentType: TYPES[path.extname(f)] || 'application/octet-stream' }); });
  await p.goto('http://gen.local/partpic.html'); await p.waitForFunction('window.ready === true');
  fs.mkdirSync(out, { recursive: true }); let tot = 0;
  for (const [no, ck] of parts) {
    const [col, trans, metal] = fromJson ? [ck.hex, ck.trans, ck.metal] : C[ck]; const keys = fromJson ? [ck.ld] : LD[no] || no.split('/');
    const url = await p.evaluate(a => window.pic(...a), [keys, col, !!trans, !!metal, YAW[no] ?? 0.5]);
    const buf = Buffer.from(url.split(',')[1], 'base64'), f = path.join(out, no.replace('/', '-') + '.webp');
    fs.writeFileSync(f, buf); tot += buf.length; if (!fromJson) console.log(no, ck, buf.length);
  }
  console.log(parts.length, 'Bilder,', (tot / 1024).toFixed(0), 'KB'); await b.close();
})();
