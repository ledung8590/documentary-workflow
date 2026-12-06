"""Paper mode (brief.json "genre": "giay"), the step after `paper.py apply`: animated devices and sound effects.

  PY scripts/paper_fx.py JOB [--force] [--no-render]

1. Devices. Every shot with `dev` gets a one-line stub projects/<id>/paper/P###.js (window.SCENE = P.shotScene(shot, film,
   seconds)), rendered by `node scripts/jsscene.mjs <stub> media/paper/P###.mp4 --engine paper` at the film's fps, and its
   still clip on the timeline becomes that video clip (same start, end and anchors). The device's key moment (`dev.at`:
   the card turns, the gauge reaches its mark, the covered card lands, the first calendar page tears, the first tab lands)
   is put on its word: the stub carries `dev.t` in seconds from the clip's start. A stub that did not change (same shot,
   times, kit files, fps) is not rendered again (paper/hashes.json); --force renders all, --no-render only writes stubs.
2. SFX, from the shot data alone: a word tag appearing (`words[].at`), a strike (`words[].strike`), the device moments,
   a split divider, thinned to GAP seconds apart (devices first), each on its word and UNDER dB below the voice; plus one
   quiet ambience bed where a run of shots enters a set (the first one opens the film at 0:00). Clips carry `paper_fx`;
   a rerun replaces them and leaves any other clip of the sfx track alone.

The maps below are the whole configuration: event kind -> sound, set -> ambience.
"""
import hashlib, json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import paper as PAPER  # noqa: E402
import timeline as TL  # noqa: E402

# ---- devices (the numbers mirror scenes/paper/shot.js: DEVS, dynOf, drawDev)
DEV_T = 1.2                                                    # kit default: seconds into the shot where a device starts
DEV_PIN = {'flip': 0.7, 'gauge': 0.7, 'years': 0.7, 'cover': 0.15, 'tabs': 0.15}   # earliest start (the first three drop in before)
DEV_TAIL = 0.35                                                # a device is finished this long before its shot ends


def dev_dur(dev):
    k = dev.get('kind')
    if dev.get('dur'):
        return float(dev['dur'])
    if k == 'years':
        delta = float(dev['span']) if dev.get('span') is not None else float(dev.get('to', 0)) - float(dev.get('from', 0))
        return max(2.5, min(16, max(3, round(delta))) * 0.42)
    if k == 'tabs':
        return 0.55 + min(6, max(1, round(float(dev.get('n') or dev.get('value') or 4)))) * 0.2
    return {'flip': 0.6, 'cover': 0.8, 'gauge': 2.2}.get(k, 1.0)


def dev_lead(kind, dur):
    """Seconds from the device's start to its key moment: the card is edge-on (flip), the mark lands (gauge), the covered
    card arrives (cover), the first tab is down (tabs), the first page tears (years)."""
    return {'flip': 0.5 * dur, 'gauge': 0.8 * dur, 'cover': 0.75 * dur, 'tabs': 0.45}.get(kind, 0.0)


def dev_timing(dev, key, length):
    """(t, dur, key moment) in seconds from the clip's start. key = where `dev.at` falls in the clip, None without it.
    The key moment stays on the word; when the device cannot start early enough it runs faster, never below half speed."""
    kind = dev.get('kind'); dur = dev_dur(dev); pin = DEV_PIN.get(kind, 0.15)
    if key is None:
        t = float(dev['t']) if isinstance(dev.get('t'), (int, float)) else DEV_T
        if t + dur > length - DEV_TAIL:
            t = min(t, pin)
    else:
        t = key - dev_lead(kind, dur)
        if t < pin and kind in ('flip', 'gauge', 'cover'):
            f = dev_lead(kind, 1.0)
            dur = min(dur, max(0.5 * dur, (key - pin) / f)); t = key - f * dur
        t = max(pin if key >= pin else 0.0, t)
    dur = max(0.4, min(dur, length - DEV_TAIL - t))
    return round(t, 3), round(dur, 3), round(t + dev_lead(kind, dur), 3)


