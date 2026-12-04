"""Documentary pipeline CLI. Run from the workspace root with the venv python (PY).

  PY scripts/doc.py doctor
  PY scripts/doc.py ingest                      input/<name>.wav + <name>.srt (default, "narration" mode)
                                                or input/<job>/script.txt ("tts" fallback) -> projects/<job>/
  Narration mode (voice made elsewhere, e.g. AI84/MiniMax; never regenerated here):
  PY scripts/doc.py pace JOB                    pacing.json: cut points in silence, emotion + new pause per unit
  PY scripts/doc.py assemble JOB                rebuild voice.wav with the new pauses (+ voice/replace/U###.wav
                                                re-reads spliced in), retimed SRT, words, timeline.json
  TTS fallback mode:
  PY scripts/doc.py split JOB                   sentences.json: emotion + designed pause per sentence
  PY scripts/doc.py tts JOB [--run|--mock] [--only S003,S010]   ElevenLabs per sentence (dry run by default)
  PY scripts/doc.py assemble JOB                trim clips, lay them out with the designed gaps
  PY scripts/doc.py status JOB
  PY scripts/doc.py qa JOB --video FILE [--stt [--run]]   black/freeze/loudness; STT match (costs credits)

Later stages (media, maps, music, sfx, render, mix, studio) are designed in docs/ARCHITECTURE.md and not built yet.
"""
import argparse, difflib, json, re, shutil, subprocess, sys, unicodedata, urllib.parse
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, PROJECTS, SR, read, write, digest, run, probe, load_audio, save_wav, db, job_dir, mark, elevenlabs_key
import sentences as SENT
import timeline as TL
import pacing as PACE

DEFAULTS = {
    'title': '', 'language': None, 'mode': 'tts',
    'pacing': {'lead_in': 1.5, 'tail': 2.0, 'beat_snap': True},
    # default voice path: script.txt -> AI84 eleven_v4 per sentence with emotion tags (voice chosen by language)
    'voice': {'provider': 'ai84', 'voice_id': '', 'model': 'eleven_v4', 'language_code': None, 'audio_tags': True,
              'format': 'mp3_44100_128', 'lead_in': 0.8, 'tail': 2.5, 'settings': {}},  # 0.8 s: the narration starts with the first picture (user 2026-11-24; was 2.6 s for the music intro, music is off since 2026-11-22); stories raise it for their notice
    'video': {'width': 1920, 'height': 1080, 'fps': 24},
    'qa': {'stt_model': 'scribe_v1', 'stt_min_match': 0.97},
}
# narrator per script language (AI84 shared voices chosen by the user, 2026-10-30); job.json voice.voice_id overrides
VOICES = {'en': ('Gubgw9l4dtIoQA9YZHgx', 'Brian - Deep, Resonant and Comforting'),
          'es': ('l1zE9xgNpUTaQCZzpNJa', 'Alberto Rodríguez - Serious, Narrative'),
          'vi': ('3VnrjnYrskPMDsapTr8X', 'Tung Dang - Deep, Warm and Resonant'),
          'de': ('ML23UVoFL5mI6APbRAeR', 'Robert Ranger - Cool Storyteller'),
          'ja': ('4oeIbMTUt5QeJy4ZX1FC', 'Koichi Yashiro - Deep Cinematic')}  # chosen by the user 2026-11-04 for 30-60 min military films
# story narrators (/gentruyen): the user's MiniMax cloned voices on AI84, sent as whole chunks that the voice reads with its own
# expression (viewers liked them: TUNG_DUY_V2 for Vietnamese, LS_US for US English stories, 2026-11-02); job.json voice overrides
# the user's MiniMax cloned voices on AI84, read in whole chunks (no emotion tags): stories AND archival films since 2026-11-14
# (viewers disliked the sudden emphasis of per-sentence eleven_v4 jobs with emotion tags)
MINIMAX_VOICES = {'vi': 'TUNG_DUY_V2', 'en': 'LS_US', 'es': 'LS_TBN', 'ja': 'LS_NHAT', 'de': 'LS_ĐỨC'}
STORY_VOICES = MINIMAX_VOICES
# every language uses AI84 eleven_v4 with VOICES again, films and stories, never MiniMax by default (user 2026-11-16:
# de/ja first, then "Tiếng Việt, Anh và Tây Ban Nha cho luôn elevenlabs"); a job's brief.json voice can still pick MiniMax
V4_LANGS = set(MINIMAX_VOICES) | set(VOICES)
# US English STORIES (/gentruyen) are read by the user's MiniMax cloned voice LS_US again (user 2026-11-29: "Khán giả US họ chê giọng này.
# Bên truyện cho lại giọng minimax us mặc định đi"; the eleven_v4 voice Brian had read the stories since 2026-11-16). Archival films and
# the other story languages stay on eleven_v4; a job's brief.json voice still wins.
STORY_MINIMAX = {'en'}
# Vietnamese is read by Vbee.vn by default, every genre (user 2026-12-04: "từ giờ giọng mặc định việt nam sẽ là vbee"; Anh Tú Pro
# (Beta)). Whole chunks like MiniMax (one per chapter, <= vbee.MAX_CHARS), Whisper cuts them; a job's brief.json voice still wins.
VBEE_VOICES = {'vi': ('sg_male_anhtu_yt_24k-pre', 'Anh Tú Pro (Beta)')}
MINIMAX_LANG = {'vi': 'Vietnamese', 'en': 'English', 'de': 'German', 'es': 'Spanish', 'fr': 'French', 'ja': 'Japanese'}
EDGE_DB = -40.0          # clip head/tail must be quieter than this after trimming
TRIM_DB = -42.0          # speech onset/offset threshold (10 ms RMS)
HEAD_PAD, TAIL_PAD = 0.04, 0.09


def merge(a, b):
    import copy
    out = copy.deepcopy(a)  # never share nested defaults between jobs
    for k, v in (b or {}).items():
        out[k] = merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return out


