"""Offline tests for paper mode (brief.json "genre": "giay"): scripts/paper.py and its gate verdicts. Made-up shot lists, no rendering."""
import json, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import gate as G
import paper as P

DUR = 62.0


@pytest.fixture(autouse=True)
def no_hook(monkeypatch):
    """The made-up films are one minute long: the opening rules have their own tests (test_hook_*)."""
    monkeypatch.setattr(P, 'HOOK_S', 0.0); monkeypatch.setattr(P, 'OWN_ONLY', False)


def timing():
    """Six sentences of 10 s, five words each, two seconds apart inside the sentence."""
    return {f'S{k + 1:03d}': {'start': 10.0 * k + 0.5, 'end': 10.0 * k + 9.5,
                               'words': [{'w': w, 'start': 10.0 * k + 0.5 + 2 * i, 'end': 10.0 * k + 2 + 2 * i} for i, w in enumerate(['một', 'hai', 'mươi', 'năm', 'đóng.'])]}
            for k in range(6)}


def shot(k, at, layout='stage', set_='alley', **kw):
    return {'id': f'P{k:03d}', 'at': at, 'layout': layout, 'set': set_, 'who': [{'p': 'A', 'pose': 'sit', 'emo': 'calm'}], 'props': [], **kw}


def film(shots):
    return {'film': {'cast': {'A': {'preset': 'xoi', 'age': 55}, 'B': {'preset': 'worker', 'age': 50}}, 'sets': ['alley', 'table'], 'accent': 'indigo', 'frame': 'kraft'},
            'shots': shots}


def good():
    return film([shot(1, 'S001'), shot(2, 'S001 "hai mươi"', 'close', who=[{'p': 'B', 'pose': 'think', 'emo': 'worried'}]),
                 shot(3, 'S002', 'table', None, who=[], props=['lawSheet:2024'], dev={'kind': 'flip', 'title': 'Đóng tối thiểu', 'value': '15 năm', 'at': 'S002 "năm"'}),
                 shot(4, 'S003', 'split'), shot(5, 'S004', 'board', None, cam='pull'), shot(6, 'S005 +0.5'), shot(7, 'S006$ -4')])


def project(tmp_path, sj, genre='giay', stills=True):
    d = tmp_path / 'p'; (d / 'voice').mkdir(parents=True, exist_ok=True); (d / 'media' / 'paper').mkdir(parents=True, exist_ok=True)
    (d / 'brief.json').write_text(json.dumps({'genre': genre} if genre else {}), encoding='utf-8')
    (d / 'voice' / 'timing.json').write_text(json.dumps({'duration': DUR, 'sentences': timing()}, ensure_ascii=False), encoding='utf-8')
    if sj is not None:
        (d / 'shots.json').write_text(json.dumps(sj, ensure_ascii=False), encoding='utf-8')
        for s in sj['shots'] if stills else []:
            (d / 'media' / 'paper' / f'{s["id"]}.jpg').write_bytes(b'x')
    return d


def ids(d):
    return sorted(f[1].split(':')[0] + ':' + f[1].split(':')[1] if ':' in f[1] and not f[1].startswith('paper-signature') else f[1].split(':')[0]
                  for f in P.check(d, quiet=True) if f[0] == '!!')


def test_good_shot_list_passes_and_anchor_grammar(tmp_path):
    assert ids(project(tmp_path, good())) == []
    t = timing()
    assert P.anchor('S001', t) == ({'sentence': 'S001', 'edge': 'start'}, 0.5)
    assert P.anchor('S001 "hai mươi"', t) == ({'sentence': 'S001', 'word': 1}, 2.5)
    assert P.anchor('S002$ -1.5', t) == ({'sentence': 'S002', 'edge': 'end', 'offset': -1.5}, 18.0)


def test_bad_anchor_order_cast_layout_and_ids(tmp_path):
    sj = good()
    sj['shots'][1]['at'] = 'S001 "ba mươi"'        # a word the sentence does not have
    sj['shots'][2]['dev']['at'] = 'S099'           # a sentence that does not exist
    sj['shots'][3]['layout'] = 'wide'
    sj['shots'][4]['who'] = [{'p': 'C'}]
    sj['shots'][5]['at'] = 'S003'                  # back in time
    sj['shots'][6]['id'] = 'P004'
    assert ids(project(tmp_path, sj)) == ['paper-anchor:P002', 'paper-anchor:P003', 'paper-cast:P005', 'paper-id:P004', 'paper-layout:P004', 'paper-order:P006']


