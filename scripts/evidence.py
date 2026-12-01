"""Copyright evidence pack for a finished film, after the user has uploaded it (docs/WORKFLOW.md stage 14).

  PY scripts/evidence.py JOB            dry run: what would move, copy and be fetched
  PY scripts/evidence.py JOB --run      build evidence/<film name>/
  PY scripts/evidence.py JOB --story --run   a story with real archival photos: evidence/stories/<name>/ (story_done.py calls it)

Moves (not copies) the deliverables, the media files on screen, the project's record and the input script into evidence/<film name>/,
fetches each source's licence record (NARA catalog record, Commons file metadata + page, DVIDS asset + page),
copies the music/SFX actually used from assets/ (assets stay in place for later films) and writes INDEX.csv
(film time -> file -> source -> licence) and README.md (how to answer a claim). What stays in projects/<id>/ is
regenerable cache (render/, unused candidates, studio history) and is reported, not deleted here: delete the
project folder afterwards (user rule 2026-11-03: nothing that is not evidence stays).
"""
import argparse, csv, json, os, re, shutil, sys, urllib.parse
from glob import escape as glob_escape
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT
import media as M

OWN = {'scene-': 'Own work: animated graphic rendered from scenes/*.js in this pack (illustrative)',
       'map-': 'Own work: animated map (maps/*.json); basemap EOX Sentinel-2 cloudless 2016 (CC BY 4.0), terrain AWS Terrain Tiles'}
RECORD = ['timeline.json', 'script.txt', 'STORY.md', 'FACTS.md', 'brief.json', 'sentences.json', 'LICENSES.md',
          'description_youtube.txt', 'thumbnail.py', 'scenes', 'maps', 'voice/voice.wav', 'voice/voice.srt', 'voice/words.json',
          # the edit plan that built the timeline (film 74 left these behind in projects/)
          'plan.py', 'gen_sound.py', 'shots.txt', 'overlays.txt', 'sound.txt', 'sound_scenes.txt', 'PICKS.md',
          'searches.txt', 'searches3.txt', 'build_timeline.py', 'intro.txt', 'note.txt', 'thumb',
          # stories: how every generated picture was made (sheets, prompts, beats), proof they are own work
          'beats.json', '_gen/chars.json', '_gen/zimage_jobs.json', '_gen/STUG_BRIEF.md', '_gen/PROMPT_BRIEF.md', 'media/orig']


def hms(t):
    return f'{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:06.3f}'


def licence_rows(proj):
    rows = {}
    for line in (proj / 'LICENSES.md').read_text(encoding='utf-8').splitlines():
        if line.startswith('| media/'):
            c = [x.strip() for x in line.strip('|').split('|')]
            rows.setdefault(c[0], {'page': c[1], 'author': c[2], 'licence': c[3], 'credit': c[4], 'date': c[5]})
    return rows


def asset_rows(kind):
    rows = {}
    for line in (ROOT / 'assets' / kind / 'LICENSES.md').read_text(encoding='utf-8').splitlines():
        m = re.match(r'- `([^`]+)` — (.*)', line)
        if m:
            rows[m.group(1)] = m.group(2)
    return rows


def fetch_source(page, dest):
    """Licence record of one source page into dest.json (+ dest.html for human-readable pages). Never stores keys."""
    out = {'page': page}
    try:
        if 'catalog.archives.gov/id/' in page:
            na = page.rstrip('/').split('/')[-1]; key = M._key('NARA_API_KEY')
            r = json.loads(M._get(f'https://catalog.archives.gov/api/v2/records/search?naId={na}',
                                  headers={'x-api-key': key, 'Accept': 'application/json'}))
            hits = r.get('body', {}).get('hits', {}).get('hits', [])
            out['record'] = hits[0]['_source']['record'] if hits else None
        elif 'commons.wikimedia.org' in page:
            title = urllib.parse.unquote(page.split('/wiki/')[-1])
            q = urllib.parse.urlencode({'action': 'query', 'titles': title, 'prop': 'imageinfo', 'format': 'json',
                                        'iiprop': 'url|user|timestamp|extmetadata'})
            out['record'] = json.loads(M._get(f'https://commons.wikimedia.org/w/api.php?{q}'))
            url = urllib.parse.urlsplit(page)
            path = urllib.parse.quote(url.path, safe="/%:@!$&'()*+,;=")
            dest.with_suffix('.html').write_bytes(M._get(url._replace(path=path).geturl()))
        elif 'dvidshub.net' in page:
            vid = re.search(r'/(video|image)/(\d+)', page)
            key = M._key('DVIDS_API_KEY')
            if vid and key:
                a = M._get('https://api.dvidshub.net/asset?' + urllib.parse.urlencode({'id': f'{vid.group(1)}:{vid.group(2)}', 'api_key': key}))
                out['record'] = json.loads(a.decode('utf-8', 'replace').replace(key, '<key>'))
            dest.with_suffix('.html').write_bytes(M._get(page))
        else:  # a terms page; a map credit may name two ("Natural Earth … · https://s2maps.eu/", film 115), and Natural Earth
            # answers 406 to a client that does not ask for HTML
            hdr = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36',
                   'Accept': 'text/html,application/xhtml+xml'}
            urls = re.findall(r'https?://[^\s·]+', page) or [page]
            dest.with_suffix('.html').write_bytes(b'\n'.join(f'<!-- {u} -->\n'.encode() + M._get(u, headers=hdr) for u in urls))
    except Exception as e:  # noqa: BLE001 - a dead page is itself worth recording
        out['error'] = f'{type(e).__name__}: {e}'
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    return 'error' not in out