def detect_language(text):
    """ja / vi / es / de / en from the script itself (job.json 'language' overrides). Cheap and transparent: Japanese
    kana, Vietnamese tone marks, Spanish marks and stop words; English otherwise."""
    t = text.lower()
    if len(re.findall(r'[぀-ヿ]', t)) > max(20, len(t) // 50):  # hiragana / katakana (Chinese has none)
        return 'ja'
    if len(re.findall(r'[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]', t)) > max(5, len(t) // 200):
        return 'vi'
    words = re.findall(r'[a-záéíóúñüäöß]+', t)
    de = sum(w in {'der', 'die', 'das', 'und', 'ist', 'nicht', 'mit', 'ein', 'eine', 'zu', 'den', 'von', 'auf', 'im', 'sich', 'wurde', 'auch', 'dem', 'des'} for w in words)
    es = sum(w in {'el', 'la', 'los', 'las', 'que', 'de', 'del', 'y', 'en', 'un', 'una', 'por', 'con', 'para', 'su', 'se', 'fue'} for w in words)
    en = sum(w in {'the', 'and', 'of', 'to', 'in', 'a', 'was', 'that', 'for', 'with', 'his', 'by', 'were', 'it'} for w in words)
    if de > max(es, en) or (re.search(r'[äöß]', t) and de >= en):
        return 'de'
    return 'es' if es > en or re.search(r'[ñ¿¡]', t) else 'en'


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-') or 'job'


# ---------------------------------------------------------------- doctor / ingest
def doctor():
    ok = True
    for tool in ('ffmpeg', 'ffprobe'):
        path = shutil.which(tool); ok &= bool(path)
        print(f'{tool:10s} {"ok " + path if path else "MISSING"}')
    for mod in ('numpy', 'soundfile'):
        try:
            __import__(mod); print(f'{mod:10s} ok')
        except ImportError:
            ok = False; print(f'{mod:10s} MISSING (pip install -r requirements.txt)')
    print(f'{"11labs key":10s} {"set" if elevenlabs_key() else "MISSING: set user env ELEVENLABS_API_KEY"}')
    from elevenlabs import subscription
    sub = subscription()
    if sub:
        print(f'{"11labs plan":10s} {sub}')
        print('           (the direct ElevenLabs account: SFX and speech-to-text only; it never limits `tts --run`)')
    import ai84
    left = ai84.credits()
    print(f'{"AI84 voice":10s} ' + (f'{left:,} credits left (the narration voice is paid from this balance; 1 character is about 1 credit)'
                                    if left is not None else 'balance not readable now: run `tts --run` anyway, AI84 itself refuses a job it cannot pay'))
    import vbee
    print(f'{"Vbee voice":10s} ' + ('credentials found (default Vietnamese narrator)' if vbee.configured()
                                    else 'credentials MISSING: set user env VBEE_APP_ID / VBEE_ACCESS_TOKEN'))
    sys.exit(0 if ok else 1)


def discover(folder):
    """[(dir, job name, srt, audio | None, script | None)]. Default: a narration script `<name>.txt` (voice is
    generated); a WAV+SRT pair with the same base name is a supplied-narration job."""
    folder = Path(folder); jobs = []
    for d in [folder] + sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith('_')):
        srts = sorted(d.glob('*.srt'))
        for srt in srts:
            audio = next((srt.with_suffix(e) for e in PACE.AUDIO_EXT if srt.with_suffix(e).exists()), None)
            if audio:
                name = d.name if d != folder and len(srts) == 1 else srt.stem
                jobs.append((d, name, srt, audio, None))
            else:
                print(f'skip {srt.name}: no audio with the same base name')
        if d == folder:  # every loose input/<name>.txt is its own job
            stems = {s.stem for s in srts}
            jobs += [(d, p.stem, None, None, p) for p in sorted(d.glob('*.txt')) if p.stem not in stems and p.name.lower() != 'readme.txt']
            continue
        if srts:
            continue
        scripts = [p for p in d.glob('*') if p.suffix.lower() in ('.txt', '.md') and p.name.lower() != 'readme.md']
        named = [p for p in scripts if p.stem.lower() == 'script'] or (scripts if len(scripts) == 1 else [])
        if named:
            jobs.append((d, d.name, None, None, named[0]))
        elif scripts:
            print(f'skip {d}: several scripts and none named script.txt')
    return jobs


def story_title(name):
    """A readable default title from an input name: '86. MẬT DANH ... I Truyện' -> 'Mật danh ...' (agent shortens it)."""
    t = re.sub(r'^\s*\d+\s*[.)-]\s*', '', name)
    t = re.split(r'\s+[I|]\s+', t)[0].strip()
    return t[:1].upper() + t[1:].lower() if t.isupper() else t


def ingest(folder, story=False, only=None):
    """story: fiction narrated over the user's images (docs/STORY_MODE.md, /gentruyen); only: name substring filter."""
    if story:
        import story as STORY
        found = [(Path(folder), j['name'], None, None, j['script'], j) for j in STORY.discover(folder)]
    else:
        found = [f + (None,) for f in discover(folder)]
    if only:
        found = [f for f in found if only.lower() in f[1].lower()]
    if not found:
        sys.exit(f'no {"story (script + image folder)" if story else "narration (name.wav + name.srt) or script"} in {folder}'
                 f'{" matching " + only if only else ""} (see input/README.md)')
    for d, name, srt, audio, script, st in found:
        cfg_file = d / 'job.json' if d != Path(folder) else Path(folder) / f'{name}.json'
        cfg = merge(DEFAULTS, read(cfg_file) if cfg_file.exists() else {})
        cfg['mode'] = 'narration' if srt else 'tts'
        if st:
            cfg['genre'] = 'story'
            cfg['title'] = cfg.get('title') or story_title(name)
            cfg['story'] = merge({'images': str(st['images']), 'srt': str(st['srt']) if st['srt'] else None,
                                  'prompts': str(st['prompts']) if st['prompts'] else None, 'grade': 'archival'}, cfg.get('story') or {})
            print(f'{name}: story, {st["count"]} images' + (f', image timing from {st["srt"].name}' if st['srt'] else ', no image SRT (images spread evenly)'))
        job = slug(cfg.get('id') or name)[:60]
        p = PROJECTS / job
        if st:
            cfg_file = Path(folder) / f'{name}.json' if (Path(folder) / f'{name}.json').exists() else st['images'] / 'job.json'
            if cfg_file.exists():
                cfg = merge(cfg, read(cfg_file))
        if srt:  # originals stay where they are; size+mtime identify the audio (40-min WAVs are large)
            st_a = audio.stat()
            h = digest(srt.read_text(encoding='utf-8-sig'), str(audio), st_a.st_size, int(st_a.st_mtime))
        else:
            h = digest(script.read_text(encoding='utf-8-sig'))
        state = read(p / 'state.json') if (p / 'state.json').exists() else {'stages': {}}
        if state.get('input_digest') == h:
            print(f'{job}: unchanged, resuming'); continue
        for sub in ('voice/clips', 'voice/replace', 'media', 'maps', 'music', 'sfx', 'qa', 'render'):
            (p / sub).mkdir(parents=True, exist_ok=True)
        if srt:
            shutil.copy2(srt, p / 'narration.srt')
            info = probe(audio)
            a = next((s for s in info.get('streams', []) if s.get('codec_type') == 'audio'), {})
            cfg['source'] = {'audio': str(audio), 'srt': str(srt), 'duration': float(info['format']['duration']),
                             'sample_rate': int(a.get('sample_rate', 0) or 0), 'channels': a.get('channels')}
            if cfg['source']['sample_rate'] and cfg['source']['sample_rate'] < 44100:
                print(f'WARNING {job}: audio is {cfg["source"]["sample_rate"]} Hz; export 44.1/48 kHz from AI84 if possible')
        else:
            text = script.read_text(encoding='utf-8-sig')
            (p / 'script.txt').write_text(text, encoding='utf-8')
            cfg['language'] = cfg.get('language') or detect_language(text)
            cfg['voice']['language_code'] = cfg['voice'].get('language_code') or cfg['language']
            # German and Japanese (films AND stories) use AI84 eleven_v4 (Robert Ranger / Koichi Yashiro): MiniMax LS_ĐỨC read a
            # third of the years as 'eintausendneunhundert...' (Stalingrad, user 2026-11-16 "v4 cả đi + cho cả nhật")
            if cfg['voice'].get('provider', 'ai84') == 'ai84' and not cfg['voice'].get('voice_id') and cfg['language'] in VBEE_VOICES:
                cfg['voice']['voice_id'], cfg['voice']['voice_name'] = VBEE_VOICES[cfg['language']]
                cfg['voice'].update(provider='vbee', model='vbee', chunked=True, chunk_chars=0, audio_tags=False)
            mm_ok = cfg['language'] in MINIMAX_VOICES and (cfg['language'] not in V4_LANGS or (cfg.get('genre') == 'story' and cfg['language'] in STORY_MINIMAX))
            if cfg['voice'].get('provider', 'ai84') == 'ai84' and not cfg['voice'].get('voice_id') and mm_ok:
                cfg['voice'].update(provider='minimax', voice_name=MINIMAX_VOICES[cfg['language']], model='speech-2.6-hd',
                                    chunked=True, chunk_chars=9500, audio_tags=False)
            if not cfg['voice'].get('voice_id') and cfg['language'] in VOICES and cfg['voice'].get('provider') != 'minimax':
                cfg['voice']['voice_id'], cfg['voice']['voice_name'] = VOICES[cfg['language']]
                # eleven_v4 read in whole chunks like MiniMax, no emotion tags (faster; user 2026-11-16 "vẫn cụm như minimax")
                cfg['voice'].update(chunked=True, chunk_chars=cfg['voice'].get('chunk_chars') or 9500, audio_tags=False)
            print(f'{job}: language {cfg["language"]}, voice {cfg["voice"].get("voice_name") or cfg["voice"]["voice_id"] or "NOT SET"}')
        write(p / 'brief.json', cfg)
        if state.get('input_digest'):
            print(f'{job}: input changed; rerun {"pace" if srt else "split"} (agent edits are kept for unchanged text)')
            state['stages'] = {}
        state.update(input_digest=h, mode=cfg['mode'], source=str(srt or script))
        write(p / 'state.json', state)
        if not (p / 'LICENSES.md').exists():
            (p / 'LICENSES.md').write_text('# Media licences for this film\n\n| file | source URL | author | licence | '
                                           'attribution line | downloaded |\n|---|---|---|---|---|---|\n', encoding='utf-8')
        print(f'{job}: ingested ({cfg["mode"]}) {srt or script} -> {p}')


# ---------------------------------------------------------------- split
def split(job):
    d = job_dir(job); need_mode(d, 'tts')
    sents, chapters = SENT.parse((d / 'script.txt').read_text(encoding='utf-8'), read(d / 'brief.json').get('language'))
    old = {s['text']: s for s in read(d / 'sentences.json')['sentences']} if (d / 'sentences.json').exists() else {}
    for s in sents:  # keep the agent's reviewed emotion / locked pause for unchanged sentences
        prev = old.get(s['text'])
        if prev and prev.get('source') in ('agent', 'script') and s.get('source') != 'script':
            s['emotion'], s['source'] = prev['emotion'], prev['source']
        for k in ('tag', 'say'):  # the agent's v4 tag / spoken form survive a re-split
            if prev and k in prev:
                s[k] = prev[k]
        if prev and prev.get('locked'):
            s['locked'], s['pause_after'], s['pause_why'] = True, prev['pause_after'], prev.get('pause_why', 'locked')
    SENT.design_pauses(sents)
    write(d / 'sentences.json', {'sentences': sents, 'chapters': chapters})
    mark(d, 'split', count=len(sents))
    from collections import Counter
    print(f'{len(sents)} sentences, {len(chapters)} chapters; emotions {dict(Counter(s["emotion"] for s in sents))}')
    print(f'total designed silence {sum(s["pause_after"] for s in sents):.1f} s')
    for s in sents:
        print(f'{s["id"]} {s["emotion"]:10s} {s["source"]:9s} +{s["pause_after"]:.2f}s  {s["text"][:70]}')
    print('\nReview: set "emotion" (and "source": "agent") per sentence in sentences.json, then rerun split.')


def need_mode(d, mode):
    have = read(d / 'brief.json').get('mode', 'tts')
    if have != mode:
        sys.exit(f'this is a {have} job: use {"pace" if have == "narration" else "split/tts"} instead')


# ---------------------------------------------------------------- pace (narration mode)
def pace(job):
    d = job_dir(job); need_mode(d, 'narration')
    cfg = read(d / 'brief.json')
    cues = PACE.parse_srt((d / 'narration.srt').read_text(encoding='utf-8-sig'))
    if not cues:
        sys.exit('narration.srt has no cues')
    x = load_audio(cfg['source']['audio'])
    dur = len(x) / SR
    if cues[-1]['end'] > dur + 1.0:
        sys.exit(f'SRT ends at {cues[-1]["end"]:.1f} s but audio is {dur:.1f} s: wrong pair?')
    units, stats = PACE.analyse(x, SR, cues)
    if cfg['pacing'].get('cut') == 'sentence':  # whole sentences per unit, e.g. before re-voicing with `voice`
        units = PACE.merge_to_sentences(units)
    old = read(d / 'pacing.json')['units'] if (d / 'pacing.json').exists() else None
    PACE.design(units, old)
    orig = sum(u['orig_gap'] for u in units); new = sum(u['pause_after'] for u in units[:-1])
    speech = sum(u['src_end'] - u['src_start'] for u in units)
    write(d / 'pacing.json', {'stats': {**stats, 'units': len(units), 'source_duration': round(dur, 2),
                                        'speech': round(speech, 2), 'gaps_before': round(orig, 2), 'gaps_after': round(new, 2)},
                              'units': units})
    lines = ['# Pacing units (id · source time · emotion · pause old→new · text)\n',
             'To fix a misread unit: regenerate exactly this text on AI84 and save it as voice/replace/<id>.wav, then assemble.\n']
    for u in units:
        lines.append(f'- **{u["id"]}** {u["src_start"]:.2f}s · {u["emotion"]} · {u["orig_gap"]:.2f}→{u["pause_after"]:.2f}s '
                     f'({u["pause_why"]}) · {u["text"]}')
    (d / 'pacing.md').write_text('\n'.join(lines), encoding='utf-8')
    mark(d, 'pace', units=len(units))
    from collections import Counter
    print(f'{len(cues)} cues -> {len(units)} units; {stats["cuts"]} cuts in silence (threshold {stats["threshold_db"]:.0f} dB), '
          f'{stats["glued_cue_boundaries"]} cue boundaries without silence kept glued')
    print(f'speech {speech:.1f} s; pauses {orig:.1f} s -> {new:.1f} s; film {dur:.1f} s -> '
          f'~{speech + new + cfg["pacing"]["lead_in"] + cfg["pacing"]["tail"]:.1f} s')
    print(f'emotions {dict(Counter(u["emotion"] for u in units))}')
    print('Review pacing.md; edit pacing.json (emotion + "source": "agent", paragraph_end, chapter_after + chapter_title, '
          'pause_after + "locked": true), rerun pace, then assemble.')


# eleven_v4 audio tags per emotion (tags offered by AI84's v4 UI); neutral sentences get none
V4_TAGS = {'hook': '[dramatic]', 'dramatic': '[dramatic]', 'tense': '[dramatic]', 'urgent': '[dramatic]',
           'triumphant': '[dramatic]', 'somber': '[thoughtful]', 'reflective': '[thoughtful]', 'question': '[thoughtful]'}
V4_SPEED = {'urgent': 1.05, 'tense': 1.02, 'somber': 0.93, 'reflective': 0.95, 'dramatic': 0.97, 'hook': 0.98}


def spoken(text):
    """Clean Whisper artefacts so the TTS reads them right: '20. 000' -> '20.000', 'Msta- S' -> 'Msta-S', 152mm -> 152 li."""
    text = re.sub(r'(\d)\.\s+(\d{3})', r'\1.\2', text)
    text = re.sub(r'(\w)-\s+(\w)', r'\1-\2', text)
    return re.sub(r'(\d)\s*mm\b', r'\1 li', text)


_DE1 = ['', 'ein', 'zwei', 'drei', 'vier', 'fünf', 'sechs', 'sieben', 'acht', 'neun']
_DE10 = ['zehn', 'elf', 'zwölf', 'dreizehn', 'vierzehn', 'fünfzehn', 'sechzehn', 'siebzehn', 'achtzehn', 'neunzehn']
_DETENS = ['', '', 'zwanzig', 'dreißig', 'vierzig', 'fünfzig', 'sechzig', 'siebzig', 'achtzig', 'neunzig']


def de_years(text):
    """German years 1100-1999 as words ('1942' -> 'neunzehnhundertzweiundvierzig'). MiniMax's German voice read about a
    third of the digit years as 'eintausendneunhundert...' (Stalingrad film 2026-11-16: 97 sentences re-voiced); ElevenLabs
    v4 never did. Only the spoken text changes; subtitles keep the digits."""
    def two(n):
        if n < 10:
            return 'eins' if n == 1 else _DE1[n]
        if n < 20:
            return _DE10[n - 10]
        t, o = divmod(n, 10)
        return (_DE1[o] + 'und' if o else '') + _DETENS[t]

    def year(m):
        hi, lo = divmod(int(m.group(0)), 100)
        return two(hi) + 'hundert' + (two(lo) if lo else '')
    out = re.sub(r'(?<![\d.,])1[1-9]\d\d(?![\d.,]\d)', year, text)
    return out[:1].upper() + out[1:] if out[:1] != text[:1] else out


def minimax_text(s, voice):
    """What the MiniMax cloned voice is sent for one sentence (`say` wins; German years spelled out)."""
    sp = (s.get('say') or spoken(s['text'])).strip()
    return de_years(sp) if not s.get('say') and (voice.get('language_code') or '')[:2] == 'de' else sp


def voice_gen(job, do_run=False, only=None):
    """Re-voice every pacing unit (whole sentences: set pacing.cut = "sentence") through AI84 with v4 emotion tags.
    Files go to voice/replace/U###.mp3 and are spliced by `assemble` at the original cut points."""
    import ai84
    d = job_dir(job); need_mode(d, 'narration')
    cfg = read(d / 'brief.json'); v = cfg['voice']; units = read(d / 'pacing.json')['units']
    want = set(only.split(',')) if only else None
    rep = d / 'voice' / 'replace'; rep.mkdir(parents=True, exist_ok=True)
    todo = []
    for u in units:
        if want and u['id'] not in want:
            continue
        tag = u.get('tag', V4_TAGS.get(u['emotion'], ''))
        text = f"{tag} {u.get('say') or spoken(u['text'])}".strip()
        settings = {'stability': 0.5, 'similarity_boost': 0.8, 'style': 0.35, 'speed': V4_SPEED.get(u['emotion'], 1.0),
                    'use_speaker_boost': True}
        key = digest(text, v['voice_id'], v['model'], settings)
        meta = rep / f'{u["id"]}.json'
        if (rep / f'{u["id"]}.mp3').exists() and meta.exists() and read(meta).get('key') == key:
            continue
        todo.append((u, text, settings, key))
    print(f'{len(todo)} units to voice with {v["model"]} / {v["voice_id"]}, {sum(len(t) for _, t, _, _ in todo)} chars')
    for u, text, *_ in todo:
        print(f'  {u["id"]} {text[:90]}')
    if not do_run:
        print('dry run: add --run'); return
    total = 0
    for u, text, settings, key in todo:
        for stale in rep.glob(f'{u["id"]}.*'):
            stale.unlink()
        out, cost = ai84.tts(text, v['voice_id'], v['model'], settings, v.get('language_code'), rep / f'{u["id"]}.mp3')
        write(rep / f'{u["id"]}.json', {'key': key, 'text': text, 'credit_cost': cost, 'provider': 'ai84'})
        total += cost or 0
        print(f'  {u["id"]} ok ({cost} AI84 credits)')
    print(f'done, {total} AI84 credits')


def assemble_narration(d, cfg):
    data = read(d / 'pacing.json'); units = data['units']
    cues = PACE.parse_srt((d / 'narration.srt').read_text(encoding='utf-8-sig'))
    x = load_audio(cfg['source']['audio'])
    beats = []
    if cfg['pacing'].get('beat_snap') and (d / 'timeline.json').exists():
        for c in next((t['clips'] for t in read(d / 'timeline.json')['tracks'] if t['id'] == 'music'), []):
            m = load_audio((d / c['src']).resolve(), 22050)
            beats += [c['start'] + b - c.get('in', 0.0) for b in PACE.beat_grid(m, 22050)
                      if c.get('in', 0.0) <= b <= c.get('in', 0.0) + c['end'] - c['start']]
        print(f'beat snap: {len(beats)} music beats (~{60 / max(1e-6, (beats[-1] - beats[0]) / max(1, len(beats) - 1)):.0f} BPM)' if len(beats) > 1 else 'beat snap: no music')
    voice, placed = PACE.rebuild(x, SR, units, cfg['pacing']['lead_in'], cfg['pacing']['tail'], load_audio, d / 'voice' / 'replace', beats)
    del x
    duration = round(len(voice) / SR, 3)
    save_wav(d / 'voice' / 'voice.wav', voice)
    del voice
    thr = max(-40.0, data['stats']['threshold_db'])  # edges measured before the 5 ms splice fades
    edge_bad = [f'{u["id"]} {u["edge_db"]} dB' for u in placed if u['edge_db'] > thr]
    timing = {u['id']: {'start': u['start'], 'end': u['end'], 'src': 'voice/voice.wav', 'in': u['start'], 'words': []}
              for u in placed}
    out_srt, words_out = [], []
    for c in cues:
        s, t = PACE.remap(c['start'], placed), PACE.remap(c['end'], placed)
        cw = []
        for w in PACE.cue_words(c):
            cw.append({'w': w['w'], 'start': round(PACE.remap(w['src_start'], placed), 3), 'end': round(PACE.remap(w['src_end'], placed), 3)})
            owner = next((u for u in reversed(placed) if u['src_start'] <= w['src_start']), placed[0])
            timing[owner['id']]['words'].append(cw[-1])
        timing[f'C{c["i"]:04d}'] = {'start': round(s, 3), 'end': round(t, 3), 'words': cw}
        out_srt.append(f'{c["i"]}\n{srt_time(s)} --> {srt_time(t)}\n{c["text"]}\n')
    (d / 'voice' / 'voice.srt').write_text('\n'.join(out_srt), encoding='utf-8')
    write(d / 'voice' / 'words.json', [{'sentence': k, 'i': i, **w} for k, v in timing.items() if k.startswith('U')
                                       for i, w in enumerate(v['words'])])
    write(d / 'voice' / 'timing.json', {'mock': False, 'words_approx': True, 'duration': duration, 'sentences': timing})
    chapters = [{'title': u.get('chapter_title') or 'Chapter', 'sentence': placed[k + 1]['id']}
                for k, u in enumerate(placed[:-1]) if u.get('chapter_after')]
    old = read(d / 'timeline.json') if (d / 'timeline.json').exists() else None
    tl, (moved, orphan, loose) = TL.build(d.name, cfg, units, chapters, timing, duration, old)
    tl['mock_voice'] = False
    write(d / 'timeline.json', tl)
    reps = [u['id'] for u in placed if u['replaced']]
    mark(d, 'assemble', duration=duration, replaced=reps)
    print(f'voice.wav {duration:.1f} s (source {cfg["source"]["duration"]:.1f} s), {len(placed)} units'
          + (f', replaced {reps}' if reps else ''))
    print(f'voice.srt: {len(cues)} cues retimed; words.json: onsets estimated from characters (approx.)')
    print(f'timeline.json: {"updated" if old else "created"}; {moved} anchored clips moved, {loose} unanchored left in place')
    if orphan:
        print(f'WARNING anchors to missing units/cues: {orphan}')
    if edge_bad:
        print(f'EDGE CHECK FAILED above {thr:.0f} dB: {edge_bad[:20]}'); sys.exit(1)
    print(f'edge check ok: every spliced edge below {thr:.0f} dB')


# ---------------------------------------------------------------- tts
def v4_request(s, voice):
    """Spoken text with the emotion tag, and voice settings, for eleven_v4 via AI84 (per-sentence `tag`/`say` override).
    MiniMax (cloned voices): plain text, one speed for the whole job, no per-sentence stretch: the voice's own reading is kept."""
    if voice.get('provider') == 'minimax':
        return minimax_text(s, voice), {'speed': float(voice.get('speed', 1.0))}
    if voice.get('provider') == 'vbee':  # plain text, the voice's own reading, one speed
        return (s.get('say') or spoken(s['text'])).strip(), {'speed': float(voice.get('speed', 1.0))}
    if voice.get('audio_tags') is False:  # v4 in whole chunks like MiniMax (user 2026-11-16): no emotion tag, one speed, no stretch
        return (s.get('say') or spoken(s['text'])).strip(), {'stability': 0.5, 'similarity_boost': 0.8, 'style': 0.35,
                                                             'speed': float(voice.get('speed', 1.0)), 'use_speaker_boost': True}
    tag = s.get('tag', V4_TAGS.get(s['emotion'], ''))
    settings = {'stability': 0.5, 'similarity_boost': 0.8, 'style': 0.35, 'speed': V4_SPEED.get(s['emotion'], 1.0),
                'use_speaker_boost': True, **voice.get('settings', {}).get(s['emotion'], {})}
    return f"{tag} {s.get('say') or spoken(s['text'])}".strip(), settings


def clip_key(s, voice):
    if voice.get('provider') in ('ai84', 'minimax', 'vbee'):
        text, settings = v4_request(s, voice)
        return digest(text, voice['voice_id'], voice['model'], voice.get('language_code'), settings)
    from elevenlabs import SETTINGS, tts_text
    settings = {**SETTINGS[s['emotion']], **voice.get('settings', {}).get(s['emotion'], {})}
    return digest(tts_text(s, voice), voice['voice_id'], voice['model'], voice.get('language_code'), settings)


def clip_paths(d, s, voice, mock=False, cut=None):
    """cut: a clip cut from a chunked AI84 job (opt-in voice.chunked): 'c-' key, WAV."""
    cut = (voice.get('provider') in ('minimax', 'vbee') or voice.get('provider') == 'ai84' and voice.get('chunked', False)) if cut is None else cut
    key = ('mock-' if mock else 'c-' if cut else '') + clip_key(s, voice)
    base = d / 'voice' / 'clips' / f'{s["id"]}-{key}'
    return base.with_suffix('.wav' if mock or cut else '.mp3'), base.with_suffix('.json')


def current_clip(d, s, voice):
    """Real clip (chunk-cut or per-sentence) if present, else a mock clip; (audio, meta) paths or None."""
    for mock, cut in ((False, True), (False, False), (True, False)):
        a, m = clip_paths(d, s, voice, mock, cut)
        if a.exists() and m.exists():
            return a, m
    return None


def mock_clip(s, path, meta):
    """Speech-shaped noise with silence around it, sized like real speech (~14 chars/s)."""
    rng = np.random.default_rng(abs(hash(s['text'])) % 2**32)
    speech = 0.3 + len(s['text']) / 14.0
    n, pad = int(speech * SR), int(0.2 * SR)
    t = np.arange(n) / SR
    env = (0.55 + 0.45 * np.sin(2 * np.pi * 4.3 * t) ** 2) * np.minimum(1, np.minimum(t, speech - t) / 0.03)
    x = np.convolve(rng.standard_normal(n), np.ones(24) / 24, 'same') * env * 0.6
    save_wav(path, np.concatenate([np.zeros(pad), x, np.zeros(pad)]))
    chars = list(s['text']); step = speech / max(1, len(chars))
    write(meta, {'text': s['text'], 'emotion': s['emotion'], 'mock': True, 'alignment': {
        'characters': chars, 'character_start_times_seconds': [0.2 + i * step for i in range(len(chars))],
        'character_end_times_seconds': [0.2 + (i + 1) * step for i in range(len(chars))]}})


def tts(job, do_run=False, mock=False, only=None):
    from elevenlabs import credits, subscription, tts as call, ApiError
    d = job_dir(job); need_mode(d, 'tts')
    if 'split' not in read(d / 'state.json').get('stages', {}):
        sys.exit('run split first')
    cfg, data = read(d / 'brief.json'), read(d / 'sentences.json')
    voice, sents = cfg['voice'], data['sentences']
    want = set(only.split(',')) if only else None
    cur = {s['id']: current_clip(d, s, voice) for s in sents}  # missing, or only a mock where a real clip is wanted
    todo = [s for s in sents if (not want or s['id'] in want) and (not cur[s['id']] or (not mock and read(cur[s['id']][1]).get('mock')))]
    if want and not mock:
        # --only is a redo: voice those sentences again even though a clip exists (it said "0 sentences" on film 183), each as
        # its own AI84 job; the old clip moves to voice/clips/old/ so the new one is the current clip
        todo = [s for s in sents if s['id'] in want]
        missing = want - {s['id'] for s in sents}
        if missing:
            sys.exit(f'--only: no such sentence: {", ".join(sorted(missing))}')
        if do_run:
            for s in todo:
                for f in (cur[s['id']] or ()):
                    (f.parent / 'old').mkdir(exist_ok=True); f.replace(f.parent / 'old' / f.name)
    if mock:
        for s in todo:
            mock_clip(s, *clip_paths(d, s, voice, True))
        print(f'{len(todo)} mock clips written (not deliverable; real TTS replaces them)')
        return
    if voice.get('provider') == 'minimax':  # always whole chunks (max 10,000 chars per MiniMax job)
        return tts_ai84_chunked(d, cfg, voice, data, todo, do_run)
    if voice.get('provider') == 'vbee':  # whole chunks; --only (voicecheck redo) sends each sentence alone
        return tts_vbee_single(d, cfg, voice, sents, todo, do_run) if want else tts_ai84_chunked(d, cfg, voice, data, todo, do_run)
    if voice.get('provider') == 'ai84':
        if voice.get('chunked', False) and not want:
            return tts_ai84_chunked(d, cfg, voice, data, todo, do_run)
        return tts_ai84(d, cfg, voice, sents, todo, do_run)
    cost = sum(credits(s['text'], voice['model']) for s in todo)
    print(f'{len(todo)}/{len(sents)} sentences to generate, {sum(len(s["text"]) for s in todo)} chars, '
          f'~{cost} credits with {voice["model"]}')
    sub = subscription()
    if sub and 'limit' in sub and sub['limit']:
        print(f'plan {sub["tier"]}: {sub["limit"] - sub["used"]} of {sub["limit"]} credits left this period')
        if sub['limit'] - sub['used'] < cost:
            print('NOT ENOUGH CREDITS for the whole job')
    if not do_run:
        print('dry run: add --run to spend credits (ask the user first)')
        return
    if not voice.get('voice_id'):
        sys.exit('brief.json voice.voice_id is empty: pick a voice in ElevenLabs Voice Library and set it')
    idx = {s['id']: i for i, s in enumerate(sents)}
    for s in todo:
        i = idx[s['id']]
        prev = sents[i - 1]['text'] if i else None
        nxt = sents[i + 1]['text'] if i + 1 < len(sents) else None
        audio, meta = clip_paths(d, s, voice)
        try:
            mp3, align = call(s, prev, nxt, voice)
        except ApiError as e:
            sys.exit(f'{s["id"]}: {e}')
        audio.write_bytes(mp3)
        write(meta, {'text': s['text'], 'emotion': s['emotion'], 'model': voice['model'], 'voice_id': voice['voice_id'],
                     'credits': credits(s['text'], voice['model']), 'alignment': align})
        print(f'{s["id"]} ok {len(mp3) // 1024} KB')
    mark(d, 'tts', model=voice['model'])


def tts_ai84(d, cfg, voice, sents, todo, do_run):
    """Default voice path (quality first): one AI84 eleven_v4 job per sentence, with its own emotion tag, speed and
    settings (about 1 AI84 credit/char). When every clip is in, Whisper (OmniVoice logic) loads (a few seconds: it does not
    sit in VRAM through hours of voicing), gives each clip real character timings for the SRT, and exits to free VRAM.
    AI84's own transcript is never used."""
    import ai84
    reqs = [(s, *v4_request(s, voice)) for s in todo]
    print(f'{len(todo)} sentences to voice via AI84 {voice["model"]} / {voice.get("voice_name") or voice["voice_id"]}, '
          f'{sum(len(t) for _, t, _ in reqs)} chars (~same in AI84 credits)')
    for s, text, _ in reqs[:12]:
        print(f'  {s["id"]} {text[:90]}')
    if not do_run:
        print('dry run: add --run'); return
    if not voice.get('voice_id'):
        sys.exit('brief.json voice.voice_id is empty (no default voice for this language): set one')
    import whisper_align as WA
    lang = (voice.get('language_code') or cfg.get('language') or 'auto')[:2]

    def one(req):
        s, text, settings = req
        audio, meta = clip_paths(d, s, voice)
        audio.parent.mkdir(parents=True, exist_ok=True)
        _, cost = ai84.tts(text, voice['voice_id'], voice['model'], settings, voice.get('language_code'), audio)
        rec = {'text': s['text'], 'spoken': text, 'emotion': s['emotion'], 'provider': 'ai84', 'model': voice['model'],
               'voice_id': voice['voice_id'], 'credit_cost': cost, 'alignment': None}
        write(meta, rec)
        return s, cost

    def align(s):
        """Real character timings of a finished clip (Whisper, OmniVoice logic); a warning if little of it was heard."""
        audio, meta = clip_paths(d, s, voice); rec = read(meta)
        words = worker.transcribe(audio, lang, audio.with_suffix('.whisper.json'))
        cjk = lang in ('zh', 'ja', 'ko', 'th')  # Whisper writes kanji, so a kana `say` is compared by its script text
        sp = s['text'] if cjk else s.get('say') or spoken(s['text'])
        ratio = difflib.SequenceMatcher(None, sp.lower(), ('' if cjk else ' ').join(w['word'] for w in words).lower(), autojunk=False).ratio()
        ct = WA.char_times(s['text'], words, cjk) if words else None
        if ct:
            rec['alignment'] = {'characters': list(s['text']), 'character_start_times_seconds': [round(v, 3) for v in ct],
                                'character_end_times_seconds': [round(v, 3) for v in ct[1:] + [ct[-1] + 0.08]], 'source': 'whisper'}
        rec['heard_ratio'] = round(ratio, 3); write(meta, rec)
        return f'{s["id"]} ({ratio:.0%} heard): {s["text"][:80]}' if ratio < (0.6 if len(sp) >= 15 else 0.34) else None

    # a few jobs in flight at once (AI84 allows 60 POST/min); each sentence is cached, so a rerun resumes
    from concurrent.futures import ThreadPoolExecutor, as_completed
    total, failed, weak = 0, [], []
    with ThreadPoolExecutor(max_workers=int(voice.get('workers', 4))) as pool:
        futs = {pool.submit(one, r): r[0]['id'] for r in reqs}
        for k, f in enumerate(as_completed(futs), 1):
            try:
                s, cost = f.result()
            except RuntimeError as e:
                failed.append(futs[f]); print(f'  {futs[f]} FAILED: {e}', flush=True); continue
            total += cost or 0
            print(f'  [{k}/{len(reqs)}] {s["id"]} ok ({cost} AI84 credits)', flush=True)
    # every clip without Whisper timings (this run's, and older runs') is timed now, then the model is released
    untimed = [s for s in sents if clip_paths(d, s, voice)[1].exists()
               and not read(clip_paths(d, s, voice)[1]).get('alignment') and not read(clip_paths(d, s, voice)[1]).get('mock')]
    if untimed:
        print(f'Whisper timing for {len(untimed)} clips', flush=True)
        worker = WA.WhisperWorker(voice, log=lambda m: print('  ' + m, flush=True))
        try:
            for s in untimed:
                w = align(s); weak += [w] if w else []
        finally:
            worker.close()
    print(f'done, {total} AI84 credits' + (f'; {len(failed)} failed, rerun to retry: {",".join(failed)}' if failed else ''))
    if weak:
        print(f'{len(weak)} poorly heard sentences (check by ear, fix the text or redo with --only):'); [print('  ' + w) for w in weak]
    if failed:
        return
    mark(d, 'tts', model=voice['model'], provider='ai84', weak=len(weak))


def voice_chunks(voice, data):
    """Consecutive sentences grouped for one AI84 job each: one chunk per chapter (AI84 is fastest with long texts), split
    further only if voice.chunk_chars (default 0 = no limit) would be exceeded. Each sentence keeps its own emotion tag
    inside the chunk text."""
    starts = {c['sentence'] for c in data.get('chapters', []) if c.get('sentence')}
    import vbee
    limit = int(voice.get('chunk_chars') or {'minimax': 9500, 'vbee': vbee.MAX_CHARS}.get(voice.get('provider'), 0)); chunks, cur, n = [], [], 0
    for s in data['sentences']:
        tagged = v4_request(s, voice)[0]
        if cur and (s['id'] in starts or (limit and n + len(tagged) + 1 > limit)):
            chunks.append(cur); cur, n = [], 0
        cur.append(s); n += len(tagged) + 1
    if cur:
        chunks.append(cur)
    return chunks


def chunk_request(sents, voice):
    """(tagged text for AI84, spoken text without tags, [(start, end) char span of each sentence in it], settings).
    A new paragraph starts a new line (a longer natural pause to cut in)."""
    tagged, plain, spans = '', '', []
    for k, s in enumerate(sents):
        sep = '' if k == 0 else ('\n' if s.get('paragraph') != sents[k - 1].get('paragraph') else ' ')
        tg = v4_request(s, voice)[0]
        sp = minimax_text(s, voice) if voice.get('provider') == 'minimax' else s.get('say') or spoken(s['text'])
        tagged += sep + tg; plain += sep; spans.append((len(plain), len(plain) + len(sp))); plain += sp
    if voice.get('provider') in ('minimax', 'vbee'):
        return tagged, plain, spans, {'speed': float(voice.get('speed', 1.0))}
    # one job has one speed: it is read at 1.0 and each cut clip gets its own emotion speed afterwards (stretch_speech)
    settings = {'stability': 0.5, 'similarity_boost': 0.8, 'style': 0.35, 'speed': 1.0, 'use_speaker_boost': True}
    return tagged, plain, spans, settings


def stretch_speech(x, speed):
    """Per-sentence emotion speed on a clip cut from a chunk read at 1.0: Rubber Band time-stretch (pitch and formants
    kept), the same 0.93-1.05 range eleven_v4's own speed setting gave each sentence when it was sent alone."""
    if abs(speed - 1.0) < 0.005 or not len(x):
        return x
    raw = run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af',
               f'rubberband=tempo={speed}:formant=preserved:pitchq=quality:window=standard:transients=mixed',
               '-f', 'f32le', '-'], input=np.ascontiguousarray(x, np.float32).tobytes()).stdout
    return np.frombuffer(raw, np.float32).copy()


