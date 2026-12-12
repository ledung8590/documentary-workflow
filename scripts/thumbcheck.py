"""Thumbnail fact check, BEFORE the thumbnail is shown to the user (user 2026-11-14: the Barbarossa thumbnail showed a wrong
tank type and was only caught when the user asked "xe tăng ở thum đúng loại chưa", then had to be redone in a hurry).

  PY scripts/thumbcheck.py JOB out.jpg        (reads out.json, the spec that scripts/thumb.py writes next to the image)

Checks, printed as !! (must fix) / ! (look) lines and a review sheet:
  1. every number and year in the thumbnail text appears in the script (script.txt) or FACTS.md;
  2. every photo has a source id (spec "photo_id"/"photo2_id": a Commons file page id or "File:..." title, or a film media
     file named commons-<id>.*); its Commons record (title, description, date, categories) is fetched and printed;
  3. names and type words in the text (capitalised words, model designations like "Panzer III", "Bf 109", "Yamato") are
     looked up in the photo records: a word the text puts next to a photo but its record never mentions is flagged;
  4. the credit line names every photo's archive number and author;
  5. the year label: a year in "tag" that no photo record and no script line supports is flagged; a photo dated to a
     different year than the label says "Foto"/"写真"/"Photo" for is flagged.
Then a FRESH reviewer (a subagent that did not make the thumbnail) looks at the image and the sheet and states what each
photo really shows (vehicle/ship model, person, uniform, era) and whether every word, number and label is right.
"""
import json, re, sys, urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