def mv(src, dst):
    """Move; a folder some process still holds open (the studio) is copied and its emptied shell left behind.
    Windows: long script names push evidence/<name>/video/<name>.jpg past 260 chars (film 126), so use \\\\?\\ paths."""
    if os.name == 'nt':
        def lp(x):
            r = str(Path(x).resolve())  # resolve() through the F: junction already returns \\?\F:\...
            return Path(r if r.startswith('\\\\?\\') else '\\\\?\\' + r)
        src, dst = lp(src), lp(dst)
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True); shutil.rmtree(src, ignore_errors=True)
    else:
        shutil.move(str(src), dst)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('job'); ap.add_argument('--run', action='store_true')
    ap.add_argument('--name', help='folder name (default: the renamed video in output/<id>/, else the job id)')
    ap.add_argument('--keep', action='store_true', help='leave the leftovers in projects/<id>/ (default: delete them once the pack is verified)')
    ap.add_argument('--story', action='store_true', help='story with archival photos: pack under evidence/stories/ (outside the archival repeat checks)')
    a = ap.parse_args()
    proj = ROOT / 'projects' / a.job; outd = ROOT / 'output' / a.job
    vids = [p for p in outd.glob('*.mp4')] if outd.exists() else []
    name = a.name or next((p.stem for p in vids if not p.stem.startswith('video')), a.job)
    dst = ROOT / 'evidence' / ('stories' if a.story else '') / name
    base = proj if (proj / 'timeline.json').exists() else dst / 'project'  # a rerun after a partial move reads the moved record
    tl = json.loads((base / 'timeline.json').read_text(encoding='utf-8'))

    lic = licence_rows(base); amusic, asfx = asset_rows('music'), asset_rows('sfx')
    used, assets, index = {}, set(), []
    for tr in tl['tracks']:
        for c in tr['clips']:
            src = c.get('src') or (c.get('params') or {}).get('src')
            if not src or tr['id'] == 'voice':
                continue
            if src.startswith('../../assets/'):
                assets.add(src[len('../../assets/'):]); continue
            if src.startswith('media/'):
                used.setdefault(src, []).append(c)
            for u in c.get('uses', []):  # photos drawn inside a JS scene (film 6)
                used.setdefault(u, []).append(c)
    for src, cs in used.items():
        own = next((OWN[k] for k in OWN if Path(src).name.startswith(k)), None) or (
            'Own work: image generated for this story (Z-Image Turbo, local ComfyUI); prompts and character sheets in project/'
            if a.story and not src.startswith('media/commons-') and src not in lic else None)
        r = lic.get(src) or (own and {'page': '', 'author': 'this channel', 'licence': own, 'date': ''})
        for c in cs:
            index.append({'start': hms(c['start']), 'end': hms(c['end']), 'track': 'fx' if 'params' in c else 'video', 'clip': c['id'],
                          'file': src if a.story else 'media/' + Path(src).name, 'caption': c.get('caption', ''), 'source_page': (r or {}).get('page', ''),
                          'licence': (r or {}).get('licence', 'UNKNOWN - check'), 'author': (r or {}).get('author', ''),
                          'downloaded': (r or {}).get('date', ''), 'source_record': ''})
    index.sort(key=lambda r: r['start'])
    pages = sorted({r['source_page'] for r in index if r['source_page']})
    unknown = sorted({r['file'] for r in index if r['licence'].startswith('UNKNOWN')})
    size = sum((proj / s).stat().st_size for s in used if (proj / s).exists())
    print(f'-> {dst}\n{len(used)} media files on screen ({size / 1e9:.2f} GB) move, {len(pages)} source records to fetch, '
          f'{len(assets)} music/SFX files copy from assets/, deliverables in {outd} move')
    if unknown:
        print('NO LICENCE ROW:', *unknown, sep='\n  ')
    if not a.run:
        print('dry run: add --run'); return

    for sub in ('video', 'media', 'sources', 'audio', 'project'):
        (dst / sub).mkdir(parents=True, exist_ok=True)
    # 1. licence records first (nothing moved yet if the network fails badly)
    rec = {}
    def one(p):
        import hashlib  # short names: the pack folder is long and Windows paths stop at 260 chars
        slug = re.sub(r'[^A-Za-z0-9._-]+', '_', re.sub(r'^https?://(www\.)?', '', p))[:60] + '-' + hashlib.md5(p.encode()).hexdigest()[:8]
        f = dst / 'sources' / f'{slug}.json'; rec[p] = f'sources/{slug}.json'
        if f.exists():
            saved = json.loads(f.read_text(encoding='utf-8'))
            if 'error' not in saved and (saved.get('record') or f.with_suffix('.html').is_file()):
                return True  # rerun: already fetched
        return fetch_source(p, f)
    with ThreadPoolExecutor(6) as ex:
        ok = sum(ex.map(one, pages))
    print(f'source records: {ok}/{len(pages)} fetched')
    for r in index:
        r['source_record'] = rec.get(r['source_page'], '')
    # 2. move deliverables, media on screen, project record
    if outd.exists():
        for p in outd.iterdir():
            mv(p, dst / 'video' / p.name)
        shutil.rmtree(outd, ignore_errors=True)
    for src in used:
        if (proj / src).exists():
            t = dst / src if a.story else dst / 'media' / Path(src).name  # stories keep media/scenes/NNN.png apart from media/<archival>
            t.parent.mkdir(parents=True, exist_ok=True); mv(proj / src, t)
    for rel in RECORD:
        p = proj / rel
        if p.exists():
            t = dst / 'project' / rel; t.parent.mkdir(parents=True, exist_ok=True); mv(p, t)
    for f in (ROOT / 'input').glob(f'{glob_escape(name)}.*'):  # the original input script (and its job .json), as the user wrote it
        mv(f, dst / 'project' / f.name)
    # 3. copy (never move) the shared music/SFX used, with their licence lines
    lines = []
    for rel in sorted(assets):
        f = ROOT / 'assets' / rel
        if f.exists():
            t = dst / 'audio' / rel; t.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, t)
        kind, sub = rel.split('/', 1)
        lines.append(f'- `{rel}` — ' + ((amusic if kind == 'music' else asfx).get(sub) or 'see assets/' + kind + '/LICENSES.md'))
    (dst / 'audio' / 'LICENSES.md').write_text('# Music and SFX used (copied from assets/)\n\n' + '\n'.join(lines) + '\n', encoding='utf-8')
    # 4. index + readme
    with open(dst / 'INDEX.csv', 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=list(index[0])); w.writeheader(); w.writerows(index)
    STORY_NOTE = ('''- This is a fictional story. Most pictures are generated (`media/scenes/`, own work: the prompts and character sheets
  that made them are in `project/_gen/` and `project/beats.json`). Real archival photos are listed in `INDEX.csv` with their
  licence; the original downloads are in `project/media/orig/` (the on-screen copies were upscaled to 1920x1080 and graded).
  Each one carries its credit on screen (e.g. "Bundesarchiv, Bild ... / photographer / CC BY-SA 3.0 de") and in the description.
''' if a.story else '')
    (dst / 'README.md').write_text(f"""# Copyright evidence: {name}

Built {__import__('datetime').date.today()} from `projects/{a.job}` after upload.

- `video/`: the uploaded video, thumbnail, YouTube description, `LICENSES.md`, `credits.txt` and `qa.json`.
- `media/`: every picture and film clip that is on screen, as downloaded (or rendered, for own-work scenes and maps).
- `sources/`: the licence record of each source page, fetched when this pack was built:
  - NARA catalog record, including `useRestriction`;
  - Wikimedia Commons file metadata (`extmetadata`: LicenseShortName, Artist), plus the page HTML;
  - DVIDS asset record, plus the page HTML.
- `INDEX.csv`: one row per shot, giving film time, file, caption, source page, licence, author, download date and source record.
- `audio/`: copies of the music and SFX used, with their licence lines. The narration is AI voice, kept in `project/voice/voice.wav`.
- `project/`: the timeline, script, research notes, subtitles, the JS scene and map sources, and the thumbnail script.
{STORY_NOTE}
## Answering a claim or a strike
1. Find the claimed segment's time in `INDEX.csv`. It gives the file, its source page and its licence.
2. For US federal government works (NARA, DVIDS, U.S. Navy/DoD photos, NHHC), cite **17 U.S.C. § 105**: such works are not subject to copyright. A third party's re-upload of the same footage gives that party no rights in it. Attach the record in `sources/` and the source page link.
3. For CC BY or CC0 files, cite the licence and the attribution already in the video description (`video/credits.txt`).
4. Own-work animated scenes and maps: the JS sources are in `project/scenes` and `project/maps`.
5. Music and SFX: see `audio/LICENSES.md`. ElevenLabs Sound Effects are used under the Starter plan's commercial licence.
""", encoding='utf-8')
    if a.story or a.keep:   # a story's leftovers go in story_done.py, after its own copies
        print(f'done: {dst}'); return
    cleanup(proj, dst, index, len(pages))


