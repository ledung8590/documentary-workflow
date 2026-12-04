"""Paper-mode thumbnail (docs/PAPER_MODE.md step 9; user 2026-12-04, "ok chốt" on the first test): the film's own paper-cut
puppet drawn by the kit, redrawn richer by the image model (no text in the picture), then the lettering set here so the
Vietnamese diacritics are always right: torn paper strips (cream with ink, or the accent colour with cream) and an optional
red ink stamp. Unlike the doodle channels of the niche (stick figures, yellow comic letters): a real paper diorama.

  PY scripts/paper_thumb.py JOB                 projects/JOB/thumbnail.json -> output/JOB/<input script name>.jpg (+ qa/thumb-small.jpg)
  PY scripts/paper_thumb.py JOB --new-bg        draw another background (the old ones stay in qa/)

thumbnail.json:
  {"ref": {<one shot entry as in shots.json, e.g. layout close, one person, a strong emotion, holding the key thing>},
     or "ref_shot": "P012" (that shot's still),
   "scene": "what the image model draws: who (age, clothes), the emotion, what they hold (any label BLANK), which side they
             take, what stays calm and empty for the text",
   "lines": [{"text": "THÁNG 121", "xy": [22, 70], "size": 130, "tone": "cream", "deg": 2},
             {"text": "GẤP ĐÔI?", "xy": [30, 365], "size": 140, "tone": "accent", "deg": -2.5}],
   "stamp": {"text": "330 NGHÌN", "xy": [566, 596], "size": 38, "deg": -6}}       (optional)
  xy = top-left in the 1280x720 output; size = the largest letter size, shrunk until the strip fits "maxw" (default 640);
  tone cream (ink letters) | accent (the film's accent colour, cream letters) | ink (dark strip, cream letters).
Every number and word comes from the script. The face is the hero: no strip may cover it (look at qa/thumb-small.jpg).
The background is cached (qa/thumb-bg-N.png, newest used); the image model runs only when none exists or with --new-bg.
After writing it runs thumbrepeat against the channel's earlier paper thumbnails (films in scenes/paper/LOG.md).
"""
import base64, json, os, random, subprocess, sys, urllib.error, urllib.request, uuid
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / 'assets' / 'fonts' / 'BeVietnamPro-SemiBold.ttf'
W, H = 1280, 720
MODEL = os.environ.get('PAPER_THUMB_MODEL', 'gpt-image-2')   # the account had only the gpt-image-2 family (2026-12-04)
INK, CREAM = (52, 36, 26), (246, 236, 214)
ACCENT = {'terracotta': (178, 74, 46), 'indigo': (46, 62, 102), 'moss': (92, 108, 62), 'ochre': (196, 146, 52), 'blue': (58, 96, 138)}
STYLE = ('Redraw this scene as a YouTube thumbnail in the SAME handmade paper-cut puppet style: flat cut-paper pieces with visible '
         'paper grain and fibres, torn and cut edges, soft layered drop shadows between paper layers, no outlines, warm muted palette '
         '(cream, kraft brown, terracotta, sage grey, indigo). It must look like a real paper diorama photographed under soft light, '
         'not a digital cartoon, not 3D, not anime.\n\nComposition for a 16:9 thumbnail: ')
TAIL = ('\n\nThe face is large and clearly readable at small size, with strong contrast against the background and a gentle '
        'vignette. Absolutely NO letters, numbers or text anywhere in the image.')


def api_key():
    k = os.environ.get('OPENAI_API_KEY')
    if not k and sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as h:
                k = winreg.QueryValueEx(h, 'OPENAI_API_KEY')[0]
        except OSError:
            k = None
    if not k:
        sys.exit('OPENAI_API_KEY not set')
    return k