def tts_ai84_chunked(d, cfg, voice, data, todo, do_run):
    """Fast voice path: one AI84 eleven_v4 job per chunk (one per chapter, emotion tag inline per sentence, read at speed 1.0),
    Whisper (OmniVoice logic) aligns the script to the audio, then the chunk is cut back into one clip per sentence at
    the quietest point between sentences, with real character timings; each clip then gets its own emotion speed. The Whisper model starts loading before the
    first AI84 job is sent and is released (process exit) when the last chunk is cut. AI84's own transcript is never
    used. Per-sentence mode: brief voice.chunked = false."""
    import ai84, vbee, whisper_align as WA
    vb = voice.get('provider') == 'vbee'
    who = 'Vbee' if vb else 'AI84'
    want = {s['id'] for s in todo}
    chunks = [c for c in voice_chunks(voice, data) if any(s['id'] in want for s in c)]
    reqs = []
    for i, cs in enumerate(chunks, 1):
        tagged, plain, spans, settings = chunk_request(cs, voice)
        # cloned MiniMax voices: key on the name, not the id looked up on the first --run (else a rerun re-buys every chunk)
        vkey = voice.get('voice_name') if voice.get('provider') == 'minimax' else voice['voice_id']
        key = digest(tagged, vkey, voice['model'], voice.get('language_code'), settings)
        reqs.append({'n': i, 'sents': cs, 'tagged': tagged, 'plain': plain, 'spans': spans, 'settings': settings,
                     'audio': d / 'voice' / 'chunks' / f'{cs[0]["id"]}-{key}.{"wav" if vb else "mp3"}'})
    chars = sum(len(r['tagged']) for r in reqs)
    print(f'{len(todo)} sentences in {len(reqs)} {who} jobs (one per chapter'
          f'{", max " + str(voice["chunk_chars"]) + " chars" if voice.get("chunk_chars") else ""}) via {voice["model"]} / {voice.get("voice_name") or voice["voice_id"]}: '
          f'{chars} chars (~same in {who} {"characters" if vb else "credits"})')
    for r in reqs[:3]:
        print(f'  {r["sents"][0]["id"]}..{r["sents"][-1]["id"]} ({len(r["tagged"])} chars): {r["tagged"][:110]}...')
    if not do_run:
        if vb:
            print('Vbee credentials: ' + ('found' if vbee.configured() else 'NOT FOUND (set user env VBEE_APP_ID / VBEE_ACCESS_TOKEN)'))
            print(f'dry run: add --run (Whisper medium loads first, then the Vbee jobs go out)'); return
        left = ai84.credits()
        if left is not None:
            print(f'AI84 balance: {left:,} credits ' + ('(enough: run it)' if left >= sum(len(r["tagged"]) for r in reqs) else '(NOT enough for this film: tell the user to top up AI84)'))
        print('dry run: add --run (Whisper medium loads first, then the AI84 jobs go out)'); return
    mm = voice.get('provider') == 'minimax'
    if mm and not voice.get('voice_id'):  # cloned voice looked up by its AI84 name once, then kept in brief.json
        voice['voice_id'] = ai84.minimax_voice_id(voice['voice_name']); cfg['voice'] = voice; write(d / 'brief.json', cfg)
    if not voice.get('voice_id'):
        sys.exit('brief.json voice.voice_id is empty (no default voice for this language): set one')
    (d / 'voice' / 'chunks').mkdir(parents=True, exist_ok=True)
    worker = WA.WhisperWorker(voice, log=lambda m: print('  ' + m, flush=True))  # loading while AI84 renders
    lang = (voice.get('language_code') or cfg.get('language') or 'auto')[:2]

    def gen(r):
        if not r['audio'].exists():
            if vb:
                _, cost = vbee.tts(r['tagged'], voice['voice_id'], r['settings']['speed'], r['audio'])
            elif mm:
                _, cost = ai84.tts_minimax(r['tagged'], voice['voice_id'], voice['model'], r['settings']['speed'],
                                           MINIMAX_LANG.get(lang), r['audio'])
            else:
                _, cost = ai84.tts(r['tagged'], voice['voice_id'], voice['model'], r['settings'], voice.get('language_code'), r['audio'],
                                   deadline=1800)
            write(r['audio'].with_suffix('.json'), {'tagged': r['tagged'], 'credit_cost': cost, 'sentences': [s['id'] for s in r['sents']]})
            return r, cost
        return r, 0

    from concurrent.futures import ThreadPoolExecutor, as_completed
    total, failed, weak = 0, [], []
    try:
        with ThreadPoolExecutor(max_workers=int(voice.get('workers', 4))) as pool:
            futs = {pool.submit(gen, r): r for r in reqs}
            for f in as_completed(futs):
                r = futs[f]
                try:
                    r, cost = f.result(); total += cost or 0
                    weak += cut_chunk(d, voice, r, worker, lang)
                    print(f'  chunk {r["n"]}/{len(reqs)} {r["sents"][0]["id"]}..{r["sents"][-1]["id"]} ok ({cost} {"Vbee characters" if vb else "credits"}), '
                          f'cut into {len(r["sents"])} clips', flush=True)
                except RuntimeError as e:
                    failed.append(r['sents'][0]['id']); print(f'  chunk {r["n"]} FAILED: {e}', flush=True)
    finally:
        worker.close()
    print(f'done, {total} {who} {"characters" if vb else "credits"}' + (f'; {len(failed)} chunks failed, rerun to retry (finished chunks are cached)' if failed else ''))
    if weak:
        print('CHECK THESE SENTENCES (little of the script was heard: skipped or misread by the voice?):\n  ' + '\n  '.join(weak))
    if not failed:
        mark(d, 'tts', model=voice['model'], provider=voice.get('provider', 'ai84'), chunked=True, weak=len(weak))


