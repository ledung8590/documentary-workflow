"""Paper films (/gengiay): what an earlier paper film already said or showed (user 2026-12-05: "khâu kiểm duyệt trùng tương tự
gentruyen hay genvideo"; then "chia subagents rẻ soát + thằng chính tự sửa ko cần hỏi tôi").

  PY scripts/paperrepeat.py script JOB      the script against earlier paper scripts (before the voice is made)
  PY scripts/paperrepeat.py pictures JOB    the stills against earlier paper films' stills (after paperstills.mjs)

Earlier films are the ones scripts/paper_done.py kept in published/paper/<id>/ (script.txt, stills/), plus every other paper
project still in projects/. The niche repeats itself easily: the same law, the same rates, app-written scripts with the same
opening, the same worked example ("165 nghìn lên 330 nghìn ở tháng thứ 121") and the same chapter plan.

The machine only finds CANDIDATES; a cheap reviewer (sub-agent) judges each one and the main agent fixes the real repeats
itself (docs/PAPER_MODE.md steps 2 and 5). The verdicts go in qa/repeat-seen.txt, one line per candidate:
    S012 | trùng: same worked example told the same way          (the main agent then rewrites S012)
    S040 | khác: the law number, said in other words              (cleared)
    P118 | khác: same office, another corner and other people     (cleared)
A candidate with no line, or with "trùng", is a !! until it is fixed (then it is no longer a candidate). An opening that
repeats an earlier film's opening is always !!: it cannot be cleared, only rewritten.

Measures (first calibration, 2026-12-05, one earlier film; tighten them when real repeats show up):
  script   a sentence of 8+ words whose word 3-grams overlap an earlier sentence by SENT_SAME (Jaccard): candidate;
           in the first OPEN_N sentences: !! opening; more than TEXT_SHARE of the script's word 5-grams in one earlier
           script: !! (too much shared text, whatever the reviewer says); a number phrase ("165 nghìn", "tháng thứ 121")
           of an earlier script: listed for the reviewer when NUM_MIN or more are shared with one film.
  pictures CLIP (imagerepeat.py) >= PIC_SAME and the same arrangement in the frame (layout >= PIC_LAYOUT): candidate.
           All paper stills share one style and frame, so CLIP alone is high for any two of them: the layout is needed.
"""
import argparse, json, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
SENT_SAME, OPEN_N, TEXT_SHARE, NUM_MIN = 0.5, 3, 0.08, 4
PIC_SAME, PIC_LAYOUT = 0.93, 0.5   # kit test 2026-12-05: same still 1.00/1.00; same set, other person and slot 0.91/0.42; other sets 0.70-0.85
SEEN = 'repeat-seen.txt'


def job_dir(job):
    from common import job_dir as jd
    return Path(jd(job))


def earlier(d, what):
    """[(film id, path)] of earlier paper films: script.txt or the stills folder."""
    out = []
    for p in sorted((ROOT / 'published' / 'paper').glob('*')):
        f = p / ('script.txt' if what == 'script' else 'stills')
        if f.exists() and p.name != d.name:
            out.append((p.name, f))
    for p in sorted((ROOT / 'projects').glob('*')):
        if p.resolve() == d.resolve() or not (p / 'brief.json').exists():
            continue
        try:
            if json.loads((p / 'brief.json').read_text(encoding='utf-8')).get('genre') != 'giay':
                continue
        except ValueError:
            continue
        f = p / ('script.txt' if what == 'script' else 'media/paper')
        if f.exists() and p.name not in {n for n, _ in out}:
            out.append((p.name, f))
    return out


def norm(s):
    s = unicodedata.normalize('NFC', s.lower())
    return re.sub(r'[^\w\s]', ' ', s)


def sentences(text):
    parts = [p.strip() for p in re.split(r'(?<=[.!?…])\s+|\n+', text) if p.strip()]
    return [p for p in parts if len(norm(p).split()) >= 3]


def grams(words, n):
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


NUM = re.compile(r'(?:tháng thứ|năm thứ|mức|khoảng|gần|hơn)?\s*\d[\d.,]*\s*(?:%|phần trăm|nghìn|ngàn|triệu|tỷ|đồng|tháng|năm|tuổi)', re.I)


def numbers(text):
    return {re.sub(r'\s+', ' ', m.group(0).strip().lower()) for m in NUM.finditer(text)}


