"""timeline.json -> picture (1080p H.264), voice-led mix (-14 LUFS, <= -1 dBTP), muxed MP4. House style: docs/STYLE.md.

Picture: one Python frame loop piped into ffmpeg.
- Photos: cover-cropped with a slow push (portrait/square: "print on black"), graded as archival sepia.
- Video: decoded by ffmpeg (cover crop) and graded per frame (film / modern).
- Film grain and a smooth vignette everywhere; hard cuts unless a clip asks for transition_in.
- Animated overlays: date tag, lower third, callout, credit line, and full-screen cards (title, question, chapter,
  stat on parchment, typewriter quote).
"""
import json, math, os, subprocess, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

import render_fx as FX

W, H = 1920, 1080
ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / 'assets' / 'fonts'
LANG = 'en'
LOC = {'chapter': {'vi': 'CHƯƠNG', 'en': 'CHAPTER', 'es': 'CAPÍTULO', 'fr': 'CHAPITRE', 'de': 'KAPITEL'}}  # fixed card words by script language
OFFWHITE, RED, AMBER = (237, 231, 220), (200, 55, 45), (224, 160, 48)
PARCH, BROWN, INK = (217, 204, 170), (43, 33, 25), (38, 32, 28)
_fc = {}
# ---- film look (assets/looks.json; timeline "look", written by plan.py from brief.json): one colour family and a
# vintage serif for the whole film (user 2026-11-14, after the 通史3 reference). None = the old dark house style.
LOOK = None
OV_BOX, OV_TEXT = (16, 14, 12), OFFWHITE  # box and text of tags/plates drawn over footage
_DEFAULTS = dict(OFFWHITE=OFFWHITE, RED=RED, AMBER=AMBER, PARCH=PARCH, BROWN=BROWN, INK=INK, OV_BOX=OV_BOX, OV_TEXT=OV_TEXT)


def _hex(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def set_look(name):
    """Switch the overlay/card/subtitle palette and fonts to a look ('paper' | 'dark'), or back to the house style (None)."""
    global LOOK, OFFWHITE, RED, AMBER, PARCH, BROWN, INK, OV_BOX, OV_TEXT, _vig
    looks = json.loads((ROOT / 'assets' / 'looks.json').read_text(encoding='utf-8'))
    new = dict(looks[name], name=name) if name in looks else None
    if (new or {}).get('name') == (LOOK or {}).get('name'):
        return
    LOOK = new; _tex.clear(); _vig = None
    if not LOOK:
        globals().update(_DEFAULTS); return
    OFFWHITE, INK = _hex(LOOK['fg']), _hex(LOOK['fg']); RED, AMBER = _hex(LOOK['accent2']), _hex(LOOK['highlight'])
    PARCH, BROWN = _hex(LOOK['panel']), _hex(LOOK['bg'])
    OV_BOX, OV_TEXT = (18, 17, 16), (237, 231, 220)  # reference labels: near-black at ~80 %, cream text, cream left bar


def use(tl):
    """Language and look of the timeline being drawn (call before rendering any frame of it)."""
    global LANG
    LANG = tl.get('language') or 'en'; set_look(tl.get('look'))


def UP(s):
    return s if LOOK else s.upper()  # looks set titles in book case, not caps
ENC_THREADS = []  # e.g. ['-threads', '2'] when several picture() renders run side by side (studio parallel ranges)
X264 = ['-c:v', 'libx264', '-preset', 'medium', '-crf', '17']  # the house picture encode (render/picture.mp4)
NVENC = ['-c:v', 'h264_nvenc', '-preset', 'p5', '-tune', 'hq', '-rc', 'vbr', '-cq', '18', '-b:v', '0', '-profile:v', 'high']
FRAME_STEP = 1  # studio fast previews: 2 = draw every other frame and repeat it (like a 12 fps capture)
VIDEO_ENC = X264  # the studio switches to NVENC for previews and whole-picture renders (frees the CPU for the frame loop)


def font(kind, size):
    """kind: head (Oswald Bold), mono, monomed, body (Be Vietnam Pro SemiBold), bodyreg,
    military (Saira Condensed Bold), stencil (Saira Stencil One), blackops (Black Ops One); all OFL, assets/fonts."""
    serif = bool(LOOK) and kind in ('head', 'body', 'bodyreg', 'monomed')  # 'military'/'sub' stay sans: subtitles are a bold gothic in the reference
    key = (kind, size, LANG == 'ja', serif)
    if key not in _fc:
        if serif:  # Source Serif 4 (OFL) / Shippori Mincho for Japanese (OFL), both in assets/fonts
            wt = {'head': 700, 'military': 600, 'monomed': 600, 'body': 500, 'bodyreg': 400}[kind]
            if LANG == 'ja':
                f = ImageFont.truetype(str(FONTS / ('ShipporiMincho-Bold.ttf' if wt >= 600 else 'ShipporiMincho-Medium.ttf')), size)
            else:
                f = ImageFont.truetype(str(FONTS / 'SourceSerif4.ttf'), size)
                try:
                    f.set_variation_by_axes([wt, min(60, max(8, size * 0.75))])
                except (OSError, ValueError):
                    pass
        elif LANG == 'ja':  # the house fonts have no kana/kanji: M PLUS 1p Bold (OFL, user's font 2026-11-04) draws everything
            f = ImageFont.truetype(str(FONTS / 'MPLUS1p-Bold.ttf'), size)
        elif kind == 'head':
            f = ImageFont.truetype(str(FONTS / 'Oswald.ttf'), size)
            try:
                f.set_variation_by_axes([700])
            except (OSError, ValueError):
                pass
        else:
            name = {'mono': 'IBMPlexMono-Regular.ttf', 'monomed': 'IBMPlexMono-Medium.ttf',
                    'body': 'BeVietnamPro-SemiBold.ttf', 'bodyreg': 'BeVietnamPro-Regular.ttf',
                    'military': 'SairaCondensed-Bold.ttf', 'subsans': 'BeVietnamPro-SemiBold.ttf', 'stencil': 'SairaStencilOne-Regular.ttf',
                    'blackops': 'BlackOpsOne-Regular.ttf'}[kind]
            f = ImageFont.truetype(str(FONTS / name), size)
        _fc[key] = f
    return _fc[key]


def ease(x):
    x = min(1.0, max(0.0, x)); return 1 - (1 - x) ** 3


# ------------------------------------------------------------------ grading
def _lut(kind):
    """Per-channel tone curves (256 entries) for each grade; applied to luminance-mixed RGB."""
    x = np.linspace(0, 1, 256, dtype=np.float32)
    s = x * x * (3 - 2 * x)                       # gentle S contrast
    base = 0.06 + 0.88 * (0.65 * s + 0.35 * x)    # lifted blacks, soft highlights
    if kind == 'archival':
        tint = np.stack([base * 1.05, base * 0.98, base * 0.86], 1)
    elif kind == 'film':
        tint = np.stack([base * 0.92, base * 1.0, base * 0.97], 1)
    else:  # modern
        tint = np.stack([base * (0.96 + 0.06 * x), base, base * (1.04 - 0.08 * x)], 1)
    return (np.clip(tint, 0, 1) * 255).astype(np.uint8)


LUTS = {k: _lut(k) for k in ('archival', 'film', 'modern')}
SAT = {'archival': 0.0, 'film': 0.25, 'modern': 0.35}


def grade(a, kind):
    """a: HxWx3 uint8 -> graded uint8."""
    if kind == 'none':
        return a
    f = a.astype(np.float32)
    y = f @ np.array([0.299, 0.587, 0.114], np.float32)
    s = SAT.get(kind, 0.35)
    f = y[..., None] + (f - y[..., None]) * s
    idx = np.clip(f, 0, 255).astype(np.uint8)
    lut = LUTS.get(kind, LUTS['modern'])
    return np.stack([lut[idx[..., c], c] for c in range(3)], -1)


_vig = None
_grain = None
_hf = None


def hf_grain(a, t):
    """AutoVeo3 HyperFrames "Film grain" exactly: the Chromium-rendered fractalNoise tile (assets/fx/grain_tile.png,
    scripts/grain_tile.mjs) tiled at 200 px, layer opacity 0.09, background-position stepping 0,0 -> 50,-30 ->
    -20,40 every 0.05 s (CSS `grainAnim 0.15s steps(3)`). Applied to the picture under the text overlays."""
    global _hf
    if _hf is None:
        tile = np.asarray(Image.open(ROOT / 'assets' / 'fx' / 'grain_tile.png').convert('RGBA'), np.float32) / 255
        _hf = []
        for ox, oy in ((0, 0), (50, -30), (-20, 40)):
            yy = (np.arange(H)[:, None] - oy) % 200; xx = (np.arange(W)[None, :] - ox) % 200
            t4 = tile[yy, xx]
            # one C pass (PIL composite with a per-pixel mask) instead of float numpy: same result to +-1 level
            _hf.append((Image.fromarray(np.round(t4[..., :3] * 255).astype(np.uint8)),
                        Image.fromarray(np.round(t4[..., 3] * 0.09 * 255).astype(np.uint8), 'L')))
    return np.asarray(_grain_img(Image.fromarray(a), t))


def _grain_img(img, t):
    if _hf is None:
        hf_grain(np.zeros((H, W, 3), np.uint8), 0)
    top, mask = _hf[int(t / 0.05) % 3]
    return Image.composite(top, img, mask)


def finish(a, i):
    """Smooth vignette only. No synthetic grain (user review 2026-10-30: it reads as noise); old-film texture comes
    from the archival sources themselves."""
    global _vig
    if _vig is None:
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2)
        g = np.round((1 - (min(0.38, LOOK['vignette']) if LOOK else 0.38) * np.clip(r - 0.45, 0, 1) ** 1.6) * 255).astype(np.uint8)
        _vig = Image.merge('RGB', [Image.fromarray(g, 'L')] * 3)  # multiplied in one C pass (ImageChops)
    return np.asarray(_finish_img(Image.fromarray(a)))


