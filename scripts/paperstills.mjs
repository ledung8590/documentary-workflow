// Paper mode stills: every entry of projects/<id>/shots.json -> pictures in projects/<id>/media/paper/, drawn by the kit in scenes/paper/
// (one headless Chromium, no scene code per shot).
//   node scripts/paperstills.mjs <project-id> [--only P012,P013] [--force] [--sheet] [--check] [--vocab]
// Per shot:  <id>.jpg            flat 1920x1080 composite (what the timeline shows)
//            <id>-0.png .. -2.png RGBA 2304x1296: back, stage with actors, foreground props and devices. The 1920x1080 picture sits in the middle
//                                 at the same scale, with a 192 / 108 px margin of extra picture on every side (1.2x overscan for camera moves)
//            <id>-3.png           RGBA 1920x1080: on-screen words, diorama frame, paper light (static: it does not move with the camera)
// A shot is skipped when its JSON, the film block and the kit are unchanged (media/paper/hashes.json) and its files exist; --force redraws.
//   --sheet  also writes media/paper/sheet.jpg (contact sheet of all flat stills; sheet-2.jpg ... after 40 shots)
//   --check  only validates shots.json            --vocab  prints the kit's vocabulary as JSON
//   --diff   self-test: layers laid over each other against the direct flat drawing (largest channel difference per shot)
// Exit code 1 with the shot id on a validation error, or when a kit font did not load.
import fs from 'fs'; import http from 'http'; import path from 'path'; import crypto from 'crypto';
import { fileURLToPath } from 'url';
import { chromium } from 'playwright-core';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'), KIT = path.join(ROOT, 'scenes', 'paper');
const args = process.argv.slice(2), has = k => args.includes(k), opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const job = args.find(a => !a.startsWith('--') && a !== opt('--only', null));
if (!job && !has('--vocab')) { console.error('usage: node scripts/paperstills.mjs <project-id> [--only P012,P013] [--force] [--sheet] [--check] [--vocab]'); process.exit(2); }
const dir = job ? (fs.existsSync(path.join(job, 'shots.json')) ? path.resolve(job) : path.join(ROOT, 'projects', job)) : null;
const sha = s => crypto.createHash('sha1').update(s).digest('hex');
const T0 = Date.now();

