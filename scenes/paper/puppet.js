// Paper-cut puppet theatre kit, part 2: jointed paper puppets with faces.
// A puppet is a set of rigid paper pieces (head, neck, chest, pelvis, upper/lower arms, hands, upper/lower legs, feet)
// that rotate around pivots. Character space: origin on the ground under the hips, facing +x, 1 unit = 1 px at scale 1,
// a standing adult is about 620 units tall. Angles are degrees.
(function () {
  const P = window.P, { DEG, PAL, clamp, lerp, piece, ell, smooth, capsule, strip, rrect, move, mix, shade, at } = P;
  const sin = a => Math.sin(a * DEG), cos = a => Math.cos(a * DEG);
  const UL = 130, LL = 128, FOOT = 22, PEL = 52, UA = 100, LA = 90, HAND = 16;
  const DARK = PAL.dark;

  // ---------- who: the parameters that make different people
  function person(o = {}) {
    const g = o.gender || 'f';
    return Object.assign({
      gender: g, skin: PAL.skin, hair: '#30272F', grey: 0, stoop: 0, wrinkles: 0,
      hairStyle: g === 'm' ? 'short' : 'bun',           // bun | bob | pony | short
      // straw for a conical hat; a scarf defaults to a dark cloth: film 2 (2026-12-07) drew its old woman's scarf in straw and it
      // read as blonde hair
      hat: null, hatColor: o.hat === 'scarf' ? '#8A5A48' : '#E3C685', // non (conical hat on the head) | nonBack (hanging on the back) | scarf | cap | null
      top: g === 'm' ? 'shirt' : 'blouse',               // blouse (ao ba ba) | uniform | shirt | cardigan
      topColor: PAL.moss, innerColor: PAL.cream, sleeve: 'long',  // long | short
      bottomColor: '#3B3542', wide: g === 'f' ? 0.5 : 0.15,       // trouser width 0..1
      apron: null, badge: false, shoe: '#5B4236', build: 1, headScale: 1.2,
      shadow: false,                                      // true: a dark paper silhouette with no face (someone you cannot see)
      headset: false,                                     // true: a call-centre headset on the head
    }, o);
  }

  // ---------- emotions: every face is a blend of these numbers, so emotions can be mixed ['calm', 'glad', 0.5]
  const EMO = {
    calm:      { browY: 0,  tilt: 0,  lid: 0.16, squint: 0,    eye: 1,    curve: 0.35, open: 0,    mw: 12, cheek: 0.35, bags: 0 },
    worried:   { browY: -3, tilt: 22, lid: 0.08, squint: 0,    eye: 1.08, curve: -0.8, open: 0.1,  mw: 10, cheek: 0.1,  bags: 0.35 },
    glad:      { browY: -3, tilt: -6, lid: 0.2,  squint: 0.36, eye: 1,    curve: 1,    open: 0.55, mw: 16, cheek: 1,    bags: 0 },
    tired:     { browY: 2,  tilt: 10, lid: 0.56, squint: 0.08, eye: 0.95, curve: -0.35, open: 0,   mw: 10, cheek: 0,    bags: 1 },
    surprised: { browY: -9, tilt: 3,  lid: 0,    squint: 0,    eye: 1.32, curve: 0,    open: 1,    mw: 8,  cheek: 0.2,  bags: 0 },
  };
  function emo(e) {
    if (!e) return EMO.calm;
    if (typeof e === 'string') return EMO[e] || EMO.calm;
    if (Array.isArray(e)) { const a = emo(e[0]), b = emo(e[1]), o = {}; for (const k in a) o[k] = lerp(a[k], b[k], clamp(e[2] ?? 0.5)); return o; }
    return Object.assign({}, EMO.calm, e);
  }
  // blink: 0 open .. 1 closed; one short blink every few seconds, offset by seed so two people do not blink together
  function blink(t, seed = 0) { const ph = ((t + seed * 1.37) % 3.7 + 3.7) % 3.7; return ph < 0.18 ? 1 - Math.abs(ph - 0.09) / 0.09 : 0; }

  // ---------- poses: limb angles are world angles, 0 = hanging straight down, positive = swung forward (the way the puppet faces).
  // arm [shoulder, elbow bend], leg [hip, knee bend]; lean/head tip the torso/head forward; handN/handF put a hand on a target (IK):
  // 'chin' | 'knee' | 'lap' | 'handN' (far hand joins the near hand) | {at: [X, Y]} (scene coordinates). N = the arm/leg nearer the viewer, F = the far one.
  const BASE = { lean: 0, head: 0, armN: [-4, 10], armF: [6, 12], legN: [-6, 0], legF: [6, 0], bob: 0, handN: null, handF: null };
  const POSE = {
    stand: {},
    sit: { lean: 3, armN: [6, 42], armF: [12, 40], legN: [84, 85], legF: [86, 86] },            // chair or bench: seat top 140 units above the floor
    sitLow: { lean: 12, handN: 'knee', handF: 'knee', legN: [106, 116], legF: [107, 115] },     // low plastic stool: seat top 88 units
    hold: { armN: [8, 92], handF: 'handN' },                                                        // carry something in front of the body
    give: { lean: 7, head: 3, armN: [66, 16], armF: [10, 22] },                                  // near arm stretched forward
    think: { head: 5, handN: 'chin', armF: [2, 16] },                                            // hand to the chin
    armsBack: { lean: 6, armN: [-22, 6], armF: [-16, 4] },
  };
  function walk(phase, o = {}) {  // phase in radians (2*PI = two steps); stride(amp) gives the distance of one cycle
    const amp = o.amp ?? 22, s = Math.sin(phase), k = Math.cos(phase), arm = o.arm ?? 20;
    return { lean: o.lean ?? 3, head: 0, legN: [amp * s, 6 + 44 * Math.max(0, k)], legF: [-amp * s, 6 + 44 * Math.max(0, -k)],
      armN: o.armN || [-arm * s, 12 + 6 * s], armF: o.armF || [arm * s, 12 - 6 * s] };
  }
  const stride = (amp = 22) => 4 * (UL + LL) * sin(amp);
  const mixPose = (a, b, p) => ({ mix: [a, b, p] });

  // body geometry of a numeric pose (character space)
  function body(q, who) {
    const st = who.stoop, b = who.build, hs = who.headScale;
    const legs = [q.legN, q.legF].map(([h, k], i) => { const up = 1 - clamp(Math.abs(h) / 50), a1 = h + st * 5 * up, a2 = a1 - k - st * 11 * up;
      return { a1, a2, hx: (i ? 13 : -13) * b, ext: UL * cos(a1) + LL * cos(a2) + FOOT }; });
    const hipH = Math.max(legs[0].ext, legs[1].ext) - (q.bob || 0), hip = [0, -hipH];
    for (const L of legs) { L.hip = [L.hx, -hipH]; L.knee = [L.hx + UL * sin(L.a1), -hipH + UL * cos(L.a1)]; L.ankle = [L.knee[0] + LL * sin(L.a2), L.knee[1] + LL * cos(L.a2)]; }
    const pa = q.lean * 0.35 + st * 4, waist = [hip[0] + PEL * sin(pa), hip[1] - PEL * cos(pa)], ca = q.lean + st * 14;
    const cp = (x, y) => [waist[0] + x * cos(ca) - y * sin(ca), waist[1] + x * sin(ca) + y * cos(ca)];
    const shN = cp(-30 * b, -138), shF = cp(31 * b, -135), neck = cp(3 + st * 20, -150 + st * 12);
    const ha = q.head + st * 7 + q.lean * 0.3, na = (ha + ca) / 2 + st * 16;
    const O = [neck[0] + 4 * cos(na) + 15 * sin(na), neck[1] + 4 * sin(na) - 15 * cos(na)];  // head origin (under the chin line)
    const hp = (x, y) => [O[0] + hs * (x * cos(ha) - y * sin(ha)), O[1] + hs * (x * sin(ha) + y * cos(ha))];
    return { legs, hip, hipH, pa, waist, ca, cp, shN, shF, neck, ha, na, O, hp, chin: hp(10, 0), headC: hp(4, -52) };
  }
  function ik(S, T, l1, l2) {  // two-bone arm: shoulder S, hand target T -> [shoulder angle, elbow bend]
    const dx = T[0] - S[0], dy = T[1] - S[1], d = clamp(Math.hypot(dx, dy), Math.abs(l1 - l2) + 2, l1 + l2 - 1), phi = Math.atan2(dx, dy) / DEG;
    const al = Math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)) / DEG, be = Math.acos(clamp((l1 * l1 + l2 * l2 - d * d) / (2 * l1 * l2), -1, 1)) / DEG;
    return [phi - al, 180 - be];
  }
  // pose (named, object, or {mix: [a, b, p]}) -> numeric pose with the IK targets solved
  function resolve(pose, who, toLocal) {
    if (pose && pose.mix) { const a = resolve(pose.mix[0], who, toLocal), b = resolve(pose.mix[1], who, toLocal), p = clamp(pose.mix[2]), o = {};
      for (const k in a) o[k] = Array.isArray(a[k]) ? a[k].map((v, i) => lerp(v, b[k][i], p)) : lerp(a[k], b[k], p); return o; }
    const src = typeof pose === 'string' ? POSE[pose] || {} : pose || {};
    const q = Object.assign({}, BASE, src), B = body(q, who);
    const solve = (target, S, leg) => {
      let T;
      if (target === 'chin') T = [B.chin[0] + 5, B.chin[1] + 13];
      else if (target === 'knee') T = [leg.knee[0] - 10, leg.knee[1] - 30];
      else if (target === 'handN') { const a = q.armN, d = a[0] + a[1]; T = [B.shN[0] + UA * sin(a[0]) + (LA + HAND) * sin(d) + 6, B.shN[1] + UA * cos(a[0]) + (LA + HAND) * cos(d) + 6]; }
      else if (target === 'lap') T = [B.hip[0] + 60, B.hip[1] - 30];
      else if (target === 'ear') T = B.hp(-46, -12);                                   // hand beside the ear (holding a phone)
      else if (Array.isArray(target)) T = target;
      else if (target && target.at) T = toLocal(target.at, B);
      return ik(S, T, UA, LA + HAND);
    };
    if (q.handN) q.armN = solve(q.handN, B.shN, B.legs[0]);
    if (q.handF) q.armF = solve(q.handF, B.shF, B.legs[1]);
    return { lean: q.lean, head: q.head, bob: q.bob, armN: q.armN.slice(), armF: q.armF.slice(), legN: q.legN.slice(), legF: q.legF.slice() };
  }

  // ---------- the head (local: chin at (10,0), crown about (0,-108), facing +x in three-quarter view)
  function drawHead(c, who, E, o) {
    const sk = who.skin, sk2 = shade(sk, -0.14), sk3 = shade(sk, -0.26), wr = who.wrinkles, tn = o.turn, m = who.gender === 'm';
    const hc = mix(who.hair, '#D9D5CC', who.grey), hc2 = mix(hc, who.grey > 0.5 ? '#F3EFE6' : '#8C8580', 0.5);
    const cx = 5 + 9 * tn, ey = -53, blinkv = o.blink, style = who.hat === 'scarf' ? 'scarf' : who.hairStyle;
    // hair behind the skull
    if (style === 'bun') { piece(c, ell(-47, -46, 17, 15, 14), hc, { lift: 0.8, seed: 3 }); }
    if (style === 'pony') piece(c, smooth([[-34, -84], [-52, -74], [-62, -40], [-58, 6], [-48, 22], [-44, -10], [-42, -50]]), hc, { lift: 0.8, seed: 4 });
    if (style !== 'scarf') piece(c, smooth([[-4, -112], [-34, -100], [-46, -68], [-42, style === 'bob' ? -4 : -34], [-24, style === 'bob' ? -2 : -26], [-14, -60], [10, -100]]), hc, { lift: 0.7, seed: 5 });
    else piece(c, smooth([[-4, -114], [-38, -100], [-50, -64], [-50, -10], [-30, 16], [-14, -8], [-14, -60], [10, -100]]), who.hatColor, { lift: 0.7, seed: 6 });
    // skull + ear
    const jaw = m ? 3 : 0;
    piece(c, smooth([[2, -106], [34, -92], [44, -62], [42 + jaw, -34], [31 + jaw, -11], [11, 1], [-10, -5], [-29 - jaw, -22], [-38, -54], [-32, -90]], true, 6), sk, { lift: 1, seed: 7, wob: 1.1 });
    piece(c, ell(-33 + 3 * tn, -47, 7, 10, 12), sk2, { lift: 0.3, seed: 8, wob: 0.6 });
    face: { if (who.shadow) break face;
    // cheeks
    const blush = mix(sk, '#D4664E', 0.42);
    piece(c, ell(cx - 21, -32, 9.5, 6.5, 12), blush, { lift: 0, alpha: 0.35 + 0.45 * E.cheek, wob: 0.5 });
    piece(c, ell(cx + 20, -32, 7.5, 6.5, 12), blush, { lift: 0, alpha: 0.35 + 0.45 * E.cheek, wob: 0.5 });
    // wrinkles and eye bags: thin slivers of darker skin paper, glued flat
    const sliver = (pts, w, a) => { if (a > 0.03) piece(c, strip(smooth(pts, false, 4), w, true), sk3, { lift: 0, alpha: clamp(a), wob: 0 }); };
    sliver([[cx - 16, -86], [cx + 2, -88.5], [cx + 22, -86]], 2.6, wr * 0.9);
    sliver([[cx - 12, -79], [cx + 4, -81], [cx + 20, -79.5]], 2.4, (wr - 0.3) * 1.2);
    sliver([[cx - 9, -37], [cx - 13, -28], [cx - 13, -17]], 2.6, 0.2 + wr * 0.7);
    sliver([[cx + 15, -37], [cx + 18, -28], [cx + 17, -18]], 2.4, 0.15 + wr * 0.7);
    sliver([[cx - 30, -55], [cx - 35, -57]], 2.2, wr); sliver([[cx - 30, -51], [cx - 36, -49]], 2.2, wr);
    const bag = Math.max(E.bags, wr * 0.6);
    sliver([[cx - 23, -43.5], [cx - 16, -41], [cx - 9, -43]], 2.6, bag); sliver([[cx + 10, -43], [cx + 16, -41], [cx + 22, -43.5]], 2.4, bag);
    // eyes
    const lid = Math.max(E.lid, blinkv), lidCol = shade(sk, -0.1), look = o.look;
    for (const side of [-1, 1]) {
      const sx = side > 0 ? 0.86 - 0.2 * Math.max(tn, 0) : 1 + 0.1 * Math.min(tn, 0) * -1 * 0, ex = cx + side * 16.5 * (side > 0 ? 0.95 : 1), rx = 8.6 * sx, ry = 6.4 * E.eye;
      if (lid > 0.86) {
        const bow = E.curve > 0.6 ? -1 : 1;
        piece(c, strip(smooth([[ex - rx, ey - 1.6 * bow], [ex, ey + 2.2 * bow], [ex + rx, ey - 1.6 * bow]], false, 4), 3), DARK, { lift: 0, wob: 0 });
      } else {
        piece(c, ell(ex, ey, rx, ry, 18), '#FBF3E2', { lift: 0.25, wob: 0.3, seed: 20 + side });
        c.save(); c.beginPath(); c.ellipse(ex, ey, rx, ry, 0, 0, 7); c.clip();
        c.fillStyle = DARK; c.beginPath(); c.arc(ex + (look * 2.8 + 0.8) * sx, ey + 0.5, 4.7 * Math.min(1, sx + 0.08), 0, 7); c.fill();
        c.fillStyle = '#FBF3E2'; c.beginPath(); c.arc(ex + (look * 2.8 + 0.8) * sx - 1.5, ey - 1.5, 1.25, 0, 7); c.fill();
        c.fillStyle = lidCol; c.fillRect(ex - rx - 1, ey - ry - 1, 2 * rx + 2, lid * 2 * ry + 1);
        if (E.squint > 0) c.fillRect(ex - rx - 1, ey + ry - E.squint * 2 * ry, 2 * rx + 2, 2 * ry);
        c.restore();
        const ly = ey - ry + lid * 2 * ry, lash = [];
        for (let i = 0; i <= 8; i++) { const u = -1 + i / 4, top = ey - ry * Math.sqrt(Math.max(0, 1 - u * u)); lash.push([ex + u * (rx + 0.8), Math.max(top, ly) - 0.4]); }
        piece(c, strip(lash, 2.7), DARK, { lift: 0, wob: 0 });
      }
      // eyebrow
      const by = ey - 14 - (E.eye - 1) * 7 + E.browY, hl = 10.5 * sx, sl = Math.tan(E.tilt * DEG);
      piece(c, strip(smooth([[ex + side * hl, by + sl * hl * 0.45 + 1.6], [ex, by - 1.4], [ex - side * hl, by - sl * hl]], false, 4), 4.6 - 1.2 * wr), mix(hc, DARK, 0.3), { lift: 0.25, wob: 0 });
    }
    // nose
    piece(c, smooth([[cx + 5, -47], [cx + 12 + 3 * tn, -36], [cx + 8, -31.5], [cx + 2, -35]], true, 4), sk2, { lift: 0.3, wob: 0.3, seed: 30 });
    // mouth
    const mx = cx + 3, my = -19.5, mw = E.mw, cu = E.curve, up = [], lo = [], ac = Math.abs(cu);
    for (let i = 0; i <= 8; i++) { const u = -1 + i / 4, k = 1 - u * u, base = my - cu * 5.5 * u * u + cu * 2.2;
      up.push([mx + u * mw, base - 1.7 - E.open * lerp(6, 1.2, ac) * k]); lo.unshift([mx + u * mw, base + 1.7 + E.open * lerp(7, 9, ac) * k]); }
    piece(c, up.concat(lo), '#7E3B30', { lift: 0, wob: 0 });
    if (E.open > 0.3 && cu > 0.4) { const th = []; for (let i = 0; i <= 6; i++) { const u = -0.72 + i * 0.24, base = my - cu * 5.5 * u * u + cu * 2.2; th.push([mx + u * mw, base - 0.6]); }
      piece(c, th.concat(th.slice().reverse().map(p => [p[0], p[1] + 3.6])), '#FBF3E2', { lift: 0, wob: 0 }); }
    }
    // hair on top / head scarf / hats
    if (style === 'scarf') {
      piece(c, smooth([[-44, -40], [-46, -80], [-28, -108], [6, -114], [34, -103], [45, -78], [41, -68], [22, -84], [0, -87], [-18, -78], [-26, -56], [-27, -30], [-34, -14]]), who.hatColor, { lift: 0.9, seed: 40 });
      piece(c, smooth([[-30, -16], [-4, -2], [12, 6], [8, 14], [-10, 10], [-32, -4]]), shade(who.hatColor, -0.08), { lift: 0.5, seed: 41 });
    } else if (style === 'short') {
      piece(c, smooth([[-38, -50], [-42, -82], [-26, -108], [6, -113], [34, -101], [44, -78], [36, -80], [18, -91], [-4, -92], [-22, -84], [-27, -62], [-30, -44]]), hc, { lift: 0.9, seed: 42 });
    } else {
      piece(c, smooth([[-40, -46], [-45, -80], [-28, -107], [5, -113], [33, -102], [45, -78], [41, -66], [24, -85], [2, -90], [-15, -81], [-23, -62], [-27, -44]]), hc, { lift: 0.9, seed: 43 });
      if (style === 'bob') piece(c, smooth([[43, -76], [47, -52], [43, -30], [38, -52], [36, -72]]), hc, { lift: 0.5, seed: 44 });
    }
    if (style !== 'scarf' && who.grey > 0.08 && who.grey < 0.9) {  // lighter strands
      piece(c, strip(smooth([[-6, -104], [-24, -92], [-34, -70]], false, 4), 4, true), hc2, { lift: 0, wob: 0, alpha: 0.9 });
      piece(c, strip(smooth([[8, -106], [26, -98], [38, -82]], false, 4), 3.4, true), hc2, { lift: 0, wob: 0, alpha: 0.9 });
      piece(c, strip(smooth([[-16, -108], [-36, -90], [-41, -66]], false, 4), 3, true), hc2, { lift: 0, wob: 0, alpha: 0.8 });
    }
    if (who.hat === 'non') {  // conical leaf hat, tipped back so the face stays open
      at(c, 0, -84, -9, 1, () => {
        piece(c, strip([[-30, 4], [-14, 52], [12, 84]], 4.5), PAL.rose, { lift: 0.3, seed: 50 });
        piece(c, smooth([[-112, 8], [-50, -30], [4, -66], [62, -26], [118, 12], [60, 20], [0, 22], [-60, 18]], true, 3), who.hatColor, { lift: 1.6, seed: 51 });
        piece(c, strip([[-70, -8], [0, 2], [74, -6]], 3, true), shade(who.hatColor, -0.14), { lift: 0, wob: 0 });
        piece(c, strip([[-36, -30], [2, -24], [40, -28]], 3, true), shade(who.hatColor, -0.14), { lift: 0, wob: 0 });
      });
    }
    if (who.hat === 'cap') {
      piece(c, smooth([[-44, -74], [-34, -104], [0, -116], [34, -106], [46, -82], [20, -88], [-10, -86]]), who.hatColor, { lift: 1, seed: 52 });
      piece(c, smooth([[30, -90], [66, -80], [70, -72], [40, -74]]), shade(who.hatColor, -0.12), { lift: 0.8, seed: 53 });
    }
    if (who.hat === 'helmet') {  // open-face motorbike helmet with a short peak and a chin strap
      const hcol = who.helmetColor || PAL.ochre;
      piece(c, strip(smooth([[-30, -58], [-12, -22], [8, -3]], false, 4), 4.5), '#4A4350', { lift: 0.2, wob: 0 });
      piece(c, smooth([[-47, -54], [-48, -88], [-28, -116], [6, -124], [36, -112], [49, -86], [48, -74], [22, -80], [-6, -78], [-24, -68], [-32, -50]], true, 5), hcol, { lift: 1.1, seed: 54 });
      piece(c, smooth([[34, -88], [64, -80], [66, -72], [40, -72]]), shade(hcol, -0.18), { lift: 0.8, seed: 55 });
      piece(c, strip(smooth([[-40, -84], [-10, -108], [30, -104]], false, 4), 5, true), shade(hcol, 0.3), { lift: 0, wob: 0 });
    }
    if (who.headset) {  // band over the head, ear cup, microphone boom
      const hs = who.shadow ? '#7A7590' : '#4A4654';
      piece(c, strip(smooth([[-35, -52], [-36, -92], [-12, -119], [18, -116]], false, 5), 7.5), hs, { lift: 0.6, seed: 56, wob: 0.6 });
      piece(c, strip(smooth([[-30, -38], [-14, -15], [cx + 2, -9]], false, 4), 4.6), hs, { lift: 0.4, wob: 0 });
      piece(c, ell(-33 + 3 * tn, -47, 13, 17, 14), hs, { lift: 0.9, seed: 57, wob: 0.6 });
      piece(c, ell(cx + 6, -9, 8, 5.5, 10), hs, { lift: 0.5, wob: 0.3 });
    }
  }

  // ---------- the puppet
  // o: who (person()), pose, emotion, facing (1 right, -1 left), scale, t (seconds: drives blink and a tiny idle sway), turn (-1 toward the
  //    viewer .. 1 profile), look (-1..1 iris), blink (0..1, overrides the automatic blink), hold {kind, ...} (prop in the near hand),
  //    holdF (prop in the far hand), plant (true: x is where the feet stand, so sitting down does not slide the feet), seed
  // returns scene coordinates: {handN, handF, head, chin, hip, seatY, footN, footF, top}
  const SHADOW = { skin: '#3D3749', hair: '#2F2A39', grey: 0, wrinkles: 0, topColor: '#443E55', innerColor: '#443E55', bottomColor: '#353041', shoe: '#2B2634', apron: null, badge: false, hat: null };
  function puppet(c, x, y, o = {}) {
    const who0 = o.who || person(), who = who0.shadow ? Object.assign({}, who0, SHADOW) : who0, s = o.scale ?? 1, f = o.facing ?? 1, t = o.t ?? 0, seed = o.seed ?? 0;
    const E = emo(o.emotion);
    let shift = 0;
    const toLocal = (XY, B) => [(XY[0] - x) / (f * s) - shift, (XY[1] - y) / s];
    let q = resolve(o.pose, who, toLocal);
    if (o.plant) { const B0 = body(q, who); shift = -(B0.legs[0].ankle[0] + B0.legs[1].ankle[0]) / 2; q = resolve(o.pose, who, toLocal); }
    const idle = o.t == null ? 0 : Math.sin(t * 1.3 + seed * 2.1);
    q.head += idle * 0.9; q.lean += idle * 0.35;
    const B = body(q, who), b = who.build, k0 = P.SH.k;
    const top = who.topColor, bot = who.bottomColor, sk = who.skin, far = col => shade(col, -0.16);
    const armPts = (S, a) => { const e = [S[0] + UA * sin(a[0]), S[1] + UA * cos(a[0])], d = a[0] + a[1]; return { S, e, d, a: a[0], w: [e[0] + LA * sin(d), e[1] + LA * cos(d)], h: [e[0] + (LA + HAND) * sin(d), e[1] + (LA + HAND) * cos(d)] }; };
    const AN = armPts(B.shN, q.armN), AF = armPts(B.shF, q.armF);

    c.save(); c.translate(x, y); c.scale(f * s, s); c.translate(shift, 0); P.SH.k = k0 * s;
    const limb = (p, ang, pts, col, opt) => { c.save(); c.translate(p[0], p[1]); c.rotate(-ang * DEG); piece(c, pts, col, opt); c.restore(); };
    const drawProp = (A, h) => {  // prop stays upright in the hand
      if (!h) return; const fn = P.props[h.kind]; if (!fn && h.kind !== 'cane') return;
      c.save(); c.translate(A.h[0], A.h[1]); c.scale(f, 1);
      if (h.kind === 'cane') { const len = -A.h[1] - 4; piece(c, strip([[f * 4, -14], [f * 10, len]], 9), h.color || PAL.woodDark, { lift: 0.8, seed: 77 }); piece(c, strip([[-f * 12, -12], [f * 6, -16]], 10), h.color || PAL.woodDark, { lift: 0.8, seed: 78 }); }
      else fn(c, (h.dx || 0) * f, (h.dy ?? -24), h.scale ?? 0.6, Object.assign({ deg: (h.tilt || 0) * f }, h));
      c.restore();
    };
    const drawArm = (A, col, skin, isFar, held) => {
      const w0 = 31 * b, w1 = 26 * b, long = who.sleeve !== 'short';
      const fore = () => {
        c.save(); c.translate(A.e[0], A.e[1]); c.rotate(-A.d * DEG);
        piece(c, capsule(LA, long ? w1 : 23, long ? 21 : 18), long ? col : skin, { seed: 61, lift: isFar ? 0.6 : 1 });
        c.restore();
        // a sheet (paper, booklet, envelope, ticket, notes) is gripped at its lower edge: palm and fingers behind it, the thumb in
        // front. Drawing the whole hand over a sheet looked like the hand went through the paper (user 2026-12-07, gengiay film 2:
        // "người cầm đồ vật toàn bị xuyên thủng qua ví dụ sổ sách, giấy tờ. Còn cầm điện thoại lại chuẩn"); a phone stays in front.
        const hand = part => { c.save(); c.translate(A.w[0], A.w[1]); c.rotate(-A.d * DEG);
          if (part !== 'palm') piece(c, smooth([[7, 4], [17, 10], [15, 20], [7, 16]], true, 4), skin, { seed: 62, lift: 0.4, wob: 0.5 });
          if (part !== 'thumb') piece(c, smooth([[-9, -3], [9, -3], [11, 12], [7, 27], [-4, 29], [-10, 14]], true, 4), skin, { seed: 63, lift: 0.6, wob: 0.6 });
          c.restore(); };
        if (held && held.grip) { hand('palm'); drawProp(A, held); hand('thumb'); }
        else { drawProp(A, held); hand(); }
      };
      if (long) { limb(A.S, A.a, capsule(UA, w0, w1), col, { seed: 60, lift: isFar ? 0.6 : 1 }); fore(); }
      else { limb(A.S, A.a, capsule(UA, 25, 23), skin, { seed: 60, lift: isFar ? 0.6 : 1 }); fore(); limb(A.S, A.a, capsule(UA * 0.5, w0 + 2, w0), col, { seed: 64, lift: 0.7 }); }
    };
    const drawLeg = (L, col, shoe, isFar) => {
      const tw = (46 + who.wide * 8) * b, kw = (38 + who.wide * 12) * b, hw = 30 + who.wide * 18, lift = isFar ? 0.6 : 1;
      c.save(); c.translate(L.ankle[0], L.ankle[1]); c.rotate(-clamp(L.a2 * 0.55, -30, 30) * DEG);
      piece(c, smooth([[-15, -6], [4, -10], [24, 2], [40, 11], [39, 22], [-13, 22], [-18, 8]], true, 4), shoe, { seed: 70, lift });
      c.restore();
      limb(L.knee, L.a2, capsule(LL - 4, kw, hw), col, { seed: 71, lift });
      limb(L.hip, L.a1, capsule(UL, tw, kw), col, { seed: 72, lift });
    };

    // far side first
    drawArm(AF, far(top), far(sk), true, o.holdF);
    drawLeg(B.legs[1], far(bot), far(who.shoe), true);
    // conical hat hanging on the back
    if (who.hat === 'nonBack') { c.save(); c.translate(B.waist[0], B.waist[1]); c.rotate(B.ca * DEG);
      piece(c, ell(-54 - who.stoop * 10, -84, 46, 88, 22), who.hatColor, { lift: 1, seed: 80 });
      piece(c, ell(-56 - who.stoop * 10, -84, 31, 62, 18), shade(who.hatColor, -0.13), { lift: 0, seed: 81 });
      piece(c, ell(-58 - who.stoop * 10, -84, 15, 32, 14), shade(who.hatColor, 0.12), { lift: 0, seed: 82 });
      c.restore(); }
    drawLeg(B.legs[0], bot, who.shoe, false);
    // pelvis
    c.save(); c.translate(B.hip[0], B.hip[1]); c.rotate(B.pa * DEG);
    piece(c, rrect(-39 * b, -PEL - 6, 78 * b, PEL + 28, 22), bot, { seed: 83 }); c.restore();
    // neck
    c.save(); c.translate(B.neck[0], B.neck[1]); c.rotate(B.na * DEG); piece(c, rrect(-14, -30, 29, 42, 9), shade(sk, -0.13), { seed: 84, lift: 0.5 }); c.restore();
    // chest and clothes
    c.save(); c.translate(B.waist[0], B.waist[1]); c.rotate(B.ca * DEG);
    const hump = who.stoop, fem = who.gender === 'm' ? 0 : 1, shw = who.gender === 'm' ? 6 : 0;
    piece(c, smooth([[-13, -153], [(-42 - shw) * b - hump * 12, -146], [(-50 - shw) * b - hump * 26, -112], [-46 * b - hump * 16, -66], [(-42 + 3 * fem) * b, -22], [-46 * b, 38],
      [46 * b, 38], [(42 - 2 * fem) * b, -22], [(46 + 3 * fem) * b, -84], [(45 + shw) * b + hump * 6, -124], [(35 + shw) * b + hump * 14, -145], [14 + hump * 16, -150]], true, 5), top, { seed: 85 });
    const tD = shade(top, -0.14), tL = shade(top, 0.3);
    if (who.shadow) { /* a silhouette has no clothes details */ }
    else if (who.top === 'cardigan') {
      piece(c, [[-4 + hump * 12, -153], [22 + hump * 16, -153], [17, 38], [3, 38]], who.innerColor, { lift: 0, seed: 86 });
      piece(c, ell(10, -60, 3.2, 3.2, 8), tD, { lift: 0.2, wob: 0 }); piece(c, ell(10, -25, 3.2, 3.2, 8), tD, { lift: 0.2, wob: 0 });
      piece(c, rrect(-36, 0, 26, 24, 4), tD, { lift: 0.4, seed: 87 });
    } else {
      piece(c, [[-11 + hump * 10, -154], [17 + hump * 16, -154], [8 + hump * 8, who.top === 'blouse' ? -126 : -132]], sk, { lift: 0, wob: 0.4 });
      piece(c, strip([[8, -128], [10.5, -60], [9.5, 36]], 5), tD, { lift: 0, seed: 88 });
      for (const yy of [-104, -72, -40, -8]) piece(c, ell(9.6, yy, 2.9, 2.9, 8), tL, { lift: 0.2, wob: 0 });
      if (who.top === 'blouse') { piece(c, rrect(-35, 4, 26, 24, 4), tD, { lift: 0.4, seed: 89 }); piece(c, rrect(17, 4, 23, 24, 4), tD, { lift: 0.4, seed: 90 }); }
      else {
        piece(c, [[-15, -156], [6, -151], [-3, -127], [-23, -137]], tL, { lift: 0.5, seed: 91, wob: 0.8 });
        piece(c, [[6, -151], [24, -156], [27, -135], [13, -127]], tL, { lift: 0.5, seed: 92, wob: 0.8 });
        if (who.top === 'uniform') { piece(c, rrect(17, -104, 24, 27, 3), tD, { lift: 0.4, seed: 93 }); piece(c, strip([[-48, -114], [-30, -112]], 6), tL, { lift: 0, wob: 0 }); }
      }
    }
    if (who.apron) {
      const thigh = clamp((q.legN[0] + q.legF[0]) / 2 / 90), len = lerp(92, 30, thigh), ap = who.apron;
      piece(c, strip([[-14, -100], [-10, -150]], 5), shade(ap, -0.12), { lift: 0.3, seed: 94 }); piece(c, strip([[24, -100], [16, -150]], 5), shade(ap, -0.12), { lift: 0.3, seed: 95 });
      piece(c, rrect(-21, -105, 50, 68, 6), ap, { seed: 96 });
      c.save(); c.translate(0, -44); c.rotate(-B.ca * 0.8 * DEG); c.translate(0, 44);  // the skirt of the apron hangs down when the body bows
      piece(c, [[-44, -47], [48, -47], [51, len - 8], [40, len], [-36, len], [-45, len - 8]], ap, { seed: 101 });
      piece(c, strip([[-44, -44], [0, -41], [47, -44]], 8), shade(ap, -0.16), { lift: 0.3, seed: 97 });
      if (len > 60) piece(c, rrect(-12, -18, 40, 30, 5), shade(ap, -0.1), { lift: 0.4, seed: 98 });
      c.restore();
    }
    if (who.hat === 'nonBack') piece(c, strip(smooth([[-44, -142], [-10, -122], [26, -148]], false, 4), 4), PAL.rose, { lift: 0.3, seed: 99 });
    if (who.badge) {
      const bc = typeof who.badge === 'string' ? who.badge : PAL.terracotta;
      piece(c, strip([[-12, -152], [-2, -76]], 3.6), bc, { lift: 0.2, wob: 0 }); piece(c, strip([[17, -152], [2, -76]], 3.6), bc, { lift: 0.2, wob: 0 });
      piece(c, rrect(-15, -78, 30, 40, 4), PAL.paper, { lift: 0.6, seed: 100 }); piece(c, rrect(-10, -72, 12, 14, 2), PAL.mauve, { lift: 0, wob: 0 });
      piece(c, rect2(4, -70, 8, 3), bc, { lift: 0, wob: 0 }); piece(c, rect2(-10, -53, 20, 3), PAL.greyCool, { lift: 0, wob: 0 }); piece(c, rect2(-10, -47, 14, 3), PAL.greyCool, { lift: 0, wob: 0 });
    }
    c.restore();
    // head
    c.save(); c.translate(B.O[0], B.O[1]); c.rotate(B.ha * DEG); c.scale(who.headScale, who.headScale);
    drawHead(c, who, E, { turn: o.turn ?? 0, look: o.look ?? 0.35, blink: o.blink ?? (o.t == null ? 0 : blink(t, seed)) });
    c.restore();
    // near arm on top
    drawArm(AN, top, sk, false, o.hold);
    c.restore(); P.SH.k = k0;
    const S = p => [x + f * s * (p[0] + shift), y + s * p[1]];
    return { handN: S(AN.h), handF: S(AF.h), head: S(B.headC), chin: S(B.chin), hip: S(B.hip), seatY: y + s * (B.hip[1] + 24), footN: S(B.legs[0].ankle), footF: S(B.legs[1].ankle),
      top: S(B.hp(0, -112)) };
  }
  const rect2 = (x, y, w, h) => [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];

  // ---------- the two characters of the film, by age in years (hair greys, back stoops, wrinkles deepen continuously)
  const YOUNG = { grey: 0, stoop: 0, wrinkles: 0.03, hair: '#2B242B' };   // look {young: true}: the same person in a flashback
  const people = {
    // sticky-rice seller, about 55 -> 70
    xoi(age = 55, over = {}) { const k = over.young ? 0 : clamp((age - 55) / 15);
      return person(Object.assign({ grey: lerp(0.18, 0.95, k), stoop: lerp(0.1, 0.72, k), wrinkles: lerp(0.3, 1, k), hairStyle: 'bun', hat: k < 0.6 ? 'nonBack' : null,
        top: k < 0.6 ? 'blouse' : 'cardigan', topColor: mix('#A6563C', '#8C6E73', k), innerColor: '#EADCC0', apron: k < 0.6 ? '#EBD9B0' : null,
        bottomColor: '#3D3440', wide: 0.8, shoe: '#6A4A3A', build: 1.1 }, over.young ? Object.assign({}, YOUNG, { hairStyle: 'pony', hat: null, apron: null, topColor: '#C9785A' }) : null, over)); },
    // factory worker, about 50 -> 65
    worker(age = 50, over = {}) { const k = over.young ? 0 : clamp((age - 50) / 15);
      return person(Object.assign({ grey: lerp(0.06, 0.82, k), stoop: lerp(0.04, 0.5, k), wrinkles: lerp(0.18, 0.9, k), hairStyle: k < 0.6 ? 'pony' : 'bob',
        top: k < 0.6 ? 'uniform' : 'cardigan', topColor: mix('#5F84A8', '#A98A5C', k), innerColor: '#E9DEC6', badge: k < 0.6 ? PAL.terracotta : false,
        bottomColor: mix('#2F3B5C', '#4A4250', k), wide: 0.25, shoe: '#4A3F4A', skin: '#E6B48E', build: 1.03 }, over.young ? Object.assign({}, YOUNG, { topColor: '#7FA3C4' }) : null, over)); },
  };

  // ---------- more people (paper mode): an older man, the grown children, a counter clerk
  Object.assign(people, {
    // retired worker (man), about 60 -> 75: cap and shirt, later a cardigan
    retiree(age = 62, over = {}) { const yg = over.young || age < 40, k = yg ? 0 : clamp((age - 60) / 15);
      return person(Object.assign({ gender: 'm', grey: lerp(0.45, 1, k), stoop: lerp(0.1, 0.62, k), wrinkles: lerp(0.45, 1, k), hairStyle: 'short', hat: k < 0.5 ? 'cap' : null, hatColor: '#5B6B7C',
        top: k < 0.5 ? 'shirt' : 'cardigan', topColor: mix('#8C9A78', '#8A6F5A', k), innerColor: '#EADCC0', bottomColor: mix('#4B4640', '#55494A', k), wide: 0.3, shoe: '#4A3B33',
        skin: '#DCA57E', build: 1.1 }, yg ? Object.assign({}, YOUNG, { hat: null, top: 'uniform', topColor: '#6F8FA6', sleeve: 'short', bottomColor: '#3A4257' }) : null, over)); },
    // son, about 35 -> 50
    son(age = 35, over = {}) { const k = clamp((age - 35) / 15);
      return person(Object.assign({ gender: 'm', grey: lerp(0, 0.4, k), stoop: lerp(0, 0.1, k), wrinkles: lerp(0.05, 0.4, k), hairStyle: 'short', hair: '#2B242B',
        top: 'shirt', topColor: mix('#C9953F', '#A9834A', k), sleeve: 'short', bottomColor: '#37405C', wide: 0.2, shoe: '#3F3540', skin: '#E0AB82', build: 1.06 }, over.young ? YOUNG : null, over)); },
    // daughter, about 35 -> 50
    daughter(age = 35, over = {}) { const k = clamp((age - 35) / 15);
      return person(Object.assign({ gender: 'f', grey: lerp(0, 0.35, k), stoop: lerp(0, 0.08, k), wrinkles: lerp(0.04, 0.38, k), hairStyle: 'bob', hair: '#2E2630',
        top: 'shirt', topColor: mix('#B5677A', '#9C6F78', k), innerColor: '#F1E3BE', bottomColor: '#3F4A66', wide: 0.3, shoe: '#5B4236', skin: '#E8B892', build: 0.98 }, over.young ? YOUNG : null, over)); },
    // clerk behind an office counter, about 30 -> 45
    clerk(age = 32, over = {}) { const k = clamp((age - 30) / 15);
      return person(Object.assign({ gender: 'f', grey: lerp(0, 0.3, k), wrinkles: lerp(0.02, 0.3, k), hairStyle: 'bun', hair: '#2B2530',
        top: 'uniform', topColor: '#3F4F80', badge: PAL.ochre, bottomColor: '#2B3049', wide: 0.2, shoe: '#3A3340', skin: '#EABB96', build: 0.98 }, over.young ? YOUNG : null, over)); },
    // factory worker (man), about 50 -> 65: blue uniform with a badge, later a cardigan
    workerM(age = 50, over = {}) { const k = over.young ? 0 : clamp((age - 50) / 15);
      return person(Object.assign({ gender: 'm', grey: lerp(0.1, 0.85, k), stoop: lerp(0.04, 0.5, k), wrinkles: lerp(0.2, 0.9, k), hairStyle: 'short',
        top: k < 0.6 ? 'uniform' : 'cardigan', topColor: mix('#5F84A8', '#8A7A5C', k), innerColor: '#E9DEC6', badge: k < 0.6 ? PAL.terracotta : false,
        bottomColor: mix('#2F3B5C', '#4A4250', k), wide: 0.2, shoe: '#4A3F4A', skin: '#DDA882', build: 1.08 }, over.young ? YOUNG : null, over)); },
    // someone you cannot see (the voice on the phone): a dark silhouette with a headset; look {headset: false} takes the headset off
    shadow(age = 40, over = {}) { return person(Object.assign({ gender: 'm', hairStyle: 'short', shadow: true, headset: true, top: 'shirt', build: 1.06 }, over)); },
  });
  // ---------- more poses (paper mode)
  Object.assign(POSE, {
    read: { lean: 4, head: 9, armN: [18, 78], handF: 'handN' },             // looks down at what the hands hold
    point: { lean: 2, head: -4, armN: [98, 12], armF: [4, 14] },             // near arm points forward and up
    open: { head: -3, armN: [12, 46], armF: [10, 30] },                      // open hands: asking, explaining
    slump: { lean: 9, head: 12, armN: [0, 4], armF: [4, 6] },                // shoulders down
    lookUp: { lean: -2, head: -13, armN: [6, 22], armF: [8, 16] },
    count: { head: 6, armN: [26, 104], armF: [22, 96] },                     // counts on the fingers in front of the chest
    call: { head: -2, handN: 'ear', armF: [4, 14] },                         // near hand at the ear (a phone in it)
    ride: { lean: 16, head: -8, bob: -50, legN: [80, 108], legF: [84, 112], handN: [198, -268], handF: [206, -272] },   // on a motorbike drawn 1.9x (P.props.motorbike), feet on the footboard
  });

  Object.assign(P, { person, puppet, EMO, blink, walk, stride, mixPose, people });
  Object.assign(P.POSE, POSE);
})();
