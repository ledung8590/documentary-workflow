"""Contact sheets of story images NNN.png (docs/STORY_MODE.md image checks, docs/ZIMAGE.md).

    PY scripts/story_sheet.py "input/<story>" JOB out.jpg 1-10          first ten, beat text under each
    PY scripts/story_sheet.py "input/<story>" JOB out.jpg 100-370:9     every 9th image from 100 to 370
    PY scripts/story_sheet.py "input/<story>" JOB out.jpg 7,30,61       chosen images
    PY scripts/story_sheet.py "input/<story>" JOB outdir --qa [SPEC]    defect check: 9 big numbered images per sheet, the
                                                                        words spoken over each picture under it,
                                                                        all images (or SPEC) -> outdir/sheet_NNN.jpg
Beat text comes from projects/JOB/beats.json ({"k", "text"}) when it exists.
"""
import json, sys, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
args = [x for x in sys.argv[1:] if x != '--qa']; qa = '--qa' in sys.argv
story, job, out = Path(args[0]), args[1], Path(args[2]); spec = args[3] if len(args) > 3 else None


def numbers(spec):
    if spec is None:
        return sorted(int(p.stem) for p in story.glob('[0-9][0-9][0-9].png'))
    if ',' in spec or '-' not in spec:
        return [int(x) for x in spec.split(',')]
    rng, _, step = spec.partition(':'); a, b = map(int, rng.split('-'))
    return list(range(a, b + 1, int(step or 1)))


def font(name, size):
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


ns = [n for n in numbers(spec) if (story / f'{n:03}.png').exists()]
# What a reviewer looks for on every sheet. One list, printed with the sheets and saved next to them, so that a new kind of
# defect the user finds joins the same check as the bad hands (user 2026-11-29: "lỗi này ngang lỗi bộ phận chân tay, phải chung nhóm kiểm").
CHECKLIST = """DEFECT CHECK: look at every numbered picture for each of these, then read the line under it.
BODY
 1. hands and limbs: 6+ fingers, fused or missing hands, 3 arms or legs, a hand from nowhere, floating parts
 2. faces: melted, doubled, abnormal ears, crossed or dead eyes
 3. merged bodies; a body cut by an object it should stand behind
PEOPLE
 4. the wrong sex for the clothes: a man in a woman's headscarf, skirt or dress; a woman's head on a man's body in trousers; a
    woman with a man's face (story 16: three village men in headscarves beside a cart; a column of men under headscarves)
 5. clones: several people with one and the same face, cap and pose (story 16, V010: five soldiers in a row)
 6. wrong age, nationality or uniform for who the line says it is; a named character who does not look like his other pictures
THINGS
 7. wrong scale (a tank or truck no bigger than the man beside it); absurd or impossible vehicles and weapons
 8. the wrong time: postwar or modern vehicles, clothes, street lamps, signs, buildings (story 16: a 1950s lorry in 1943)
 9. gibberish lettering, swastikas, modern objects
THE LINE
10. the picture shows what its line says (a named event, vehicle, crowd or place is in the frame), not another moment
Write one row per sheet: sheet name | the numbers with a defect and which one | "clean" only after all ten were looked for."""


def beat_texts():
    """{k: narration of that beat}: projects/JOB/beats.json, or the _gen/beats_*.json slices while the story is still being made."""
    out = {}
    for f in [ROOT / 'projects' / job / 'beats.json'] + sorted((ROOT / 'projects' / job / '_gen').glob('beats_*.json')):
        try:
            for b in json.loads(f.read_text(encoding='utf-8')):
                out.setdefault(b['k'], b['text'])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return out


if qa:   # 3x3 at 560x315: large enough to see ears, fingers and limbs (defect check, user rule 2026-11-12)
    # Under every picture the words spoken while it is on screen (story 14, 2026-11-28: a remake for "There was a great
    # flash and a crack" showed a quiet lamp-lit alley; the reviewers saw no anatomy defect and passed it, the user caught it
    # in the studio). The reviewer checks both: the picture is sound, and it shows what its line says.
    out.mkdir(parents=True, exist_ok=True); W, H, T, f, ft = 560, 315, 62, font('arialbd.ttf', 28), font('arial.ttf', 17)
    texts = beat_texts()
    for s in range(0, len(ns), 9):
        part = ns[s:s + 9]; sh = Image.new('RGB', (W * 3, (H + T) * 3), 'black'); d = ImageDraw.Draw(sh)
        for i, n in enumerate(part):
            x, y = (i % 3) * W, (i // 3) * (H + T)
            sh.paste(Image.open(story / f'{n:03}.png').convert('RGB').resize((W, H)), (x, y))
            d.rectangle((x, y, x + 70, y + 36), fill='yellow'); d.text((x + 4, y + 2), str(n), fill='black', font=f)
            d.multiline_text((x + 6, y + H + 3), '\n'.join(textwrap.wrap(texts.get(n, '(no beat text found)'), 66)[:3]), fill=(255, 235, 150), font=ft)
        sh.save(out / f'sheet_{part[0]:03}.jpg', quality=82)
    (out / 'CHECKLIST.txt').write_text(CHECKLIST, encoding='utf-8')
    print(f'{len(ns)} images -> {(len(ns) + 8) // 9} sheets in {out}')
    print(CHECKLIST)
    sys.exit()
bf = ROOT / 'projects' / job / 'beats.json'
beats = {b['k']: b['text'] for b in json.loads(bf.read_text(encoding='utf-8'))} if bf.exists() else {}
W, H, T, cols = 320, 180, 56, 5
rows = (len(ns) + cols - 1) // cols
sheet = Image.new('RGB', (W * cols, (H + T) * rows), 'white'); d = ImageDraw.Draw(sheet); f = font('arial.ttf', 11)
for i, n in enumerate(ns):
    im = Image.open(story / f'{n:03}.png').convert('RGB'); im.thumbnail((W, H))
    x, y = (i % cols) * W, (i // cols) * (H + T); sheet.paste(im, (x, y))
    d.multiline_text((x + 3, y + H + 2), '\n'.join(textwrap.wrap(f'{n}: ' + beats.get(n, ''), 55)[:4]), fill='black', font=f)
sheet.save(out, quality=78); print(len(ns), 'images ->', out)