def _finish_img(img):
    if _vig is None:
        finish(np.zeros((H, W, 3), np.uint8), 0)
    return ImageChops.multiply(img, _vig)


# ------------------------------------------------------------------ sources
def is_print(w, h, photo=False):
    return w / h < 1.2 or (photo and w < 900)  # portrait/square sources and small photo scans become a print on black (no blurry blow-up)


def framed_print(im):
    bg = Image.new('RGB', (W, H), (12, 11, 10))
    fg = ImageOps.contain(im, (int(min(W * 0.8, im.width * 1.7)), int(min(H * 0.86, im.height * 1.7))), Image.LANCZOS)  # a small scan stays small rather than soft
    sh = Image.new('L', (fg.width + 60, fg.height + 60), 0)
    ImageDraw.Draw(sh).rectangle((30, 30, fg.width + 30, fg.height + 30), fill=150)
    bg.paste((0, 0, 0), ((W - fg.width) // 2 - 30, (H - fg.height) // 2 - 22), sh.filter(ImageFilter.GaussianBlur(18)))
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    return bg


def is_exhibit(clip):
    """A look shows a photo as a mounted print on the paper only when the shot asks for it (pick:TAG#K+exhibit, e.g. a
    document or a small portrait); photos fill the frame by default, as in the reference (user 2026-11-14)."""
    return bool(LOOK) and clip.get('kind', 'photo') == 'photo' and bool(clip.get('exhibit')) and not clip.get('motion')


def exhibit_frame(im, caption=''):
    """Mounted print on the look's ground: thin light mat, soft contact shadow, caption in the look's serif below."""
    bg = texture('look').convert('RGB').copy()
    fg = ImageOps.contain(im, (int(min(W * 0.8, im.width * 2.2)), int(min(H * 0.7, im.height * 2.2))), Image.LANCZOS)  # 2026-11-14: 0.6 H read as 'ảnh bị thu nhỏ'
    m = 10 if LOOK['name'] == 'paper' else 6
    mat = Image.new('RGB', (fg.width + 2 * m, fg.height + 2 * m), (244, 240, 230) if LOOK['name'] == 'paper' else _hex(LOOK['panel']))
    mat.paste(fg, (m, m))
    x, y = (W - mat.width) // 2, int(H * 0.42 - mat.height / 2)
    sh = Image.new('L', (mat.width + 40, mat.height + 40), 0)
    ImageDraw.Draw(sh).rectangle((20, 20, mat.width + 20, mat.height + 20), fill=90 if LOOK['name'] == 'paper' else 160)
    bg.paste((40, 30, 20) if LOOK['name'] == 'paper' else (0, 0, 0), (x - 14, y - 10), sh.filter(ImageFilter.GaussianBlur(12)))
    bg.paste(mat, (x, y))
    if caption:
        d = ImageDraw.Draw(bg)
        for ln, f in exhibit_caption_lines(d, caption, W - 160):
            w = d.textlength(ln, font=f); cx = max(80, min(x, W - 80 - w))  # film 129: long captions ran off the right edge
            d.text((cx, y + mat.height + 16), ln, font=f, fill=_hex(LOOK['fg'])); y += int(f.size * 1.25)
    return bg


def exhibit_caption_lines(d, caption, maxw):
    """[(line, font)] that fit maxw: one line at 30 px shrinking to 22 px, else two lines at 24 px (words never cut);
    a caption too long even for two lines ends in an ellipsis."""
    for size in range(30, 21, -2):
        f = font('body', size)
        if d.textlength(caption, font=f) <= maxw:
            return [(caption, f)]
    f = font('body', 24); words = caption.split(); lines = ['']
    for wd in words:
        cand = (lines[-1] + ' ' + wd).strip()
        if d.textlength(cand, font=f) <= maxw or not lines[-1]:
            lines[-1] = cand
        elif len(lines) < 2:
            lines.append(wd)
        else:
            lines[-1] = lines[-1].rstrip(',;:') + ' …'; break
    while d.textlength(lines[-1], font=f) > maxw and ' ' in lines[-1]:
        lines[-1] = lines[-1].rsplit(' ', 2)[0] + ' …'
    return [(ln, f) for ln in lines]


class Photo:
    def __init__(self, path, clip, idx):
        im = ImageOps.exif_transpose(Image.open(path)).convert('RGB')
        g = clip.get('grade', 'archival')
        if is_exhibit(clip):
            self.base = exhibit_frame(Image.fromarray(grade(np.asarray(im), g)), '' if clip.get('exhibit_nocap') else clip.get('caption', '')); self.push = 0.025
        elif is_print(im.width, im.height, photo=True) and not (LOOK and im.width / im.height >= 0.95):  # look films: landscape photos fill the frame even when small
            self.base = Image.fromarray(grade(np.asarray(framed_print(im)), g)); self.push = 0.03
        else:
            self.base = Image.fromarray(grade(np.asarray(ImageOps.fit(im, (int(W * 1.1), int(H * 1.1)), Image.LANCZOS)), g))
            self.push = 0.07
        if FX.color_active(clip.get('color')):  # studio colour (Màu), on top of the grade
            self.base = Image.fromarray(FX.apply_color(np.asarray(self.base), clip['color']))
        m = clip.get('motion') or {}
        self.m = m if m.get('type') in ('custom', 'none') else None
        self.out = m.get('type') == 'pull' or (idx % 3 == 2 and not m)
        self.dx = m.get('dx', (0.04 if idx % 2 else -0.04))
        self.dur = max(0.1, clip['end'] - clip['start'])

    def box(self, t):
        """(x0, y0, x1, y1): the part of self.base shown at clip time t (Ken Burns). Shared by the CPU resize below
        and the GPU sampler (render_gl), so both frame the same view."""
        bw, bh = self.base.size
        if self.m:  # studio motion (Chuyển động): explicit from/to view
            return FX.custom_box(self.m, t / self.dur, bw, bh, t) if self.m['type'] == 'custom' else FX.custom_box({}, 0, bw, bh)
        p = min(1.0, max(0.0, t / self.dur)); p = p * p * (3 - 2 * p) * 0.6 + p * 0.4
        f = (1 - self.push * (1 - p)) if self.out else (1 - self.push * p)
        ww, wh = bw * f, bh * f
        cx = bw / 2 + self.dx * bw * (p - 0.5) * 0.5
        x = min(max(0, cx - ww / 2), bw - ww); y = (bh - wh) / 2
        return x, y, x + ww, y + wh

    def frame(self, t):
        return np.asarray(self.base.resize((W, H), Image.BICUBIC, box=self.box(t)))

    def close(self):
        pass


class Layered:
    """A still drawn from its depth layers with parallax (paper mode, scripts/paperstills.mjs): clip "layers":
    [{"src", "z"}, ...] back to front, each a transparent picture larger than the frame with the frame in its middle
    (2304x1296: a 192 / 108 px margin). The clip's camera move ("motion", the same view render_fx.custom_box gives the
    flat still) is scaled per layer by its depth z (0 back wall .. 1 foreground) with the kit's formula
    (scenes/paper/paper.js layer()): pan x lerp(.10, 1.25, z), zoom x lerp(.30, 1.25, z). A layer without "z" is laid
    on top at 1:1 and never moves (diorama frame, words, vignette). A layer's view is held inside its picture, so an
    edge can never show. The clip's "src" stays the flat still (fallback, gates, contact sheets); grade and colour
    are not applied. views() is shared by the CPU frame below and the GPU compositor (render_gl)."""
    PAN, ZOOM = (0.10, 1.25), (0.30, 1.25)

    def __init__(self, d, clip, idx=0):
        self.specs = [(Path(d) / l['src'], l.get('z')) for l in clip['layers']]
        m = clip.get('motion') or {}
        self.m = m if m.get('type') == 'custom' else None
        self.dur = max(0.1, clip['end'] - clip['start'])
        self.ims = self.meta = None; self.load()

    def load(self):
        """[(premultiplied picture, z)]: read once; a layer with nothing on it is left out."""
        if self.ims is None:
            self.ims = []
            for p, z in self.specs:
                im = Image.open(p).convert('RGBA')
                if z is None and im.size != (W, H):
                    im = im.resize((W, H), Image.LANCZOS)
                if im.getbbox(alpha_only=True) and (z is None or (im.width >= W and im.height >= H)):
                    self.ims.append((im.convert('RGBa'), z))
            self.meta = [(im.size, z) for im, z in self.ims]   # kept after drop(): views() needs no pixels
        return self.ims

    def drop(self):
        """Free the pictures (the GPU holds them as textures now); frame() reads them again when needed."""
        self.ims = None

    def views(self, t):
        """Per kept layer: the part (x0, y0, x1, y1) of it that fills the frame at clip time t, or None (static)."""
        x0, y0, x1, y1 = FX.custom_box(self.m, t / self.dur, W, H, t) if self.m else (0.0, 0.0, W, H)
        zoom, cx, cy = W / (x1 - x0), (x0 + x1) / 2 - W / 2, (y0 + y1) / 2 - H / 2   # the camera of the flat still
        out = []
        for (lw, lh), z in self.meta:
            if z is None:
                out.append(None); continue
            z = min(1.0, max(0.0, float(z)))
            par = self.PAN[0] + (self.PAN[1] - self.PAN[0]) * z
            zs = 1 + (zoom - 1) * (self.ZOOM[0] + (self.ZOOM[1] - self.ZOOM[0]) * z)
            ww, wh = W / zs, H / zs
            bx = min(max(0.0, lw / 2 + cx * par - ww / 2), lw - ww)
            by = min(max(0.0, lh / 2 + cy * par - wh / 2), lh - wh)
            out.append((bx, by, bx + ww, by + wh))
        return out

    def frame(self, t):
        out = Image.new('RGBA', (W, H), (0, 0, 0, 255))
        for (im, _), box in zip(self.load(), self.views(t)):
            v = im if box is None else im.resize((W, H), Image.BICUBIC, box=box)
            out = Image.alpha_composite(out, v.convert('RGBA'))
        return np.asarray(out.convert('RGB'))

    def close(self):
        pass


def is_video(clip):
    return clip.get('kind') == 'video' or str(clip.get('src', '')).lower().endswith(('.mp4', '.webm', '.mov', '.mkv'))


def video_vf(w, h, clip):
    """ffmpeg scale/crop of a film clip into the 16:9 frame; shared by render.Video and the studio preview (studio/core.py
    _video_frame), so a logo crop or a fitted title card looks the same in the studio as in the export (film 129: the
    studio preview ignored VID_ZOOM/VID_CENTER and still showed the Roscosmos logo and the pillarbox bars)."""
    if is_print(w, h) or clip.get('fit'):  # plan.py VID_FIT: a title card that fills its 4:3 frame is shown whole, not cropped
        vf = (f'scale={int(W * 0.8)}:{int(H * 0.86)}:force_original_aspect_ratio=decrease,'
              f'pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x0c0b0a')
    else:
        vf = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}'
    if clip.get('zoom'):  # plan.py VID_ZOOM: crop a logo or burned-in corner off; keeps the bottom-right part of the frame
        z = float(clip['zoom']); vf = f'crop=iw/{z}:ih/{z}:iw-iw/{z}:ih-ih/{z},' + vf
    if clip.get('crop_center'):  # plan.py VID_CENTER: a 4:3 reel inside a 16:9 file (pillarbox) fills the frame
        z = float(clip['crop_center']); vf = f'crop=iw/{z}:ih/{z},' + vf
    return vf


class Video:
    def __init__(self, path, clip, fps):
        info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                          'stream=width,height', '-of', 'json', str(path)], capture_output=True).stdout)
        s = info['streams'][0]
        self.g = clip.get('grade', 'modern'); self.color = clip.get('color')
        vf = video_vf(s['width'], s['height'], clip)
        if clip.get('bloom'):  # glow on bright parts (map arrows, fire): threshold, blur, screen-blend back
            vf += (',split[a][b];[b]colorlevels=rimin=0.5:gimin=0.55:bimin=0.55,gblur=sigma=16[g];'
                   '[a][g]blend=all_mode=screen:all_opacity=0.8')
        self.path, self.vf, self.fps = path, f'{vf},fps={fps},format=rgb24', fps
        self.p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', str(clip.get('in', 0.0)), '-i', str(path), '-an',
                                   '-vf', self.vf, '-f', 'rawvideo', '-'],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.last = None

    def _tail(self):
        """Last frame of the file: a clip longer than its source holds it. A range render that starts past the source's
        end (splice export inside a 13 s clip of a 10 s map) reads nothing from the -ss stream (film 198: black maps)."""
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-sseof', '-1', '-i', str(self.path), '-an', '-vf', self.vf,
                              '-f', 'rawvideo', '-'], capture_output=True).stdout
        n = len(raw) // (W * H * 3)
        if not n:
            return np.zeros((H, W, 3), np.uint8)
        return FX.apply_color(grade(np.frombuffer(raw[(n - 1) * W * H * 3:n * W * H * 3], np.uint8).reshape(H, W, 3), self.g), self.color)

    def frame(self, t):
        raw = self.p.stdout.read(W * H * 3) if self.p else b''
        if len(raw) == W * H * 3:
            self.last = FX.apply_color(grade(np.frombuffer(raw, np.uint8).reshape(H, W, 3), self.g), self.color)
        elif self.last is None:
            self.last = self._tail()
        return self.last

    def close(self):
        if self.p:
            self.p.kill(); self.p.stdout.close(); self.p.wait(); self.p = None