def reference(d, spec, qa):
    """The kit's own picture the image model starts from."""
    if spec.get('ref_shot'):
        p = d / 'media' / 'paper' / f'{spec["ref_shot"]}.jpg'
        if not p.exists():
            sys.exit(f'{p} missing: draw the stills first (node scripts/paperstills.mjs {d.name})')
        return p
    if not spec.get('ref'):
        sys.exit('thumbnail.json needs "ref" (a shot entry) or "ref_shot"')
    film = json.loads((d / 'shots.json').read_text(encoding='utf-8-sig')).get('film') if (d / 'shots.json').exists() else spec.get('film')
    tmp = qa / 'thumbref'; tmp.mkdir(parents=True, exist_ok=True)
    (tmp / 'shots.json').write_text(json.dumps({'film': film, 'shots': [{**spec['ref'], 'id': 'P001', 'at': 'S001'}]}, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run(['node', str(ROOT / 'scripts' / 'paperstills.mjs'), str(tmp), '--force'], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=ROOT)
    if r.returncode:
        sys.exit('the reference still did not draw:\n' + (r.stderr or r.stdout)[-600:])
    return tmp / 'media' / 'paper' / 'P001.jpg'


def background(ref, scene, out):
    b = uuid.uuid4().hex
    field = lambda n, v: f'--{b}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'.encode()  # noqa: E731
    body = b''.join(field(n, v) for n, v in [('model', MODEL), ('prompt', STYLE + scene + TAIL), ('size', '1536x1024'), ('quality', 'high'), ('n', '1')])
    body += (f'--{b}\r\nContent-Disposition: form-data; name="image[]"; filename="ref.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode()
             + Path(ref).read_bytes() + f'\r\n--{b}--\r\n'.encode())
    req = urllib.request.Request('https://api.openai.com/v1/images/edits', data=body, method='POST',
                                 headers={'Authorization': f'Bearer {api_key()}', 'Content-Type': f'multipart/form-data; boundary={b}'})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=400).read())
    except urllib.error.HTTPError as e:
        sys.exit(f'image model HTTP {e.code}: {e.read()[:300].decode("utf-8", "replace")}')
    out.write_bytes(base64.b64decode(r['data'][0]['b64_json']))


