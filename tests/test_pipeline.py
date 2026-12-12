"""Offline tests: sentence split, pause design, anchor retiming. No API calls.  PY -m pytest tests -q"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import sentences as S
import timeline as T


def test_split_keeps_abbreviations_and_numbers():
    sents, _ = S.parse('Gen. Navarre flew in on Nov. 20. The drop took 7.5 hours! Was it worth it?')
    assert [s['text'] for s in sents] == ['Gen. Navarre flew in on Nov. 20.', 'The drop took 7.5 hours!', 'Was it worth it?']


def test_split_keeps_am_before_zone_time():
    sents, _ = S.parse('At 3:47 a.m. Tinian time, which was 2:47 a.m. in Japan, it rolled. We left at 8 a.m. The day came.')
    assert [s['text'] for s in sents] == ['At 3:47 a.m. Tinian time, which was 2:47 a.m. in Japan, it rolled.',
                                          'We left at 8 a.m.', 'The day came.']


def test_vietnamese_and_directives():
    sents, ch = S.parse('Năm mươi lăm ngày đêm. Ngày 7/5/1954, quân ta cắm cờ trên nóc hầm. [pause 2.5]\n\n'
                        '# Thư khen\n\n{somber} Nhiều người đã hy sinh…')
    S.design_pauses(sents)
    assert len(sents) == 3 and ch[0]['sentence'] == 'S003' and sents[0]['emotion'] == 'hook'
    assert sents[1]['pause_after'] == 2.5 and sents[1]['emotion'] == 'triumphant'
    assert sents[2]['emotion'] == 'somber' and sents[2]['source'] == 'script'


def test_pauses_follow_emotion():
    sents, _ = S.parse('{urgent} They ran. {neutral} They waited for orders. {somber} Many were killed. {neutral} Then night fell.')
    S.design_pauses(sents)
    p = {s['emotion']: s['pause_after'] for s in sents[:-1]}
    assert p['urgent'] < p['neutral'] < p['somber']
    assert sents[-1]['pause_after'] == 0.0
    assert 'chapter' not in sents[0]['pause_why']


def test_chapter_pause_is_long():
    sents, _ = S.parse('It was wrong.\n\n# Part two\n\nThe guns arrived.')
    S.design_pauses(sents)
    assert sents[0]['pause_after'] > 2.5


def test_retime_moves_word_anchored_sfx():
    timing = {'S001': {'start': 2.0, 'end': 4.0, 'words': [{'w': 'the', 'start': 2.0}, {'w': 'guns', 'start': 2.4}]}}
    tl = {'fps': 24, 'tracks': [{'id': 'sfx', 'clips': [{'id': 'X1', 'start': 0, 'end': 1.0,
                                                       'anchor': {'sentence': 'S001', 'word': 1, 'offset': -0.05}}]}]}
    moved, orphan, loose = T.retime(tl, timing)
    c = tl['tracks'][0]['clips'][0]
    assert moved == 1 and not orphan and c['frame'] == round(2.35 * 24) and abs(c['end'] - c['start'] - 1.0) < 0.05
    timing['S001']['words'][1]['start'] = 5.0          # voice regenerated: the word moved
    T.retime(tl, timing)
    assert c['frame'] == round(4.95 * 24)


def test_thumbnail_hero_is_a_person_and_new():
    """An archival thumbnail states its hero (a military figure in action), and the hero is not one of the last 4 films'
    (film 2 Hiroshima came with a B-29 again right after film 1's B-29, 2026-12-03)."""
    import thumbcheck
    reg = [{'film': 'f1', 'keys': ['b-29', 'bomber']}, {'film': 'f0', 'keys': ['tank']}]
    assert thumbcheck.hero({}, 'f2', reg)  # no hero stated
    assert thumbcheck.hero({'hero': {'person': '', 'keys': ['x']}}, 'f2', reg)
    assert thumbcheck.hero({'hero': {'person': 'a B-29 drops the bomb', 'keys': ['B-29']}}, 'f2', reg)  # the last film's hero again
    assert not thumbcheck.hero({'hero': {'person': 'tail gunner in flight helmet shouting', 'keys': ['airman']}}, 'f2', reg)
    assert not thumbcheck.hero({'hero': {'person': 'a B-29 crew in helmets, shouting', 'keys': ['b-29']}}, 'f1', reg)  # the film's own entry is not a repeat
    old = [{'film': f'o{i}', 'keys': ['k']} for i in range(4)]
    assert not thumbcheck.hero({'hero': {'person': 'gunner in helmet, shouting', 'keys': ['b-29']}}, 'f9', reg[:1] + old)  # older than the last 4
    # other words, same picture: a pilot after a bombardier and a tail-gunner airman (films 1-3, 2026-12-06)
    flyers = [{'film': 'b1', 'person': "US bombardier in the B-29's glass nose", 'keys': ['bombardier']},
              {'film': 'b2', 'person': "US airman in the bomber's tail", 'keys': ['airman', 'tail gunner']}]
    assert thumbcheck.hero({'hero': {'person': 'B-29 pilot gripping the control yoke', 'keys': ['pilot', 'banking turn']}}, 'b3', flyers)
    assert not thumbcheck.hero({'hero': {'person': 'ordnance man in fatigues straining to winch Little Boy into the loading pit',
                                         'keys': ['ordnance crew', 'loading pit']}}, 'b3', flyers)


def test_doll_faces_exist_vary_and_follow_the_voice(tmp_path, capsys):
    """Film 3 Enola Gay (2026-12-07): 49 dolls named faces the kit did not have ('neutral', 'stern', 'serious') and all drew
    calm; the user: "búp bê mặt biểu cảm gần như y nhau ... nên đa dạng chuẩn theo voice"."""
    import json, dollcheck
    src = tmp_path / 'scenes' / 'src'; src.mkdir(parents=True); (tmp_path / 'voice').mkdir()
    def scene(name, face, pose=''):
        (src / f'{name}.js').write_text(f"// no-real-media: none\nK.doll(c, L, 0, 0, 200, T, {{ face: '{face}'{pose} }});\n", encoding='utf-8')
    sents, timing, shots = [], {}, []
    for i in range(10):
        sid = f'S{i:03d}'
        sents.append({'id': sid, 'emotion': 'somber' if i == 0 else 'neutral'})
        timing[sid] = {'start': i * 10.0, 'end': i * 10.0 + 9}
        shots.append({'t0': i * 10.0, 't1': i * 10.0 + 10, 'src': f'scene:d{i}'})
    (tmp_path / 'sentences.json').write_text(json.dumps(sents), encoding='utf-8')
    (tmp_path / 'voice' / 'timing.json').write_text(json.dumps({'sentences': timing}), encoding='utf-8')
    for i in range(10):
        scene(f'd{i}', 'stern' if i < 2 else 'grim')
    assert dollcheck.face_check(tmp_path, shots) == 4  # unknown name, one face everywhere, no arm or look, somber on a calm face
    out = capsys.readouterr().out
    assert '"stern" does not exist' in out and 'doll faces repeat' in out and 'doll poses' in out and 'S000 somber' in out
    for i, f in enumerate(['sad', 'grim', 'fear', 'worry', 'angry', 'determined', 'tense', 'talk', 'shock', 'smile']):
        scene(f'd{i}', f)
    assert dollcheck.face_check(tmp_path, shots) == 1  # faces fixed, still no poses
    for i, f in enumerate(['sad', 'grim', 'fear', 'worry', 'angry', 'determined', 'tense', 'talk', 'shock', 'smile']):
        scene(f'd{i}', f, ", arm: 'point'" if i % 3 == 0 else '')
    assert dollcheck.face_check(tmp_path, shots) == 0


def test_thumbnail_hero_is_a_named_main_character():
    """User 2026-12-07: "thum ... quanh quẩn chỉ lính, trong khi kịch bản thiếu gì nhân vật chính, nên chọn nhân vật nổi nhất
    ví dụ tướng hitler gì đó, toàn lính vô danh ko ổn"."""
    import thumbcheck
    script = ('Col. Paul Tibbets flew. ' + 'Tibbets said no. ' * 9 + 'Capt. William Parsons armed it. Parsons waited. '
              'Sgt. Joe Stiborik watched the radar. Hitler was dead by then.')
    texts = (script, '**Col. Paul Warfield Tibbets Jr.** pilot\n- Field Marshal Shunroku Hata')
    assert thumbcheck.people(*texts)['Tibbets'] == 10 and 'Hata' not in thumbcheck.people(*texts)  # not in the script itself
    base = {'person': 'in uniform, jaw clenched, he stares down the runway', 'keys': ['commander']}
    assert 'no "name"' in thumbcheck.hero({'hero': base}, 'f', [], texts)[0]                          # unknown soldier
    assert 'side character' in thumbcheck.hero({'hero': {**base, 'name': 'Sgt. Joe Stiborik'}}, 'f', [], texts)[0]
    assert 'not named' in thumbcheck.hero({'hero': {**base, 'name': 'Gen. Curtis LeMay'}}, 'f', [], texts)[0]
    assert thumbcheck.hero({'hero': {**base, 'name': 'Col. Paul Tibbets'}}, 'f', [], texts) == []
    reg = [{'film': 'old', 'person': 'x', 'keys': ['y'], 'name': 'Paul W. Tibbets'}]
    assert 'same person' in thumbcheck.hero({'hero': {**base, 'name': 'Col. Paul Tibbets'}}, 'f', reg, texts)[0]


def test_thumbnail_hero_has_a_military_look():
    """User 2026-12-07, film 4 Trinity came with Oppenheimer in a pork-pie hat, coat and tie, calm: "thum quân sự, cấm nhân vật
    kiểu nhìn như chính trị gia com lê, cà vạt, điềm tĩnh"."""
    import thumbcheck
    script = 'Gen. Leslie Groves pushed. ' + 'Groves said go. ' * 6 + 'Oppenheimer watched. ' * 9 + 'President Truman waited. Truman. Truman.'
    texts = (script, '')
    opp = {'name': 'J. Robert Oppenheimer', 'keys': ['scientist'],
           'person': 'Oppenheimer in pork-pie hat and coat, face tense, the fireball behind him'}
    out = ' '.join(thumbcheck.hero({'hero': opp}, 'f', [], texts))
    assert 'not a military figure' in out and 'dressed like a politician' in out and 'no strong expression' in out
    calm = {'name': 'Gen. Leslie Groves', 'keys': ['general'], 'person': 'Groves in uniform, calm, gazing at the tower'}
    assert 'is calm' in ' '.join(thumbcheck.hero({'hero': calm}, 'f', [], texts))
    suit = {'name': 'President Truman', 'keys': ['president'], 'person': 'Truman in a suit and necktie, shouting'}
    assert 'not a military figure' in ' '.join(thumbcheck.hero({'hero': suit}, 'f', [], texts))
    good = {'name': 'Gen. Leslie Groves', 'keys': ['general'],
            'person': "Groves in khaki uniform and officer's cap, shouting an order, jaw clenched, the fireball behind him"}
    assert thumbcheck.hero({'hero': good}, 'f', [], texts) == []
    lake = {**good, 'person': "Groves in khaki uniform and officer's cap, shouting an order, a calm forest lake and clear sky behind him"}
    assert 'background is peaceful' in ' '.join(thumbcheck.hero({'hero': lake}, 'f', [], texts))   # Suwałki 2026-12-08: "quá bình yên"


def test_thumbnail_hero_japanese_names():
    """Film 1 Tsingtao (2026-12-08): Japanese scripts put the rank after the name (神尾光臣中将, マイアー=ヴァルデック大佐) and
    the hero check found nobody."""
    import thumbcheck
    script = ('師団長は神尾光臣中将です。そこで神尾中将は待ちました。総督のマイアー=ヴァルデック海軍大佐は迷いました。'
              'マイアー=ヴァルデックは降伏。ドイツ海軍大佐も見ていました。首相の大隈重信は喜びました。')
    texts = (script, '')
    mil = thumbcheck.military_people(*texts)
    assert mil['神尾'] == 2 and mil['マイアー=ヴァルデック'] == 2 and '海軍' not in mil and '大隈' not in mil
    good = {'name': '神尾光臣', 'keys': ['kamio'], 'person': "Kamio in 1914 khaki uniform and officer's cap, roaring an order, a fort under bombardment behind him"}
    assert thumbcheck.hero({'hero': good}, 'f', [], texts) == []
    assert 'not a military figure' in ' '.join(thumbcheck.hero({'hero': {**good, 'name': '大隈重信'}}, 'f', [], texts))
    # rank as a command post before the name (film 4-10 Verdun: 第2軍司令官、フィリップ・ペタン, never ペタン将軍)
    v = ('指揮を執るのは、第2軍司令官、フィリップ・ペタンです。ペタンは肺炎でした。首相のブリアンは黙りました。', '')
    mv = thumbcheck.military_people(*v)
    assert mv.get('ペタン') == 2 and 'ブリアン' not in mv
    # a place before a civil post is not a person (film 7: マルタ総督のメシュエン卿 ranked "マルタ" above Satō)
    m7 = ('佐藤皐蔵少将です。佐藤少将は出発しました。マルタ総督のメシュエン卿が観閲しました。マルタ、マルタ、マルタ。', '')
    assert 'マルタ' not in thumbcheck.people(*m7) and thumbcheck.people(*m7)['佐藤'] == 2


def test_thumbnail_era_matches_the_film():
    """User 2026-12-08, film 3 Suwałki (NATO flank today) came with General Samsonow and a "1914" label from its Tannenberg
    comparison: "luật thum bị lỏng chỗ này, lệch nội dung chính"."""
    import thumbcheck
    script = ('In 2018 Russia moved Iskander. Zapad 2021, Zapad 2025, in 2026 the brigade, by 2027 4,800 men, 2022 the war, 2024 Sweden, '
              '2023 Finland. Tannenberg 1914: Gen. Alexander Samsonow lost. ' + 'Samsonow. ' * 5)
    texts = (script, '')
    old = {'hero': {'name': 'Gen. Alexander Samsonow', 'keys': ['general'],
                    'person': 'Samsonow in Imperial Russian Army uniform and field cap, shouting an order'},
           'tag': '1914 · REKONSTRUKTION', 'lines': [{'text': 'SUWAŁKI'}]}
    out = ' '.join(thumbcheck.hero(old, 'f', [], texts))
    assert 'says 1914' in out and 'past era' in out
    today = {'hero': {'keys': ['polish soldier'], 'person': 'Polish soldier in helmet and camouflage uniform, shouting, '
                      'the forest border behind him'}, 'tag': '2026 · SUWAŁKI', 'lines': [{'text': 'SUWAŁKI'}]}
    assert thumbcheck.hero(today, 'f', [], texts) == []                    # an unnamed serviceman of today is fine here
    ww2 = ('Col. Paul Tibbets flew in 1945. ' + 'Tibbets. ' * 8 + '1944 1945 1943 1942 1941 1940 1939 2015')
    assert thumbcheck.era({'tag': '1945'}, {'person': 'Tibbets in uniform, shouting'}, 'f', (ww2, '')) == []  # a history film


def test_script_repeats_of_earlier_films(tmp_path, monkeypatch):
    """User 2026-12-07: "youtube gắt vụ trùng lặp giữa các phim" (films 1-3 retold the 509th, Tinian and Little Boy)."""
    import json, scriptrepeat as R
    monkeypatch.setattr(R, 'ROOT', tmp_path)
    old = tmp_path / 'evidence' / '1. Old film' / 'project'; old.mkdir(parents=True)
    said = 'Jeppson climbed back into the bomb bay and swapped the three green safing plugs for the red arming plugs before dawn.'
    opening = 'The single most destructive air mission in history was flown by one of the most defenseless bombers of the war.'
    old.joinpath('script.txt').write_text(f'{opening} The weather was clear and the crew was tired. {said} The end came fast and the city burned.', encoding='utf-8')
    d = tmp_path / 'projects' / 'new'; (d / 'qa').mkdir(parents=True)
    fresh = ['The crew woke at midnight and walked to the briefing hut under a sky full of stars.',
             'Nobody in the room knew the name of the city that would be chosen by the weather planes.',
             'The colonel told them only that the weapon was unlike anything ever dropped before that night.']
    sents = [{'id': 'S001', 'text': fresh[0]}, {'id': 'S002', 'text': fresh[1]}, {'id': 'S003', 'text': fresh[2]},
             {'id': 'S004', 'text': said}] + [{'id': f'S{i:03d}', 'text': f'Sentence number {i} tells something new about the mission and its crew.'} for i in range(5, 40)]
    (d / 'sentences.json').write_text(json.dumps(sents), encoding='utf-8')
    ids = lambda f: {x[1] for x in f}
    f = R.check(d, write=True, semantic=False)
    assert 'film-repeat-script' in ids(f) and 'S004' in (d / 'qa' / 'repeat-script.md').read_text(encoding='utf-8')
    (d / 'qa' / 'repeat-seen.txt').write_text('S004 | khác: a fact every film states, said in other words here\n', encoding='utf-8')
    assert R.check(d, semantic=False) == []
    sents[0]['text'] = opening  # an opening like an earlier film's cannot be cleared
    (d / 'sentences.json').write_text(json.dumps(sents), encoding='utf-8')
    (d / 'qa' / 'repeat-seen.txt').write_text('S001 | khác: x\nS004 | khác: x\n', encoding='utf-8')
    assert 'film-repeat-open:S001' in ids(R.check(d, semantic=False))
    old.joinpath('script.txt').write_text(' '.join(s['text'] for s in sents), encoding='utf-8')  # a copy of this film is skipped
    (d / 'script.txt').write_text(' '.join(s['text'] for s in sents), encoding='utf-8')
    assert R.check(d, semantic=False) == []


def test_paper_people_do_not_look_like_an_earlier_films(tmp_path):
    """User 2026-12-07, gengiay film 2: "Nhớ có luật vẽ mới chống trùng mà, sao bà cụ y phim trước nhỉ, y phim 1" (a new name,
    the same grey bun, mauve top and kit-default skin and build)."""
    import paper
    old = tmp_path / 'published' / 'paper' / 'f1'; old.mkdir(parents=True)
    (old / 'film.js').write_text("(() => { P.filmPerson('baGia', age => ({ gender: 'f', grey: 0.8, hairStyle: 'bun', top: 'cardigan', "
                                 "topColor: '#806070' })); P.filmPerson('ongTre', () => ({ gender: 'm', grey: 0 })); })();\n", encoding='utf-8')
    new = tmp_path / 'projects' / 'f2'; (new / 'paper').mkdir(parents=True)
    def film(js):
        (new / 'paper' / 'film.js').write_text('(() => { ' + js + ' })();\n', encoding='utf-8')
        return [f[1] for f in paper.cast_alike(new, {'A': {'preset': 'baMoi'}, 'B': {'preset': 'ongMoi'}}, [old / 'film.js'])]
    same = film("P.filmPerson('baMoi', age => ({ gender: 'f', grey: 0.85, hairStyle: 'bun', top: 'cardigan', topColor: '#7B5E6F' }));"
                "P.filmPerson('ongMoi', () => ({ gender: 'm', grey: 0.9, wrinkles: 0.8 }));")
    assert same == ['paper-own-look:baMoi']   # the grey-haired old man is not the young man of film 1
    assert film("P.filmPerson('baMoi', age => ({ gender: 'f', grey: 0.5, hairStyle: 'bob', hat: 'scarf', top: 'blouse', topColor: '#3F639B',"
                " skin: '#B98564', build: 0.9, headScale: 1.1 })); P.filmPerson('ongMoi', () => ({ gender: 'm', grey: 0.9 }));") == []