class Blank:
    def __init__(self, color=(10, 9, 8)):
        self.a = np.full((H, W, 3), color, np.uint8)

    def frame(self, t):
        return self.a

    def close(self):
        pass


# ------------------------------------------------------------------ textures
_tex = {}


def texture(kind):
    if kind not in _tex:
        rng = np.random.default_rng(3)
        low = np.asarray(Image.fromarray((rng.random((27, 48)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
        fine = rng.normal(0, 1, (H, W)).astype(np.float32)
        col = np.array(_hex(LOOK['bg']) if kind == 'look' else PARCH if kind == 'parchment' else BROWN if kind == 'brown' else (14, 13, 12), np.float32)
        amp = {'parchment': (26, 5), 'brown': (14, 3), 'black': (6, 2), 'look': (7, 3) if (LOOK or {}).get('name') == 'paper' else (8, 2)}[kind]
        a = col + (low[..., None] - 0.5) * amp[0] + fine[..., None] * amp[1]
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((x - W / 2) / W) ** 2 + ((y - H / 2) / H) ** 2)
        a *= (1 - (0.18 if kind == 'look' else 0.5) * np.clip(r - 0.25, 0, 1))[..., None]
        _tex[kind] = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGBA')
    return _tex[kind]


# ------------------------------------------------------------------ overlays (drawn per frame, animated)
_sh = {}


def _shade(a):
    """Soft dark gradient in the lower-left quarter behind a lower third (alpha a)."""
    k = round(a, 2)
    if k not in _sh:
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        m = np.clip((y - H * 0.5) / (H * 0.5), 0, 1) ** 1.2 * np.clip(1 - x / (W * 0.75), 0, 1) ** 0.8
        al = (m * 170 * k).astype(np.uint8)
        _sh[k] = Image.fromarray(np.dstack([np.zeros((H, W, 3), np.uint8), al]), 'RGBA')
    return _sh[k]


def text_w(d, s, f):
    return d.textlength(s, font=f)


def shadow_text(d, xy, s, f, fill, sh=150):
    d.text((xy[0] + 2, xy[1] + 2), s, font=f, fill=(0, 0, 0, sh)); d.text(xy, s, font=f, fill=fill)


def draw_overlay(lay, o, lt):
    """lt: seconds since the overlay started; dur: its length. Returns True if it covers the whole frame."""
    d = ImageDraw.Draw(lay); pr = o.get('props', {}); t = o.get('type'); dur = o['end'] - o['start']
    out = min(1.0, max(0.0, (dur - lt) / 0.35))                     # fade-out multiplier
    if t == 'date_tag':
        a = ease((lt - 0.3) / 0.4) * out
        if a <= 0: return False
        f = font('head', 44); s = pr['text']; w = text_w(d, s, f); x = 60 - (1 - a) * 30
        d.rectangle((x, 50, x + w + 46, 116), fill=OV_BOX + (int((205 if LOOK else 185) * a),))
        d.rectangle((x, 50, x + (4 if LOOK else 7), 116), fill=(OV_TEXT if LOOK else RED) + (int(255 * a),))
        d.text((x + 24, 52 + (6 if LOOK else 0)), s, font=f if not LOOK else font('head', 40), fill=OV_TEXT + (int(255 * a),))
    elif t == 'lower_third':
        x, y = 90, H - 330
        g = ease((lt - 0.2) / 0.5) * out
        if g <= 0: return False
        if not LOOK: lay.alpha_composite(_shade(min(1.0, g * 1.4)))  # keeps small text readable over bright footage
        d = ImageDraw.Draw(lay)
        if pr.get('plate') or LOOK:  # looks: always on a plate in the look's box colour  # dark plate behind the text over bright pictures (reviewcheck --cards flags them)
            pw = max(text_w(d, UP(pr.get('name', '')), font('head', 84)), text_w(d, pr.get('sub', ''), font('body', 30)),
                     text_w(d, UP((pr.get('kicker') or '')), font('monomed', 30)) - 26)  # long kickers ran off the plate over the photo (Barbarossa, 2026-11-13)
            d.rectangle((x, y - 8, x + pw + 56, y + 190), fill=OV_BOX + (int((205 if LOOK else 170) * g),))
        d.rectangle((x, y + 172 * (1 - g), x + (4 if LOOK else 7), y + 172), fill=(OV_TEXT if LOOK else RED) + (int(255 * out),))
        k = UP(pr.get('kicker', '')); n = int(len(k) * min(1, max(0, (lt - 0.3) / 0.6)))
        d.text((x + 30, y + 2), k[:n], font=font('monomed', 30), fill=(OV_TEXT if LOOK else (225, 220, 210)) + (int(235 * out),))
        a2 = ease((lt - 0.5) / 0.5) * out
        shadow_text(d, (x + 28, y + 40 + 18 * (1 - a2)), UP(pr.get('name', '')), font('head', 84), OV_TEXT + (int(255 * a2),), 0 if LOOK else int(140 * a2))
        a3 = ease((lt - 0.8) / 0.5) * out
        shadow_text(d, (x + 30, y + 146), pr.get('sub', ''), font('body', 30), (OV_TEXT if LOOK else (225, 220, 210)) + (int(240 * a3),), 0 if LOOK else int(120 * a3))
    elif t == 'callout':
        a = ease((lt - 0.25) / 0.5) * out
        if a <= 0: return False
        f = font('head', 78); s = UP(pr['text']); w = text_w(d, s, f); x = (W - w) / 2; y = H - 300 + 14 * (1 - a)
        if pr.get('plate') or LOOK:
            d.rectangle((x - 30, y + 2, x + w + 30, y + 130), fill=OV_BOX + (int((205 if LOOK else 170) * a),))
        shadow_text(d, (x, y), s, f, OV_TEXT + (int(255 * a),), 0 if LOOK else int(160 * a))
        r = ease((lt - 0.55) / 0.6) * out
        d.rectangle((x, y + 112, x + w * r, y + 118), fill=RED + (int(255 * out),))
    elif t == 'text':
        FX.draw_text(lay, pr, lt, dur, font)
    elif t in ('title_card', 'question', 'chapter', 'stat', 'quote'):
        fade_in = ease(lt / 0.25)
        bg = {'stat': 'parchment', 'quote': 'brown', 'chapter': 'brown'}.get(t, 'black')
        if pr.get('background'): bg = pr['background']
        if LOOK and bg != 'scrim': bg = 'look'
        if bg == 'scrim':  # card over the picture below it (e.g. a title over a hero shot): darken only, keep the image
            lay.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, int(255 * float(pr.get('scrim', 0.35)) * min(fade_in, out)))))
        else:
            lay.alpha_composite(Image.blend(Image.new('RGBA', (W, H), (0, 0, 0, 0)), texture(bg), min(fade_in, out)))
        d = ImageDraw.Draw(lay)
        fn = {'title_card': card_title, 'question': card_question, 'chapter': card_chapter, 'stat': card_stat, 'quote': card_quote}[t]
        fn(d, pr, lt, out)
        return fade_in >= 1 and out >= 1
    return False