def strip(im, text, size, fill, ink, xy, deg, maxw=640, seed=1):
    """A torn paper strip carrying one line, with its shadow."""
    while size > 40 and ImageFont.truetype(str(FONT), size).getlength(text) + 68 > maxw:
        size -= 2
    rnd = random.Random(seed); f = ImageFont.truetype(str(FONT), size)
    l, t, r, b = f.getbbox(text); px, py = 34, 18; w, h = r - l + 2 * px, b - t + 2 * py
    lay = Image.new('RGBA', (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    pts = [(20 + i, 20 + rnd.uniform(-4, 4)) for i in range(0, w + 1, 14)] + [(20 + w + rnd.uniform(-5, 5), 20 + i) for i in range(0, h + 1, 10)]
    pts += [(20 + i, 20 + h + rnd.uniform(-4, 4)) for i in range(w, -1, -14)] + [(20 + rnd.uniform(-5, 5), 20 + i) for i in range(h, -1, -10)]
    d.polygon(pts, fill=fill + (255,))
    grain = Image.effect_noise(lay.size, 22).convert('L').point(lambda v: 200 + v // 5)
    lay = Image.merge('RGBA', [ImageChops.multiply(c, grain) for c in lay.convert('RGB').split()] + [lay.split()[3]])
    ImageDraw.Draw(lay).text((20 + px - l, 20 + py - t), text, font=f, fill=ink)
    lay = lay.rotate(deg, resample=Image.BICUBIC, expand=True)
    sh = Image.merge('RGBA', (Image.new('L', lay.size, 30),) * 3 + (lay.split()[3].point(lambda v: int(v * 0.55)),)).filter(ImageFilter.GaussianBlur(7))
    im.alpha_composite(sh, (xy[0] + 8, xy[1] + 10)); im.alpha_composite(lay, tuple(xy))
    return size


def stamp(im, text, xy, size=38, deg=-6):
    f = ImageFont.truetype(str(FONT), size); tw = int(f.getlength(text)) + 40; th = int(size * 2.2)
    st = Image.new('RGBA', (tw, th), (0, 0, 0, 0)); d = ImageDraw.Draw(st)
    d.rounded_rectangle((5, 5, tw - 5, th - 5), 8, outline=(170, 40, 34, 230), width=6)
    d.text((tw // 2, th // 2 + 1), text, font=f, fill=(170, 40, 34, 235), anchor='mm')
    st.putalpha(ImageChops.multiply(st.split()[3], Image.effect_noise(st.size, 60).convert('L').point(lambda v: 255 if v > 95 else 150)))
    im.alpha_composite(st.rotate(deg, resample=Image.BICUBIC, expand=True), tuple(xy))


def letter(bg, spec, accent, out, small):
    src = Image.open(bg).convert('RGB'); sw, sh = src.size; ch = round(sw * 9 / 16)
    top = int(spec.get('crop_top', max(0, (sh - ch) // 2 if spec.get('crop') == 'center' else 0)))
    im = src.crop((0, top, sw, top + ch)).resize((W, H), Image.LANCZOS).convert('RGBA')
    tones = {'cream': (CREAM, INK), 'accent': (accent, CREAM), 'ink': (INK, CREAM)}
    for i, ln in enumerate(spec.get('lines') or []):
        fill, ink = tones.get(ln.get('tone', 'cream'), tones['cream'])
        got = strip(im, ln['text'], int(ln.get('size', 120)), fill, ink, ln['xy'], float(ln.get('deg', 0)), int(ln.get('maxw', 640)), seed=3 + i)
        if got < 90:
            print(f'! "{ln["text"]}" came out at {got} px (under 90: hard to read small): fewer words on that line')
    if spec.get('stamp'):
        s = spec['stamp']; stamp(im, s['text'], s['xy'], int(s.get('size', 38)), float(s.get('deg', -6)))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert('RGB').save(out, quality=92)
    im.convert('RGB').resize((320, 180), Image.LANCZOS).save(small, quality=90)


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1:
        sys.exit(__doc__)
    d = ROOT / 'projects' / args[0]; qa = d / 'qa'; qa.mkdir(parents=True, exist_ok=True)
    spec = json.loads((d / 'thumbnail.json').read_text(encoding='utf-8-sig'))
    bgs = sorted(qa.glob('thumb-bg-*.png'), key=lambda p: int(p.stem.rsplit('-', 1)[1]))
    if not bgs or '--new-bg' in sys.argv:
        if not spec.get('scene'):
            sys.exit('thumbnail.json needs "scene" (what the image model draws)')
        bg = qa / f'thumb-bg-{len(bgs) + 1}.png'
        background(reference(d, spec, qa), spec['scene'], bg)
        print(f'background {bg.name} drawn by {MODEL} (1 image)')
    else:
        bg = bgs[-1]
    film = json.loads((d / 'shots.json').read_text(encoding='utf-8-sig')).get('film', {}) if (d / 'shots.json').exists() else {}
    # named like the input script, as /genvideo delivers (docs/WORKFLOW.md "Names"; user 2026-12-04 "name file output phải y bên genvideo")
    src = json.loads((d / 'state.json').read_text(encoding='utf-8')).get('source') if (d / 'state.json').exists() else None
    out = ROOT / 'output' / d.name / f'{Path(src).stem if src else d.name}.jpg'
    for old in out.parent.glob('*.jpg'):   # output/ holds ONE thumbnail (gate thumb-extra); older ones go to qa/
        if old != out:
            old.replace(qa / old.name)
    letter(bg, spec, ACCENT.get(film.get('accent'), ACCENT['terracotta']), out, qa / 'thumb-small.jpg')
    print(f'{out}\nlook at {qa / "thumb-small.jpg"} (320x180): the face clear, every line readable')
    sys.path.insert(0, str(ROOT / 'scripts'))
    import thumbrepeat
    bad = [o for o in thumbrepeat.check(out, paper=True) if o[0] == '!!']
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