let doc = null;
if (dir) {
  const f = path.join(dir, 'shots.json');
  if (!fs.existsSync(f)) { console.error(`no shots.json in ${dir}`); process.exit(1); }
  try { doc = JSON.parse(fs.readFileSync(f, 'utf8').replace(/^﻿/, '')); } catch (e) { console.error(`shots.json is not valid JSON: ${e.message}`); process.exit(1); }
  if (!Array.isArray(doc.shots)) { console.error('shots.json has no "shots" list'); process.exit(1); }
}

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.ttf': 'font/ttf', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg' };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(p).toLowerCase()] || 'application/octet-stream', 'Cache-Control': 'no-store' }); fs.createReadStream(p).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch({ headless: true, args: ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=d3d11'] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
let pageErr = null; page.on('pageerror', e => { pageErr = e; console.error('page error:', e.message); });
const done = async code => { await browser.close(); server.close(); process.exit(code); };

await page.goto(`${base}/scenes/paper/stills.html`);
const info = await page.evaluate(() => window.setup());
const filmSets = dir && path.join(dir, 'paper', 'film.js'), filmSetsJs = filmSets && fs.existsSync(filmSets) ? fs.readFileSync(filmSets, 'utf8') : '';
if (filmSetsJs) { try { await page.addScriptTag({ content: filmSetsJs }); } catch (e) { pageErr = e; }
  if (pageErr) { console.error(`!! paper/film.js: ${String(pageErr.message).split('\n')[0]}`); await done(1); }
  Object.assign(info.vocab, await page.evaluate(() => ({ sets: P.shotVocab.sets }))); }
if (has('--vocab')) { console.log(JSON.stringify(info.vocab, null, 1)); await done(0); }
if (info.fonts.includes(false)) { console.error('!! a kit font did not load (assets/fonts/BeVietnamPro-*.ttf, SourceSerif4.ttf): Vietnamese text would fall back'); await done(1); }

// validation first: nothing is drawn while one entry is wrong
const bad = await page.evaluate(d => P.checkShots(d), doc);
for (const s of doc.shots) if (!/^[A-Za-z0-9_-]+$/.test(String(s && s.id || ''))) bad.push({ id: String(s && s.id), error: `shot ${s && s.id}: the id must be letters, digits, - or _ (it names the files)` });
if (bad.length) { for (const b of bad) console.error(`!! ${b.id}: ${b.error}`); console.error(`${bad.length} shot(s) to fix in shots.json: ${bad.map(b => b.id).join(', ')}`); await done(1); }
if (has('--check')) { console.log(`shots.json: ${doc.shots.length} shots, all valid`); await done(0); }
if (has('--diff')) {   // self-test: the four layers laid over each other against the direct flat drawing of the same shot
  let worst = 0;
  for (const s of doc.shots) { const d = await page.evaluate(([shot, film]) => window.diffShot(shot, film), [s, doc.film || {}]); worst = Math.max(worst, d.over24);
    console.log(`${s.id}  max ${d.max}  mean ${d.mean}  pixels*channels off by more than 24: ${d.over24}`); }
  await done(worst > 2000 ? 1 : 0);
}

const out = path.join(dir, 'media', 'paper'); fs.mkdirSync(out, { recursive: true });
const kit = sha(['paper.js', 'puppet.js', 'props.js', 'devices.js', 'shot.js', 'stills.html', 'fonts.css'].map(f => fs.readFileSync(path.join(KIT, f))).join('\n') + filmSetsJs);
const hashFile = path.join(out, 'hashes.json'); let hashes = {};
try { hashes = JSON.parse(fs.readFileSync(hashFile, 'utf8')); } catch {}
const only = opt('--only', null) ? new Set(opt('--only').split(',').map(s => s.trim())) : null;
if (only) for (const id of only) if (!doc.shots.some(s => s.id === id)) { console.error(`!! --only ${id}: no such shot`); await done(1); }
const files = id => [`${id}.jpg`, `${id}-0.png`, `${id}-1.png`, `${id}-2.png`, `${id}-3.png`].map(f => path.join(out, f));
const bin = url => Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
let drawn = 0, skipped = 0, tDraw = 0;
for (const s of doc.shots) {
  if (only && !only.has(s.id)) continue;
  const h = sha(JSON.stringify([s, doc.film || {}, kit])), fl = files(s.id);
  if (!has('--force') && hashes[s.id] === h && fl.every(f => fs.existsSync(f))) { skipped++; continue; }
  const t0 = Date.now(); let r;
  try { r = await page.evaluate(([shot, film]) => window.renderShot(shot, film), [s, doc.film || {}]); }
  catch (e) { console.error(`!! ${s.id}: ${String(e.message).split('\n')[0]}`); fs.writeFileSync(hashFile, JSON.stringify(hashes, null, 1)); await done(1); }
  fs.writeFileSync(fl[0], bin(r.jpg)); r.layers.forEach((u, i) => fs.writeFileSync(fl[i + 1], bin(u)));
  hashes[s.id] = h; drawn++; const dt = (Date.now() - t0) / 1000; tDraw += dt;
  console.log(`${s.id}  ${dt.toFixed(2)} s  (${s.layout}${s.set ? ' ' + [].concat(s.set).join('|') : ''}${s.dev ? ', ' + s.dev.kind : ''})`);
}
for (const id of Object.keys(hashes)) if (!doc.shots.some(s => s.id === id)) delete hashes[id];   // shots that left the list
fs.writeFileSync(hashFile, JSON.stringify(hashes, null, 1));

if (has('--sheet')) {
  const all = doc.shots.filter(s => fs.existsSync(path.join(out, `${s.id}.jpg`))), per = 40;
  for (let i = 0; i * per < all.length; i++) {
    const items = all.slice(i * per, (i + 1) * per).map(s => ({ id: s.id, note: `${s.layout}${s.set ? ' ' + [].concat(s.set).join('|') : ''}${s.dev ? ' +' + s.dev.kind : ''}`,
      url: `${base}/${path.relative(ROOT, path.join(out, s.id + '.jpg')).split(path.sep).join('/')}?v=${Date.now()}` }));
    const f = path.join(out, i ? `sheet-${i + 1}.jpg` : 'sheet.jpg');
    fs.writeFileSync(f, bin(await page.evaluate(it => window.sheet(it, 4), items))); console.log(`sheet -> ${path.relative(ROOT, f)}`);
  }
}
console.log(`paper stills: ${drawn} drawn${drawn ? ` (${(tDraw / drawn).toFixed(2)} s each)` : ''}, ${skipped} unchanged, total ${((Date.now() - T0) / 1000).toFixed(1)} s -> ${path.relative(ROOT, out)}`);
await done(pageErr ? 1 : 0);
