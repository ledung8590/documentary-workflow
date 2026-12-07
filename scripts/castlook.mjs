// The look of every person a paper film draws: runs a film's paper/film.js against a stub kit, captures each P.filmPerson and fills
// in P.person's defaults (scenes/paper/puppet.js), so two films can be compared by how their people LOOK, not by their names.
// Gengiay film 2 (2026-12-07) named its old woman baCuDet but left skin, hair colour, build and head size to the kit defaults, and
// she came out the same as film 1's: "Nhớ có luật vẽ mới chống trùng mà, sao bà cụ y phim trước nhỉ".
//   node scripts/castlook.mjs <film.js> [age]   -> JSON {name: look} on stdout (look for the given age, default 70; null when it fails)
import fs from 'node:fs';
import vm from 'node:vm';

const file = process.argv[2], age0 = +(process.argv[3] || 70);
const kit = fs.readFileSync(new URL('../scenes/paper/paper.js', import.meta.url), 'utf8');
const PAL = {};
for (const m of (kit.match(/const PAL = \{([\s\S]*?)\};/) || ['', ''])[1].matchAll(/(\w+):\s*'(#[0-9A-Fa-f]{6})'/g)) PAL[m[1]] = m[2];
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), lerp = (a, b, p) => a + (b - a) * p;
const rgb = h => { const n = parseInt(String(h).slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
const hex = a => '#' + a.map(v => Math.round(clamp(v, 0, 255)).toString(16).padStart(2, '0')).join('');
const mix = (a, b, p) => { try { const A = rgb(a), B = rgb(b); return hex(A.map((v, i) => lerp(v, B[i], clamp(p)))); } catch { return a; } };
const shade = (c, k) => mix(c, k < 0 ? '#000000' : '#FFFFFF', Math.abs(k));

function person(o = {}) {   // keep in step with scenes/paper/puppet.js person()
  const g = o.gender || 'f';
  return Object.assign({
    gender: g, skin: PAL.skin, hair: '#30272F', grey: 0, stoop: 0, wrinkles: 0, hairStyle: g === 'm' ? 'short' : 'bun',
    hat: null, hatColor: o.hat === 'scarf' ? '#8A5A48' : '#E3C685', top: g === 'm' ? 'shirt' : 'blouse', topColor: PAL.moss, innerColor: PAL.cream, sleeve: 'long',
    bottomColor: '#3B3542', wide: g === 'f' ? 0.5 : 0.15, apron: null, badge: false, shoe: '#5B4236', build: 1, headScale: 1.2, shadow: false,
  }, o);
}

// anything the film's set code touches is a do-nothing proxy; only the people matter here
const any = new Proxy(function () {}, { get: (t, k) => (k === Symbol.toPrimitive ? () => 0 : any), apply: () => any, construct: () => any });
const people = {};
const P = new Proxy({ PAL, clamp, lerp, mix, shade, person: o => o, people: {}, DEG: Math.PI / 180,
  filmPerson: (name, fn) => { people[name] = fn; }, filmSet: () => {} }, { get: (t, k) => (k in t ? t[k] : any) });
try {
  vm.runInNewContext(fs.readFileSync(file, 'utf8'), { P, window: { P }, Math, console: { log() {}, warn() {} }, Object, Array, JSON, Number, String });
} catch (e) { console.error('castlook: ' + file + ': ' + e.message); }
const out = {};
for (const [name, fn] of Object.entries(people)) {
  try { const o = fn(age0, {}); out[name] = o && typeof o === 'object' ? person(o) : null; } catch { out[name] = null; }
  if (out[name]) for (const k of Object.keys(out[name])) if (typeof out[name][k] === 'function') out[name][k] = null;
}
process.stdout.write(JSON.stringify(out));
