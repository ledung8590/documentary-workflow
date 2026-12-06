"""Archival films (/genvideo): what an earlier film of ours already said (user 2026-12-07: "youtube gắt vụ trùng lặp giữa các
phim"; films 1-3, Bockscar, Hiroshima 44 seconds and Enola Gay, all retell the 509th, Tinian and Little Boy).

  PY scripts/scriptrepeat.py JOB        after `split` (sentences.json), before `tts --run`; the gate runs it again at plan/studio

Earlier films: evidence/*/project/script.txt (every delivered film) and every other archival project in projects/ with a script,
in the same language. The machine finds CANDIDATES in two ways; a cheap reviewer judges each one and the main agent rewrites the
real repeats itself (docs/WORKFLOW.md stage 2, "Repeats of earlier films"):
  words    a sentence of 8+ words whose word 3-grams overlap an earlier sentence by SENT_SAME (Jaccard): the same sentence
           told again; more than TEXT_SHARE of the script's word 5-grams in one earlier script: !! (it retells that film,
           whatever the reviewer says).
  meaning  a multilingual sentence embedding (MODEL, run on this machine) with cosine >= SEM_SAME to an earlier sentence:
           the same point in other words. Facts any film on the topic must state (a date, a bomb's weight) come up here too;
           the reviewer clears them when they are said in this film's own words and are not the same passage retold.
A candidate in the first OPEN_N sentences is always !!: an opening like an earlier film's cannot be cleared, only rewritten.
Verdicts go in qa/repeat-seen.txt, one line per candidate (same format as paperrepeat.py):
    S012 | trùng: the same anecdote, told in the same order        (rewrite S012, then tts --only S012)
    S040 | khác: the date of the raid, said in this film's words  (cleared)
A candidate with no line or with "trùng" is a !! until it is no longer a candidate.

Calibration 2026-12-07 on films 1-3 (same mission, three scripts by the same writer): see the constants.
"""
import argparse, hashlib, json, re, subprocess, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
SENT_SAME, SEM_SAME, OPEN_N, TEXT_SHARE, MIN_WORDS = 0.5, 0.80, 3, 0.08, 8
# Film 3 against films 1-2: 0.90 gave 5 candidates, all the same sentence retold; 0.85 gave 10; 0.80 gave 26, still mostly the
# same detail retold (Caron alone in the tail, Sweeney's blast gauges, the fuze timers) and a few shared facts (15 kilotons) for
# the reviewer to clear. YouTube is strict on repeats between a channel's videos, so 0.80.
MODEL = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
CACHE = ROOT / 'scratch' / 'scriptrepeat-cache'
SEEN = 'repeat-seen.txt'


def job_dir(job):
    p = Path(job)
    return p if p.is_dir() else ROOT / 'projects' / job


def norm(s):
    return re.sub(r'[^\w\s]', ' ', unicodedata.normalize('NFC', s.lower()))


def split(text):
    parts = [p.strip() for p in re.split(r'(?<=[.!?…。！？])\s*|\n+', text) if p.strip()]
    return [p for p in parts if len(norm(p).split()) >= 3 or re.search(r'[぀-ヿ一-鿿]', p)]


def nwords(s):
    cjk = len(re.findall(r'[぀-ヿ一-鿿]', s))
    return len(norm(s).split()) + cjk // 2  # Japanese has no spaces: two characters count as a word


def grams(words, n):
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def lang(text):
    if re.search(r'[぀-ヿ]', text):
        return 'ja'
    if len(re.findall(r'[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]', text.lower())) > len(text) / 200:
        return 'vi'
    w = norm(text).split(); c = {k: w.count(k) for k in ('the', 'and', 'der', 'die', 'und', 'el', 'los', 'que')}
    return max((('en', c['the'] + c['and']), ('de', c['der'] + c['die'] + c['und']), ('es', c['el'] + c['los'] + c['que'])), key=lambda x: x[1])[0]


