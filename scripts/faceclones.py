"""Story pictures in which several people are the same man: one face, one cap, one pose, repeated across the frame.

  PY scripts/faceclones.py JOB        every media/scenes picture; exit 1 on !!; qa/faceclones-*.jpg shows the flagged ones

Story 16 (2026-11-29): the user opened V010 and saw five soldiers in a row with one and the same face ("các nhân vật trong 1
hình y nhau"). The prompt had said "German Wehrmacht soldiers ... turning their heads in unison": a plural with no
individuals in it, and Z-Image fills such a group with copies of one man. The defect check had looked for bad hands and
ears, not for clones. Measured on that story with a face model (insightface buffalo_l, cosine of the face embeddings inside
one picture): the pictures that look like clones (010 five in a row, 501 four leaning on a wall, 489 four eating, 338 two
identical guards, 130, 569) have a most-alike pair of 0.45-0.54; ordinary group pictures stay under 0.40 (185 of 200).
The measure is rough on small or turned faces, so it finds the clear cases; the reviewer's sheet check stays (STORY_MODE).

  !! picture-clones   3 or more faces and a most-alike pair >= 0.45
  !  the same with 2 faces, or a pair of 0.40-0.45: listed to look at

Remedy: remake the beat with a prompt that describes the people one by one (two or three individuals: age, build, face,
facial hair, what each is doing, where each looks), the rest as a blurred background; never "soldiers ... in unison",
"a row of", "a line of men" as the subject.
Needs the Python that has insightface (the one Whisper/ComfyUI tools use); the script starts itself there.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
CLONE, NEAR = 0.45, 0.40


def face_python():
    import os
    home = Path.home()
    for c in (os.environ.get('WHISPER_PYTHON'), sys.executable, home / 'AppData/Local/Programs/Python/Python313/python.exe',
              home / 'AppData/Local/Programs/Python/Python312/python.exe'):
        if c and Path(c).exists() and subprocess.run([str(c), '-c', 'import insightface, cv2'], capture_output=True).returncode == 0:
            return str(c)
    raise RuntimeError('no Python with insightface found: set env WHISPER_PYTHON')


def judge(rows):
    """rows: [(picture, number of faces, most-alike pair)]. Returns findings (level, id, message)."""
    bad = sorted((r for r in rows if r[1] >= 3 and r[2] >= CLONE), key=lambda r: -r[2])
    look = [r for r in rows if r not in bad and r[1] >= 2 and r[2] >= NEAR]
    out = []
    if bad:
        out.append(('!!', f'picture-clones:{bad[0][0]}', f'{len(bad)} picture(s) show several people with one and the same face: '
                    + ', '.join(f'{n} ({k} faces, {v:.2f})' for n, k, v in bad[:40])
                    + '. Remake each with the people described one by one (two or three individuals: age, build, face, facial hair, what each does, where each looks) and the rest as '
                    'a blurred background; "soldiers ... in unison", "a row of", "a line of men" as the subject makes copies of one man. qa/faceclones-*.jpg shows them'))
    if look:
        out.append(('!', 'picture-clones-near', f'{len(look)} picture(s) with people who look much alike, look at them: ' + ', '.join(n for n, _, _ in look[:40])))
    return out


def key_of(d):
    sc = sorted((Path(d) / 'media' / 'scenes').glob('*.png'))
    return f'{len(sc)}|{int(max(s.stat().st_mtime for s in sc))}|1' if sc else ''


def run(job):
    import numpy as np, cv2
    from insightface.app import FaceAnalysis
    from common import job_dir
    d = Path(job_dir(job)); scenes = sorted((d / 'media' / 'scenes').glob('*.png'))
    app = FaceAnalysis(name='buffalo_l', providers=['CUDAExecutionProvider', 'CPUExecutionProvider']); app.prepare(ctx_id=0, det_size=(640, 640))
    rows = []
    for f in scenes:
        im = cv2.imdecode(np.fromfile(str(f), dtype=np.uint8), cv2.IMREAD_COLOR)
        faces = [x for x in app.get(im) if (x.bbox[2] - x.bbox[0]) >= 28 and x.det_score >= 0.5] if im is not None else []
        top = 0.0
        if len(faces) >= 2:
            E = np.stack([x.normed_embedding for x in faces]); S = E @ E.T; np.fill_diagonal(S, 0); top = float(S.max())
        rows.append((f.name, len(faces), top))
    finds = judge(rows)
    (d / 'qa').mkdir(exist_ok=True)
    (d / 'qa' / 'faceclones.json').write_text(json.dumps({'key': key_of(d), 'finds': finds, 'rows': rows}, ensure_ascii=False), encoding='utf-8')
    for f in (d / 'qa').glob('faceclones-*.jpg'):
        f.unlink()
    from PIL import Image, ImageDraw
    bad = [r for r in rows if r[1] >= 2 and r[2] >= NEAR]; bad.sort(key=lambda r: -r[2]); W, H = 640, 360
    for s in range(0, len(bad), 9):
        part = bad[s:s + 9]; sheet = Image.new('RGB', (W * 3, H * ((len(part) + 2) // 3)))
        for i, (n, k, v) in enumerate(part):
            im = Image.open(d / 'media' / 'scenes' / n).convert('RGB').resize((W, H)); dr = ImageDraw.Draw(im)
            dr.rectangle((0, 0, 200, 16), fill=(0, 0, 0)); dr.text((4, 2), f'{n}  {k} faces  {v:.2f}', fill=(255, 220, 0)); sheet.paste(im, ((i % 3) * W, (i // 3) * H))
        sheet.save(d / 'qa' / f'faceclones-{s // 9 + 1:02d}.jpg', quality=86)
    return finds


def check(d):
    """For the gate: the stored result when no scene picture changed since, else a fresh run."""
    d = Path(d); key = key_of(d)
    if not key:
        return []
    f = d / 'qa' / 'faceclones.json'
    try:
        j = json.loads(f.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        j = {}
    if j.get('key') != key:
        try:
            r = subprocess.run([face_python(), str(Path(__file__).resolve()), d.name], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=3600)
            j = json.loads(f.read_text(encoding='utf-8'))
        except Exception as e:  # noqa: BLE001
            return [('!!', 'picture-clones:not-run', f'scripts/faceclones.py could not look at the pictures ({str(e)[:160]})')]
        if j.get('key') != key:
            return [('!!', 'picture-clones:not-run', 'scripts/faceclones.py did not finish: ' + (r.stdout + r.stderr)[-300:])]
    return [tuple(x) for x in j.get('finds', [])]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        import insightface, cv2  # noqa: F401
    except ImportError:
        sys.exit(subprocess.run([face_python(), str(Path(__file__).resolve())] + sys.argv[1:]).returncode)
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    found = run(sys.argv[1])
    for lv, i, m in found:
        print(lv, i, m)
    print(f'{len(found)} finding(s)'); sys.exit(1 if any(f[0] == '!!' for f in found) else 0)