def tts_vbee_single(d, cfg, voice, sents, todo, do_run):
    """Redo of chosen sentences (`tts --only`, voicecheck): each sentence is its own Vbee request, then cut exactly like a
    one-sentence chunk (levelled, Whisper timings), so it replaces the clip the chunk gave."""
    import vbee, whisper_align as WA
    reqs = []
    for s in todo:
        sp, settings = v4_request(s, voice)
        key = digest('single', sp, voice['voice_id'], settings)
        reqs.append({'n': len(reqs) + 1, 'sents': [s], 'tagged': sp, 'plain': sp, 'spans': [(0, len(sp))], 'settings': settings,
                     'audio': d / 'voice' / 'chunks' / f'{s["id"]}-1-{key}.wav'})
    print(f'{len(reqs)} sentences, each its own Vbee job via {voice.get("voice_name") or voice["voice_id"]}: '
          f'{sum(len(r["plain"]) for r in reqs)} chars')
    if not do_run:
        print('dry run: add --run'); return
    (d / 'voice' / 'chunks').mkdir(parents=True, exist_ok=True)
    worker = WA.WhisperWorker(voice, log=lambda m: print('  ' + m, flush=True))
    lang = (voice.get('language_code') or cfg.get('language') or 'auto')[:2]
    total, weak = 0, []
    try:
        for r in reqs:
            if not r['audio'].exists():
                _, cost = vbee.tts(r['plain'], voice['voice_id'], r['settings']['speed'], r['audio']); total += cost
            weak += cut_chunk(d, voice, r, worker, lang)
            print(f'  {r["sents"][0]["id"]} ok', flush=True)
    finally:
        worker.close()
    print(f'done, {total} Vbee characters')
    if weak:
        print('CHECK THESE SENTENCES:\n  ' + '\n  '.join(weak))


