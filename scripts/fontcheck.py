"""Glyph check before the draft render: every character the film shows must exist in the font that draws it,
otherwise it renders as an empty box (film 74, 2026-10-31: "→" is not in Oswald).

  PY scripts/fontcheck.py JOB      exit 1 and list each missing character with where it is used

Checked: overlay text (Oswald / Plex Mono / Be Vietnam Pro), burned-in subtitles (the timeline's subtitle font),
string literals in projects/JOB/scenes/*.js, and map labels (Oswald / Be Vietnam Pro). Uppercased forms are checked too
(the renderer uppercases titles: ß -> SS)."""
import json, re, sys
from pathlib import Path
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / 'assets' / 'fonts'
FILES = {'head': 'Oswald.ttf', 'mono': 'IBMPlexMono-Regular.ttf', 'monomed': 'IBMPlexMono-Medium.ttf',
         'body': 'BeVietnamPro-SemiBold.ttf', 'bodyreg': 'BeVietnamPro-Regular.ttf', 'military': 'SairaCondensed-Bold.ttf', 'subsans': 'BeVietnamPro-SemiBold.ttf',
         'stencil': 'SairaStencilOne-Regular.ttf', 'blackops': 'BlackOpsOne-Regular.ttf'}
CMAP = {k: TTFont(str(FONTS / f)).getBestCmap() for k, f in FILES.items()}
CARD = ('head', 'mono', 'monomed', 'body', 'bodyreg')  # overlays and scenes mix these: a char must exist in all of them


def missing(s, kinds):
    out = set()
    for ch in set(s + s.upper()):
        if ch.isspace() or ord(ch) < 32:
            continue
        for k in kinds:
            if ord(ch) not in CMAP[k]:
                out.add((ch, k))
    return out


def strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)


def main(job):
    d = ROOT / 'projects' / job
    tl = json.loads((d / 'timeline.json').read_text(encoding='utf-8'))
    if (tl.get('language') or '')[:2] == 'ja':  # render.py and the scene/map engines draw Japanese films in M PLUS 1p
        jp = TTFont(str(FONTS / 'MPLUS1p-Bold.ttf')).getBestCmap()
        for k in FILES:
            CMAP[k] = jp; FILES[k] = 'MPLUS1p-Bold.ttf'
    if tl.get('look'):  # film looks draw head/body/sub text in the vintage serif (render.font, docs/STYLE.md "Film look")
        ja = (tl.get('language') or '')[:2] == 'ja'
        fn = 'ShipporiMincho-Bold.ttf' if ja else 'SourceSerif4.ttf'; cm = TTFont(str(FONTS / fn)).getBestCmap()
        for k in ('head', 'body', 'bodyreg', 'military', 'monomed'):
            CMAP[k] = cm; FILES[k] = fn
    found = {}

    def note(miss, where):
        for ch, k in miss:
            found.setdefault((ch, k), []).append(where)

    for tr in tl['tracks']:
        if tr['id'] == 'overlay':
            for c in tr['clips']:
                for s in strings(c.get('props', {})):
                    note(missing(s, CARD), f'overlay {c["id"]} "{s[:40]}"')
        elif tr['id'] != 'fx':  # the source label on every photo/film clip (Hailar 2026-11-18: Chinese/Korean Commons authors drew as boxes); fx clip names ("Ảnh tư liệu cũ") are studio labels, never drawn (film 1, 2026-12-08)
            for c in tr['clips']:
                for key in ('credit', 'caption', 'label'):
                    if isinstance(c.get(key), str):
                        note(missing(c[key], ('head', 'body')), f'{tr["id"]} {c.get("id", "")} {key} "{c[key][:40]}"')
    sub = (tl.get('subtitle_style') or {}).get('font', 'body')
    srt = d / 'voice' / 'voice.srt'
    if srt.exists():
        for line in srt.read_text(encoding='utf-8-sig').splitlines():
            if line and not line[0].isdigit():
                note(missing(line, (sub if sub in CMAP else 'body',)), f'subtitle "{line[:40]}"')
    for js in sorted((d / 'scenes').glob('*.js')):
        src = js.read_text(encoding='utf-8')
        src = re.sub(r'//[^\n]*', '', src)  # comments are never drawn
        for m in re.finditer(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"|`([^`]*)`", src):
            s = next(g for g in m.groups() if g is not None)
            if re.search(r'[A-Za-zÀ-ÿ぀-ヿ一-鿿]', s):
                note(missing(s, CARD), f'scene {js.stem} "{s[:40]}"')
    for mp in sorted((d / 'maps').glob('*.json')):
        for L in json.loads(mp.read_text(encoding='utf-8')).get('layers', []):
            for key in ('text', 'sub'):
                if L.get(key):
                    note(missing(L[key], ('head', 'body')), f'map {mp.stem} "{L[key][:40]}"')
    shots = d / 'shots.json'  # paper mode ("genre": "giay"): the kit (scenes/paper) draws these strings in Be Vietnam Pro / Source Serif 4
    if shots.exists() and json.loads((d / 'brief.json').read_text(encoding='utf-8-sig')).get('genre') == 'giay':
        kit = {'paperserif': 'SourceSerif4.ttf', 'body': FILES['body'], 'bodyreg': FILES['bodyreg']}
        CMAP['paperserif'] = TTFont(str(FONTS / kit['paperserif'])).getBestCmap(); FILES.update(kit)
        for s in strings(json.loads(shots.read_text(encoding='utf-8-sig'))):
            note(missing(s, tuple(kit)), f'shots.json "{s[:40]}"')
    if not found:
        print('fontcheck ok: every shown character exists in its font')
        return 0
    for (ch, k), where in sorted(found.items()):
        print(f'MISSING {ch!r} (U+{ord(ch):04X}) in {FILES[k]}: {len(where)}x, e.g. {where[0]}')
    return 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1]))
