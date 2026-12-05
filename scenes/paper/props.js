// Paper-cut puppet theatre kit, part 3: props and the three layered sets (alley with sticky-rice stall, factory gate, tabletop).
// Props: P.props.<name>(c, x, y, scale, o). Sets: P.sets.<name>(c, t, cam, actors, o) draw 4-5 depth layers back to front and call
// actors(c) inside the floor layer, so puppets stand between the back wall and the foreground props.
(function () {
  const P = window.P, { PAL, DEG, clamp, lerp, rnd, piece, rect, rrect, ell, smooth, strip, move, mix, shade, at, text, layer } = P;
  const pr = P.props, W = P.W, H = P.H;

  // ---------- small props
  // envelope, centred, 150 x 96. o: deg, color, label (text on the front), lift
  pr.envelope = (c, x, y, s, o = {}) => at(c, x, y, o.deg || 0, s, () => {
    const col = o.color || '#EFE0BE';
    piece(c, rrect(-75, -48, 150, 96, 5), col, { lift: o.lift ?? 1, seed: 201 });
    piece(c, [[-73, -47], [73, -47], [0, 6]], shade(col, -0.1), { lift: 0.45, seed: 202, wob: 1 });
    piece(c, rrect(46, -40, 18, 22, 2), PAL.terracotta, { lift: 0.15, seed: 203, wob: 0.5 });
    if (o.label) { piece(c, rrect(-56, 12, 112, 27, 3), PAL.paper, { lift: 0.2, seed: 204, wob: 0.6 }); text(c, o.label, 0, 32, { size: 17, maxW: 100, color: PAL.terraDark }); }
    else { piece(c, rect(-50, 18, 70, 4), shade(col, -0.25), { lift: 0, wob: 0 }); piece(c, rect(-50, 28, 46, 4), shade(col, -0.25), { lift: 0, wob: 0 }); }
  });
  // blue social-insurance booklet, centred, 104 x 146. o: deg, color, text (true/false; default only when drawn large)
  pr.booklet = (c, x, y, s, o = {}) => at(c, x, y, o.deg || 0, s, () => {
    const col = o.color || PAL.blue;
    piece(c, rrect(-49, -70, 101, 143, 5), PAL.paper, { lift: o.lift ?? 1, seed: 210 });
    piece(c, rrect(-52, -73, 104, 146, 6), col, { lift: 0.5, seed: 211 });
    piece(c, rect(-52, -73, 12, 146), shade(col, -0.2), { lift: 0, seed: 212, wob: 0.6 });
    piece(c, ell(4, -30, 17, 17, 16), '#F1E3BE', { lift: 0.2, seed: 213, wob: 0.6 }); piece(c, ell(4, -30, 9, 9, 12), PAL.terracotta, { lift: 0, wob: 0.4 });
    if (o.text ?? s >= 1.5) { text(c, 'SỔ', 4, 14, { size: 17, color: '#F6ECD2' }); text(c, 'BẢO HIỂM XÃ HỘI', 4, 34, { size: 9.4, color: '#F6ECD2', maxW: 84 }); }
    else { piece(c, rect(-12, 6, 32, 5), '#F1E3BE', { lift: 0, wob: 0 }); piece(c, rect(-24, 20, 56, 4), '#F1E3BE', { lift: 0, wob: 0 }); }
    piece(c, rect(-18, 48, 44, 3), shade(col, 0.35), { lift: 0, wob: 0 });
  });
  // banknotes as plain paper slips (no currency artwork): a fanned stack, centred. o: n, fan (0 = neat pile), deg, colors
  pr.notes = (c, x, y, s, o = {}) => at(c, x, y, o.deg || 0, s, () => {
    const n = o.n ?? 5, fan = o.fan ?? 1, cols = o.colors || ['#9DB58C', '#D7A69B', '#9EB5CB', '#E3CB8C', '#B7A6C4'];
    for (let i = 0; i < n; i++) at(c, (i - (n - 1) / 2) * 16 * fan + (rnd(i, 61) - 0.5) * 6, (i - (n - 1) / 2) * 10 * fan + (rnd(i, 62) - 0.5) * 4, (i - (n - 1) / 2) * 7 * fan + (rnd(i, 63) - 0.5) * 3, 1, () => {
      const col = cols[i % cols.length];
      piece(c, rrect(-82, -37, 164, 74, 4), col, { lift: 0.7, seed: 220 + i });
      piece(c, rrect(-74, -29, 148, 58, 3), shade(col, 0.28), { lift: 0, seed: 230 + i, wob: 0.8 });
      piece(c, ell(-44, 0, 19, 19, 16), shade(col, -0.12), { lift: 0, wob: 0.5 });
      piece(c, rect(-8, -16, 60, 7), shade(col, -0.2), { lift: 0, wob: 0 }); piece(c, rect(-8, 0, 40, 5), shade(col, -0.12), { lift: 0, wob: 0 }); piece(c, rect(-8, 12, 52, 5), shade(col, -0.12), { lift: 0, wob: 0 });
    });
  });
  // tear-off calendar block, anchored at its top centre, 200 x 256. o: top (header), big (the day or year), sub, next (text under the page),
  // tear 0..1 (the top page rips off, turns and falls), color, deg
  pr.calendar = (c, x, y, s, o = {}) => at(c, x, y, o.deg || 0, s, () => {
    const col = o.color || PAL.terracotta, tear = clamp(o.tear ?? 0);
    piece(c, rrect(-100, 0, 200, 256, 8), col, { lift: o.lift ?? 1.2, seed: 240 });
    text(c, o.top || 'THÁNG 7', 0, 37, { size: 26, color: '#F6ECD2', maxW: 170 });
    piece(c, rrect(-80, 62, 166, 184, 3), '#E3D5B6', { lift: 0.4, seed: 241 }); piece(c, rrect(-83, 58, 166, 184, 3), '#EDE0C4', { lift: 0.4, seed: 242 });
    const page = (big, sub, a) => {
      piece(c, rrect(-86, 54, 168, 184, 3), PAL.paper, { lift: 0.5, seed: 243, alpha: a });
      text(c, big, -2, 170, { size: 104, font: 'serif', weight: 800, color: PAL.indigo, maxW: 150, alpha: a });
      if (sub) text(c, sub, -2, 216, { size: 22, color: PAL.terraDark, maxW: 150, alpha: a });
    };
    if (tear > 0) {
      page(o.next ?? o.big ?? '', o.subNext ?? o.sub, 1);
      const e = tear * tear;
      c.save(); c.translate(-86, 54); c.rotate((-tear * 24 - e * 30) * DEG); c.translate(86 + e * 70, -54 + e * 330); c.transform(1, 0, -0.18 * Math.sin(tear * 3.1), 1 - 0.12 * Math.sin(tear * 3.1), 0, 0);
      const k0 = P.SH.k; P.SH.k = k0 * (1 + 2.5 * Math.sin(tear * 3.1)); page(o.big ?? '', o.sub, 1 - clamp((tear - 0.75) / 0.25)); P.SH.k = k0; c.restore();
    } else page(o.big ?? '15', o.sub, 1);
    piece(c, rect(-88, 50, 172, 9), shade(col, -0.18), { lift: 0.5, seed: 244, wob: 0.8 });
    piece(c, ell(-44, 52, 6, 9, 10), PAL.greyCool, { lift: 0.4, wob: 0.3 }); piece(c, ell(44, 52, 6, 9, 10), PAL.greyCool, { lift: 0.4, wob: 0.3 });
  });
  // low plastic stool, anchored bottom centre. o: color, h (seat height, default 88 = P.POSE.sitLow), w
  pr.stool = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const col = o.color || PAL.terracotta, h = o.h ?? 88, w = o.w ?? 112;
    piece(c, [[-w / 2 + 10, -h + 8], [w / 2 - 10, -h + 8], [w / 2, 0], [w / 2 - 18, 0], [w / 2 - 28, -h + 40], [-w / 2 + 28, -h + 40], [-w / 2 + 18, 0], [-w / 2, 0]], shade(col, -0.16), { seed: 250 });
    piece(c, rrect(-w / 2, -h, w, 20, 8), col, { seed: 251 });
  });
  // low wooden table / bench, anchored bottom centre. o: w, h, color
  pr.table = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const col = o.color || PAL.wood, w = o.w ?? 280, h = o.h ?? 96;
    piece(c, rect(-w / 2 + 16, -h + 8, 18, h - 8), shade(col, -0.2), { seed: 255 }); piece(c, rect(w / 2 - 34, -h + 8, 18, h - 8), shade(col, -0.2), { seed: 256 });
    piece(c, rect(-w / 2 + 30, -h * 0.45, w - 60, 10), shade(col, -0.26), { seed: 257, lift: 0.4 });
    piece(c, rrect(-w / 2, -h, w, 18, 5), col, { seed: 258 });
  });
  // charcoal stove with a steaming pot of sticky rice, anchored bottom centre (about 160 x 215 + steam). o: t (steam), color
  pr.steamer = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const t = o.t ?? 0, pot = o.color || '#A9B2B0';
    for (let i = 0; i < 3; i++) {  // steam curls: cream paper ribbons that rise and fade
      const u = ((t * 0.22 + i / 3) % 1 + 1) % 1, x0 = -34 + 34 * i + Math.sin(t * 0.9 + i * 2) * 6, y0 = -226 - u * 170;
      piece(c, strip(smooth([[x0, y0 + 70], [x0 + 16, y0 + 46], [x0 - 12, y0 + 22], [x0 + 8, y0]], false, 6), 15, true), PAL.paper, { lift: 0.8, alpha: Math.sin(Math.PI * u) * 0.8, wob: 0, seed: 260 + i });
    }
    piece(c, rrect(-54, -74, 108, 74, 10), PAL.brick, { seed: 264 }); piece(c, rrect(-18, -40, 36, 26, 6), '#4A3030', { lift: 0, seed: 265 });
    piece(c, ell(0, -26, 10, 6, 10), PAL.ochre, { lift: 0, wob: 0.4, alpha: 0.7 + 0.3 * Math.sin(t * 5) });
    piece(c, rrect(-96, -150, 30, 14, 5), shade(pot, -0.2), { seed: 266 }); piece(c, rrect(66, -150, 30, 14, 5), shade(pot, -0.2), { seed: 267 });
    piece(c, rrect(-76, -172, 152, 104, 14), pot, { seed: 268 });
    piece(c, rect(-70, -128, 140, 5), shade(pot, -0.14), { lift: 0, wob: 0 }); piece(c, rect(-70, -100, 140, 5), shade(pot, -0.14), { lift: 0, wob: 0 });
    at(c, 4, -178, -5, 1, () => { piece(c, smooth([[-80, 4], [-60, -18], [0, -30], [60, -18], [80, 4], [0, 10]], true, 4), shade(pot, 0.22), { seed: 269 }); piece(c, ell(0, -32, 10, 7, 10), '#4A3030', { seed: 270, lift: 0.5 }); });
  });
  // bamboo basket of sticky rice under a cloth, with banana leaves; anchored bottom centre (about 190 x 130)
  pr.basket = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const b = o.color || '#C9994F';
    piece(c, smooth([[98, -86], [150, -112], [164, -92], [120, -66]], true, 4), PAL.moss, { seed: 280 }); piece(c, strip([[102, -82], [156, -102]], 3, true), PAL.mossDark, { lift: 0, wob: 0 });
    piece(c, smooth([[-80, -70], [-60, -108], [-10, -128], [44, -116], [80, -70]], true, 5), o.rice || '#F1DA8C', { seed: 281 });
    for (let i = 0; i < 12; i++) piece(c, ell(-52 + rnd(i, 71) * 104, -78 - rnd(i, 72) * 34 * (1 - Math.abs(rnd(i, 71) - 0.5)), 3.4, 2.6, 8), i % 3 ? '#D9A441' : '#B9694A', { lift: 0, wob: 0 });
    piece(c, smooth([[-92, -66], [-74, -112], [-28, -126], [-6, -100], [-30, -62], [-70, -48]], true, 5), '#F6EDDA', { seed: 282, lift: 0.8 });
    piece(c, [[-94, -72], [94, -72], [76, 0], [-76, 0]], b, { seed: 283 });
    for (let i = 0; i < 3; i++) piece(c, rect(-88 + i * 5, -54 + i * 19, 176 - i * 10, 6), shade(b, -0.17), { lift: 0, wob: 0.8, seed: 284 + i });
    for (let i = 0; i < 7; i++) piece(c, strip([[-70 + i * 24, -66], [-60 + i * 20.5, -4]], 3.4), shade(b, 0.2), { lift: 0, wob: 0 });
    piece(c, rrect(-100, -80, 200, 14, 6), shade(b, -0.1), { seed: 288, lift: 0.6 });
  });
  // striped shop awning seen from the front; (x, y) is its top-left corner. o: colors [a, b], n stripes, drop (valance height)
  pr.awning = (c, x, y, w, h, o = {}) => {
    const cols = o.colors || [PAL.terracotta, '#F3E6C8'], n = o.n ?? 9, ins = o.inset ?? 34, drop = o.drop ?? 30, sw = w / n;
    piece(c, [[x + ins, y], [x + w - ins, y], [x + w, y + h], [x, y + h]], cols[0], { lift: 2.2, seed: 290 });
    for (let i = 0; i < n; i++) {
      const u0 = i / n, u1 = (i + 1) / n, col = cols[i % 2];
      piece(c, [[x + ins + (w - 2 * ins) * u0, y], [x + ins + (w - 2 * ins) * u1, y], [x + w * u1, y + h], [x + w * u0, y + h]], col, { lift: 0, seed: 291 + i, wob: 0.8 });
      piece(c, smooth([[x + i * sw, y + h - 2], [x + (i + 1) * sw, y + h - 2], [x + (i + 1) * sw - 3, y + h + drop * 0.7], [x + (i + 0.5) * sw, y + h + drop], [x + i * sw + 3, y + h + drop * 0.7]], true, 3), shade(col, -0.07), { lift: 0.8, seed: 301 + i });
    }
  };
  // bicycle, side view, anchored on the ground under its middle (about 230 x 160). o: color, flip
  pr.bicycle = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    if (o.flip) c.scale(-1, 1);
    const col = o.color || PAL.moss, tyre = '#40363F', bar = (a, b, w = 7, k = col) => piece(c, strip([a, b], w), k, { lift: 0.6, seed: a[0] + b[1] });
    for (const wx of [-80, 80]) { piece(c, ell(wx, -54, 54, 54, 26), tyre, { holes: [ell(wx, -54, 45, 45, 22)], seed: 310 + wx, lift: 0.8 }); piece(c, ell(wx, -54, 7, 7, 10), PAL.greyCool, { lift: 0.3, wob: 0.4 }); }
    bar([-80, -54], [-22, -52]); bar([-80, -54], [-36, -122], 6); bar([-22, -52], [-38, -134]); bar([-36, -122], [44, -126]); bar([-22, -52], [46, -116]); bar([46, -130], [80, -54], 6);
    bar([46, -126], [40, -154], 6); bar([28, -158], [58, -152], 7, tyre);
    piece(c, smooth([[-62, -140], [-22, -144], [-16, -136], [-44, -130], [-60, -132]], true, 4), '#5B4236', { seed: 318, lift: 0.7 });
    if (o.basket !== false) piece(c, [[56, -150], [100, -150], [94, -116], [60, -116]], PAL.ochreLight, { seed: 319, lift: 0.8 });
  });
  // motorbike (step-through), side view facing right, anchored on the ground under its middle (about 240 x 160). o: color, flip
  pr.motorbike = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    if (o.flip) c.scale(-1, 1);
    const col = o.color || PAL.terracotta, tyre = '#40363F';
    piece(c, strip([[60, -112], [78, -38]], 9), PAL.greyCool, { seed: 320, lift: 0.5 });
    for (const wx of [-72, 78]) { piece(c, ell(wx, -37, 37, 37, 22), tyre, { seed: 321 + wx, lift: 0.8 }); piece(c, ell(wx, -37, 15, 15, 14), '#D8D0C0', { lift: 0, wob: 0.5 }); }
    piece(c, smooth([[-112, -74], [-84, -94], [-22, -96], [0, -72], [24, -70], [42, -112], [58, -132], [74, -124], [72, -90], [58, -58], [28, -42], [-34, -40], [-84, -52]], true, 4), col, { seed: 324 });
    piece(c, smooth([[-100, -96], [-26, -103], [-12, -92], [-30, -86], [-94, -86]], true, 4), '#40363F', { seed: 325, lift: 0.6 });
    piece(c, ell(72, -112, 9, 11, 12), PAL.ochreLight, { lift: 0.3, wob: 0.4 });
    piece(c, strip([[48, -134], [76, -142]], 7), tyre, { seed: 326, lift: 0.6 }); piece(c, strip([[56, -140], [50, -160]], 3.5), tyre, { lift: 0.3, wob: 0 }); piece(c, ell(48, -164, 9, 6, 10), PAL.greyCool, { lift: 0.5, wob: 0.3 });
    piece(c, smooth([[-110, -62], [-70, -80], [-36, -62], [-50, -56], [-72, -66], [-100, -52]], true, 4), shade(col, -0.18), { seed: 327, lift: 0.5 });
  });
  // wall time clock with a card slot, centred (140 x 190). o: t, time (hours, e.g. 14 = 2 pm at t = 0), color
  pr.timeClock = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const col = o.color || PAL.indigo, tm = (o.time ?? 14) + (o.t ?? 0) / 240;
    piece(c, rrect(-70, -95, 140, 190, 12), col, { seed: 330, lift: 1.4 });
    piece(c, ell(0, -32, 50, 50, 26), '#F6ECD2', { seed: 331, lift: 0.5 });
    for (let i = 0; i < 12; i++) at(c, 0, -32, i * 30, 1, () => piece(c, rect(-1.6, -45, 3.2, i % 3 ? 5 : 10), PAL.indigoDark, { lift: 0, wob: 0 }));
    at(c, 0, -32, (tm % 12) * 30, 1, () => piece(c, rrect(-3.5, -26, 7, 32, 3), PAL.indigoDark, { lift: 0.3, wob: 0 }));
    at(c, 0, -32, (tm % 1) * 360, 1, () => piece(c, rrect(-2.5, -40, 5, 47, 2), PAL.terracotta, { lift: 0.4, wob: 0 }));
    piece(c, ell(0, -32, 4.5, 4.5, 10), PAL.indigoDark, { lift: 0.2, wob: 0 });
    piece(c, rrect(-26, 30, 52, 44, 3), PAL.paper, { seed: 333, lift: 0.5 }); piece(c, rect(-18, 40, 36, 3), PAL.greyCool, { lift: 0, wob: 0 }); piece(c, rect(-18, 48, 24, 3), PAL.greyCool, { lift: 0, wob: 0 });
    piece(c, rrect(-44, 54, 88, 26, 5), shade(col, -0.25), { seed: 334, lift: 0.7 });
    piece(c, ell(50, 78, 5, 5, 8), PAL.ochre, { lift: 0, wob: 0, alpha: 0.6 + 0.4 * Math.sin((o.t ?? 0) * 4) });
  });
  // rack of time cards, centred (170 x 190)
  pr.cardRack = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    piece(c, rrect(-85, -95, 170, 190, 6), o.color || PAL.woodDark, { seed: 340, lift: 1.2 });
    for (let r = 0; r < 4; r++) for (let k = 0; k < 5; k++) {
      const cx = -66 + k * 33, cy = -80 + r * 44;
      if (rnd(r * 5 + k, 81) > 0.22) piece(c, rrect(cx - 11, cy, 22, 30, 2), [PAL.paper, '#EBD9B0', '#E7C9B8'][(r + k * 2) % 3], { lift: 0.3, seed: 341 + r * 5 + k, wob: 0.6 });
      piece(c, rect(cx - 14, cy + 22, 28, 12), shade(o.color || PAL.woodDark, -0.2), { lift: 0.3, seed: 370 + r * 5 + k, wob: 0.6 });
    }
  });
  // potted plant, anchored bottom centre. o: color, pot, n (leaves), h
  pr.plant = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const col = o.color || PAL.moss, n = o.n ?? 7, h = o.h ?? 150;
    for (let i = 0; i < n; i++) { const a = lerp(-62, 62, n > 1 ? i / (n - 1) : 0.5) + (rnd(i, 91) - 0.5) * 14, l = h * (0.7 + rnd(i, 92) * 0.5);
      at(c, 0, -58, a, 1, () => piece(c, smooth([[0, 0], [16, -l * 0.5], [0, -l], [-16, -l * 0.5]], true, 4), i % 2 ? col : shade(col, -0.18), { seed: 380 + i, lift: 0.7 })); }
    piece(c, [[-44, -64], [44, -64], [34, 0], [-34, 0]], o.pot || PAL.brick, { seed: 390 }); piece(c, rrect(-50, -74, 100, 18, 6), shade(o.pot || PAL.brick, 0.12), { seed: 391, lift: 0.5 });
  });
  // cup of tea seen from above, centred
  pr.teacup = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    piece(c, ell(0, 0, 66, 66, 28), o.saucer || '#E9DCC0', { seed: 395, lift: 1 });
    piece(c, rrect(36, -12, 44, 24, 10), PAL.paper, { seed: 396, lift: 0.8 });
    piece(c, ell(0, 0, 45, 45, 24), PAL.paper, { seed: 397, lift: 0.9 }); piece(c, ell(0, 0, 36, 36, 22), '#B7773F', { seed: 398, lift: 0 });
    piece(c, smooth([[-20, -10], [-6, -22], [8, -18], [-8, -8]], true, 4), '#C98F55', { lift: 0, wob: 0, alpha: 0.8 });
  });

  // ---------- helpers for facades
  function win(c, x, y, w, h, o = {}) {  // window: dark glass, a frame that casts a shadow on it, optional shutters / grille
    const fr = o.frame || PAL.cream;
    piece(c, rect(x, y, w, h), o.glass || '#4E5672', { lift: 0, seed: x + y });
    if (o.light) piece(c, rect(x + 6, y + 6, w - 12, h - 12), PAL.ochreLight, { lift: 0, alpha: o.light, seed: x });
    if (o.grille) for (let i = 1; i < 4; i++) piece(c, rect(x + w * i / 4 - 2.5, y, 5, h), o.grille, { lift: 0.3, wob: 0.5, seed: x + i });
    piece(c, rect(x - 10, y - 10, w + 20, h + 20), fr, { holes: [rect(x, y, w, h)], lift: 0.7, seed: x * 1.3 + y });
    if (o.cross !== false) { piece(c, rect(x + w / 2 - 3, y, 6, h), fr, { lift: 0.3, wob: 0.5, seed: x + 3 }); }
    if (o.shutters) for (const sd of [-1, 1]) { const sx = sd < 0 ? x - 12 - w * 0.46 : x + w + 12;
      piece(c, rect(sx, y - 8, w * 0.46, h + 16), o.shutters, { lift: 0.9, seed: sx + y });
      for (let i = 0; i < Math.floor(h / 22); i++) piece(c, rect(sx + 6, y + 4 + i * 22, w * 0.46 - 12, 5), shade(o.shutters, -0.18), { lift: 0, wob: 0.5, seed: sx + i }); }
    if (o.sill) piece(c, rect(x - 18, y + h + 8, w + 36, 12), shade(fr, -0.1), { lift: 0.8, seed: x + 9 });
  }
  function door(c, x, y, w, h, col, o = {}) {
    piece(c, rect(x - 12, y - 12, w + 24, h + 12), o.frame || PAL.cream, { lift: 0.6, seed: x + 1 });
    piece(c, rect(x, y, w, h), col, { lift: 0.3, seed: x + 2 });
    if (o.louvre) for (let i = 0; i < Math.floor((h - 30) / 24); i++) piece(c, rect(x + 12, y + 16 + i * 24, w - 24, 6), shade(col, -0.17), { lift: 0, wob: 0.6, seed: x + i * 3 });
    else { piece(c, rrect(x + 14, y + 18, w - 28, h * 0.38, 4), shade(col, 0.14), { lift: 0, seed: x + 5 }); piece(c, rrect(x + 14, y + h * 0.5, w - 28, h * 0.4, 4), shade(col, 0.14), { lift: 0, seed: x + 6 }); }
    if (o.split) piece(c, rect(x + w / 2 - 2, y, 4, h), shade(col, -0.3), { lift: 0, wob: 0 });
    piece(c, ell(x + w * (o.split ? 0.44 : 0.84), y + h * 0.52, 5, 5, 8), PAL.ochre, { lift: 0.3, wob: 0 });
  }
  const blob = (c, x, y, r, col, seed, o = {}) => { const pts = []; for (let i = 0; i < 9; i++) { const a = i / 9 * 6.283, rr = r * (0.78 + rnd(i, seed) * 0.4); pts.push([x + Math.cos(a) * rr * (o.sx || 1), y + Math.sin(a) * rr]); } piece(c, smooth(pts, true, 4), col, Object.assign({ seed }, o)); };

  // ---------- set 1: a narrow city alley in the early morning, with a sticky-rice stall
  // actors(c) is called in the floor layer (z 0.78): stand puppets at y about 900-940; the stall's stools are at x 330 and 730 (seat 88 high).
  // o: stall (false = empty alley), sign (text on the stall's sign), noSteam, stools [x1, x2], behind(c) (puppets behind the stall table, e.g. the seller at x 540)
  P.sets.alley = (c, t, cam, actors, o = {}) => {
    layer(c, cam, 0, () => {
      piece(c, rect(-400, -200, 2720, 1500), '#F2C9A2', { lift: 0, seed: 1 });
      piece(c, smooth([[-400, 300], [200, 262], [700, 290], [1200, 250], [1800, 284], [2320, 258], [2320, 1300], [-400, 1300]], true, 4), '#F7DDB0', { lift: 0.6, seed: 2 });
      piece(c, ell(1010, 300, 92, 92, 30), '#FDF3D2', { lift: 0.9, seed: 3 });
      blob(c, 760 + t * 3, 150, 46, '#FBF1DA', 4, { sx: 2.6, lift: 0.7 }); blob(c, 1500 + t * 2, 180, 54, '#FBF1DA', 5, { sx: 2.4, lift: 0.7 });
    });
    layer(c, cam, 0.22, () => {
      const sky = [[-400, 1200], [-400, 520]]; let x = -400, i = 0;
      while (x < 2320) { const w = 70 + rnd(i, 101) * 120, h = 330 + rnd(i, 102) * 150; sky.push([x, h], [x + w, h]); x += w; i++; }
      sky.push([2320, 1200]); piece(c, sky, '#CDB7AD', { lift: 0.8, seed: 6, wob: 1 });
      for (let k = 0; k < 16; k++) piece(c, rect(680 + rnd(k, 103) * 640, 560 + rnd(k, 104) * 160, 12, 16), PAL.ochreLight, { lift: 0, wob: 0.4, alpha: 0.8, seed: k });
      
    });
    layer(c, cam, 0.4, () => {  // houses deeper in the alley, seen through the gap
      piece(c, rect(760, 430, 200, 450), '#AEB89C', { seed: 10 }); win(c, 810, 480, 90, 90, { frame: '#E9E0C8', sill: true }); win(c, 810, 640, 90, 100, { frame: '#E9E0C8', light: 0.7, sill: true });
      piece(c, rect(950, 380, 260, 500), '#DDA47C', { seed: 11 }); win(c, 1020, 420, 110, 80, { frame: '#F3E6C8', shutters: PAL.mossDark }); piece(c, rect(960, 560, 250, 14), PAL.indigoDark, { seed: 12, lift: 0.7 });
      for (let i = 0; i < 9; i++) piece(c, rect(968 + i * 29, 500, 6, 62), PAL.indigoDark, { lift: 0.3, wob: 0.5, seed: 13 + i });
      win(c, 1030, 640, 100, 120, { frame: '#F3E6C8', light: 0.5 });
      
    });
    layer(c, cam, 0.58, () => {
      // house A: Hanoi-yellow wall with green shutters
      piece(c, rect(-400, 40, 930, 800), PAL.yellowWall, { seed: 20, lift: 1.5 });
      blob(c, 60, 640, 120, shade(PAL.yellowWall, 0.16), 21, { sx: 1.8, lift: 0, alpha: 0.5 }); blob(c, 420, 210, 80, shade(PAL.yellowWall, -0.08), 22, { sx: 1.5, lift: 0, alpha: 0.5 });
      piece(c, rect(-400, 318, 930, 22), '#F3E6C8', { seed: 23, lift: 0.8 });
      win(c, 120, 110, 150, 160, { shutters: PAL.mossDark, frame: '#F3E6C8', sill: true });
      door(c, 190, 520, 190, 300, PAL.mossDark, { louvre: true, split: true, frame: '#F3E6C8' });
      win(c, -150, 540, 170, 170, { grille: PAL.mossDark, frame: '#F3E6C8', sill: true, cross: false });
      piece(c, rrect(410, 560, 60, 36, 4), PAL.indigo, { seed: 24, lift: 0.5 }); piece(c, rect(420, 574, 40, 6), '#F3E6C8', { lift: 0, wob: 0 });
      // house B: narrow cream house with a roller door and a balcony
      piece(c, rect(530, 130, 280, 710), '#BCC8BE', { seed: 30, lift: 1.5 });
      win(c, 610, 190, 120, 120, { frame: PAL.terracotta, light: 0.35 });
      piece(c, rect(520, 392, 300, 16), PAL.indigoDark, { seed: 31, lift: 1 }); for (let i = 0; i < 10; i++) piece(c, rect(534 + i * 30, 336, 6, 58), PAL.indigoDark, { lift: 0.4, wob: 0.5, seed: 32 + i });
      blob(c, 580, 330, 30, PAL.moss, 44, { lift: 0.8 }); blob(c, 760, 326, 34, PAL.mossDark, 45, { lift: 0.8 });
      piece(c, rect(566, 520, 208, 320), '#9FA9A8', { seed: 46, lift: 0.4 }); for (let i = 0; i < 11; i++) piece(c, rect(566, 540 + i * 27, 208, 5), '#88928F', { lift: 0, wob: 0.6, seed: 47 + i });
      // house C: terracotta-rose wall
      piece(c, rect(1170, 100, 400, 740), '#CE8468', { seed: 60, lift: 1.5 });
      piece(c, rect(1170, 372, 400, 20), shade('#CE8468', 0.22), { seed: 61, lift: 0.7 });
      win(c, 1230, 170, 130, 150, { grille: '#F3E6C8', frame: '#F3E6C8', sill: true, cross: false });
      piece(c, rrect(1420, 220, 100, 66, 6), '#D9D0BC', { seed: 62, lift: 1.2 }); piece(c, ell(1470, 253, 22, 22, 14), '#B9B0A0', { lift: 0, wob: 0.5 });
      door(c, 1400, 520, 130, 300, PAL.indigo, { frame: '#F3E6C8' });
      win(c, 1215, 540, 130, 160, { frame: '#F3E6C8', sill: true, light: 0.45 });
      // house D: sage wall with a balcony of bougainvillea
      piece(c, rect(1570, 20, 760, 820), '#93A07A', { seed: 70, lift: 1.5 });
      win(c, 1700, 120, 140, 170, { shutters: PAL.ochre, frame: '#F3E6C8' });
      piece(c, rect(1590, 400, 620, 18), '#F3E6C8', { seed: 71, lift: 1.2 }); for (let i = 0; i < 16; i++) piece(c, rect(1604 + i * 38, 330, 7, 72), '#F3E6C8', { lift: 0.4, wob: 0.5, seed: 72 + i });
      for (let i = 0; i < 7; i++) blob(c, 1640 + i * 44 + rnd(i, 111) * 20, 330 + rnd(i, 112) * 60, 30 + rnd(i, 113) * 14, i % 3 === 1 ? PAL.mossDark : (i % 3 ? '#C4607A' : '#D98A8F'), 90 + i, { lift: 0.8 });
      door(c, 1690, 520, 150, 300, PAL.brown, { frame: '#F3E6C8' });
      // washing line across the alley gap
      piece(c, strip(smooth([[810, 250], [990, 282], [1170, 246]], false, 6), 3), '#5A4A50', { lift: 1, wob: 0 });
      const sw = Math.sin(t * 1.1) * 2.2;
      at(c, 880, 266, sw, 1, () => piece(c, [[-26, 0], [26, 0], [34, 22], [20, 28], [20, 74], [-20, 74], [-20, 28], [-34, 22]], PAL.rose, { seed: 100, lift: 1.2 }));
      at(c, 990, 282, -sw, 1, () => piece(c, [[-22, 0], [22, 0], [26, 84], [4, 84], [0, 30], [-4, 84], [-26, 84]], PAL.indigo, { seed: 101, lift: 1.2 }));
      at(c, 1090, 268, sw * 0.8, 1, () => piece(c, rect(-24, 0, 48, 58), '#F6EDDA', { seed: 102, lift: 1.2 }));
      if (o.stall !== false) pr.awning(c, 60, 214, 720, 84, { n: 10 });
    });
    layer(c, cam, 0.78, () => {
      piece(c, rect(-500, 826, 2920, 500), '#CBB69C', { seed: 120, lift: 1.2 });
      piece(c, rect(-500, 826, 2920, 22), '#DDCDB4', { seed: 121, lift: 0 });
      for (let i = 0; i < 16; i++) piece(c, rrect(-420 + i * 178 + rnd(i, 121) * 60, 870 + (i % 3) * 62 + rnd(i, 122) * 20, 120 + rnd(i, 123) * 70, 40, 8), i % 2 ? '#C2AC92' : '#D4C1A8', { lift: 0, alpha: 0.75, seed: 122 + i });
      if (o.stall !== false) {
        piece(c, strip([[84, 296], [78, 900]], 9), '#6B5548', { seed: 140, lift: 0.8 }); piece(c, strip([[760, 296], [766, 900]], 9), '#6B5548', { seed: 141, lift: 0.8 });
        piece(c, strip([[232, 326], [236, 372]], 3), '#6B5548', { lift: 0.3, wob: 0 }); piece(c, strip([[330, 326], [326, 372]], 3), '#6B5548', { lift: 0.3, wob: 0 });
        P.plaque(c, o.sign || 'XÔI NÓNG', 281, 400, { size: 34, color: PAL.indigo, ink: '#F6ECD2', deg: -2, lift: 1.4 });
        if (o.behind) o.behind(c);
        pr.steamer(c, 238, 900, 1, { t: o.noSteam ? 0.5 : t });
        pr.table(c, 520, 905, 1, { w: 330, h: 104 });
        pr.basket(c, 470, 801, 0.95);
        piece(c, rrect(590, 771, 70, 30, 6), PAL.blueLight, { seed: 142 }); piece(c, rrect(600, 753, 50, 22, 5), '#F6EDDA', { seed: 143 });
        const st = o.stools || [330, 730]; pr.stool(c, st[0], 925, 0.95, { color: PAL.blue }); pr.stool(c, st[1], 930, 0.95, { color: PAL.terracotta });
      }
      if (actors) actors(c);
    });
    layer(c, cam, 1, () => {
      pr.plant(c, -10, 1150, 2.1, { color: PAL.mossDark, n: 5, h: 150, pot: PAL.terraDark });
      piece(c, rect(1830, -200, 52, 1500), '#51434A', { seed: 150, lift: 2.4 }); piece(c, rect(1770, 96, 170, 22), '#51434A', { seed: 151, lift: 2 });
      for (let i = 0; i < 4; i++) piece(c, strip(smooth([[1850, 104 + i * 10], [1100, 150 + i * 34 - i * i * 6], [300, 70 + i * 26], [-400, -40 + i * 30]], false, 8), 4), '#51434A', { lift: 1.6, wob: 0 });
    });
  };

  // ---------- set 2: a factory gate at shift change
  // actors(c) is called in the floor layer; the gate opening is x 800-1230, the time clock hangs at x 560. o: gate 0..1 (how far the gate is open), sign
  P.sets.factory = (c, t, cam, actors, o = {}) => {
    layer(c, cam, 0, () => {
      piece(c, rect(-400, -200, 2720, 1500), '#E8E1CC', { lift: 0, seed: 1 });
      piece(c, smooth([[-400, 380], [300, 350], [900, 380], [1500, 340], [2320, 370], [2320, 1300], [-400, 1300]], true, 4), '#EFD3A8', { lift: 0.6, seed: 2 });
      blob(c, 380 + t * 3, 190, 60, '#F8F0DC', 4, { sx: 2.8, lift: 0.7 }); blob(c, 1560 + t * 2, 250, 50, '#F8F0DC', 5, { sx: 2.5, lift: 0.7 });
    });
    layer(c, cam, 0.22, () => {
      piece(c, rect(1330, 150, 70, 600), '#B9A8A0', { seed: 8, lift: 0.8 }); piece(c, rect(1322, 150, 86, 20), PAL.brick, { seed: 9, lift: 0.4 });
      for (let i = 0; i < 4; i++) { const u = ((t * 0.07 + i / 4) % 1); blob(c, 1372 + u * 190 + i * 6, 122 - u * 80, 30 + u * 46, '#F4EDDD', 12 + i, { sx: 1.3, lift: 0.8, alpha: 0.9 * Math.sin(Math.PI * clamp(u * 1.05)) }); }
      const roof = [[-300, 900], [-300, 470]]; for (let i = 0; i < 9; i++) roof.push([-300 + i * 210, 470], [-300 + i * 210 + 150, 380], [-300 + (i + 1) * 210, 380]);
      roof.push([1590, 900]); piece(c, roof, '#A3ADAA', { seed: 10, lift: 1, wob: 1.2 });
      for (let i = 0; i < 9; i++) piece(c, [[-300 + i * 210 + 20, 462], [-300 + i * 210 + 150, 392], [-300 + i * 210 + 150, 462]], '#D9E0D4', { lift: 0, seed: 20 + i, wob: 0.8 });
      piece(c, rect(1650, 330, 130, 110), '#A3ADAA', { seed: 30, lift: 0.8 }); piece(c, strip([[1680, 440], [1670, 800]], 10), '#8E9896', { lift: 0.4 }); piece(c, strip([[1750, 440], [1760, 800]], 10), '#8E9896', { lift: 0.4 });
    });
    layer(c, cam, 0.4, () => {
      piece(c, rect(-400, 500, 1500, 400), '#DCD0B8', { seed: 40, lift: 1.2 }); piece(c, rect(-400, 500, 1500, 26), PAL.moss, { seed: 41, lift: 0.5 });
      for (let i = 0; i < 9; i++) win(c, -330 + i * 160, 570, 100, 70, { frame: '#EFE6D0', glass: '#6C7A8C', light: i % 3 === 1 ? 0.5 : 0 });
      piece(c, rect(1500, 470, 900, 430), '#C9BDA6', { seed: 42, lift: 1.2 }); for (let i = 0; i < 4; i++) win(c, 1560 + i * 190, 540, 120, 80, { frame: '#EFE6D0', glass: '#6C7A8C', light: i === 2 ? 0.5 : 0 });
    });
    layer(c, cam, 0.58, () => {
      const wall = PAL.brick, gate = clamp(o.gate ?? 0.75);
      for (const [x0, x1] of [[-500, 800], [1300, 2420]]) {
        piece(c, rect(x0, 610, x1 - x0, 240), wall, { seed: 50 + x0, lift: 1.6 });
        for (let i = 0; i < 14; i++) piece(c, rect(x0 + 30 + rnd(i, x0) * (x1 - x0 - 120), 640 + rnd(i, x0 + 1) * 170, 64, 22), shade(wall, i % 2 ? -0.1 : 0.1), { lift: 0, alpha: 0.6, seed: 60 + i, wob: 0.8 });
        piece(c, rect(x0, 596, x1 - x0, 24), '#EADFC8', { seed: 80 + x0, lift: 0.8 });
      }
      // sliding gate (indigo bars), partly open
      const gx = 800 + 430 * gate;
      piece(c, rect(gx, 640, 440, 16), PAL.indigo, { seed: 90, lift: 0.8 }); piece(c, rect(gx, 812, 440, 18), PAL.indigo, { seed: 91, lift: 0.8 });
      for (let i = 0; i < 12; i++) piece(c, rect(gx + 8 + i * 38, 640, 9, 190), PAL.indigo, { seed: 92 + i, lift: 0.6, wob: 0.8 });
      // pillars and the beam with the sign
      for (const px of [716, 1230]) { piece(c, rect(px, 330, 86, 520), '#EADFC8', { seed: 110 + px, lift: 1.8 }); piece(c, rect(px - 10, 560, 106, 20), '#D8CBB0', { seed: 111 + px, lift: 0.6 }); }
      piece(c, rrect(690, 236, 652, 100, 10), PAL.indigo, { seed: 115, lift: 2 });
      text(c, o.sign || 'CỔNG NHÀ MÁY', 1016, 306, { size: 54, color: '#F6ECD2', maxW: 560 });
      // guard booth
      piece(c, rect(1350, 560, 190, 290), PAL.sage, { seed: 120, lift: 1.4 }); piece(c, [[1330, 566], [1560, 566], [1540, 528], [1350, 528]], PAL.mossDark, { seed: 121, lift: 1 });
      win(c, 1385, 620, 120, 90, { frame: '#EFE6D0', light: 0.4, sill: true });
      // time clock and card rack under a small canopy
      piece(c, rect(330, 420, 400, 440), '#E6DAC0', { seed: 130, lift: 1.4 });
      piece(c, [[300, 430], [760, 430], [730, 386], [330, 386]], PAL.terraDark, { seed: 131, lift: 1.6 });
      pr.cardRack(c, 440, 590, 1); pr.timeClock(c, 630, 590, 1, { t, time: o.time ?? 14 });
      P.plaque(c, o.shift || 'CA 1 · CA 2', 530, 740, { size: 26, color: PAL.paper, lift: 0.6 });
    });
    layer(c, cam, 0.78, () => {
      piece(c, rect(-500, 836, 2920, 500), '#C3B9A6', { seed: 140, lift: 1.2 });
      for (let i = 0; i < 12; i++) piece(c, rect(-440 + i * 240, 990, 130, 12), PAL.ochreLight, { lift: 0, alpha: 0.7, seed: 141 + i });
      piece(c, rect(-500, 836, 2920, 16), '#D6CCB8', { seed: 160, lift: 0 });
      // parked bicycles and motorbikes along the wall
      const cols = [PAL.moss, PAL.terracotta, PAL.indigo, PAL.ochre, '#8C6E73', PAL.blue];
      for (let i = 0; i < 4; i++) (i % 2 ? pr.bicycle : pr.motorbike)(c, -330 + i * 165, 890 + (i % 2) * 6, 0.95, { color: cols[i % 6], flip: i % 3 === 0 });
      for (let i = 0; i < 4; i++) (i % 2 ? pr.motorbike : pr.bicycle)(c, 1620 + i * 170, 892 + (i % 2) * 6, 0.95, { color: cols[(i + 2) % 6], flip: i % 3 === 1 });
      if (actors) actors(c);
    });
    layer(c, cam, 1, () => {
      piece(c, rect(-40, 200, 70, 1100), '#5E4A3E', { seed: 170, lift: 2.4 });
      for (let i = 0; i < 9; i++) blob(c, -60 + rnd(i, 131) * 380, 20 + rnd(i, 132) * 190, 90 + rnd(i, 133) * 50, i % 2 ? PAL.mossDark : '#5F7044', 171 + i, { lift: 2, sx: 1.3 });
    });
  };

  // ---------- set 3: close-up tabletop seen from above: pension envelope, blue insurance booklet, paper-slip banknotes, tear-off calendar
  // actors(c) is called above the table things (z 0.7) for anything extra. o: day, month, sub (calendar texts), tear, next, label (envelope),
  // notes (0..1: how far the slips have slid out of the envelope), hide {envelope, booklet, notes, calendar, cup: true}
  P.sets.table = (c, t, cam, actors, o = {}) => {
    const hide = o.hide || {};
    layer(c, cam, 0.15, () => {
      piece(c, rect(-400, -300, 2720, 1700), PAL.wood, { lift: 0, seed: 1 });
      for (let i = 0; i < 7; i++) piece(c, rect(-400, -140 + i * 205 + rnd(i, 141) * 20, 2720, 7), PAL.woodDark, { lift: 0, alpha: 0.75, seed: 2 + i });
      for (let i = 0; i < 26; i++) { const x = -300 + rnd(i, 142) * 2500, y = -100 + rnd(i, 143) * 1300; piece(c, strip(smooth([[x, y], [x + 90, y + 6 * (rnd(i, 144) - 0.5) * 4], [x + 200, y]], false, 4), 5, true), i % 2 ? shade(PAL.wood, 0.14) : PAL.woodDark, { lift: 0, wob: 0, alpha: 0.5 }); }
    });
    layer(c, cam, 0.4, () => at(c, 960, 560, -2, 1, () => {
      piece(c, rrect(-820, -400, 1640, 800, 18), '#7D8A5B', { seed: 10, lift: 1.4 });
      piece(c, rrect(-780, -360, 1560, 720, 10), '#8B9868', { seed: 11, lift: 0 });
      for (let i = 0; i < 12; i++) piece(c, rect(-780, -330 + i * 60, 1560, 5), '#7D8A5B', { lift: 0, wob: 0.8, alpha: 0.6, seed: 12 + i });
    }));
    layer(c, cam, 0.62, () => {
      if (!hide.notes) pr.notes(c, lerp(640, 800, clamp(o.notes ?? 1)), lerp(600, 760, clamp(o.notes ?? 1)), 2.3, { n: 5, fan: 0.9, deg: 8 });
      if (!hide.envelope) pr.envelope(c, 600, 480, 4.1, { deg: -7, label: o.label || 'LƯƠNG HƯU', lift: 1.5 });
      if (!hide.booklet) pr.booklet(c, 1260, 610, 3.3, { deg: 8, lift: 1.5 });
    });
    layer(c, cam, 0.7, () => { if (actors) actors(c); });
    layer(c, cam, 0.88, () => {
      if (!hide.calendar) pr.calendar(c, 1640, 110, 1.75, { deg: 4, top: o.month || 'THÁNG 7', big: o.day || '15', sub: o.sub || 'Thứ Ba', tear: o.tear, next: o.next, subNext: o.subNext, lift: 2 });
      if (!hide.cup) pr.teacup(c, 300, 890, 1.5);
    });
  };

  // ================= paper mode additions: more props, three interior sets =================
  // wooden chair, side view, anchored bottom centre; seat top 140 above the floor (P.POSE.sit). o: color, flip (back on the right)
  pr.chair = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    if (o.flip) c.scale(-1, 1);
    const col = o.color || PAL.woodDark, d = shade(col, -0.2);
    piece(c, rect(-56, -318, 14, 318), d, { seed: 500 });
    piece(c, rect(40, -130, 13, 130), d, { seed: 502 });
    piece(c, rect(-44, -66, 86, 9), d, { seed: 503, lift: 0.4 });
    piece(c, rrect(-60, -322, 22, 150, 7), col, { seed: 501, lift: 0.6 });
    piece(c, rrect(-62, -142, 122, 20, 6), col, { seed: 504 });
  });
  // row of linked waiting seats seen from the front, anchored bottom centre; seat top 140. o: n (seats), color
  pr.bench = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const n = o.n ?? 3, col = o.color || PAL.blue, w = 128, L = n * w, m = '#8C9494';
    piece(c, rect(-L / 2 + 16, -150, 10, 150), m, { seed: 510 }); piece(c, rect(L / 2 - 26, -150, 10, 150), m, { seed: 511 });
    piece(c, rect(-L / 2 + 2, -12, 40, 12), m, { seed: 512, lift: 0.5 }); piece(c, rect(L / 2 - 42, -12, 40, 12), m, { seed: 513, lift: 0.5 });
    piece(c, rect(-L / 2 + 6, -124, L - 12, 10), m, { seed: 514, lift: 0.5 });
    for (let i = 0; i < n; i++) { const cx = -L / 2 + w * (i + 0.5);
      piece(c, rrect(cx - w / 2 + 8, -304, w - 16, 132, 16), col, { seed: 520 + i });
      piece(c, rrect(cx - w / 2 + 26, -282, w - 52, 12, 6), shade(col, -0.16), { lift: 0, seed: 530 + i, wob: 0.6 });
      piece(c, rrect(cx - w / 2 + 5, -142, w - 10, 26, 10), shade(col, 0.12), { seed: 540 + i }); }
  });
  // tea tray seen from the side (pot and two cups), anchored bottom centre, about 240 x 100
  pr.teaset = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const col = o.color || '#EDE3CC', d = o.band || PAL.indigo;
    piece(c, rrect(-124, -10, 248, 12, 5), PAL.terraDark, { seed: 550 });
    piece(c, strip(smooth([[-56, -52], [-84, -62], [-92, -82]], false, 4), 11), col, { seed: 551, lift: 0.6 });
    piece(c, strip(smooth([[16, -72], [44, -68], [44, -40], [18, -30]], false, 4), 8), col, { seed: 552, lift: 0.6 });
    piece(c, smooth([[-48, -10], [-62, -40], [-48, -72], [-20, -82], [10, -72], [24, -40], [12, -10]], true, 5), col, { seed: 553 });
    piece(c, rect(-56, -50, 76, 7), d, { lift: 0, wob: 0.6, seed: 554 });
    piece(c, ell(-20, -84, 22, 7, 12), shade(col, -0.1), { seed: 555, lift: 0.5 }); piece(c, ell(-20, -93, 6, 6, 8), d, { seed: 556, lift: 0.4 });
    for (const cx of [64, 102]) { piece(c, [[cx - 15, -38], [cx + 15, -38], [cx + 11, -10], [cx - 11, -10]], col, { seed: 557 + cx }); piece(c, rect(cx - 14, -32, 28, 5), d, { lift: 0, wob: 0.5 }); }
  });
  // a sheet of paper / a form, centred, 120 x 160. o: deg, title (printed when drawn large), color, band
  pr.paper = (c, x, y, s, o = {}) => at(c, x, y, o.deg || 0, s, () => {
    piece(c, rrect(-60, -80, 120, 160, 3), o.color || PAL.paper, { lift: o.lift ?? 1, seed: 560 });
    piece(c, rect(-60, -80, 120, 28), o.band || PAL.indigo, { lift: 0, seed: 561, wob: 0.6 });
    if (o.title && s >= 1.6) text(c, o.title, 0, -60, { size: 15, color: '#F6ECD2', maxW: 106 });
    for (let i = 0; i < 5; i++) piece(c, rect(-44, -36 + i * 21, [88, 70, 88, 52, 80][i], 5), PAL.greyWarm, { lift: 0, wob: 0.5, seed: 562 + i });
    piece(c, ell(34, 60, 11, 11, 12), PAL.terracotta, { lift: 0, alpha: 0.7, wob: 0.5 });
  });
  // queue ticket, centred, 90 x 124. o: deg, n (the number)
  pr.ticket = (c, x, y, s, o = {}) => at(c, x, y, o.deg || 0, s, () => {
    piece(c, rrect(-45, -62, 90, 124, 4), PAL.paper, { lift: o.lift ?? 1, seed: 570 });
    piece(c, rect(-45, -62, 90, 26), PAL.ochre, { lift: 0, seed: 571, wob: 0.6 });
    if (s >= 1.6) text(c, 'SỐ', 0, -43, { size: 16, color: PAL.ink });
    text(c, String(o.n ?? '045'), 0, 24, { size: 46, font: 'serif', weight: 800, color: PAL.indigo, maxW: 78 });
    piece(c, rect(-28, 42, 56, 4), PAL.greyWarm, { lift: 0, wob: 0 });
  });
  const tiles = (c, col, seed) => { for (let r = 0; r < 3; r++) for (let i = 0; i < 13; i++) if ((i + r) % 2) piece(c, rect(-470 + i * 230 + r * 36, 858 + r * 74, 230, 66), col, { lift: 0, alpha: 0.55, seed: seed + r * 13 + i, wob: 1 }); };
  const clock = (c, x, y, r, t, col) => at(c, x, y, 0, 1, () => {
    piece(c, ell(0, 0, r + 8, r + 8, 26), col, { seed: 580, lift: 1 }); piece(c, ell(0, 0, r, r, 26), '#F6ECD2', { seed: 581, lift: 0.3 });
    for (let i = 0; i < 12; i++) at(c, 0, 0, i * 30, 1, () => piece(c, rect(-1.6, -r + 4, 3.2, i % 3 ? 5 : 10), PAL.indigoDark, { lift: 0, wob: 0 }));
    const tm = 9.4 + (t || 0) / 240;
    at(c, 0, 0, (tm % 12) * 30, 1, () => piece(c, rrect(-3.5, -r * 0.55, 7, r * 0.66, 3), PAL.indigoDark, { lift: 0.3, wob: 0 }));
    at(c, 0, 0, (tm % 1) * 360, 1, () => piece(c, rrect(-2.5, -r * 0.82, 5, r * 0.96, 2), PAL.terracotta, { lift: 0.4, wob: 0 }));
  });
  const frameWin = (c, x, y, w, h, trim) => { piece(c, rect(x - 12, y - 12, w + 24, h + 24), trim, { holes: [rect(x, y, w, h)], lift: 0.8, seed: x + y });
    piece(c, rect(x + w / 2 - 4, y, 8, h), trim, { lift: 0.4, wob: 0.5, seed: x + 3 }); piece(c, rect(x, y + h * 0.42, w, 8), trim, { lift: 0.4, wob: 0.5, seed: x + 4 });
    piece(c, rect(x - 24, y + h + 12, w + 48, 14), shade(trim, -0.1), { lift: 0.8, seed: x + 5 }); };
  const outside = (c, cam, t, sky, x0, x1) => {
    layer(c, cam, 0, () => { piece(c, rect(-400, -200, 2720, 1500), sky, { lift: 0, seed: 1 }); piece(c, ell((x0 + x1) / 2 + 40, 300, 96, 96, 30), '#FCF1D0', { lift: 0.8, seed: 2 });
      blob(c, x0 + 60 + t * 2, 230, 44, '#FBF1DA', 4, { sx: 2.4, lift: 0.7 }); });
    layer(c, cam, 0.22, () => { for (let i = 0; i < 9; i++) blob(c, x0 - 120 + (x1 - x0 + 240) * i / 8 + rnd(i, 601) * 30, 440 + rnd(i, 602) * 50, 74 + rnd(i, 603) * 30, i % 2 ? PAL.moss : PAL.mossDark, 610 + i, { lift: 0.8, sx: 1.2 }); });
  };

  // ---------- set 4: a social-insurance office: waiting benches and the queue display on the left, a glazed counter with two windows on the right
  // actors(c) is called in the floor layer; o.behind(c) draws the clerks behind the glass (feet y about 852, scale 0.9, x 1110 or 1630).
  // o: sign, queue (the number shown), queueTop
  P.sets.office = (c, t, cam, actors, o = {}) => {
    const wallC = '#EBDDBE', dado = '#A9B596', trim = '#F4EAD2', cnt = '#8C6A4C', X0 = 780, X1 = 1820, top = 606, G0 = 306;
    outside(c, cam, t, '#F3D8AE', -270, 360);
    layer(c, cam, 0.58, () => {
      piece(c, rect(-500, -260, 2920, 1120), wallC, { holes: [rect(-270, 210, 250, 270), rect(110, 210, 250, 270)], lift: 1.5, seed: 20 });
      piece(c, rect(-500, 640, 2920, 220), dado, { seed: 21, lift: 0.5 }); piece(c, rect(-500, 628, 2920, 16), trim, { seed: 22, lift: 0.6 });
      frameWin(c, -270, 210, 250, 270, trim); frameWin(c, 110, 210, 250, 270, trim);
      // queue display, clock, notice
      piece(c, rrect(430, 206, 284, 150, 10), PAL.indigoDark, { seed: 30, lift: 1.4 }); piece(c, rrect(442, 218, 260, 126, 6), '#2B3250', { seed: 31, lift: 0 });
      text(c, o.queueTop || 'MỜI SỐ', 572, 258, { size: 30, color: PAL.ochreLight }); text(c, o.queue || '045', 572, 330, { size: 72, font: 'serif', weight: 800, color: PAL.ochre });
      clock(c, 520, 458, 44, t, PAL.indigo);
      piece(c, rrect(596, 400, 120, 150, 4), PAL.paper, { seed: 33, lift: 0.8 }); piece(c, rect(596, 400, 120, 26), PAL.terracotta, { seed: 34, lift: 0, wob: 0.6 });
      for (let i = 0; i < 4; i++) piece(c, rect(610, 442 + i * 22, [92, 70, 92, 56][i], 6), PAL.greyWarm, { lift: 0, wob: 0.5, seed: 35 + i });
      // the counter: room behind the glass, clerks, glass with two openings, posts, header, desk
      piece(c, rect(X0, G0, X1 - X0, top - G0), '#D8CBAE', { lift: 0, seed: 40 });
      for (let i = 0; i < 16; i++) piece(c, rect(X0 + 36 + i * 62, 330 + (i % 3) * 5, 42, 80 - (i % 3) * 5), [PAL.blue, PAL.terracotta, PAL.moss, PAL.ochre, PAL.mauve][i % 5], { lift: 0.3, seed: 41 + i, alpha: 0.8 });
      piece(c, rect(X0, 410, X1 - X0, 12), cnt, { lift: 0.5, seed: 60 });
      if (o.behind) o.behind(c);
      piece(c, rect(X0, G0, X1 - X0, top - G0), '#DCEBE6', { lift: 0, alpha: 0.2, seed: 61, wob: 0, holes: [rrect(960, 446, 160, 160, 40), rrect(1480, 446, 160, 160, 40)] });
      for (const x of [X0 - 8, 1292, X1 - 8]) piece(c, rect(x, G0 - 14, 16, top - G0 + 14), trim, { lift: 0.8, seed: 62 + x });
      piece(c, rect(X0 - 14, G0 - 20, X1 - X0 + 28, 18), trim, { lift: 0.8, seed: 66 });
      piece(c, rrect(X0 + 150, 196, X1 - X0 - 300, 84, 10), PAL.indigo, { seed: 67, lift: 1.8 });
      text(c, o.sign || 'BẢO HIỂM XÃ HỘI', (X0 + X1) / 2, 256, { size: 50, color: '#F6ECD2', maxW: X1 - X0 - 380 });
      piece(c, rect(X0 - 20, top, X1 - X0 + 40, 250), cnt, { seed: 70, lift: 1.4 });
      for (const cx of [1040, 1560]) piece(c, rrect(cx - 220, top + 44, 440, 170, 8), shade(cnt, 0.12), { lift: 0, seed: 71 + cx });
      piece(c, rrect(X0 - 34, top - 12, X1 - X0 + 68, 26, 6), shade(cnt, 0.28), { seed: 75, lift: 1 });
      P.plaque(c, 'QUẦY 1', 1110, 700, { size: 30, color: PAL.paper, lift: 0.8, seed: 76 }); P.plaque(c, 'QUẦY 2', 1630, 700, { size: 30, color: PAL.paper, lift: 0.8, seed: 77 });
    });
    layer(c, cam, 0.78, () => {
      piece(c, rect(-500, 826, 2920, 500), '#CDBFA6', { seed: 120, lift: 1.2 }); piece(c, rect(-500, 826, 2920, 18), '#DDD0B8', { seed: 121, lift: 0 });
      tiles(c, '#C0B196', 122);
      pr.bench(c, 310, 925, 0.95, { n: 3, color: PAL.blue });
      at(c, 590, 925, 0, 1, () => { piece(c, rrect(-48, -250, 96, 250, 8), PAL.terracotta, { seed: 130 }); piece(c, rrect(-36, -232, 72, 64, 5), '#F6ECD2', { lift: 0.3, seed: 131 });
        text(c, 'SỐ', 0, -188, { size: 32, color: PAL.indigo }); piece(c, rect(-28, -142, 56, 8), PAL.terraDark, { lift: 0, wob: 0 }); piece(c, rrect(-18, -140, 36, 34, 2), PAL.paper, { lift: 0.5, seed: 132 }); });
      pr.plant(c, 1900, 925, 1.25, { color: PAL.moss, n: 7 });
      if (actors) actors(c);
    });
    layer(c, cam, 1, () => pr.plant(c, -20, 1160, 2.1, { color: PAL.mossDark, n: 5, h: 150, pot: PAL.indigo }));
  };

  // ---------- set 5: a living room: window, wall calendar, a table with a tea set between two chairs (x 545 and 1055), the ancestor altar on a cabinet
  // o: day, month, sub (a numbered wall calendar; without `day` the calendar shows no number)
  P.sets.home = (c, t, cam, actors, o = {}) => {
    const wallC = '#EACF98', low = '#D3B079', trim = '#F4E6C4', wood = '#8A5F41', ax = 1600;
    outside(c, cam, t, '#F6DFB6', 90, 390);
    layer(c, cam, 0.58, () => {
      piece(c, rect(-500, -260, 2920, 1120), wallC, { holes: [rect(90, 220, 300, 290)], lift: 1.5, seed: 20 });
      blob(c, 900, 330, 110, shade(wallC, 0.14), 21, { sx: 1.9, lift: 0, alpha: 0.5 }); blob(c, 1250, 560, 90, shade(wallC, -0.07), 22, { sx: 1.6, lift: 0, alpha: 0.5 });
      piece(c, rect(-500, 650, 2920, 210), low, { seed: 23, lift: 0.5 }); piece(c, rect(-500, 638, 2920, 16), trim, { seed: 24, lift: 0.6 });
      frameWin(c, 90, 220, 300, 290, trim);
      for (const sx of [90 - 12 - 120, 390 + 12]) { piece(c, rect(sx, 210, 120, 310), PAL.mossDark, { lift: 0.9, seed: sx + 26 });
        for (let i = 0; i < 12; i++) piece(c, rect(sx + 8, 222 + i * 24, 104, 6), shade(PAL.mossDark, -0.18), { lift: 0, wob: 0.5, seed: sx + i }); }
      door(c, -360, 440, 190, 400, wood, { frame: trim });
      // wall calendar and clock
      piece(c, ell(680, 222, 6, 6, 8), '#6B5548', { lift: 0.3, wob: 0 });
      if (o.day) pr.calendar(c, 680, 228, 0.8, { top: o.month || 'THÁNG 7', big: o.day, sub: o.sub, lift: 1 }); else P.calBlock(c, 680, 228, 0.8, 0, { top: 'LỊCH', lift: 1 });
      clock(c, 1030, 290, 46, t, wood);
      // altar on a cabinet: photographs, incense bowl, lamps, fruit, flowers
      for (const fx of [ax - 82, ax + 82]) { piece(c, rrect(fx - 54, 196, 108, 136, 4), shade(wood, -0.15), { seed: fx, lift: 1 }); piece(c, rect(fx - 42, 208, 84, 112), '#E9DCC0', { seed: fx + 1, lift: 0 });
        piece(c, smooth([[fx - 36, 320], [fx - 28, 288], [fx, 278], [fx + 28, 288], [fx + 36, 320]], true, 4), '#8E8A92', { lift: 0, seed: fx + 2, wob: 0.6 }); piece(c, ell(fx, 256, 19, 23, 14), '#B9A7A6', { lift: 0, seed: fx + 3, wob: 0.5 }); }
      piece(c, rect(ax - 190, 482, 380, 370), wood, { seed: 40, lift: 1.4 });
      for (const dx of [-172, 8]) { piece(c, rrect(ax + dx, 524, 164, 290, 6), shade(wood, 0.14), { lift: 0, seed: 41 + dx }); piece(c, ell(ax + (dx < 0 ? -22 : 22), 670, 6, 6, 8), PAL.ochre, { lift: 0.3, wob: 0 }); }
      piece(c, rrect(ax - 208, 466, 416, 22, 5), shade(wood, -0.22), { seed: 44, lift: 1 });
      piece(c, rect(ax - 150, 488, 300, 26), PAL.terracotta, { seed: 45, lift: 0.4 });
      for (let i = 0; i < 3; i++) { piece(c, strip([[ax - 8 + i * 8, 432], [ax - 14 + i * 14, 352]], 3), '#8A5F41', { lift: 0.3, wob: 0 }); piece(c, ell(ax - 14 + i * 14, 350, 3.4, 3.4, 8), PAL.terracotta, { lift: 0, wob: 0 }); }
      piece(c, smooth([[ax - 40, 424], [ax + 40, 424], [ax + 30, 466], [ax - 30, 466]], true, 3), PAL.ochre, { seed: 46 }); piece(c, rect(ax - 36, 436, 72, 6), PAL.terraDark, { lift: 0, wob: 0.5 });
      for (const sx of [-150, 150]) { piece(c, rrect(ax + sx - 11, 404, 22, 62, 5), PAL.terracotta, { seed: 47 + sx });
        piece(c, smooth([[ax + sx, 376], [ax + sx + 8, 394], [ax + sx, 404], [ax + sx - 8, 394]], true, 4), PAL.ochreLight, { lift: 0.4, seed: 48 + sx, wob: 0.4, alpha: 0.85 + 0.15 * Math.sin(t * 5 + sx) }); }
      piece(c, rrect(ax - 122, 454, 74, 12, 5), '#EDE3CC', { seed: 50 }); for (let i = 0; i < 3; i++) blob(c, ax - 102 + i * 17 + (i === 1 ? 0 : 0), i === 1 ? 428 : 444, 13, i === 1 ? PAL.ochre : '#D98A3D', 51 + i, { lift: 0.5 });
      piece(c, smooth([[ax + 70, 466], [ax + 62, 440], [ax + 74, 416], [ax + 96, 416], [ax + 108, 440], [ax + 100, 466]], true, 4), PAL.blue, { seed: 55 });
      for (let i = 0; i < 4; i++) { piece(c, strip([[ax + 85, 418], [ax + 62 + i * 15, 372 - (i % 2) * 14]], 3), PAL.mossDark, { lift: 0.2, wob: 0 }); blob(c, ax + 62 + i * 15, 366 - (i % 2) * 14, 11, i % 2 ? PAL.ochre : '#D98A8F', 56 + i, { lift: 0.5 }); }
    });
    layer(c, cam, 0.78, () => {
      piece(c, rect(-500, 826, 2920, 500), '#C9A683', { seed: 120, lift: 1.2 }); piece(c, rect(-500, 826, 2920, 18), '#D9BC9C', { seed: 121, lift: 0 });
      tiles(c, '#BC9571', 122);
      pr.chair(c, 545, 925, 0.95, {}); pr.chair(c, 1055, 925, 0.95, { flip: true });
      pr.table(c, 800, 925, 1, { w: 300, h: 196 }); pr.teaset(c, 800, 925 - 196, 0.95);
      if (actors) actors(c);
    });
    layer(c, cam, 1, () => pr.plant(c, 1940, 1160, 2.1, { color: PAL.mossDark, n: 5, h: 150, pot: PAL.ochre }));
  };

  // ---------- set 6: a hospital corridor: window, two consulting-room doors, a hanging sign, waiting seats (x 1068 / 1190 / 1312), a drip stand
  // o: sign, rooms [a, b]
  P.sets.hospital = (c, t, cam, actors, o = {}) => {
    const wallC = '#E6ECDD', low = '#A9C4BA', trim = '#F4EFE0', teal = '#4F7F7A', rooms = o.rooms || ['PHÒNG KHÁM 1', 'PHÒNG KHÁM 2'];
    outside(c, cam, t, '#F1DFBC', 60, 360);
    layer(c, cam, 0.58, () => {
      piece(c, rect(-500, -260, 2920, 1120), wallC, { holes: [rect(60, 220, 300, 270)], lift: 1.5, seed: 20 });
      piece(c, rect(-500, 650, 2920, 210), low, { seed: 21, lift: 0.5 }); piece(c, rect(-500, 636, 2920, 16), PAL.wood, { seed: 22, lift: 0.9 });
      frameWin(c, 60, 220, 300, 270, trim);
      for (let i = 0; i < 5; i++) piece(c, rect(60, 232 + i * 30, 300, 9), trim, { lift: 0.3, wob: 0.5, alpha: 0.85, seed: 23 + i });
      [[560, rooms[0]], [1500, rooms[1]]].forEach(([dx, lab], i) => { door(c, dx, 440, 190, 410, '#EFE3C8', { frame: '#C4D4CB' });
        piece(c, rrect(dx + 60, 478, 70, 104, 6), '#6C7A8C', { lift: 0, seed: 30 + i }); piece(c, rrect(dx + 66, 484, 58, 92, 4), PAL.ochreLight, { lift: 0, alpha: 0.35, seed: 32 + i });
        P.plaque(c, lab, dx + 95, 384, { size: 28, color: teal, ink: '#F6ECD2', lift: 0.8, seed: 34 + i }); });
      piece(c, rrect(830, 200, 590, 84, 10), teal, { seed: 40, lift: 1.8 }); piece(c, rrect(848, 214, 56, 56, 8), trim, { seed: 41, lift: 0.3 });
      piece(c, rect(868, 222, 16, 40), teal, { lift: 0, wob: 0.4 }); piece(c, rect(856, 234, 40, 16), teal, { lift: 0, wob: 0.4 });
      text(c, o.sign || 'KHU KHÁM BỆNH', 1158, 260, { size: 48, color: '#F6ECD2', maxW: 480 });
      clock(c, 900, 420, 44, t, teal);
      piece(c, rrect(1050, 360, 300, 200, 6), '#C9A46E', { seed: 44, lift: 1 });
      for (let i = 0; i < 4; i++) { const px = 1068 + (i % 2) * 140 + (i > 1 ? 6 : 0), py = 376 + (i > 1 ? 92 : 0); piece(c, rect(px, py, 122, 78), i === 1 ? '#E7C9B8' : PAL.paper, { lift: 0.4, seed: 45 + i });
        piece(c, rect(px + 12, py + 14, 80, 6), i % 2 ? teal : PAL.terracotta, { lift: 0, wob: 0.4 }); piece(c, rect(px + 12, py + 34, 96, 5), PAL.greyWarm, { lift: 0, wob: 0.4 }); piece(c, rect(px + 12, py + 50, 64, 5), PAL.greyWarm, { lift: 0, wob: 0.4 }); }
    });
    layer(c, cam, 0.78, () => {
      piece(c, rect(-500, 826, 2920, 500), '#D6D8CA', { seed: 120, lift: 1.2 }); piece(c, rect(-500, 826, 2920, 18), '#E4E6DA', { seed: 121, lift: 0 });
      tiles(c, '#C8CCBE', 122); piece(c, rect(-500, 1000, 2920, 14), teal, { lift: 0, alpha: 0.7, seed: 170, wob: 1 });
      pr.bench(c, 1190, 925, 0.95, { n: 3, color: '#6FA39B' });
      pr.plant(c, 250, 925, 1.15, { color: PAL.moss, n: 7, pot: '#EDE3CC' });
      at(c, 1800, 925, 0, 1, () => { piece(c, strip([[0, 0], [0, -430]], 8), '#9AA7A8', { seed: 180, lift: 0.8 }); piece(c, strip([[-44, -4], [44, -4]], 9), '#7F8C8D', { seed: 181, lift: 0.6 });
        piece(c, strip([[-30, -428], [30, -428]], 6), '#9AA7A8', { seed: 182, lift: 0.6 }); piece(c, rrect(8, -420, 40, 74, 8), PAL.paper, { seed: 183, lift: 0.8 }); piece(c, rrect(13, -386, 30, 36, 5), PAL.blueLight, { lift: 0, seed: 184 });
        piece(c, strip(smooth([[28, -346], [34, -280], [10, -220]], false, 4), 3), '#B9C6C4', { lift: 0.2, wob: 0 }); });
      if (actors) actors(c);
    });
    layer(c, cam, 1, () => pr.plant(c, 1950, 1160, 2.1, { color: PAL.mossDark, n: 5, h: 150, pot: teal }));
  };
  // ================= paper mode, second round: phone, repair corner, trees, two outdoor sets =================
  // "ringing": paper arcs on both sides of (x, y). o: t (seconds: the arcs travel outward; none = the still), r (first radius), n, color
  pr.ring = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const n = o.n ?? 3, r0 = o.r ?? 46, col = o.color || PAL.ochre, still = o.t == null, ph = still ? 0.55 : ((o.t * 1.5) % 1 + 1) % 1;
    for (let i = 0; i < n; i++) { const u = (i + ph) / n, r = r0 + u * 24 * n, a = still ? 1 : clamp(Math.sin(Math.PI * clamp(u * 1.05)) * 1.6);
      for (const sd of [-1, 1]) { const pts = []; for (let k = 0; k <= 8; k++) { const ang = (-36 + 72 * k / 8) * DEG; pts.push([sd * Math.cos(ang) * r, Math.sin(ang) * r]); }
        piece(c, strip(pts, (0.1 + 0.03 * i) * r0 + 5, true), col, { lift: 0.6, wob: 0, alpha: a, seed: 1300 + i }); } }
  });
  // simple mobile phone, centred, 58 x 112 (no brand, no artwork). o: deg, color, screen, ring (true: ringing arcs and a lit screen), t, lift
  pr.phone = (c, x, y, s, o = {}) => at(c, x, y, (o.deg || 0) + (o.ring && o.t != null ? Math.sin(o.t * 30) * 3 : 0), s, () => {
    const col = o.color || '#3B3F58';
    if (o.ring) pr.ring(c, 0, 0, 1, { t: o.t, r: 46 });
    piece(c, rrect(-29, -56, 58, 112, 10), col, { lift: o.lift ?? 1, seed: 1310 });
    piece(c, rrect(-23, -44, 46, 80, 4), o.screen || (o.ring ? '#F6E2A4' : '#B9CDD2'), { lift: 0, seed: 1311, wob: 0.5 });
    piece(c, rect(-9, -51, 18, 3), shade(col, 0.3), { lift: 0, wob: 0 }); piece(c, ell(0, 46, 4.5, 4.5, 8), shade(col, 0.3), { lift: 0, wob: 0 });
  });
  // a hand that taps with the index finger, seen from above; (x, y) = the fingertip. o: skin, sleeve
  pr.finger = (c, x, y, deg, s = 1, o = {}) => {
    const sk = o.skin || '#E2AE86', sl = o.sleeve || '#A6563C', k0 = P.SH.k; P.SH.k = k0 * 1.5;
    at(c, x, y, deg, s, () => {
      piece(c, move(P.capsule(900, 104, 150), 18, 190), sl, { seed: 1331, lift: 1.6 });
      piece(c, move(P.turn(P.capsule(58, 27, 24), 118), -24, 168), sk, { seed: 1332, lift: 0.9, wob: 0.8 });
      piece(c, move(P.capsule(104, 25, 29), 0, 12), sk, { seed: 1333, lift: 1, wob: 0.8 });
      piece(c, smooth([[-18, 100], [56, 92], [68, 130], [62, 190], [-26, 194], [-32, 140]], true, 5), sk, { seed: 1334, lift: 1 });
      for (let i = 0; i < 3; i++) piece(c, rrect(17 + i * 16, 84 + i * 7, 18, 34, 9), shade(sk, -0.07), { lift: 0.5, seed: 1335 + i, wob: 0.5 });
      piece(c, rrect(-38, 178, 112, 36, 12), shade(sl, -0.16), { seed: 1339, lift: 0.7 });
    });
    P.SH.k = k0;
  };
  const wrapText = (c, str, size, maxW, wt = 600) => { const out = []; let cur = '';
    for (const w of String(str).split(/\s+/)) { const nx = cur ? cur + ' ' + w : w; if (cur && P.textW(c, nx, size, wt) > maxW) { out.push(cur); cur = w; } else cur = nx; }
    if (cur) out.push(cur); return out; };
  const fitLines = (c, str, size, maxW, maxN) => { let ln = wrapText(c, str, size, maxW); while (ln.length > maxN && size > 20) { size *= 0.92; ln = wrapText(c, str, size, maxW); } return { ln, size }; };
  // a large phone lying on the table with its screen readable, centred, 300 x 540. o: mode ('' = screen off | 'ring' | 'sms' | 'call' | 'link' | 'loading'),
  // lines [a, b] (sms: message, sender; call: caller, small line; link: message, link text), finger (false = no tapping hand), accent, t, deg, lift
  pr.phoneScreen = (c, x, y, s, o = {}) => at(c, x, y, o.deg || 0, s, () => {
    const mode = o.mode || '', col = o.color || '#3B3F58', a = o.lines || [], scr = '#F4ECD8', acc = o.accent || PAL.indigo, ink = PAL.ink;
    if (mode === 'call' || mode === 'ring') pr.ring(c, 0, -10, 1, { t: o.t, r: 190, n: 3 });
    piece(c, rrect(-150, -270, 300, 540, 36), col, { lift: o.lift ?? 1.6, seed: 1320 });
    piece(c, rrect(-132, -232, 264, 440, 14), mode === 'ring' ? '#F6E2A4' : mode && mode !== 'loading' ? scr : '#5A617C', { lift: 0, seed: 1321, wob: 0.8 });
    piece(c, rrect(-30, -256, 60, 9, 4), shade(col, 0.3), { lift: 0, wob: 0 }); piece(c, ell(0, 239, 16, 16, 14), shade(col, 0.28), { lift: 0, wob: 0.4 });
    const header = label => { piece(c, rect(-132, -232, 264, 76), acc, { lift: 0, seed: 1322, wob: 0.8 });
      piece(c, ell(-96, -194, 23, 23, 16), '#F6ECD2', { lift: 0.2, wob: 0.5, seed: 1323 }); piece(c, ell(-96, -201, 8, 8, 10), acc, { lift: 0, wob: 0 });
      piece(c, smooth([[-110, -180], [-104, -190], [-88, -190], [-82, -180]], true, 3), acc, { lift: 0, wob: 0 });
      text(c, label, -62, -182, { size: 32, align: 'left', color: '#F6ECD2', maxW: 176 }); };
    const bubble = (str, top, maxN) => { const f = fitLines(c, str, 38, 204, maxN), lh = f.size * 1.24, bh = f.ln.length * lh + 34;
      piece(c, rrect(-120, top, 240, bh, 18), PAL.paper, { lift: 0.8, seed: 1324 }); piece(c, [[-120, top + 26], [-134, top + 8], [-112, top + 12]], PAL.paper, { lift: 0, wob: 0 });
      f.ln.forEach((l, i) => text(c, l, -102, top + 17 + lh * (i + 0.76), { size: f.size, align: 'left', color: ink })); return top + bh; };
    if (!mode) piece(c, [[-132, -150], [-20, -232], [60, -232], [-132, -90]], '#F6ECD2', { lift: 0, wob: 0, alpha: 0.12 });
    if (mode === 'loading') {
      const angle = (o.t ?? 0) * 2;
      const arc = Array.from({ length: 17 }, (_, i) => {
        const a = angle + i * Math.PI / 11;
        return [44 * Math.cos(a), -12 + 44 * Math.sin(a)];
      });
      piece(c, strip(arc, 12), '#F6ECD2', { lift: 0.2, wobble: 0, seed: 1342 });
    }
    if (mode === 'ring') { piece(c, ell(0, -20, 74, 74, 26), acc, { lift: 0.6, seed: 1325 }); piece(c, strip(smooth([[-34, -2], [-26, -36], [0, -48], [26, -36], [34, -2]], false, 5), 17), '#F6ECD2', { lift: 0.3, seed: 1326, wob: 0.5 }); }
    if (mode === 'sms') { header(a[1] || 'Tin nhắn'); const yb = bubble(a[0] || '', -136, 6);
      if (yb < 150) { piece(c, rect(-112, yb + 20, 70, 6), PAL.greyWarm, { lift: 0, wob: 0.5 }); } }
    if (mode === 'call') {
      text(c, 'Cuộc gọi đến', 0, -184, { size: 27, weight: 400, color: ink });
      piece(c, ell(0, -92, 66, 66, 26), PAL.mauve, { lift: 0.6, seed: 1327 }); text(c, '?', 0, -60, { size: 104, font: 'serif', weight: 800, color: '#F6ECD2', cut: true });
      text(c, a[0] || 'Số lạ', 0, 38, { size: 54, font: 'serif', weight: 800, color: ink, maxW: 236 });
      if (a[1]) text(c, a[1], 0, 78, { size: 28, weight: 400, color: ink, maxW: 236 });
      for (const sd of [-1, 1]) { piece(c, ell(sd * 66, 150, 40, 40, 20), sd < 0 ? PAL.terracotta : PAL.moss, { lift: 0.9, seed: 1328 + sd });
        at(c, sd * 66, 152, sd < 0 ? 0 : -40, 1, () => piece(c, strip(smooth([[-17, 6], [-9, -7], [9, -7], [17, 6]], false, 4), 9.5), '#F6ECD2', { lift: 0, wob: 0 })); }
    }
    if (mode === 'link') { header(a[2] || 'Tin nhắn'); const yb = bubble(a[0] || '', -136, 3) + 18;
      piece(c, rrect(-120, yb, 240, 70, 14), PAL.blue, { lift: 1, seed: 1341 });
      if (a[1]) { const w = text(c, a[1], 0, yb + 43, { size: 32, color: '#F6ECD2', maxW: 208 }); piece(c, rect(-Math.min(w, 208) / 2, yb + 51, Math.min(w, 208), 3.5), '#F6ECD2', { lift: 0, wob: 0 }); }
      else { for (const dx of [-88, -70]) piece(c, ell(dx, yb + 35, 13, 9, 12), '#F6ECD2', { lift: 0, wob: 0, holes: [ell(dx, yb + 35, 7, 4, 10)] }); piece(c, rect(-46, yb + 31, 140, 7), '#F6ECD2', { lift: 0, wob: 0.5 }); }
      if (o.finger !== false) pr.finger(c, 62, yb + 44, -26, 1.05, { sleeve: o.sleeve });
    }
  });
  // spanner shape (local, about 30 x 130)
  const wrench = (c, x, y, deg, s, col) => at(c, x, y, deg, s, () => { piece(c, rrect(-7, -46, 14, 96, 6), col, { lift: 0.5, seed: 1350 });
    piece(c, ell(0, -56, 19, 19, 14, -50 * DEG, 230 * DEG).concat([[0, -52]]), col, { lift: 0.5, seed: 1351, wob: 0.6 }); piece(c, ell(0, 54, 14, 14, 12), col, { lift: 0.5, seed: 1352, holes: [ell(0, 54, 6, 6, 8)], wob: 0.5 }); });
  // motorbike lifted on its centre stand for repair, anchored on the ground under its middle (about 460 x 320). o: color, flip
  pr.repairBike = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    if (o.flip) c.scale(-1, 1);
    piece(c, strip([[-16, -96], [-50, 0]], 13), '#6A6570', { seed: 1355, lift: 0.7 }); piece(c, strip([[-6, -96], [28, 0]], 13), '#6A6570', { seed: 1356, lift: 0.7 });
    piece(c, rrect(-64, -8, 106, 10, 4), '#5A5560', { seed: 1357, lift: 0.4 });
    at(c, 0, -26, -3, 1, () => pr.motorbike(c, 0, 0, 1.9, { color: o.color || PAL.moss }));
  });
  // open tool box with a spanner beside it, anchored bottom centre (about 230 x 120)
  pr.toolbox = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => {
    const col = o.color || PAL.terracotta, m = '#8C9494';
    wrench(c, -128, -10, 76, 1, m);
    piece(c, strip([[40, -70], [52, -122]], 8), m, { seed: 1360, lift: 0.5 }); piece(c, rrect(42, -150, 20, 36, 6), PAL.ochre, { seed: 1361, lift: 0.6 });
    piece(c, strip([[-30, -70], [-40, -112]], 9), m, { seed: 1362, lift: 0.5 }); piece(c, rrect(-58, -128, 34, 20, 4), '#5A5560', { seed: 1363, lift: 0.6 });
    piece(c, rrect(-78, -74, 156, 74, 8), col, { seed: 1364 }); piece(c, rect(-78, -50, 156, 8), shade(col, -0.2), { lift: 0, wob: 0.6, seed: 1365 });
    piece(c, rrect(-15, -58, 30, 24, 4), PAL.ochre, { lift: 0.4, seed: 1366 });
  });
  // a spare tyre standing on the ground, anchored bottom centre
  pr.tyre = (c, x, y, s, o = {}) => at(c, x, y, 0, s, () => piece(c, ell(0, -72, 72, 72, 28), o.color || '#40363F', { holes: [ell(0, -72, 44, 44, 22)], seed: 1368, lift: 0.9 }));
  // areca palm (cau): thin ringed trunk, feather fronds, a bunch of nuts; (x, y) = foot
  const areca = (c, x, y, h, seed) => at(c, x, y, 0, 1, () => {
    piece(c, strip([[0, 0], [6, -h]], 24), '#BBAA8C', { seed, lift: 0.9 });
    for (let i = 1; i < 10; i++) piece(c, rect(-11 + 6 * i / 10, -h * i / 10.5, 22, 5), '#958669', { lift: 0, wob: 0.6, seed: seed + i });
    for (let i = 0; i < 7; i++) { const a = -108 + i * 36 + (rnd(i, seed) - 0.5) * 10, len = 200 + rnd(i, seed + 1) * 50;
      at(c, 6, -h + 6, a, 1, () => { piece(c, smooth([[0, 0], [24, -len * 0.42], [5, -len], [-22, -len * 0.45]], true, 4), i % 2 ? PAL.moss : PAL.mossDark, { seed: seed + 20 + i, lift: 0.8 });
        piece(c, strip([[0, -10], [3, -len * 0.9]], 3, true), shade(PAL.moss, 0.25), { lift: 0, wob: 0 }); }); }
    for (let i = 0; i < 5; i++) piece(c, ell(-8 + (i % 3) * 12, -h + 30 + Math.floor(i / 3) * 16, 9, 10, 10), i % 2 ? PAL.ochre : '#D98A3D', { lift: 0.4, seed: seed + 40 + i, wob: 0.5 });
  });
  // banana plant: a short stem with broad leaves; (x, y) = foot
  const banana = (c, x, y, s, seed) => at(c, x, y, 0, s, () => {
    piece(c, strip([[0, 0], [4, -170]], 34), '#A9B77E', { seed, lift: 0.9 });
    [-78, -40, -6, 34, 72].forEach((a, i) => { const len = 200 + rnd(i, seed) * 60;
      at(c, 4, -160, a, 1, () => { piece(c, smooth([[0, 0], [42, -len * 0.3], [36, -len * 0.75], [0, -len], [-36, -len * 0.72], [-40, -len * 0.3]], true, 4), i % 2 ? '#6C8847' : '#86A256', { seed: seed + 5 + i, lift: 0.9 });
        piece(c, strip([[0, -8], [0, -len * 0.92]], 5, true), '#C3D09A', { lift: 0, wob: 0 }); }); });
  });
  const hen = (c, x, y, s, flip) => at(c, x, y, 0, s, () => { if (flip) c.scale(-1, 1); const b = '#C98F55';
    piece(c, strip([[-4, -12], [-6, 0]], 4), PAL.ochre, { lift: 0.2, wob: 0 }); piece(c, strip([[8, -12], [10, 0]], 4), PAL.ochre, { lift: 0.2, wob: 0 });
    piece(c, smooth([[-44, -54], [-30, -30], [-26, -14], [-40, -34]], true, 3), shade(b, -0.25), { seed: 1370, lift: 0.5 });
    piece(c, smooth([[-30, -30], [-8, -44], [20, -40], [30, -22], [12, -8], [-16, -8]], true, 4), b, { seed: 1371, lift: 0.8 });
    piece(c, ell(28, -50, 12, 13, 12), b, { seed: 1372, lift: 0.6 }); piece(c, ell(26, -64, 7, 5, 8), PAL.terracotta, { lift: 0.2, wob: 0.3 });
    piece(c, [[38, -52], [50, -48], [38, -44]], PAL.ochre, { lift: 0.2, wob: 0 }); piece(c, ell(31, -52, 2, 2, 6), PAL.dark, { lift: 0, wob: 0 }); });

  // ---------- set 7: the front of a house in the countryside: low tiled house with a veranda, yard, areca palm, paddy field and hills,
  // and a small motorbike-repair corner on the right. actors(c) is called in the floor layer; the veranda step is a seat (top 84 above the yard).
  // o: sign (text of the repair sign), shop (false = no repair corner)
  P.sets.rural = (c, t, cam, actors, o = {}) => {
    const wallC = '#EBCF94', tile = '#B4563C', woodC = '#7A5338', trim = '#F3E6C8', X0 = 150, X1 = 1190;
    layer(c, cam, 0, () => {
      piece(c, rect(-400, -200, 2720, 1500), '#F6E2B8', { lift: 0, seed: 1 });
      piece(c, ell(1500, 240, 84, 84, 30), '#FDF3D2', { lift: 0.8, seed: 2 });
      blob(c, 520 + t * 3, 150, 50, '#FBF1DA', 4, { sx: 2.6, lift: 0.7 }); blob(c, 1780 + t * 2, 330, 40, '#FBF1DA', 5, { sx: 2.4, lift: 0.7 });
    });
    layer(c, cam, 0.22, () => {
      piece(c, smooth([[-400, 640], [-100, 470], [260, 400], [640, 500], [900, 560], [1200, 470], [1560, 380], [1900, 440], [2320, 560], [2320, 1300], [-400, 1300]], true, 4), '#BCC6A8', { lift: 0.8, seed: 6 });
      piece(c, smooth([[-400, 700], [200, 600], [700, 640], [1300, 590], [1800, 560], [2320, 640], [2320, 1300], [-400, 1300]], true, 4), '#A5B48C', { lift: 0.8, seed: 7 });
    });
    layer(c, cam, 0.4, () => {
      piece(c, rect(-400, 660, 2720, 300), '#D9CF88', { seed: 10, lift: 1 });
      for (let i = 0; i < 6; i++) piece(c, rect(-400, 682 + i * 28, 2720, 5), '#B5B468', { lift: 0, alpha: 0.7, wob: 1, seed: 11 + i });
      for (let i = 0; i < 8; i++) blob(c, 1230 + i * 150 + rnd(i, 701) * 50, 640 + rnd(i, 702) * 30, 62 + rnd(i, 703) * 30, i % 2 ? PAL.moss : PAL.mossDark, 720 + i, { lift: 0.8, sx: 1.2 });
      for (let i = 0; i < 4; i++) blob(c, -360 + i * 130, 650 + rnd(i, 705) * 30, 72, i % 2 ? PAL.mossDark : PAL.moss, 730 + i, { lift: 0.8, sx: 1.2 });
    });
    layer(c, cam, 0.58, () => {
      areca(c, 1296, 850, 650, 740);
      piece(c, rect(X0 + 40, 470, X1 - X0 - 80, 390), wallC, { seed: 20, lift: 1.4 });
      blob(c, 420, 660, 90, shade(wallC, 0.14), 21, { sx: 1.8, lift: 0, alpha: 0.5 }); blob(c, 960, 560, 70, shade(wallC, -0.07), 22, { sx: 1.5, lift: 0, alpha: 0.5 });
      piece(c, rect(X0 + 40, 772, X1 - X0 - 80, 88), shade(wallC, -0.13), { seed: 23, lift: 0 });
      door(c, 590, 548, 170, 312, woodC, { frame: trim, split: true });
      win(c, 300, 580, 150, 140, { frame: trim, sill: true, grille: woodC, cross: false }); win(c, 900, 580, 150, 140, { frame: trim, sill: true, grille: woodC, cross: false });
      piece(c, [[X0 - 50, 506], [X1 + 50, 506], [X1 - 70, 250], [X0 + 70, 250]], tile, { seed: 30, lift: 1.8 });
      for (let r = 1; r < 8; r++) { const u = r / 8, y = 250 + 256 * u, xa = lerp(X0 + 70, X0 - 50, u), xb = lerp(X1 - 70, X1 + 50, u); piece(c, rect(xa + 8, y, xb - xa - 16, 6), shade(tile, -0.17), { lift: 0, wob: 1, seed: 31 + r, alpha: 0.8 }); }
      for (let i = 0; i < 16; i++) piece(c, rrect(X0 + 90 + rnd(i, 711) * (X1 - X0 - 230), 266 + Math.floor(rnd(i, 712) * 7) * 32, 52, 22, 6), shade(tile, i % 2 ? 0.16 : -0.1), { lift: 0, alpha: 0.55, seed: 50 + i, wob: 0.8 });
      piece(c, rrect(X0 + 52, 234, X1 - X0 - 104, 28, 8), shade(tile, -0.24), { seed: 45, lift: 0.8 });
      piece(c, rect(X0 - 36, 500, X1 - X0 + 72, 18), shade(woodC, -0.1), { seed: 46, lift: 1 });
      for (const px of [X0 + 20, 510, 830, X1 - 42]) piece(c, rect(px, 516, 22, 346), woodC, { seed: 47 + px, lift: 1 });
      for (const hx of [236, 1104]) for (let i = 0; i < 4; i++) { piece(c, strip([[hx + i * 9 - 14, 518], [hx + i * 7 - 10, 560 + (i % 2) * 14]], 2.5), woodC, { lift: 0.2, wob: 0 }); piece(c, ell(hx + i * 7 - 10, 574 + (i % 2) * 14, 9, 17, 10), i % 2 ? PAL.ochre : '#D98A3D', { lift: 0.5, seed: 60 + i + hx, wob: 0.6 }); }
      piece(c, smooth([[1206, 852], [1192, 800], [1206, 752], [1262, 752], [1276, 800], [1262, 852]], true, 4), PAL.terraDark, { seed: 66, lift: 1 }); piece(c, rrect(1196, 740, 76, 16, 6), shade(PAL.terraDark, 0.2), { seed: 67, lift: 0.5 });
    });
    layer(c, cam, 0.78, () => {
      piece(c, rect(-500, 826, 2920, 500), '#D8BD92', { seed: 120, lift: 1.2 }); piece(c, rect(-500, 826, 2920, 18), '#E6D0A8', { seed: 121, lift: 0 });
      for (let i = 0; i < 16; i++) piece(c, rrect(-420 + i * 178 + rnd(i, 121) * 60, 940 + (i % 3) * 44 + rnd(i, 122) * 16, 120 + rnd(i, 123) * 70, 34, 8), i % 2 ? '#CDAF82' : '#E2CBA2', { lift: 0, alpha: 0.7, seed: 122 + i });
      piece(c, rect(206, 843, 948, 84), '#C4A078', { seed: 150, lift: 1 }); piece(c, rect(192, 829, 976, 22), '#EAD8B4', { seed: 151, lift: 0.6 });
      for (let i = 0; i < 5; i++) piece(c, rect(396 + i * 190, 851, 4, 76), shade('#C4A078', -0.14), { lift: 0, wob: 0.6, seed: 152 + i });
      if (o.shop !== false) {
        piece(c, strip([[1392, 474], [1388, 930]], 13), woodC, { seed: 160, lift: 0.8 }); piece(c, strip([[1846, 462], [1850, 930]], 13), woodC, { seed: 161, lift: 0.8 });
        at(c, 0, 26, 0, 1, () => { piece(c, rrect(1560, 610, 250, 170, 6), PAL.wood, { seed: 162, lift: 0.8 });
        wrench(c, 1610, 694, 8, 1, '#6A6570'); wrench(c, 1668, 694, -6, 0.86, '#6A6570'); piece(c, rrect(1716, 640, 16, 110, 5), PAL.woodDark, { seed: 163, lift: 0.5 }); piece(c, rrect(1700, 634, 50, 30, 5), '#6A6570', { seed: 164, lift: 0.6 }); piece(c, ell(1776, 700, 22, 22, 16), '#40363F', { holes: [ell(1776, 700, 12, 12, 10)], lift: 0.5, seed: 165 }); });
        piece(c, [[1340, 512], [1900, 478], [1906, 432], [1334, 460]], '#9FA9A8', { seed: 166, lift: 1.8 });
        for (let i = 0; i < 9; i++) piece(c, strip([[1372 + i * 62, 508 - i * 3.6], [1370 + i * 62, 464 - i * 3]], 5), '#88928F', { lift: 0, wob: 0.6, seed: 167 + i });
        piece(c, strip([[1650, 490], [1652, 526]], 3), woodC, { lift: 0.3, wob: 0 }); piece(c, strip([[1770, 484], [1768, 526]], 3), woodC, { lift: 0.3, wob: 0 });
        P.plaque(c, o.sign || 'SỬA XE', 1710, 556, { size: 44, color: PAL.indigo, ink: '#F6ECD2', deg: -2, lift: 1.4 });
        pr.tyre(c, 1880, 927, 0.95); pr.repairBike(c, 1672, 925, 0.95, { flip: true }); pr.toolbox(c, 1490, 930, 0.85);
      }
      hen(c, 1210, 930, 1, false); hen(c, 96, 934, 0.86, true);
      if (actors) actors(c);
    });
    layer(c, cam, 1, () => banana(c, 10, 1210, 2.3, 760));
  };

  // ---------- set 8: the front of the social-insurance office seen from the street: sign, steps to a glass door, a notice board,
  // a parking strip with motorbikes on the right. actors(c) is called in the floor layer; o.behind(c) draws someone in the doorway (x 985, feet y 846).
  // o: sign, park (text of the parking sign)
  P.sets.officeFront = (c, t, cam, actors, o = {}) => {
    const wallC = '#EFE3C6', trim = '#F8F0DC', band = '#C9B892', B0 = 230, B1 = 1690;
    layer(c, cam, 0, () => {
      piece(c, rect(-400, -200, 2720, 1500), '#F2DDB6', { lift: 0, seed: 1 });
      blob(c, 150 + t * 3, 120, 52, '#FBF1DA', 4, { sx: 2.6, lift: 0.7 }); blob(c, 1800 + t * 2, 210, 46, '#FBF1DA', 5, { sx: 2.4, lift: 0.7 });
    });
    layer(c, cam, 0.22, () => { const sky = [[-400, 1200], [-400, 520]]; let x = -400, i = 0;
      while (x < 2320) { const w = 90 + rnd(i, 801) * 130, h = 300 + rnd(i, 802) * 170; sky.push([x, h], [x + w, h]); x += w; i++; }
      sky.push([2320, 1200]); piece(c, sky, '#D3C4B4', { lift: 0.8, seed: 6, wob: 1 }); });
    layer(c, cam, 0.4, () => {
      piece(c, rect(-400, 400, 600, 480), '#D9B48C', { seed: 10, lift: 1.2 }); for (let i = 0; i < 6; i++) win(c, -330 + (i % 3) * 170, 460 + Math.floor(i / 3) * 170, 100, 90, { frame: trim, glass: '#6C7A8C', light: i === 4 ? 0.5 : 0 });
      piece(c, rect(1720, 360, 600, 520), '#B9C4B0', { seed: 11, lift: 1.2 }); for (let i = 0; i < 6; i++) win(c, 1790 + (i % 3) * 170, 430 + Math.floor(i / 3) * 180, 100, 100, { frame: trim, glass: '#6C7A8C', light: i === 1 ? 0.5 : 0 });
      for (const tx of [110, 1820]) { piece(c, strip([[tx, 880], [tx + 6, 560]], 26), '#7A6250', { seed: 12 + tx, lift: 0.8 }); for (let i = 0; i < 6; i++) blob(c, tx - 90 + rnd(i, tx) * 190, 440 + rnd(i, tx + 1) * 150, 74 + rnd(i, tx + 2) * 26, i % 2 ? PAL.moss : PAL.mossDark, 820 + i + tx, { lift: 0.9, sx: 1.2 }); }
    });
    layer(c, cam, 0.58, () => {
      piece(c, rect(B0, 150, B1 - B0, 710), wallC, { seed: 20, lift: 1.6 });
      blob(c, 520, 700, 100, shade(wallC, 0.12), 21, { sx: 1.8, lift: 0, alpha: 0.5 }); blob(c, 1480, 250, 80, shade(wallC, -0.06), 22, { sx: 1.6, lift: 0, alpha: 0.5 });
      piece(c, rect(B0 - 26, 130, B1 - B0 + 52, 32), trim, { seed: 23, lift: 1 }); piece(c, rect(B0, 474, B1 - B0, 16), trim, { seed: 24, lift: 0.6 });
      for (let i = 0; i < 8; i++) win(c, B0 + 78 + i * 176, 326, 110, 112, { frame: trim, glass: '#6C7A8C', light: i % 3 === 1 ? 0.4 : 0, sill: true });
      for (const x of [B0 + 78, B0 + 254, B0 + 1134, B0 + 1310]) win(c, x, 570, 110, 150, { frame: trim, glass: '#6C7A8C', light: x === B0 + 254 ? 0.4 : 0, sill: true });
      piece(c, rect(B0, 772, B1 - B0, 88), band, { seed: 25, lift: 0.5 });
      piece(c, rect(800, 556, 320, 304), '#4E5A72', { seed: 30, lift: 0 });
      for (const dx of [812, 966]) { piece(c, rect(dx, 568, 142, 292), '#93A9B4', { seed: 31 + dx, lift: 0.3 }); piece(c, [[dx + 14, 700], [dx + 80, 568], [dx + 118, 568], [dx + 14, 780]], '#F6ECD2', { lift: 0, wob: 0, alpha: 0.2 }); }
      piece(c, rect(948, 690, 6, 60), trim, { lift: 0.2, wob: 0 }); piece(c, rect(966, 690, 6, 60), trim, { lift: 0.2, wob: 0 });
      if (o.behind) o.behind(c);
      for (const px of [744, 1142]) piece(c, rect(px, 540, 34, 320), trim, { seed: 34 + px, lift: 1.2 });
      piece(c, rrect(712, 506, 496, 38, 6), PAL.indigo, { seed: 36, lift: 1.6 });
      piece(c, rrect(560, 180, 800, 104, 10), PAL.indigo, { seed: 37, lift: 2 });
      text(c, o.sign || 'BẢO HIỂM XÃ HỘI', 960, 254, { size: 64, color: '#F6ECD2', maxW: 720 });
      piece(c, rrect(1206, 600, 92, 120, 4), PAL.paper, { seed: 38, lift: 0.7 }); piece(c, rect(1206, 600, 92, 22), PAL.terracotta, { seed: 39, lift: 0, wob: 0.6 });
      for (let i = 0; i < 4; i++) piece(c, rect(1218, 636 + i * 19, [68, 50, 68, 40][i], 5), PAL.greyWarm, { lift: 0, wob: 0.5, seed: 40 + i });
    });
    layer(c, cam, 0.78, () => {
      piece(c, rect(-500, 826, 2920, 500), '#CFC6B2', { seed: 120, lift: 1.2 }); piece(c, rect(-500, 826, 2920, 18), '#DFD7C6', { seed: 121, lift: 0 });
      tiles(c, '#C2B8A2', 122);
      piece(c, rect(700, 874, 520, 30), '#D9D0BC', { seed: 130, lift: 0.8 }); piece(c, rect(730, 850, 460, 28), '#E0D8C6', { seed: 131, lift: 0.8 }); piece(c, rect(762, 826, 396, 28), '#E8E0CE', { seed: 132, lift: 0.8 });
      pr.plant(c, 660, 904, 1.05, { color: PAL.moss, n: 7, pot: PAL.terraDark }); pr.plant(c, 1262, 904, 1.05, { color: PAL.mossDark, n: 7, pot: PAL.terraDark });
      piece(c, strip([[352, 925], [352, 700]], 9), '#7A6250', { seed: 134, lift: 0.6 }); piece(c, strip([[508, 925], [508, 700]], 9), '#7A6250', { seed: 135, lift: 0.6 });
      piece(c, rrect(322, 620, 216, 150, 6), PAL.woodDark, { seed: 136, lift: 1 }); piece(c, rrect(334, 632, 192, 126, 4), '#C9A46E', { seed: 137, lift: 0 });
      for (let i = 0; i < 3; i++) { piece(c, rect(344 + i * 60, 644 + (i % 2) * 8, 52, 70), i === 1 ? '#E7C9B8' : PAL.paper, { lift: 0.4, seed: 138 + i }); piece(c, rect(350 + i * 60, 656 + (i % 2) * 8, 34, 5), i % 2 ? PAL.terracotta : PAL.indigo, { lift: 0, wob: 0.4 }); }
      for (let i = 0; i < 4; i++) piece(c, [[1452 + i * 160, 872], [1462 + i * 160, 872], [1440 + i * 160, 940], [1428 + i * 160, 940]], '#F3E9D2', { lift: 0, alpha: 0.75, seed: 142 + i, wob: 0.6 });
      piece(c, strip([[1424, 925], [1424, 640]], 9), '#8C9494', { seed: 146, lift: 0.7 });
      P.plaque(c, o.park || 'ĐỂ XE', 1424, 628, { size: 34, color: PAL.blue, ink: '#F6ECD2', lift: 1.2, seed: 147 });
      pr.motorbike(c, 1640, 904, 1.5, { color: PAL.moss }); pr.motorbike(c, 1860, 908, 1.5, { color: PAL.ochre, flip: true });
      if (actors) actors(c);
    });
    layer(c, cam, 1, () => { for (let i = 0; i < 8; i++) blob(c, 1620 + rnd(i, 831) * 380, -10 + rnd(i, 832) * 170, 90 + rnd(i, 833) * 50, i % 2 ? PAL.mossDark : '#5F7044', 871 + i, { lift: 2, sx: 1.3 }); });
  };

  // helpers a film's own sets may use (projects/<id>/paper/film.js)
  P.draw = { blob, win, door, tiles, areca, banana, hen };
})();
