# Paper mode (`/gengiay`): paper-cut puppet analysis films

Third path beside `/genvideo` (archival, `docs/WORKFLOW.md`) and `/gentruyen` (story, `docs/STORY_MODE.md`). Never mix them.

- **What it makes:** an analysis film (first channel: Vietnamese elderly life, pensions, health, family money, viewers 55+) drawn entirely as a paper-cut puppet theatre: flat paper pieces with grain and soft shadows, no outlines, layered parallax, burned-in subtitles. No archival media, no licences, no "(illustrative)" labels, no fact-check stage.
- **How it stays fast:** a shot is ONE line of data in `projects/<id>/shots.json`, never scene code. Each shot is drawn once as a still (`scripts/paperstills.mjs`, about 0.4 s); the renderer moves its layers; only shots with a `dev` (number card, gauge, calendar, tabs, covered card, tiers, sum, pipes) become short animated clips. Measured 2026-12-04: 65 shots for 5 minutes written in ~7 min by one agent; picture render for 32 minutes ~5 min on the GPU.
- **It is analysis, not story** (user 2026-12-04): show whoever the narration talks about in each passage. There are no fixed protagonists.
- **Sound** (user 2026-12-04, "fx chợ ồn"): no set ambience beds, one quiet room tone at 0:00, a few soft paper sounds on device moments and word tags (`scripts/paper_fx.py`). Do not add beds back unless the user asks.

## Steps

0. **Start gate:** run every command that may ask for permission first, while the user is there (as `docs/WORKFLOW.md` 0).
1. **Ingest:** script in `input/<name>.txt`, then `PY scripts/doc.py ingest --only <name>`, then add `"genre": "giay"` to `projects/<id>/brief.json`. Do not re-ingest from an edited input afterwards: ingest rewrites `brief.json` and drops the genre.
2. **Script review:** `/kiem-duyet-kich-ban projects/<id>/script.txt --auto --giay`. Fix it yourself and report the before/after table; never shorten or restructure the script, except that `--giay` rewrites the first 2-4 sentences into a hook (user 2026-12-04). App-written analysis scripts contradict their own figures (2026-12-04: 7 fixes in one 32-minute script), so read the contradiction findings carefully.
3. **Voice:** `doc.py split`, `doc.py tts` (dry run), `doc.py tts --run`, `doc.py assemble`, `PY scripts/voicecheck.py <id> --run` until nothing is open. The voice is final before any shot is timed.
4. **Shot list (sub-agents, 3-4 in parallel):** split the sentences into ranges of about 8 minutes. Each agent reads `scenes/paper/VOCAB.md` and writes only its range into its own file `projects/<id>/shots-partN.json` (ids P001.. per part); you merge them in order and renumber into `shots.json` with one `film` header for the whole film (cast presets, the sets this film uses, `accent`, `frame`). Brief each agent with the writing rules below.
5. **Stills:** `node scripts/paperstills.mjs <id> --check`, then `--sheet`. Look at every contact sheet (`media/paper/sheet*.jpg`) and fix weak shots in the data (`--only P012,P013` redraws a few).
6. **Timeline, device clips, SFX:** `PY scripts/doc.py paper <id> check` until no `!!`, then `PY scripts/doc.py paper <id> apply` (stills with layers, animated device clips, sound).
7. **Gates and draft:** `PY scripts/gate.py <id> plan` until PASS, `PY scripts/doc.py build <id> --only picture`, then `PY scripts/gate.py <id> studio` until PASS.
8. **Studio review, hard stop:** `PY scripts/doc.py studio <id>`. Tell the user in Vietnamese what to check and END THE TURN.
9. **After approval:** `PY scripts/export.py <id>`, then the thumbnail and the description below, then `PY scripts/gate.py <id> deliver --video FILE` until PASS. Add one row to `scenes/paper/LOG.md` (`| film | cast presets | accent | frame | opening set |`), which the variety check and the thumbnail-repeat pool read for the next film.
   - **Thumbnail** (user 2026-12-04, "ok chốt"): `PY scripts/paper_thumb.py <id>` from `projects/<id>/thumbnail.json` (fields in the script's docstring). The kit draws the reference (one person, a strong emotion, holding the key thing), `gpt-image-2` redraws it as a richer paper diorama with no text (pre-authorized like every thumbnail background, `AGENTS.md`; one image, up to about four tries with `--new-bg`), the script sets the lettering on torn paper strips and an optional red ink stamp, writes `output/<id>/thumbnail.jpg` and compares it with the earlier paper films (`thumbrepeat.py --paper`).
     - The hook is the viewer's stake as a short question or number from the script (2026-12-04: "THÁNG 121 / ĐÓNG / GẤP ĐÔI?" with a "330 NGHÌN" stamp on the envelope), never the title. Text on one side, at most 3 strips; the face is never covered. Look at `qa/thumb-small.jpg` (320x180) before showing it.
     - Not the niche's doodle style (stick figures, yellow comic letters): real paper, the film's accent colour, the same people as in the film. The archival thumbnail rules (B/W, stencil, year label, hero list) do not apply.
   - **Description:** `PY scripts/description.py <id> --intro intro.txt --chapters ch.txt --tags "..." --hashtags "..."`. A paper film has no chapter cards: write 4-8 chapters from the script (`0:00 ...`, from `voice/timing.json`). The script adds the "information only, ask the social insurance office" line and the credits of a paper film.
   - *Planned, not built:* an evidence pack. Say so plainly.

## Writing shots (give this to every shot-writing agent)
- Follow the narration sentence by sentence; anchors are `S012` or `S012 "word"`. A number or a rule lands on a person's face, hands or a paper object whenever possible; board shots that are only words are the exception, not the habit.
- Pace: a new shot every 4-9 s on average, none under 2.5 s, none over 15 s. A shot with `dev` stays under 20 s (`paper-dev-long`), with `dev.at` on the exact word.
- On-screen words: only what the narration says in that shot, at most 4 short items. Never invent data, dates, amounts or names; never write real people's names.
- Emotion follows meaning (worried at a risk or a wrong belief, surprised at a correction, glad at a benefit, thinking at a question); change pose or emotion between neighbouring shots of the same person.
- Devices about one every 30-45 s; the first shot is a strong human picture, never a title card.
- **The opening 30 s is a hook** (user 2026-12-04, "hook mà tĩnh quá"): a shot every 2.5-4.5 s, at least 2 `punch`/`dev` beats on the striking words, faces that react (`who[].then`). Those shots render as animated clips (rise, drop-in, pop, push); `scenes/paper/VOCAB.md` "The opening". Gate ids `paper-hook-slow`, `paper-hook-open`, `paper-hook-flat`.
- Variety (`doc.py paper check`): no (layout, set) run over 6 shots, at least 3 of the 5 layouts, no picture signature over 8 times. Across films, change cast presets, accent+frame and the opening set (`scenes/paper/LOG.md`).
- When the vocabulary cannot express a sentence, write a plain substitute and list it in the report; the kit gets the missing piece later, not bespoke scene code.

## Code map
`scenes/paper/` kit (`shot.js` draws one entry, `VOCAB.md`), `scripts/paperstills.mjs` (stills, layers, sheets), `scripts/paper.py` (check, timeline), `scripts/paper_fx.py` (device clips through `scripts/jsscene.mjs --engine paper`, SFX), `scripts/render.py` `Layered` (parallax). Tests: `tests/test_paper.py`, `tests/test_paper_fx.py`, `tests/test_layered.py`.
