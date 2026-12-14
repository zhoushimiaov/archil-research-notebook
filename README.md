# archil-research-notebook

An architecture research-notebook agent that runs on **Archil**.

A human drops competition briefs / reference PDFs and images into an
Archil disk (`inbox/`). The agent watches that disk, extracts text from
each source, summarises it, pulls out structured facts (site, area,
program, deadlines, requirements), flags anything it cannot verify as
**待检测** (to be verified — never invented), and writes a structured
notebook back to the same disk (`notebook/`), plus an audit log of every
tool call.

Built for the **Archil Holiday Hackathon — 12 Days of Agent Hacking**
(Dec 3–14, 2026; submissions close Dec 14, 11:59pm PT / Dec 15, 15:59
Beijing time).

## What it does

```
inbox/  (Archil disk — PDFs, .md, .txt, images)
  │  agent: extract → summarise → structure → verify
  ▼
notebook/
  ├── index.md        # cover: source table, key facts with citations, open questions
  ├── sources/
  │   ├── <source-slug>.md   # one file per source, one point per section
  │   └── ...
  ├── index.json      # machine-readable index of every fact + citation
  └── audit.jsonl     # one line per tool call (extract, llm, write, …)
```

Delivery standard (the user's Wu Song 03 standard, applied here):

- **Archive-first** — every claim cites its source file and page,
  e.g. `[brief-01.pdf: p.2]`. No citation, no claim.
- **Unknowns are marked, not invented** — anything the agent cannot
  find in the sources is listed under 待检测, never filled in.
- **One point per page/section** — each source note is one claim per
  section, with its own citation.

## How Archil is used

| Archil piece | How this project uses it |
|---|---|
| **Disk** | The single source of truth. `inbox/` holds the raw briefs; `notebook/` holds the generated notebook + index + audit log. The same disk is readable by humans from the console and by the agent from code. A `research-notebook` disk was created live on 2026-12-12. |
| **API key** (`ARCHIL_API_KEY`) | Authenticates to the Archil control-plane API. Verified live 2026-12-12: list disks (HTTP 200) and create disk (HTTP 201) via the REST API. Scoped to one account + one region. |
| **Serverless exec** | The demo path, **verified live 2026-12-12**: `POST /api/disks/{id}/exec` ran the agent in a microVM with the disk mounted at `/mnt/archil` (repo cloned onto the disk, briefs in `inbox/`), and `notebook/` was written back to the same disk — 3 sources, offline extraction, brief-03's missing area/deadline flagged 待检测. |
| **Sandbox** | Optional `--exec-mode sandbox` in the SDK client code. **Implemented, not verified live.** |
| **Object API (SDK)** | `--mode archil` reads/writes disk objects through the Python SDK. **Implemented against SDK 0.27.0, not yet verified live.** |
| **Credits** | The $100 HOLIDAYHACK credits pay for disk storage and sandbox / exec compute. They last a month from claim (per the official FAQ — the redeem page's “Never expires” conflicts with the FAQ; treat as one month). |

## Quickstart (local mode — no keys needed)

Local mode uses a folder as a stand-in for the disk, and an offline
extractive summariser when no model key is set. It proves the whole
pipeline end-to-end without spending credits.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# Generate the brief-02 sample PDF once (the binary is not committed)
.venv/bin/python samples/make_sample_pdf.py

# Ingest the bundled samples and write a notebook to ./output/
.venv/bin/python main.py --mode local \
  --inbox samples/inbox --out output

# Same, but with a real model (Anthropic preferred, see below)
export ANTHROPIC_API_KEY=sk-ant-...
.venv/bin/python main.py --mode local \
  --inbox samples/inbox --out output
```

Output: `output/notebook/index.md`, `output/notebook/sources/*.md`,
`output/notebook/index.json`, `output/notebook/audit.jsonl`.

Run the smoke test:

```bash
.venv/bin/python -m pytest tests/ -q
# or without pytest:
.venv/bin/python tests/test_agent.py
```

## Archil mode (needs keys)

Status: control-plane list/create disk verified live 2026-12-12.
The SDK object-I/O path below is implemented but **not yet verified
live**; the demo run uses serverless exec on the disk instead (see
“Execution modes”).

```bash
cp .env.example .env   # fill in keys, never commit .env
export ARCHIL_API_KEY=key-...
export ARCHIL_REGION=aws-us-east-1   # sandboxes live in aws-us-east-1 / -west-2 / eu-west-1
export ANTHROPIC_API_KEY=sk-ant-... # model key — Archil does NOT provide one

# Use an existing disk (id from the console), inbox/ -> notebook/ on that disk
.venv/bin/python main.py --mode archil --disk-id dsk-... --inbox-prefix inbox/

# Or let it create a disk named "research-notebook" and print its id
.venv/bin/python main.py --mode archil --create-disk --inbox-prefix inbox/
```

The Archil key authenticates **infrastructure** (disks, sandboxes),
not a language model. The model key is separate and is yours:
`ANTHROPIC_API_KEY` is tried first, then `GEMINI_API_KEY`, then
`OPENAI_API_KEY`. With no model key the agent falls back to the
offline extractor (regex + first-sentences), clearly labelled in the
audit log and in the notebook header
（生成方式：离线抽取（offline，无模型 key，规则抽取）).

**Submission configuration (decided 2026-12-12): offline extractor,
no model key.** The Anthropic/Gemini/OpenAI paths are implemented
but untested live; the demo does not depend on them.

## Execution modes

- `local` (default) — folder in, folder out. No network, no credits.
  Verified: 3 fictional briefs, citations on every fact, 2 unknowns
  flagged 待检测, smoke test passes.
- `archil` — disk in, disk out via the Python SDK object API. The
  agent process runs where you invoke it. **Implemented, not yet
  verified live.**
- Serverless exec (demo path) — `POST /api/disks/{id}/exec` runs the
  agent inside a microVM with the disk mounted at `/mnt/archil`;
  inside the VM it runs in local mode against disk paths, so
  `notebook/` lands on the same disk. **Verified live 2026-12-12:**
  the agent ran in the microVM with this repo cloned onto the disk
  and the three sample briefs in `inbox/`, and `notebook/` was
  written back to the same disk (3 sources, facts cited, brief-03's
  missing area/deadline flagged 待检测, audit log included).
- `archil --exec-mode sandbox` — the ingest itself runs inside an
  Archil sandbox (`research-notebook-agent`). The repo must be
  present in the sandbox (mount the disk or sync the code in first).
  **Status: implemented, not verified live.** See `BUILD_REPORT.md`.

## Configuration

All secrets come from environment variables. Nothing is hardcoded,
nothing is committed (see `.gitignore`).

| Variable | Required for | Notes |
|---|---|---|
| `ARCHIL_API_KEY` | Archil mode | Create in console → API Keys. Region-scoped, full access to your disks — keep private. |
| `ARCHIL_REGION` | Archil mode | Default `aws-us-east-1`. |
| `ARCHIL_DISK_ID` | Archil mode (or `--disk-id`) | Existing disk id, e.g. `dsk-...`. |
| `ANTHROPIC_API_KEY` | Better summaries | Tried first. Model: `claude-sonnet-4-5` (override `ANTHROPIC_MODEL`). |
| `GEMINI_API_KEY` | Fallback model | Tried second. Model: `gemini-2.5-flash` (override `GEMINI_MODEL`). |
| `OPENAI_API_KEY` | Fallback model | Tried third. Model: `gpt-4o-mini` (override `OPENAI_MODEL`). |
| `LOCAL_DISK_PATH` | Local mode | Default `samples/inbox` for input; output via `--out`. |

## Samples

`samples/inbox/` holds three short fictional briefs written for this
repo — **not** the user's real competition files:

1. `brief-01-riverside-pavilion.md` — a riverside pavilion
   competition with site, area, program and a deadline.
2. `brief-02-hillside-library.pdf` — a hillside library brief (PDF).
   The binary is not committed; generate it once with
   `python samples/make_sample_pdf.py` (needs reportlab). The Chinese
   twin of the same brief is in `samples/src/`.
3. `brief-03-market-hall.md` — a market hall brief that is
   deliberately missing its site area and submission deadline, to
   demonstrate 待检测.

Run the agent on them and compare `output/notebook/` against the
sources: every fact should carry a citation, and brief-03's missing
area/deadline must appear as 待检测, not as invented numbers.

## Repo layout

```
main.py                      # CLI entry point
src/archil_notebook/
  config.py                  # env config, provider detection
  extract.py                 # PDF / text / image extraction (page-aware)
  llm.py                     # provider-agnostic summarise+extract (+ offline fallback)
  notebook.py                # Markdown + JSON rendering
  audit.py                   # JSONL audit log
  archil_client.py           # DiskStore: local folder or real Archil disk
  agent.py                   # orchestration: scan → extract → structure → write
samples/inbox/               # fictional sample briefs (see above)
samples/src/                 # source text used to generate the sample PDF
tests/test_agent.py          # smoke test (offline, no keys)
requirements.txt
.env.example
BUILD_REPORT.md              # what works, what's missing, next steps
```

## Hackathon submission checklist

- [x] Archil account + $100 credit claimed; control-plane connection
      verified live 2026-12-12; `research-notebook` disk created
- [x] Agent pipeline verified offline on 3 fictional briefs
      (offline extractor is the submission configuration)
- [x] Agent run on the Archil disk via serverless exec — verified
      live 2026-12-12, `notebook/` written back to the disk
- [x] Public GitHub repo with README — this repo
- [ ] Public YouTube demo video — 90-second demo recorded, upload pending
- [ ] X post linking repo + video, tagging `@archildata` + `#ArchilHolidayHack` — draft ready (that post is the entry; deadline Dec 15, 15:59 Beijing)