def test_shot_lengths(tmp_path):
    sj = film([shot(1, 'S001'), shot(2, 'S001 "hai"', 'close'), shot(3, 'S002', 'table')])   # P001: 0..2.5 s, P003: 10.5..62 s
    assert ids(project(tmp_path, sj)) == ['paper-long:P003']
    sj['shots'][1]['at'] = 'S001 +1'                                                          # P001: 0..1.5 s
    assert ids(project(tmp_path, sj)) == ['paper-long:P003', 'paper-short:P001']


def test_repeated_signature_run_and_layout_count(tmp_path):
    t = timing()
    at = [f'S{k + 1:03d}{w}' for k in range(6) for w in ('', ' "hai"', ' "mươi"', ' "năm"')][:20]
    lay = ['stage', 'close', 'table']
    sj = film([shot(k + 1, at[k], lay[k % 3]) for k in range(20)])            # each signature 6-7 times, no run
    assert ids(project(tmp_path, sj)) == []
    sj = film([shot(k + 1, at[k], 'stage' if k % 2 else lay[k % 3]) for k in range(20)])   # the stage picture 14 times
    assert ids(project(tmp_path, sj)) == ['paper-signature']
    sj['shots'][3]['who'][0]['emo'] = 'glad'; sj['shots'][5]['props'] = ['calendar:1|THÁNG 7']; sj['shots'][7]['who'][0]['pose'] = 'stand'
    sj['shots'][9]['set'] = 'factory'; sj['shots'][11]['props'] = ['lawSheet:2024']; sj['shots'][13]['who'].append({'p': 'B', 'pose': 'stand', 'emo': 'calm'})
    assert ids(project(tmp_path, sj)) == []                                    # 14 -> 8 of that signature: at the limit
    run = film([shot(k + 1, at[k], 'stage' if 2 <= k < 9 else lay[k % 3], who=[{'p': 'A', 'pose': 'sit', 'emo': ['calm', 'glad', 'tired'][k % 3]}]) for k in range(20)])
    assert ids(project(tmp_path, run)) == ['paper-run:P003']                   # 7 in a row on (stage, alley), other emotions
    run['shots'][5]['set'] = 'table'
    assert ids(project(tmp_path, run)) == []
    two = film([shot(k + 1, at[k], lay[k % 2], who=[{'p': 'A', 'pose': 'sit', 'emo': ['calm', 'glad', 'tired', 'worried'][k % 4]}]) for k in range(20)])
    assert ids(project(tmp_path, two)) == ['paper-layouts']
    assert P.structure(two, t, DUR)[0] == []


def tl_of(video, **top):
    return {'fps': 24, 'duration': DUR, 'credits': [], **top, 'tracks': [
        {'id': 'video', 'clips': list(video)}, {'id': 'overlay', 'clips': []},
        {'id': 'voice', 'clips': [{'id': 'S001', 'start': 0.5, 'end': 9.5, 'src': 'voice/S001.wav', 'text': 'một hai mươi năm đóng.'}]},
        {'id': 'music', 'clips': []}, {'id': 'sfx', 'clips': [{'id': 'X001', 'start': 0.0, 'end': 4.0, 'src': 'amb.mp3'}]}]}


