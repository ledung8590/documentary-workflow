// Paper-cut kit, part 5: one entry of projects/<id>/shots.json -> one picture. No scene code per shot: the entry is data.
//   P.drawShot(c, shot, film, {t, only, p})   draw the shot in 1920x1080 scene coordinates
//       only: undefined = flat composite; 0 back, 1 stage with actors, 2 foreground props and devices, 3 static top layer (words, diorama frame)
//       t:    seconds inside the shot (animated use); undefined = the still (end state: words shown, device finished or at dev.still)
//       p:    force the device progress 0..1
//   P.shotScene(shot, film, duration)         a window.SCENE-style object for the pipeline's JS scene path
//   P.checkShot(shot, film), P.checkShots(doc)  validation: an Error that names the shot id and the bad value
//   P.shotVocab                                 every name a shot writer may use (see VOCAB.md)
// Layout rules: feet, floor props and words stay above y 880 (subtitles are burned in below), words never cover a face.
(function () {
  const P = window.P, { PAL, W, H, clamp, lerp, ease, easeOut, piece, rect, rrect, at, text, mix, shade, back, textW } = P;
  const FEET = 866, LOW = 870, ZF = 0.78;
  const ZS = (Z, z) => 1 + (Z - 1) * lerp(0.30, 1.25, z), PAR = z => lerp(0.10, 1.25, z);   // the numbers of P.layer
  const bucket = z => z < 0.6 ? 0 : z < 0.85 ? 1 : 2;                                          // depth z of a set layer -> output layer
  const MC = document.createElement('canvas').getContext('2d');                                // measuring only
  const CREAM = '#F6ECD2';

  // ---------- vocabulary
  const LAYOUTS = ['stage', 'close', 'table', 'split', 'board'];
  const CAMS = ['push', 'push_left', 'push_right', 'pan_left', 'pan_right', 'pull'];
  const ACCENT = {
    indigo: { c: PAL.indigo, ink: CREAM, soft: '#C6CCD6' }, terracotta: { c: PAL.terracotta, ink: CREAM, soft: '#E4C1AA' }, moss: { c: PAL.moss, ink: CREAM, soft: '#BCC5A5' },
    ochre: { c: PAL.ochre, ink: PAL.ink, soft: '#E6D2A2' }, blue: { c: PAL.blue, ink: CREAM, soft: '#BCCBDB' },
  };
  const FRAME = {
    kraft: { color: PAL.kraft, mat: PAL.cream }, wood: { color: PAL.woodDark, mat: PAL.cream }, indigo: { color: PAL.indigo, mat: PAL.cream },
    moss: { color: '#6B7A4A', mat: PAL.cream }, terracotta: { color: PAL.terraDark, mat: PAL.cream }, cream: { color: '#E3D5B8', mat: PAL.paper },
  };
  const AGE0 = { xoi: 55, worker: 50, retiree: 62, son: 35, daughter: 35, clerk: 32, workerM: 50, shadow: 40 };
  // stage sets: slots (x = where the hips are, y = floor), which slots sit / stand by default, set options
  const SETS = {
    alley: { y: 928, opts: { stools: [330, 830] }, sit: ['stool'], stand: ['left', 'right', 'center'], signs: [[0.78, 170, 366, 222, 68]],
      slots: { stool: { x: 830, y: 930, seat: 'low' }, stall: { x: 520, y: 925, behind: true, facing: 1 }, left: { x: 1010 }, center: { x: 1230 }, right: { x: 1480 } } },
    factory: { y: 930, opts: {}, sit: [], stand: ['center', 'left', 'right'], signs: [[0.58, 690, 236, 652, 100]],
      slots: { gate: { x: 1015 }, left: { x: 640 }, center: { x: 1015 }, right: { x: 1400 } } },
    office: { y: 925, opts: {}, sit: ['bench', 'bench2'], stand: ['counter', 'counter2', 'left'], signs: [[0.58, 430, 206, 284, 150], [0.58, 930, 196, 740, 84]],
      slots: { counter: { x: 880, facing: 1 }, counter2: { x: 1400, facing: 1 }, clerk: { x: 1110, y: 852, z: 0.58, scale: 0.9, behind: true, facing: -1 },
        clerk2: { x: 1630, y: 852, z: 0.58, scale: 0.9, behind: true, facing: -1 }, bench: { x: 188, seat: 'chair', facing: 1 }, bench2: { x: 432, seat: 'chair', facing: 1 },
        left: { x: 700 }, center: { x: 880 }, right: { x: 1400 } } },
    home: { y: 925, opts: {}, sit: ['chair', 'chair2'], stand: ['center', 'left', 'right'],
      slots: { chair: { x: 545, seat: 'chair', facing: 1 }, chair2: { x: 1055, seat: 'chair', facing: -1 }, altar: { x: 1330, facing: 1 }, left: { x: 300 }, center: { x: 1270 }, right: { x: 1440 } } },
    hospital: { y: 925, opts: {}, sit: ['bench', 'bench2'], stand: ['center', 'left', 'right'], signs: [[0.58, 830, 200, 590, 84]],
      slots: { bench: { x: 1068, seat: 'chair', facing: -1 }, bench2: { x: 1312, seat: 'chair', facing: -1 }, left: { x: 470 }, center: { x: 690 }, right: { x: 1640 } } },
    rural: { y: 925, opts: {}, sit: ['veranda', 'veranda2'], stand: ['yard', 'left', 'center', 'right'], signs: [[0.78, 1580, 506, 260, 104]],
      slots: { veranda: { x: 540, seat: 'low', facing: 1 }, veranda2: { x: 900, seat: 'low', facing: -1 }, yard: { x: 1130 }, shop: { x: 1400, facing: 1 }, arrive: { x: 1090, facing: -1 },
        left: { x: 300 }, center: { x: 1000 }, right: { x: 1270 } } },
    officeFront: { y: 925, opts: {}, sit: [], stand: ['steps', 'center', 'left', 'right'], signs: [[0.58, 560, 180, 800, 104]],
      slots: { steps: { x: 880, facing: 1 }, door: { x: 985, y: 846, z: 0.58, scale: 0.86, behind: true, facing: -1 }, arrive: { x: 420, facing: 1 }, parking: { x: 1330, facing: -1 },
        left: { x: 580 }, center: { x: 1090 }, right: { x: 1290 } } },
  };
  const K = P.POSE, LEGS = { low: { lean: 12, legN: [106, 116], legF: [107, 115] }, chair: { lean: 3, legN: [84, 85], legF: [86, 86] } };
  const POSES = {
    stand: { p: {} }, walk: { p: () => P.walk(1.1, {}) }, sit: { sit: 'chair', p: { armN: [6, 42], armF: [12, 40] } }, sitLow: { sit: 'low', p: { handN: 'knee', handF: 'knee' } },
    hold: { p: K.hold }, give: { p: K.give }, think: { p: K.think }, armsBack: { p: K.armsBack }, read: { p: K.read }, point: { p: K.point }, open: { p: K.open },
    slump: { p: K.slump }, lookUp: { p: K.lookUp }, count: { p: K.count },
    sitThink: { sit: 'any', p: { handN: 'chin', handF: 'knee', head: 4 } }, sitRead: { sit: 'any', p: { armN: [18, 76], handF: 'handN', head: 11 } },
    sitTired: { sit: 'any', p: { handN: 'knee', handF: 'knee', head: 14 } },
    sitCount: { sit: 'any', p: { head: 6, armN: [26, 104], armF: [22, 96] } }, sitPoint: { sit: 'any', p: { head: -4, armN: [98, 12], handF: 'knee' } },
    call: { p: K.call, phone: true }, sitCall: { sit: 'any', p: { head: -2, handN: 'ear', handF: 'knee' }, phone: true },   // a phone at the ear (drawn even without hold)
    ride: { p: K.ride, ride: true },                                          // on a motorbike, side view, helmet on
  };
  const HANG = ['stand', 'walk', 'slump', 'lookUp', 'armsBack', 'sit'];     // poses whose near arm hangs: it rises when the hand holds something
  const HOLD = {   // what a hand can hold: options for P.puppet's hold, and what the argument means
    // grip: a sheet held at its lower edge (fingers behind it, thumb in front); dy puts that edge just below the fingertips
    booklet: { o: { scale: 0.74, tilt: -8, dy: -46, grip: true } }, envelope: { o: { scale: 0.55, dy: -20, grip: true }, arg: a => ({ label: a[0] }) },
    notes: { o: { scale: 0.42, dy: -22, n: 3, grip: true } },
    paper: { o: { scale: 0.8, tilt: -6, dy: -56, grip: true } }, ticket: { o: { scale: 0.72, dy: -38, grip: true }, arg: a => (a[0] ? { n: a[0] } : {}) }, cane: { o: {} },
    phone: { o: { scale: 0.9, dy: -36 }, arg: a => (a[0] === 'ring' ? { ring: true } : {}) },
  };
  // things on the floor of a stage: kind[@slot | @x]
  const FLOOR = {
    stool: (c, x, y, s, a) => P.props.stool(c, x, y, s, { color: PAL[a[0]] || PAL.blue }), chair: (c, x, y, s) => P.props.chair(c, x, y, s, {}), bench: (c, x, y, s) => P.props.bench(c, x, y, s, { n: 2 }),
    table: (c, x, y, s) => P.props.table(c, x, y, s, {}), plant: (c, x, y, s) => P.props.plant(c, x, y, s * 1.2, {}), bicycle: (c, x, y, s) => P.props.bicycle(c, x, y, s, {}),
    motorbike: (c, x, y, s) => P.props.motorbike(c, x, y, s, {}), basket: (c, x, y, s) => P.props.basket(c, x, y, s, {}),
    repairBike: (c, x, y, s) => P.props.repairBike(c, x, y, s, {}), toolbox: (c, x, y, s) => P.props.toolbox(c, x, y, s, {}), tyre: (c, x, y, s) => P.props.tyre(c, x, y, s, {}),
  };
  // things lying on the tabletop (also the figures of a board): natural size, largest scale, draw(c, x, y, s, deg, args)
  const TPROP = {
    lawSheet: { w: 316, h: 424, max: 1.3, draw: (c, x, y, s, deg, a) => P.lawSheet(c, x, y, deg, { year: a[0] || '', s, lines: a[1] ? [a[1], a[2] || ''] : null }) },
    law: { w: 430, h: 560, max: 1.0, draw: (c, x, y, s, deg, a) => P.lawCover(c, x, y, deg, { year: a[0] || '', old: a[1] === 'old' || a[1] === 'cũ', s }) },
    calendar: { w: 200, h: 256, max: 2.0, draw: (c, x, y, s, deg, a) => a[0] ? P.props.calendar(c, x, y - 128 * s, s, { deg, big: a[0], top: a[1] || 'THÁNG', sub: a[2] || '', lift: 2 }) : P.calBlock(c, x, y - 128 * s, s, deg, { top: a[1] || 'NĂM' }) },
    envelope: { w: 150, h: 96, max: 3.6, draw: (c, x, y, s, deg, a) => P.props.envelope(c, x, y, s, { deg, label: a[0], lift: 1.6 }) },
    booklet: { w: 104, h: 146, max: 3.2, draw: (c, x, y, s, deg) => P.props.booklet(c, x, y, s, { deg, lift: 1.5, text: s >= 1.5 }) },
    notes: { w: 250, h: 150, max: 2.3, draw: (c, x, y, s, deg, a) => P.props.notes(c, x, y, s, { n: clamp(+a[0] || 5, 1, 7), fan: 0.9, deg }) },
    paper: { w: 120, h: 160, max: 3.0, draw: (c, x, y, s, deg, a) => P.props.paper(c, x, y, s, { deg, title: a[0], lift: 1.5 }) },
    ticket: { w: 90, h: 124, max: 3.2, draw: (c, x, y, s, deg, a) => P.props.ticket(c, x, y, s, { deg, n: a[0], lift: 1.5 }) },
    // phone | phone:ring | phone:loading | phone:sms|message|sender | phone:call|caller|small line | phone:link|message|link text   (bh: height on a board)
    phone: { w: 400, h: 540, max: 1.25, bh: 520, modes: ['ring', 'sms', 'call', 'link', 'loading'], draw: (c, x, y, s, deg, a, t) => P.props.phoneScreen(c, x, y, s, { deg: deg * 0.6, mode: a[0] || '', lines: a.slice(1), t }) },
  };
  const TACC = ['teacup', 'pencil', 'hand'];                               // dressing of the tabletop: they take no cell
  const WSTYLE = { tag: 76, plaque: 62, label: 62, slip: 80, head: 116 };  // word styles and their text size
  const DEVS = { flip: 0.6, cover: 0.8, gauge: 2.2, years: 3, tabs: 1.2, tiers: 1.8, sum: 1.8, pipes: 2.6 }; // device kinds and how long they run (s)
  // figures (layout board or table only): natural size and drawing around (0, 0)
  const FIG = { tiers: { size: D => P.tierSize(D), draw: (c, p, D, ac) => P.tierChart(c, p, { rows: D.rows, lit: D.lit, title: D.title, ac }) },
    sum: { size: D => P.sumSize(D), draw: (c, p, D, ac) => P.sumStrip(c, p, { terms: D.terms, ops: D.ops, result: D.result, title: D.title, ac }) },
    pipes: { size: D => P.pipesSize(D), draw: (c, p, D, ac, t) => P.pipes(c, p, { from: D.from, to: D.to, title: D.title, ac, t }) } };

  // ---------- validation: check() returns the normalised shot or throws an Error naming the shot id
  const E = (id, msg) => { throw new Error(`shot ${id}: ${msg}`); };
  const unknown = (id, what, v, known) => E(id, `unknown ${what} "${v}" (known: ${known.join(', ')})`);
  function parseProp(id, p) {
    if (p && typeof p === 'object') return { kind: String(p.kind), args: [].concat(p.args ?? []).map(String), at: p.at != null ? String(p.at) : null };
    const m = /^([A-Za-z]\w*)(?::([^@]*))?(?:@(.+))?$/.exec(String(p).trim()); if (!m) E(id, `bad prop "${p}" (write kind, kind:a|b or kind@slot)`);
    return { kind: m[1], args: m[2] != null ? m[2].split('|').map(s => s.trim()) : [], at: m[3] ? m[3].trim() : null };
  }
  function checkFilm(film) {
    const cast = (film && film.cast) || {};
    for (const k in cast) if (!P.people[cast[k] && cast[k].preset]) throw new Error(`film: unknown cast preset "${cast[k] && cast[k].preset}" for ${k} (known: ${Object.keys(P.people).join(', ')})`);
    if (film && film.accent && !ACCENT[film.accent]) throw new Error(`film: unknown accent "${film.accent}" (known: ${Object.keys(ACCENT).join(', ')})`);
    if (film && film.frame && !FRAME[film.frame]) throw new Error(`film: unknown frame "${film.frame}" (known: ${Object.keys(FRAME).join(', ')})`);
    for (const s of (film && film.sets) || []) if (!P.sets[s]) throw new Error(`film: unknown set "${s}" (known: ${Object.keys(P.sets).join(', ')})`);
  }
  function check(shot, film) {
    const id = (shot && shot.id) || '?', cast = (film && film.cast) || {}, stageSets = Object.keys(SETS);
    if (!shot || typeof shot !== 'object') E(id, 'the entry is not an object');
    const layout = shot.layout; if (!LAYOUTS.includes(layout)) unknown(id, 'layout', layout, LAYOUTS);
    // sets
    let sets = shot.set == null ? [] : [].concat(shot.set);
    for (const s of sets) if (!P.sets[s]) unknown(id, 'set', s, Object.keys(P.sets));
    if (layout === 'stage' && !sets.length) unknown(id, 'set', shot.set, stageSets);
    if (layout === 'table') { if (sets.length && sets[0] !== 'table') E(id, `layout "table" draws the tabletop: set must be "table" or left out, not "${sets[0]}"`); sets = ['table']; }
    else for (const s of sets) if (!SETS[s]) E(id, `set "${s}" is a tabletop seen from above: use it with layout "table" (sets for ${layout}: ${stageSets.join(', ')})`);
    if (layout === 'split' && sets.length === 1) sets = [sets[0], sets[0]];
    if (layout !== 'split' && sets.length > 1) E(id, `layout "${layout}" takes one set, not ${sets.length}`);
    // characters
    const max = { stage: 3, close: 2, split: 2, board: 1, table: 9 }[layout], list = shot.who || [];
    if (!Array.isArray(list)) E(id, '"who" must be a list');
    if (list.length > max) E(id, `layout "${layout}" takes at most ${max} character${max > 1 ? 's' : ''}, not ${list.length}`);
    const who = list.map((w, i) => {
      if (!w || !cast[w.p]) unknown(id, 'cast key', w && w.p, Object.keys(cast));
      const pose = w.pose || 'stand'; if (!POSES[pose]) unknown(id, 'pose', pose, Object.keys(POSES));
      const emo = w.emo || 'calm'; if (!P.EMO[emo]) unknown(id, 'emotion', emo, Object.keys(P.EMO));
      let hold = null; if (w.hold) { hold = parseProp(id, w.hold); if (!HOLD[hold.kind]) unknown(id, 'prop', hold.kind + ' (hold)', Object.keys(HOLD)); }
      if (w.facing != null && w.facing !== 1 && w.facing !== -1) E(id, `facing must be 1 or -1, not "${w.facing}"`);
      const sd = layout === 'board' ? null : SETS[layout === 'split' ? sets[i] : sets[0]];
      if (w.slot != null) { const ok = layout === 'board' ? ['left', 'right'] : sd ? Object.keys(sd.slots) : ['left', 'right', 'center'];
        if (layout !== 'table' && !ok.includes(w.slot)) unknown(id, 'slot', w.slot, ok); }
      const c0 = cast[w.p];
      // then: {"emo", "at"} the person changes expression on that word (animated shots; paper_fx turns "at" into seconds "t")
      let then = null; if (w.then) { if (!P.EMO[w.then.emo]) unknown(id, 'emotion', w.then.emo + ' (then)', Object.keys(P.EMO)); then = { emo: w.then.emo, t: typeof w.then.t === 'number' ? w.then.t : null }; }
      return { key: w.p, preset: c0.preset, look: w.look ? Object.assign({}, c0.look, w.look) : c0.look, age: +(w.age ?? c0.age ?? AGE0[c0.preset] ?? 50), pose, emo, then, hold, slot: w.slot, facing: w.facing, turn: w.turn, seed: i * 2 + (String(w.p).charCodeAt(0) % 3) };
    });
    // props
    const props = (shot.props || []).map(p => parseProp(id, p));
    for (const p of props) {
      const known = layout === 'stage' ? Object.keys(FLOOR) : layout === 'table' || layout === 'board' ? Object.keys(TPROP).concat(layout === 'table' ? TACC : []) : Object.keys(FLOOR).concat(Object.keys(TPROP), TACC);
      if (!known.includes(p.kind)) unknown(id, 'prop', p.kind, known);
      if (TPROP[p.kind] && TPROP[p.kind].modes && p.args[0] && !TPROP[p.kind].modes.includes(p.args[0])) unknown(id, p.kind + ' screen', p.args[0], TPROP[p.kind].modes);
      if (layout === 'stage' && p.at && isNaN(+p.at) && !SETS[sets[0]].slots[p.at]) unknown(id, 'slot', p.at + ' (prop ' + p.kind + ')', Object.keys(SETS[sets[0]].slots));
    }
    // words
    const wl = shot.words || []; if (!Array.isArray(wl)) E(id, '"words" must be a list');
    if (wl.length > 4) E(id, `${wl.length} words on one shot: at most 4 (older viewers read slowly)`);
    const words = wl.map((w, i) => {
      const str = typeof w === 'string' ? w : w && (w.tag ?? w.text); if (typeof str !== 'string' || !str.trim()) E(id, `word ${i + 1} has no text (write {"tag": "..."})`);
      if (str.length > 34) E(id, `word "${str}" is ${str.length} characters: at most 34`);
      const o = typeof w === 'string' ? {} : w, style = o.style || (layout === 'board' ? (i === 0 ? 'head' : 'plaque') : layout === 'table' ? 'label' : layout === 'split' ? 'plaque' : 'tag');
      if (!WSTYLE[style]) unknown(id, 'word style', style, Object.keys(WSTYLE));
      if (o.by != null && !who.some(a => a.key === o.by)) unknown(id, 'cast key', o.by + ' (words.by: not in this shot)', who.map(a => a.key));
      if (o.pos != null && !(Array.isArray(o.pos) && o.pos.length === 2) && !['left', 'right', 'center', 'top', 'bottom'].includes(o.pos)) unknown(id, 'word pos', o.pos, ['left', 'right', 'center', 'top', 'bottom', '[x, y]']);
      return { text: str.trim(), style, by: o.by, pos: o.pos, on: o.on, size: +o.size || 0, strike: !!o.strike, t: typeof o.t === 'number' ? o.t : null, strikeT: typeof o.strikeT === 'number' ? o.strikeT : null };
    });
    // device
    let dev = null;
    if (shot.dev) {
      const d = shot.dev, kind = d.kind; if (!(kind in DEVS)) unknown(id, 'device', kind, Object.keys(DEVS));
      const fig = v => P.figParts(v);
      dev = { kind, title: d.title || '', t: typeof d.t === 'number' ? d.t : 1.2, dur: +d.dur || DEVS[kind], still: d.still == null ? 1 : clamp(+d.still), react: d.react || null, sub: d.sub || '', note: d.note || '', top: d.top || '' };
      if (dev.react && !P.EMO[dev.react]) unknown(id, 'emotion', dev.react + ' (dev.react)', Object.keys(P.EMO));
      if (kind === 'flip') { if (d.value == null) E(id, 'dev flip needs "value"'); dev.to = d.unit ? { value: String(d.value), unit: d.unit } : fig(d.value); dev.to.note = dev.note; dev.from = d.from != null ? fig(d.from) : null; }
      if (kind === 'gauge') { const vs = [].concat(d.value ?? 0.75).map(v => { v = +v; if (isNaN(v)) E(id, `dev gauge value "${d.value}" is not a number (0..1 or a percentage)`); return clamp(v > 1 ? v / 100 : v); });
        dev.values = layout === 'split' ? [vs[0], vs[1] ?? vs[0]] : [vs[0]]; const lb = [].concat(d.label ?? []); dev.labels = dev.values.map((v, i) => String(lb[i] ?? lb[0] ?? Math.round(v * 100) + '%')); }
      if (kind === 'years') { const a = +d.from, b = +d.to;
        if (d.span != null) dev.delta = +d.span; else if (!isNaN(a) && !isNaN(b) && b > a) dev.delta = b - a; else E(id, 'dev years needs "from" and "to" (calendar years or ages, to > from) or "span" (a number of years)');
        dev.numbers = d.span == null && a >= 1000; dev.from = a; dev.to = b; dev.pages = clamp(Math.round(dev.delta), 3, 16); if (!d.dur) dev.dur = Math.max(2.5, dev.pages * 0.42); }
      if (kind === 'tabs') { dev.n = clamp(Math.round(+(d.n ?? d.value) || 4), 1, 6); dev.lit = clamp(Math.round(+d.lit || 0), 0, dev.n); if (!d.dur) dev.dur = 0.55 + dev.n * 0.2; }
      if (kind === 'cover') dev.cover = d.cover || '?';
      if (FIG[kind]) {
        if (layout !== 'board' && layout !== 'table') E(id, `dev ${kind} is a large figure: use it with layout "board" or "table", not "${layout}"`);
        const pair = (v, what) => { const a = Array.isArray(v) ? v : v && typeof v === 'object' ? [v.label ?? v.value, v.value, v.f] : [v]; if (a[0] == null || String(a[0]).trim() === '') E(id, `dev ${kind}: ${what} has no text`); return a.map(x => x == null ? x : typeof x === 'number' ? x : String(x)); };
        if (kind === 'tiers') { const rows = d.rows; if (!Array.isArray(rows) || rows.length < 2 || rows.length > 5) E(id, 'dev tiers needs "rows": 2 to 5 entries of ["label", "value"]');
          const r = rows.map((x, i) => { const a = pair(x, 'row ' + (i + 1)); if (a[1] == null) E(id, `dev tiers: row ${i + 1} needs ["label", "value"]`); return { label: String(a[0]), value: String(a[1]), f0: a[2] }; });
          const nums = r.map(x => P.num(x.value)), mx = Math.max(...nums.map(v => v || 0)), prop = d.bars !== false && nums.every(v => v != null) && mx > 0;
          r.forEach((x, i) => { x.f = x.f0 != null && !isNaN(+x.f0) ? clamp(+x.f0 > 1 ? +x.f0 / 100 : +x.f0) : prop ? nums[i] / mx : 1; }); dev.rows = r; dev.lit = clamp(Math.round(+d.lit || 0), 0, r.length); }
        if (kind === 'sum') { const tm = d.terms; if (!Array.isArray(tm) || tm.length < 2 || tm.length > 3) E(id, 'dev sum needs "terms": 2 or 3 values'); if (d.result == null) E(id, 'dev sum needs "result"');
          const lb = [].concat(d.labels ?? []), one = (v, i) => { const a = pair(v, 'term ' + (i + 1)); return { value: String(a[0]), label: a[1] != null ? String(a[1]) : lb[i] != null ? String(lb[i]) : '' }; };
          dev.terms = tm.map(one); dev.result = one(d.result, tm.length); dev.ops = [].concat(d.op ?? d.ops ?? '+').map(o => ({ '-': '-', '−': '-', '–': '-', '+': '+', 'x': 'x', '×': 'x', '*': 'x' })[o] || unknown(id, 'sum sign', o, ['+', '-', 'x'])); }
        if (kind === 'pipes') { const fr = d.from; if (!Array.isArray(fr) || fr.length !== 2) E(id, 'dev pipes needs "from": two sources (text or ["label", "value"])'); if (!d.to) E(id, 'dev pipes needs "to" (the text on the pot)');
          dev.from = fr.map((v, i) => { const a = pair(v, 'source ' + (i + 1)); return { label: String(a[0]), value: a[1] != null ? String(a[1]) : '' }; }); dev.to = String(d.to); }
      }
    }
    if (shot.cam != null && !CAMS.includes(shot.cam)) unknown(id, 'cam', shot.cam, CAMS);
    const labels = shot.labels == null ? [] : [].concat(shot.labels).map(String);
    // hook: an opening shot (paper_fx sets it on the shots of the first 30 s): people rise onto the stage, things drop in, words pop
    // one after another, the camera pushes harder; punchT: seconds of a quick push-in on a word ("punch" anchor, resolved by paper_fx)
    return { id, layout, sets, who, props, words, dev, labels, q: shot.q ?? null, busy: words.length > 0 || !!dev,
      hook: !!shot.hook, enter: shot.enter !== false, punchT: typeof shot.punchT === 'number' ? shot.punchT : null };
  }
  P.checkShot = (shot, film) => { checkFilm(film); check(shot, film); };
  // every problem of a shots.json as [{id, error}] (empty = fine)
  P.checkShots = doc => {
    const out = []; try { checkFilm(doc.film); } catch (e) { out.push({ id: 'film', error: e.message }); return out; }
    const seen = new Set();
    for (const s of doc.shots || []) { try { check(s, doc.film); if (seen.has(s.id)) E(s.id, 'the id appears twice'); seen.add(s.id); plan(check(s, doc.film), doc.film); } catch (e) { out.push({ id: (s && s.id) || '?', error: e.message }); } }
    return out;
  };

  // ---------- actors
  function finishActor(a) {   // pose object, what the hands hold
    const d = POSES[a.pose]; let q = Object.assign({}, typeof d.p === 'function' ? d.p() : d.p);
    if (d.sit) q = Object.assign({}, LEGS[a.seat || 'low'], q);
    a.hold_ = null; a.holdF_ = null;
    if (d.ride) { a.hold = null; a.autoSeat = true; a.seat = 'bike'; }
    if (d.phone && !a.hold) a.hold = { kind: 'phone', args: [] };
    if (a.hold) { const k = a.hold.kind, h = Object.assign({ kind: k }, HOLD[k].o, HOLD[k].arg ? HOLD[k].arg(a.hold.args) : {}), hang = HANG.includes(a.pose);
      if (k === 'cane') { if (hang) q.armN = [22, 48]; a.hold_ = h; }
      else if (q.handN === 'chin') { q.armF = [16, 86]; q.handF = null; a.holdF_ = h; }
      else { if (q.handN === 'knee' || hang) { q.handN = null; q.armN = d.sit ? [18, 76] : [10, 88]; if (a.pose !== 'walk') q.handF = 'handN'; if (d.sit) q.head = (q.head || 0) + 8; } a.hold_ = h; }
      if (d.phone && k === 'phone') Object.assign(h, { scale: 0.72, dy: -24, tilt: 6 }); }
    a.q = q; a.turn = a.turn ?? -0.35; return a;
  }
  // arguments of P.puppet for an actor at this moment (dyn: years passed, reaction, time)
  function puppetArgs(S, a, dyn) {
    let who = P.people[a.preset](a.age + (dyn.years || 0), a.look); if (a.seat === 'bike') who = Object.assign({}, who, { hat: 'helmet' });
    let emotion = dyn.react > 0 && S.dev && S.dev.react ? [a.emo, S.dev.react, dyn.react] : a.emo;
    if (a.then && a.then.t != null && dyn.t != null && dyn.t > a.then.t) emotion = [a.emo, a.then.emo, ease(clamp((dyn.t - a.then.t) / 0.35))];
    return { who, scale: a.scale, facing: a.facing, pose: a.q, emotion, t: dyn.t == null ? undefined : dyn.t, seed: a.seed, turn: a.turn, look: 0.35, hold: a.hold_ && a.hold_.ring && dyn.t != null ? Object.assign({}, a.hold_, { t: dyn.t }) : a.hold_, holdF: a.holdF_ };
  }
  // hook shots: a puppet is pushed up onto the stage from below (staggered, with a small overshoot), as in a paper theatre
  const rise = (S, a, dyn) => S.hook && S.enter && dyn.anim ? (1 - back(clamp((dyn.t - 0.05 - 0.14 * (a.seed % 3)) / 0.5))) * 620 : 0;
  const measure = (S, a) => P.puppet(MC, a.x, a.y, puppetArgs(S, a, { years: S.dev && S.dev.kind === 'years' ? S.dev.delta * S.dev.still : 0, react: 1 }));
  function seat(c, a) { if (a.seat === 'bike') P.props.motorbike(c, a.x + a.facing * 85 * a.scale, a.y, 1.9 * a.scale, { flip: a.facing < 0, color: [PAL.terracotta, PAL.moss, PAL.blue][a.seed % 3] });
    else if (a.seat === 'chair') P.props.chair(c, a.x, a.y, a.scale, { flip: a.facing < 0 }); else P.props.stool(c, a.x, a.y, a.scale, { color: a.seed % 2 ? PAL.terracotta : PAL.blue }); }
  // who stands where on a stage set
  function placeActors(S, list, setName) {
    const sd = SETS[setName], used = new Set(list.map(a => a.slot).filter(Boolean));
    const acts = list.map(a => {
      const d = POSES[a.pose]; let name = a.slot;
      if (!name && d.ride && sd.slots.arrive) name = 'arrive';
      if (!name) { const pool = (d.sit ? sd.sit : []).concat(sd.stand); name = pool.find(n => !used.has(n)) || pool[0]; used.add(name); }
      const sl = sd.slots[name];
      return Object.assign({}, a, { slot: name, x: sl.x, y: sl.y ?? sd.y, z: sl.z ?? ZF, scale: sl.scale ?? 0.95, behind: !!sl.behind, slotFacing: sl.facing,
        seat: d.sit ? (sl.seat || (d.sit === 'chair' ? 'chair' : 'low')) : null, autoSeat: !!d.sit && (sl.autoSeat || !sl.seat) });
    });
    acts.forEach(a => { if (a.facing == null) { const o = acts.filter(b => b !== a);
      a.facing = a.slotFacing || (o.length ? (o.reduce((s, b) => s + b.x, 0) / o.length >= a.x ? 1 : -1) : a.x <= 1150 ? 1 : -1); } finishActor(a); });
    return acts;
  }
  // screen boxes of an actor: the face (words and devices must not touch it) and the body
  function boxes(S, a, cam, dx = 0) {
    const m = measure(S, a), zs = ZS(cam.zoom || 1, a.z), hd = P.project(cam, a.z, m.head[0], m.head[1]), tp = P.project(cam, a.z, m.top[0], m.top[1]), ft = P.project(cam, a.z, a.x, a.y);
    const r = 64 * 1.2 * a.scale * zs, hn = P.project(cam, a.z, m.handN[0], m.handN[1]);
    return { head: [hd[0] + dx, hd[1]], r, face: { x: hd[0] + dx - r * 1.05, y: hd[1] - r * 1.2, w: r * 2.1, h: r * 2.3 },
      body: { x: Math.min(hd[0], ft[0]) + dx - 100 * a.scale * zs, y: tp[1], w: Math.abs(hd[0] - ft[0]) + 200 * a.scale * zs, h: Math.max(60, Math.min(ft[1], H) - tp[1]) },
      hand: a.hold_ ? { x: hn[0] + dx - 70 * zs, y: hn[1] - 110 * zs, w: 140 * zs, h: 150 * zs } : null };
  }

  // ---------- words: measuring, placing (a small search over the free picture), drawing
  function wordBox(wd, size) {
    const st = wd.style; let lines = [wd.text];
    const wt = st === 'tag' ? 700 : st === 'slip' || st === 'head' ? 800 : 600, serif = st === 'slip' || st === 'head', tw = s => textW(MC, s, size, wt, serif);
    if (tw(wd.text) > (st === 'head' ? 1100 : 640) && wd.text.includes(' ')) {   // long text: two balanced lines
      const ws = wd.text.split(' '); let best = 1, bd = 1e9;
      for (let i = 1; i < ws.length; i++) { const d = Math.abs(tw(ws.slice(0, i).join(' ')) - tw(ws.slice(i).join(' '))); if (d < bd) { bd = d; best = i; } }
      lines = [ws.slice(0, best).join(' '), ws.slice(best).join(' ')];
    }
    const mw = Math.max(...lines.map(tw)), n = lines.length;
    if (st === 'tag') return { lines, w: mw + size * 1.5, h: size * (0.7 + 1.2 * n) };
    if (st === 'slip') return { lines, w: mw + size * 1.5, h: size * (0.55 + 1.15 * n) };
    if (st === 'head') return { lines, w: mw + size * 1.2, h: size * (0.5 + 1.12 * n) };
    return { lines, w: mw + size * 1.8, h: size * (0.55 + 1.2 * n) };
  }
  const hit = (a, b) => { const w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y); return w > 0 && h > 0 ? w * h : 0; };
  // hard: boxes a word must not touch; soft: [{box, w}] better avoided; aim(i, wd) -> the point a word would like to be at
  function placeWords(S, words, hard, soft, aim) {
    return words.map((wd, i) => {
      let size = wd.size || WSTYLE[wd.style], best = null, m = null;
      for (let tr = 0; tr < 5; tr++) {
        m = wordBox(wd, size); const [px, py] = aim(i, wd, m);
        if (Array.isArray(wd.pos)) { best = { x: wd.pos[0], y: wd.pos[1], bad: 0 }; break; }
        best = null;
        const x0 = 62 + m.w / 2, x1 = W - 62 - m.w / 2, y0 = 70 + m.h / 2, y1 = LOW - m.h / 2;
        for (let y = y0; y <= Math.max(y0, y1); y += 24) for (let x = x0 <= x1 ? x0 : W / 2; x <= Math.max(x0, x1); x += 28) {
          const ry = m.w * 0.035, b = { x: x - m.w / 2 - 14, y: y - m.h / 2 - 12 - ry, w: m.w + 28, h: m.h + 24 + 2 * ry }; let bad = 0, cost = 0;
          for (const hb of hard) bad += hit(b, hb);
          for (const sb of soft) cost += hit(b, sb.box) / (b.w * b.h) * sb.w;
          const sx = ['left', 'right', 'center'].includes(wd.pos), sy = wd.pos === 'top' || wd.pos === 'bottom';   // a side asked for in the shot is kept unless a face is there
          cost += bad * 10 + Math.abs(y - py) * (sy ? 1.2 : wd.by ? 0.5 : 0.3) + Math.abs(x - px) * (sx ? 1.2 : wd.by ? 0.3 : 0.1);
          if (!best || cost < best.cost) best = { x, y, bad, cost };
          if (x0 > x1) break;
        }
        if (!best.bad || size <= 50) break;
        size *= 0.9;
      }
      hard.push({ x: best.x - m.w / 2 - 10, y: best.y - m.h / 2 - 10 - m.w * 0.035, w: m.w + 20, h: m.h + 20 + m.w * 0.07 });
      return Object.assign({}, wd, m, { x: best.x, y: best.y, size, deg: wd.style === 'head' ? 0 : [-2.5, 2, -1.5, 2.5][i % 4], seed: 710 + i * 20 });
    });
  }
  function drawWord(c, S, w, p, st, t) {
    if (p <= 0) return; const ac = ACCENT[(S.film && S.film.accent) || 'indigo'], k0 = P.SH.k, n = w.lines.length, lh = w.size * 1.2;
    const from = w.from ? [w.from[0], w.from[1]] : null;
    if (w.style === 'tag') { P.tag(c, w.text, w.x, w.y, { p, size: w.size, lines: w.lines, strike: st, deg: w.deg, from, seed: w.seed, droop: w.deg * 0.5, sdeg: -w.deg * 1.6, time: t || 0 }); return; }
    const pp = Math.min(1, p), s = 0.55 + 0.45 * p;
    at(c, w.x, w.y + (1 - pp) * 60, w.deg, s, () => {
      P.SH.k = k0 * 1.4;
      if (w.style === 'slip') { piece(c, rrect(-w.w / 2, -w.h / 2, w.w, w.h, 6), PAL.paper, { seed: w.seed, lift: 1.8 }); piece(c, rect(-w.w / 2, -w.h / 2, w.w, 14), ac.c, { seed: w.seed + 1, lift: 0, wob: 0.8 });
        w.lines.forEach((s2, i) => text(c, s2, 0, (i - (n - 1) / 2) * w.size * 1.15 + w.size * 0.42, { size: w.size, font: 'serif', weight: 800, color: PAL.ink })); }
      else if (w.style === 'head') { piece(c, rrect(-w.w / 2, -w.h / 2, w.w, w.h, 18), PAL.paper, { seed: w.seed, lift: 2 });
        piece(c, rect(-w.w / 2 + 26, w.h / 2 - 20, w.w - 52, 8), ac.c, { seed: w.seed + 1, lift: 0, wob: 1 });
        w.lines.forEach((s2, i) => text(c, s2, 0, (i - (n - 1) / 2) * w.size * 1.12 + w.size * 0.3, { size: w.size, font: 'serif', weight: 800, color: PAL.ink, cut: true })); }
      else { const lab = w.style === 'label'; piece(c, rrect(-w.w / 2, -w.h / 2, w.w, w.h, 10), lab ? ac.c : PAL.paper, { seed: w.seed, lift: 1.6 });
        w.lines.forEach((s2, i) => text(c, s2, 0, (i - (n - 1) / 2) * lh + w.size * 0.36, { size: w.size, weight: 600, color: lab ? ac.ink : PAL.ink })); }
      P.SH.k = k0; P.strike(c, w.w, w.size, st, { seed: w.seed, deg: -w.deg * 1.6, color: w.style === 'label' && ac.c === PAL.terracotta ? PAL.indigo : PAL.terracotta });
    });
    P.SH.k = k0;
  }

  // ---------- devices: where they sit (geometry G, found per layout) and how they are drawn at progress p
  const DSIZE = { flip: [460, 440], cover: [460, 440], gauge: [250, 510], years: [300, 470], tabs: [0, 0] };
  // pick the candidate centre that touches the actors least
  function spot(cands, bx, w, h, yTop) {
    let best = null;
    for (const cx of cands) { const b = { x: cx - w / 2, y: yTop, w, h }; let cost = 0; for (const a of bx) cost += hit(b, a.face) * 6 + hit(b, a.body) + (a.hand ? hit(b, a.hand) * 3 : 0);
      if (!best || cost < best.cost - 1) best = { cx, cost, box: b }; }
    return best;
  }
  // a calendar block (anchored top centre at cx, top) with its pile of torn pages and the line under it
  function yearsG(D, cx, top, s) {
    const h = (D.numbers ? 256 : 462) * s;
    return { list: [{ x: cx, y: top, s, side: cx > 960 ? -1 : 1, deg: cx > 960 ? 2 : -2 }], sub: [cx, top + h + 56], box: { x: cx - 150 * s, y: top - 10, w: 300 * s, h: h + (D.sub ? 118 : 20) } };
  }
  function devGeom(S, bx, cands, o = {}) {
    const D = S.dev, k = D.kind;
    if (k === 'tabs') { const s = o.tabS || 0.75, step = 190 * s, wd = (D.n - 1) * step + 168 * s, sp = spot(cands, bx, wd, 250, 40); const cx = clamp(sp.cx, 90 + wd / 2, W - 90 - wd / 2);
      return { x0: cx - (D.n - 1) * step / 2, step, y: 70 + 100 * s, s, box: { x: cx - wd / 2, y: 40, w: wd, h: 80 + 200 * s } }; }
    if (k === 'gauge') { const s = 0.88, sp = spot(cands, bx, 250, 510, FEET - 510); return { list: [{ x: sp.cx, y: FEET - 6, s }], box: sp.box }; }
    if (k === 'years') { const s = D.numbers ? 1.6 : 1.25, g = yearsG(D, 0, 110, s), sp = spot(cands, bx, g.box.w, g.box.h, 100); return yearsG(D, sp.cx, 110, s); }
    const sp = spot(cands, bx, 540, 490, 130); return { cx: sp.cx, cy: 440, w: 470, h: 320, deg: sp.cx > 960 ? 2 : -2, box: sp.box };
  }
  function drawDev(c, S, dyn) {
    const D = S.dev, G = S.plan.dev, ac = ACCENT[(S.film && S.film.accent) || 'indigo'], p = dyn.p, t = dyn.t ?? 0, drop = (1 - easeOut(dyn.pin)) * -1000;
    if (FIG[D.kind]) at(c, G.cx, G.cy + drop, 0, G.s || 1, () => FIG[D.kind].draw(c, p, D, ac, dyn.t));
    else if (D.kind === 'flip') at(c, G.cx, G.cy + drop, G.deg || 0, G.s || 1, () => D.from
      ? P.swapCard(c, 0, 0, G.w, G.h, p, { title: D.title, from: D.from, to: D.to })
      : P.flipCard(c, 0, 0, G.w, G.h, p, { title: D.title, value: D.to.value, unit: D.to.unit, pre: D.to.pre, medium: D.to.medium, note: D.note, cover: '?', coverColor: ac.c === PAL.terracotta ? PAL.indigo : ac.c }));
    else if (D.kind === 'cover') { if (G.flat) at(c, G.cx, G.cy + drop, G.deg || 0, G.s || 1, () => P.flipCard(c, 0, 0, G.w, G.h, 0, { title: D.title, cover: D.cover }));
      else at(c, G.cx, 0, 0, 1, () => P.coverCard(c, 0, G.cy, G.w * (G.s || 1), G.h * (G.s || 1), p, { title: D.title, cover: D.cover, t })); }
    else if (D.kind === 'gauge') G.list.forEach((g, i) => P.gaugeAt(c, g.x, g.y + drop, D.values[i], p, { s: g.s, label: D.labels[i], t, markColor: ac.c === PAL.terracotta ? PAL.indigo : ac.c }));
    else if (D.kind === 'years') { G.list.forEach(g => { if (D.numbers) P.yearCounter(c, g.x, g.y + drop, g.s, { from: D.from, to: D.to, p, top: D.top || 'NĂM' });
        else { P.calBlock(c, g.x, g.y + drop, g.s, g.deg, { top: D.top || 'NĂM' }); if (dyn.pin >= 1) P.flyPages(c, g.x, g.y, g.s, D.pages, p, g.side); } });
      if (G.sub && D.sub) P.plaque(c, D.sub, G.sub[0], G.sub[1] + drop, { size: 48, color: ac.c, ink: ac.ink, lift: 1.8, deg: -1 }); }
    else if (D.kind === 'tabs') for (let i = D.n - 1; i >= 0; i--) { const tp = dyn.anim ? clamp((t - (D.t + i * 0.2)) / 0.55) : 1, lit = D.lit === i + 1 ? (dyn.anim ? P.seg(t, D.t + D.dur, D.t + D.dur + 0.4) : 1) : 0;
      P.tab(c, G.x0 + i * G.step, G.y + 14 * lit, i + 1, { s: G.s * (1 + 0.15 * lit), lit, p: tp, deg: dyn.anim ? Math.sin(t * 1.5 + i * 1.3) * 1.6 : [1.2, -1, 0.8, -1.4, 1, -0.6][i] }); }
  }

  // ---------- layout: stage and close (a set with a camera)
  function planStage(S) {
    const close = S.layout === 'close', setName = S.sets[0], acts = setName ? placeActors(S, S.who, setName) : [], n = acts.length; let cam, Z;
    if (!n) cam = { x: 0, y: 64, zoom: 1.04 };
    else if (close) {
      const ms = acts.map(a => measure(S, a)), F = [ms.reduce((s, m) => s + m.head[0], 0) / n, ms.reduce((s, m) => s + m.head[1], 0) / n + 36];
      const xs = ms.map(m => m.head[0]), dx = Math.max(...xs) - Math.min(...xs); Z = n === 1 ? 2.1 : clamp(1 + (640 / Math.max(dx, 200) - 1) / 1.04, 1.4, 2.1);
      const zs = ZS(Z, ZF), T = [n === 1 && S.busy ? (acts[0].facing > 0 ? 640 : 1280) : 960, 400];
      cam = { x: ((F[0] - 960) - (T[0] - 960) / zs) / PAR(ZF), y: ((F[1] - 540) - (T[1] - 540) / zs) / PAR(ZF), zoom: Z };
    } else {
      const xs = acts.map(a => a.x), spread = Math.max(...xs) - Math.min(...xs), cx = (Math.max(...xs) + Math.min(...xs)) / 2, fy = Math.max(...acts.map(a => a.z === ZF ? a.y : 0)) || SETS[setName].y;
      Z = S.dev && S.dev.kind === 'tabs' ? 1.0 : n === 1 ? 1.2 : spread < 420 ? 1.2 : spread < 620 ? 1.12 : 1.04;
      const zs = ZS(Z, ZF), Tx = n === 1 && S.busy ? (acts[0].facing > 0 ? 620 : 1300) : S.dev && S.dev.kind !== 'tabs' ? 700 : 960;
      cam = { x: clamp(((cx - 960) - (Tx - 960) / zs) / PAR(ZF), -270, 300), y: ((fy - 540) - (FEET - 540) / zs) / PAR(ZF), zoom: Z };
    }
    const bx = acts.map(a => boxes(S, a, cam)), pl = { cam, acts, bx, hard: bx.map(b => b.face), soft: bx.map(b => ({ box: b.body, w: 600 })).concat(bx.filter(b => b.hand).map(b => ({ box: b.hand, w: 700 }))) };
    for (const [z, x, y, w, h] of (setName && SETS[setName].signs) || []) { const a = P.project(cam, z, x, y), b = P.project(cam, z, x + w, y + h); pl.soft.push({ box: { x: a[0], y: a[1], w: b[0] - a[0], h: b[1] - a[1] }, w: 800 }); }
    if (S.dev) { pl.dev = devGeom(S, bx, [1540, 380, 960]); pl.hard.push(pl.dev.box); }
    return pl;
  }
  function planClosePlain(S) {   // close without a set: big figures in front of paper panels
    const n = S.who.length, cam = { x: 0, y: 0, zoom: 1 };
    const acts = S.who.map((a, i) => finishActor(Object.assign({}, a, { x: n === 1 ? (S.busy ? ((a.facing ?? 1) > 0 ? 640 : 1280) : 960) : [540, 1380][i], y: 1700, z: ZF, scale: 2.3, facing: a.facing ?? (n === 1 ? 1 : i ? -1 : 1), seat: null })));
    const bx = acts.map(a => boxes(S, a, cam)), pl = { cam, acts, bx, plain: true, hard: bx.map(b => b.face), soft: bx.map(b => ({ box: b.body, w: 260 })) };
    if (S.dev) { pl.dev = devGeom(S, bx, [1480, 440, 960]); pl.hard.push(pl.dev.box); }
    return pl;
  }
  function drawStage(c, S, dyn, o, L) {
    const pl = S.plan, sd = SETS[S.sets[0]];
    if (o.only === 3) return;
    if (pl.plain) {
      L(0, () => { piece(c, rect(-400, -300, 2720, 1700), '#EADBBD', { lift: 0, seed: 1 });
        pl.acts.forEach((a, i) => piece(c, rrect(a.x - 400, 90, 800, 1500, 46), ['#D9B98A', '#B9C2A2'][(i + a.seed) % 2], { seed: 10 + i, lift: 1.4 })); });
      L(1, () => pl.acts.forEach(a => P.puppet(c, a.x, a.y + rise(S, a, dyn), puppetArgs(S, a, dyn))));
      return;
    }
    const cam = dyn.drift ? { x: pl.cam.x, y: pl.cam.y, zoom: pl.cam.zoom * (1 + 0.035 * dyn.drift) } : pl.cam;
    const put = (c2, list) => list.forEach(a => { if (a.autoSeat) seat(c2, a); P.puppet(c2, a.x, a.y + rise(S, a, dyn), puppetArgs(S, a, dyn)); });
    P.zOnly = o.only == null ? null : z => bucket(z) === o.only;
    P.sets[S.sets[0]](c, dyn.t ?? 2, cam, c2 => {
      for (const p of S.props) { const sl = p.at && sd.slots[p.at], x = sl ? sl.x : p.at && !isNaN(+p.at) ? +p.at : sd.slots.right.x + 170; FLOOR[p.kind](c2, x, (sl && sl.y) || sd.y, 0.95, p.args); }
      put(c2, pl.acts.filter(a => !a.behind));
    }, Object.assign({}, sd.opts, { behind: c2 => put(c2, pl.acts.filter(a => a.behind)) }));
    P.zOnly = null;
  }

  // ---------- layout: split (two half-stages, one character each)
  function planSplit(S) {
    const mid = W / 2, halves = [0, 1].map(i => {
      const w = S.who[i], setName = S.sets[i] || null, tx = S.dev ? [300, 1620][i] : [480, 1440][i];
      if (!setName) { const a = w ? finishActor(Object.assign({}, w, { x: tx, y: FEET, z: ZF, scale: 1.0, facing: w.facing ?? (i ? -1 : 1), seat: POSES[w.pose].sit ? (POSES[w.pose].sit === 'chair' ? 'chair' : 'low') : null, autoSeat: !!POSES[w.pose].sit })) : null;
        return { set: null, cam: { x: 0, y: 0, zoom: 1 }, dx: 0, acts: a ? [a] : [] }; }
      const sd = SETS[setName]; let acts = [];
      if (w) { const pick = w.slot || (POSES[w.pose].sit && sd.sit[0]) || (S.sets[0] === S.sets[1] ? sd.stand[i] || sd.stand[0] : sd.stand[0]);
        acts = placeActors(S, [Object.assign({}, w, { slot: pick, facing: w.facing ?? (SETS[setName].slots[pick].behind ? null : i ? -1 : 1) })], setName); }
      const a = acts[0], fy = a && a.z === ZF ? a.y : sd.y, cam = { x: 0, y: (fy - FEET) / PAR(ZF), zoom: 1 };
      const px = a ? P.project(cam, a.z, a.x, a.y)[0] : [760, 1160][i];
      return { set: setName, cam, dx: tx - px, acts };
    });
    const bx = []; halves.forEach(h => h.acts.forEach(a => bx.push(boxes(S, a, h.cam, h.dx))));
    const pl = { halves, mid, bx, hard: bx.map(b => b.face), soft: bx.map(b => ({ box: b.body, w: 260 })) };
    if (S.dev) { const D = S.dev;
      if (D.kind === 'gauge') pl.dev = { list: [{ x: 640, y: FEET - 6, s: 0.88 }, { x: 1280, y: FEET - 6, s: 0.88 }], box: { x: 520, y: FEET - 510, w: 880, h: 510 } };
      else if (D.kind === 'years') { const h = D.numbers ? 256 : 462; pl.dev = { list: [{ x: 800, y: 176, s: 1, side: -1, deg: -2 }, { x: 1120, y: 176, s: 1, side: 1, deg: 2 }], sub: [960, 176 + h + 56], box: { x: 660, y: 166, w: 600, h: h + (D.sub ? 118 : 20) } }; }
      else if (D.kind === 'tabs') pl.dev = devGeom(S, [], [960]);
      else pl.dev = { cx: 960, cy: 520, w: 440, h: 300, deg: 0, box: { x: 700, y: 250, w: 520, h: 440 } };
      pl.hard.push(pl.dev.box); }
    pl.labels = S.labels.slice(0, 2).map((s, i) => ({ text: s, x: [480, 1440][i] + (S.dev && S.dev.kind === 'tabs' ? [-160, 160][i] : 0), y: 128, deg: i ? 1.5 : -1.5 }));
    pl.labels.forEach(l => pl.hard.push({ x: l.x - textW(MC, l.text, 50) / 2 - 60, y: l.y - 54, w: textW(MC, l.text, 50) + 120, h: 108 }));
    return pl;
  }
  function drawSplit(c, S, dyn, o, L) {
    const pl = S.plan; if (o.only === 3) return;
    const plain = (c2, i) => { const col = [['#EBD3A6', '#C9B08A'], ['#BFCBC0', '#9FA896']][i];
      L(0, () => { piece(c2, rect(i ? pl.mid - 60 : -500, -400, 1500, 1900), col[0], { lift: 0, seed: i + 1 }); piece(c2, rect(i ? pl.mid - 60 : -500, FEET - 220, 1500, 26), shade(col[0], -0.12), { lift: 0.6, seed: i + 3 });
        piece(c2, rect(i ? pl.mid - 60 : -500, FEET - 90, 1500, 900), col[1], { lift: 1.4, seed: i + 5 }); });
      L(1, () => pl.halves[i].acts.forEach(a => { if (a.autoSeat) seat(c2, a); P.puppet(c2, a.x, a.y + rise(S, a, dyn), puppetArgs(S, a, dyn)); })); };
    const half = i => { const h = pl.halves[i]; if (!h.set) return { draw: c2 => plain(c2, i) };
      const put = (c2, list) => list.forEach(a => { if (a.autoSeat) seat(c2, a); P.puppet(c2, a.x, a.y + rise(S, a, dyn), puppetArgs(S, a, dyn)); });
      return { set: h.set, cam: h.cam, dx: h.dx, actors: c2 => put(c2, h.acts.filter(a => !a.behind)), opts: Object.assign({}, SETS[h.set].opts, { behind: c2 => put(c2, h.acts.filter(a => a.behind)) }) }; };
    P.zOnly = o.only == null ? null : z => bucket(z) === o.only;
    P.splitSets(c, dyn.t ?? 2, { mid: pl.mid, left: half(0), right: half(1), divider: 0 });
    P.zOnly = null;
    L(2, () => P.divider(c, pl.mid, dyn.anim ? clamp((dyn.t + 0.4) / 0.8) : 1));
  }

  // ---------- layout: table (things lying on the tabletop, seen from above)
  function planTable(S) {
    const main = S.props.map((p, i) => ({ p, i })).filter(e => TPROP[e.p.kind]), acc = S.props.filter(p => TACC.includes(p.kind)), D = S.dev;
    if (!main.length && !D) ['envelope:LƯƠNG HƯU', 'booklet', 'notes'].forEach((s, i) => main.push({ p: parseProp(S.id, s), i }));
    const cells = main.map(e => ({ kind: e.p.kind, args: e.p.args, def: TPROP[e.p.kind] }));
    if (D && FIG[D.kind]) cells.push({ dev: true, def: FIG[D.kind].size(D) });
    else if (D && D.kind !== 'tabs') cells.push({ dev: true, def: { flip: { w: 410, h: 450 }, cover: { w: 410, h: 450 }, gauge: { w: 250, h: 600 }, years: { w: 260, h: (D.numbers ? 256 : 462) + (D.sub ? 70 : 0) } }[D.kind] });
    const cup = acc.some(p => p.kind === 'teacup'), n = cells.length, x0 = cup ? 400 : 180, x1 = 1740, cw = (x1 - x0) / Math.max(1, n), top = D && D.kind === 'tabs' ? 300 : 96;
    // words with `on` sit under their thing: the things move up to leave them a band, so no printed title is covered
    const band = Math.max(0, ...S.words.filter(w => w.on && cells[+w.on - 1]).map(w => wordBox(w, w.size || WSTYLE[w.style]).h + 22));
    const pl = { cam: { x: 0, y: 0, zoom: 1 }, cells, acc: [], hard: [], soft: [] }, cy0 = (top + LOW - 10 - band) / 2, maxH = LOW - 30 - top - band;
    cells.forEach((cl, i) => {
      const d = cl.def, s = Math.min(cw * 0.82 / d.w, Math.min(maxH, 600) / d.h, cl.dev ? (D.kind === 'years' ? 2.1 : D.kind === 'gauge' ? 0.9 : FIG[D.kind] ? 1 : 1.15) : d.max);
      Object.assign(cl, { s, cx: x0 + cw * (i + 0.5), cy: cy0 + (n > 1 ? (i % 2 ? 16 : -16) : 0), deg: [-5, 4, -3, 5, -4, 3][i % 6] * (cl.kind === 'calendar' || cl.dev ? 0.6 : 1) });
      cl.box = { x: cl.cx - d.w * s / 2, y: cl.cy - d.h * s / 2, w: d.w * s, h: d.h * s };
      if (cl.dev) { const b = cl.box; pl.hard.push(b);
        if (FIG[D.kind]) pl.dev = { cx: cl.cx, cy: cl.cy, s, box: b };
        else if (D.kind === 'flip' || D.kind === 'cover') pl.dev = { cx: cl.cx, cy: cl.cy + 60 * s, w: 410, h: 300, s, deg: cl.deg * 0.5, flat: true, box: b };
        else if (D.kind === 'gauge') pl.dev = { list: [{ x: cl.cx, y: cl.cy + 300 * s - 10, s }], box: b };
        else pl.dev = Object.assign(yearsG(D, cl.cx, b.y, s), { box: b });
      } else pl.soft.push({ box: cl.box, w: 900 });
    });
    if (D && D.kind === 'tabs') { pl.dev = devGeom(S, [], [960], { tabS: 0.9 }); pl.hard.push(pl.dev.box); }
    for (const p of acc) {
      if (p.kind === 'teacup') { pl.acc.push({ kind: 'teacup', x: 214, y: 742, s: 1.4 }); pl.soft.push({ box: { x: 100, y: 630, w: 250, h: 230 }, w: 600 }); }
      if (p.kind === 'pencil') { pl.acc.push({ kind: 'pencil', x: 1600, y: 826, deg: -8 }); pl.soft.push({ box: { x: 1420, y: 790, w: 340, h: 70 }, w: 400 }); }
      if (p.kind === 'hand') { const k = clamp((+p.args[0] || n) - 1, 0, Math.max(0, n - 1)), cl = cells[k]; if (cl) { cl.hand = true; const hx = cl.cx + cl.box.w * 0.34, hy = Math.min(cl.box.y + cl.box.h + 4, 800);
        pl.acc.push({ kind: 'hand', x: hx, y: hy, deg: -12 }); pl.hard.push({ x: hx - 90, y: hy - 110, w: 180, h: 240 }); pl.soft.push({ box: { x: hx - 120, y: hy, w: 280, h: 300 }, w: 700 }); } }
    }
    return pl;
  }
  function drawTable(c, S, dyn, o, L) {
    const pl = S.plan; if (o.only === 3) return;
    P.zOnly = o.only == null ? null : z => bucket(z) === o.only;
    P.sets.table(c, dyn.t ?? 2, pl.cam, c2 => { pl.cells.forEach((cl, i) => { if (!cl.dev) cl.def.draw(c2, cl.cx, cl.cy - (S.hook && S.enter && dyn.anim ? (1 - back(clamp((dyn.t - 0.05 - 0.16 * i) / 0.45))) * 1000 : 0), cl.s, cl.deg, cl.args, dyn.t ?? undefined); });
      for (const a of pl.acc) { if (a.kind === 'teacup') P.props.teacup(c2, a.x, a.y, a.s); if (a.kind === 'pencil') P.pencil(c2, a.x, a.y, a.deg); } },
      { hide: { envelope: true, booklet: true, notes: true, calendar: true, cup: true } });
    P.zOnly = null;
    L(2, () => { for (const a of pl.acc) if (a.kind === 'hand') P.hand(c, a.x, a.y, a.deg, 1.15); });
  }

  // ---------- layout: board (large words and figures, an optional small character)
  function planBoard(S) {
    const a0 = S.who[0], D = S.dev, pl = { acts: [], hard: [], soft: [], words: [], figs: [] }; let side = 1;
    if (a0) { side = a0.slot === 'left' ? -1 : 1; const d = POSES[a0.pose];
      pl.acts.push(finishActor(Object.assign({}, a0, { x: side > 0 ? 1570 : 350, y: FEET, z: ZF, scale: 1.2, facing: a0.facing ?? -side, seat: d.sit ? (d.sit === 'chair' ? 'chair' : 'low') : null, autoSeat: !!d.sit }))); }
    const X0 = a0 && side < 0 ? 640 : 150, X1 = a0 && side > 0 ? 1280 : 1770, tabs = D && D.kind === 'tabs', Y0 = tabs ? 330 : 92, Y1 = LOW - 6;
    // items of the stacks
    const wItem = (wd, i) => { const size = wd.size || WSTYLE[wd.style], m = wordBox(wd, size); return { w: m.w, h: m.h, word: Object.assign({}, wd, m, { size, deg: wd.style === 'head' ? 0 : [-2, 1.5, -1.5][i % 3], seed: 710 + i * 20 }) }; };
    const words = S.words.map(wItem), figs = S.props.filter(p => TPROP[p.kind]);
    const ys = D && D.numbers ? 1.9 : 1.3;
    const devItem = D && FIG[D.kind] ? Object.assign({ dev: true }, FIG[D.kind].size(D)) : D && !tabs ? { dev: true, w: { flip: 620, cover: 560, gauge: 280, years: 420 }[D.kind], h: { flip: D.title ? 520 : 410, cover: D.title ? 480 : 370, gauge: 600, years: (D.numbers ? 256 : 462) * ys + (D.sub ? 110 : 0) }[D.kind] } : null;
    const fh = Math.max(300, ...figs.map(p => TPROP[p.kind].bh || 0)), figItem = figs.length ? { figs, w: figs.reduce((s, p) => s + TPROP[p.kind].w * (fh / TPROP[p.kind].h) + 50, 0), h: fh + 20 } : null;
    let cols;
    if (devItem && words.length && !a0 && !FIG[D.kind]) { const mx = X0 + (X1 - X0) * 0.46; cols = [{ x0: X0, x1: mx, items: [devItem] }, { x0: mx + 30, x1: X1, items: words.concat(figItem || []) }]; }
    else cols = [{ x0: X0, x1: X1, items: words.slice(0, 1).concat(devItem || [], figItem || [], words.slice(1)) }];
    for (const col of cols) {
      const cw = col.x1 - col.x0, gap = 40, tot = col.items.reduce((s, it) => s + it.h, 0) + gap * (col.items.length - 1), k = Math.min(1, (Y1 - Y0) / Math.max(1, tot));
      let y = Y0 + ((Y1 - Y0) - tot * k) / 2; const cx = (col.x0 + col.x1) / 2;
      for (const it of col.items) { const s = Math.min(k, cw / it.w), h = it.h * k, cy = y + h / 2; y += h + gap * k;
        if (it.word) { const wd = it.word, m = wordBox(wd, wd.size * s); pl.words.push(Object.assign({}, wd, m, { size: wd.size * s, x: cx, y: cy })); }
        else if (it.figs) { let x = cx - it.w * s / 2; it.figs.forEach((p, i) => { const d = TPROP[p.kind], fs = fh / d.h * s, fw = d.w * fs + 50 * s; pl.figs.push({ p, x: x + fw / 2, y: cy, s: fs, deg: [-4, 3, -2, 4][i % 4] }); x += fw; }); }
        else { const b = { x: cx - it.w * s / 2, y: cy - it.h * s / 2, w: it.w * s, h: it.h * s }, tl = D.title ? 110 * s : 0;
          if (FIG[D.kind]) pl.dev = { cx, cy, s, box: b };
          else if (D.kind === 'flip') pl.dev = { cx, cy: cy + tl / 2, w: 600, h: 400, s, deg: -1, box: b };
          else if (D.kind === 'cover') pl.dev = { cx, cy: cy + tl / 2, w: 540, h: 360, s, box: b };
          else if (D.kind === 'gauge') pl.dev = { list: [{ x: cx, y: b.y + b.h - 8, s: s * 1.04 }], box: b };
          else { pl.dev = Object.assign(yearsG(D, cx, b.y, ys * s), { box: b }); pl.dev.sub = [cx, b.y + b.h - 44 * s]; } }
      }
    }
    if (tabs) pl.dev = devGeom(S, [], [(X0 + X1) / 2], { tabS: 1.05 });
    pl.bx = pl.acts.map(a => boxes(S, a, { x: 0, y: 0, zoom: 1 }));
    return pl;
  }
  function drawBoard(c, S, dyn, o, L) {
    const pl = S.plan, ac = ACCENT[(S.film && S.film.accent) || 'indigo']; if (o.only === 3) return;
    const location = S.sets[0];
    if (location) {
      P.zOnly = o.only == null ? null : z => bucket(z) === o.only;
      try {
        P.sets[location](c, dyn.t ?? 2, { x: 0, y: 65, zoom: 1 }, null, { board: true });
      } finally {
        P.zOnly = null;
      }
      L(1, () => {
        const actor = pl.acts[0];
        const left = actor && actor.x < 960 ? 602 : 95;
        const right = actor && actor.x > 960 ? 1327 : 1825;
        piece(c, rrect(left, 69, right - left, 810, 32), '#F5E9D1', { lift: 1.1, alpha: 0.96, seed: 870 });
      });
    } else {
      L(0, () => { piece(c, rect(-400, -300, 2720, 1700), '#EADBBD', { lift: 0, seed: 1 }); piece(c, rrect(110, 80, 1700, 900, 46), ac.soft, { seed: 10, lift: 1.2 });
        piece(c, rect(-500, 800, 2920, 700), '#C7AE88', { seed: 5, lift: 1.4 }); });
    }
    L(1, () => pl.acts.forEach(a => { if (a.autoSeat) seat(c, a); P.puppet(c, a.x, a.y + rise(S, a, dyn), puppetArgs(S, a, dyn)); }));
    L(2, () => pl.figs.forEach((f, i) => TPROP[f.p.kind].draw(c, f.x, f.y - (S.hook && S.enter && dyn.anim ? (1 - back(clamp((dyn.t - 0.2 - 0.16 * i) / 0.45))) * 1000 : 0), f.s, f.deg, f.p.args, dyn.t ?? undefined)));
  }

  // ---------- plan (static geometry of a shot: camera, actors, device spot, word places), cached per shot object
  const LAY = { stage: [planStage, drawStage], close: [S => S.sets[0] ? planStage(S) : planClosePlain(S), drawStage], split: [planSplit, drawSplit], table: [planTable, drawTable], board: [planBoard, drawBoard] };
  function plan(S, film) {
    S.film = film || {}; const pl = S.plan = LAY[S.layout][0](S);
    if (S.q != null) pl.marker = S.layout === 'split' ? [960, 96] : [214, 108];
    if (pl.marker) pl.hard.push({ x: pl.marker[0] - 160, y: pl.marker[1] - 60, w: 320, h: 120 });
    if (S.layout !== 'board') {
      const bx = pl.bx || [], mx = bx.length ? bx.reduce((s, b) => s + b.head[0], 0) / bx.length : 960;
      const tableOn = (wd, m) => { const cl = pl.cells && pl.cells[(+wd.on || 0) - 1]; return cl ? [clamp(cl.cx - (cl.hand ? cl.box.w * 0.2 : 0), 62 + m.w / 2, W - 62 - m.w / 2), Math.min(cl.box.y + cl.box.h + 14 + m.h / 2, LOW - m.h / 2)] : null; };
      const pre = S.words.map(wd => wd.on && S.layout === 'table' ? wd : null);
      const aim = (i, wd, m) => {
        const on = S.layout === 'table' && wd.on ? tableOn(wd, m) : null; if (on) return on;
        let px = S.layout === 'table' || S.layout === 'split' ? 960 : clamp(960 + (960 - mx) * 1.1, 330, 1590), py = S.layout === 'table' ? 800 : S.layout === 'split' ? 300 + i * 150 : 190 + i * 170;
        const k = S.who.findIndex(a => a.key === wd.by), b = k >= 0 ? bx[k] : null;
        if (b) { const f = (pl.acts || pl.halves.flatMap(h => h.acts))[k].facing; px = b.head[0] + f * (b.r + m.w / 2 + 60); py = b.head[1] - b.r * 0.8 - (i ? 0 : 20); }
        if (wd.pos === 'left') px = 400; if (wd.pos === 'right') px = 1520; if (wd.pos === 'center') px = 960; if (wd.pos === 'top') py = 150; if (wd.pos === 'bottom') py = 790;
        return [px, py];
      };
      // words stamped on a table thing keep their place: they may overlap the thing
      const soft = pl.soft.map(s => s); pl.words = placeWords(S, S.words.map(wd => wd.on && S.layout === 'table' ? Object.assign({}, wd, { pos: tableOn(wd, wordBox(wd, wd.size || WSTYLE[wd.style])) || wd.pos }) : wd), pl.hard, soft, aim);
      // thought dots from the thinker's head to the tag: only when the way is short and crosses no other face
      pl.words.forEach((w, i) => { const k = S.who.findIndex(a => a.key === w.by), b = k >= 0 ? bx[k] : (w.style === 'tag' && bx.length === 1 && i === 0 ? bx[0] : null);
        if (!b || w.style !== 'tag') return; const dx = w.x - b.head[0], dy = w.y - b.head[1], d = Math.hypot(dx, dy) || 1, from = [b.head[0] + dx / d * b.r * 1.15, b.head[1] + dy / d * b.r * 1.15];
        let clear = d - w.w / 2 < 420; for (const o2 of bx) if (o2 !== b) for (let u = 0; u <= 1; u += 0.1) { const x = lerp(from[0], w.x, u), y = lerp(from[1], w.y, u); if (hit({ x: x - 24, y: y - 24, w: 48, h: 48 }, o2.face)) clear = false; }
        if (clear) w.from = from; });
    }
    return S;
  }
  const cache = new WeakMap();
  function prep(shot, film) { let S = cache.get(shot); if (!S || S.film0 !== film) { checkFilm(film); S = plan(check(shot, film), film); S.film0 = film; cache.set(shot, S); } return S; }

  // ---------- the top layer: words, question marker, half labels, diorama frame, paper light
  function drawTop(c, S, dyn) {
    const pl = S.plan, t = dyn.t, ac = ACCENT[(S.film && S.film.accent) || 'indigo'];
    (pl.labels || []).forEach((l, i) => { const p = dyn.anim ? back((t - 0.5 - i * 0.6) / 0.4) : 1; if (p > 0) at(c, l.x, l.y, l.deg, 0.5 + 0.5 * p, () => P.plaque(c, l.text, 0, 0, { size: 50, color: PAL.paper, lift: 1.5, seed: 31 + i })); });
    (pl.words || []).forEach((w, i) => { const wt = w.t ?? (S.hook ? 0.45 + 0.3 * i : null), p = dyn.anim && wt != null ? back((t - wt) / 0.45) : 1, st = !w.strike ? 0 : dyn.anim && w.strikeT != null ? clamp((t - w.strikeT) / 0.24) : 1; drawWord(c, S, w, p, st, t); });
    if (pl.marker) P.marker(c, pl.marker[0], pl.marker[1], S.q, 1, -2, { color: ac.c === PAL.ochre ? PAL.indigo : ac.c });
    const k0 = P.SH.k; P.SH.k = 1; P.frame(c, FRAME[(S.film && S.film.frame) || 'kraft']); P.finish(c); P.SH.k = k0;
  }

  function dynOf(S, o) {
    const t = o.t, anim = t != null, D = S.dev; let p = 1, pin = 1;
    if (D) { if (o.p != null) p = clamp(o.p); else if (anim) { p = clamp((t - D.t) / D.dur); pin = D.kind === 'cover' || D.kind === 'tabs' ? 1 : clamp((t - (D.t - 1.0)) / 0.6); } else p = D.still; }
    return { t: anim ? t : null, anim, p, pin, years: D && D.kind === 'years' ? D.delta * p : 0, react: D && D.react ? ease(clamp(D.kind === 'flip' ? p * 2 - 1 : p * 1.4 - 0.4)) : 0,
      drift: anim && o.dur ? clamp(t / o.dur) : 0 };
  }

  P.drawShot = (c, shot, film, o = {}) => {
    const S = prep(shot, film), only = o.only, L = (n, fn) => { if (only == null || only === n) fn(); }, dyn = dynOf(S, o), k0 = P.SH.k;
    c.save();
    try {
      const k = dyn.anim && S.hook ? 1 + 0.07 * dyn.drift + (S.punchT != null ? 0.14 * ease(clamp((dyn.t - S.punchT) / 0.28)) : 0) : 1;
      c.save();
      if (k !== 1) { const b = (S.plan.bx || [])[0], f = b ? [b.head[0], b.head[1] + 60] : [960, 500]; c.translate(f[0], f[1]); c.scale(k, k); c.translate(-f[0], -f[1]); }
      LAY[S.layout][1](c, S, dyn, o, L); if (S.dev) L(2, () => drawDev(c, S, dyn));
      c.restore();
      L(3, () => drawTop(c, S, dyn)); }
    finally { P.zOnly = null; P.SH.k = k0; c.restore(); }
  };
  // an animated shot for the JS scene path: window.SCENE = P.shotScene(shot, film, duration)
  P.shotScene = (shot, film, duration) => ({ duration: duration || 6, bg: 'none', vignette: 0,
    draw(c, t) { P.SH.k = 1; c.fillStyle = PAL.cream; c.fillRect(0, 0, W, H); P.drawShot(c, shot, film, { t, dur: duration || 6 }); } });
  // where the picture leaves room: screen boxes of faces, device and words of a shot (for checks)
  P.shotBoxes = (shot, film) => { const pl = prep(shot, film).plan; return { faces: (pl.bx || []).map(b => b.face), dev: pl.dev ? pl.dev.box : null, words: (pl.words || []).map(w => ({ text: w.text, x: w.x - w.w / 2, y: w.y - w.h / 2, w: w.w, h: w.h, size: w.size })) }; };
  P.shotVocab = { layouts: LAYOUTS, sets: Object.fromEntries(Object.entries(SETS).map(([k, v]) => [k, Object.keys(v.slots)])), tableSet: 'table', presets: Object.keys(P.people), poses: Object.keys(POSES),
    emotions: Object.keys(P.EMO), hold: Object.keys(HOLD), floorProps: Object.keys(FLOOR), tableProps: Object.keys(TPROP).concat(TACC), wordStyles: Object.keys(WSTYLE), devices: Object.keys(DEVS), cams: CAMS,
    accents: Object.keys(ACCENT), frames: Object.keys(FRAME) };
  // a set drawn for ONE film (projects/<id>/paper/film.js, docs/PAPER_MODE.md "Sets of the film"): P.filmSet(name, spec, draw)
  //   spec {slots: {name: {x, y?, seat?: 'low'|'chair', autoSeat?, facing?, behind?}}, sit?: [seat slots], stand?: [standing slots], y?: floor (925), signs?}
  //   draw(c, t, cam, actors, o) like the kit's sets: P.layer(c, cam, z, fn) back to front, actors(c) inside the floor layer (z 0.78)
  const KIT_SETS = new Set(Object.keys(SETS).concat('table'));
  P.filmSet = (name, spec, draw) => {
    if (KIT_SETS.has(name)) throw new Error(`film set "${name}": the kit already has a set of that name`);
    if (!/^[a-z][A-Za-z0-9]*$/.test(name) || !spec || !spec.slots || typeof draw !== 'function') throw new Error(`film set "${name}": P.filmSet(name, {slots, sit, stand}, draw)`);
    const slots = Object.keys(spec.slots), seats = slots.filter(k => spec.slots[k].seat);
    SETS[name] = Object.assign({ y: 925, opts: {}, sit: seats, stand: slots.filter(k => !spec.slots[k].seat && !spec.slots[k].behind) }, spec);
    P.sets[name] = draw; P.shotVocab.sets[name] = slots;
  };
  // a person made for ONE film: P.filmPerson(name, (age, look) => P.person({...})), then cast {"A": {"preset": name, "age": 64}}.
  // P.person's options (gender, skin, hair, hairStyle, hat, top, colours, apron, build, ...) are listed in puppet.js; age the person with age.
  const KIT_PEOPLE = new Set(Object.keys(P.people));
  P.filmPerson = (name, fn) => {
    if (KIT_PEOPLE.has(name)) throw new Error(`film person "${name}": the kit already has a person of that name`);
    if (!/^[a-z][A-Za-z0-9]*$/.test(name) || typeof fn !== 'function') throw new Error(`film person "${name}": P.filmPerson(name, (age, look) => P.person({...}))`);
    P.people[name] = (age, look = {}) => P.person(Object.assign({}, fn(age, look), look)); P.shotVocab.presets = Object.keys(P.people);
  };
})();