def mine(d):
    """[(id, text)] of this film: sentences.json ids (they match tts --only) or L001.. from script.txt."""
    sj = d / 'sentences.json'
    if sj.exists():
        s = json.loads(sj.read_text(encoding='utf-8')); s = s if isinstance(s, list) else s['sentences']
        return [(x['id'], x['text']) for x in s]
    f = d / 'script.txt'
    return [(f'L{i + 1:03d}', t) for i, t in enumerate(split(f.read_text(encoding='utf-8')))] if f.exists() else []


def earlier(d, lg):
    out = []
    for p in sorted((ROOT / 'evidence').glob('*/project/script.txt')):
        if p.parent.resolve() != d.resolve():
            out.append((p.parent.parent.name, p))
    for p in sorted((ROOT / 'projects').glob('*/script.txt')):
        if p.parent.resolve() == d.resolve():
            continue
        try:
            g = json.loads((p.parent / 'brief.json').read_text(encoding='utf-8')).get('genre')
        except (OSError, ValueError):
            g = None
        if g not in ('story', 'giay'):
            out.append((p.parent.name, p))
    res = []; own = (d / 'script.txt').read_text(encoding='utf-8', errors='replace').strip() if (d / 'script.txt').exists() else None
    for film, p in out:
        t = p.read_text(encoding='utf-8', errors='replace')
        if lang(t) == lg and t.strip() != own:  # a copy of this film (its evidence pack) is not an earlier film
            res.append((film, t))
    return res