def test_apply_builds_contiguous_stills_and_keeps_the_other_tracks(tmp_path):
    sj = good(); d = project(tmp_path, sj)
    tl = tl_of([{'id': 'V001', 'start': 0.0, 'end': 10.0, 'src': None, 'need': 'placeholder'}])
    before = json.dumps([t for t in tl['tracks'] if t['id'] != 'video'], sort_keys=True)
    P.build(d, tl, sj, timing(), DUR)
    assert json.dumps([t for t in tl['tracks'] if t['id'] != 'video'], sort_keys=True) == before
    v = tl['tracks'][0]['clips']
    assert [c['src'] for c in v] == [f'media/paper/P{k:03d}.jpg' for k in range(1, 8)] and [c['paper_shot'] for c in v] == [f'P{k:03d}' for k in range(1, 8)]
    assert v[0]['start'] == 0.0 and v[-1]['end'] == pytest.approx(DUR, abs=0.03)
    assert all(a['end'] == b['start'] and a['end'] > a['start'] for a, b in zip(v, v[1:]))
    assert [c['start'] for c in v[1:4]] == [2.5, 10.5, 20.5]                 # S001 "hai mươi", S002, S003
    assert all(c['kind'] == 'photo' and c['grade'] == 'none' and c['motion']['type'] == 'custom' for c in v)
    assert [bool(c.get('paper_dev')) for c in v] == [False, False, True, False, False, False, False]
    assert v[4]['motion']['from'] == {'zoom': 1.08} and v[4]['motion']['to'] == {'zoom': 1.0}                  # cam: pull
    assert all(a['motion'] != b['motion'] for a, b in zip(v, v[1:]))                                        # neighbours move differently
    for c in v:   # gentle: zoom changes at most 8 %, the centre moves at most 4 % of the frame
        f, t = c['motion']['from'], c['motion']['to']
        assert abs(f['zoom'] - t['zoom']) <= 0.0801 and abs(f.get('x', 0.5) - t.get('x', 0.5)) <= 0.0401
    # a voice change retimes the picture: the clips carry anchors timeline.retime understands
    import timeline as TL
    late = {k: {**s, 'start': s['start'] + 1.0, 'end': s['end'] + 1.0, 'words': [{**w, 'start': w['start'] + 1.0, 'end': w['end'] + 1.0} for w in s['words']]}
            for k, s in timing().items()}
    TL.retime(tl, late)
    assert v[0]['start'] == 0.0 and [c['start'] for c in v[1:4]] == [3.5, 11.5, 21.5] and all(a['end'] == b['start'] for a, b in zip(v, v[1:]))
    assert G.timeline_checks(d, tl, False, True) == [] or {f[1].split(':')[0] for f in G.timeline_checks(d, tl, False, True)} <= {'missing'}


def test_apply_names_the_missing_stills(tmp_path):
    sj = good(); d = project(tmp_path, sj, stills=False)
    (d / 'media' / 'paper' / 'P001.jpg').write_bytes(b'x')
    tl = tl_of([])
    with pytest.raises(SystemExit) as e:
        P.build(d, tl, sj, timing(), DUR)
    assert 'P002, P003' in str(e.value) and 'P001,' not in str(e.value) and 'node scripts/paperstills.mjs p' in str(e.value)
    assert tl['tracks'][0]['clips'] == []
    sj['shots'][1]['at'] = 'S009'
    with pytest.raises(SystemExit):   # a shot list that does not resolve never reaches the timeline
        P.build(d, tl, sj, timing(), DUR)


def run_gate(d, monkeypatch, stage='plan'):
    monkeypatch.setattr(G, 'run', lambda *a, **k: (0, ''))          # fontcheck (reads projects/<id>) and git
    monkeypatch.setattr(G, 'voice_unchecked', lambda d: [])
    monkeypatch.setattr(G, 'overlay_text', lambda d: [('!!', 'overlay-text:ran', 'ran')])
    return {f[1] for f in G.gate(str(d), stage, quiet=True)[1]}


def test_gate_paper_job_skips_the_archival_only_checks(tmp_path, monkeypatch):
    sj = good(); d = project(tmp_path, sj, genre=None)
    tl = tl_of([]); P.build(d, tl, sj, timing(), DUR)
    (d / 'amb.mp3').write_bytes(b'x'); (d / 'voice' / 'S001.wav').write_bytes(b'x')
    (d / 'timeline.json').write_text(json.dumps(tl), encoding='utf-8')
    arch = run_gate(d, monkeypatch)                                  # the same timeline as an archival job
    assert {'template:plan.py', 'template:gen_sound.py', 'open-slow'} <= arch and 'overlay-text:ran' not in arch
    (d / 'brief.json').write_text('{"genre": "giay"}', encoding='utf-8')
    assert run_gate(d, monkeypatch) == {'overlay-text:ran'}          # no template drift, no opening-pace rules; overlay text is checked
    assert run_gate(d, monkeypatch, 'studio') == {'overlay-text:ran', 'no-picture'}
    sj['shots'][3]['layout'] = 'wide'; (d / 'shots.json').write_text(json.dumps(sj, ensure_ascii=False), encoding='utf-8')
    assert run_gate(d, monkeypatch) == {'overlay-text:ran', 'paper-layout:P004'}   # paper.check stands where templatecheck stood
    (d / 'shots.json').unlink()
    assert run_gate(d, monkeypatch) == {'overlay-text:ran', 'paper-shots'}
    (d / 'brief.json').write_text('{"genre": "story", "story": {"old_film": false}}', encoding='utf-8')
    assert not any(i.startswith(('paper', 'template', 'open-')) for i in run_gate(d, monkeypatch))   # story verdicts unchanged


