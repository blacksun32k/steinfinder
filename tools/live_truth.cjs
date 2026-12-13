// node livetruth.cjs <pw> <app> <index> <model json> <y4m> <out json>: live view of 41375, every 0.5 s the camera frame plus the markers shown on it
const [, , pwDir, appDir, index, model, cam, out] = process.argv;
const { chromium } = require(pwDir); const fs = require('fs'), path = require('path');
const TYPES = { '.html': 'text/html', '.mjs': 'application/javascript', '.js': 'application/javascript', '.json': 'application/json', '.wasm': 'application/wasm', '.webp': 'image/webp', '.jpg': 'image/jpeg' };
(async () => {
  const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--use-file-for-fake-video-capture=' + cam] });
  const ctx = await b.newContext({ viewport: { width: 412, height: 915 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const A = "    $('num').textContent = vis.length;";
  await ctx.route('http://localhost:8765/**', r => { let f = path.join(appDir, decodeURIComponent(new URL(r.request().url()).pathname)), body;
    if (f.endsWith(path.sep)) { body = fs.readFileSync(index, 'utf8').replace(/\r\n/g, '\n'); if (body.split(A).length !== 2) throw new Error('anchor');
      body = body.replace(A, A + "\n    if (t - (window.__g || 0) > 500) { window.__g = t; (window.__rec = window.__rec || []).push({ t, vw, vh, pic: logPic(video, 0, 0, vw, vh, 320, .8), lost: live.cam ? live.cam.lost : 0, tr: vis.map(tr => { if (typeof inView === 'function') return { ...inView(tr, t), c: vc(tr) }; const a = Math.min(t - tr.last, LIVE.AHEAD); return { x: tr.x + tr.vx * a, y: tr.y + tr.vy * a, w: tr.w, h: tr.h, c: vc(tr) }; }) }); }"); f = 'x.html'; }
    else if (f.endsWith('model_41375.json')) body = fs.readFileSync(model);
    else { if (!fs.existsSync(f)) return r.fulfill({ status: 404, body: '' }); body = fs.readFileSync(f); }
    r.fulfill({ status: 200, body, contentType: TYPES[path.extname(f)] || 'application/octet-stream' }); });
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto('http://localhost:8765/'); await p.evaluate(() => localStorage.clear()); await p.reload();
  const idle = () => p.waitForFunction(() => !document.getElementById('busy').classList.contains('on') && !document.getElementById('golive').disabled, null, { timeout: 120000 });
  await ctx.route('https://api.brickognize.com/**', r => r.abort()); await idle(); await p.click('#m_41375'); await p.waitForTimeout(300); await idle();
  await ctx.unroute('https://api.brickognize.com/**'); await p.click('#golive'); await p.waitForTimeout(34000);
  fs.writeFileSync(out, JSON.stringify(await p.evaluate(() => window.__rec))); console.log(path.basename(out), '|', (await p.textContent('#stats')).slice(0, 90), '|', errs.join('/') || 'keine Fehler'); await b.close();
})();
