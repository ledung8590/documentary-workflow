# Voice: supplied narration, re-paced by emotion

**Default (narration mode):** the user supplies `input/<name>.wav` + `<name>.srt` (same base name), made on ai84.pro with MiniMax Speech 2.8 HD (WAV 44.1/48 kHz, voice only, no music), SRT from Whisper. Often 40+ minutes. The voice is **never regenerated** here; we only move silence. ElevenLabs TTS remains an optional fallback (see the end).

## `doc.py pace JOB` → `pacing.json`, `pacing.md`
1. **Cut points, only in silence.** 10 ms RMS; adaptive threshold = noise floor (5th percentile) + 15 dB, clamped to −50…−35 dB. At every SRT cue boundary the longest silent run (≥ 60 ms) within ±0.35 s of the Whisper boundary is searched; at every sentence end *inside* a cue the time is estimated from the character position and searched ±0.6 s for ≥ 120 ms of silence. No silence → the boundary stays glued (never cut inside a word).
2. **Units** = audio between cuts (40 ms head / 90 ms tail of the silence kept with the speech). Each unit records its source range, its original gap, its text and SRT cue numbers.
3. **Design.** Units are grouped into sentences; emotion is judged on the whole sentence (`scripts/sentences.py` heuristic, EN+VI). The sentence's last unit gets the emotion pause below, which lengthens or shortens MiniMax's gap; mid-sentence cuts keep MiniMax's own breath (only a gap over 0.45 s is capped).
4. **Agent review (required).** Read `pacing.md` alongside `STORY.md` and edit `pacing.json` on the sentence's last unit: `emotion` + `"source": "agent"`, `paragraph_end: true` (scene change), `chapter_after: true` + `chapter_title`, or `pause_after` + `"locked": true` for a deliberate hold (before a letter, after a reveal: 2–7 s). Rerun `pace`; edits survive for unchanged text.

| emotion | pause s | use |
|---|---|---|
| urgent | 0.22 | action runs on |
| tense | 0.32 | build-up |
| neutral | 0.45 | exposition |
| calm | 0.55 | |
| hook | 0.70 | cold open |
| triumphant | 0.75 | let it ring |
| reflective | 0.85 | |
| dramatic | 0.95 | punch lines, reveals |
| question | 1.00 | rhetorical question |
| somber | 1.15 | death, loss |

Modifiers: paragraph end +0.5; before a chapter +2.2; trailing `…` +0.3; > 28 words +0.1; sharp temperature change to the next sentence +0.3; clamp 0.15–4.0 s.

Measured on a real 38-minute MiniMax narration (1,072 cues): 712 units, 711 cuts in silence, 360 cue boundaries glued; pauses 103 s → 181 s before agent review, film 37:58 → 39:20. Pace + assemble ran in about 10 s.

## `doc.py assemble JOB`
Rebuilds `voice/voice.wav` (48 kHz) with the new gaps, checks every spliced edge is below −40 dB (or the noise threshold) before the 5 ms splice fades, and writes:
- `voice/voice.srt`: every original cue moved to the new pacing (`remap`: linear inside a unit, proportional inside a gap);
- `voice/words.json`: word onsets estimated from character position inside each cue (approximate; good to about ±0.15 s; SFX anchors may need a frame nudge);
- `timeline.json`: voice clips per unit; every clip anchored to a unit (`{"sentence": "U012"}`) or an SRT cue (`{"cue": 345}`) is retimed.

## Replacing one misread sentence
Find the unit in `pacing.md`, regenerate **exactly that unit's text** on AI84 with the same voice/model/speed, save it as `projects/<id>/voice/replace/U012.wav` (wav/flac/mp3/m4a). `assemble` trims its silence and splices it between the same cut points; the cues inside are scaled to its new length and everything after moves. Delete the file to go back. If the unit is only part of a sentence and the re-read sounds out of context, regenerate the neighbouring units of that sentence too.

## Re-voicing with emotion tags via AI84 (`doc.py voice JOB`)
Used when the supplied voice sounds flat. Setup in `brief.json`:
- `pacing.cut: "sentence"`, so each unit is a whole sentence;
- `pacing.beat_snap: true`;
- `voice.provider: "ai84"`, `voice_id` (e.g. Tung Dang Deep/Warm `3VnrjnYrskPMDsapTr8X`), `model: "eleven_v4"`, `language_code: "vi"`.

Steps:
1. `pace`, then the agent reviews the emotion of every sentence.
2. `voice JOB` (dry run), then `voice JOB --run`. Each sentence is sent with a v4 tag mapped from its emotion (`[dramatic]`, `[thoughtful]`; per-unit `tag` overrides it, `say` replaces the spoken text). Whisper artefacts are cleaned first ("20. 000" → "20.000", "Msta- S" → "Msta-S", "152mm" → "152 li").
3. Files land in `voice/replace/U###.mp3` and are cached by text, voice, model and settings.
4. `assemble` splices them at the original cut points, and each sentence after a pause starts on the nearest music beat (−0.12 to +0.35 s).
5. Run `qa --stt --run`. On the Bakhmut test: 95.7 % word match; every diff was a number written as words; no tag was spoken. Cost: 1,231 AI84 credits for 1,231 characters.