EXTRA = ('thumb', 'intro.txt', 'note.txt')   # what the pack still needs that is not on the timeline


def reparse(p):
    """A junction or symlink: deleting through one would reach another drive (evidence/ is one)."""
    try:
        return os.path.islink(p) or bool(getattr(os.lstat(p), 'st_file_attributes', 0) & 0x400)
    except OSError:
        return True


def problems(dst, index, pages):
    """What is missing from a pack; empty = the leftovers may go."""
    out = []
    if not list((dst / 'video').glob('*.mp4')):
        out.append('no video in video/')
    if not list((dst / 'video').glob('*.jpg')):
        out.append('no thumbnail in video/')
    lost = sorted({r['file'] for r in index if not (dst / r['file']).exists()})
    if lost:
        out.append(f'{len(lost)} on-screen files not in the pack, e.g. {lost[0]}')
    bad = 0
    for f in (dst / 'sources').glob('*.json'):
        try:
            bad += 'error' in json.loads(f.read_text(encoding='utf-8'))
        except ValueError:
            bad += 1
    have = len(list((dst / 'sources').glob('*.json')))
    if have < pages or bad:
        out.append(f'source records: {have - bad}/{pages} fetched (rerun evidence.py --run)')
    for f in ('INDEX.csv', 'README.md', 'project/timeline.json'):
        if not (dst / f).exists():
            out.append(f'no {f}')
    return out