def scene_shot(shot, start, end, timing):
    """The shot as the kit animates it: anchors become seconds from the clip's start (`dev.t`, `dev.dur`, `words[].t`,
    `words[].strikeT`). Returns (shot, key moment in clip seconds, note or None)."""
    s = json.loads(json.dumps(shot)); length = end - start; note = None

    def rel(a):
        return PAPER.anchor(a, timing)[1] - start
    words = []
    for w in s.get('words') or []:
        if isinstance(w, dict):
            w = {k: v for k, v in w.items() if k not in ('t', 'strikeT')}
            if w.get('at') and rel(w['at']) > 0.05:
                w['t'] = round(rel(w['at']), 3)          # a tag whose word came before the cut is there from the first frame
            if w.get('strike') and rel(w['strike']) > 0.05:
                w['strikeT'] = round(rel(w['strike']), 3)  # past the clip's end: not struck in this shot
        words.append(w)
    if 'words' in s:
        s['words'] = words
    for w in s.get('who') or []:                          # expression change on a word
        if isinstance(w.get('then'), dict) and w['then'].get('at'):
            w['then'] = {'emo': w['then'].get('emo'), 't': round(rel(w['then']['at']), 3)}
    if s.get('punch'):                                    # quick push-in on a word (hook shots)
        k = rel(s['punch'])
        s['punchT'] = round(k, 3) if 0.0 <= k < length else None
        if s['punchT'] is None:
            note = f'{s["id"]}: punch {s["punch"]} is outside the shot: no push-in'
    if s.get('hook') is None and start < PAPER.HOOK_S:
        s['hook'] = True
        if start < 0.05:
            s['enter'] = False   # 0:00 shows the person already there (no empty set as the film's first frame)
    if not s.get('dev'):
        return s, None, note
    dev = s['dev']; key = None
    if dev.get('at'):
        key = rel(dev['at'])
        if not 0.0 <= key < length:
            note = f'{s["id"]}: dev.at {dev["at"]} is {key:+.2f} s from the shot\'s start, outside its {length:.2f} s: the device runs untimed'
            key = None
    t, dur, k = dev_timing(dev, key, length)
    if key is not None and abs(k - key) > 0.1:
        note = f'{s["id"]}: the {dev["kind"]} reaches its moment {k - key:+.2f} s off its word (the word comes {key:.2f} s into the shot): move the shot\'s anchor earlier'
    dev['t'], dev['dur'] = t, dur
    return s, k, note


def stub_text(shot, film, seconds):
    j = lambda o: json.dumps(o, ensure_ascii=False, separators=(', ', ': '))  # noqa: E731
    return f'window.SCENE = P.shotScene({j(shot)}, {j(film)}, {seconds:g});\n'


def kit_hash():
    h = hashlib.sha1()
    for p in sorted((ROOT / 'scenes' / 'paper').glob('*')):
        if p.suffix in ('.js', '.css') or p.name == 'engine.html':
            h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()


def write_stubs(d, sj, spans, timing, fps, kit=''):
    """Stubs of every device shot that is on the timeline. Returns [{id, stub, out, seconds, hash, key, note}]; a stub file
    is rewritten only when its text changes."""
    out = []; (d / 'paper').mkdir(exist_ok=True); own = d / 'paper' / 'film.js'
    own = own.read_text(encoding='utf-8') + '\n' if own.exists() else ''   # the film's own sets and people (P.filmSet, P.filmPerson) go before the scene
    for s in sj.get('shots') or []:
        if s.get('id') not in spans or not (s.get('dev') or spans[s['id']][0] < PAPER.HOOK_S):
            continue   # animated clips: device shots, and every shot of the opening (hook)
        a, b = spans[s['id']]; seconds = round(round((b - a) * fps) / fps, 4)
        shot, key, note = scene_shot(s, a, b, timing)
        text = own + stub_text(shot, sj.get('film') or {}, seconds); p = d / 'paper' / f'{s["id"]}.js'
        if not p.exists() or p.read_text(encoding='utf-8') != text:
            p.write_text(text, encoding='utf-8', newline='\n')
        out.append({'id': s['id'], 'stub': p, 'out': d / 'media' / 'paper' / f'{s["id"]}.mp4', 'seconds': seconds, 'key': key, 'note': note,
                    'hash': hashlib.sha1(f'{text}|{fps}|{kit}'.encode('utf-8')).hexdigest()})
    return out


