"""Vbee.vn as the default Vietnamese narrator (user 2026-12-04): plain chunks, <= vbee.MAX_CHARS per request."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import doc, vbee

VOICE = {'provider': 'vbee', 'voice_id': doc.VBEE_VOICES['vi'][0], 'model': 'vbee', 'chunked': True, 'chunk_chars': 0}


def test_vietnamese_default_is_vbee_anh_tu():
    assert doc.VBEE_VOICES['vi'][0] == 'sg_male_anhtu_yt_24k-pre'


def test_plain_text_one_speed_and_cut_clips():
    s = {'id': 'S001', 'text': 'Lương hưu 20. 000 đồng.', 'emotion': 'somber'}
    text, settings = doc.v4_request(s, VOICE)
    assert text == 'Lương hưu 20.000 đồng.' and settings == {'speed': 1.0}  # no emotion tag, no per-emotion speed
    a, _ = doc.clip_paths(Path('x'), s, VOICE)
    assert a.suffix == '.wav' and a.name.startswith('S001-c-')


def test_chunks_stay_under_the_request_limit():
    long = 'Một câu khá dài để thử giới hạn ký tự của Vbee. ' * 40  # ~2,000 chars
    data = {'sentences': [{'id': f'S{i:03d}', 'text': long, 'emotion': 'neutral'} for i in range(1, 121)], 'chapters': []}
    chunks = doc.voice_chunks(VOICE, data)
    assert len(chunks) > 1
    for c in chunks:
        assert len(doc.chunk_request(c, VOICE)[0]) <= vbee.MAX_CHARS < 100_000


def test_too_long_text_is_refused_before_any_request():
    try:
        vbee.tts('a' * (vbee.MAX_CHARS + 1), 'v', out='unused.wav')
    except RuntimeError as e:
        assert 'max' in str(e)
    else:
        raise AssertionError('no error')
