"""After a paper film's upload (/gengiay, docs/PAPER_MODE.md step 10): keep what later films are checked against, delete the rest.

  PY scripts/paper_done.py JOB            dry run: what is kept, what is deleted, how many GB
  PY scripts/paper_done.py JOB --run      do it (only after the user confirms the upload)

Kept in published/paper/<id>/: paper/film.js (paper.py paper-own-copy compares the next film's sets and people with it),
the thumbnail (thumbrepeat --paper), the final script (paperrepeat.py script), the stills at 640x360 (paperrepeat.py pictures)
and the description. The row in scenes/paper/LOG.md must exist.
Project-only music and SFX move into assets/<music|sfx>/from-<id>/ (sound is the one thing films share, user 2026-12-05).
Deleted: projects/<id>/, output/<id>/ (the video is on YouTube) and the script in input/.
"""
import argparse, json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEEP = ROOT / 'published' / 'paper'
AUDIO = ('.mp3', '.wav', '.m4a', '.ogg', '.flac')


def size(p):
    if not p.exists():
        return 0
    return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob('*') if f.is_file())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('job'); ap.add_argument('--run', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    proj = ROOT / 'projects' / a.job
    brief = json.loads((proj / 'brief.json').read_text(encoding='utf-8'))
    if brief.get('genre') != 'giay':
        sys.exit(f'{a.job} is not a paper film')
    src = (json.loads((proj / 'state.json').read_text(encoding='utf-8')).get('source') or '') if (proj / 'state.json').exists() else ''
    inp = ROOT / 'input'
    script_in = [p for p in [Path(src)] if src and p.exists() and inp in p.resolve().parents]
    out = ROOT / 'output' / a.job
    keep = KEEP / a.job
    thumbs = sorted(out.glob('*.jpg')) if out.exists() else []
    film_js = proj / 'paper' / 'film.js'
    local = [f for k in ('music', 'sfx') for f in (proj / k).rglob('*') if f.is_file() and f.suffix.lower() in AUDIO]
    delete = [proj, *script_in] + ([out] if out.exists() else [])

    print(f'keep in {keep.relative_to(ROOT)}: film.js, {"thumbnail" if thumbs else "NO thumbnail"}, script.txt, stills (640x360), description')
    for f in local:
        print(f'move to library: {f.relative_to(ROOT)} -> assets/{f.relative_to(proj).parts[0]}/from-{a.job[:40]}/')
    total = 0
    for p in delete:
        s = size(p); total += s
        print(f'delete: {p.relative_to(ROOT)} ({s / 1e9:.2f} GB)')
    print(f'frees {total / 1e9:.2f} GB')
    log = ROOT / 'scenes' / 'paper' / 'LOG.md'
    logged = log.exists() and any(l.strip().startswith(f'| {a.job} ') for l in log.read_text(encoding='utf-8').splitlines())
    if not logged:
        print(f'!! scenes/paper/LOG.md has no row for {a.job}: add it first (PAPER_MODE step 9)')
    if not film_js.exists():
        print('!! no paper/film.js: this film drew no sets or people of its own')
    if not a.run:
        print('dry run: add --run after the user confirms the upload'); return
    if not logged:
        sys.exit('refused: LOG.md row missing')

    keep.mkdir(parents=True, exist_ok=True)
    if film_js.exists():
        shutil.copy2(film_js, keep / 'film.js')
    if thumbs:
        shutil.copy2(thumbs[0], keep / 'thumbnail.jpg')
    for f, n in [(proj / 'script.txt', 'script.txt'), (out / 'description_youtube.txt', 'description_youtube.txt')]:
        if f.exists():
            shutil.copy2(f, keep / n)
    stills = sorted(p for p in (proj / 'media' / 'paper').glob('P*.jpg') if p.stem[1:].isdigit()) if (proj / 'media' / 'paper').exists() else []
    if stills:   # paperrepeat.py pictures compares the next films with these
        from PIL import Image
        (keep / 'stills').mkdir(exist_ok=True)
        for p in stills:
            im = Image.open(p).convert('RGB'); im.thumbnail((640, 360)); im.save(keep / 'stills' / p.name, quality=82)
    for f in local:
        t = ROOT / 'assets' / f.relative_to(proj).parts[0] / f'from-{a.job[:40]}' / f.name
        t.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(f), t)
    for p in delete:
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    left = [p for p in delete if p.exists()]
    print('done' if not left else f'could not delete (open in another program?): {", ".join(str(p) for p in left)}')


if __name__ == '__main__':
    main()
