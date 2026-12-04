---
name: gengiay
description: Makes a paper-cut puppet analysis film (drawn by code, no archival media; first channel Vietnamese elderly life, pensions, health) from a narration script in input/, with a studio review stop before the final video. Use when the user types /gengiay or $gengiay, or asks for a paper-cut / "giấy" analysis video.
---

Read `GEMINI.md` (how this workspace maps onto Antigravity and Codex) and `AGENTS.md`, then follow `docs/PAPER_MODE.md` step by step. Do the work; do not only explain it.

- Which script: the one the user put in `input/`. When `/gengiay` comes without a name and `input/` holds exactly one new script, start on it at once; ask only when several are there.
- Paper path only: no archival search, no licences, no `FACTS.md`, no `doc.py plan`, no `doc.py story`, no `templates/archival/`.
- Read the lessons index named in `GEMINI.md` first; entries marked `[archival]` or story-only do not apply.
- Script review before any voice credit: `/kiem-duyet-kich-ban <script> --auto --giay` (it also rewrites the opening into a hook). Fix the script yourself and report before/after; never shorten it.
- Shot list: written by sub-agents in parallel, one sentence range each, from `scenes/paper/VOCAB.md` (`docs/PAPER_MODE.md` step 4). Data only, never new scene code.
- Before the review: `PY scripts\gate.py JOB studio` until PASS, then `PY scripts\doc.py studio JOB`. Tell the user in Vietnamese what to check and END THE TURN.
- After the user approves in chat: `PY scripts\export.py JOB`, the thumbnail `PY scripts\paper_thumb.py JOB` and the description (`docs/PAPER_MODE.md` step 9), then `PY scripts\gate.py JOB deliver --video FILE` until PASS, and add the film's row to `scenes/paper/LOG.md`.

Always reply in Vietnamese; the film's own text follows the script language.

Delegate: this skill explicitly asks for sub-agents and parallel agent work for the steps listed in `AGENTS.md` ("Sub-agents are explicitly requested here"); do not write a whole shot list alone when an agent tool exists.
