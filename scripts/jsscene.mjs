// Record a motion-graphics scene (scenes/engine.html + a scene .js) frame by frame in headless Chromium, encode with ffmpeg.
//   node scripts/jsscene.mjs <scene.js> <out.mp4> [--fps 24] [--dur seconds] [--still t out.jpg]
//   node scripts/jsscene.mjs <scene.js> <spans.json> --typing     typing spans, for typewriter SFX
//   node scripts/jsscene.mjs <scene.js> <hits.json> --texts [--zone x0,y0,x1,y1]  scene text inside the top-right source label (lookcheck)
//   node scripts/jsscene.mjs <scene.js> <out.mov> --alpha           transparent overlay (bg 'none', vignette 0) for a media_overlay fx clip
//   node scripts/jsscene.mjs <scene.js> <events.json> --events     K.stamp/flash/burst/flashAt times, for SFX
//   --look paper|dark|none   override the film look (default: brief.json "look", archival films paper)
//   --lang vi|es|en                                                  language of fixed UI words in a scene (default en)
//   --engine paper           the page that draws the scene: scenes/paper/engine.html (paper kit, genre "giay"; stubs from
//                            scripts/paper_fx.py) in the place of scenes/engine.html. No look, typing, texts or events there.
// The scene file sets window.SCENE = {duration, bg, draw(c, t, L)}; see docs/SCENES.md.
import fs from 'fs'; import http from 'http'; import path from 'path'; import { spawn, spawnSync } from 'child_process';
import { fileURLToPath } from 'url';
import { chromium } from 'playwright-core';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2), opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const sceneFile = path.resolve(args[0]), out = path.resolve(args[1]);
if (!sceneFile.startsWith(ROOT)) throw new Error('scene file must be inside the workspace');
const FPS = +opt('--fps', 24);

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.ttf': 'font/ttf', '.json': 'application/json',
                '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg' };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(p).toLowerCase()] || 'application/octet-stream' }); fs.createReadStream(p).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const port = server.address().port;

