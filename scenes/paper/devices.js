// Paper-cut puppet theatre kit, part 4: the three "number" devices.
(function () {
  const P = window.P, { PAL, W, H, clamp, lerp, ease, rnd, piece, rect, rrect, ell, strip, shade, at, text, plaque } = P;

  // 1. covered number card that flips open. p 0..1 (0 = covered, 1 = open; ease is applied inside).
  // o: title (plaque above the card), value (the figure), unit (line under it), note (small line), cover ('?' on the back),
  //    color (figure), coverColor, faceColor
  P.flipCard = (c, cx, cy, w, h, p, o = {}) => {
    const u = ease(clamp(p)), ang = u * Math.PI, k = Math.cos(ang), front = k < 0, sx = Math.max(Math.abs(k), 0.025), up = Math.sin(ang), k0 = P.SH.k;
    if (o.title) plaque(c, o.title, cx, cy - h / 2 - 78, { size: o.titleSize || 46, color: PAL.paper, lift: 1.4 });
    c.save(); c.translate(cx, cy - 22 * up); c.transform(sx * (1 + 0.05 * up), 0.09 * up * (front ? -1 : 1), 0, 1 + 0.05 * up, 0, 0); P.SH.k = k0 * (1.6 + 2.4 * up);
    if (!front) {
      const col = o.coverColor || PAL.indigo;
      piece(c, rrect(-w / 2, -h / 2, w, h, 26), col, { seed: 401, lift: 1 });
      piece(c, rrect(-w / 2 + 22, -h / 2 + 22, w - 44, h - 44, 16), shade(col, 0.12), { seed: 402, lift: 0 });
      for (let i = 0; i < 4; i++) { const px = (i % 2 ? 1 : -1) * (w / 2 - 62), py = (i < 2 ? -1 : 1) * (h / 2 - 62); piece(c, [[px, py - 20], [px + 20, py], [px, py + 20], [px - 20, py]], PAL.ochre, { seed: 403 + i, lift: 0.4 }); }
      text(c, o.cover || '?', 0, h * 0.2, { size: h * 0.6, font: 'serif', weight: 800, color: '#F6ECD2', cut: true });
    } else {
      piece(c, rrect(-w / 2, -h / 2, w, h, 26), o.faceColor || PAL.paper, { seed: 411, lift: 1 });
      piece(c, rrect(-w / 2 + 16, -h / 2 + 16, w - 32, h - 32, 18), o.color || PAL.terracotta, { holes: [rrect(-w / 2 + 28, -h / 2 + 28, w - 56, h - 56, 12)], seed: 412, lift: 0 });
      const hasU = !!o.unit, up = o.note ? h * 0.035 : 0, pre = o.pre ? h * 0.05 : 0, val = String(o.value || '');
      if (o.pre) text(c, o.pre, 0, -h * 0.235 - up, { size: h * 0.115, color: PAL.ink, maxW: w - 110 });
      if (o.medium) {   // no number in the value: the whole text at a medium size, on two lines when long
        c.save(); c.font = `800 ${h * 0.2}px KitSerif`; const wide = c.measureText(val).width > w - 110 && val.includes(' '); c.restore();
        let ln = [val]; if (wide) { const ws = val.split(' '); let b = 1, bd = 1e9; for (let i = 1; i < ws.length; i++) { const d = Math.abs(ws.slice(0, i).join(' ').length - ws.slice(i).join(' ').length); if (d < bd) { bd = d; b = i; } } ln = [ws.slice(0, b).join(' '), ws.slice(b).join(' ')]; }
        ln.forEach((l, i) => text(c, l, 0, h * 0.07 + (i - (ln.length - 1) / 2) * h * 0.23 - up, { size: h * 0.2, font: 'serif', weight: 800, color: o.color || PAL.terracotta, maxW: w - 110, cut: true }));
      } else
      text(c, val, 0, (hasU ? h * 0.06 : h * 0.14) - up + pre, { size: h * (o.pre ? 0.36 : 0.4), font: 'serif', weight: 800, color: o.color || PAL.terracotta, maxW: w - 110, cut: true });
      if (hasU) text(c, o.unit, 0, h * 0.27 - up * 1.3 + pre * 0.5, { size: h * 0.115, color: PAL.ink, maxW: w - 110 });
      if (o.note) text(c, o.note, 0, h * 0.365, { size: h * 0.085, weight: 400, color: PAL.ink, maxW: w - 110 });
    }
    c.restore(); P.SH.k = k0;
  };

  // 2. year counter: a tear-off calendar block whose pages rip off one year at a time. p 0..1 runs from year `from` to year `to` (linear,
  // so the pages fall at an even pace). Returns {year, v}: v is the fractional year - feed it to P.people.*(age) so the character ages along.
  // o: from, to, p, top (header text), sub (line under the year), color
  P.yearCounter = (c, x, y, s, o = {}) => {
    const v = lerp(o.from, o.to, clamp(o.p)), yr = Math.min(Math.floor(v + 1e-6), o.to), fr = v - yr, tear = yr >= o.to ? 0 : clamp((fr - 0.4) / 0.6);
    P.props.calendar(c, x, y, s, { top: o.top || 'NĂM', big: String(yr), next: String(yr + 1), sub: o.sub, subNext: o.sub, tear, color: o.color, lift: 1.8 });
    return { year: yr, v };
  };

  // 3. split stage: two half-stages side by side with a torn paper divider. Each half is clipped, has its own wall/floor colours and a
  // draw(c, cx, floorY) callback for its character. o: left/right {wall, floor, band, label, draw}, divider 0..1 (it drops in from the top),
  // mid (x of the divider), floorY, dividerColor
  P.splitStage = (c, t, o = {}) => {
    const mid = o.mid ?? W / 2, fy = o.floorY ?? 850, dp = clamp(o.divider ?? 1);
    const half = (x0, x1, h, def) => {
      c.save(); c.beginPath(); c.rect(x0, 0, x1 - x0, H); c.clip();
      piece(c, rect(x0 - 60, -60, x1 - x0 + 120, H + 120), h.wall || def[0], { lift: 0, seed: x0 + 1 });
      piece(c, rect(x0 - 60, fy - 150, x1 - x0 + 120, 26), h.band || shade(h.wall || def[0], -0.12), { lift: 0.6, seed: x0 + 2 });
      piece(c, rect(x0 - 60, fy - 20, x1 - x0 + 120, H), h.floor || def[1], { lift: 1.4, seed: x0 + 3 });
      if (h.draw) h.draw(c, (x0 + x1) / 2, fy + 70);
      c.restore();
      if (h.label) plaque(c, h.label, (x0 + x1) / 2, 150, { size: h.labelSize || 44, color: PAL.paper, lift: 1.4, seed: x0 });
    };
    half(0, mid, o.left || {}, ['#EBD3A6', '#C9B08A']); half(mid, W, o.right || {}, ['#BFCBC0', '#9FA896']);
    const L = [], R = [];
    for (let y = -60; y <= H + 60; y += 36) { const i = y / 36; L.push([mid - 17 + (rnd(i, 501) - 0.5) * 14, y]); R.unshift([mid + 17 + (rnd(i, 502) - 0.5) * 14, y]); }
    const k0 = P.SH.k; P.SH.k = k0 * 2.4;
    at(c, 0, -(1 - ease(dp)) * (H + 140), 0, 1, () => piece(c, L.concat(R), o.dividerColor || PAL.cream, { seed: 503, lift: 1, wob: 0 }));
    P.SH.k = k0;
  };
})();