def cleanup(proj, dst, index, pages):
    """Delete the leftovers of projects/<id>/ without asking (user 2026-11-25: every film asked "delete 35 GB?"),
    but only when the pack is whole. Anything missing: nothing is deleted."""
    for rel in EXTRA:
        p = proj / rel
        if p.exists():
            t = dst / 'project' / rel; t.parent.mkdir(parents=True, exist_ok=True); mv(p, t)
    bad = problems(dst, index, pages)
    if bad:
        print(f'done: {dst}\nNOT deleted, the pack is incomplete:', *bad, sep='\n  '); sys.exit(1)
    if not proj.exists():
        print(f'done: {dst}'); return
    if proj.resolve().parent != (ROOT / 'projects').resolve() or reparse(proj):
        sys.exit(f'refused: {proj} is not a plain folder under projects/')
    links = [str(Path(r) / n) for r, ds, _ in os.walk(proj) for n in ds if reparse(Path(r) / n)]
    if links:
        sys.exit('refused: a junction inside the project, nothing deleted: ' + ', '.join(links[:3]))
    size = sum(f.stat().st_size for f in proj.rglob('*') if f.is_file())
    shutil.rmtree(proj, ignore_errors=True)
    if proj.exists():
        print(f'done: {dst}\npack verified; {proj} could not be removed completely (a studio or another program holds it open): close it and rerun')
    else:
        print(f'done: {dst}\npack verified; deleted {proj} ({size / 1e9:.1f} GB of regenerable cache)')

if __name__ == '__main__':
    main()