def seen(d):
    f = d / 'qa' / SEEN; out = {}
    if f.exists():
        for ln in f.read_text(encoding='utf-8').splitlines():
            if '|' in ln:
                k, v = ln.split('|', 1); out[k.strip()] = v.strip().lower()
    return out


def cleared(verdicts, key):
    v = verdicts.get(key, '')
    return v.startswith('khác') or v.startswith('khac')


def script(d, write=True):
    """[(level, id, message)]; writes qa/repeat-script.md with every candidate for the reviewer."""
    f = d / 'script.txt'
    if not f.exists():
        return []
    text = f.read_text(encoding='utf-8'); mine = sentences(text)
    mw = [norm(s).split() for s in mine]; m5 = grams(norm(text).split(), 5)
    out, cands, rows = [], [], []
    verdicts = seen(d)
    for film, p in earlier(d, 'script'):
        old_text = p.read_text(encoding='utf-8', errors='replace'); old = sentences(old_text)
        og = [(s, grams(norm(s).split(), 3)) for s in old]
        share = len(m5 & grams(norm(old_text).split(), 5)) / max(1, len(m5))
        if share > TEXT_SHARE:
            out.append(('!!', f'paper-repeat-text:{film}', f'{share:.0%} of this script\'s word runs are in the script of {film} (limit {TEXT_SHARE:.0%}): '
                        'it retells that film; rewrite the parts listed in qa/repeat-script.md in your own words and structure'))
        for i, w in enumerate(mw):
            if len(w) < 8:
                continue
            g = grams(w, 3); best = max(((len(g & h) / max(1, len(g | h)), s) for s, h in og), default=(0, ''))
            if best[0] >= SENT_SAME:
                sid = f'S{i + 1:03d}'
                if i < OPEN_N:
                    out.append(('!!', f'paper-repeat-open:{sid}', f'{sid} opens the film like {film} does ("{best[1][:80]}"): write another opening (the hook rules, PAPER_MODE step 2)'))
                cands.append(sid); rows.append(f'| {sid} | {film} | {best[0]:.2f} | {mine[i]} | {best[1]} |')
        shared = sorted(numbers(text) & numbers(old_text))
        if len(shared) >= NUM_MIN:
            key = f'NUM:{film}'; cands.append(key)
            rows.append(f'| {key} | {film} | {len(shared)} | the same figures: {", ".join(shared[:20])} | (is a worked example retold, or are these the law\'s rates?) |')
    if write:
        (d / 'qa').mkdir(exist_ok=True)
        (d / 'qa' / 'repeat-script.md').write_text(
            '# Script lines like an earlier paper film\n\nFor each row write one line in qa/repeat-seen.txt: `ID | trùng: why` or `ID | khác: why`.\n'
            '"trùng" = the same idea told the same way, or the same worked example (same person, same figures) retold. "khác" = a fact any film on the '
            'topic must state (a law number, a rate, a deadline) said in this film\'s own words.\n\n| id | earlier film | score | this script | earlier script |\n|---|---|---|---|---|\n'
            + '\n'.join(rows) + '\n', encoding='utf-8')
    open_ = [c for c in cands if any(o[1] == f'paper-repeat-open:{c}' for o in out)]
    todo = [c for c in cands if c not in open_ and not cleared(verdicts, c)]
    if todo:
        out.append(('!!', 'paper-repeat-script', f'{len(todo)} script candidate(s) like an earlier paper film not cleared ({", ".join(todo[:15])}): a cheap reviewer judges '
                    f'qa/repeat-script.md into qa/{SEEN}; rewrite every "trùng" yourself (PAPER_MODE step 2), then run scripts/paperrepeat.py script again'))
    return out


