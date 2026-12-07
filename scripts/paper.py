"""Paper mode (brief.json "genre": "giay"): the shot list projects/<id>/shots.json -> the picture track.

  PY scripts/paper.py check JOB     structure of shots.json (ids, anchors, cast, layouts, shot lengths) and the variety rules
  PY scripts/paper.py apply JOB     one still clip per shot (media/paper/<id>.jpg from `node scripts/paperstills.mjs JOB`),
                                    from its anchor to the next shot's anchor, written through the studio store

A shot's `at` is an anchor in the grammar of templates/archival/plan.py resolve(): `S012`, `S012$` (sentence end),
`S012 "hai mươi"` (first word of the phrase), each with an optional `+0.4` / `-0.2`. Clips carry `anchor` / `end_anchor`,
so a later voice change retimes them (timeline.retime), plus `paper_shot` (the shot id) and `paper_at` (its anchor text).
"""
import hashlib, json, re, sys, unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import timeline as TL  # noqa: E402

LAYOUTS = ('stage', 'close', 'table', 'split', 'board')
MAX_SHOT, MIN_SHOT = 40.0, 2.0
# A shot with an animated device is rendered as a JS clip for its whole length (1.4 s of rendering per second):
# 2026-12-04 a device shot left as the last entry of a 5-minute shot list stretched to 27 minutes. Keep them short.
MAX_DEV = 20.0
# The opening (user 2026-12-04: "hook mà tĩnh quá, sao giữ chân được"): every shot that starts in the first HOOK_S seconds is an
# animated clip (people rise onto the stage, things drop in, words pop, harder push, `punch` push-in on a word), at most
# HOOK_MAX s long, the first one a person, and at least HOOK_PUNCH punches or devices in it.
HOOK_S, HOOK_MAX, HOOK_PUNCH = 30.0, 4.5, 2
# Easy to read for viewers 55+ (user 2026-12-04, first Codex film: 63 of 373 shots were tables of blank ruled sheets, figures were
# printed small in sheet titles, the pension comparison never put the two amounts side by side, 119 shots had nobody in them):
STILL_MAX = 0.15       # share of shots with neither a person nor a device (things on a table, words alone)
PEOPLE_MIN = 0.70      # share of shots with a person
COMPARE_EVERY = 240.0  # at least one `tiers` or `sum` figure per this many seconds of film
SUB_SIZE = 56          # burned-in subtitle size for paper films (house default 46)
# Every film draws its own sets and people (user 2026-12-05: "để nội dung luôn mới ... mỗi video phải tự hình dung vẽ mới";
# "cả người cũng thế, chỉ fx là xài lại được"): projects/<id>/paper/film.js with P.filmSet / P.filmPerson. The kit's sets and
# people are examples to learn from, never used in a film; a film.js that repeats another film's lines is a copy.
OWN_ONLY = True
COPY_MAX = 0.30        # share of a film.js's long lines that may also be in another film's film.js
SIG_MAX, RUN_MAX, LAYOUTS_MIN = 8, 6, 3   # variety inside one film (PLAN "Variety guard")
# still-image moves (render_fx.custom_box): zoom changes at most 8 %, the frame centre moves at most 4 % of the width
CAMS = {
    'push': {'from': {'zoom': 1.0}, 'to': {'zoom': 1.08}},
    'push_left': {'from': {'zoom': 1.0, 'x': 0.5}, 'to': {'zoom': 1.08, 'x': 0.47}},
    'pan_right': {'from': {'zoom': 1.08, 'x': 0.48}, 'to': {'zoom': 1.08, 'x': 0.52}},
    'pull': {'from': {'zoom': 1.08}, 'to': {'zoom': 1.0}},
    'push_right': {'from': {'zoom': 1.0, 'x': 0.5}, 'to': {'zoom': 1.08, 'x': 0.53}},
    'pan_left': {'from': {'zoom': 1.08, 'x': 0.52}, 'to': {'zoom': 1.08, 'x': 0.48}},
}
# depth layers of a still (scripts/paperstills.mjs: <id>-0.png back, -1 stage with actors, -2 foreground; -3 = frame and words,
# static): the depth each one moves at under the clip's camera move (render.Layered). The moves above have no "y": in the
# office, home and hospital sets the back wall ends at y 860, and only the floor of the stage layer (from y ~760) covers that
# edge, so a vertical move of the layers could open a strip of background colour there.
LAYER_Z = (0.3, 0.78, 1.0, None)
ANCHOR = re.compile(r'^(S\d{3,4})(\$)?(?:\s+"([^"]+)")?\s*([+-][\d.]+)?$')


