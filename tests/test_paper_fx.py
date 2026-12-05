"""Offline tests for scripts/paper_fx.py (paper mode devices and SFX): made-up shot lists, nothing rendered, no audio read."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import paper_fx as F

import pytest
import paper as PAPER


@pytest.fixture(autouse=True)
def no_hook(monkeypatch):
    monkeypatch.setattr(PAPER, 'HOOK_S', 0.0); monkeypatch.setattr(PAPER, 'OWN_ONLY', False)


FILM = {'cast': {'A': {'preset': 'xoi', 'age': 55}}, 'accent': 'indigo', 'frame': 'kraft'}


def timing():
    """Six sentences of 10 s, five words each, two seconds apart inside the sentence (S001 starts at 0.5 s)."""
    return {f'S{k + 1:03d}': {'start': 10.0 * k + 0.5, 'end': 10.0 * k + 9.5,
                               'words': [{'w': w, 'start': 10.0 * k + 0.5 + 2 * i, 'end': 10.0 * k + 2 + 2 * i} for i, w in enumerate(['một', 'hai', 'mươi', 'năm', 'đóng.'])]}
            for k in range(6)}


def shots():
    return {'film': FILM, 'shots': [
        {'id': 'P001', 'at': 'S001', 'layout': 'stage', 'set': 'alley', 'words': [{'tag': 'hai?', 'at': 'S001 "hai"', 'strike': 'S001 "năm"'}]},
        {'id': 'P002', 'at': 'S002', 'layout': 'table', 'dev': {'kind': 'flip', 'title': 'Đóng', 'from': '20 năm', 'value': '15 năm', 'at': 'S002 "mươi"'}},
        {'id': 'P003', 'at': 'S003', 'layout': 'split', 'set': ['factory', 'alley'], 'dev': {'kind': 'gauge', 'value': 0.75}},
        {'id': 'P004', 'at': 'S004', 'layout': 'stage', 'set': 'office', 'words': [{'tag': 'đã nói', 'at': 'S002 "hai"'}]},
        {'id': 'P005', 'at': 'S005', 'layout': 'stage', 'set': 'office'},
        {'id': 'P006', 'at': 'S006', 'layout': 'stage', 'set': 'home'}]}


SPANS = {'P001': (0.0, 10.5), 'P002': (10.5, 20.5), 'P003': (20.5, 30.5), 'P004': (30.5, 40.5), 'P005': (40.5, 50.5), 'P006': (50.5, 62.0)}


def test_device_key_moment_lands_on_its_word():
    s, key, note = F.scene_shot(shots()['shots'][1], 10.5, 20.5, timing())
    assert note is None and key == 4.0                     # "mươi" starts at 14.5 = 4.0 s into the clip
    assert s['dev']['t'] == 3.7 and s['dev']['dur'] == 0.6   # the card is edge-on half-way through its 0.6 s turn
    assert s['dev']['at'] == 'S002 "mươi"'                 # the rest of the shot is passed on as written


def test_device_runs_faster_when_its_word_comes_early_and_says_so_when_it_cannot():
    t, dur, key = F.dev_timing({'kind': 'gauge', 'value': 0.5}, 1.9, 6.0)   # 2.2 s gauge, mark at 80 %: cannot start at 0.14 s
    assert key == 1.9 and t == 0.7 and dur == 1.5
    sh = {'id': 'P009', 'at': 'S001', 'layout': 'board', 'dev': {'kind': 'gauge', 'value': 0.5, 'at': 'S001 "một"+0.3'}}
    _, key, note = F.scene_shot(sh, 0.0, 6.0, timing())     # the word is 0.8 s into the shot: even at double speed the mark is late
    assert key > 0.9 and 'off its word' in note
    _, _, note = F.scene_shot({**sh, 'dev': {'kind': 'gauge', 'value': 0.5, 'at': 'S002'}}, 0.0, 6.0, timing())
    assert 'outside' in note


def test_untimed_device_fits_inside_a_short_shot():
    t, dur, key = F.dev_timing({'kind': 'years', 'from': 2025, 'to': 2040}, None, 3.0)   # 6.3 s of pages in a 3 s shot
    assert t == 0.7 and round(t + dur, 2) == 2.65
    assert F.dev_timing({'kind': 'flip', 'value': '1'}, None, 6.0) == (1.2, 0.6, 1.5)    # the kit's own default when there is room


def test_words_become_clip_seconds():
    sh = {'id': 'P001', 'at': 'S001', 'layout': 'close', 'dev': {'kind': 'cover', 'title': 'x'},
          'words': [{'tag': 'a', 'at': 'S001 "hai"', 'strike': 'S001 "năm"'}, {'tag': 'b', 'at': 'S001'}, 'c']}
    s, _, _ = F.scene_shot(sh, 0.5, 10.5, timing())
    assert s['words'][0]['t'] == 2.0 and s['words'][0]['strikeT'] == 6.0
    assert 't' not in s['words'][1] and s['words'][2] == 'c'   # a tag whose word opens the shot is there from the first frame


def test_events_come_from_the_shot_data():
    ev = F.events(shots(), SPANS, timing())
    assert [(e['kind'], e['shot'], e['t']) for e in ev] == [
        ('tag', 'P001', 2.5), ('strike', 'P001', 6.5), ('flip', 'P002', 14.5), ('divider', 'P003', 20.65), ('gauge', 'P003', 23.46)]
    import timeline as TL
    assert all(abs(TL.resolve(e['anchor'], timing()) - e['t']) < 0.002 for e in ev)   # each anchor resolves to its moment
    assert ev[2]['anchor'] == {'sentence': 'S002', 'word': 2, 'offset': 0.0} and ev[2]['on'] == 'mươi'
    assert not any(e['shot'] == 'P004' for e in ev)        # a tag whose word was spoken in an earlier shot makes no sound


def test_thinning_keeps_devices_first_and_the_gap():
    ev = [{'t': t, 'kind': k} for t, k in [(1.0, 'tag'), (5.0, 'divider'), (9.0, 'flip'), (14.0, 'strike'), (20.0, 'tag'), (22.0, 'gauge'), (40.0, 'divider')]]
    kept = F.thin(ev, 12.0)
    assert [(e['t'], e['kind']) for e in kept] == [(9.0, 'flip'), (22.0, 'gauge'), (40.0, 'divider')]
    assert all(b['t'] - a['t'] >= 12.0 for a, b in zip(kept, kept[1:]))
    assert len(F.thin(ev, 0.5)) == len(ev)


def test_one_bed_per_run_of_a_set_and_one_at_the_first_frame(monkeypatch):
    # user 2026-12-04: set beds were noisy, AMBIENCE is empty: only the quiet room tone at 0:00
    assert [(x['t'], x['sound'], x['shot']) for x in F.beds(shots(), SPANS, timing())] == [(0.0, F.OPEN_BED, 'P001')]
    # the run logic still works when a set is mapped again
    monkeypatch.setattr(F, 'AMBIENCE', {'alley': 'ambmarket', 'office': 'amboffice', 'home': 'ambroom'})
    b = F.beds(shots(), SPANS, timing())
    assert [(x['t'], x['sound'], x['shot']) for x in b] == [(0.0, 'ambmarket', 'P001'), (30.5, 'amboffice', 'P004'), (50.5, 'ambroom', 'P006')]
    assert b[1]['length'] == F.BED_MAX                     # P004 + P005 are one run in the office: one bed, not two
    sj = shots(); sj['shots'][0] = {'id': 'P001', 'at': 'S001', 'layout': 'board'}
    assert F.beds(sj, SPANS, timing())[0]['sound'] == F.OPEN_BED   # no set at 0:00: room tone, the film does not open silent
    assert set(F.SOUND) == set(F.RANK)


def test_stub_writer(tmp_path):
    d = tmp_path / 'job'; d.mkdir(); sj = shots()
    st = F.write_stubs(d, sj, SPANS, timing(), 24, 'kit1')
    assert [s['id'] for s in st] == ['P002', 'P003'] and st[0]['seconds'] == 10.0
    text = (d / 'paper' / 'P002.js').read_text(encoding='utf-8')
    assert text.startswith('window.SCENE = P.shotScene({"id": "P002"') and text.endswith(', 10);\n') and text.count('\n') == 1
    assert '"Đóng"' in text and '"t": 3.7' in text and json.dumps(FILM, ensure_ascii=False, separators=(', ', ': ')) in text
    assert not list((tmp_path).rglob('scenes'))            # stubs never go to a scenes folder (templatecheck, fontcheck)
    m = (d / 'paper' / 'P002.js').stat().st_mtime_ns
    again = F.write_stubs(d, sj, SPANS, timing(), 24, 'kit1')
    assert [s['hash'] for s in again] == [s['hash'] for s in st] and (d / 'paper' / 'P002.js').stat().st_mtime_ns == m
    assert F.write_stubs(d, sj, SPANS, timing(), 24, 'kit2')[0]['hash'] != st[0]['hash']     # a kit change renders again
    assert F.write_stubs(d, sj, SPANS, timing(), 30, 'kit1')[0]['hash'] != st[0]['hash']
    moved = {**SPANS, 'P002': (11.0, 20.5)}                # the cut moved: the device's time inside the clip changes
    assert F.write_stubs(d, sj, moved, timing(), 24, 'kit1')[0]['hash'] != st[0]['hash']
    assert '"t": 3.2' in (d / 'paper' / 'P002.js').read_text(encoding='utf-8')


def test_place_swaps_the_still_and_replaces_only_its_own_sfx(tmp_path):
    d = tmp_path / 'job'; (d / 'media' / 'paper').mkdir(parents=True); (d / 'media' / 'paper' / 'P002.mp4').write_bytes(b'x')
    tl = {'fps': 24, 'tracks': [
        {'id': 'video', 'clips': [{'id': 'V001', 'start': 0.0, 'end': 10.5, 'src': 'media/paper/P001.jpg', 'kind': 'photo', 'paper_shot': 'P001'},
                                  {'id': 'V002', 'start': 10.5, 'end': 20.5, 'src': 'media/paper/P002.jpg', 'kind': 'photo', 'motion': {'type': 'custom'},
                                   'layers': [{'src': 'a'}], 'anchor': {'sentence': 'S002', 'edge': 'start'}, 'paper_shot': 'P002', 'paper_dev': True}]},
        {'id': 'sfx', 'clips': [{'id': 'X001', 'start': 5.0, 'end': 6.0, 'src': 'mine.mp3'}, {'id': 'X002', 'start': 1.0, 'end': 2.0, 'src': 'old.mp3', 'paper_fx': 'tag'}]}]}
    stubs = [{'id': 'P002', 'out': d / 'media' / 'paper' / 'P002.mp4'}, {'id': 'P003', 'out': d / 'media' / 'paper' / 'P003.mp4'}]
    fx = [{'id': 'X001', 'start': 14.5, 'end': 15.5, 'src': 'new.mp3', 'paper_fx': 'flip'}]
    F.place(tl, d, {'P001': (0.0, 10.5), 'P002': (10.5, 20.5)}, stubs, fx)
    v = tl['tracks'][0]['clips'][1]
    assert v['src'] == 'media/paper/P002.mp4' and v['kind'] == 'video' and v['paper_still'] == 'media/paper/P002.jpg'
    assert (v['start'], v['end'], v['anchor']) == (10.5, 20.5, {'sentence': 'S002', 'edge': 'start'}) and 'motion' not in v and 'layers' not in v
    assert tl['tracks'][0]['clips'][0]['src'] == 'media/paper/P001.jpg'
    assert [(c['id'], c['src']) for c in tl['tracks'][1]['clips']] == [('X001', 'mine.mp3'), ('X002', 'new.mp3')]
    tl['tracks'][0]['clips'][1].update({'src': 'media/paper/P002.jpg', 'kind': 'photo', 'start': 11.0})   # the cut moved meanwhile
    assert 'P002 moved' in F.place(tl, d, {'P001': (0.0, 10.5), 'P002': (10.5, 20.5)}, stubs, [])
    assert tl['tracks'][0]['clips'][1]['kind'] == 'photo'


def test_hook_shots_become_animated_clips(tmp_path, monkeypatch):
    monkeypatch.setattr(PAPER, 'HOOK_S', 30.0)
    sj = shots(); sj['shots'][0].update(punch='S001 "mươi"', who=[{'p': 'A', 'pose': 'stand', 'emo': 'calm', 'then': {'emo': 'surprised', 'at': 'S001 "năm"'}}])
    st = F.write_stubs(tmp_path, sj, SPANS, timing(), 24, 'kit1')
    assert [s['id'] for s in st] == ['P001', 'P002', 'P003']          # the opening (start < 30 s) and the device shots
    s, key, note = F.scene_shot(sj['shots'][0], 0.0, 10.5, timing())
    assert s['hook'] and s['punchT'] == 4.5 and s['who'][0]['then'] == {'emo': 'surprised', 't': 6.5} and key is None and note is None
    assert 'punch' in [e['kind'] for e in F.events(sj, SPANS, timing())]
