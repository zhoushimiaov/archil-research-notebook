# Build report — archil-research-notebook v0.1.0

Date: 2026-12-11 (hackathon deadline: Dec 14, 23:59 PT / Dec 15, 15:59 Beijing)
Repo: `~/workspace/archil-research-notebook/` (local only — NOT yet a public GitHub repo)

## What works (verified locally, 2026-12-11)

- Full pipeline end-to-end in local mode, no keys, no credits:
  `python main.py --mode local --inbox samples/inbox --out output`
  → 3 sources ingested, notebook written, smoke test passes.
- PDF extraction via pypdf (page-aware, so citations carry page numbers);
  `.md` / `.txt` extraction; images recorded with a 待检测 note (no OCR in v0).
- Offline extractor (no model key): site / area / program / deadlines /
  requirements via regex + section-heading parsing. Deliberately
  conservative — a site-visit date is not reported as a deadline, and a
  missing area/deadline is reported as 待检测, never invented.
  Verified: brief-03 (market hall, area + deadline missing) yields exactly
  2 unknowns, both 待检测.
- Notebook rendering: `index.md` (source table, key facts with
  `[file: p.N]` citations, 待检测汇总), one `sources/<slug>.md` per
  source (one claim per section), `index.json` (machine-readable, with
  per-fact page citations), `audit.jsonl` (13 entries for the 3-sample run:
  list / extract / llm / render / publish, timed).
- Archil Python SDK 0.27.0 installs and its API surface was verified
  against the installed package (`configure`, `create_disk`, `get_disk`,
  `Disk.list_objects/pages`, `get_object`, `put_object`,
  `create_sandbox`, `Sandbox.exec`). `archil_client.py` is written
  against those exact signatures.
- Smoke test: `python tests/test_agent.py` passes (also `pytest tests/ -q`).
  It asserts facts + citations for brief-01/02, 待检测 for brief-03,
  audit coverage, and that no key material appears in the output.

## What is NOT yet verified / still missing

1. **Live Archil run.** No `ARCHIL_API_KEY` was available during this
   build (the main agent is creating it separately via browser). The
   `ArchilDiskStore` code path (`--mode archil`) and the sandbox path
   (`--exec-mode sandbox`) are implemented but **untested against the
   live API**. First live run must be a read-only check: list the disk,
   then ingest 1 file, then check `notebook/` on the console.
2. **Real model call.** No `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` /
   `OPENAI_API_KEY` was available. The LLM code paths are written
   against the vendors' current SDKs (Anthropic messages API,
   Gemini `response_mime_type: application/json`, OpenAI
   `response_format: json_object`) but have not been executed. The
   offline fallback is what the demo currently shows.
3. **Image OCR.** Images are listed and flagged 待检测. If the demo
   needs image content, add OCR (e.g. Tesseract in the sandbox) or
   vision-model captioning — out of scope for v0.
4. **Submission steps (deliberately not done):** public GitHub repo,
   YouTube demo video, X post tagging `@archildata` + `#ArchilHolidayHack`.
   Those need the user's approval after the live run works.

## Keys — how they are handled

- No key is hardcoded anywhere in the repo; `grep` for `sk-` /
  `key-` in `src/` returns nothing. Secrets come only from env vars
  (see `.env.example`); `.env` is gitignored.
- Archil key = infrastructure (disks/sandboxes). Model key = the LLM.
  Different credentials; Archil does not provide a model key.
- The Archil key is region-scoped and has full access to the account's
  disks (read data, delete disks, run sandboxes) — treat it like a
  password and rotate it after the hackathon if it was shared.

## Exact next steps (in order)

1. Main agent: create the Archil API key in the console (region
   `aws-us-east-1`), export `ARCHIL_API_KEY` / `ARCHIL_REGION` — do not
   paste the key in chat; put it in `.env` (gitignored) or the vault.
2. `python main.py --mode archil --create-disk --inbox-prefix inbox/`
   — creates the `research-notebook` disk, prints its id. Upload the
   3 sample briefs to `inbox/` (console or `disk put-object`), then
   re-run with `--disk-id dsk-...` and check `notebook/` in the console.
3. Set one model key (`ANTHROPIC_API_KEY` preferred) and re-run the
   samples; compare the LLM notebook against the offline one — every
   fact must still carry a citation, unknowns must stay 待检测.
4. Swap in 1–2 real briefs the user chooses (NOT by copying his Wu Song /
   Dongguan / Gaode files without his say-so) and re-run.
5. Record the demo video (1–2 min: drop a brief in the disk → agent
   runs → notebook appears, show a citation + a 待检测), then publish
   the GitHub repo and post to X before Dec 15, 15:59 Beijing.
6. Cancel the Archil Developer plan on 2027-01-10 (reminder already set:
   calendar event + cron `archil-developer-cancel-reminder`); the $100
   credits last a month from claim, expiring ~2027-01-11.
