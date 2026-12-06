"""Drawn-character (K.doll) budget for a film's shot list. Film 75 egg style for key human moments with no real picture; floor and cap.

Called from each film's `plan.py check` (and runnable alone: PY scripts/dollcheck.py JOB, reads timeline.json).
A doll scene is scenes/src/NAME.js that calls `K.doll(`. Rules (user, 2026-11-02; cap raised to 35 % on 2026-11-03 because film 75 at 31 % did well with viewers):
  - at least MIN_SHARE of the running time (2026-11-14: after film 75 the "last resort" wording left films 76-Barbarossa at 0-2 %,
    all maps and graphs, which the user found dry; drawn people now carry the key human moments in the film 75 egg style);
  - at most MAX_SHARE of the shots and of the running time;
  - no limit on doll shots in a row and dolls are allowed in the opening (2026-11-14: the user dropped the old
    "max 2 in a row" and "none in the first 60 s" rules; film 75 opened on dolls and ran them in sequences, and viewers liked it);
  - each doll scene file states what real media was searched for: a `// no-real-media: ...` comment.
"""
import json, re, sys
from pathlib import Path

MIN_SHARE, MAX_SHARE = 0.15, 0.35  # 0.10 until 2026-11-03: film 75 (31 %) was well received by viewers, so the user lifted the cap
REASON = re.compile(r'//\s*no-real-media:\s*\S')


def doll_scenes(d):
    out = {}
    for f in (Path(d) / 'scenes' / 'src').glob('*.js'):
        if f.name.startswith('_'):
            continue
        s = f.read_text(encoding='utf-8')
        if 'K.doll(' in s or 'K.stage(' in s:  # K.stage (film 6) draws dolls from a config
            out[f.stem] = bool(REASON.search(s))
    return out


def check(d, shots):
    """shots: list of dicts with t0, t1, src ('scene:NAME', 'pick:..', ...). Prints findings, returns the warning count."""
    dolls = doll_scenes(d)
    is_doll = [s['src'].startswith('scene:') and s['src'][6:] in dolls for s in shots]
    n = sum(is_doll); total = sum(s['t1'] - s['t0'] for s in shots) or 1
    secs = sum(s['t1'] - s['t0'] for s, k in zip(shots, is_doll) if k)
    warn = 0
    msg = f'drawn characters: {n}/{len(shots)} shots ({n / max(len(shots), 1):.0%}), {secs:.0f}s of {total:.0f}s ({secs / total:.0%}); limit {MAX_SHARE:.0%}'
    if n > MAX_SHARE * len(shots) or secs > MAX_SHARE * total:
        msg = '!! ' + msg + ': replace dolls with real pictures, modern stand-ins (illustrative), maps or plain graphics'
        warn += 1
    elif secs < MIN_SHARE * total:
        msg = '!! ' + msg + f': below the {MIN_SHARE:.0%} floor; draw the key human moments (decisions, meetings, orders, soldiers, civilians) as K.doll scenes (target 20-30 %), add missing costumes to the kit doll()'
        warn += 1
    print(msg)
    used = {s['src'][6:] for s, k in zip(shots, is_doll) if k}
    for name in sorted(used):
        if not dolls[name]:
            print(f'!! scenes/src/{name}.js draws dolls without a "// no-real-media: <what was searched>" line'); warn += 1
    warn += face_check(d, [s for s, k in zip(shots, is_doll) if k])
    return warn


# Faces (user 2026-12-07, film 3 Enola Gay: "búp bê mặt biểu cảm gần như y nhau, cứ như xài lại ... nên đa dạng chuẩn theo voice").
# The kit draws only these; film 3's group editors wrote 'neutral', 'stern', 'serious', 'talk' 49 times and every one came out calm.
FACES = {'calm', 'grim', 'shock', 'dead', 'shout', 'smile', 'angry', 'determined', 'tense', 'fear', 'worry', 'sad', 'talk'}
FACE_FOR = {  # the sentence's emotion (sentences.json) -> faces that fit it; 'neutral', 'question', 'hook' take any face
    'tense': {'grim', 'tense', 'worry', 'fear', 'determined', 'angry', 'shock', 'shout'},
    'urgent': {'shout', 'tense', 'fear', 'shock', 'determined', 'angry', 'talk'},
    'dramatic': {'shock', 'fear', 'shout', 'angry', 'tense', 'grim', 'dead', 'determined', 'sad'},
    'somber': {'sad', 'grim', 'worry', 'dead'},
    'triumphant': {'smile', 'shout', 'determined'},
    'reflective': {'calm', 'sad', 'worry', 'smile', 'talk'},
}
MAX_FACE_SHARE, MIN_FACES = 0.40, 6  # over the film's doll scenes, once there are at least 8 of them
FACE_RX = re.compile(r'''\bface\s*:\s*['"]([A-Za-z_-]+)['"]''')
# Same egg everywhere, so the pose carries the difference too (user 2026-12-07 "nghĩa là vẫn tái sử dụng hả?"): arms and eyes.
POSE_RX = re.compile(r'''\b(arm|look)\s*:\s*['"](point|salute|head|binoculars|phone|raise|wave|left|right|up|down)['"]''')
MIN_POSED = 0.25