CHUNK_LUFS = -18.5   # every TTS chunk is levelled to this before it is cut into sentence clips


def level_chunk(x, path):
    """AI84 returns short chunks quieter: on Smolensk (2026-11-17) the 428-char intro and the 919-char outro came back at
    -24.8 LUFS against -18.6 for the 9,500-char chapters, so the film jumped 6 dB louder after the title card. Level each
    chunk to CHUNK_LUFS (integrated, ffmpeg ebur128), with the peak kept under -1 dBFS."""
    import numpy as np
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-af', 'ebur128', '-f', 'null', '-'],
                         capture_output=True, text=True, encoding='utf-8', errors='replace').stderr
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', err)
    if not m:
        return x
    gdb = CHUNK_LUFS - float(m[-1])
    if abs(gdb) <= 0.3:
        return x
    if float(np.max(np.abs(x))) * 10 ** (gdb / 20) <= 0.89:
        y = x * 10 ** (gdb / 20)
    else:  # the full gain would clip: ffmpeg gain + lookahead limiter at -1 dBFS (a plain peak cap left it 3 dB short)
        import tempfile
        tmp = Path(tempfile.mkdtemp()) / 'lev.wav'
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(path), '-af',
                        f'volume={gdb:.2f}dB,alimiter=limit=0.89:attack=5:release=50:level=disabled', '-ar', str(SR), '-ac', '1', str(tmp)], check=True)
        y = load_audio(tmp); shutil.rmtree(tmp.parent, ignore_errors=True)
        y = y[:len(x)] if len(y) >= len(x) else np.pad(y, (0, len(x) - len(y)))
    print(f'  {path.name}: {float(m[-1]):.1f} LUFS, levelled {gdb:+.1f} dB', flush=True)
    return y


def cut_chunk(d, voice, r, worker, lang):
    """Whisper the chunk, align the script, cut one clip per sentence. Returns warnings for poorly heard sentences."""
    import difflib
    import whisper_align as WA
    words = worker.transcribe(r['audio'], lang, r['audio'].with_suffix('.whisper.json'))
    times = WA.char_times(r['plain'], words)
    if times is None:
        raise RuntimeError(f'whisper heard nothing in {r["audio"].name}')
    spans = [(times[a], times[b - 1] + 0.08) for a, b in r['spans']]
    x = level_chunk(load_audio(r['audio']), r['audio']); cuts = [0] + WA.cut_points(x, SR, spans) + [len(x)]
    heard = ' '.join(w['word'] for w in words).lower(); weak = []
    for k, s in enumerate(r['sents']):
        a, b = cuts[k], cuts[k + 1]; t0 = a / SR
        seg_words = [{**w, 'start': w['start'] - t0, 'end': w['end'] - t0} for w in words if t0 - 0.05 <= w['start'] < b / SR]
        ct = WA.char_times(s['text'], seg_words) if seg_words else None
        if ct is None:  # nothing heard in this piece: spread its characters over it
            ct = [i / max(1, len(s['text'])) * (b - a) / SR for i in range(len(s['text']))]
        sp = r['plain'][r['spans'][k][0]:r['spans'][k][1]].lower()
        ratio = difflib.SequenceMatcher(None, sp, ' '.join(w['word'] for w in seg_words).lower(), autojunk=False).ratio()
        if ratio < (0.6 if len(sp) >= 15 else 0.34):  # one-word sentences are judged loosely: Whisper often merges them
            weak.append(f'{s["id"]} ({ratio:.0%} heard): {s["text"][:80]}')
        audio, meta = clip_paths(d, s, voice, cut=True)
        speed = v4_request(s, voice)[1]['speed']
        save_wav(audio, stretch_speech(x[a:b], speed))
        ct = [v / speed for v in ct]
        ends = ct[1:] + [ct[-1] + 0.08]
        write(meta, {'text': s['text'], 'spoken': v4_request(s, voice)[0], 'emotion': s['emotion'], 'provider': voice.get('provider', 'ai84'), 'model': voice['model'],
                     'voice_id': voice['voice_id'], 'chunk': r['audio'].name, 'heard_ratio': round(ratio, 3), 'speed': speed,
                     'alignment': {'characters': list(s['text']), 'character_start_times_seconds': [round(v, 3) for v in ct],
                                   'character_end_times_seconds': [round(v, 3) for v in ends], 'source': 'whisper'}})
    del heard
    return weak


def approx_words(text, dur):
    """Word onsets spread by character count over the trimmed clip (when the provider gives no alignment)."""
    toks = [m for m in re.finditer(r'\S+', text)]
    L = max(1, len(text)); lead, span = 0.04, max(0.1, dur - 0.13)
    return [{'w': m.group(), 'start': round(lead + span * m.start() / L, 3), 'end': round(lead + span * m.end() / L, 3)} for m in toks]