def job_dir(job):
    p = Path(job)
    return p if p.is_dir() and (p / 'brief.json').exists() else ROOT / 'projects' / str(job)


def norm(w):
    return re.sub(r'[^\w]', '', unicodedata.normalize('NFC', w.lower()))


def anchor(a, timing):
    """Anchor text -> (anchor dict for timeline.resolve, time). ValueError with the reason when it does not resolve."""
    m = ANCHOR.match(str(a).strip())
    if not m:
        raise ValueError(f'bad anchor: {a}')
    sid, end, phrase, off = m.groups()
    s = timing.get(sid)
    if s is None:
        raise ValueError(f'{a}: no sentence {sid}')
    out = {'sentence': sid, 'edge': 'end' if end else 'start'}
    if phrase:
        ws = [norm(w.get('w') or w.get('text') or w.get('word', '')) for w in s.get('words') or []]
        ph = [norm(x) for x in phrase.split()]
        hit = next((i for i in range(len(ws)) if ws[i:i + len(ph)] == ph), None)
        if hit is None:
            raise ValueError(f'{a}: phrase not found in {sid}: {" ".join(ws)[:200]}')
        out = {'sentence': sid, 'word': hit}
    if off:
        out['offset'] = float(off)
    return out, round(TL.resolve(out, timing), 3)


def load(d):
    """(shots.json, {sentence id: timing}, voice duration) of a job."""
    p = d / 'shots.json'
    if not p.exists():
        raise SystemExit(f'no {p.name} in projects/{d.name}: write the shot list first')
    t = json.loads((d / 'voice' / 'timing.json').read_text(encoding='utf-8-sig'))
    return json.loads(p.read_text(encoding='utf-8-sig')), t['sentences'], float(t['duration'])


def structure(sj, timing, dur):
    """(findings, [(shot, anchor dict, start)]) : what `apply` cannot work without. Times are the shots' anchors;
    the first shot is shown from 0."""
    out, rows = [], []
    shots = sj.get('shots') if isinstance(sj, dict) else None
    if not isinstance(shots, list) or not shots:
        return [('!!', 'paper-empty', 'shots.json has no "shots" list')], []
    cast = (sj.get('film') or {}).get('cast') or {}
    seen, prev_n, prev_t = set(), -1, None
    for k, s in enumerate(shots):
        sid = str(s.get('id', ''))
        m = re.fullmatch(r'P(\d{3,4})', sid)
        if not m:
            out.append(('!!', f'paper-id:{k + 1}', f'shot {k + 1} has the id "{sid}": ids are P001, P002, ...')); sid = sid or f'#{k + 1}'
        elif sid in seen:
            out.append(('!!', f'paper-id:{sid}', f'{sid} appears twice'))
        elif int(m.group(1)) <= prev_n:
            out.append(('!!', f'paper-id:{sid}', f'{sid} comes after P{prev_n:03d}: ids go up through the list'))
        seen.add(sid); prev_n = int(m.group(1)) if m else prev_n
        if s.get('layout') not in LAYOUTS:
            out.append(('!!', f'paper-layout:{sid}', f'{sid}: layout "{s.get("layout")}" is not one of {", ".join(LAYOUTS)}'))
        for w in s.get('who') or []:
            if w.get('p') not in cast:
                out.append(('!!', f'paper-cast:{sid}', f'{sid}: character "{w.get("p")}" is not in film.cast ({", ".join(cast) or "empty"})'))
        for where, a in [(f'words "{w.get("tag", "")}" {key}', w[key]) for w in s.get('words') or [] for key in ('at', 'strike') if w.get(key)] + \
                        ([('dev at', s['dev']['at'])] if (s.get('dev') or {}).get('at') else []) +                         ([('punch', s['punch'])] if s.get('punch') else []) +                         [(f'then of {w.get("p")}', w['then']['at']) for w in s.get('who') or [] if isinstance(w.get('then'), dict) and w['then'].get('at')]:
            try:
                anchor(a, timing)
            except ValueError as e:
                out.append(('!!', f'paper-anchor:{sid}', f'{sid} {where}: {e}'))
        try:
            a, t = anchor(s.get('at', ''), timing)
        except ValueError as e:
            out.append(('!!', f'paper-anchor:{sid}', f'{sid}: {e}')); continue
        if prev_t is not None and t <= prev_t:
            out.append(('!!', f'paper-order:{sid}', f'{sid} at {t:.2f} s ({s["at"]}) is not after the shot before it ({prev_t:.2f} s)')); continue
        rows.append((s, a, t)); prev_t = t
    if rows and rows[-1][2] >= dur:
        out.append(('!!', f'paper-order:{rows[-1][0].get("id")}', f'{rows[-1][0].get("id")} starts at {rows[-1][2]:.2f} s, after the film ends ({dur:.2f} s)'))
    return out, rows