const browser = await chromium.launch({ headless: true, args: ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=d3d11'] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
let err = null; page.on('pageerror', e => { err = e; console.error('page error:', e.message); });
const ENGINE = opt('--engine', null);  // a kit with its own page (scenes/<kit>/engine.html); every other scene uses scenes/engine.html as before
if (ENGINE && !/^[a-z]+$/.test(ENGINE)) throw new Error('--engine takes a kit name, e.g. paper');
await page.goto(`http://127.0.0.1:${port}/scenes/${ENGINE ? ENGINE + '/' : ''}engine.html`);
const rel = '/' + path.relative(ROOT, sceneFile).split(path.sep).join('/');
await page.evaluate(l => { window.LANG = l; }, opt('--lang', 'en'));  // scenes that print fixed UI words (subscribe.js) read it
// film look from projects/<id>/brief.json ("look": paper | dark; archival default paper since 2026-11-14), or --look
let LOOK = opt('--look', null);
if (!LOOK) { const b = path.join(path.dirname(sceneFile), '..', 'brief.json');
  if (fs.existsSync(b)) { const br = JSON.parse(fs.readFileSync(b, 'utf8')); LOOK = br.look || (br.genre === 'story' || br.genre === 'giay' ? 'none' : 'paper'); } }
if (args.includes('--alpha') && !opt('--look', null)) LOOK = null;  // transparent overlays (subscribe) keep their own colours
const info = await page.evaluate(([s, l]) => window.setup(s, l), [rel, LOOK]);
const DUR = +opt('--dur', info.duration || 6);

if (args.includes('--typing')) {  // spans [[a, b], ...] (scene seconds) where L.typed() is still typing, for typewriter SFX
  const spans = []; let a = null;
  for (let i = 0; i <= Math.ceil(DUR * FPS); i++) {
    const on = await page.evaluate(t => { window.renderAt(t); return window.__typing; }, i / FPS);
    if (on && a === null) a = i / FPS;
    if (!on && a !== null) { spans.push([+a.toFixed(3), +(i / FPS).toFixed(3)]); a = null; }
  }
  if (a !== null) spans.push([+a.toFixed(3), +DUR.toFixed(3)]);
  fs.writeFileSync(out, JSON.stringify(spans));
} else if (args.includes('--texts')) {  // [[text, t, x0, y0, x1, y1], ...]: scene text boxes in the top-right source-label zone (render.py label), every 0.5 s
  const Z = opt('--zone', '840,22,1880,92').split(',').map(Number);  // the clip's real label box from render.credit_layer (lookcheck)
  const hits = await page.evaluate(([dur, Z]) => {
    const seen = new Map();
    for (let t = 0.25; t < dur; t += 0.5) { window.__texts = []; window.renderAt(t);
      for (const [v, x0, y0, x1, y1] of window.__texts) if (x1 > Z[0] && x0 < Z[2] && y1 > Z[1] && y0 < Z[3] && !seen.has(v)) seen.set(v, [v, +t.toFixed(2), Math.round(x0), Math.round(y0), Math.round(x1), Math.round(y1)]); }
    window.__texts = null; return [...seen.values()];
  }, [DUR, Z]);
  fs.writeFileSync(out, JSON.stringify(hits));
} else if (args.includes('--events')) {  // [[kind, t0], ...] of every K.stamp / K.flash / K.burst / K.flashAt the scene calls (scene seconds), for SFX
  const ev = await page.evaluate(([dur, fps]) => {
    const seen = new Map(), idx = { stamp: 6, flash: 5, burst: 5, flashAt: 2 };
    for (const k of Object.keys(idx)) { const f = K[k]; if (!f) continue; K[k] = function (...a) { const t0 = +a[idx[k]]; if (isFinite(t0)) seen.set(k + '|' + t0.toFixed(2), [k, +t0.toFixed(2), k === 'stamp' ? String(a[2]) : '']); return f.apply(this, a); }; }
    for (let i = 0; i <= Math.ceil(dur * fps); i++) window.renderAt(i / fps);
    return [...seen.values()].sort((x, y) => x[1] - y[1]);
  }, [DUR, 4]);
  fs.writeFileSync(out, JSON.stringify(ev));
} else if (args.includes('--still')) {  // one frame as jpg, for checking
  const i = args.indexOf('--still'), t = +args[i + 1];
  await page.evaluate(t => window.renderAt(t), t); await page.screenshot({ path: out, type: 'jpeg', quality: 90 });
} else {
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const alpha = args.includes('--alpha');  // PNG frames with transparency -> PNG-in-MOV (rgba), read by render_fx.MediaLayer
  if (alpha) await page.evaluate(() => { document.documentElement.style.background = document.body.style.background = 'transparent'; });
  // Speed (bench 2026-12-06, 56 Hiroshima scenes, i5-14600KF + 4070 Ti SUPER): the frame grab was the cost (~35 ms page.screenshot,
  // drawing ~1 ms). Reading the frame off the scene canvas (~17 ms, pixel-identical: SSIM 1.0) + NVENC cq 14 (SSIM/PSNR >= x264 crf 16)
  // + 6 scenes at a time = 2.3x faster than screenshot + x264 + 3. JSSCENE_SHOT=shot / JSSCENE_ENC=x264 bring back the old path.
  const NV = (process.env.JSSCENE_ENC || 'nvenc') === 'nvenc';  // NVENC: the GPU encodes, the CPU only draws and grabs frames
  const enc = alpha ? ['-c:v', 'png', '-pix_fmt', 'rgba', out]
    : NV ? ['-c:v', 'h264_nvenc', '-preset', 'p5', '-tune', 'hq', '-rc', 'vbr', '-cq', process.env.JSSCENE_CQ || '14', '-b:v', '0', '-profile:v', 'high', '-pix_fmt', 'yuv420p', out]
    : ['-c:v', 'libx264', '-preset', 'medium', '-crf', process.env.JSSCENE_CRF || '16', '-pix_fmt', 'yuv420p', out];
  const PROF = process.env.JSSCENE_PROF === '1', tm = { draw: 0, shot: 0, pipe: 0 }, now = () => performance.now();
  // the scene pages (scenes/engine.html, scenes/paper/engine.html) draw the whole frame on one 1920x1080 canvas #c; any other page is screenshotted
  const CANVAS = !alpha && (process.env.JSSCENE_SHOT || 'canvas') === 'canvas'
    && await page.evaluate(() => document.querySelectorAll('canvas').length === 1 && !!document.getElementById('c') && document.getElementById('c').width === 1920 && document.getElementById('c').height === 1080);
  const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', alpha ? 'png' : 'mjpeg', '-i', '-',
    ...enc], { stdio: ['pipe', 'inherit', 'inherit'] });
  let ffCode = null; const ffDone = new Promise(r => ff.on('close', c => { ffCode = c; r(); }));
  ff.stdin.on('error', () => {});  // ffmpeg died (e.g. no free NVENC session): handled below
  const n = Math.ceil(DUR * FPS);
  for (let i = 0; i < n && ffCode === null; i++) {
    let t0 = now(), jpg;
    if (CANVAS) {  // draw + read the frame straight off the scene canvas (one canvas, 1920x1080), over the page background
      jpg = Buffer.from((await page.evaluate(t => {
        window.renderAt(t);
        const c = document.getElementById('c'), o = window.__oc || (window.__oc = Object.assign(document.createElement('canvas'), { width: 1920, height: 1080 }));
        const x = o.getContext('2d'); x.fillStyle = getComputedStyle(document.body).backgroundColor; x.fillRect(0, 0, 1920, 1080); x.drawImage(c, 0, 0);
        return o.toDataURL('image/jpeg', 0.93).slice(23);
      }, i / FPS)), 'base64');
    } else await page.evaluate(t => window.renderAt(t), i / FPS);
    let t1 = now();
    if (!CANVAS) jpg = alpha ? await page.screenshot({ type: 'png', omitBackground: true }) : await page.screenshot({ type: 'jpeg', quality: 93 });
    let t2 = now();
    if (!ff.stdin.write(jpg)) await Promise.race([new Promise(r => ff.stdin.once('drain', r)), ffDone]);
    tm.draw += t1 - t0; tm.shot += t2 - t1; tm.pipe += now() - t2;
  }
  ff.stdin.end(); const te = now(); await ffDone;
  if (PROF) console.log(`prof frames=${n} canvas=${CANVAS} enc=${alpha ? 'png' : NV ? 'nvenc' : 'x264'} draw=${(tm.draw / 1000).toFixed(1)}s shot=${(tm.shot / 1000).toFixed(1)}s pipe=${(tm.pipe / 1000).toFixed(1)}s tail=${((now() - te) / 1000).toFixed(1)}s`);
  if (ffCode !== 0 && NV && !alpha) {  // NVENC refused (all encoder sessions busy, driver): draw the scene again with x264
    console.error(`jsscene: NVENC failed (ffmpeg ${ffCode}), again with x264`);
    await browser.close(); server.close();
    const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: 'inherit', env: { ...process.env, JSSCENE_ENC: 'x264' } });
    process.exit(r.status ?? 1);
  }
  if (ffCode !== 0) { console.error(`jsscene: ffmpeg exited ${ffCode}`); err = err || new Error('ffmpeg'); }
}
await browser.close(); server.close();
if (err) process.exit(1);
console.log(`scene -> ${out}`);