def halves(s):
    """Two balanced lines: split at a space, or between characters when the text has none (Japanese)."""
    sep = ' ' if len(s.split()) > 1 else ''
    words = s.split() if sep else list(s)
    if len(words) < 2:
        return [s]
    n = len(sep.join(words))  # Japanese: prefer the break right after 、。！？ when it is near the middle
    cut = min(range(1, len(words)), key=lambda i: abs(len(sep.join(words[:i])) - len(sep.join(words[i:])))
              - (n / 3 if not sep and words[i - 1] in '、。！？」・' else 0))
    return [sep.join(words[:cut]), sep.join(words[cut:])]


def card_title(d, pr, lt, out):
    a = ease((lt - 0.2) / 0.6) * out; s = pr['text']; size = 132; y = pr.get('y', H / 2 - 120)
    lines = [s]
    if text_w(d, s, font('head', size)) > W - 240:  # long title (film 76 ran off both edges): two balanced lines, then shrink to fit
        lines = halves(s)
        while size > 72 and max(text_w(d, ln, font('head', size)) for ln in lines) > W - 240:
            size -= 6
    f = font('head', size); lh = size * (1.4 if LANG == 'vi' else 1.1); y0 = y - (len(lines) - 1) * lh / 2
    for i, ln in enumerate(lines):
        d.text(((W - text_w(d, ln, f)) / 2, y0 + i * lh + 16 * (1 - a)), ln, font=f, fill=OFFWHITE + (int(255 * a),))
    if pr.get('sub'):
        b = ease((lt - 0.8) / 0.6) * out; fs = font('head', 40); s2 = pr['sub'] if LOOK else '  '.join(pr['sub'].upper()); w2 = text_w(d, s2, fs)
        d.text(((W - w2) / 2, y0 + (len(lines) - 1) * lh + size * 1.36), s2, font=fs, fill=RED + (int(255 * b),))


def card_question(d, pr, lt, out):
    a = ease((lt - 0.15) / 0.4) * out; s = UP(pr['text']); size = 170
    lines = [s]
    if text_w(d, s, font('head', size)) > W - 240:  # long question: two balanced lines, then shrink to fit
        lines = halves(s)
        while size > 80 and max(text_w(d, ln, font('head', size)) for ln in lines) > W - 240:
            size -= 6
    # Vietnamese stacks marks above caps (Ế, Ầ) and below (Ọ): 1.12 let line 2's hats hit line 1's dots (film 6, V013)
    f = font('head', size); lh = size * (1.4 if LANG == 'vi' else 1.12); y0 = H / 2 - 130 - (len(lines) - 1) * lh / 2
    for i, ln in enumerate(lines):
        d.text(((W - text_w(d, ln, f)) / 2, y0 + i * lh), ln, font=f, fill=RED + (int(255 * a),))


def card_chapter(d, pr, lt, out):
    a = ease((lt - 0.1) / 0.5) * out
    k = f"第{pr.get('n', '')}章" if LANG == 'ja' else f"{LOC['chapter'].get(LANG, 'CHAPTER')} {pr.get('n', '')}"; fk = font('monomed', 28); d.text(((W - text_w(d, k, fk)) / 2, 300), k, font=fk, fill=(_hex(LOOK['fg2']) if LOOK else (220, 210, 195)) + (int(230 * a),))
    fn = font('head', 230); n = str(pr.get('n', '')); d.text(((W - text_w(d, n, fn)) / 2, 330 + 20 * (1 - a)), n, font=fn, fill=RED + (int(255 * a),))
    b = ease((lt - 0.5) / 0.5) * out; ft = font('head', 76); s = UP(pr['title']); w = text_w(d, s, ft)
    if w > W - 240:  # long titles touched the frame edge (Königsberg ch. 3/4, 2026-11-10): keep >= 120 px margins
        ft = font('head', int(76 * (W - 240) / w)); w = text_w(d, s, ft)
    d.text(((W - w) / 2, 640), s, font=ft, fill=OFFWHITE + (int(255 * b),))
    r = ease((lt - 0.8) / 0.6) * out; d.rectangle((W / 2 - 70 * r, 752, W / 2 + 70 * r, 758), fill=RED + (int(255 * out),))