def subtitle_cues(text, start, end, words, maxlen=42):
    """Split a sentence into subtitle cues of <= maxlen chars at word boundaries, timed by its words."""
    cues, cur, t0 = [], [], None
    for w in words:
        if cur and len(' '.join(x['w'] for x in cur + [w])) > maxlen:
            cues.append((t0, w['start'] - 0.02, ' '.join(x['w'] for x in cur))); cur, t0 = [], None
        if t0 is None:
            t0 = w['start']
        cur.append(w)
    if cur:
        cues.append((t0, end, ' '.join(x['w'] for x in cur)))
    return cues or [(start, end, text)]


# ---------------------------------------------------------------- assemble
def trim_bounds(x):
    hop = SR // 100
    frames = len(x) // hop
    if not frames:
        return 0, len(x)
    rms = np.sqrt(np.mean(x[:frames * hop].reshape(frames, hop) ** 2, axis=1))
    loud = np.nonzero(db(rms) > TRIM_DB)[0]
    if not len(loud):
        return 0, len(x)
    a = max(0, loud[0] * hop - int(HEAD_PAD * SR))
    b = min(len(x), (loud[-1] + 1) * hop + int(TAIL_PAD * SR))
    return a, b


def words_from(alignment, shift, limit):
    """Group character timings into words; times relative to the trimmed clip."""
    if not alignment:
        return []
    ch, st, en = alignment['characters'], alignment['character_start_times_seconds'], alignment['character_end_times_seconds']
    words, cur = [], None
    hira = lambda x: 'ぁ' <= x <= 'ゟ'
    for c, a, b in zip(ch, st, en):
        if c.isspace():
            cur = None; continue
        # Japanese has no spaces: a new word after 、。 and where hiragana ends (漆黒の / 闇に / 包まれた); other languages never hit this
        if cur is not None and (cur['w'][-1] in '、。！？」』）' or (hira(cur['w'][-1]) and not hira(c) and c not in '、。！？」』）・')):
            cur = None
        if cur is None:
            cur = {'w': '', 'start': a, 'end': b}; words.append(cur)
        cur['w'] += c; cur['end'] = b
    words = [w for w in words if not (w['w'].startswith('[') and w['w'].endswith(']'))]  # v3 audio tags
    for w in words:
        w['start'] = round(min(limit, max(0.0, w['start'] - shift)), 3)
        w['end'] = round(min(limit, max(0.0, w['end'] - shift)), 3)
    return words


def srt_cues(sents, timing, char_t, lang=None):
    """Subtitle cues. Sentences with Whisper character timings use OmniVoice's splitting (sentence ends, phrase marks,
    42 chars) and cue timing rules; others fall back to word-timed 42-char cues."""
    import whisper_align as WA
    cjk = (lang or '') in ('zh', 'ja', 'ko', 'th')
    spans = []
    for s in sents:
        ts = char_t.get(s['id'])
        if not ts:
            spans += subtitle_cues(s['text'], timing[s['id']]['start'], timing[s['id']]['end'], timing[s['id']]['words']); continue
        pos = 0
        for part in WA.split_subtitles(s['text'], max_chars=26 if cjk else WA.MAX_CHARS, is_cjk=cjk):  # full-width glyphs: 34 chars at most fit the frame
            i = s['text'].find(part, pos)
            if i < 0:
                i = pos
            j = min(len(ts), i + len(part)); pos = j
            spans.append((ts[i], ts[j - 1], part))
    return WA.cue_times(spans, cjk)


def srt_time(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


STORY_NOTICE_LEAD = 10.0   # s of silence before a story's first sentence: black + ambience + the typed notice


def assemble(job):
    d = job_dir(job)
    cfg = read(d / 'brief.json')
    if cfg.get('mode') == 'narration':
        if 'pace' not in read(d / 'state.json').get('stages', {}):
            sys.exit('run pace first')
        return assemble_narration(d, cfg)
    data = read(d / 'sentences.json')
    voice, sents = cfg['voice'], data['sentences']
    missing = [s['id'] for s in sents if not current_clip(d, s, voice)]
    if missing:
        sys.exit(f'no clip for {len(missing)} sentences ({", ".join(missing[:8])}...): run tts')
    beats = []
    if cfg['pacing'].get('beat_snap') and (d / 'timeline.json').exists():
        for c in next((tr['clips'] for tr in read(d / 'timeline.json')['tracks'] if tr['id'] == 'music'), []):
            m = load_audio((d / c['src']).resolve(), 22050)
            beats += [c['start'] + b - c.get('in', 0.0) for b in PACE.beat_grid(m, 22050)]
    if cfg.get('genre') == 'story' and (cfg.get('story') or {}).get('notice', True) is not False:
        # room for the typed "images are illustrations" notice over the black opening (story.py, user rule 2026-11-12)
        voice = dict(voice, lead_in=max(float(voice['lead_in']), STORY_NOTICE_LEAD))
    t, pieces, timing, edge_bad, mocked = float(voice['lead_in']), [], {}, [], False
    char_t = {}  # sentence id -> absolute time of each character (Whisper-aligned clips)
    for k, s in enumerate(sents):
        if k and beats and sents[k - 1]['pause_after'] >= 0.3:
            t = PACE.snap(t, beats)  # sentence starts land on the music's beat
        apath, mpath = current_clip(d, s, voice)
        meta = read(mpath); mocked |= bool(meta.get('mock'))
        x = load_audio(apath)
        a, b = trim_bounds(x)
        y = x[a:b].copy()
        f_in, f_out = int(0.008 * SR), int(0.03 * SR)
        y[:f_in] *= np.linspace(0, 1, f_in)[:len(y[:f_in])]
        y[-f_out:] *= np.linspace(1, 0, f_out)[-len(y[-f_out:]):]
        edge = int(0.005 * SR)
        head, tail = db(np.sqrt(np.mean(y[:edge] ** 2))), db(np.sqrt(np.mean(y[-edge:] ** 2)))
        if max(head, tail) > EDGE_DB:
            edge_bad.append(f'{s["id"]} head {head:.0f} dB tail {tail:.0f} dB')
        dur = len(y) / SR
        clip_out = d / 'voice' / 'trimmed' / f'{s["id"]}.wav'
        save_wav(clip_out, y)
        ws = words_from(meta.get('alignment'), a / SR, dur) or approx_words(s['text'], dur)
        al = meta.get('alignment')
        if al and al.get('character_start_times_seconds') and len(al['characters']) == len(s['text']):
            char_t[s['id']] = [t + min(dur, max(0.0, v - a / SR)) for v in al['character_start_times_seconds']]
        timing[s['id']] = {'start': round(t, 4), 'end': round(t + dur, 4), 'src': str(clip_out.relative_to(d)).replace('\\', '/'),
                           'words': [{**w, 'start': round(t + w['start'], 3), 'end': round(t + w['end'], 3)} for w in ws],
                           'approx_words': not meta.get('alignment')}
        pieces.append((int(round(t * SR)), y))
        t += dur + s['pause_after']
    duration = round(t + float(voice['tail']), 3)
    track = np.zeros(int(duration * SR) + 1, dtype=np.float32)
    for at, y in pieces:
        track[at:at + len(y)] += y
    save_wav(d / 'voice' / 'voice.wav', track)
    write(d / 'voice' / 'timing.json', {'mock': mocked, 'lead_in': voice['lead_in'], 'duration': duration, 'sentences': timing})
    write(d / 'voice' / 'words.json', [{'sentence': k, 'i': i, **w} for k, v in timing.items() for i, w in enumerate(v['words'])])
    cues = srt_cues(sents, timing, char_t, cfg.get('language'))
    srt = [f'{i + 1}\n{srt_time(a)} --> {srt_time(b)}\n{txt}\n' for i, (a, b, txt) in enumerate(cues)]
    (d / 'voice' / 'voice.srt').write_text('\n'.join(srt), encoding='utf-8')  # generated SRT: no external app needed
    old = read(d / 'timeline.json') if (d / 'timeline.json').exists() else None
    tl, (moved, orphan, loose) = TL.build(d.name, cfg, sents, data['chapters'], timing, duration, old)
    tl['mock_voice'] = mocked
    tl['language'] = cfg.get('language') or tl.get('language')
    write(d / 'timeline.json', tl)
    mark(d, 'assemble', duration=duration, mock=mocked)
    print(f'voice.wav {duration:.2f} s, {len(sents)} clips, lead-in {voice["lead_in"]} s'
          + ('  [MOCK VOICE: not deliverable]' if mocked else ''))
    print(f'timeline.json: {"updated" if old else "created"}; {moved} anchored clips moved, {loose} unanchored left in place')
    if orphan:
        print(f'WARNING anchors to missing sentences: {orphan}')
    if edge_bad:
        print('EDGE CHECK FAILED (clip may be cut):\n  ' + '\n  '.join(edge_bad)); sys.exit(1)
    print(f'edge check ok: every clip starts and ends below {EDGE_DB:.0f} dB')


# ---------------------------------------------------------------- status / qa
def status(job):
    d = job_dir(job)
    st = read(d / 'state.json')
    for k, v in st.get('stages', {}).items():
        print(f'{k:10s} {v}')
    if (d / 'timeline.json').exists():
        tl = read(d / 'timeline.json')
        print(f'timeline   {tl["duration"]:.1f} s; ' + ', '.join(f'{t["id"]}={len(t["clips"])}' for t in tl['tracks'])
              + f'; notes open={sum(n.get("status") != "done" for n in tl["review_notes"])}')
        empty = sum(1 for c in tl['tracks'][0]['clips'] if not c.get('src'))
        if empty:
            print(f'           {empty} video slots still without media')


def norm_words(text):
    text = unicodedata.normalize('NFKD', text.lower())
    text = ''.join(c for c in text if not unicodedata.combining(c)).replace('đ', 'd')
    return re.findall(r'[a-z0-9]+|[぀-ヿ一-鿿]', text)  # Japanese compares by character


def qa(job, video, stt=False, do_run=False):
    d = job_dir(job)
    tl = read(d / 'timeline.json') if (d / 'timeline.json').exists() else {'tracks': []}
    report = {'video': str(video)}
    err = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(video), '-vf', 'blackdetect=d=0.4:pix_th=0.10,freezedetect=n=-60dB:d=1.5',
                          '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True, errors='replace').stderr
    black = [(float(a), float(b)) for a, b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', err)]
    freeze_s = [float(x) for x in re.findall(r'freeze_start: ([\d.]+)', err)]
    freeze_e = [float(x) for x in re.findall(r'freeze_end: ([\d.]+)', err)]
    cards = [(c['start'], c['end']) for t in tl['tracks'] if t['id'] == 'overlay' for c in t['clips']
             if c.get('type') in ('title_card', 'quote', 'black', 'stat', 'chapter', 'question')]
    expected = lambda a, b: any(a >= s - 0.2 and (tl.get('duration', a) if b is None else b) <= e + 0.2 for s, e in cards)
    report['black'] = [{'start': a, 'end': b, 'expected': expected(a, b)} for a, b in black]
    report['freeze'] = [{'start': a, 'end': b, 'expected': expected(a, b)} for a, b in zip(freeze_s, freeze_e + [None] * 9)]
    lufs = re.findall(r'I:\s+(-?[\d.]+) LUFS', err); peak = re.findall(r'Peak:\s+(-?[\d.]+) dBFS', err)
    report['lufs'] = float(lufs[-1]) if lufs else None
    report['true_peak'] = float(peak[-1]) if peak else None
    # card sound: a title/chapter card must land on an audible hit (two films shipped with card hits 20-35 dB under
    # the voice, "silent" cards), and every card must have an SFX cue starting inside it (quote cards: the typing)
    sfx = [c['start'] for t in tl['tracks'] if t['id'] == 'sfx' for c in t['clips']]
    report['cards'] = []
    for t in tl['tracks']:
        for c in t['clips'] if t['id'] == 'overlay' else []:
            if c.get('type') not in ('title_card', 'chapter', 'quote'):
                continue
            a = subprocess.run(['ffmpeg', '-hide_banner', '-ss', f'{c["start"]:.3f}', '-t', '1.6', '-i', str(video), '-vn', '-af',
                                'astats=measure_perchannel=none:measure_overall=RMS_level', '-f', 'null', '-'],
                               capture_output=True, text=True, errors='replace').stderr
            rms = re.findall(r'RMS level dB: (-?[\d.]+|-inf)', a)
            rms = float(rms[-1]) if rms and rms[-1] != '-inf' else -99.0
            cue = any(c['start'] - 0.8 <= s <= c['start'] + 1.5 for s in sfx)
            ok = cue and (c['type'] == 'quote' or rms >= -32.0)  # SFX 12 dB quieter since 2026-11-14 (viewers): -20 would flag every card
            report['cards'].append({'type': c['type'], 'start': round(c['start'], 2), 'rms_db': round(rms, 1), 'sfx_cue': cue, 'ok': ok})
    if stt:
        from elevenlabs import stt as transcribe
        cfg = read(d / 'brief.json')
        if not do_run:
            # the estimate a paying dry run must print (AGENTS.md): audio minutes and the live ElevenLabs balance
            from elevenlabs import subscription
            dur = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(video)],
                                 capture_output=True, text=True).stdout.strip()
            mins = float(dur) / 60 if re.fullmatch(r'[\d.]+', dur) else None  # ffprobe says N/A on a broken file
            sub = subscription() or {'error': 'no ElevenLabs key'}
            left = sub['limit'] - sub['used'] if sub.get('limit') is not None and sub.get('used') is not None else None
            bal = f'11labs plan {sub.get("tier")} {left} credits left' if left is not None else f'11labs balance unknown ({sub.get("error", "no data")})'
            print(f'STT dry run: {f"{mins:.1f} min" if mins is not None else "unknown length"} of audio for {cfg["qa"]["stt_model"]} '
                  f'(billed per audio minute), {bal}; spend is pre-authorized: run with --run')
        else:
            # send a small mono mp3 of the film's sound, never the video itself (film 77: a 4 GB mp4 upload timed out)
            aud = d / 'qa' / 'stt-audio.mp3'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vn', '-ac', '1', '-ar', '22050',
                            '-b:a', '48k', str(aud)], check=True)
            res = transcribe(aud, cfg['qa']['stt_model'], cfg['voice'].get('language_code'))
            write(d / 'qa' / 'stt.json', res)
            src = read(d / 'pacing.json')['units'] if cfg.get('mode') == 'narration' else read(d / 'sentences.json')['sentences']
            ref = norm_words(' '.join(s['text'] for s in src))
            hyp = norm_words(' '.join(w['text'] for w in res.get('words', []) if w.get('type') == 'word'))
            sm = difflib.SequenceMatcher(a=ref, b=hyp, autojunk=False)
            report['stt_match'] = round(sm.ratio(), 4)
            report['stt_diffs'] = [{'op': op, 'script': ' '.join(ref[a1:a2]), 'heard': ' '.join(hyp[b1:b2])}
                                   for op, a1, a2, b1, b2 in sm.get_opcodes() if op != 'equal'][:60]
    write(d / 'qa' / 'qa.json', report)
    bad_black = [b for b in report['black'] if not b['expected']]
    bad_freeze = [f for f in report['freeze'] if not f['expected']]
    print(f'loudness {report["lufs"]} LUFS (target -14), true peak {report["true_peak"]} dBFS (max -1)')
    print(f'black {len(black)} ({len(bad_black)} unexpected), freeze {len(freeze_s)} ({len(bad_freeze)} unexpected)')
    bad_cards = [c for c in report['cards'] if not c['ok']]
    print(f'card sound: {len(report["cards"]) - len(bad_cards)}/{len(report["cards"])} cards land on an audible SFX cue'
          + ''.join(f'\n  SILENT {c["type"]} at {c["start"]} s: {c["rms_db"]} dB RMS, cue {c["sfx_cue"]}' for c in bad_cards))
    if 'stt_match' in report:
        print(f'STT word match {report["stt_match"]:.1%}; diffs in qa/qa.json (judge names/spellings, do not hide)')
    print('Automated checks only. Inspect the flagged frames yourself before delivering.')