def render_stubs(d, stubs, fps, force=False, log=print, workers=6):  # 6 at a time: bench 2026-12-06 (jsscene.mjs)
    """Render the stubs that changed. Returns (ids rendered, rendered seconds, wall seconds)."""
    hp = d / 'paper' / 'hashes.json'; old = json.loads(hp.read_text(encoding='utf-8')) if hp.exists() else {}
    todo = [s for s in stubs if force or old.get(s['id']) != s['hash'] or not s['out'].exists()]
    if not todo:
        return [], 0.0, 0.0

    def one(s):
        t0 = time.time(); s['out'].parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(['node', str(ROOT / 'scripts' / 'jsscene.mjs'), str(s['stub']), str(s['out']), '--fps', str(fps), '--engine', 'paper', '--look', 'none'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=ROOT)
        return s, r, time.time() - t0
    t0 = time.time(); done = []; bad = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for s, r, sec in ex.map(one, todo):
            if r.returncode or not s['out'].exists():
                bad.append(f'{s["id"]}: {(r.stderr or r.stdout).strip()[-400:]}'); old.pop(s['id'], None); continue
            old[s['id']] = s['hash']; done.append(s['id'])
            log(f'  {s["id"]}.mp4  {s["seconds"]:.2f} s in {sec:.1f} s')
    hp.write_text(json.dumps(old, indent=1), encoding='utf-8')
    if bad:
        raise SystemExit('device clip(s) did not render:\n' + '\n'.join(f'!! {b}' for b in bad))
    return done, sum(s['seconds'] for s in todo), time.time() - t0


# ---- sound effects
SOUND = {  # event kind -> (sound in assets/sfx, seconds played, dB under the voice, take or None = the takes in turn)
    'flip': ('cardflip', 1.0, 16, None),        # the number card turns over
    'years': ('papertear', 2.5, 16, '02'),      # calendar pages tear off (el_02: three pages)
    'gauge': ('stamp', 0.6, 14, None),          # the gauge's mark lands
    'cover': ('paperslide', 1.5, 16, None),     # the covered card comes down
    'tabs': ('paperslap', 1.0, 16, None),       # numbered tabs drop in
    'strike': ('pencil', 1.5, 16, None),        # a word is struck through
    'tag': ('paperslap', 1.0, 16, None),        # a word tag is put down
    'divider': ('paperslide', 1.5, 14, None),   # the divider of a split shot
    'punch': ('paperslap', 1.0, 16, None),      # the camera's push-in on a word (hook shots)
}
RANK = ('flip', 'years', 'gauge', 'punch', 'cover', 'tabs', 'strike', 'tag', 'divider')   # what survives the thinning first
# set -> bed. Empty on purpose (user 2026-12-04: the market bed and the other set beds were noisy for a 55+ audience);
# only the opening keeps one very quiet room tone so 0:00 is not silent. Put a set back here only if the user asks.
AMBIENCE = {}
OPEN_BED = 'ambroom'            # a film that opens outside those sets (table, board): quiet room tone, so 0:00 is not silent
GAP, GAP_SHORT, LONG_FILM = 20.0, 10.0, 300.0   # seconds between spot effects (docs/SOUND.md); films under 5 min: 8
BED_GAP, BED_MAX, BED_MIN, BED_UNDER = 12.0, 4.0, 3.0, 30   # beds: apart, longest, shortest (s), dB under the voice
PRE = 0.04                      # a sound's first transient lands this long after its clip starts (the file's lead-in is skipped)
MAX_GAIN = 24.0
PEAK_MAX = -9.0                # dBFS: no effect's loudest sample goes over this after its gain (short clicks matched by loudness alone come out sharp)


def _moved(a, timing, t):
    """Anchor a with its offset changed so that it resolves to t."""
    return {**a, 'offset': round(a.get('offset', 0.0) + t - TL.resolve(a, timing), 3)}


def _word(t, timing):
    """The word being spoken at t (for the report), or the pause it falls in."""
    ws = [(w['start'], str(w.get('w', ''))) for k in sorted(timing, key=lambda k: timing[k]['start']) for w in timing[k].get('words') or []]
    hit = [w for a, w in ws if a <= t + 0.02]
    return hit[-1] if hit and any(v['start'] - 0.02 <= t <= v['end'] for v in timing.values()) else 'pause'


def events(sj, spans, timing):
    """Every moment of the shot list that could carry a sound, in time order:
    [{t, kind, shot, anchor, on}] (anchor resolves to t; `on` = the spoken word it sits on)."""
    out = []
    for s in sj.get('shots') or []:
        if s.get('id') not in spans:
            continue
        a, b = spans[s['id']]; sa = PAPER.anchor(s['at'], timing)[0]
        add = lambda kind, an, t: out.append({'t': round(t, 3), 'kind': kind, 'shot': s['id'], 'anchor': _moved(an, timing, t), 'on': _word(t, timing)})  # noqa: E731
        for w in s.get('words') or []:
            for key, kind in (('at', 'tag'), ('strike', 'strike')):
                if isinstance(w, dict) and w.get(key):
                    an, t = PAPER.anchor(w[key], timing)
                    if a - 0.05 <= t < b - 0.2:      # in another shot the tag is simply there (or already struck)
                        add(kind, an, max(t, a))
        dev = s.get('dev')
        if dev and dev.get('kind') in SOUND:
            _, key, _ = scene_shot(s, a, b, timing)
            an = PAPER.anchor(dev['at'], timing)[0] if dev.get('at') and a <= PAPER.anchor(dev['at'], timing)[1] < b else sa
            add(dev['kind'], an, a + key)
        if s.get('layout') == 'split':
            add('divider', sa, a + 0.15)
        if s.get('punch'):
            an, t = PAPER.anchor(s['punch'], timing)
            if a <= t < b:
                add('punch', an, t)
    return sorted(out, key=lambda e: e['t'])


def thin(evs, gap):
    """Keep events at least `gap` s apart: device moments first, then strikes, tags, dividers; earlier wins a tie."""
    keep = []
    for e in sorted(evs, key=lambda e: (RANK.index(e['kind']), e['t'])):
        if all(abs(e['t'] - k['t']) >= gap for k in keep):
            keep.append(e)
    return sorted(keep, key=lambda e: e['t'])


def beds(sj, spans, timing):
    """One ambience bed where a run of shots enters a set, BED_GAP apart; the film's first frame always gets one."""
    runs = []
    for s in sj.get('shots') or []:
        if s.get('id') not in spans:
            continue
        a, b = spans[s['id']]; st = s.get('set') if isinstance(s.get('set'), str) and s.get('set') in AMBIENCE else None
        if runs and runs[-1]['set'] == st:
            runs[-1]['end'] = b
        else:
            runs.append({'set': st, 'start': a, 'end': b, 'shot': s['id'], 'anchor': PAPER.anchor(s['at'], timing)[0]})
    out = []
    for k, r in enumerate(runs):
        first = k == 0 and r['start'] <= 0.15
        name = AMBIENCE.get(r['set']) or (OPEN_BED if first else None)
        length = min(BED_MAX, r['end'] - r['start'] + 1.0)
        if name and length >= BED_MIN and (not out or r['start'] - out[-1]['t'] >= BED_GAP):
            out.append({'t': r['start'], 'kind': 'bed', 'sound': name, 'length': round(length, 2), 'shot': r['shot'], 'set': r['set'],
                        'anchor': _moved(r['anchor'], timing, r['start']), 'on': _word(r['start'], timing)})
    return out


def _onset(p, _cache={}):
    """Seconds to the file's first transient (first 20 ms at a quarter of its peak): generated effects start with silence."""
    if str(p) not in _cache:
        import numpy as np
        from common import load_audio
        x = np.abs(load_audio(p, 22050)); n = 441
        env = x[:len(x) // n * n].reshape(-1, n).max(axis=1) if len(x) >= n else x
        hit = np.nonzero(env > 0.25 * (env.max() or 1.0))[0]
        _cache[str(p)] = (float(hit[0]) * 0.02 if len(hit) else 0.0, len(x) / 22050)
    return _cache[str(p)]


def _peak(p, src_in, length):
    """Loudest sample (dBFS) of the part of a file that plays."""
    import numpy as np
    from common import load_audio
    x = np.abs(load_audio(p, 22050)[int(src_in * 22050):int((src_in + length) * 22050)])
    return 20 * float(np.log10(max(float(x.max()) if len(x) else 0.0, 1e-6)))


def sfx_clips(d, sj, spans, timing, dur, fps, log=print):
    """The paper SFX clips of a film (not yet on the timeline) and the rows for the report."""
    import story as ST
    VI = ST._lufs(d / 'voice' / 'voice.wav'); fx = []; rows = []; turn = {}
    spots = thin(events(sj, spans, timing), GAP if dur >= LONG_FILM else GAP_SHORT)
    for e in beds(sj, spans, timing):
        first = e['t'] <= 0.15
        c = ST.sfx_clip(fx, log, e['sound'], e['anchor'], e['length'], VI - BED_UNDER, fade_in=0.3 if first else 0.8, fade_out=round(min(2.5, e['length'] / 2), 2), **{'in': 'steady'})
        if c is None:
            log(f'!! no sound assets/sfx/{e["sound"]} for the set "{e["set"]}"'); continue
        c.update({'paper_fx': 'bed', 'paper_shot': e['shot'], '_t': e['t']}); rows.append((e, c, BED_UNDER))
    for e in spots:
        name, length, under, f = SOUND[e['kind']]
        takes = sorted(p for p in (ROOT / 'assets' / 'sfx' / name).glob('el_*.*') if p.suffix in ('.mp3', '.wav'))
        if not takes:
            log(f'!! no sound assets/sfx/{name} for "{e["kind"]}"'); continue
        p = next((q for q in takes if q.stem == f'el_{f}'), None) or takes[turn.get(name, 0) % len(takes)]
        turn[name] = turn.get(name, 0) + 1
        on, total = _onset(p); src_in = round(max(0.0, on - PRE), 2); length = round(min(length, total - src_in), 2)
        c = ST.sfx_clip(fx, log, name, _moved(e['anchor'], timing, e['t'] - (on - src_in)), length, VI - under, f=p.stem[3:],
                        fade_out=round(min(0.3, length / 3), 2), **{'in': src_in})
        c.update({'paper_fx': e['kind'], 'paper_shot': e['shot'], '_t': e['t'] - (on - src_in)}); rows.append((e, c, under))
    cut = {}
    for c in fx:
        if c['gain_db'] > MAX_GAIN:
            log(f'!! {c["src"].split("sfx/")[-1]} would need {c["gain_db"]:+.1f} dB to sit under the voice: held at {MAX_GAIN:+.0f}, replace the file')
            c['gain_db'] = MAX_GAIN
        over = c['gain_db'] + _peak(ROOT / c['src'].replace('../../', '', 1), c.get('in', 0.0), c['end']) - PEAK_MAX
        if over > 0:   # quieter than asked, never louder
            c['gain_db'] = round(c['gain_db'] - over, 1); cut[id(c)] = over
        length = c['end']; c['start'] = TL.snap(max(0.0, c.pop('_t')), fps); c['end'] = TL.snap(c['start'] + length, fps); c['frame'] = round(c['start'] * fps)
    return fx, [(e, c, round(u + cut.get(id(c), 0.0))) for e, c, u in rows], VI


def spans_of(tl):
    return {c['paper_shot']: (c['start'], c['end']) for t in tl['tracks'] if t['id'] == 'video' for c in t['clips'] if c.get('paper_shot')}


def place(tl, d, spans, stubs, fx):
    """Write the result into the timeline (inside the store's transaction): device stills -> their video clips, the sfx
    track's paper clips replaced. Returns the summary line."""
    now = spans_of(tl); swapped = 0; stale = []
    ready = {s['id']: s for s in stubs if s['out'].exists()}
    for c in next(t for t in tl['tracks'] if t['id'] == 'video')['clips']:
        s = ready.get(c.get('paper_shot'))
        if not s:
            continue
        if now[c['paper_shot']] != spans.get(c['paper_shot']):
            stale.append(c['paper_shot']); continue      # the shot moved while its clip rendered: run the step again
        if not str(c.get('src', '')).endswith('.mp4'):
            c['paper_still'] = c.get('src')
        for k in ('motion', 'layers'):                   # the scene carries its own slow drift; no still-image move over it
            c.pop(k, None)
        c.update({'src': s['out'].relative_to(d).as_posix(), 'kind': 'video', 'grade': 'none', 'paper_dev': True}); swapped += 1
    tr = next(t for t in tl['tracks'] if t['id'] == 'sfx')
    keep = [c for c in tr['clips'] if not c.get('paper_fx')]; used = {c.get('id') for t in tl['tracks'] for c in t['clips'] if not c.get('paper_fx')}
    n = 0
    for c in sorted(fx, key=lambda c: c['start']):
        n += 1
        while f'X{n:03d}' in used:
            n += 1
        c['id'] = f'X{n:03d}'
    tr['clips'] = sorted(keep + fx, key=lambda c: c['start'])
    return (f'{swapped} device clip(s) on the timeline, {sum(1 for c in fx if c["paper_fx"] != "bed")} spot SFX, {sum(1 for c in fx if c["paper_fx"] == "bed")} ambience bed(s)'
            + (f'; !! {", ".join(stale)} moved meanwhile: run again' if stale else ''))


def run(job, force=False, render=True, log=print):
    sys.path.insert(0, str(ROOT / 'studio'))
    import core as C
    d = PAPER.job_dir(job)
    sj, timing, dur = PAPER.load(d)
    proj = C.Project(d.name); tl = json.loads(proj.read_bytes().decode('utf-8')); fps = tl['fps']
    spans = spans_of(tl)
    if not spans:
        raise SystemExit(f'no paper clips on the timeline of {d.name}: run PY scripts/doc.py paper {d.name} apply first')
    stubs = write_stubs(d, sj, spans, timing, fps, kit_hash())
    for s in stubs:
        if s['note']:
            log(f'!! {s["note"]}')
    if render and stubs:
        done, sec, wall = render_stubs(d, stubs, fps, force, log)
        log(f'devices: {len(done)} of {len(stubs)} clip(s) rendered' + (f', {sec:.1f} s of picture in {wall:.1f} s ({wall / sec:.1f} s per second, 3 at a time)' if done else ' (unchanged)'))
    fx, rows, VI = sfx_clips(d, sj, spans, timing, dur, fps, log)
    res, tag = proj.transact(lambda t: place(t, d, spans, stubs, fx), who='agent', why='paper fx')
    log(f'sfx: voice {VI:.1f} LUFS; spot effects {min([u for _, c, u in rows if c["paper_fx"] != "bed"] or [0])}-'
        f'{max([u for _, c, u in rows if c["paper_fx"] != "bed"] or [0])} dB under it, beds {BED_UNDER} dB (LUFS of the part that plays)')
    for e, c, under in sorted(rows, key=lambda r: r[1]['start']):
        log(f'  {c["start"]:6.2f} s  {c["src"].split("sfx/")[-1]:24s} {e["kind"]:8s} {e["shot"]}  on "{e["on"]}"  {c["end"] - c["start"]:.1f} s  -{under} dB ({c["gain_db"]:+.1f})')
    log(f'{res}\ntimeline.json saved (etag {tag}). Next: PY scripts/gate.py {d.name} plan')
    return res


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1:
        sys.exit(__doc__)
    run(args[0], force='--force' in sys.argv, render='--no-render' not in sys.argv)


if __name__ == '__main__':
    main()