// Paper mode: pieces lifted from the sample scenes (scratch/cao-tuoi-thu/kit/scenes/sample-a.js, sample-b.js).
// Each takes a progress p 0..1 where it moves (p = 1: settled, as in a still).
(function () {
  const P = window.P, { PAL, W, H, clamp, lerp, ease, easeOut, rnd, piece, rect, rrect, ell, strip, smooth, capsule, move, turn, mix, shade, at, text, plaque } = P;
  const back = u => { u = clamp(u); const s = 1.70158, v = u - 1; return u <= 0 ? 0 : 1 + (s + 1) * v * v * v + s * v * v; };   // ease out with overshoot
  const textW = (c, str, size, wt = 600, serif = false) => { c.save(); c.font = `${wt} ${size}px ${serif ? 'KitSerif' : 'KitSans'}`; const w = c.measureText(str).width; c.restore(); return w; };
  P.back = back; P.textW = textW;

  // torn strip slapped across a label (local coordinates, centred): w = label width, size = its text size, st 0..1
  P.strike = (c, w, size, st, o = {}) => {
    if (st <= 0) return; const e = easeOut(st), L = w * 1.1, sh = size * 0.27, up = [], lo = [], n = 14, seed = o.seed || 710, k0 = P.SH.k;
    for (let i = 0; i <= n; i++) { const u = i / n, xx = -L / 2 + L * u; up.push([xx, -sh / 2 + (rnd(i, seed + 3) - 0.5) * 6]); lo.unshift([xx, sh / 2 + (rnd(i, seed + 4) - 0.5) * 6]); }
    up[0][0] += 10; lo[n][0] -= 6; up[n][0] -= 12; lo[0][0] += 8;
    P.SH.k = k0 * lerp(5, 1.3, e);
    at(c, lerp(-40, 0, e), lerp(-70, 0, e), lerp(-22, o.deg ?? -7, e), lerp(1.5, 1, e), () => {
      piece(c, up.concat(lo), o.color || PAL.terracotta, { lift: 1.6, seed: seed + 5, wob: 0, alpha: Math.min(1, st * 5) });
      piece(c, rect(-L / 2 + 20, -2, L - 40, 4), shade(o.color || PAL.terracotta, -0.3), { lift: 0, wob: 1, seed: seed + 6, alpha: 0.55 * Math.min(1, st * 5) });
    });
    P.SH.k = k0;
  };
  // thought tag: a cream paper tag that rises and pops (p 0..1), thought dots toward `from` (screen point), a torn strip across it (strike 0..1).
  // o: p, size, lines (the text split in lines), strike, deg, droop, sdeg, from, bob, time, seed, ring (colour of the inner ring). Returns {w, h}.
  P.tagSize = (c, lines, size) => ({ w: Math.max(...lines.map(s => textW(c, s, size, 700))) + size * 1.5, h: size * (0.7 + 1.2 * lines.length) });
  P.tag = (c, str, x, y, o = {}) => {
    const p = o.p ?? 1, size = o.size || 70, lines = o.lines || [str], { w, h } = P.tagSize(c, lines, size); if (p <= 0) return { w, h };
    const st = clamp(o.strike ?? 0), k0 = P.SH.k, seed = o.seed || 710;
    const yy = y + (1 - Math.min(1, p)) * 90 + (o.bob || 0), jolt = st > 0 && st < 1 ? Math.sin(st * Math.PI) * 7 : 0;
    if (o.from) for (let i = 0; i < 3; i++) { const u = [0.2, 0.42, 0.66][i], r = [10, 15, 21][i] * Math.min(1, p), ex = x + clamp(o.from[0] - x, -w * 0.36, w * 0.36);
      const dx = lerp(o.from[0], ex, u), dy = lerp(o.from[1], yy + (o.from[1] > yy ? h * 0.3 : -h * 0.3), u) + Math.sin((o.time || 0) * 1.4 + i) * 3;
      if (p > 0.25 + i * 0.2) piece(c, ell(dx, dy, r, r * 0.9, 14), PAL.paper, { lift: 1.6, seed: 700 + i, wob: 0.8 }); }
    at(c, x, yy + jolt, (o.deg || 0) + st * (o.droop || 0), 0.55 + 0.45 * p, () => {
      P.SH.k = k0 * 1.6;
      piece(c, rrect(-w / 2, -h / 2, w, h, 26), mix(PAL.paper, '#D9CDB6', st * 0.7), { lift: 1.8, seed, wob: 2.2 });
      piece(c, rrect(-w / 2 + 12, -h / 2 + 12, w - 24, h - 24, 18), o.ring || PAL.ochreLight, { holes: [rrect(-w / 2 + 18, -h / 2 + 18, w - 36, h - 36, 14)], lift: 0, seed: seed + 1, alpha: 0.9 - st * 0.5 });
      lines.forEach((s, i) => text(c, s, 0, (i - (lines.length - 1) / 2) * size * 1.2 + size * 0.35, { size, weight: 700, color: mix(PAL.ink, '#7A7480', st * 0.35) }));
      P.SH.k = k0; P.strike(c, w, size, st, { seed, deg: o.sdeg });
    });
    P.SH.k = k0; return { w, h };
  };

  // tall paper gauge: (x, yB) = bottom centre, 150 x 560 at s = 1. o: fill 0..1, level (where the mark line sits), mark 0..1 (line and label pop),
  // label, color, s, t, moving, deg
  P.gauge = (c, x, yB, o = {}) => at(c, x, yB, 0, o.s ?? 1, () => {
    const w = 150, h = 560, iw = 102, ih = 484, top = -h, iy0 = -44, fill = clamp(o.fill ?? 0), lv = o.level ?? 0.8, col = o.color || PAL.terracotta;
    piece(c, rrect(-w / 2 - 22, -22, w + 44, 30, 8), PAL.woodDark, { seed: 801, lift: 1 });
    piece(c, rrect(-w / 2, top, w, h, 20), PAL.paper, { seed: 802, lift: 1.5 });
    piece(c, rrect(-iw / 2, iy0 - ih, iw, ih, 10), '#D8CCB4', { seed: 803, lift: 0 });
    for (let i = 1; i < 10; i++) piece(c, rect(iw / 2 + 5, iy0 - ih * i / 10 - 2, i % 5 ? 9 : 15, 4), PAL.greyCool, { lift: 0, wob: 0 });
    if (fill > 0.004) {
      const fh = ih * fill, wav = Math.sin((o.t || 0) * 3) * 2 * (o.moving ? 1 : 0.3);
      piece(c, [[-iw / 2, iy0], [-iw / 2, iy0 - fh + wav], [0, iy0 - fh - wav * 0.6], [iw / 2, iy0 - fh - wav], [iw / 2, iy0]], col, { seed: 804, lift: 0.5, wob: 0.8 });
      for (let i = 0; i < 5; i++) if (ih * (0.08 + i * 0.16) < fh - 10) piece(c, rect(-iw / 2 + 10, iy0 - ih * (0.08 + i * 0.16), iw - 20, 4), shade(col, -0.16), { lift: 0, wob: 0.6, seed: 805 + i, alpha: 0.6 });
    }
    const m = o.mark ?? 0, ly = iy0 - ih * lv;
    if (m > 0) {
      const mc = o.markColor || PAL.indigo, lab = o.label || '75%'; let pw = 196; c.save(); c.font = '800 62px KitSerif'; pw = Math.max(196, c.measureText(lab).width + 56); c.restore();
      piece(c, rect(-w / 2 - 16, ly - 4, (w + 32) * Math.min(1, m), 8), mc, { seed: 811, lift: 0.8, wob: 0.8 });
      at(c, 0, ly - 54, o.deg ?? -3, 0.5 + 0.5 * m, () => { piece(c, rrect(-pw / 2, -42, pw, 84, 10), mc, { seed: 812, lift: 1.8 }); text(c, lab, 0, 22, { size: 62, font: 'serif', weight: 800, color: '#F6ECD2' }); });
    }
  });
  // the gauge driven by one progress: it fills to `value` over the first 80 %, then the mark line and the label pop
  P.gaugeAt = (c, x, yB, value, p, o = {}) => P.gauge(c, x, yB, Object.assign({ fill: value * ease(clamp(p / 0.8)), level: value, mark: back((p - 0.72) / 0.28), moving: p > 0 && p < 0.8 }, o));

  // a hand and forearm seen from above, fingers pointing up; (x, y) is the middle of the palm. o: skin, sleeve
  P.hand = (c, x, y, deg, s = 1, o = {}) => {
    const sk = o.skin || '#E2AE86', sl = o.sleeve || '#A6563C', k0 = P.SH.k; P.SH.k = k0 * 1.5;
    const finger = (ox, oy, a, len, w) => piece(c, move(turn(capsule(len, w, w * 0.84), 180 + a), ox, oy), sk, { lift: 1, seed: 900 + ox, wob: 0.8 });
    at(c, x, y, deg, s, () => {
      piece(c, move(capsule(900, 104, 150), 0, 78), sl, { seed: 911, lift: 1.6 });
      finger(-46, 22, -58, 56, 27);
      finger(-33, -26, -9, 62, 22); finger(-11, -32, -3, 76, 23); finger(12, -32, 3, 72, 23); finger(34, -24, 10, 56, 21);
      piece(c, smooth([[-50, -34], [50, -30], [54, 30], [44, 70], [-42, 70], [-54, 26]], true, 5), sk, { seed: 912, lift: 1 });
      piece(c, rrect(-60, 58, 120, 36, 12), shade(sl, -0.16), { seed: 913, lift: 0.7 });
    });
    P.SH.k = k0;
  };
  // the law as a paper document lying on the table, centred, 316 x 424. o: year (stamp; '' = none), p (the stamp pops), s, head, lines [a, b]
  P.lawSheet = (c, x, y, deg, o = {}) => at(c, x, y, deg, o.s ?? 1, () => {
    const yr = o.year ? clamp(o.p ?? 1) : 0, ln = o.lines || ['Bảo hiểm', 'xã hội'];
    piece(c, rrect(-158, -212, 316, 424, 6), PAL.paper, { seed: 920, lift: 1.5 });
    piece(c, rect(-158, -212, 316, 84), o.color || PAL.indigo, { seed: 921, lift: 0, wob: 1 });
    text(c, o.head || 'LUẬT', 0, -152, { size: 50, weight: 700, color: '#F6ECD2', spacing: 6, maxW: 280 });
    text(c, ln[0] || '', 0, -66, { size: 48, font: 'serif', weight: 700, color: PAL.ink, maxW: 280 }); text(c, ln[1] || '', 0, -12, { size: 48, font: 'serif', weight: 700, color: PAL.ink, maxW: 280 });
    piece(c, rect(-96, 20, 192, 5), PAL.terracotta, { lift: 0, wob: 0.8, seed: 922 });
    for (let i = 0; i < 2; i++) piece(c, rect(-110, 164 + i * 18, 220 - i * 70, 5), PAL.greyWarm, { lift: 0, wob: 0.6, seed: 923 + i });
    if (yr > 0) at(c, 0, 92, -4 + (1 - yr) * 10, 0.5 + 0.5 * yr, () => { piece(c, rrect(-126, -56, 252, 112, 10), PAL.ochreLight, { seed: 925, lift: 1.4 });
      text(c, String(o.year), 0, 32, { size: 92, font: 'serif', weight: 800, color: PAL.terraDark, cut: true, maxW: 230 }); });
  });
  // law booklet cover, centred, 430 x 560. o: year, old (yellowed, with a dog-ear), s, title
  P.lawCover = (c, x, y, deg, o = {}) => at(c, x, y, deg, o.s ?? 1, () => {
    const old = !!o.old, paper = old ? '#E3CF9E' : PAL.paper, band = old ? '#A98C5E' : PAL.terracotta, sd = 630 + (+o.year || 0) % 97;
    piece(c, rrect(-208, -272, 430, 560, 8), shade(paper, -0.2), { seed: sd, lift: 1.6 });
    piece(c, rrect(-215, -280, 430, 560, 8), paper, { seed: sd + 1, lift: 0.6 });
    piece(c, rect(-215, -280, 430, 150), band, { seed: sd + 2, lift: 0, wob: 1 });
    piece(c, rect(-215, -280, 22, 560), shade(band, -0.22), { seed: sd + 3, lift: 0, wob: 0.8 });
    text(c, o.title || ('Luật ' + (o.year || '')), 12, -178, { size: 82, font: 'serif', weight: 800, color: '#F9EFD8', maxW: 360 });
    for (let i = 0; i < 7; i++) piece(c, rect(-150, -70 + i * 46, [320, 280, 320, 200, 320, 300, 160][i], 13), shade(paper, -0.2), { lift: 0, wob: 0.6, seed: 640 + i });
    if (old) { piece(c, ell(110, 170, 70, 46, 14), '#C9AE7A', { lift: 0, alpha: 0.45, seed: 650 }); piece(c, [[215, 280], [150, 280], [215, 210]], '#C2A671', { lift: 0.5, seed: 651 }); }
  });
  // numbered paper tab hanging on a string from the top edge; (x, y) is the centre of the tab. o: lit 0..1, s, deg, alpha, p (it drops in)
  P.tab = (c, x, y, n, o = {}) => {
    const lit = o.lit || 0, s = o.s || 1, p = o.p ?? 1; if (p <= 0) return; const yy = lerp(-240, y, back(p));
    at(c, x, -60, (o.deg || 0) + (1 - easeOut(p)) * 5, 1, () => {
      piece(c, strip([[0, -400], [0, yy + 60 - 80 * s]], 5), '#6B5548', { lift: 0.4, wob: 0 });
      at(c, 0, yy + 60, 0, s, () => {
        piece(c, rrect(-84, -100, 168, 200, 18), mix(PAL.paper, PAL.ochre, lit), { seed: 600 + n, lift: 2.2, alpha: o.alpha });
        piece(c, rrect(-68, -84, 136, 168, 10), mix('#EFE2C6', PAL.ochreLight, lit), { seed: 610 + n, lift: 0, alpha: o.alpha });
        piece(c, ell(0, -80, 9, 9, 12), '#6B5548', { lift: 0, wob: 0 });
        text(c, String(n), 0, 56, { size: 150, font: 'serif', weight: 800, color: mix(o.color || PAL.indigo, PAL.terraDark, lit), cut: true, alpha: o.alpha, maxW: 130 });
      });
    });
  };
  // small "Câu hỏi n" marker that stays on screen, centred, 280 x 88. o: label, color
  P.marker = (c, x, y, n, s = 1, deg = -2, o = {}) => at(c, x, y, deg, s, () => {
    piece(c, rrect(-140, -44, 280, 88, 14), PAL.ochre, { seed: 620, lift: 1.8 });
    piece(c, rrect(-130, -34, 260, 68, 9), PAL.ochreLight, { seed: 621, lift: 0 });
    text(c, o.label || 'Câu hỏi', -34, 14, { size: 40, color: PAL.ink, maxW: 170 });
    piece(c, ell(86, 0, 31, 31, 22), o.color || PAL.indigo, { seed: 622, lift: 0.6 });
    text(c, String(n), 86, 17, { size: 48, font: 'serif', weight: 800, color: '#F6ECD2', maxW: 50 });
  });
  // one number-free calendar page (a year = 12 little month squares), centred, 168 x 184
  P.calPage = (c, alpha = 1) => {
    piece(c, rrect(-84, -92, 168, 184, 3), PAL.paper, { lift: 0.6, seed: 243, alpha });
    for (let r = 0; r < 3; r++) for (let k = 0; k < 4; k++) piece(c, rrect(-64 + k * 34, -50 + r * 36, 26, 26, 3), (r * 4 + k) % 3 ? PAL.blueLight : PAL.rose, { lift: 0, wob: 0.5, seed: 660 + r * 4 + k, alpha });
  };
  // tear-off calendar block without any number, anchored top centre, 200 x 256. o: top, color, lift
  P.calBlock = (c, x, y, s, deg, o = {}) => at(c, x, y, deg || 0, s, () => {
    const col = o.color || PAL.terracotta;
    piece(c, rrect(-100, 0, 200, 256, 8), col, { lift: o.lift ?? 1.8, seed: 240 });
    text(c, o.top || 'NĂM', 0, 39, { size: 30, color: '#F6ECD2', maxW: 170 });
    piece(c, rrect(-80, 62, 166, 184, 3), '#E3D5B6', { lift: 0.4, seed: 241 }); piece(c, rrect(-83, 58, 166, 184, 3), '#EDE0C4', { lift: 0.4, seed: 242 });
    at(c, -2, 146, 0, 1, () => P.calPage(c, 1));
    piece(c, rect(-88, 50, 172, 9), shade(col, -0.18), { lift: 0.5, seed: 244, wob: 0.8 });
    piece(c, ell(-44, 52, 6, 9, 10), PAL.greyCool, { lift: 0.4, wob: 0.3 }); piece(c, ell(44, 52, 6, 9, 10), PAL.greyCool, { lift: 0.4, wob: 0.3 });
  });
  // the pages torn off a calBlock at (x, y, s): n pages leave one after another as p goes 0..1 and fly out to `side` (-1 left, 1 right).
  // The last few (o.rest, default 3) drop onto a small pile under the block and stay there, so a still (p = 1) shows that pages were torn.
  // The block with its pile is 200 x 470 at s = 1.
  P.flyPages = (c, x, y, s, n, p, side = 1, o = {}) => {
    const px0 = x - 2 * s, py0 = y + 146 * s, rest = Math.min(o.rest ?? 3, n), step = 1 / n, live = 2.2 * step;
    for (let i = 0; i < n; i++) {
      const u = (clamp(p) - i * step) / live + (p >= 1 ? 1 : 0); if (u <= 0) continue;
      const a = rnd(i, 7), b = rnd(i, 8), k = i - (n - rest);
      if (k >= 0) { const q = clamp(u / 0.8), e = ease(q), arc = Math.sin(Math.PI * q);
        at(c, lerp(px0, px0 + side * (-20 + 22 * k) * s, e) + side * arc * 80 * s, lerp(py0, y + (346 + 10 * k) * s, e) - arc * 40 * s, side * lerp(-10, -8 + 9 * k, e), s * lerp(1, 0.86, e) * (1 + 0.25 * arc), () => P.calPage(c, 1));
        continue; }
      if (u >= 1) continue;
      const e = easeOut(u), fx = px0 + side * (430 + 200 * a) * Math.pow(u, 1.35) * s, fy = py0 - (230 + 70 * b) * e * s + 60 * u * u * s;
      at(c, fx, fy, side * (-18 - (120 + 160 * a) * u), s * (1 + 0.5 * e), () => P.calPage(c, 1 - clamp((u - 0.62) / 0.38)));
    }
  };
  // a paper thing dropped onto the picture from the camera side: p 0..1; fn draws it around (0, 0)
  P.stamp = (c, x, y, deg, p, fn) => {
    if (p <= 0) return; const e = easeOut(p), k0 = P.SH.k;
    c.save(); c.globalAlpha *= clamp(p * 4); P.SH.k = k0 * (1 + 3 * (1 - e));
    at(c, x - 14 * (1 - e), y - 40 * (1 - e), deg + 5 * (1 - e), lerp(1.5, 1, e), fn); P.SH.k = k0; c.restore();
  };
  P.pencil = (c, x, y, deg, s = 1) => at(c, x, y, deg, s, () => {
    piece(c, rect(-150, -11, 250, 22), PAL.ochre, { lift: 1, seed: 670 }); piece(c, rect(-150, -3, 250, 6), shade(PAL.ochre, -0.15), { lift: 0, wob: 0 });
    piece(c, [[100, -11], [140, 0], [100, 11]], '#E8CFA6', { lift: 1, seed: 671, wob: 0.6 }); piece(c, [[128, -4], [142, 0], [128, 4]], PAL.dark, { lift: 0, wob: 0 });
    piece(c, rrect(-176, -11, 28, 22, 5), PAL.rose, { lift: 1, seed: 672 });
  });
  // covered "?" card lowered on two strings from the top edge; it never opens. p 0..1 = the drop. o: title, cover, coverColor, titleSize, t (sway)
  P.coverCard = (c, cx, cy, w, h, p, o = {}) => {
    if (p <= 0) return; const e = back(p), yy = lerp(-h - 200, cy, e), k0 = P.SH.k, t = o.t || 0;
    const sway = p >= 1 ? Math.sin(t * 0.9) * 0.7 : (1 - easeOut(p)) * 3;
    at(c, cx, -260, sway, 1, () => {
      for (const sd of [-1, 1]) piece(c, strip([[sd * w * 0.38, -200], [sd * w * 0.38, yy + 260 - h / 2 + 10]], 5), '#6B5548', { lift: 1.2, wob: 0, seed: 40 + sd });
      P.SH.k = k0 * 1.5; P.flipCard(c, 0, yy + 260, w, h, 0, { title: o.title, titleSize: o.titleSize || 46, cover: o.cover || '?', coverColor: o.coverColor }); P.SH.k = k0;
    });
  };
  // a number card that turns from one figure to another: p 0..1. o: from {value, unit}, to {value, unit}, title, color, fromColor
  P.swapCard = (c, cx, cy, w, h, p, o = {}) => {
    const e = ease(clamp(p)), k0 = P.SH.k, A = o.from || {}, B = o.to || {};
    if (o.title) plaque(c, o.title, cx, cy - h / 2 - 74, { size: o.titleSize || 46, color: PAL.paper, lift: 1.5 });
    if (e < 0.5) { const ang = e * Math.PI, k = Math.cos(ang), up = Math.sin(ang);
      c.save(); c.translate(cx, cy - 22 * up); c.transform(Math.max(k, 0.025) * (1 + 0.05 * up), 0.09 * up, 0, 1 + 0.05 * up, 0, 0); P.SH.k = k0 * (1 + 2.4 * up);
      P.flipCard(c, 0, 0, w, h, 1, { value: A.value, unit: A.unit, pre: A.pre, medium: A.medium, color: o.fromColor || PAL.indigo }); c.restore(); P.SH.k = k0;
    } else P.flipCard(c, cx, cy, w, h, p, { value: B.value, unit: B.unit, pre: B.pre, medium: B.medium, note: B.note, color: o.color || PAL.terracotta });
  };
  // the torn paper divider of a split stage; p 0..1 = it drops in from the top
  P.divider = (c, mid = W / 2, p = 1, color) => {
    const L = [], R = [];
    for (let y = -420; y <= H + 420; y += 36) { const i = y / 36; L.push([mid - 17 + (rnd(i, 501) - 0.5) * 14, y]); R.unshift([mid + 17 + (rnd(i, 502) - 0.5) * 14, y]); }
    const k0 = P.SH.k; P.SH.k = k0 * 2.4;
    at(c, 0, -(1 - ease(clamp(p))) * (H + 500), 0, 1, () => piece(c, L.concat(R), color || PAL.cream, { seed: 503, lift: 1, wob: 0 }));
    P.SH.k = k0;
  };
  // split stage built from two real sets: each half is a clipped window on its own set.
  // o: mid, left / right {set, cam, dx (shift of the set in px), opts (set options), actors(c), draw(c) (instead of a set)}, divider 0..1 (0 = none)
  P.splitSets = (c, t, o = {}) => {
    const mid = o.mid ?? W / 2;
    [o.left, o.right].forEach((h, i) => { if (!h) return;
      c.save(); c.beginPath(); if (i) c.rect(mid, -600, 3000, 2400); else c.rect(mid - 3000, -600, 3000, 2400); c.clip(); c.translate(h.dx || 0, 0);
      if (h.set) P.sets[h.set](c, t, h.cam || { x: 0, y: 0, zoom: 1 }, h.actors, h.opts || {}); else if (h.draw) h.draw(c);
      c.restore(); });
    if ((o.divider ?? 1) > 0) P.divider(c, mid, o.divider ?? 1, o.dividerColor);
  };
  // ---------- figures built from the shot's own words and values (paper mode, second round)
  const MC2 = document.createElement('canvas').getContext('2d');
  // "tối đa 6 tháng" -> {pre: 'tối đa', value: '6', unit: 'tháng'}: the number is the big part. No number: {value, medium} (shown whole, medium size)
  P.figParts = v => { const s = String(v ?? '').trim(), m = /^(.*?)(\d[\d.,]*\d|\d)(\s*%)?(.*)$/.exec(s);
    if (!m) return s.length > 3 ? { value: s, medium: true } : { value: s };
    return { pre: m[1].trim(), value: m[2] + (m[3] ? '%' : ''), unit: m[4].trim() }; };
  // first number of a text: "1,5 triệu" -> 1.5, "3.500.000 đồng" -> 3500000, none -> null
  P.num = s => { const m = /\d[\d.,]*\d|\d/.exec(String(s)); if (!m) return null; const v = m[0];
    return /^\d{1,3}([.,]\d{3})+$/.test(v) ? +v.replace(/[.,]/g, '') : parseFloat(v.replace(',', '.')); };
  // tier chart: 2-5 horizontal paper bars, a label and a value each. Centred on (0, 0). o: rows [{label, value, f 0..1}], lit (1 = first), title, ac (accent)
  P.tierSize = o => ({ w: 1240, h: (o.title ? 116 : 0) + o.rows.length * 112 + (o.rows.length - 1) * 20 });
  P.tierChart = (c, p, o) => {
    const n = o.rows.length, sz = P.tierSize(o), col0 = (o.ac && o.ac.c) || PAL.indigo, y0 = -sz.h / 2 + (o.title ? 116 : 0), x0 = -620, bx = x0 + 404;
    if (o.title) plaque(c, o.title, 0, -sz.h / 2 + 46, { size: 50, color: PAL.paper, lift: 1.4 });
    o.rows.forEach((r, i) => { const pi = clamp(p * (1 + 0.3 * (n - 1)) - 0.3 * i), lit = o.lit === i + 1, len = Math.max(44, 500 * r.f) * ease(pi);
      at(c, 0, y0 + 56 + i * 132, 0, 1, () => {
        piece(c, rrect(x0, -46, 384, 92, 10), lit ? PAL.ochreLight : PAL.paper, { seed: 1400 + i, lift: lit ? 1.8 : 1.2 });
        text(c, r.label, x0 + 192, 17, { size: 46, color: PAL.ink, maxW: 350 });
        piece(c, rrect(bx, -30, 500, 60, 8), '#D8CCB4', { lift: 0, seed: 1410 + i, alpha: 0.5 });
        if (pi > 0) { piece(c, rrect(bx, -40, len, 80, 8), lit ? col0 : mix(col0, '#EADFC8', o.lit ? 0.5 : 0.2), { seed: 1420 + i, lift: lit ? 1.7 : 1 });
          if (lit) piece(c, [[x0 - 44, -22], [x0 - 12, 0], [x0 - 44, 22]], PAL.terracotta, { seed: 1430, lift: 1 }); }
        const vp = back((pi - 0.55) / 0.45); if (vp > 0) text(c, r.value, bx + len + 24, 24, { size: 66 * (0.6 + 0.4 * vp), font: 'serif', weight: 800, align: 'left', cut: true, color: lit ? PAL.terraDark : PAL.ink, maxW: 290 });
      }); });
  };
  // arithmetic strip: 2-3 number cards, the signs between them as paper shapes, "=" and a result card. Centred on (0, 0).
  // o: terms [{value, label}], ops ['+' | '-' | 'x'], result {value, label}, title, ac
  const sumCells = o => { const cells = [], card = (tm, res) => { const f = P.figParts(tm.value), big = f.medium ? 64 : 112;
      const w = Math.max(210, textW(MC2, f.value, big, 800, true) + 90, f.unit ? textW(MC2, f.unit, 40) + 70 : 0, f.pre ? textW(MC2, f.pre, 34) + 70 : 0, tm.label ? textW(MC2, tm.label, 38) + 30 : 0);
      cells.push({ f, w: Math.min(w, 520), big, label: tm.label, res }); };
    o.terms.forEach((tm, i) => { if (i) cells.push({ op: o.ops[i - 1] || o.ops[0] || '+', w: 96 }); card(tm, false); }); cells.push({ op: '=', w: 96 }); card(o.result, true);
    return cells; };
  P.sumSize = o => { const cells = sumCells(o); return { w: cells.reduce((s, k) => s + k.w, 0) + 26 * (cells.length - 1), h: (o.title ? 116 : 0) + 220 + (cells.some(k => k.label) ? 100 : 0) }; };
  P.sumStrip = (c, p, o) => {
    const cells = sumCells(o), sz = P.sumSize(o), n = cells.length, ac = o.ac || { c: PAL.indigo, ink: '#F6ECD2' }, cy = -sz.h / 2 + (o.title ? 116 : 0) + 110; let x = -sz.w / 2;
    if (o.title) plaque(c, o.title, 0, -sz.h / 2 + 46, { size: 50, color: PAL.paper, lift: 1.4 });
    cells.forEach((k, i) => { const cx = x + k.w / 2, pi = back(clamp(p * (1 + 0.22 * (n - 1)) - 0.22 * i) / 0.6); x += k.w + 26; if (pi <= 0) return;
      at(c, cx, cy, 0, 0.5 + 0.5 * Math.min(pi, 1.1), () => {
        if (k.op) { const bar = (deg, dy = 0) => at(c, 0, dy, deg, 1, () => piece(c, rrect(-33, -9, 66, 18, 5), PAL.ink, { lift: 1, seed: 1440 + i }));
          if (k.op === '=') { bar(0, -16); bar(0, 16); } else if (k.op === '+') { bar(0); bar(90); } else if (k.op === 'x' || k.op === '×') { bar(45); bar(-45); } else bar(0);
          return; }
        const f = k.f, ink = k.res ? ac.ink : PAL.ink, hi = k.res ? (ac.ink === PAL.ink ? PAL.terraDark : '#F6ECD2') : PAL.terraDark;
        piece(c, rrect(-k.w / 2, -105, k.w, 210, 18), k.res ? ac.c : PAL.paper, { seed: 1450 + i, lift: k.res ? 2 : 1.4 });
        if (k.res) piece(c, rrect(-k.w / 2 + 12, -93, k.w - 24, 186, 12), '#F6ECD2', { holes: [rrect(-k.w / 2 + 18, -87, k.w - 36, 174, 9)], lift: 0, alpha: 0.5, seed: 1460 + i });
        if (f.pre) text(c, f.pre, 0, -58, { size: 34, color: ink, maxW: k.w - 40 });
        text(c, f.value, 0, (f.medium ? 22 : f.unit ? 30 : 42) + (f.pre ? 14 : 0), { size: k.big * (f.pre ? 0.86 : 1), font: 'serif', weight: 800, color: hi, cut: true, maxW: k.w - 50 });
        if (f.unit) text(c, f.unit, 0, 80, { size: 40, color: ink, maxW: k.w - 40 });
        if (k.label) plaque(c, k.label, 0, 160, { size: 38, color: '#EFE2C6', lift: 0.8, padX: 16, seed: 1470 + i });
      }); });
  };
  // two labelled pipes that run into one pot. Centred on (0, 0), 980 x 640 (+ title). o: from [{label, value}], to (text on the pot), title, ac, t
  P.pipesSize = o => ({ w: 980, h: 640 + (o.title ? 116 : 0) });
  P.pipes = (c, p, o) => {
    const sz = P.pipesSize(o), oy = (o.title ? 58 : 0), cols = [PAL.blue, PAL.terracotta], t = o.t, e = clamp(p);
    if (o.title) plaque(c, o.title, 0, -sz.h / 2 + 46, { size: 50, color: PAL.paper, lift: 1.4 });
    at(c, 0, oy, 0, 1, () => {
      [-1, 1].forEach((sd, i) => { const src = o.from[i], path = smooth([[sd * 300, -230], [sd * 300, -120], [sd * 250, -50], [sd * 110, -22], [sd * 66, 20], [sd * 62, 96]], false, 8), col = cols[i];
        piece(c, strip(path, 56), col, { seed: 1480 + i, lift: 1.2 }); piece(c, strip(path, 30), shade(col, 0.45), { seed: 1482 + i, lift: 0, wob: 0.6 });
        for (let k = 0; k < 5; k++) { const u = t == null ? (k + 0.5) / 5 : ((t * 0.3 + k / 5) % 1 + 1) % 1; if (u > e * 1.3) continue; const q = path[Math.min(path.length - 1, Math.round(u * (path.length - 1)))];
          piece(c, ell(q[0], q[1], 12, 12, 12), PAL.ochre, { lift: 0.4, seed: 1484 + k, wob: 0.4 }); }
        piece(c, rrect(sd * 300 - 52, -262, 104, 40, 8), shade(col, -0.2), { seed: 1490 + i, lift: 1 });
        plaque(c, src.label, sd * 300, -300 + 6, { size: 46, color: PAL.paper, lift: 1.5, seed: 1492 + i, deg: sd * 1.5 });
        if (src.value) at(c, sd * 392, -110, sd * -3, 1, () => { const w = textW(MC2, src.value, 54, 800, true) + 44; piece(c, rrect(-w / 2, -42, w, 84, 10), PAL.ochreLight, { seed: 1494 + i, lift: 1.4 }); text(c, src.value, 0, 19, { size: 54, font: 'serif', weight: 800, color: PAL.terraDark }); });
      });
      const fill = ease(clamp(p * 1.3 - 0.3));
      piece(c, ell(0, 104, 188, 30, 26), '#5A4036', { seed: 1500, lift: 0 });
      piece(c, ell(0, 112 - 10 * fill, 166 * (0.7 + 0.3 * fill), 22, 22), PAL.ochre, { seed: 1501, lift: 0, alpha: fill });
      piece(c, smooth([[-198, 104], [-268, 190], [-246, 286], [-150, 318], [150, 318], [246, 286], [268, 190], [198, 104], [0, 132]], true, 5), PAL.terraDark, { seed: 1502, lift: 1.6 });
      piece(c, strip(smooth([[-205, 100], [0, 134], [205, 100]], false, 6), 20), shade(PAL.terraDark, 0.22), { seed: 1503, lift: 0.6 });
      at(c, 0, 226, -1.5, 1, () => { const w = Math.min(480, textW(MC2, o.to, 48) + 60); piece(c, rrect(-w / 2, -44, w, 88, 10), PAL.paper, { seed: 1504, lift: 1.2 }); text(c, o.to, 0, 17, { size: 48, color: PAL.ink, maxW: w - 36 }); });
    });
  };
})();