# ---------------------------------------------------------------- media
def media_search(job, query, tag, n, sources, kind='photo'):
    import media as M
    d = job_dir(job)
    tag = slug(tag or query)[:40]
    found, errors = M.search(query, sources.split(','), max(n * 3, 20), kind)
    ok = [c for c in found if c['allowed'] and c.get('download')]
    print(f'{len(found)} results, {len(ok)} with an allowed licence' + (f'; errors: {errors}' if errors else ''))
    folder = d / 'media' / 'candidates' / tag
    keep, sheet = [], []
    for c in ok:
        if len(keep) >= n:
            break
        try:
            got = M.preview(c, folder)
            c['file'] = str(got.relative_to(d)).replace('\\', '/')
        except RuntimeError as e:  # long rate-limit block: stop instead of hammering the server
            print(f'  stop: {e}'); break
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            print(f'  skip {c["source"]} {c["id"]}: {str(e)[:80]}'); continue
        keep.append(c)
        dur = f' {c["duration"]:.0f}s' if c.get('duration') else ''
        sheet.append((f'#{len(keep)}{dur} {c["source"].split(":")[-1]} | {c["licence"]}', d / c['file']))
    write(folder / 'candidates.json', {'query': query, 'candidates': keep})
    if keep:
        out = M.contact_sheet(sheet, d / 'qa' / f'media-{tag}.jpg')
        print(f'contact sheet: {out}')
    for k, c in enumerate(keep, 1):
        dur = f' {c["duration"]:.1f}s' if c.get('duration') else ''
        print(f'#{k} [{c["source"]}]{dur} {c["licence"]} | {c["title"][:80]}' + (f'  !! {"; ".join(c["flags"])}' if c['flags'] else ''))
    extra = ' --in SECONDS [--dur SECONDS]' if kind == 'video' else ''
    print(f'Look at the sheet, read each file page, then: doc.py media {job} pick SLOT {tag} K --caption "what it shows"{extra}')


def media_strip(job, tag, k, every=3.0):
    """Filmstrip of a video candidate with timestamps, to choose --in by looking instead of guessing."""
    import media as M
    d = job_dir(job)
    c = read(d / 'media' / 'candidates' / tag / 'candidates.json')['candidates'][k - 1]
    src = M.fetch_video(c, d / 'media' / 'candidates' / tag)
    out = d / 'qa' / f'strip-{tag}-{k}.jpg'
    n = max(1, int((c.get('duration') or 60) / every))
    rows = (min(n, 36) + 5) // 6
    run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf',
         f"fps=1/{every},scale=320:-1,drawtext=fontfile='C\\:/Windows/Fonts/arial.ttf':text='%{{pts\\:hms}}':"
         f"x=5:y=5:fontcolor=yellow:fontsize=20,tile=6x{rows}", '-frames:v', '1', out])
    print(f'filmstrip every {every:g} s: {out}  (then pick with --in at the shot you want)')


def media_pick(job, slot, tag, k, caption, t_in=0.0, dur=None, exact=False):
    import media as M
    d = job_dir(job)
    c = read(d / 'media' / 'candidates' / tag / 'candidates.json')['candidates'][k - 1]
    tl = read(d / 'timeline.json')
    clip = next((x for t in tl['tracks'] if t['id'] == 'video' for x in t['clips'] if x['id'] == slot), None)
    if clip is None:
        sys.exit(f'no video clip {slot}')
    if c.get('kind') == 'video':  # cut only the needed range (+0.5 s handles) from the original file
        need = dur or (clip['end'] - clip['start'] + 0.5)
        dst = d / 'media' / f'{slot}-{c["source"].split(":")[0]}-{c["id"]}.mp4'
        src = M.fetch_video(c, d / 'media' / 'candidates' / tag)
        # keep the shot inside one camera take; exact (plan `@IN!`) keeps a hand-checked in-point: clean_in reads a muzzle
        # flash or blast as a camera cut and slid film 95's salvo shots 6-8 s away onto spray and an end title
        t_use, cuts = (t_in, []) if exact else M.clean_in(src, t_in, need)
        if abs(t_use - t_in) > 0.01:
            print(f'{slot}: camera cut inside {t_in:.2f}+{need:.2f} s, moved the in-point to {t_use:.2f} s')
        elif any(t_in + 0.05 < x < t_in + need - 0.05 for x in cuts):
            print(f'{slot}: WARNING no single take of {need:.1f} s near {t_in:.2f} s; the shot contains a cut')
        M.fetch_range(src, t_use, need, dst)
        clip.update(kind='video', source_in=t_use, **{'in': 0.0})
    else:
        dst = M.download(c, d / 'media')  # full 1920 px only now, for the picked file
        clip['kind'] = 'photo'
        if (read(d / 'brief.json').get('genre') == 'story'):  # story: every picture fills the frame like the generated ones
            from PIL import Image, ImageOps, ImageFilter  # (Bundesarchiv on Commons is ~800 px -> print on black; Korsun 2026-11-15)
            im = Image.open(dst).convert('RGB')
            if im.width < 1900:
                (d / 'media' / 'orig').mkdir(exist_ok=True); shutil.copy(dst, d / 'media' / 'orig' / dst.name)
                w, h = im.size; im = im.crop((int(w * .015), int(h * .015), int(w * .985), int(h * .985)))
                im = ImageOps.fit(im, (1920, 1080), Image.LANCZOS, centering=(0.5, 0.5)).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))
                im.save(dst, quality=93)
                print(f'{slot}: upscaled {w}x{h} to 1920x1080 (original in media/orig/); check the crop with render_frame')
    rel = f'media/{dst.name}'
    author = re.sub(r'\s+', ' ', c['author'] or 'unknown author')[:80]
    if c['source'] == 'nara':  # archive name + plain licence; the agency author is usually just "National Archives"
        credit = ('' if author in ('National Archives', 'unknown author') else f'{author} / ') + 'U.S. National Archives (public domain)'
    elif (ba := re.search(r'Bundesarchiv[_ ]((?:B[_ ]\d+[_ ])?Bild[_ -][\w-]+)', urllib.parse.unquote(c['page']))):
        # CC BY-SA 3.0 DE terms of the Bundesarchiv: "Bundesarchiv, Bild <signature> / <photographer> / CC-BY-SA 3.0" on screen
        credit = f'Bundesarchiv, {ba.group(1).replace("_", " ")} / {author} / {c["licence"]}'
    else:
        credit = f'{author} / {c["source"].split(":")[-1].title()} ({c["licence"]})'
    clip.update(src=rel, credit=credit, caption=caption or clip.get('caption'), page=c['page'])
    tl['credits'] = [x for x in tl['credits'] if x.get('file') != rel] + [{'file': rel, 'line': credit, 'page': c['page']}]
    write(d / 'timeline.json', tl)
    import datetime
    row = (f'| {rel} | {c["page"]} | {author} | {c["licence"]} {c.get("licence_url") or ""} | {credit} | '
           f'{datetime.date.today()} | {(caption or c["title"])[:120]} |\n')
    with open(d / 'LICENSES.md', 'a', encoding='utf-8') as f:
        f.write(row)
    print(f'{slot} <- {rel}  [{c["licence"]}]' + (f'  !! {"; ".join(c["flags"])}' if c['flags'] else ''))