def pictures(d):
    """[(level, id, message)]; writes qa/repeat-pics-*.jpg (this still | the earlier one) for the reviewer."""
    import imagerepeat as IR
    stills = sorted(p for p in (d / 'media' / 'paper').glob('P*.jpg') if re.fullmatch(r'P\d+', p.stem)) if (d / 'media' / 'paper').exists() else []
    olds = [(film, f) for film, p in earlier(d, 'pictures') for f in sorted(p.glob('P*.jpg')) if re.fullmatch(r'P\d+', f.stem)]
    if not stills or not olds:
        return []
    key = f'{len(stills)}|{int(max(s.stat().st_mtime for s in stills))}|{len(olds)}'
    cache = d / 'qa' / 'repeat-pics.json'
    try:
        j = json.loads(cache.read_text(encoding='utf-8'))
        pairs = j['pairs'] if j.get('key') == key else None
    except (OSError, ValueError, KeyError):
        pairs = None
    if pairs is None:
        import subprocess
        py = IR.torch_python()
        code = ('import json,sys; sys.path.insert(0, r"%s"); import imagerepeat as IR; a=json.load(open(sys.argv[1],encoding="utf-8"));'
                'E=IR.embed(a["new"]).astype("float32"); O=IR.embed(a["old"]).astype("float32"); S=E@O.T; r=[]\n'
                'for i in range(len(a["new"])):\n j=int(S[i].argmax()); r.append([i, j, float(S[i, j])])\n'
                'print(json.dumps(r))') % str(Path(__file__).resolve().parent)
        (d / 'qa').mkdir(exist_ok=True); tmp = d / 'qa' / 'repeat-pics-in.json'
        tmp.write_text(json.dumps({'new': [str(s) for s in stills], 'old': [str(f) for _, f in olds]}), encoding='utf-8')
        res = subprocess.run([py, '-c', code, str(tmp)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if res.returncode:
            return [('!!', 'paper-repeat-pics', 'the picture comparison did not run: ' + (res.stderr or res.stdout)[-300:])]
        pairs = []
        for i, j, sim in json.loads(res.stdout.strip().splitlines()[-1]):
            if sim >= PIC_SAME:
                lay = IR.layout(stills[i], olds[j][1])
                if lay >= PIC_LAYOUT:
                    pairs.append([stills[i].stem, olds[j][0], str(olds[j][1]), round(sim, 3), round(lay, 2)])
        cache.write_text(json.dumps({'key': key, 'pairs': pairs}, ensure_ascii=False), encoding='utf-8')
        sheets(d, pairs)
    verdicts = seen(d)
    todo = [p for p in pairs if not cleared(verdicts, p[0])]
    if not todo:
        return []
    return [('!!', 'paper-repeat-pics', f'{len(todo)} still(s) look like a still of an earlier paper film, not cleared: '
             + ', '.join(f'{p[0]} ~ {p[1][:30]} {Path(p[2]).stem} ({p[3]:.2f}/{p[4]:.2f})' for p in todo[:20])
             + f'. A cheap reviewer looks at qa/repeat-pics-*.jpg and writes qa/{SEEN}; redraw every "trùng" yourself (another place or corner of it, '
             'other people, another angle, what the sentence names in front; PAPER_MODE step 5), then run scripts/paperrepeat.py pictures again')]


def sheets(d, pairs):
    from PIL import Image, ImageDraw
    for f in (d / 'qa').glob('repeat-pics-*.jpg'):
        f.unlink()
    W, H = 480, 270
    for s in range(0, len(pairs), 12):
        part = pairs[s:s + 12]; sheet = Image.new('RGB', (W * 4, H * ((len(part) + 1) // 2)))
        for i, (sid, film, other, sim, lay) in enumerate(part):
            for k, (src, lab) in enumerate(((d / 'media' / 'paper' / f'{sid}.jpg', f'this film {sid}'), (other, f'{sim:.2f}/{lay:.2f} {film[:22]} {Path(other).stem}'))):
                try:
                    im = Image.open(src).convert('RGB').resize((W, H))
                except Exception:
                    im = Image.new('RGB', (W, H))
                dr = ImageDraw.Draw(im); dr.rectangle((0, 0, 330, 18), fill=(0, 0, 0)); dr.text((4, 3), lab, fill=(255, 220, 0))
                sheet.paste(im, (((i % 2) * 2 + k) * W, (i // 2) * H))
        sheet.save(d / 'qa' / f'repeat-pics-{s // 12 + 1:02d}.jpg', quality=86)


def check(d, stage='plan'):
    """For the gate: the script always, the pictures from the studio stage on (when the stills exist)."""
    d = Path(d)
    return script(d, write=False) + (pictures(d) if stage != 'plan' else [])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', choices=['script', 'pictures']); ap.add_argument('job')
    a = ap.parse_args(); sys.stdout.reconfigure(encoding='utf-8')
    d = job_dir(a.job)
    finds = script(d) if a.what == 'script' else pictures(d)
    for lv, _, msg in finds:
        print(lv, msg)
    n = sum(1 for f in finds if f[0] == '!!')
    print(f'paperrepeat {a.what}: {n} to fix (!!)' + (f'; candidates in qa/repeat-{"script.md" if a.what == "script" else "pics-*.jpg"}' if n else ''))
    sys.exit(1 if n else 0)


if __name__ == '__main__':
    main()