def test_hook_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'HOOK_S', 30.0)
    slow = film([shot(1, 'S001', 'table', None, who=[], props=['booklet']), shot(2, 'S002'), shot(3, 'S003'), shot(4, 'S004', 'board', None), shot(5, 'S005', 'split'), shot(6, 'S006')])
    got = ids(project(tmp_path, slow))
    assert {'paper-hook-open', 'paper-hook-flat', 'paper-hook-slow:P001', 'paper-hook-slow:P002', 'paper-hook-slow:P003'} <= set(got)
    fast = film([shot(1, 'S001', punch='S001 "hai"'), shot(2, 'S001 "mươi"', 'close', who=[{'p': 'B', 'pose': 'think', 'emo': 'worried', 'then': {'emo': 'surprised', 'at': 'S001 "năm"'}}]),
                 shot(3, 'S001 "đóng"', 'board', None, punch='S001 "đóng"'), shot(4, 'S002', 'split'), shot(5, 'S002 "hai"', 'table', None, who=[], props=['booklet']),
                 shot(6, 'S002 "mươi"', 'stage'), shot(7, 'S002 "năm"', 'close'), shot(8, 'S002 "đóng"', 'board', None), shot(9, 'S003', 'split'),
                 shot(10, 'S003 "hai"'), shot(11, 'S003 "mươi"', 'table', None, who=[], props=['booklet']), shot(12, 'S003 "năm"', 'close'), shot(13, 'S003 "đóng"', 'board', None), shot(14, 'S004', 'split')])
    assert not [i for i in ids(project(tmp_path, fast)) if i.startswith('paper-hook')]


def test_readable_rules():
    who = [{'p': 'A', 'pose': 'stand', 'emo': 'calm'}]
    bad = {'shots': [{'id': 'P001', 'props': ['paper:Lương 6 triệu mỗi tháng']}, {'id': 'P002', 'props': ['booklet']},
                     {'id': 'P003', 'who': who}, {'id': 'P004', 'who': who, 'dev': {'kind': 'flip'}}]}
    got = {f[1] for f in P.readable(bad, 600.0)}
    assert {'paper-sheet-text:P001', 'paper-still-life', 'paper-people', 'paper-compare'} <= got
    good = {'shots': [{'id': f'P{i:03}', 'who': who, 'props': ['paper:Sổ BHXH']} for i in range(1, 9)]
            + [{'id': 'P009', 'dev': {'kind': 'tiers'}}, {'id': 'P010', 'who': who, 'dev': {'kind': 'sum'}}]}
    assert P.readable(good, 600.0) == []


def test_own_sets_and_people(tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'ROOT', tmp_path)
    d = tmp_path / 'projects' / 'f2'; (d / 'paper').mkdir(parents=True)
    sj = {'film': {'cast': {'A': {'preset': 'xoi'}}}, 'shots': [{'id': 'P001', 'layout': 'stage', 'set': 'alley'}, {'id': 'P002', 'layout': 'table'}]}
    assert {f[1] for f in P.own_made(sj, d)} == {'paper-own-set', 'paper-own-cast'}
    js = "P.filmSet('hutYard', {slots: {}}, () => {});\nP.filmPerson('baNam', () => ({}));\n" + '\n'.join(f'      piece(c, rect({i}, 0, 100, 100), PAL.moss, {{ seed: {i} }});' for i in range(20))
    (d / 'paper' / 'film.js').write_text(js, encoding='utf-8')
    sj = {'film': {'cast': {'A': {'preset': 'baNam'}}}, 'shots': [{'id': 'P001', 'layout': 'split', 'set': ['hutYard', 'hutYard']}]}
    assert P.own_made(sj, d) == []
    old = tmp_path / 'projects' / 'f1' / 'paper'; old.mkdir(parents=True); (old / 'film.js').write_text(js, encoding='utf-8')
    assert [f[1] for f in P.own_made(sj, d)] == ['paper-own-copy:f1']