# ---------------------------------------------------------------- build
def build(job, what):
    import render as R
    d = job_dir(job)
    tl = read(d / 'timeline.json')
    if tl.get('mock_voice'):
        print('WARNING: mock voice - test render only, not deliverable')
    (d / 'render').mkdir(exist_ok=True)
    pic, aud = d / 'render' / 'picture.mp4', d / 'render' / 'mix.wav'
    if what in ('picture', 'all'):
        missing = [c['id'] for t in tl['tracks'] if t['id'] == 'video' for c in t['clips'] if not c.get('src') and c.get('kind') != 'card']
        if missing:
            print(f'{len(missing)} video slots without media render as red "MISSING MEDIA" slates: {missing[:10]}')
        # the studio's whole-picture path: parallel parts + NVENC (~157 fps on the RTX 4070 Ti SUPER, x264 fallback),
        # and the render state is saved so later studio exports only re-render edited ranges
        import os, time
        studio = str(ROOT / 'studio'); sys.path.insert(0, studio)
        os.environ['PYTHONPATH'] = os.pathsep.join(filter(None, [studio, str(ROOT / 'scripts'), os.environ.get('PYTHONPATH')]))  # pool workers import core
        import core
        proj = core.Project(d.name); t0 = time.time(); new = pic.with_name('picture.new.mp4')
        core.render_range(proj, tl, 0.0, tl['duration'], new, enc='nvenc')
        os.replace(new, pic); core.save_state(proj, tl)
        print(f'picture -> {pic} ({time.time() - t0:.0f} s)')
    if what in ('mix', 'all'):
        beds = R.mix(d, tl, aud); print(f'mix -> {aud} ({beds} bed clips ducked under the voice)')
    if what == 'all':
        out = ROOT / 'output' / d.name / 'video.mp4'
        R.mux(pic, aud, out)
        used = {c['src'] for t in tl['tracks'] for c in t['clips'] if c.get('src') and t['id'] != 'voice'} | {u for t in tl['tracks'] for c in t['clips'] for u in c.get('uses', [])}  # photos drawn inside a JS scene (film 6)
        rows = (d / 'LICENSES.md').read_text(encoding='utf-8').split('\n')
        keep = [r for r in rows if not r.startswith('| media/') or r.split('|')[1].strip() in used]
        (out.parent / 'LICENSES.md').write_text('\n'.join(keep), encoding='utf-8')  # only media actually on screen
        lines = sorted({c['line'] + (f' - {c["page"]}' if c.get('page') else '') for c in tl.get('credits', []) if c['file'] in used})
        (out.parent / 'credits.txt').write_text('Archival media:\n' + '\n'.join(lines) + '\n', encoding='utf-8')
        mark(d, 'build', output=str(out))
        print(f'video -> {out}\nnext: doc.py qa {job} --video "{out}" and inspect frames')


def story_build(job):
    """Story mode: images, cards, music and card SFX into timeline.json (after assemble), via the studio store."""
    import story as STORY
    sys.path.insert(0, str(ROOT / 'studio'))
    import core as C
    d = job_dir(job); brief = read(d / 'brief.json')
    if brief.get('genre') != 'story':
        sys.exit(f'{job} is not a story job (ingest --story)')
    timing = read(d / 'voice' / 'timing.json')['sentences']
    sj = read(d / 'sentences.json')
    proj = C.Project(d.name)
    res, tag = proj.transact(lambda tl: STORY.build(d, tl, brief, timing, sj['sentences'], sj.get('chapters', [])), who='agent', why='story build')
    mark(d, 'story', summary=res)
    print(f'timeline.json saved (etag {tag}). Next: doc.py build {job} --only picture, then doc.py studio {job} (review stop).')


def paper_cmd(job, what):
    """Paper mode (brief.json "genre": "giay"): check the shot list, or build the picture track from it (scripts/paper.py)."""
    import paper as PAPER
    d = job_dir(job)
    if read(d / 'brief.json').get('genre') != 'giay':
        sys.exit(f'{job} is not a paper job (brief.json "genre": "giay")')
    if what == 'check':
        sys.exit(1 if any(f[0] == '!!' for f in PAPER.check(d)) else 0)
    mark(d, 'paper', summary=PAPER.apply(d))


def plan_init(job, force=False):
    """Archival films: copy the edit-plan toolkit (templates/archival: plan.py, gen_sound.py, render_all.sh, scenes/src/_kit.js,
    build.py, maps/write_maps.py, plan file skeletons) into projects/<id>/. Story jobs never use it (they use `doc.py story`)."""
    d = job_dir(job); brief = read(d / 'brief.json')
    if brief.get('genre') == 'story':
        sys.exit(f'{job} is a story job: use `doc.py story {job}` (docs/STORY_MODE.md), not the archival plan toolkit')
    if brief.get('genre') == 'giay':
        sys.exit(f'{job} is a paper job: use `doc.py paper {job} check|apply` (shots.json), not the archival plan toolkit')
    if 'look' not in brief:  # one look per film (assets/looks.json, docs/STYLE.md "Film look"): paper unless the plan picks dark
        brief['look'] = 'paper'; write(d / 'brief.json', brief); print(f'{job}: look paper (set "look": "dark" in brief.json to change)')
    src = ROOT / 'templates' / 'archival'
    done, kept = [], []
    for f in sorted(p for p in src.rglob('*') if p.is_file() and '__pycache__' not in p.parts):
        rel = f.relative_to(src); dst = d / rel
        if dst.exists() and not force:
            kept.append(str(rel)); continue
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, dst); done.append(str(rel))
    print(f'copied {len(done)}: {", ".join(done) or "-"}')
    if kept:
        print(f'kept existing {len(kept)} (--force to overwrite): {", ".join(kept)}')
    print(f'next: write shots.txt / overlays.txt / sound.txt, then PY projects/{d.name}/plan.py check (docs/WORKFLOW.md stage 6)')


def ops(job, file, why):
    """Apply timeline clip ops (the studio's format, docs/STUDIO.md / studio/core.apply_ops) from a JSON file: same store
    as the studio and its MCP server (ETag lock, history, moved clips re-anchored to the nearest word)."""
    sys.path.insert(0, str(ROOT / 'studio'))
    import core as C
    proj = C.Project(job_dir(job).name)
    lst = json.loads(Path(file).read_text(encoding='utf-8'))
    try:
        log, tag = proj.transact(lambda tl: C.apply_ops(tl, lst if isinstance(lst, list) else lst['ops'], proj.anchors()), who='agent', why=why)
    except (C.OpError, C.Conflict) as e:
        sys.exit(f'ops not applied (timeline unchanged): {e}')
    print('\n'.join(log)); print(f'timeline.json saved (etag {tag})')


PLANNED = {
    'maps': 'terrain + satellite map stills/moves with attribution (docs/MEDIA.md#maps)',
}


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')  # Vietnamese text on a cp1252 console
    ap =argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('doctor')
    q = sub.add_parser('ingest'); q.add_argument('--input', default=str(ROOT / 'input'))
    q.add_argument('--story', action='store_true', help='fiction over your own images (docs/STORY_MODE.md)'); q.add_argument('--only')
    q = sub.add_parser('story'); q.add_argument('job')
    q = sub.add_parser('paper'); q.add_argument('job'); q.add_argument('what', choices=('check', 'apply'))
    q = sub.add_parser('plan'); q.add_argument('job'); q.add_argument('--force', action='store_true')
    for c in ('split', 'pace', 'assemble', 'status'):
        sub.add_parser(c).add_argument('job')
    q = sub.add_parser('tts'); q.add_argument('job'); q.add_argument('--run', action='store_true')
    q.add_argument('--mock', action='store_true'); q.add_argument('--only')
    q = sub.add_parser('qa'); q.add_argument('job'); q.add_argument('--video', required=True)
    q.add_argument('--stt', action='store_true'); q.add_argument('--run', action='store_true')
    q = sub.add_parser('media'); q.add_argument('job'); ms = q.add_subparsers(dest='mcmd', required=True)
    s = ms.add_parser('search'); s.add_argument('query'); s.add_argument('--tag'); s.add_argument('--n', type=int, default=8)
    s.add_argument('--sources', default='commons,openverse,dvids,nara'); s.add_argument('--kind', choices=('photo', 'video'), default='photo')
    s = ms.add_parser('pick'); s.add_argument('slot'); s.add_argument('tag'); s.add_argument('k', type=int)
    s.add_argument('--caption'); s.add_argument('--in', dest='t_in', type=float, default=0.0); s.add_argument('--dur', type=float)
    s = ms.add_parser('strip'); s.add_argument('tag'); s.add_argument('k', type=int); s.add_argument('--every', type=float, default=3.0)
    q = sub.add_parser('build'); q.add_argument('job'); q.add_argument('--only', choices=('picture', 'mix', 'all'), default='all')
    q = sub.add_parser('voice'); q.add_argument('job'); q.add_argument('--run', action='store_true'); q.add_argument('--only')
    q = sub.add_parser('ops'); q.add_argument('job'); q.add_argument('file'); q.add_argument('--why', default='doc.py ops')
    q = sub.add_parser('studio'); q.add_argument('job'); q.add_argument('--port', default='5280'); q.add_argument('--no-browser', action='store_true')
    for c in PLANNED:
        sub.add_parser(c).add_argument('job', nargs='?')
    a = ap.parse_args()
    if a.cmd == 'media':
        if a.mcmd == 'search':
            return media_search(a.job, a.query, a.tag, a.n, a.sources, a.kind)
        if a.mcmd == 'strip':
            return media_strip(a.job, a.tag, a.k, a.every)
        return media_pick(a.job, a.slot, a.tag, a.k, a.caption, a.t_in, a.dur)
    if a.cmd == 'build':
        return build(a.job, a.only)
    if a.cmd == 'voice':
        return voice_gen(a.job, a.run, a.only)
    if a.cmd == 'story':
        return story_build(a.job)
    if a.cmd == 'paper':
        return paper_cmd(a.job, a.what)
    if a.cmd == 'plan':
        return plan_init(a.job, a.force)
    if a.cmd == 'ops':
        return ops(a.job, a.file, a.why)
    if a.cmd == 'studio':  # web studio + review notes (docs/STUDIO.md); the agent side is studio/mcp_server.py
        import gate  # the review stop opens only on a checked draft (scripts/gate.py; Studio.bat stays free for the user)
        gate.require(a.job, 'studio')
        return subprocess.call([sys.executable, str(ROOT / 'studio' / 'server.py'), a.job, '--port', a.port] + (['--no-browser'] if a.no_browser else []))
    if a.cmd in PLANNED:
        sys.exit(f'{a.cmd}: not built yet - planned: {PLANNED[a.cmd]}')
    {'doctor': lambda: doctor(), 'ingest': lambda: ingest(a.input, a.story, a.only), 'split': lambda: split(a.job), 'pace': lambda: pace(a.job),
     'assemble': lambda: assemble(a.job), 'status': lambda: status(a.job),
     'tts': lambda: tts(a.job, a.run, a.mock, a.only), 'qa': lambda: qa(a.job, a.video, a.stt, a.run)}[a.cmd]()


if __name__ == '__main__':
    main()