def scene_faces(d, name):
    """The literal face names a doll scene uses; a scene that names none draws the default 'calm'."""
    s = (Path(d) / 'scenes' / 'src' / f'{name}.js').read_text(encoding='utf-8')
    return set(FACE_RX.findall(s)) or ({'?'} if re.search(r'\bface\s*[:,]', s) else {'calm'})


def face_check(d, doll_shots):
    d = Path(d); warn = 0
    names = sorted({s['src'][6:] for s in doll_shots})
    faces = {n: scene_faces(d, n) for n in names}
    bad = {}
    for n, fs in faces.items():
        for f in fs - FACES - {'?'}:
            bad.setdefault(f, []).append(n)
    for f, ns in sorted(bad.items()):
        print(f'!! doll face "{f}" does not exist in the kit (it draws as calm) in {len(ns)} scene(s): {", ".join(ns[:6])}'
              f'{" ..." if len(ns) > 6 else ""}; use one of {", ".join(sorted(FACES))}'); warn += 1
    drawn = {n: {f if f in FACES else 'calm' for f in fs - {'?'}} for n, fs in faces.items()}  # an unknown name draws calm
    known = {n: fs for n, fs in drawn.items() if fs}
    if len(known) >= 8:
        tally = {}
        for fs in known.values():
            for f in fs:
                tally[f] = tally.get(f, 0) + 1
        top, k = max(tally.items(), key=lambda x: x[1])
        if k > MAX_FACE_SHARE * len(known) or len(tally) < MIN_FACES:
            print(f'!! doll faces repeat: "{top}" in {k}/{len(known)} doll scenes, {len(tally)} different faces in the film '
                  f'({", ".join(f"{f} {c}" for f, c in sorted(tally.items(), key=lambda x: -x[1]))}); at most {MAX_FACE_SHARE:.0%} '
                  f'for one face and at least {MIN_FACES} faces: give each doll the face its sentence is read with (FACE_FOR)'); warn += 1
        posed = [n for n in known if POSE_RX.search((d / 'scenes' / 'src' / f'{n}.js').read_text(encoding='utf-8'))]
        if len(posed) < MIN_POSED * len(known):
            print(f'!! doll poses: only {len(posed)}/{len(known)} doll scenes give a doll an arm or a look (at least {MIN_POSED:.0%}): '
                  f"use o.arm 'point'|'salute'|'head'|'binoculars'|'phone'|'raise'|'wave' and o.look 'left'|'right'|'up'|'down' "
                  f'where the narration has the act (sheet templates/archival/scenes/doll_faces.jpg)'); warn += 1
    try:  # the narration's emotion under each doll shot
        sents = json.loads((d / 'sentences.json').read_text(encoding='utf-8'))
        sents = sents if isinstance(sents, list) else sents['sentences']
        timing = json.loads((d / 'voice' / 'timing.json').read_text(encoding='utf-8'))['sentences']
    except (OSError, ValueError, KeyError):
        return warn
    emo = {s['id']: s.get('emotion', 'neutral') for s in sents}
    miss = []
    for s in doll_shots:
        fs = known.get(s['src'][6:])
        if not fs:
            continue
        for sid, tm in timing.items():
            e = emo.get(sid, 'neutral')
            if e in FACE_FOR and tm['start'] < s['t1'] and s['t0'] < tm['end'] and not (fs & FACE_FOR[e]):
                miss.append(f'{s["src"][6:]} @{s["t0"]:.0f}s {sid} {e} ({"/".join(sorted(fs))})'); break
    if miss:
        print(f'!! {len(miss)} doll shot(s) whose faces do not fit the narration (sentence emotion -> faces in FACE_FOR, scripts/dollcheck.py): '
              + '; '.join(miss[:8]) + (' ...' if len(miss) > 8 else '')); warn += 1
    return warn


if __name__ == '__main__':
    d = Path(sys.argv[1]) if Path(sys.argv[1]).is_dir() else Path(__file__).resolve().parents[1] / 'projects' / sys.argv[1]
    tl = json.loads((d / 'timeline.json').read_text(encoding='utf-8'))
    tr = next(t for t in tl['tracks'] if t.get('id') == 'video')
    shots = []
    for c in tr['clips']:
        m = re.match(r'media/scene-([\w-]+)\.\w+$', c.get('src') or '')
        shots.append({'t0': c['start'], 't1': c['end'], 'src': f'scene:{m.group(1)}' if m else c.get('src') or ''})
    sys.exit(1 if check(d, shots) else 0)