def card_stat(d, pr, lt, out):
    a = ease((lt - 0.15) / 0.4) * out
    if pr.get('title'):
        d.text((150, 150), UP(pr['title']), font=font('head', 56), fill=INK + (int(255 * a),))
        r = ease((lt - 0.3) / 0.7) * out; d.rectangle((150, 236, 150 + (W - 300) * r, 239), fill=INK + (int(200 * out),))
    items = pr['items']; colw = (W - 300) / len(items)
    size = 170 if len(items) < 3 else 140  # one size for every value on the card, shrunk until the widest fits its column
    while size > 70 and max(text_w(d, it['value'], font('head', size)) for it in items) > colw - 60:  # film 76: "15.000 – 20.000" ran off the edge
        size -= 6
    f = font('head', size)
    for k, it in enumerate(items):
        at = it.get('at', 0.6 + 0.45 * k)  # card seconds; set from the word that names the item (A/B/C read out one by one)
        b = ease((lt - at) / 0.45) * out
        if b <= 0: continue
        cx = 150 + colw * (k + 0.5)
        if it.get('pre'):
            fp = font('head', 34); d.text((cx - text_w(d, it['pre'], fp) / 2, 400), it['pre'], font=fp, fill=INK + (int(220 * b),))
        v = it['value']; w = text_w(d, v, f); y = 440 + 24 * (1 - b)
        d.text((cx - w / 2, y), v, font=f, fill=INK + (int(255 * b),))
        u = ease((lt - at - 0.3) / 0.5) * out; d.rectangle((cx - w / 2, y + 232, cx - w / 2 + w * u, y + 238), fill=RED + (int(255 * out),))
        fl = font('head', 40); lw = text_w(d, UP(it['label']), fl)
        d.text((cx - lw / 2, y + 256), UP(it['label']), font=fl, fill=RED + (int(255 * b),))
        if it.get('sub'):
            fs = font('bodyreg', 30); sw = text_w(d, it['sub'], fs); d.text((cx - sw / 2, y + 310), it['sub'], font=fs, fill=INK + (int(220 * b),))


def card_quote(d, pr, lt, out):
    a = ease((lt - 0.1) / 0.4) * out
    if pr.get('y'):  # block placed by the caller (story notice: centred on black, kicker above it with a red rule)
        y0 = pr['y']; d.text((150, y0 - 110), UP(pr.get('kicker', '')), font=font('monomed', 32), fill=(_hex(LOOK['fg2']) if LOOK else (205, 190, 170)) + (int(230 * a),))
        d.rectangle((150, y0 - 58, 150 + 90 * ease((lt - 0.3) / 0.4), y0 - 53), fill=RED + (int(255 * out),))
        pr = {**pr, 'kicker': None}
    if pr.get('kicker'):
        d.text((150, 170), UP(pr['kicker']), font=font('mono', 24), fill=(_hex(LOOK['fg2']) if LOOK else (205, 190, 170)) + (int(220 * a),))
    if pr.get('title'):
        d.text((150, 204), UP(pr['title']), font=font('head', 50), fill=OFFWHITE + (int(255 * a),))
        d.rectangle((150, 280, 150 + 70 * ease((lt - 0.3) / 0.4), 285), fill=RED + (int(255 * out),))
    f = font('monomed', 62); cps = pr.get('cps', 16); start = 0.7
    lines = pr['lines']; y = pr.get('y', 380); shown = max(0, (lt - start) * cps)
    hl = pr.get('highlight', '')
    for ln in lines:
        n = int(min(len(ln), shown)); shown -= len(ln)
        part = ln[:n]
        if hl and hl in ln and n >= ln.index(hl) + len(hl) and lt > pr.get('highlight_at', 0):
            i = ln.index(hl); x0 = 150 + text_w(d, ln[:i], f); x1 = x0 + text_w(d, hl, f)
            d.rectangle((x0 - 6, y + 4, x1 + 6, y + 84), fill=AMBER + (int(235 * out),))
        d.text((150, y), part, font=f, fill=OFFWHITE + (int(255 * out),))
        if 0 < n < len(ln) or (n == len(ln) and shown <= 0 and int(lt * 2) % 2 == 0):
            cx = 150 + text_w(d, part, f); d.rectangle((cx + 4, y + 10, cx + 34, y + 80), fill=OFFWHITE + (int(255 * out),))
            break
        y += 96
    if pr.get('source') and lt > start + sum(len(l) for l in lines) / cps:
        d.text((150, y + 120), pr['source'], font=font('body', 26), fill=(_hex(LOOK['fg2']) if LOOK else (205, 190, 170)) + (int(220 * out),))


def read_srt(path):
    """[(start, end, text)] from an SRT file (burned-in subtitles)."""
    out = []
    for block in Path(path).read_text(encoding='utf-8-sig').replace('\r\n', '\n').strip().split('\n\n'):
        rows = block.split('\n')
        tm = next((r for r in rows if '-->' in r), None)
        if not tm:
            continue
        a, b = [sum(float(x) * m for x, m in zip(s.strip().replace(',', '.').split(':'), (3600, 60, 1))) for s in tm.split('-->')]
        out.append((a, b, ' '.join(rows[rows.index(tm) + 1:]).strip()))
    return out


def sub_key(start):
    """Stable id of a subtitle cue: its start in ms (studio edits are stored under it)."""
    return str(int(round(start * 1000)))


def subtitles(d, tl):
    """[(start, end, text)] burned-in cues: voice/voice.srt with the studio's edits applied (timeline
    "subtitle_overrides": {cue key: {"text", "start", "end"}}; empty text hides the cue)."""
    p = d / 'voice' / 'voice.srt'
    subs = read_srt(p) if p.exists() else []
    ov = tl.get('subtitle_overrides') or {}
    out = []
    for a, b, x in subs:
        o = ov.get(sub_key(a)) or {}
        a2, b2, x2 = o.get('start', a), o.get('end', b), o.get('text', x)
        if x2 and x2.strip() and b2 > a2:
            out.append((a2, b2, x2))
    # a range render's srt (studio/core.range_timeline) is already hidden and cut at the range edges: hiding again would
    # drop a cue's sliver under min_len at every part seam (film 198: subtitles missing up to 0.6 s at splice/part seams)
    return sorted(out) if tl.get('subs_cut') else hide_under_text(sorted(out), tl)


SUB_HIDE = ('callout', 'lower_third', 'title_card', 'chapter', 'question', 'stat', 'quote', 'text')


def hide_under_text(subs, tl, margin=0.15, min_len=0.6):
    """Subtitles step aside while on-screen text says the same thing: a callout, a lower third or a full card (user
    review 2026-10-31: a subtitle under "YOUR ONLY LIFELINE: YOUR HEARING" looks amateur). The parts of a cue outside
    those overlays stay if they are long enough to read."""
    blocks = sorted((o['start'] - margin, o['end'] + margin) for tr in tl.get('tracks', []) if tr.get('id') == 'overlay'
                    for o in tr['clips'] if o.get('type') in SUB_HIDE and 'start' in o)
    # ... and under picture clips that carry their own text (JS graphics with labels): "hide_subtitles": true on the clip
    # (user review 2026-11-01: a subtitle on top of a graphic's caption line)
    blocks = sorted(blocks + [(c['start'] - margin, c['end'] + margin) for tr in tl.get('tracks', []) if tr.get('id') == 'video'
                              for c in tr['clips'] if c.get('hide_subtitles') and 'start' in c])
    if not blocks:
        return subs
    out = []
    for a, b, x in subs:
        pieces = [(a, b)]
        for ba, bb in blocks:
            if bb <= a or ba >= b:
                continue
            pieces = [q for pa, pb in pieces for q in ((pa, min(pb, ba)), (max(pa, bb), pb)) if q[1] - q[0] > 0]
        out += [(pa, pb, x) for pa, pb in pieces if pb - pa >= min_len]
    return out


