"""render.Layered: a paper still drawn from its depth layers with parallax (made-up layers; the GPU test is skipped without one)."""
import json, sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import paper as P
import render as R

W, H, LW, LH = 1920, 1080, 2304, 1296
RED, GREEN, WHITE = (200, 40, 40), (40, 160, 60), (250, 250, 250)


def layers(d):
    """Back: opaque grey with a red bar; stage and foreground: one green bar each; top: a white frame. Bars start at frame x 900 / 1000 / 1100."""
    d.mkdir(parents=True, exist_ok=True)
    def bar(x, y, col, base=(0, 0, 0, 0)):
        a = np.zeros((LH, LW, 4), np.uint8); a[:] = base
        a[108 + y:108 + y + 100, 192 + x:192 + x + 60] = col + (255,); return a
    top = np.zeros((H, W, 4), np.uint8); top[:30] = top[-30:] = WHITE + (255,); top[:, :30] = top[:, -30:] = WHITE + (255,)
    for n, a in enumerate([bar(900, 200, RED, (90, 90, 90, 255)), bar(1000, 400, GREEN), bar(1100, 600, GREEN), top]):
        Image.fromarray(a, 'RGBA').save(d / f'P001-{n}.png')
    return [{'src': f'P001-{n}.png', **({} if z is None else {'z': z})} for n, z in enumerate(P.LAYER_Z)]


def clip(lay, cam):
    return {'id': 'V001', 'start': 0.0, 'end': 4.0, 'src': 'P001.jpg', 'kind': 'photo', 'grade': 'none', 'layers': lay,
            'motion': {'type': 'custom', 'from': dict(P.CAMS[cam]['from']), 'to': dict(P.CAMS[cam]['to']), 'ease': 'linear'}}


def left_edge(a, y, col):
    """First column of the bar of colour col on row y."""
    return int(np.argmax(np.abs(a[y].astype(int) - col).sum(1) < 60))


def test_far_layers_move_less_and_the_top_layer_stays(tmp_path):
    L = R.Layered(tmp_path, clip(layers(tmp_path), 'pan_right'))
    a, b = L.frame(0.0), L.frame(4.0)
    assert a.shape == (H, W, 3)
    moved = [left_edge(a, y, col) - left_edge(b, y, col) for y, col in ((250, RED), (450, GREEN), (650, GREEN))]   # the camera pans right: the picture goes left
    assert 0 < moved[0] < moved[1] < moved[2] and moved[2] <= 0.04 * W * 1.25 * 1.1 + 2
    frame = np.zeros((H, W), bool); frame[:30] = frame[-30:] = True; frame[:, :30] = frame[:, -30:] = True
    assert (a[frame] == WHITE).all() and (b[frame] == WHITE).all()            # frame and words: never moved, never resampled
    assert not (a[~frame] == 0).all(-1).any() and not (b[~frame] == 0).all(-1).any()   # no hole anywhere: the back layer fills the frame


@pytest.mark.parametrize('cam', list(P.CAMS))
def test_no_move_of_the_kit_leaves_a_layer(tmp_path, cam):
    """The 192 / 108 px margin bounds every move: each layer's view stays inside its picture without being pushed back."""
    assert 'y' not in P.CAMS[cam]['from'] and 'y' not in P.CAMS[cam]['to']    # horizontal and zoom only (paper.LAYER_Z comment)
    c = clip(layers(tmp_path), cam); L = R.Layered(tmp_path, c)
    for t in np.linspace(0, 4, 9):
        x0, y0, x1, y1 = R.FX.custom_box(c['motion'], t / 4, W, H, t)
        zoom, cx = W / (x1 - x0), (x0 + x1) / 2 - W / 2
        for (_, z), v in zip(L.load(), L.views(t)):
            if z is None:
                assert v is None; continue
            zs = 1 + (zoom - 1) * (0.30 + 0.95 * z)
            assert v[0] == pytest.approx(LW / 2 + cx * (0.10 + 1.15 * z) - W / zs / 2, abs=1e-6)   # the kit's formula, unclamped
            assert 0 <= v[0] and v[2] <= LW and 0 <= v[1] and v[3] <= LH and v[2] - v[0] <= W


def test_empty_layers_are_left_out_and_a_plain_clip_does_not_move(tmp_path):
    lay = layers(tmp_path)
    Image.new('RGBA', (LW, LH)).save(tmp_path / 'P001-2.png')                 # nothing in the foreground
    c = clip(lay, 'push'); c['motion'] = {'type': 'none'}
    L = R.Layered(tmp_path, c)
    assert [z for _, z in L.load()] == [0.3, 0.78, None]
    assert (L.frame(0.0) == L.frame(3.0)).all()
    L.drop(); assert L.views(1.0)[-1] is None and L.frame(1.0).shape == (H, W, 3)   # pictures are read again after drop()


def test_build_writes_layers_only_when_all_layer_files_exist(tmp_path):
    import test_paper as TP
    sj = TP.good(); d = TP.project(tmp_path, sj)
    for n in range(4):
        (d / 'media' / 'paper' / f'P001-{n}.png').write_bytes(b'x')
    for n in range(3):
        (d / 'media' / 'paper' / f'P002-{n}.png').write_bytes(b'x')           # the top layer is missing
    tl = TP.tl_of([]); P.build(d, tl, sj, TP.timing(), TP.DUR)
    v = tl['tracks'][0]['clips']
    assert v[0]['layers'] == [{'src': 'media/paper/P001-0.png', 'z': 0.3}, {'src': 'media/paper/P001-1.png', 'z': 0.78},
                              {'src': 'media/paper/P001-2.png', 'z': 1.0}, {'src': 'media/paper/P001-3.png'}]
    assert v[0]['src'] == 'media/paper/P001.jpg' and all('layers' not in c for c in v[1:])
    json.dumps(tl)


def test_gpu_frame_matches_cpu(tmp_path):
    pytest.importorskip('moderngl')
    R.USE_GPU = True; R._gl = None
    if R.gpu() is None:
        pytest.skip('no OpenGL 3.3 context')
    c = clip(layers(tmp_path), 'push_left'); vids = [c]
    for t in (0.0, 2.0, 3.9):
        L = R.Layered(tmp_path, c)
        gpu = R.render_frame(t, vids, 0, lambda k: L, [], None, {}, {}, as_bytes=False)
        R.USE_GPU = False
        try:
            cpu = R.render_frame(t, vids, 0, lambda k: R.Layered(tmp_path, c), [], None, {}, {}, as_bytes=False)
        finally:
            R.USE_GPU = True
        d = np.abs(gpu.astype(int) - cpu.astype(int))
        assert d.mean() < 1.0 and (d.max(-1) > 40).mean() < 0.001