The key comes from env `AI84_API_KEY` or the user's AI84 doc file; it is never printed.

## Optional fallback: ElevenLabs TTS (mode "tts")
`input/<job>/script.txt` without WAV/SRT → `split` (sentences.json) → `tts` (dry run; `--run` costs credits, ask first; `--mock` for offline timing tests, never deliverable) → `assemble`. Script markup: `# chapter`, blank line = paragraph, `{somber}` emotion, `[pause 2.5]`. Delivery per emotion and costs: `scripts/elevenlabs.py`. ElevenLabs is otherwise used only for SFX and temporary music.

## AI84 voice: one job per sentence + Whisper timing (fallback for languages without a cloned voice)
Quality first: every sentence is its own AI84 eleven_v4 job, so it gets its own emotion tag, its own speed (0.93 somber … 1.05 urgent) and any per-emotion settings in `voice.settings`. Up to `voice.workers` (default 4) jobs at once; each clip is cached, so a rerun resumes. Slow: ~10 sentences/min, about 2 h for a 65-min film.
- **Whisper timing:** once every clip is in, the Whisper worker (below) loads (a few seconds; it does not hold VRAM through hours of voicing), gives each clip real character timings (OmniVoice logic) and exits to free VRAM. Clips voiced earlier without timings get them on the next `tts --run`. `voice.srt` then uses OmniVoice's splitting and cue timing. Poorly heard sentences are listed after the run.

## Vietnamese: Vbee.vn in whole chunks (DEFAULT for `vi` since 2026-12-04)
User 2026-12-04: "từ giờ giọng mặc định việt nam sẽ là vbee", voice **Anh Tú Pro (Beta)** `sg_male_anhtu_yt_24k-pre` (`VBEE_VOICES` in doc.py; every genre: films, stories, paper). `ingest` writes `voice.provider: "vbee"`; a job's brief.json voice still wins (set `provider: "ai84"` and a `voice_id` to go back to eleven_v4).
- **Client:** `scripts/vbee.py`, the same API as the user's OmniVoice Playground (`backend/vbee_api.py`): POST `https://api.vbee.vn/v1/tts` (`mode: async`, WAV 24 kHz, `webhookUrl` placeholder), poll `/v1/tts/requests/<id>`, download `audioLink`. **At most 100,000 characters per request**; chunks stop at 95,000 (`vbee.MAX_CHARS`), and also at every chapter, like MiniMax.
- **Credentials** (never printed): user env `VBEE_APP_ID` / `VBEE_ACCESS_TOKEN`, else the OmniVoice files `backend/.env`, `backend/vbee_config.json`, `id VBEE.txt` in `..\OmniVoice_Playground`. `doc.py doctor` says whether they were found.
- **Cutting:** each chunk is levelled and cut into sentence clips by Whisper exactly as below; plain text, no tags, one speed (`voice.speed`, default 1.0), no stretch.
- **Redo:** `tts JOB --only S012 --run` (voicecheck) sends each listed sentence as its own Vbee request and cuts it the same way.
- After `assemble`, `voicecheck.py` scans `voice/voice.wav` in sliding 0.5 s windows. A voiced run of at least 0.12 s above 1.6× the film's median pitch and more than 3 dB above nearby voiced speech raises `voice-pitch`. Redo the reported sentences and assemble before running the checks again. This scan uses no STT credits.
- **Cost:** Vbee bills characters; the dry run prints them (no balance API). Test 2026-12-04: 1,040 characters, one request, 55 s including Whisper.