def subtitle_layout(text, style=None):
    """(style, font, lines [(x, y, line)], box (x0, y0, x1, y1)) of a cue. y is the top of the last line, so a
    one-line cue sits exactly where the house style always put it (128 px above the bottom)."""
    s = dict(FX.SUB_DEFAULT); s.update(style or {})
    if s.get('upper'):
        text = text.upper()
    f = font(s['font'], int(s['size'])); d = ImageDraw.Draw(Image.new('L', (1, 1)))
    rows = text.split('\n'); lh = int(s['size'] * s.get('line_gap', 1.3))
    y_last = H - 128 if s.get('y') is None else H * s['y']
    lines = []
    for k, ln in enumerate(rows):
        w = d.textlength(ln, font=f); lines.append(((W - w) / 2, y_last - (len(rows) - 1 - k) * lh, ln, w))
    pad = s.get('box_pad', 18); wmax = max(l[3] for l in lines)
    # box hugs the ink, not the font's line box: cap top to baseline (upper case) or descender, with even padding, so an
    # all-caps cue does not sit low in its box (user review 2026-10-31); fixed per style, so the box never jumps per cue
    cap_top = d.textbbox((0, 0), 'H', font=f)[1]
    ink_bot = d.textbbox((0, 0), 'H' if s.get('upper') else 'Hgjpy', font=f)[3]
    vpad = pad * 0.6
    box = ((W - wmax) / 2 - pad, lines[0][1] + cap_top - vpad, (W + wmax) / 2 + pad, y_last + ink_bot + vpad)
    return s, f, lines, box


def subtitle_layer(text, style=None, paper=False):
    """Burned-in subtitle: Be Vietnam Pro SemiBold, off-white with a dark outline, bottom centre. style: timeline
    "subtitle_style" from the studio (size, y, color, stroke, stroke_color, shadow, upper, box, box_color, box_pad,
    box_radius, font); the defaults draw exactly the house style."""
    s, f, lines, box = subtitle_layout(text, style)
    lay = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(lay)
    if LOOK and not (style or {}).get('color') and paper:
        d.rectangle((0, box[1] - 10, W, box[3] + 12), fill=_hex(LOOK['panel']) + (232 if LOOK['name'] == 'paper' else 215,))
        for x, y, ln, _ in lines:
            d.text((x, y), ln, font=f, fill=_hex(LOOK['fg']) + (255,))
        return lay
    if LOOK and not (style or {}).get('color'):  # over pictures: white bold sans, dark outline and soft shadow
        for x, y, ln, _ in lines:
            d.text((x + 3, y + 3), ln, font=f, fill=(0, 0, 0, 140))
            d.text((x, y), ln, font=f, fill=(250, 248, 242, 255), stroke_width=3, stroke_fill=(20, 18, 16, 230))
        return lay
    if s['box'] > 0:
        fill = FX.hex_rgb(s.get('box_color', '#0A0908'), (10, 9, 8)) + (int(255 * s['box']),)
        r = int(s.get('box_radius', 0))
        (d.rounded_rectangle(box, radius=r, fill=fill) if r else d.rectangle(box, fill=fill))
    sh = s.get('shadow', 1.0); col = FX.hex_rgb(s['color']) + (255,)
    stroke = FX.hex_rgb(s.get('stroke_color', '#0A0908'), (10, 9, 8)) + (235,)
    for x, y, ln, _ in lines:
        if sh > 0:
            d.text((x + 3, y + 3), ln, font=f, fill=(0, 0, 0, int(150 * sh)))
        d.text((x, y), ln, font=f, fill=col, stroke_width=int(s['stroke']), stroke_fill=stroke)
    return lay


def date_tag_right(d, text):
    """Right edge (px) of a fully shown date tag (draw_overlay 'date_tag')."""
    return 60 + text_w(d, text, font('head', 44)) + 46


def credit_layer(text, narrow=0):
    """narrow: right edge of a date tag on screen top-left (Minuteman film 2026-11-15: long labels ran under the tag and
    lost their first words). The label's body wraps onto a second line to stay right of the tag; when the tag leaves
    too little room, the label moves below it."""
    lay = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(lay); f = font('body', 22); dy = 0
    if LOOK and '\n' in text:  # 通史3 two-line source label: bold kind + date, then what it shows (user 2026-11-14)
        head, body = text.split('\n', 1); fh, fb = font('head', 26), font('body', 20)
        room = W - 48 - (narrow + 30) - 34 if narrow else 0
        if narrow and room < 560:  # a long tag: the label goes under it, full width
            dy, narrow = 104, 0
        if not narrow and len(body) > 150:  # cut on a word, never mid-word ("Directed by John For", 2026-11-15)
            body = body[:150].rsplit(' ', 1)[0].rstrip(' ·,;/') + '…'
        lines = [body]
        if narrow and d.textlength(body, font=fb) > room:
            lines, cur = [], ''
            for wd in body.split(' '):
                if cur and d.textlength(cur + ' ' + wd, font=fb) > room:
                    lines.append(cur); cur = wd
                else:
                    cur = (cur + ' ' + wd).strip()
            lines.append(cur)
            if len(lines) > 2:
                lines = [lines[0], ' '.join(lines[1:])]
                while ' ' in lines[1] and d.textlength(lines[1] + '…', font=fb) > room:
                    lines[1] = lines[1].rsplit(' ', 1)[0]
                lines[1] = lines[1].rstrip(' ·,;/') + '…'
        w = max([d.textlength(head, font=fh)] + [d.textlength(x, font=fb) for x in lines])
        y1 = dy + 92 + 26 * (len(lines) - 1)
        x0 = W - 64 - w - 18; d.rectangle((x0, dy + 22, W - 48, y1), fill=OV_BOX + (215,)); d.rectangle((x0, dy + 22, x0 + 4, y1), fill=OV_TEXT + (255,))
        d.text((x0 + 16, dy + 26), head, font=fh, fill=OV_TEXT + (245,))
        for i, x in enumerate(lines):
            d.text((x0 + 16, dy + 62 + 26 * i), x, font=fb, fill=OV_TEXT + (215,))
        return lay
    text = text[:180]; w = d.textlength(text, font=f)
    if LOOK:  # source label top-right on the look's box (the 通史3 reference keeps the bottom free for the subtitle band)
        d.rectangle((W - 64 - w - 16, 26, W - 52, 60), fill=OV_BOX + (205,)); d.rectangle((W - 64 - w - 16, 26, W - 64 - w - 13, 60), fill=OV_TEXT + (255,))
        d.text((W - 64 - w, 28), text, font=f, fill=OV_TEXT + (235,)); return lay
    # no look: top-right on a dark box. Bottom-right with only a shadow was unreadable on snow photos and ran into the
    # subtitle line (Korsun story, 2026-11-15: real Bundesarchiv photos filled the frame)
    d.rectangle((W - 64 - w - 14, 26, W - 50, 62), fill=(0, 0, 0, 150))
    d.text((W - 64 - w, 30), text, font=f, fill=OFFWHITE + (235,))
    return lay


# ------------------------------------------------------------------ picture
def transition_in(cur, c, t, prev, k):
    """Clip c's transition_in at film time t. prev(): the previous clip's frame (called only when needed)."""
    tr = c.get('transition_in') or {}; typ = tr.get('type'); lt = t - c['start']
    if typ == 'fade':
        if k > 0 and lt < tr.get('dur', 0.4):
            a = lt / tr.get('dur', 0.4); cur = (prev() * (1 - a) + cur * a).astype(np.uint8)
    elif typ == 'dip':
        if lt < tr.get('dur', 0.5):
            cur = (cur * (lt / tr.get('dur', 0.5))).astype(np.uint8)
    elif typ in FX.TRANSITIONS and lt < tr.get('dur', 0.5):
        cur = FX.transition(prev() if k > 0 else None, cur, typ, lt / tr.get('dur', 0.5))
    return cur


def frame_layers(c, t, overlays, sub, cache, sub_style=None):
    """The RGBA layers pasted over the picture at t, in order: credit line, overlays (cards, tags), subtitle.
    Returns [(cache key or None, image)]: a key means the layer is unchanged while the key is (credit text, cue)."""
    covered = False; lay = None; out = []
    for o in overlays:
        if o['start'] <= t < o['end']:
            if lay is None:
                lay = Image.new('RGBA', (W, H))
            covered |= draw_overlay(lay, o, t - o['start'])
    if not covered and c.get('kind') != 'card':
        line = ' · '.join(x for x in ((None if is_exhibit(c) else c.get('caption')), c.get('credit')) if x)
        if LOOK and c.get('label') and line:
            line = c['label'] + '\n' + line
        if line:
            tags = [o for o in overlays if o['start'] <= t < o['end'] and o.get('type') == 'date_tag']
            narrow = max((date_tag_right(ImageDraw.Draw(Image.new('L', (1, 1))), o['props']['text']) for o in tags), default=0)
            key = line + (f'\0narrow{narrow}' if narrow else '')
            cache.setdefault(key, credit_layer(line, narrow)); out.append((('credit', key), cache[key]))
    if lay is not None:
        out.append((None, lay))
    if not covered and sub:
        paper = bool(LOOK) and (is_exhibit(c) or '/scene-' in str(c.get('src', '')).replace('\\', '/'))
        key = (sub, json.dumps(sub_style, sort_keys=True), paper)
        if cache.get('\0sub', (None,))[0] != key:
            cache['\0sub'] = (key, subtitle_layer(sub, sub_style, paper))  # one cue at a time: keep only the current layer
        out.append((('sub',) + key, cache['\0sub'][1]))
    return out