def embed(texts):
    """{text: vector} through MODEL in the Python that has torch; cached per text in scratch/."""
    import numpy as np
    CACHE.mkdir(parents=True, exist_ok=True)
    key = lambda t: hashlib.sha1(t.encode('utf-8')).hexdigest()
    todo = [t for t in dict.fromkeys(texts) if not (CACHE / f'{key(t)}.npy').exists()]
    if todo:
        import imagerepeat as IR
        tmp = CACHE / 'in.json'; tmp.write_text(json.dumps({'texts': todo, 'keys': [key(t) for t in todo], 'out': str(CACHE)}), encoding='utf-8')
        code = ('import json,sys,torch,numpy as np\nfrom transformers import AutoTokenizer, AutoModel\n'
                'a=json.load(open(sys.argv[1],encoding="utf-8")); dev="cuda" if torch.cuda.is_available() else "cpu"\n'
                f'tok=AutoTokenizer.from_pretrained("{MODEL}"); m=AutoModel.from_pretrained("{MODEL}").to(dev).eval()\n'
                'for i in range(0,len(a["texts"]),64):\n'
                ' b=tok(a["texts"][i:i+64],padding=True,truncation=True,max_length=128,return_tensors="pt").to(dev)\n'
                ' with torch.no_grad(): h=m(**b).last_hidden_state\n'
                ' e=(h*b["attention_mask"].unsqueeze(-1)).sum(1)/b["attention_mask"].sum(1,keepdim=True)\n'
                ' e=torch.nn.functional.normalize(e,dim=1).cpu().numpy().astype("float16")\n'
                ' for k,v in zip(a["keys"][i:i+64],e): np.save(a["out"]+"/"+k+".npy",v)\n')
        r = subprocess.run([IR.torch_python(), '-c', code, str(tmp)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise RuntimeError((r.stderr or r.stdout)[-400:])
    return {t: np.load(CACHE / f'{key(t)}.npy').astype('float32') for t in texts}


def seen(d):
    f = d / 'qa' / SEEN; out = {}
    if f.exists():
        for ln in f.read_text(encoding='utf-8').splitlines():
            if '|' in ln:
                k, v = ln.split('|', 1); out[k.strip()] = v.strip().lower()
    return out


def check(d, write=False, semantic=True):
    """[(level, id, message)] for the gate; write=True also writes qa/repeat-script.md for the reviewer."""
    d = Path(d); sents = mine(d)
    if not sents:
        return []
    text = ' '.join(t for _, t in sents); lg = lang(text)
    films = earlier(d, lg)
    if not films:
        return []
    out, cands = [], {}
    m5 = grams(norm(text).split(), 5)
    olds = []
    for film, t in films:
        share = len(m5 & grams(norm(t).split(), 5)) / max(1, len(m5))
        if share > TEXT_SHARE:
            out.append(('!!', f'film-repeat-text:{film[:40]}', f'{share:.0%} of this script\'s word runs are in the script of "{film}" (limit '
                        f'{TEXT_SHARE:.0%}): it retells that film; rewrite the passages in qa/repeat-script.md in this film\'s own words and order'))
        olds += [(film, s, grams(norm(s).split(), 3)) for s in split(t) if nwords(s) >= MIN_WORDS]
    long_ = [(i, sid, s) for i, (sid, s) in enumerate(sents) if nwords(s) >= MIN_WORDS]
    for i, sid, s in long_:
        g = grams(norm(s).split(), 3)
        best = max(((len(g & h) / max(1, len(g | h)), film, o) for film, o, h in olds), default=(0, '', ''))
        if best[0] >= SENT_SAME:
            cands[sid] = (i, 'words', best[0], best[1], best[2], s)
    if semantic and long_ and olds:
        import numpy as np
        try:
            E = embed([s for _, _, s in long_] + [o for _, o, _ in olds])
        except Exception as e:  # no model: the word layer still runs, and the gate says so
            out.append(('!', 'film-repeat-meaning', f'the meaning comparison did not run ({str(e)[-160:]}); only exact wording was compared'))
        else:
            A = np.stack([E[s] for _, _, s in long_]); B = np.stack([E[o] for _, o, _ in olds]); S = A @ B.T
            for k, (i, sid, s) in enumerate(long_):
                j = int(S[k].argmax())
                if S[k, j] >= SEM_SAME and sid not in cands:
                    cands[sid] = (i, 'meaning', float(S[k, j]), olds[j][0], olds[j][1], s)
    verdicts = seen(d)
    opens = [sid for sid, c in cands.items() if c[0] < OPEN_N]
    for sid in opens:
        out.append(('!!', f'film-repeat-open:{sid}', f'{sid} opens the film like "{cands[sid][3]}" does ("{cands[sid][4][:90]}"): write another opening'))
    todo = [sid for sid in cands if sid not in opens and not verdicts.get(sid, '').startswith(('khác', 'khac'))]
    if todo:
        out.append(('!!', 'film-repeat-script', f'{len(todo)} sentence(s) like an earlier film, not cleared ({", ".join(todo[:15])}{" …" if len(todo) > 15 else ""}): '
                    f'a cheap reviewer judges qa/repeat-script.md into qa/{SEEN}; rewrite every "trùng" yourself, then run scripts/scriptrepeat.py again'))
    if write:
        (d / 'qa').mkdir(exist_ok=True)
        rows = [f'| {sid} | {c[1]} {c[2]:.2f} | {c[3][:50]} | {c[5]} | {c[4]} |' for sid, c in sorted(cands.items(), key=lambda x: x[1][0])]
        (d / 'qa' / 'repeat-script.md').write_text(
            '# Sentences like an earlier film\n\nFor each row write one line in qa/repeat-seen.txt: `ID | trùng: why` or `ID | khác: why`.\n'
            '"trùng" = the same passage or anecdote told again (same point, same order, same details), even in other words. "khác" = a fact '
            'any film on the topic must state (a date, a name, a weight) said in this film\'s own words and serving this film\'s point.\n\n'
            '| id | how | earlier film | this script | earlier script |\n|---|---|---|---|---|\n' + '\n'.join(rows) + '\n', encoding='utf-8')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('job'); ap.add_argument('--words-only', action='store_true', help='skip the meaning comparison')
    a = ap.parse_args(); sys.stdout.reconfigure(encoding='utf-8')
    finds = check(job_dir(a.job), write=True, semantic=not a.words_only)
    for lv, _, msg in finds:
        print(lv, msg)
    n = sum(1 for f in finds if f[0] == '!!')
    print(f'scriptrepeat: {n} to fix (!!)' + ('; candidates in qa/repeat-script.md' if n else ''))
    sys.exit(1 if n else 0)


if __name__ == '__main__':
    main()