## MiniMax cloned voices in whole chunks (OPT-IN since 2026-11-16: `voice.provider: minimax` in a job's brief.json)
**Exception since 2026-11-29: US English stories (`/gentruyen`) use MiniMax LS_US by default again** (US viewers disliked the eleven_v4 story voice; `STORY_MINIMAX` in doc.py). Archival films in English stay on eleven_v4.
**Default is again AI84 eleven_v4 for every language, films and stories** (`V4_LANGS` in doc.py, user 2026-11-16), **read in whole chunks like MiniMax**: `voice.chunked: true`, `chunk_chars: 9500`, `audio_tags: false` (no emotion tag, one speed, no per-sentence stretch; the 'Chunked AI84 + Whisper' section below). Tested 2026-11-16 on 6 German sentences with years: every year read as 'neunzehnhundert…'. The text below describes the MiniMax path for jobs that ask for it.
Every job whose language has one of the user's MiniMax cloned voices on AI84 uses it: **TUNG_DUY_V2** (vi), **LS_US** (en), **LS_ĐỨC** (de), **LS_NHAT** (ja), **LS_TBN** (es) (`MINIMAX_VOICES` in doc.py; job.json `voice` overrides). Viewers liked them; the voice reads with its own expression. Archival films switched on 2026-11-14 after viewers disliked the sudden emphasis of per-sentence eleven_v4 jobs with emotion tags. Test 2026-11-14 (de/ja/es, 4 sentences each, one chunk): every chunk cut into 4 clean sentence clips; Japanese S003 was reported 58 % heard (kanji readings), so listen to sentences the run lists.
- **Exception: German and Japanese jobs (films and stories) use AI84 eleven_v4 per sentence, as before**: Robert Ranger (de), Koichi Yashiro (ja) (`V4_LANGS` in doc.py; user 2026-11-16). On the Stalingrad film LS_ĐỨC read about a third of the digit years as "eintausendneunhundertzweiundvierzig"; 97 sentences had to be re-voiced. MiniMax stays for vi, en, es. If MiniMax German is used anyway, `doc.py` spells years out in the spoken text (`de_years`); subtitles keep the digits. STT of the exported film: grep the Scribe words for `tausendneunhundert`.
- **API:** `POST /v1/minimax/text-to-speech/async` (`ai84.tts_minimax`), model `speech-2.6-hd`, `language_boost` set from the language, mp3 44.1 kHz 256 kbps. The cloned voice is found by name (`ai84.minimax_voice_id`, `GET /v1/minimax/voices/cloned`), and its id is stored in brief.json on the first run.
- **Chunks:** at most 10,000 characters per job, so chunks are cut at chapter starts and at `chunk_chars` (default 9,500). There are no emotion tags and one speed per job (`voice.speed`, default 1.0), with no per-sentence stretch.
- **Cutting:** Whisper cuts the chunks into one clip per sentence with real word timings, exactly as in chunked AI84 below, so subtitles and `assemble` work as usual.
- **Cost:** about 1.3 AI84 credits per character (282 characters cost 373 in the 2026-11-02 test).
- **Test (2026-11-02):** a 4-sentence chunk for each voice cut cleanly; every sentence was heard at 99–100 %.

## Chunked AI84 + Whisper (opt-in: `voice.chunked: true`)
Faster but lower quality, kept for when speed matters more: one AI84 job carries one speed and one set of settings, so per-sentence speed is restored afterwards by time-stretching and per-emotion settings cannot be applied. `tts` then sends **chunks**:
- **Chunks:** consecutive sentences, one chunk per chapter (AI84 recommends long texts: faster), split further only past `voice.chunk_chars` (default 0 = no limit). Each sentence keeps its own emotion tag inline (`[dramatic] …`), a new paragraph starts a new line. A job has only one speed, so it is read at 1.0 and each cut clip then gets its own emotion speed (0.93 somber … 1.05 urgent) with a Rubber Band time-stretch that keeps pitch and formants; the clip's word timings are scaled with it. Up to `voice.workers` (default 4) AI84 jobs at once; finished chunks are cached in `voice/chunks/`, so a rerun resumes.
- **Whisper first:** the Whisper worker (`scripts/whisper_worker.py`, faster-whisper, the medium model from TOOL SY, CUDA float16) starts loading **before** the first AI84 job goes out (the model takes ~15 s to load). Each chunk is transcribed as soon as it arrives (~11× real time on the RTX 4070 Ti SUPER). When the last chunk is cut the worker exits, which releases its GPU memory.
- **Same logic as OmniVoice Playground** (`scripts/whisper_align.py`): the script's own text is aligned 100 % to Whisper's words character by character (difflib blocks ≥ 3 chars, interpolation). AI84's transcript is never used.
- **Cut into sentences:** each boundary goes into a real pause of the chunk. Pauses are matched to the predicted boundaries in order by dynamic programming, so one-word sentences heard as one ("Gạo. Muối. Đèn.") still split at their own pauses. Each sentence becomes a clip in `voice/clips/` with real character timings. `assemble` then trims it, adds the emotion pauses, writes `words.json` (real word onsets, no longer approximate) and `voice.srt` with OmniVoice's subtitle splitting and cue timing.
- **Check:** sentences where little of the script was heard (skipped or misread by the voice) are listed after the run. Redo them with `tts JOB --only S123 --run` after fixing the text, or set `voice.chunked: false` (the default) to voice one job per sentence.
- **Settings in `brief.json` → `voice`:** `chunked` (false), `chunk_chars` (0 = no limit), `workers` (4), `whisper_python` (a Python with faster-whisper; auto-detected: this venv, the user's Python 3.13/3.12, OmniVoice's backend venv), `whisper_model` (default: TOOL SY's medium, else `medium`).
- Tested without credits on 30 real sentences glued into one chunk: 29/29 cuts inside the right pause, every clip edge below −40 dB, subtitle splitting identical to OmniVoice on 461/461 texts.