def test_own_copy_reads_published_films(tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'ROOT', tmp_path)
    d = tmp_path / 'projects' / 'f2'; (d / 'paper').mkdir(parents=True)
    js = "P.filmSet('hutYard', {slots: {}}, () => {});\nP.filmPerson('baNam', () => ({}));\n" + '\n'.join(f'      piece(c, rect({i}, 0, 100, 100), PAL.moss, {{ seed: {i} }});' for i in range(20))
    (d / 'paper' / 'film.js').write_text(js, encoding='utf-8')
    old = tmp_path / 'published' / 'paper' / 'f1'; old.mkdir(parents=True); (old / 'film.js').write_text(js, encoding='utf-8')
    sj = {'film': {'cast': {'A': {'preset': 'baNam'}}}, 'shots': [{'id': 'P001', 'layout': 'stage', 'set': 'hutYard'}]}
    assert [f[1] for f in P.own_made(sj, d)] == ['paper-own-copy:f1']


def test_paperrepeat_script(tmp_path, monkeypatch):
    W = 'chợ sớm gánh rau con đò bến sông mái tôn giếng nước cây cau sân gạch nồi cơm bếp than ruộng lúa đê làng xe đạp nón lá chiếu cói'.split()
    import paperrepeat as R
    monkeypatch.setattr(R, 'ROOT', tmp_path)
    old = ('Sang tháng thứ 121, người thuộc hộ nghèo đang đóng 165 nghìn đồng mỗi tháng sẽ phải đóng 330 nghìn đồng. '
           'Đó là điều nhiều gia đình không biết trước khi hết thời gian được nhà nước hỗ trợ tiền đóng. '
           'Mức đóng thấp nhất là 22 phần trăm của chuẩn nghèo nông thôn.')
    (tmp_path / 'published' / 'paper' / 'f1').mkdir(parents=True); (tmp_path / 'published' / 'paper' / 'f1' / 'script.txt').write_text(old, encoding='utf-8')
    d = tmp_path / 'projects' / 'f2'; d.mkdir(parents=True)
    new = ('Bà Lan năm nay sáu mươi tuổi và vừa nhận được giấy báo của xã về sổ bảo hiểm. '
           'Bà ngồi trước hiên nhà đọc đi đọc lại tờ giấy mà chưa hiểu hết từng dòng chữ. '
           'Con trai bà đi làm xa nên chiều nay bà mang tờ giấy sang hỏi cô cán bộ ở đầu ngõ. '
           + ' '.join(' '.join(W[(i * 7 + k * 3) % len(W)] for k in range(12)) + '.' for i in range(30)) + ' '
           'Đó là điều nhiều gia đình không biết trước khi hết thời gian được nhà nước hỗ trợ tiền đóng. '
           'Mức đóng thấp nhất là 22 phần trăm của chuẩn nghèo nông thôn.')
    (d / 'script.txt').write_text(new, encoding='utf-8')
    got = {f[1] for f in R.script(d)}
    assert 'paper-repeat-script' in got and not any(g.startswith('paper-repeat-open') for g in got)
    (d / 'qa' / 'repeat-seen.txt').write_text('S034 | trùng: same line\nS035 | khác: the legal rate\n', encoding='utf-8')
    assert {f[1] for f in R.script(d) if not f[1].startswith('paper-repeat-text')} == {'paper-repeat-script'}           # S034 still "trùng"
    (d / 'qa' / 'repeat-seen.txt').write_text('S034 | khác: x\nS035 | khác: the legal rate\n', encoding='utf-8')
    assert [f for f in R.script(d) if f[1] in ('paper-repeat-script',) or f[1].startswith('paper-repeat-open')] == []
    (d / 'script.txt').write_text(old, encoding='utf-8')
    got = {f[1].split(':')[0] for f in R.script(d)}
    assert {'paper-repeat-open', 'paper-repeat-text'} <= got