def composite(cur, c, t, overlays, sub, fx, cache, effects=(), media=None, fps=24, sub_style=None, toff=0.0):
    """One finished frame on the CPU: graded source `cur` of video clip `c` at film time t, plus effect layers, grain,
    credit line, overlays and the burned-in subtitle `sub`. cache: dict kept by the caller (credit layers by text, the
    current subtitle layer). render_gl does the same on the GPU."""
    if effects:
        cur = FX.apply_effects(cur, effects, t, fps, media or {}, toff)
    # one RGB image from here on: layers are pasted through their alpha (= alpha-compositing onto an opaque frame)
    img = Image.fromarray(cur)
    if fx.get('grain'):
        img = _grain_img(img, t + toff)
    for _, layer in frame_layers(c, t, overlays, sub, cache, sub_style):
        img.paste(layer, (0, 0), layer)
    return np.asarray(_finish_img(img))


GRAIN_OFFSETS = ((0, 0), (50, -30), (-20, 40))
USE_GPU = True  # studio setting; without moderngl or an OpenGL 3.3 GPU frames fall back to the CPU
_gl = None


def gpu():
    """The process's GPU compositor, or None (disabled / unavailable)."""
    global _gl
    if not USE_GPU:
        return None
    if _gl is None:
        try:
            import render_gl
            _gl = render_gl.GLCompositor(ROOT / 'assets' / 'fx' / 'grain_tile.png')
        except Exception as e:  # noqa: BLE001 - no GPU / driver: render on the CPU
            print(f'GPU compositor unavailable, frames on the CPU: {e}', flush=True)
            _gl = False
    return _gl or None


def render_frame(t, vids, k, src, overlays, sub, fx, cache, effects=(), media=None, fps=24, sub_style=None, as_bytes=True, toff=0.0):
    """Frame t of the film (video clip vids[k], sources from src(j)), on the GPU (render_gl) when one is available,
    else on the CPU. Plain frames take the one-pass GPU shader; frames with a newer transition or effect layers take
    the multi-pass one, fed with the same parameters and random draws as the CPU path (render_fx.effect_plan)."""
    c = vids[k]; lt = t - c['start']
    tr = c.get('transition_in') or {}; typ = tr.get('type')
    in_tr = bool(typ) and lt < tr.get('dur', 0.4 if typ == 'fade' else 0.5)
    g = gpu()
    if g is not None:
        layers = frame_layers(c, t, overlays, sub, cache, sub_style)  # Pillow drawing stays on the caller's thread
        goff = GRAIN_OFFSETS[int((t + toff) / 0.05) % 3] if fx.get('grain') else None
        if not effects and (not in_tr or typ in ('fade', 'dip')):
            def draw():  # runs on the compositor's GL thread
                A = g.source(0, src(k), lt); B = None; mode, val = 0, 1.0
                if in_tr and typ == 'fade' and k > 0:
                    B = g.source(1, src(k - 1), t - vids[k - 1]['start']); mode, val = 1, lt / tr.get('dur', 0.4)
                elif in_tr and typ == 'dip':
                    mode, val = 2, lt / tr.get('dur', 0.5)
                return g.frame(A, B, mode, val, layers, goff)
        else:
            plan = FX.effect_plan(effects, t, fps, media or {}, toff)
            trans = None
            if in_tr and (typ in ('fade', 'dip') or typ in FX.TRANSITIONS):
                dur = tr.get('dur', 0.4 if typ == 'fade' else 0.5)
                trans = ({'fade': 'fade_legacy', 'dip': 'dip_legacy'}.get(typ, typ), min(1.0, max(0.0, lt / dur)))
            need_prev = trans is not None and k > 0 and typ != 'dip'

            def draw():
                A = g.source(0, src(k), lt)
                B = g.source(1, src(k - 1), t - vids[k - 1]['start']) if need_prev else None
                return g.frame_multi(A, B, trans, plan, layers, goff)
        try:
            b = g.call(draw)
            return b if as_bytes else np.frombuffer(b, np.uint8).reshape(H, W, 3)
        except Exception as e:  # noqa: BLE001 - a GPU failure must not lose the frame: draw it on the CPU
            print(f'GPU frame {t:.3f} failed, CPU instead: {e}', flush=True)
    cur = transition_in(src(k).frame(lt), c, t, lambda: src(k - 1).frame(t - vids[k - 1]['start']), k)
    a = composite(cur, c, t, overlays, sub, fx, cache, effects, media, fps, sub_style, toff)
    return a.tobytes() if as_bytes else a


def picture(d, tl, out):
    use(tl)
    fps = tl['fps']; n = int(math.ceil(tl['duration'] * fps))
    vids = sorted([c for tr in tl['tracks'] if tr['id'] == 'video' for c in tr['clips']], key=lambda c: c['start'])
    overlays = sorted([c for tr in tl['tracks'] if tr['id'] == 'overlay' for c in tr['clips'] if 'start' in c],
                      key=lambda o: o.get('type') in ('date_tag', 'lower_third', 'callout'))  # cards under the small overlays
    clay = {}; toff = float(tl.get('t_offset', 0.0))  # film time of this render's first frame (range renders)
    subs = subtitles(d, tl) if (tl.get('fx') or {}).get('subtitles') else []
    si = 0
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps),
                           '-i', '-', *VIDEO_ENC, '-pix_fmt', 'yuv420p', *(ENC_THREADS if VIDEO_ENC is X264 else []),
                           '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
    live = {}
    effects = sorted(FX.effect_clips(tl), key=lambda e: e['start']); media = {}

    def src(k):
        c = vids[k]
        if k not in live:
            if c.get('kind') == 'card' or not c.get('src'):
                live[k] = Blank()
            elif is_video(c):
                live[k] = Video(d / c['src'], c, fps)
            elif c.get('layers'):  # a still in depth layers (paper mode): parallax under the same camera move
                live[k] = Layered(d, c, k)
            else:
                live[k] = Photo(d / c['src'], c, k)
        return live[k]

    k = 0; last = None
    for i in range(n):
        t = i / fps
        while k + 1 < len(vids) and t >= vids[k + 1]['start']:
            k += 1
        for j in [j for j in live if j < k - 1]:
            live.pop(j).close()
        c = vids[k]
        if FRAME_STEP > 1 and i % FRAME_STEP and last is not None and not media and not isinstance(src(k), Video):
            ff.stdin.write(last)  # fast preview: draw every FRAME_STEP-th frame and repeat it (sequential sources excluded)
            continue
        act = [e for e in effects if e['start'] <= t < e['end']]
        for e in act:
            if e['type'] == 'media_overlay' and e['id'] not in media and (e.get('params') or {}).get('src'):
                media[e['id']] = FX.MediaLayer(d / e['params']['src'], e['params'], fps, sequential=True)
        for eid in [x for x in media if not any(e['id'] == x for e in act)]:
            media.pop(eid).close()
        while si < len(subs) and subs[si][1] <= t:
            si += 1
        sub = subs[si][2] if si < len(subs) and subs[si][0] <= t else None
        last = render_frame(t, vids, k, src, overlays, sub, tl.get('fx') or {}, clay, act, media, fps, tl.get('subtitle_style'), toff=toff)
        ff.stdin.write(last)
        if i % (fps * 10) == 0:
            print(f'  frame {i}/{n}', flush=True)
    for v in list(live.values()) + list(media.values()):
        v.close()
    ff.stdin.close(); ff.wait()
    if ff.returncode:
        sys.exit('ffmpeg picture encode failed')


# ------------------------------------------------------------------ audio
def _has_audio(p):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', str(p)],
                         capture_output=True, text=True).stdout
    return bool(out.strip())


_probe = {}