def signature(s):
    kind = lambda p: str(p if isinstance(p, str) else (p or {}).get('kind', '')).split(':')[0]  # noqa: E731
    return (s.get('layout'), json.dumps(s.get('set'), ensure_ascii=False), tuple((w.get('pose'), w.get('emo')) for w in s.get('who') or []),
            tuple(sorted(kind(p) for p in s.get('props') or [])))


def readable(sj, dur):
    """The rules that keep a paper film easy to follow for older viewers."""
    out = []; shots = sj.get('shots') or []
    if not shots:
        return out
    kind = lambda p: str(p if isinstance(p, str) else (p or {}).get('kind', '')).split(':')[0].split('@')[0]  # noqa: E731
    for s in shots:
        for p in s.get('props') or []:
            k = kind(p); args = str(p).split(':', 1)[1].split('@')[0] if isinstance(p, str) and ':' in str(p) else ''
            if k == 'paper' and args and (re.search(r'\d', args) or len(args.split()) > 4):
                out.append(('!!', f'paper-sheet-text:{s.get("id")}', f'{s.get("id")}: the sheet title "{args}" prints small: a sheet title is a short name '
                            '(at most 4 syllables, no number); put the figure in words[] with "on" so it is big'))
    still = [s.get('id') for s in shots if not s.get('who') and not s.get('dev')]
    if len(still) > STILL_MAX * len(shots):
        out.append(('!!', 'paper-still-life', f'{len(still)} shots are things on a table or words with nobody and no figure (limit {int(STILL_MAX * len(shots))}, '
                    f'{STILL_MAX:.0%}): papers, booklets and phones alone say little to an older viewer; show the person holding them and reacting, '
                    f'or turn the numbers into a figure ({", ".join(still[:12])}...)'))
    people = sum(1 for s in shots if s.get('who'))
    if people < PEOPLE_MIN * len(shots):
        out.append(('!!', 'paper-people', f'{people} of {len(shots)} shots have a person ({people / len(shots):.0%}; at least {PEOPLE_MIN:.0%}): '
                    'put the person the sentence is about in the picture, reacting to the figure'))
    figs = sum(1 for s in shots if (s.get('dev') or {}).get('kind') in ('tiers', 'sum'))
    need = int(dur // COMPARE_EVERY)
    if figs < need:
        out.append(('!!', 'paper-compare', f'{figs} tiers/sum figures for {dur / 60:.0f} minutes (at least {need}, one per {COMPARE_EVERY / 60:.0f} min): '
                    'every comparison of two or more amounts is shown side by side (tiers), every calculation as a sum'))
    return out


def own_made(sj, d):
    """Sets and people come from the film's own paper/film.js, not from the kit, and are not copied from another film."""
    out = []; f = d / 'paper' / 'film.js'
    src = f.read_text(encoding='utf-8') if f.exists() else ''
    sets = set(re.findall(r'''P\.filmSet\(\s*['"](\w+)''', src)); people = set(re.findall(r'''P\.filmPerson\(\s*['"](\w+)''', src))
    as_list = lambda v: [] if v is None else [v] if isinstance(v, str) else list(v)  # noqa: E731
    used = [(s.get('id'), x) for s in sj.get('shots') or [] if s.get('layout') != 'table' for x in as_list(s.get('set')) if x != 'table']
    bad = sorted({x for _, x in used if x not in sets})
    if bad:
        ids = [i for i, x in used if x not in sets]
        out.append(('!!', 'paper-own-set', f'{len(ids)} shots use sets that are not drawn in paper/film.js ({", ".join(bad)}): every film draws its own places '
                    f'with P.filmSet, the kit sets are only examples to read ({", ".join(ids[:10])}...)'))
    cast = (sj.get('film') or {}).get('cast') or {}
    bad = sorted({k for k, v in cast.items() if (v or {}).get('preset') not in people})
    if bad:
        out.append(('!!', 'paper-own-cast', f'cast {", ".join(bad)} use kit people: every film makes its own people with P.filmPerson in paper/film.js'))
    mine = {ln.strip() for ln in src.splitlines() if len(ln.strip()) >= 40}
    olds = sorted((ROOT / 'projects').glob('*/paper/film.js')) + sorted((ROOT / 'published' / 'paper').glob('*/film.js'))   # paper_done.py keeps them
    for g in olds:
        if mine and g.parent.parent.resolve() != d.resolve() and g.parent.resolve() != d.resolve():
            theirs = {ln.strip() for ln in g.read_text(encoding='utf-8', errors='replace').splitlines() if len(ln.strip()) >= 40}
            share = len(mine & theirs) / len(mine)
            if share > COPY_MAX:
                who = g.parent.name if g.parent.parent.name == 'paper' and g.parent.parent.parent.name == 'published' else g.parent.parent.name
                out.append(('!!', f'paper-own-copy:{who}', f'paper/film.js repeats {share:.0%} of the film.js of {who} '
                            f'(limit {COPY_MAX:.0%}): imagine and draw the places and people anew'))
    if src:
        out += cast_alike(d, cast, olds)
    return out


# A new name is not a new person (user 2026-12-07, gengiay film 2: "Nhớ có luật vẽ mới chống trùng mà, sao bà cụ y phim trước nhỉ,
# y phim 1"). Every kit puppet has the same face, so a person is told apart by what shows at a glance: hairstyle, a hat or scarf,
# how grey the hair is, the colour of the top, skin tone, the cut of the top, body and head size. Film 2's baCuDet (grey bun, mauve
# cardigan, default skin and build) matched film 1's grey-bun women. Each cue that differs scores its weight; below LOOK_MIN the
# two read as the same person.
LOOK_W = {'hairStyle': 1.0, 'hat': 1.5, 'grey': 1.0, 'topHue': 1.0, 'skin': 0.5, 'top': 0.5, 'build': 0.5, 'head': 0.5, 'apron': 0.5}
LOOK_MIN = 2.0


def _rgb(h):
    try:
        n = int(str(h)[1:7], 16); return (n >> 16, (n >> 8) & 255, n & 255)
    except (ValueError, TypeError):
        return None


def look_cues(p):
    """The at-a-glance cues of one person (a castlook.mjs look)."""
    import colorsys
    c = _rgb(p.get('topColor')); s = _rgb(p.get('skin'))
    if c:
        h, l, sat = colorsys.rgb_to_hls(*(v / 255 for v in c))
        hue = 'neutral' + ('-dark' if l < 0.35 else '-light' if l > 0.7 else '') if sat < 0.18 else f'{int(h * 12) % 12}-{"d" if l < 0.4 else "l"}'
    else:
        hue = None
    g = float(p.get('grey') or 0)
    sk = None if not s else ('light' if sum(s) / 3 > 175 else 'medium' if sum(s) / 3 > 140 else 'dark')
    b = float(p.get('build') or 1); hs = float(p.get('headScale') or 1.2)
    return {'hairStyle': p.get('hairStyle'), 'hat': p.get('hat') or 'none', 'grey': 'dark' if g < 0.3 else 'salt' if g < 0.7 else 'white',
            'topHue': hue, 'skin': sk, 'top': p.get('top'), 'build': 'slim' if b < 0.94 else 'big' if b > 1.06 else 'mid',
            'head': 'small' if hs < 1.12 else 'big' if hs > 1.26 else 'mid', 'apron': bool(p.get('apron'))}


def film_people(js):
    """{name: look} of a film.js, through scripts/castlook.mjs (node); {} when node is missing or the file does not run."""
    import subprocess
    try:
        r = subprocess.run(['node', str(ROOT / 'scripts' / 'castlook.mjs'), str(js)], capture_output=True, text=True, encoding='utf-8', timeout=60)
        return {k: v for k, v in json.loads(r.stdout or '{}').items() if v}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


def look_gap(a, b):
    ca, cb = look_cues(a), look_cues(b)
    gap = sum(w for k, w in LOOK_W.items() if ca[k] != cb[k])
    if {ca['grey'], cb['grey']} == {'dark', 'white'}:   # black hair against white hair reads as another person on its own
        gap += 1.0
    return gap, [k for k in LOOK_W if ca[k] == cb[k]]


def cast_alike(d, cast, olds):
    mine = film_people(d / 'paper' / 'film.js')
    used = {(v or {}).get('preset') for v in cast.values()} & set(mine)
    out = []
    for g in olds:
        if g.parent.parent.resolve() == d.resolve() or g.parent.resolve() == d.resolve():
            continue
        who = g.parent.name if g.parent.parent.name == 'paper' and g.parent.parent.parent.name == 'published' else g.parent.parent.name
        theirs = film_people(g)
        for n in sorted(used):
            if mine[n].get('shadow'):
                continue
            for m, q in theirs.items():
                if q.get('gender') != mine[n].get('gender') or q.get('shadow'):
                    continue
                gap, same = look_gap(mine[n], q)
                if gap < LOOK_MIN:
                    out.append(('!!', f'paper-own-look:{n}', f'{n} looks like {m} of {who} (same {", ".join(same)}): a new name is not a new '
                                'person; change at least two of hairstyle, hat/scarf, how grey the hair is, the colour of the top, and set skin, '
                                'hair colour, build and headScale yourself instead of the kit defaults'))
                    break
    return out


def log_rows(p):
    """scenes/paper/LOG.md, one table row per film, oldest first: | film | cast | accent | frame | opening set |"""
    rows = []
    for ln in p.read_text(encoding='utf-8-sig').splitlines():
        c = [x.strip() for x in ln.strip().strip('|').split('|')]
        if ln.strip().startswith('|') and len(c) >= 5 and not set(c[0]) <= set('-: ') and c[0].lower() not in ('film', 'job', 'id'):
            rows.append({'film': c[0], 'cast': norm(c[1]), 'look': norm(c[2] + c[3]), 'open': norm(c[4])})
    return rows


def variety(sj, d):
    out = []; shots = sj.get('shots') or []; film = sj.get('film') or {}
    for sig, n in Counter(signature(s) for s in shots).items():
        if n > SIG_MAX:
            ids = [s.get('id') for s in shots if signature(s) == sig]
            out.append(('!!', f'paper-signature:{hashlib.sha1(repr(sig).encode()).hexdigest()[:8]}',
                        f'{n} shots are the same picture in other words (layout {sig[0]}, set {sig[1]}, the same poses, emotions and props; '
                        f'limit {SIG_MAX}): {", ".join(map(str, ids[:12]))}: change the layout, pose, emotion or props of some'))
    run = []
    for s in shots + [None]:
        if s is not None and run and (s.get('layout'), s.get('set')) == (run[0].get('layout'), run[0].get('set')):
            run.append(s); continue
        if len(run) > RUN_MAX:
            out.append(('!!', f'paper-run:{run[0].get("id")}', f'{len(run)} shots in a row on layout {run[0].get("layout")}, set {run[0].get("set")} '
                        f'({run[0].get("id")}..{run[-1].get("id")}; limit {RUN_MAX}): cut to another layout or set in between'))
        run = [s] if s is not None else []
    used = sorted({s.get('layout') for s in shots if s.get('layout') in LAYOUTS})
    if len(used) < LAYOUTS_MIN:
        out.append(('!!', 'paper-layouts', f'the film uses {len(used)} layout(s) ({", ".join(used) or "-"}): at least {LAYOUTS_MIN} of {", ".join(LAYOUTS)}'))
    log = ROOT / 'scenes' / 'paper' / 'LOG.md'
    if log.exists():  # across films; the log is written when a film is delivered, never here
        rows = [r for r in log_rows(log) if r['film'] != d.name]
        cast = norm('+'.join(sorted(str((v or {}).get('preset', '')) for v in (film.get('cast') or {}).values())))
        look = norm(str(film.get('accent', '')) + str(film.get('frame', '')))
        first = norm(str((shots[0].get('set') if shots else '') or ''))
        for r in rows[-2:]:
            if cast and r['cast'] == cast:
                out.append(('!!', f'paper-film-cast:{r["film"]}', f'the cast pair is the one of "{r["film"]}" (one of the last two films): pick other presets'))
            if look and r['look'] == look:
                out.append(('!!', f'paper-film-look:{r["film"]}', f'accent + frame are those of "{r["film"]}" (one of the last two films): change one'))
        if rows and first and rows[-1]['open'] == first:
            out.append(('!!', f'paper-film-open:{rows[-1]["film"]}', f'the film opens on the set "{shots[0].get("set")}" like the last film "{rows[-1]["film"]}": open elsewhere'))
    return out


def check(job, quiet=False):
    """[(level, id, message)] for the gate; prints them unless quiet."""
    d = job_dir(job)
    try:
        sj, timing, dur = load(d)
    except SystemExit as e:
        finds = [('!!', 'paper-shots', str(e))]; rows = []
    except (OSError, ValueError, KeyError) as e:
        finds = [('!!', 'paper-shots', f'shots.json or voice/timing.json cannot be read: {type(e).__name__}: {e}')]; rows = []
    else:
        finds, rows = structure(sj, timing, dur)
        starts = [0.0] + [r[2] for r in rows[1:]]   # the first shot is shown from 0, the last to the end of the film
        lens = [(r[0].get('id'), b - a) for r, a, b in zip(rows, starts, starts[1:] + [dur])]
        devs = {r[0].get('id') for r in rows if r[0].get('dev')}
        for i, n in lens:
            if i in devs and n > MAX_DEV:
                finds.append(('!!', f'paper-dev-long:{i}', f'{i} has an animated device and is on screen {n:.1f} s (limit {MAX_DEV:g}): split it, the device on a short shot'))
            if n > MAX_SHOT:
                finds.append(('!!', f'paper-long:{i}', f'{i} is on screen {n:.1f} s (limit {MAX_SHOT:g}): split it'))
            elif n < MIN_SHOT:
                finds.append(('!!', f'paper-short:{i}', f'{i} is on screen {n:.1f} s (under {MIN_SHOT:g}): join it with a neighbour or move its anchor'))
        hook = [(r[0], a) for r, a in zip(rows, starts) if a < HOOK_S]
        for (s, a), (i, n) in zip(hook, lens):
            if n > HOOK_MAX:
                finds.append(('!!', f'paper-hook-slow:{i}', f'{i} opens the film and stays {n:.1f} s (hook: at most {HOOK_MAX:g} s per shot in the first {HOOK_S:g} s): split it'))
        if hook and not hook[0][0].get('who'):
            finds.append(('!!', 'paper-hook-open', f'{hook[0][0].get("id")} opens the film without a person: the first picture is a face'))
        beats = sum(1 for s, _ in hook if s.get('punch') or s.get('dev'))
        if hook and beats < HOOK_PUNCH:
            finds.append(('!!', 'paper-hook-flat', f'the first {HOOK_S:g} s have {beats} punch/device moment(s): at least {HOOK_PUNCH} (`punch` on the striking word)'))
        finds += readable(sj, dur)
        if OWN_ONLY:
            finds += own_made(sj, d)
        finds += variety(sj, d)
        if not quiet and lens:
            print(f'paper: {len(lens)} shots over {dur:.1f} s, average {sum(n for _, n in lens) / len(lens):.1f} s '
                  f'(shortest {min(n for _, n in lens):.1f}, longest {max(n for _, n in lens):.1f})')
    if not quiet:
        for lv, _, msg in finds:
            print(lv, msg)
        print(f'paper check: {sum(1 for f in finds if f[0] == "!!")} to fix (!!)')
    return finds


def build(d, tl, sj, timing, dur):
    """Fill the video track of tl (in place) from the shot list. Every other track stays as it is."""
    errs, rows = structure(sj, timing, dur)
    if errs:
        raise SystemExit('shots.json is not usable (PY scripts/paper.py check):\n' + '\n'.join(f'!! {m}' for _, _, m in errs))
    lack = [s['id'] for s, _, _ in rows if not (d / 'media' / 'paper' / f'{s["id"]}.jpg').exists()]
    if lack:
        raise SystemExit(f'{len(lack)} still(s) missing in media/paper: {", ".join(lack)}\nrender them first: node scripts/paperstills.mjs {d.name}')
    fps = tl['fps']; names = list(CAMS); order = sorted(timing, key=lambda k: timing[k]['start'])
    tail = {'sentence': order[-1], 'edge': 'end', 'offset': round(max(0.0, dur - timing[order[-1]]['end']), 3)}
    clips, prev = [], None
    for k, (s, a, _) in enumerate(rows):
        cam = s.get('cam')
        if cam not in CAMS:  # omitted (or unknown): rotate, never the move of the shot before or after
            after = rows[k + 1][0].get('cam') if k + 1 < len(rows) else None
            cam = next(n for n in names[k % len(names):] + names if n not in (prev, after))
        prev = cam
        c = {'id': f'V{k + 1:03d}', 'start': 0.0, 'end': 0.0, 'src': f'media/paper/{s["id"]}.jpg', 'kind': 'photo', 'grade': 'none',
             'motion': {'type': 'custom', 'from': dict(CAMS[cam]['from']), 'to': dict(CAMS[cam]['to']), 'ease': 'linear'},
             'anchor': a if k else {'sentence': order[0], 'edge': 'start', 'offset': -99.0},  # the first shot covers the lead-in
             'end_anchor': rows[k + 1][1] if k + 1 < len(rows) else tail,
             'paper_shot': s['id'], 'paper_at': s['at']}
        lay = [f'media/paper/{s["id"]}-{n}.png' for n in range(len(LAYER_Z))]
        if all((d / p).exists() for p in lay):  # parallax from the layers; without them the flat still moves as one picture
            c['layers'] = [{'src': p} if z is None else {'src': p, 'z': z} for p, z in zip(lay, LAYER_Z)]
        if s.get('dev'):
            c['paper_dev'] = True   # placed as its still for now; the animated clip replaces it in a later step
        c['start'] = TL.snap(max(0.0, TL.resolve(c['anchor'], timing)), fps); c['frame'] = round(c['start'] * fps)
        c['end'] = TL.snap(TL.resolve(c['end_anchor'], timing), fps)
        clips.append(c)
    next(t for t in tl['tracks'] if t['id'] == 'video')['clips'] = clips
    tl['fx'] = {**(tl.get('fx') or {}), 'subtitles': True}   # burned-in subtitles stay on (older viewers)
    tl['subtitle_style'] = {'size': SUB_SIZE, **(tl.get('subtitle_style') or {})}   # larger for 55+ eyes; a studio change wins
    return f'{len(clips)} paper stills, 0.00-{clips[-1]["end"]:.2f} s' + (f', {sum(1 for c in clips if c.get("paper_dev"))} to animate' if any(c.get('paper_dev') for c in clips) else '')


def apply(job):
    """shots.json -> the picture track of timeline.json, through the studio store. Returns the summary line."""
    sys.path.insert(0, str(ROOT / 'studio'))
    import core as C
    d = job_dir(job)
    sj, timing, dur = load(d)
    res, tag = C.Project(d.name).transact(lambda tl: build(d, tl, sj, timing, dur), who='agent', why='paper apply')
    print(f'{res}\ntimeline.json saved (etag {tag}).')
    import paper_fx   # device shots -> their animated clips (rendered only when changed), and the SFX track
    return f'{res}; {paper_fx.run(d)}'


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if len(sys.argv) != 3 or sys.argv[1] not in ('check', 'apply'):
        sys.exit(__doc__)
    if sys.argv[1] == 'apply':
        return apply(sys.argv[2])
    sys.exit(1 if any(f[0] == '!!' for f in check(sys.argv[2])) else 0)


if __name__ == '__main__':
    main()
