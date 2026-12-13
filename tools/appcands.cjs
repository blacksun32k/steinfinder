// Runs the app (Brickognize on, set 71780) on photos and dumps its candidates with the Brickognize verdicts (used by tools/multicrop.py).
//   node tools/appcands.cjs <playwright dir> <app dir> <out json> <photo>...   (INDEX=<file> serves another index.html, e.g. an older version;
//   SET=41375 another set, BGLAT=<ms> answers from the cache take that long, as on the phone, so the printed times are comparable)
const [, , pwDir, appDir, outFile, ...photos] = process.argv;
const { chromium } = require(pwDir);
const fs = require('fs'), path = require('path');
const SET = process.env.SET || '71780', LAT = +(process.env.BGLAT || 0);
const TYPES = { '.html': 'text/html', '.mjs': 'application/javascript', '.js': 'application/javascript', '.json': 'application/json', '.wasm': 'application/wasm', '.jpg': 'image/jpeg', '.webp': 'image/webp' };
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1000, height: 1400 } });
  await ctx.route('http://localhost:8765/**', r => {
    let f = path.join(appDir, decodeURIComponent(new URL(r.request().url()).pathname)); if (f.endsWith(path.sep)) f += 'index.html';
    if (!fs.existsSync(f)) return r.fulfill({ status: 404, body: '' });
    let body = fs.readFileSync(f);
    // MODEL=<file>: a test model in place of app/model_71780.json (the app folder stays as it is)
    if (process.env.MODEL && f.endsWith(`model_${SET}.json`)) body = fs.readFileSync(process.env.MODEL);
    if (f.endsWith('index.html')) { if (process.env.INDEX) body = fs.readFileSync(process.env.INDEX);
      let t = body.toString('utf8');
      const a = "  if (note) $('src').textContent = note;";
      if (!t.includes(a)) throw new Error('anchor');
      t = t.replace(a, a + "\n  window.__dump = { W, H, cands: cands.map(b => ({ x: b.x, y: b.y, w: b.w, h: b.h, s: b.s, c: b.c, c0: b.c0, bg: b.bg ? { ok: b.bg.ok, ci: b.bg.ci, id: b.bg.id, why: b.bg.why, score: b.bg.score, col: b.bg.col } : null })) };");
      body = Buffer.from(t, 'utf8');
    }
    r.fulfill({ status: 200, body, contentType: TYPES[path.extname(f)] || 'application/octet-stream' });
  });
  // Brickognize answers are cached by crop (BGCACHE=<json file>): the same crop is never sent twice
  let bgCalls = 0, bgNew = 0, nextAt = 0; const GAP = +(process.env.BGGAP || 800); const crypto = require('crypto'), CF = process.env.BGCACHE, cache = CF && fs.existsSync(CF) ? JSON.parse(fs.readFileSync(CF)) : {};
  await ctx.route('https://api.brickognize.com/**', async r => {
    bgCalls++; const body = r.request().postDataBuffer() || Buffer.alloc(0), i = body.indexOf(Buffer.from([0xff, 0xd8])), j = body.lastIndexOf(Buffer.from([0xff, 0xd9]));
    const key = crypto.createHash('md5').update(i >= 0 && j > i ? body.subarray(i, j + 2) : body).digest('hex');
    if (CF && cache[key] && LAT) await new Promise(res => setTimeout(res, LAT));
    if (CF && cache[key]) return r.fulfill({ status: 200, contentType: 'application/json', body: cache[key] });
    const now = Date.now(), wait = Math.max(0, nextAt - now); nextAt = Math.max(now, nextAt) + GAP; // gentle: at most one new request per GAP ms
    if (wait) await new Promise(res => setTimeout(res, wait));
    const resp = await r.fetch(); const txt = await resp.text(); bgNew++;
    if (CF && resp.status() === 200) { cache[key] = txt; fs.writeFileSync(CF, JSON.stringify(cache)); }
    return r.fulfill({ response: resp, body: txt });
  });
  const p = await ctx.newPage(); const logs = [];
  p.on('console', m => { if (m.type() !== 'log') logs.push(m.type() + ': ' + m.text()); });
  p.on('pageerror', e => logs.push('pageerror: ' + e.message));
  await p.goto('http://localhost:8765/'); await p.evaluate(() => localStorage.clear()); await p.reload();
  const idle = () => p.waitForFunction(() => !document.getElementById('busy').classList.contains('on') && !document.getElementById('golive').disabled, null, { timeout: 300000 });
  await idle(); await p.click('#m_' + SET); await idle(); await p.waitForTimeout(500);
  console.log('bg', await p.isChecked('#bgchk'), 'deep', await p.isChecked('#deep'), 'colchk', await p.isChecked('#colchk'));
  const out = {};
  for (const ph of photos) {
    const n0 = bgCalls, m0 = bgNew, t0 = Date.now();
    await p.evaluate(() => { window.__dump = null; });
    await p.setInputFiles('#pick', ph); await p.waitForTimeout(800); await idle(); await p.waitForFunction(() => window.__dump, null, { timeout: 300000 });
    const d = await p.evaluate(() => window.__dump);
    d.num = await p.textContent('#num'); d.hits = (await p.$$eval('.hit', els => els.map(e => e.textContent.replace(/\s+/g, ' ').trim())));
    out[path.basename(ph)] = d;
    console.log(path.basename(ph), '| Treffer', d.num, '|', await p.textContent('#src'), `| ${bgCalls - n0} Anfragen (${bgNew - m0} neu), ${((Date.now() - t0) / 1000).toFixed(1)} s`, '|', d.hits.join(' | '));
    fs.writeFileSync(outFile, JSON.stringify(out));
  }
  console.log(logs.join('\n') || 'no errors');
  await b.close();
})();