def commons_record(pid):
    import media
    q = {'action': 'query', 'format': 'json', 'prop': 'imageinfo|categories', 'iiprop': 'extmetadata', 'cllimit': 50,
         'iiextmetadatafilter': 'ImageDescription|DateTimeOriginal|ObjectName|Artist'}
    if str(pid).isdigit():
        q['pageids'] = pid
    else:
        q['titles'] = pid if str(pid).startswith('File:') else 'File:' + str(pid)
    d = json.loads(media._get('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(q)))
    p = next(iter(d['query']['pages'].values()))
    md = ((p.get('imageinfo') or [{}])[0]).get('extmetadata', {})
    strip = lambda s: re.sub(r'<[^>]+>', ' ', s or '').replace('&nbsp;', ' ')
    return {'artist': re.sub(r'\s+', ' ', strip(md.get('Artist', {}).get('value'))).strip()[:120], 'title': p.get('title', ''), 'description': re.sub(r'\s+', ' ', strip(md.get('ImageDescription', {}).get('value')))[:600],
            'date': strip(md.get('DateTimeOriginal', {}).get('value')), 'categories': [c['title'].removeprefix('Category:') for c in p.get('categories', [])]}


def norm_num(s):
    return re.sub(r'[\s., ]', '', s)


def lettering(spec):
    """Every archival thumbnail sets its hook in the channel's stencil lettering (user 2026-11-28: first for the Japanese
    channel, from its brief G:/YOUTUBE/LS_NHAT/MO_TA.txt, then "kiểu chữ này dành mọi phim các nước mà genvideo làm"):
    off-white distressed stencil, thick black outline, no red or yellow on the text, every line 15-20 % of the height.
    Film 185 came with a thin serif line and a red line at 10 % and 13 %. Returns messages."""
    lines = [ln for ln in spec.get('lines') or [] if ln.get('text')]
    out = []
    if not lines:
        return ['!! build the thumbnail with "layout": "free" and "lines" in "font": "stencil" (scripts/thumb.py): the fixed layouts carry the old lettering']
    for ln in lines:
        if ln.get('font') != 'stencil':
            out.append(f'!! "{ln["text"]}": set "font": "stencil" (off-white worn stencil lettering with a thick black outline)')
        elif ln.get('color') not in (None, 'white', 'offwhite', 'cream'):
            out.append(f'!! "{ln["text"]}": the lettering is white or off-white only, no red or yellow on the text')
        elif int(ln.get('h', 120)) < 100:
            out.append(f'!! "{ln["text"]}": letters {ln.get("h")} px high: at least 100 px (15-20 % of the height); short rows (1-3 words, 2-4 Japanese characters), up to 4 rows')
    return out


def colour(img):
    """Archival thumbnails are black-and-white pictures (user 2026-12-01: film 115 came back in colour and no longer matched the
    channel). Share of clearly coloured pixels; small navy labels stay under the limit."""
    from PIL import Image
    import numpy as np
    h = np.asarray(Image.open(img).convert('HSV').resize((320, 180))) / 255
    share = float(((h[..., 1] > 0.3) & (h[..., 2] > 0.25)).mean())
    return [f'!! the picture is in colour ({share:.0%} coloured pixels, limit 15 %): archival thumbnails are black-and-white; '
            f'convert the background to greyscale before the lettering (labels may stay navy)'] if share > 0.15 else []


HEROES = ROOT / 'templates' / 'archival' / 'thumb_heroes.json'  # the main subject of each delivered archival thumbnail, oldest first


def hero(spec, film, registry=None, texts=None):
    """The main subject is a military figure in strong action or expression, and it is not the hero of the last 4 films
    (user 2026-11-15 and 2026-12-01; film 2 Hiroshima, 2026-12-03, came with a B-29 again right after film 1's B-29: "chả khác
    thum phiên trước", "có rule thum có nhân vật biểu cảm quân đội mạnh mẽ"). thumbrepeat compares layouts, not subjects, so the
    spec states the hero: "hero": {"person": "tail gunner shouting into his microphone", "keys": ["tail gunner", "airman"]}.
    `keys` are the one to three words a viewer would use for the main subject; a key shared with one of the last 4 films is a repeat."""
    h = spec.get('hero')
    if not isinstance(h, dict) or not str(h.get('person', '')).strip() or not h.get('keys'):
        return ['!! the spec has no "hero": {"name": the main character of the script, "person": who is shown and what they do, "keys": [main-subject words]}: '
                'an archival thumbnail shows a named main character (general, leader, commander) in strong action or expression (shouting, aiming, running, a face under strain) in front of the '
                "film's most violent picture; an aircraft, ship or cloud alone is not a hero"]
    reg = registry if registry is not None else (json.loads(HEROES.read_text(encoding='utf-8')) if HEROES.exists() else [])
    mine = {str(k).strip().lower() for k in h['keys']}
    my_fam = hero_families(h)
    modern = modern_film(film_texts(film, texts)[0])
    # a present-day film may show a present-day serviceman the script does not name (its named people are mostly politicians)
    out = ([] if modern and not str(h.get('name', '')).strip() else named_hero(h, film, texts)) + military_look(h, film, texts)
    out += era(spec, h, film, texts)
    for e in [e for e in reg if e.get('film') != film][-4:]:
        same = (mine & {str(k).strip().lower() for k in e.get('keys', [])}) | (my_fam & hero_families(e))
        if h.get('name') and e.get('name') and surname(h['name']) == surname(e['name']):
            same.add(f'same person: {e["name"]}')
        if same:
            out.append(f'!! the hero repeats "{e["film"]}" ({", ".join(sorted(same))}): the main subject differs from the last 4 films')
    return out


# A named main character, not an unknown soldier (user 2026-12-07 after films 1-3: "thum cũng tù túng, quanh quẩn chỉ lính, trong
# khi kịch bản thiếu gì nhân vật chính, nên chọn nhân vật nổi nhất ví dụ tướng hitler gì đó, toàn lính vô danh ko ổn").
# The spec's hero gets "name": the person as the script names him; he must be one of the script's most-mentioned people.
TITLE_RX = (r"\b(?:Gen\.|General|Col\.|Colonel|Maj\.|Major|Capt\.|Captain|Lt\.|Lieutenant|Sgt\.|Sergeant|Adm\.|Admiral|Marshal|"
            r"President|Emperor|Chancellor|Dr\.|Physicist|Premier|Minister|Führer|Generaloberst|Generalfeldmarschall|Oberst|"
            r"Hauptmann|Leutnant|Feldmarschall|Reichsführer|Kaiser|Tướng|Đại tướng|Thống chế|Tổng thống|PFC)")
NAME_TOK = r"""(?:(?:(?:de|von|van|del|da|di)\s+)*[A-ZÀ-Ỹ][\w.'-]*|"[^"\n]+")"""
NAME_RX = re.compile(TITLE_RX + r"\s+(" + NAME_TOK + r"(?:\s+" + NAME_TOK + r")*)")
NAME_STOP = {'Jr', 'Sr', 'Army', 'Air', 'Force', 'Forces', 'Group', 'Command', 'The', 'Staff', 'Gen', 'General', 'Corps', 'Division', 'Fleet'}
PROMINENT = 0.5  # the hero is mentioned at least half as often as the script's most-mentioned person


# Japanese scripts put the rank after the name with no space (神尾光臣中将, 神尾中将, マイアー=ヴァルデック大佐; film 1 Tsingtao,
# 2026-12-08: the hero check found nobody in a Japanese script). A kanji name counts by its first two characters (the family name).
JA_MIL = r'(?:元帥|将軍|大将|中将|少将|准将|大佐|中佐|少佐|大尉|中尉|少尉|提督|軍曹|伍長|上等兵)'
JA_TITLE = r'(?:' + JA_MIL[3:-1] + r'|首相|外相|総理|総統|皇帝|天皇|大統領|総督)'
JA_NAME = r'([一-鿿々]{2,4}|[ァ-ヺー=＝・]{3,})(?:海軍|陸軍)?'
JA_NAME_RX, JA_MIL_RX = re.compile(JA_NAME + JA_TITLE), re.compile(JA_NAME + JA_MIL)
# A command post before the name is a military title too (第2軍司令官、フィリップ・ペタン; film 4-10 Verdun, 2026-12-09: the
# script never wrote ペタン将軍 and the hero check called the general a civilian).
JA_CMD_RX = re.compile(r'(?:司令官|司令長官|参謀総長|参謀長|師団長|軍団長)[、,]?\s*' + JA_NAME)


JA_STOP = {'海軍', '陸軍', '大正', '明治', '昭和', '日本', '英国', '独国', '艦隊', '連合', '帝国', '第二', '第一', '重砲', '要塞', '守備', '航空', '機動', '部隊', '司令'}


def ja_names(rx, text):
    for m in rx.finditer(text):
        if text[m.end():m.end() + 1] == 'の' and re.search(r'(?:総督|首相|外相|総理|大統領)$', m.group(0)):
            continue  # a place before a civil post (マルタ総督のメシュエン卿, film 7): the person comes after の
        s = surname(m.group(1))
        if s and s not in JA_STOP and not s.endswith(('軍', '隊', '国', '団')):
            yield s


def cjk(s):
    return bool(re.fullmatch(r'[一-鿿々ァ-ヺー=＝・]+', str(s).strip()))


def count(s, script):
    if cjk(s):
        return script.count(s)
    return len(re.findall(r'(?<![\w-])' + re.escape(s) + r'(?![\w-])', script))


def surname(name):
    if cjk(name):
        n = str(name).strip()
        return n[:2] if re.fullmatch(r'[一-鿿々]{3,}', n) else re.split(r'[・]', n)[-1]
    toks = [t.strip('.,"') for t in str(name).split() if not t.startswith('"') and len(t.strip('.,')) > 2 and t.strip('.,') not in NAME_STOP]
    return toks[-1] if toks else ''


def people(script, facts=''):
    """{surname: mentions in the script} for every titled person in the script and FACTS.md (Col. Paul Tibbets -> Tibbets)."""
    out = {}
    for m in NAME_RX.finditer(facts + '\n' + script):
        s = surname(m.group(1))
        if s and s[0].isupper():
            out[s] = count(s, script)
    for s in ja_names(JA_NAME_RX, facts + '\n' + script):
        out[s] = count(s, script)
    for s in re.findall(r'\b(Hitler|Stalin|Churchill|Roosevelt|Mussolini|Hirohito|Napoleon)\b', script):  # often named without a title
        out[s] = len(re.findall(r'\b' + s + r'\b', script))
    return {k: v for k, v in out.items() if v}


def film_texts(film, texts=None):
    if texts is None:
        d = ROOT / 'projects' / film
        texts = tuple((d / f).read_text(encoding='utf-8') if (d / f).exists() else '' for f in ('script.txt', 'FACTS.md'))
    return texts


# A military look, never a politician (user 2026-12-07, film 4 Trinity came with Oppenheimer in a pork-pie hat, coat and tie, calm:
# "thum quân sự, cấm nhân vật kiểu nhìn như chính trị gia com lê, cà vạt, điềm tĩnh"). The hero is a person the script names with a
# military rank (or a war leader always seen in uniform), the spec's "person" puts him in uniform and in strong expression or action.
MIL_TITLE_RX = (r"\b(?:Gen\.|General|Brig\.|Brigadier|Col\.|Colonel|Lt\. Col\.|Maj\.|Major|Capt\.|Captain|Lt\.|Lieutenant|Sgt\.|Sergeant|"
                r"Adm\.|Admiral|Commander|Cmdr\.|Marshal|Generaloberst|Generalfeldmarschall|Oberst|Hauptmann|Leutnant|Feldmarschall|"
                r"Reichsführer|Tướng|Đại tướng|Thống chế|PFC|Pvt\.|Private|Corporal|Cpl\.)")
MIL_NAME_RX = re.compile(MIL_TITLE_RX + r"\s+(" + NAME_TOK + r"(?:\s+" + NAME_TOK + r")*)")
UNIFORM_LEADERS = ('Hitler', 'Stalin', 'Mussolini', 'Hirohito', 'Napoleon', 'Tojo', 'Zhukov', 'Rommel')
CIVIL_DRESS = (r"\b(suits?|business suits?|three-piece|neckties?|neck ties?|bow ties?|ties?|pork-?pie|fedora|trilby|homburg|bowler|top hat|"
               r"overcoat|trench ?coat|tweed|lab coat|civilian|jacket and tie|waistcoat|briefcase|pipe)\b")
UNIFORM = (r"\b(uniforms?|helmets?|fatigues|khaki|battledress|officer'?s caps?|peaked caps?|service caps?|garrison caps?|field caps?|"
           r"epaulett?es?|insignia|stars on (?:his|the) (?:collar|shoulders?)|combat gear|flak jackets?|field jackets?|tunics?|greatcoats?)\b")
CALM = (r"\b(calm|calmly|composed|serene|pensive|thoughtful|contemplative|reflective|quiet|quietly|stoic|placid|"
        r"gazing|looking into the distance|staring into the distance|smil\w*|relaxed|dignified|haunted|wistful)\b")
STRONG = (r"\b(shout\w*|yell\w*|roar\w*|bark\w*|scream\w*|bellow\w*|snarl\w*|gritted|clenched|grimac\w*|furious|fury|rage|"
          r"enraged|anguish\w*|aiming|firing|charging|running|slamming|pounding|pointing hard|wild-eyed|teeth bared|"
          r"veins|sweat\w*|straining)\b")


def military_people(script, facts=''):
    """{surname: mentions} for everyone the script or FACTS.md names with a military rank, plus war leaders seen in uniform."""
    out = {}
    for m in MIL_NAME_RX.finditer(facts + '\n' + script):
        s = surname(m.group(1))
        if s and s[0].isupper():
            out[s] = count(s, script)
    for rx in (JA_MIL_RX, JA_CMD_RX):
        for s in ja_names(rx, facts + '\n' + script):
            out[s] = count(s, script)
    for s in UNIFORM_LEADERS:
        n = len(re.findall(r'\b' + s + r'\b', script))
        if n:
            out[s] = n
    return {k: v for k, v in out.items() if v}


def military_look(h, film, texts=None):
    script, facts = film_texts(film, texts)
    person = str(h.get('person', ''))
    out = []
    if script.strip() and str(h.get('name', '')).strip():
        mil = sorted(military_people(script, facts).items(), key=lambda x: -x[1])
        if surname(h['name']) not in dict(mil):
            out.append(f'!! the hero "{h["name"]}" is not a military figure (the script never gives him a military rank): a military '
                       'thumbnail never shows a politician, scientist or official in a suit; pick a commander the script follows: '
                       + (', '.join(f'{k} {v}' for k, v in mil[:6]) or 'none found'))
    bad = sorted({m.group(0).lower() for m in re.finditer(CIVIL_DRESS, person, re.I)})
    if bad:
        out.append(f'!! the hero is dressed like a politician ({", ".join(bad)}): put him in uniform (helmet, field cap, officer\'s cap, khaki)')
    elif not re.search(UNIFORM, person, re.I):
        out.append('!! the hero\'s "person" does not put him in uniform: say what he wears (uniform, helmet, officer\'s cap, khaki)')
    calm = sorted({m.group(0).lower() for m in re.finditer(CALM, person, re.I)})
    if calm:
        out.append(f'!! the hero is calm ({", ".join(calm)}): a military thumbnail shows strong expression or action')
    elif not re.search(STRONG, person, re.I):
        out.append('!! the hero\'s "person" names no strong expression or action (shouting, roaring an order, jaw clenched, '
                   'grimacing, aiming, charging); "tense" or "determined" alone reads as calm at 320x180')
    still = sorted({m.group(0).lower() for m in re.finditer(BG_CALM, person, re.I)})
    if still:
        out.append(f'!! the background is peaceful ({", ".join(still)}): the hero stands in front of the film\'s most violent or '
                   'tense picture (smoke, fire, tanks, a burning ship, a storm over the front), never a calm lake or a sunny meadow')
    return out


# The background is tense too (user 2026-12-08, film 3 Suwałki: a shouting Polish soldier in front of a still forest lake and a
# clear sky: "nền ko đạt, quá bình yên").
BG_CALM = (r"\b(calm|still|placid|tranquil|peaceful|idyllic|serene|sunny|sunlit|clear sky|blue sky|mirror\w*|reflection\w*|"
           r"meadow|picnic|quiet lake|forest lake|lakeside|lake shore|by the lake|beside the lake|calm water|summer day)\b")


def named_hero(h, film, texts=None):
    script, facts = film_texts(film, texts)
    if not script.strip():
        return []
    ranked = sorted(people(script, facts).items(), key=lambda x: -x[1])
    top = ', '.join(f'{k} {v}' for k, v in ranked[:6])
    if not str(h.get('name', '')).strip():
        return ['!! the hero has no "name": the thumbnail shows a named main character of the script (a general, a leader, the '
                f'commander, the ace), never an unknown soldier; most-mentioned people: {top or "none found"}']
    s = surname(h['name']); n = count(s, script)
    if not n:
        return [f'!! the hero "{h["name"]}" is not named in the script; most-mentioned people: {top or "none found"}']
    if ranked and n < PROMINENT * ranked[0][1]:
        return [f'!! the hero "{h["name"]}" ({n} mentions) is a side character: pick one of the most-mentioned people ({top})']
    return []


# The thumbnail's era is the film's main era (user 2026-12-08, film 3 Suwałki: a film on today's NATO flank came with General
# Samsonow, 1914, and a "1914" label, taken from its Tannenberg comparison: "luật thum bị lỏng chỗ này, lệch nội dung chính"; the
# named-hero rule had pushed it to the best-known titled name, who lived a century earlier). When most of the script's years are
# 1991 or later, the hero is a serviceman of today in today's uniform and every year on the thumbnail is 1991 or later.
MODERN = 1991
YEAR_RX = r'(?<!\d)(1[5-9]\d\d|20[0-4]\d)(?!\d)'
OLD_ERA = (r"\b(imperial|tsarist|czarist|wehrmacht|weltkrieg|world war|wwi|wwii|ww1|ww2|napoleonic|kaiserlich\w*|reichswehr|"
           r"waffen-ss|red army|rote armee|cold war|kalter krieg|pickelhaube|kepi|tunic|greatcoat|19th century)\b")


def modern_film(script):
    ys = [int(y) for y in re.findall(YEAR_RX, script)]
    return len(ys) >= 8 and sum(y >= MODERN for y in ys) / len(ys) >= 0.5


def era(spec, h, film, texts=None):
    script, _ = film_texts(film, texts)
    if not modern_film(script):
        return []
    out = []
    words = ' '.join([str(spec.get('tag', ''))] + [str(l.get('text', '')) for l in spec.get('lines', []) if isinstance(l, dict)])
    old = sorted({y for y in re.findall(YEAR_RX, words) if int(y) < MODERN})
    if old:
        out.append(f'!! the thumbnail says {", ".join(old)} but the film is about today (most of the script years are {MODERN} or '
                   'later): a year from a historical comparison makes it look like a history film; use the year the film is about')
    who = ' '.join([str(h.get('person', '')), str(h.get('name', ''))] + [str(k) for k in h.get('keys', [])])
    past = sorted({m.group(0).lower() for m in re.finditer(OLD_ERA, who, re.I)} |
                  {y for y in re.findall(YEAR_RX, who) if int(y) < MODERN})
    if past:
        out.append(f'!! the hero belongs to a past era ({", ".join(past)}) but the film is about today: show a serviceman of today in '
                   "today's uniform (helmet, plate carrier, camouflage) in strong action, not a figure from the film's historical comparison")
    return out


# Different words, same picture (films 1-3, 2026-12-06: bombardier, tail-gunner airman, then a pilot, all a US flyer in a B-29
# window; the keys never matched and the user said "2 phim trước đã phi công rùi, phim này y chang"). A family shared with one of
# the last 4 films is a repeat as well, whatever the keys say.
HERO_FAMILIES = {
    'aircrew in the plane': r'\b(pilot|co-?pilot|bombardier|airman|airmen|aircrew|flight ?crew|tail gunner|waist gunner|navigator|'
                            r'flight engineer|radio operator|weaponeer|flyer|aviator|cockpit|glass nose|flight cap|control yoke|'
                            r'bombsight)\b',
}


def hero_families(h):
    text = ' '.join([str(h.get('person', ''))] + [str(k) for k in h.get('keys', [])]).lower()
    return {f'family: {name}' for name, rx in HERO_FAMILIES.items() if re.search(rx, text)}


def record_hero(spec, film):
    """Called by the deliver gate once the thumbnail passes: the next films compare with this one."""
    reg = [e for e in (json.loads(HEROES.read_text(encoding='utf-8')) if HEROES.exists() else []) if e.get('film') != film]
    reg.append({'film': film, 'person': spec['hero']['person'], 'keys': list(spec['hero']['keys']),
                **({'name': spec['hero']['name']} if spec['hero'].get('name') else {})})
    HEROES.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + chr(10), encoding='utf-8')


def main(job, img):
    d = Path(job) if Path(job).is_dir() else ROOT / 'projects' / job
    spec = json.loads(Path(img).with_suffix('.json').read_text(encoding='utf-8'))
    script = ''.join((d / f).read_text(encoding='utf-8') for f in ('script.txt', 'FACTS.md') if (d / f).exists())
    snum = norm_num(script)
    texts = {k: spec[k] for k in ('tag', 'kicker', 'title', 'title2', 'red', 'date') if spec.get(k)}
    texts.update({f'line{i + 1}': ln['text'] for i, ln in enumerate(spec.get('lines') or []) if ln.get('text')})  # layout "free" (thumb.py)
    warn = 0
    for m in hero(spec, d.name):
        print(m); warn += 1
    # 1. numbers and years
    for k, s in texts.items():
        for n in re.findall(r'\d[\d., ]*(?:\s*[–-]\s*\d[\d.,]*)?', s):
            parts = [norm_num(x) for x in re.split(r'\s*[–-]\s*', n) if x.strip()]
            missing = [x for x in parts if x and x not in snum]
            if missing:
                print(f'!! {k} "{s}": number {n} is not in script.txt/FACTS.md: check it or change the text'); warn += 1
    # 2. photo records
    recs = {}
    for key in ('photo', 'photo2'):
        if not spec.get(key):
            continue
        pid = spec.get(f'{key}_id') or (re.search(r'commons-(\d+)', Path(spec[key]).name) or [None, None])[1]
        if not pid:
            print(f'!! {key} {Path(spec[key]).name}: no source id: set "{key}_id" (Commons page id or File: title)'); warn += 1; continue
        try:
            recs[key] = commons_record(pid)
        except Exception as e:  # noqa: BLE001
            print(f'!! {key}: Commons record {pid} could not be read ({e})'); warn += 1
    # 2b. the credit line names every photo (archive number or title) and its author (Bundesarchiv attribution needs both)
    cred = spec.get('credit', '')
    for key, r in recs.items():
        num = re.search(r'Bild[ _]([\w-]+)', r['title'])
        if num and num.group(1) not in cred:
            print(f'!! credit does not name {key} ({r["title"]}): add its archive number'); warn += 1
        au = re.split(r'[,(/]', r.get('artist', ''))[0].strip()
        if au and not re.search(r'unknown|unbekannt|anonym|missing name|not credited|uncredited', au, re.I) and au.split()[-1].lower() not in cred.lower() and au.split()[0].lower() not in cred.lower():
            print(f'!! credit lacks the author of {key}: "{r["artist"]}"'); warn += 1
    # 3. names / type words vs the photo records
    blob = ' '.join(json.dumps(r, ensure_ascii=False) for r in recs.values()).lower()
    words = set()
    for s in texts.values():
        words |= set(re.findall(r'\b(?:[A-ZÄÖÜ][\w-]+(?:\s+(?:[IVX]+\b|\d{1,3}[A-Za-z]?\b))?)', s))  # 'Panzer III', 'Typ 97'; not 'Juni 1941'
        words |= set(re.findall(r'\b[A-Z][a-z]{0,3}\s?\d{2,3}[A-Za-z]?\b', s))  # Bf 109, Ju 87, T-34 style
    common = {'Der', 'Die', 'Das', 'Warum', 'Ein', 'Eine', 'Foto', 'The', 'Why', 'How', 'Sieg', 'Fehler', 'Krieg', 'Juni', 'Juli', 'Mai'}
    for w in sorted(words):
        if w in common or len(w) < 3:
            continue
        if w.lower() not in blob and w.lower() not in script.lower():
            print(f'! "{w}" is neither in the photo records nor in the script: is it right?')
        elif w.lower() not in blob and re.search(r'\s[IVX]+$|\d', w):  # the numeral is its own word: 'NAGASAKI' ends in I and is no type (Bockscar, 2026-12-03)
            print(f'!! "{w}" (a type/model) is not in any photo record: confirm the photo really shows it'); warn += 1
    # 4. year label
    years_tag = re.findall(r'1[0-9]{3}|20[0-9]{2}', spec.get('tag', ''))
    for y in years_tag:
        in_rec = any(y in json.dumps(r) for r in recs.values())
        if not in_rec and y not in script:
            print(f'!! tag year {y} is in neither the photo records nor the script'); warn += 1
        if re.search(r'Foto|Photo|写真|Ảnh', spec.get('tag', '')) and recs.get('photo') and y not in json.dumps(recs['photo']):
            print(f'!! tag says the photo is from {y}, but its record does not say so: {recs["photo"]["date"] or "no date"}'); warn += 1
    MONTHS = r'Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember|January|February|March|June|July|October|December|tháng|月'
    if re.search(r'Foto|Photo|写真|Ảnh', spec.get('tag', '')) and re.search(MONTHS, spec.get('tag', '')) and recs.get('photo') \
            and not re.search(r'\d{4}-(?:0[1-9]|1[0-2])-|' + MONTHS, recs['photo']['date'] + ' ' + recs['photo']['title']):
        print(f'!! tag gives the photo a month, its record only says "{recs["photo"]["date"][:40]}": drop the month or name the event instead'); warn += 1
    # 5. the channel's lettering, 6. black-and-white picture
    for m in lettering(spec) + colour(img):
        print(m); warn += 1
    print('\n== review sheet (give it, with the image, to a fresh reviewer) ==')
    print('text:', json.dumps(texts, ensure_ascii=False))
    for k, r in recs.items():
        print(f'{k}: {r["title"]} | date: {r["date"] or "-"}\n   description: {r["description"]}\n   categories: {", ".join(r["categories"][:20])}')
    print(f'\nthumbcheck: {warn} must-fix')
    return warn


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], sys.argv[2]) else 0)
