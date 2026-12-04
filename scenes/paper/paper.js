// Paper-cut puppet theatre kit, part 1: paper pieces, shapes, text, camera layers, stage frame.
// Everything is a pure function of its arguments (and of t where given): any frame can be drawn alone.
// No outlines anywhere: a piece is a flat colour + paper grain + a soft drop shadow, with a slightly irregular cut edge.
(function () {
  const W = 1920, H = 1080, DEG = Math.PI / 180;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, p) => a + (b - a) * p;
  const ease = x => { x = clamp(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
  const easeOut = x => 1 - Math.pow(1 - clamp(x), 3);
  const seg = (t, a, b) => ease((t - a) / Math.max(1e-6, b - a));   // eased 0..1 between seconds a and b
  const lin = (t, a, b) => clamp((t - a) / Math.max(1e-6, b - a));
  const rnd = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };

  // ---------- palette: warm, calm; no pure black, no pure white
  const PAL = {
    cream: '#F1E6D0', paper: '#FAF3E3', kraft: '#C49A6C', kraftDark: '#A67C52',
    terracotta: '#C4613F', terraDark: '#9B4A31', rose: '#D99A84', brick: '#B9694A',
    moss: '#74834C', mossDark: '#4F5E38', sage: '#A3AE8A',
    indigo: '#34446E', indigoDark: '#232C49', blue: '#3F639B', blueLight: '#8FAEC6',
    ochre: '#D9A441', ochreLight: '#EBCB82', straw: '#E8D29C', yellowWall: '#E3B55A',
    mauve: '#B9A7A6', greyWarm: '#CDBBA3', greyCool: '#9AA7A8', stone: '#BFB4A2',
    dark: '#2D2631', brown: '#6B4A36', wood: '#B98A5E', woodDark: '#96693F',
    skin: '#E2AE86', ink: '#2A2F4D',
  };
  const rgb = h => { const n = parseInt(h.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
  const hex = a => '#' + a.map(v => Math.round(clamp(v, 0, 255)).toString(16).padStart(2, '0')).join('');
  const mix = (a, b, p) => { const A = rgb(a), B = rgb(b); return hex(A.map((v, i) => lerp(v, B[i], clamp(p)))); };
  const shade = (h, k) => k < 0 ? mix(h, '#2a1c14', -k) : mix(h, '#fff6e6', k);  // k<0 darker, k>0 lighter
  const rgba = (h, a) => { const A = rgb(h); return `rgba(${A[0]},${A[1]},${A[2]},${a})`; };

  // ---------- paper grain: one cached tile, laid over every piece (it follows the piece's own transform, like real paper)
  let _grain = null;
  function grain(c) {
    if (_grain) return _grain;
    const n = 420, cv = document.createElement('canvas'); cv.width = cv.height = n; const g = cv.getContext('2d');
    for (let i = 0; i < 46; i++) {  // soft mottling
      const x = rnd(i, 11) * n, y = rnd(i, 12) * n, r = 30 + rnd(i, 13) * 70, l = rnd(i, 14) > 0.5;
      const gr = g.createRadialGradient(x, y, 0, x, y, r);
      gr.addColorStop(0, l ? 'rgba(255,250,236,0.07)' : 'rgba(80,50,25,0.06)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.fillRect(x - r, y - r, 2 * r, 2 * r);
    }
    for (let i = 0; i < 7000; i++) {  // speckle
      const l = rnd(i, 3) > 0.5;
      g.fillStyle = l ? `rgba(255,250,236,${0.05 + rnd(i, 4) * 0.12})` : `rgba(70,45,25,${0.04 + rnd(i, 4) * 0.09})`;
      g.fillRect(rnd(i, 1) * n, rnd(i, 2) * n, 1 + rnd(i, 5) * 1.5, 1 + rnd(i, 6) * 1.5);
    }
    g.lineCap = 'round';
    for (let i = 0; i < 300; i++) {  // fibres
      const x = rnd(i, 21) * n, y = rnd(i, 22) * n, a = rnd(i, 23) * 6.28, l = 5 + rnd(i, 24) * 16;
      g.strokeStyle = rnd(i, 25) > 0.45 ? `rgba(255,250,236,${0.10 + rnd(i, 26) * 0.12})` : `rgba(70,45,25,${0.07 + rnd(i, 26) * 0.08})`;
      g.lineWidth = 0.7 + rnd(i, 27) * 0.6; g.beginPath(); g.moveTo(x, y);
      g.quadraticCurveTo(x + Math.cos(a + 0.6) * l * 0.5, y + Math.sin(a + 0.6) * l * 0.5, x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke();
    }
    return (_grain = c.createPattern(cv, 'repeat'));
  }

  // ---------- shapes: all return [[x, y], ...] closed polygons in local coordinates
  const rect = (x, y, w, h) => [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
  function rrect(x, y, w, h, r = 10, n = 3) {
    r = Math.min(r, w / 2, h / 2); const out = [], cs = [[x + w - r, y + r, -90], [x + w - r, y + h - r, 0], [x + r, y + h - r, 90], [x + r, y + r, 180]];
    for (const [cx, cy, a0] of cs) for (let i = 0; i <= n; i++) { const a = (a0 + 90 * i / n) * DEG; out.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r]); }
    return out;
  }
  function ell(cx, cy, rx, ry = rx, n = 26, a0 = 0, a1 = Math.PI * 2) {
    const out = [], full = Math.abs(a1 - a0) >= Math.PI * 2 - 1e-6, m = full ? n : n + 1;
    for (let i = 0; i < m; i++) { const a = a0 + (a1 - a0) * i / n; out.push([cx + Math.cos(a) * rx, cy + Math.sin(a) * ry]); }
    return out;
  }
  function smooth(pts, closed = true, k = 5) {  // Catmull-Rom through the points
    const n = pts.length, out = [], P = i => closed ? pts[(i + n) % n] : pts[clamp(i, 0, n - 1)];
    for (let i = 0; i < (closed ? n : n - 1); i++) {
      const p0 = P(i - 1), p1 = P(i), p2 = P(i + 1), p3 = P(i + 2);
      for (let j = 0; j < k; j++) { const u = j / k, u2 = u * u, u3 = u2 * u;
        out.push([0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * u + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * u2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * u3),
                  0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * u + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * u2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * u3)]); }
    }
    if (!closed) out.push(pts[n - 1]);
    return out;
  }
  function capsule(len, w0, w1 = w0, n = 6) {  // limb: pivot at (0,0), runs down to (0,len); round ends of width w0 (top) and w1 (bottom)
    const out = [];
    for (let i = 0; i <= n; i++) { const a = Math.PI + Math.PI * i / n; out.push([Math.cos(a) * w0 / 2, Math.sin(a) * w0 / 2]); }
    for (let i = 0; i <= n; i++) { const a = Math.PI * i / n; out.push([Math.cos(a) * w1 / 2, len + Math.sin(a) * w1 / 2]); }
    return out;
  }
  function strip(line, w, taper = false) {  // a paper strip of width w along a polyline (wires, straps, frames); taper: pointed ends (slivers)
    const n = line.length, L = [], R = [];
    for (let i = 0; i < n; i++) {
      const a = line[Math.max(0, i - 1)], b = line[Math.min(n - 1, i + 1)], d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      const nx = -(b[1] - a[1]) / d, ny = (b[0] - a[0]) / d, u = n > 1 ? i / (n - 1) : 0, ww = (taper ? Math.sin(Math.PI * clamp(u, 0.04, 0.96)) : 1) * w / 2;
      L.push([line[i][0] + nx * ww, line[i][1] + ny * ww]); R.push([line[i][0] - nx * ww, line[i][1] - ny * ww]);
    }
    return L.concat(R.reverse());
  }
  const move = (pts, dx, dy) => pts.map(p => [p[0] + dx, p[1] + dy]);
  function turn(pts, deg, cx = 0, cy = 0) { const a = deg * DEG, s = Math.sin(a), k = Math.cos(a); return pts.map(([x, y]) => [cx + (x - cx) * k - (y - cy) * s, cy + (x - cx) * s + (y - cy) * k]); }

  // hand-cut edge: subdivide the outline and nudge every point a little, deterministically (seeded)
  function wobble(pts, seed, amp) {
    if (!amp) return pts;
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const p of pts) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }
    const size = Math.max(x1 - x0, y1 - y0), a = Math.min(amp, size * 0.03), step = clamp(size / 5, 16, 90), out = []; let k = 0;
    for (let i = 0; i < pts.length; i++) {
      const p = pts[i], q = pts[(i + 1) % pts.length], d = Math.hypot(q[0] - p[0], q[1] - p[1]), m = Math.max(1, Math.round(d / step));
      for (let j = 0; j < m; j++) { const u = j / m, w = j === 0 ? 0.55 : 1;
        out.push([lerp(p[0], q[0], u) + (rnd(k, seed) - 0.5) * 2 * a * w, lerp(p[1], q[1], u) + (rnd(k, seed + 7.3) - 0.5) * 2 * a * w]); k++; }
    }
    return out;
  }
  function trace(c, pts) { c.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < pts.length; i++) c.lineTo(pts[i][0], pts[i][1]); c.closePath(); }

  // ---------- the paper piece
  // SH: light comes from the upper left; shadow offsets are in screen pixels, so they stay consistent when a piece rotates or is mirrored.
  const SH = { dx: 5, dy: 8, blur: 12, a: 0.30, k: 1 };  // k is set by layer() so near layers cast larger shadows
  // o: lift (paper height: 0 = glued flat/no shadow, 1 = normal, 2-3 = floating), wob (edge wobble px, default 1.8; 0 = machine cut),
  //    seed, alpha, grain (0..1), holes [[pts], ...] (cut-outs, even-odd)
  function piece(c, pts, color, o = {}) {
    const seed = o.seed ?? (pts.length * 13.7 + pts[0][0] * 0.37 + pts[0][1] * 0.11 + color.charCodeAt(1) + color.charCodeAt(4) * 0.5);
    const wob = o.wob ?? 1.8, q = wobble(pts, seed, wob), lift = o.lift ?? 1;
    c.save();
    if (o.alpha != null) c.globalAlpha *= o.alpha;
    if (lift > 0) { c.shadowColor = `rgba(52,32,20,${SH.a})`; c.shadowBlur = SH.blur * lift * SH.k; c.shadowOffsetX = SH.dx * lift * SH.k; c.shadowOffsetY = SH.dy * lift * SH.k; }
    c.beginPath(); trace(c, q);
    if (o.holes) o.holes.forEach((h, i) => trace(c, wobble(h, seed + 31 * (i + 1), wob)));
    c.fillStyle = color; c.fill('evenodd');
    c.shadowColor = 'transparent'; c.globalAlpha *= o.grain ?? 1; c.fillStyle = grain(c); c.fill('evenodd');
    c.restore();
  }
  // several pieces in one go at a position/rotation: at(c, x, y, deg, s, () => {...})
  function at(c, x, y, deg, s, fn) { c.save(); c.translate(x, y); if (deg) c.rotate(deg * DEG); if (s != null && s !== 1) c.scale(s, s); fn(); c.restore(); }

  // ---------- text (Vietnamese): 'sans' = Be Vietnam Pro, 'serif' = Source Serif 4. Printed on the paper (flat ink) or cut: true (paper letters with shadow).
  function text(c, str, x, y, o = {}) {
    let size = o.size || 48; const fam = o.font === 'serif' ? 'KitSerif' : 'KitSans', wt = o.weight || (o.font === 'serif' ? 700 : 600);
    c.save(); c.font = `${wt} ${size}px ${fam}`;
    if (o.maxW) { const w = c.measureText(str).width; if (w > o.maxW) { size = size * o.maxW / w; c.font = `${wt} ${size}px ${fam}`; } }
    c.textAlign = o.align || 'center'; c.textBaseline = o.base || 'alphabetic'; c.globalAlpha *= o.alpha ?? 1;
    if (o.spacing) c.letterSpacing = o.spacing + 'px';
    if (o.cut) { c.shadowColor = `rgba(52,32,20,${SH.a})`; c.shadowBlur = SH.blur * 0.6 * SH.k; c.shadowOffsetX = SH.dx * 0.6 * SH.k; c.shadowOffsetY = SH.dy * 0.6 * SH.k; }
    c.fillStyle = o.color || PAL.ink; c.fillText(str, x, y);
    const w = c.measureText(str).width; c.restore(); return w;
  }
  // a paper label with text on it; returns its width. o: size, color (paper), ink, padX, font, lift, deg
  function plaque(c, str, x, y, o = {}) {
    const size = o.size || 44; c.save(); c.font = `${o.weight || 600} ${size}px ${o.font === 'serif' ? 'KitSerif' : 'KitSans'}`;
    const w = c.measureText(str).width + (o.padX ?? size * 0.9) * 2, h = size * 1.75; c.restore();
    at(c, x, y, o.deg || 0, 1, () => {
      piece(c, rrect(-w / 2, -h / 2, w, h, 8), o.color || PAL.paper, { lift: o.lift ?? 1.2, seed: o.seed ?? str.length * 3.1 });
      text(c, str, 0, size * 0.36, { size, color: o.ink || PAL.ink, font: o.font, weight: o.weight });
    });
    return w;
  }

  // ---------- camera and depth layers
  // cam = {x, y, zoom}: x/y pan in px (of the nearest layer), zoom 1 = fit. depth z: 0 = back wall/sky ... 1 = foreground props.
  // Far layers move and scale less than near ones, so a pan or push-in gives parallax like a real diorama box.
  function layer(c, cam, z, fn) {
    if (window.P.zOnly && !window.P.zOnly(z)) return;   // shot.js draws one depth bucket at a time (layer PNGs)
    cam = cam || {}; const par = lerp(0.10, 1.25, z), zs = 1 + ((cam.zoom || 1) - 1) * lerp(0.30, 1.25, z), k0 = SH.k;
    c.save(); c.translate(W / 2, H / 2); c.scale(zs, zs); c.translate(-W / 2 - (cam.x || 0) * par, -H / 2 - (cam.y || 0) * par);
    SH.k = k0 * zs * lerp(0.75, 1.5, z); fn(); SH.k = k0; c.restore();
  }
  // scene point (x, y) of layer z -> screen point (for placing screen-space things over an actor)
  function project(cam, z, x, y) {
    cam = cam || {}; const par = lerp(0.10, 1.25, z), zs = 1 + ((cam.zoom || 1) - 1) * lerp(0.30, 1.25, z);
    return [W / 2 + zs * (x - W / 2 - (cam.x || 0) * par), H / 2 + zs * (y - H / 2 - (cam.y || 0) * par)];
  }
  // the diorama box: a kraft-board frame with a paper mat, both casting a shadow into the stage. Draw last.
  function frame(c, o = {}) {
    const m = o.margin ?? 30, k0 = SH.k; SH.k = 1;
    const hole = (i, r) => rrect(i, i, W - 2 * i, H - 2 * i, r, 4);
    piece(c, rect(-40, -40, W + 80, H + 80), o.mat || PAL.cream, { holes: [hole(m + 16, 14)], lift: 2.2, seed: 5, wob: 2.4 });
    piece(c, rect(-40, -40, W + 80, H + 80), o.color || PAL.kraft, { holes: [hole(m, 22)], lift: 1.4, seed: 9, wob: 2.4 });
    SH.k = k0;
  }
  // overall paper light: very soft warm vignette over the finished frame
  function finish(c, s = 0.16) {
    const g = c.createRadialGradient(W * 0.42, H * 0.4, H * 0.3, W / 2, H / 2, H * 1.05);
    g.addColorStop(0, 'rgba(255,244,220,0.05)'); g.addColorStop(1, `rgba(60,36,20,${s})`); c.save(); c.fillStyle = g; c.fillRect(0, 0, W, H); c.restore();
  }

  window.P = { W, H, DEG, PAL, SH, clamp, lerp, ease, easeOut, seg, lin, rnd, mix, shade, rgba,
    rect, rrect, ell, smooth, capsule, strip, move, turn, wobble, piece, at, text, plaque, layer, project, frame, finish,
    props: {}, sets: {}, people: {}, POSE: {} };
})();
