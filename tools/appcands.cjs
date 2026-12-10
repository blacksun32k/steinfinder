// Runs the app (Brickognize on, set 71780) on photos and dumps its candidates with the Brickognize verdicts (used by tools/multicrop.py).
//   node tools/appcands.cjs <playwright dir> <app dir> <out json> <photo>...   (INDEX=<file> serves another index.html, e.g. an older version)
const [, , pwDir, appDir, outFile, ...photos] = process.argv;
const { chromium } = require(pwDir);
const fs = require('fs'), path = require('path');
const TYPES = { '.html': 'text/html', '.mjs': 'application/javascript', '.js': 'application/javascript', '.json': 'application/json', '.wasm': 'application/wasm', '.jpg': 'image/jpeg', '.webp': 'image/webp' };
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1000, height: 1400 } });
  await ctx.route('http://localhost:8765/**', r => {
    let f = path.join(appDir, decodeURIComponent(new URL(r.request().url()).pathname)); if (f.endsWith(path.sep)) f += 'index.html';
    if (!fs.existsSync(f)) return r.fulfill({ status: 404, body: '' });
    let body = fs.readFileSync(f);
    if (f.endsWith('index.html')) { if (process.env.INDEX) body = fs.readFileSync(process.env.INDEX);
      let t = body.toString('utf8');
      const a = "  if (note) $('src').textContent = note;";
      if (!t.includes(a)) throw new Error('anchor');
      t = t.replace(a, a + "\n  window.__dump = { W, H, cands: cands.map(b => ({ x: b.x, y: b.y, w: b.w, h: b.h, s: b.s, c: b.c, c0: b.c0, bg: b.bg ? { ok: b.bg.ok, ci: b.bg.ci, id: b.bg.id, why: b.bg.why, score: b.bg.score, col: b.bg.col } : null })) };");
      body = Buffer.from(t, 'utf8');
    }
    r.fulfill({ status: 200, body, contentType: TYPES[path.extname(f)] || 'application/octet-stream' });
  });
  let bgCalls = 0; ctx.on('request', r => { if (r.url().includes('brickognize')) bgCalls++; });
  const p = await ctx.newPage(); const logs = [];
  p.on('console', m => { if (m.type() !== 'log') logs.push(m.type() + ': ' + m.text()); });
  p.on('pageerror', e => logs.push('pageerror: ' + e.message));
  await p.goto('http://localhost:8765/'); await p.evaluate(() => localStorage.clear()); await p.reload();
  const idle = () => p.waitForFunction(() => !document.getElementById('busy').classList.contains('on') && !document.getElementById('golive').disabled, null, { timeout: 300000 });
  await idle(); await p.click('#m_71780'); await idle(); await p.waitForTimeout(500);
  console.log('bg', await p.isChecked('#bgchk'), 'deep', await p.isChecked('#deep'), 'colchk', await p.isChecked('#colchk'));
  const out = {};
  for (const ph of photos) {
    const n0 = bgCalls;
    await p.evaluate(() => { window.__dump = null; });
    await p.setInputFiles('#pick', ph); await p.waitForTimeout(800); await idle(); await p.waitForFunction(() => window.__dump, null, { timeout: 300000 });
    const d = await p.evaluate(() => window.__dump);
    d.num = await p.textContent('#num'); d.hits = (await p.$$eval('.hit', els => els.map(e => e.textContent.replace(/\s+/g, ' ').trim())));
    out[path.basename(ph)] = d;
    console.log(path.basename(ph), '| Treffer', d.num, '|', await p.textContent('#src'), `| ${bgCalls - n0} Anfragen`, '|', d.hits.join(' | '));
    fs.writeFileSync(outFile, JSON.stringify(out));
  }
  console.log(logs.join('\n') || 'no errors');
  await b.close();
})();