def mix_graph(d, tl, t0=0.0, t1=None, only=None):
    """(ffmpeg inputs, filter lines, bed+hit count) of the voice-led premix. With t0/t1 only that window is mixed
    (studio monitor and range previews); `only` limits it to a set of track ids (studio mute/solo). Clips with
    "mute": true are left out. The default arguments give exactly the full-film graph."""
    win = t1 is not None
    total = (t1 - t0) if win else tl['duration']
    voice = ['-ss', f'{t0:.3f}', '-t', f'{total:.3f}'] if win else []
    ins, beds, hits = [*voice, '-i', str(d / 'voice' / 'voice.wav')], [], []  # beds are ducked under the voice; hits (sfx) are not
    k = 1
    for tr in tl['tracks']:
        if tr['id'] not in ('video', 'original', 'music', 'sfx') or (only is not None and tr['id'] not in only):
            continue
        for c in tr['clips']:
            if not c.get('src') or c.get('mute') or (tr['id'] == 'video' and not (c.get('kind') == 'video' and c.get('original_audio'))):
                continue
            dur = max(0.05, c.get('end', c['start'] + 2) - c['start'])
            if win and (c['start'] >= t1 or c['start'] + dur <= t0):
                continue
            p = (d / c['src']).resolve()
            if p not in _probe:
                _probe[p] = p.exists() and _has_audio(p)
            if not _probe[p]:
                continue
            gain = c.get('gain_db', {'video': -20, 'original': -18, 'music': -16, 'sfx': -9}[tr['id']])
            ins += (['-stream_loop', '-1'] if c.get('loop') else []) + ['-i', str(p)]  # loop: short ambience under a long span
            fi, fo = c.get('fade_in', 0.15 if tr['id'] != 'sfx' else 0.005), c.get('fade_out', 0.3)
            # window starts inside the clip; a clip that starts before 0 (music pre-roll, Stalingrad 2026-11-16) is cut at 0
            skip = max(0.0, t0 - c['start']) if win else max(0.0, -c['start'])
            ms = int(max(0.0, c['start'] - t0) * 1000) if win else int(max(0.0, c['start']) * 1000)
            src_in = c.get('in', 0) if tr['id'] != 'video' else 0
            fade_in = f'afade=t=in:d={fi},' if not win or skip < fi else ''
            # music beds often build from near-silence (measured: -31 LUFS intro, -12 at the climax): even them out
            # ...and carve the voice's presence band (1-4 kHz) out of the music so piano/trumpet melodies do not mask the words
            level = ('dynaudnorm=f=400:g=31:p=0.9:m=8,loudnorm=I=-16:TP=-2:LRA=7,equalizer=f=2200:t=o:w=1.6:g=-4,'
                     if tr['id'] == 'music' else '')
            if skip:
                src_in = round(src_in + skip, 3)
            # key-line dips on music beds ("dips": [[start, end, dB], ...] in film seconds, from sound.txt "| dip |"):
            # after the levelling above, so dynaudnorm cannot lift the bed back; 0.6 s ramps either side
            if tr['id'] == 'music' and c.get('dips'):
                off, parts = c['start'] + skip, []
                for a, b, db in c['dips']:
                    r = 0.6
                    parts.append(f'(1-{1 - 10 ** (db / 20):.4f}*max(0,min(1,min((t+{off:.3f}-{a - r:.3f})/{r},({b + r:.3f}-t-{off:.3f})/{r}))))')
                level += f"volume='{'*'.join(parts)}':eval=frame,"
            (hits if tr['id'] == 'sfx' or c.get('duck') is False else beds).append(  # duck: false = not under the sidechain (an opening bed that fades by itself)
                (k, f'[{k}:a]atrim=start={src_in}:duration={dur - skip:.3f},asetpts=PTS-STARTPTS,{level}'
                    f'{fade_in}afade=t=out:st={max(0, dur - fo - skip):.3f}:d={fo},volume={gain}dB,'
                    f'aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[b{k}]'))
            k += 1
    fc = ['[0:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration=%.3f,asplit=2[v][vsc]' % total]
    if only is not None and 'voice' not in only:  # studio monitor: voice muted but still ducking the beds
        fc = [fc[0].replace('[v][vsc]', '[v0][vsc]'), '[v0]volume=0[v]']
    fc += [f for _, f in beds + hits]
    mixin = '[v]'
    if beds:
        fc.append(''.join(f'[b{j}]' for j, _ in beds) + f'amix=inputs={len(beds)}:normalize=0:duration=longest,apad,atrim=duration={total:.3f}[bed]')
        # gentle ducking (about -6 dB under speech) so the score stays audible and swells back in the pauses.
        # timeline "duck" {release ms, ratio} (archival films since 2026-11-14: release 2000, ratio 4): the bed stays down through
        # the short gaps between sentences and only comes up in real pauses, like the reference (bed ~28 dB under speech peaks)
        dk = tl.get('duck') or {}
        fc.append(f"[bed][vsc]sidechaincompress=threshold=0.06:ratio={dk.get('ratio', 3)}:attack=30:release={dk.get('release', 600)}:knee=4:makeup=1[duck]")
        mixin += '[duck]'
    else:
        fc.append('[vsc]anullsink')
    mixin += ''.join(f'[b{j}]' for j, _ in hits)
    n_in = 1 + bool(beds) + len(hits)
    if n_in > 1:
        # card hits can stack above the voice peaks: limit them so the loudnorm pass below stays linear
        fc.append(f'{mixin}amix=inputs={n_in}:normalize=0:duration=first,alimiter=limit=0.89:attack=2:release=80:level=disabled[pre]')
    else:
        fc.append('[v]anull[pre]')
    return ins, fc, len(beds) + len(hits)


def premix(d, tl, pre, t0=0.0, t1=None, only=None, codec='pcm_s24le'):
    """Render the (window of the) premix to `pre`; its graph goes next to it. Returns the bed+hit count."""
    ins, fc, n = mix_graph(d, tl, t0, t1, only)
    graph = pre.with_name(pre.stem.replace('premix', 'mix') + '_graph.txt')  # ~100 cues overflow the Windows 32k command line inline
    graph.write_text(';\n'.join(fc), encoding='utf-8')
    # ~400 inputs with absolute paths overflow the Windows 32k command line too (film 75): run from the workspace root
    # and pass inputs under it as short relative paths (assets/sfx/x/el_01.mp3)
    # not resolve() alone: projects/ may be a junction to another drive (2026-12-05), and assets/ stays on the workspace drive
    root = Path(os.path.abspath(d)).parents[1]
    roots = [root, root.resolve(), Path(d).resolve().parents[1]]
    rel = []
    for i, a in enumerate(ins):
        p = Path(a)
        if i and ins[i - 1] == '-i' and p.is_absolute():
            for r in roots:
                for q in (Path(os.path.abspath(a)), p.resolve()):
                    if q.is_relative_to(r):
                        a = q.relative_to(r).as_posix(); break
                else:
                    continue
                break
        rel.append(a)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *rel, '-filter_complex_script', str(Path(graph).resolve()), '-map', '[pre]', '-ar', '48000',
                    '-c:a', codec, str(Path(pre).resolve())], check=True, cwd=root)
    return n


TP_GUARD = 'aresample=192000,alimiter=limit=0.6:attack=1:release=50:level=disabled,aresample=48000'


def mix(d, tl, out, target=-14.0, tp=-1.5):
    """Voice-led mix: beds (verified field sound, music, sfx) are sidechain-ducked under the voice, then two-pass
    loudnorm. Video clip audio is muted unless the clip says original_audio: true (uploads often carry music)."""
    pre = out.with_name('premix.wav')
    n = premix(d, tl, pre)
    meas = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(pre), '-af', f'loudnorm=I={target}:TP={tp}:LRA=11:print_format=json',
                           '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = json.loads(meas[meas.rindex('{'):meas.rindex('}') + 1])
    ln = (f'loudnorm=I={target}:TP={tp}:LRA=11:measured_I={m["input_i"]}:measured_TP={m["input_tp"]}:'
          f'measured_LRA={m["input_lra"]}:measured_thresh={m["input_thresh"]}:offset={m["target_offset"]}:linear=true')
    # true-peak guard: limit at 4x oversampling to -4.4 dBFS: AAC encoding adds ~2.3 dB of overshoot (Akula: +0.2 dBTP unguarded, -3.5 dBTP with this guard)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(pre), '-af', f'{ln},{TP_GUARD}', '-ar', '48000',
                    '-c:a', 'pcm_s24le', str(out)], check=True)
    return n


def mux(picture_path, audio_path, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(picture_path), '-i', str(audio_path), '-map', '0:v', '-map', '1:a',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-shortest', '-movflags', '+faststart', str(out)],
                   check=True)
