#!/usr/bin/env python3
"""CLI: run the research-notebook agent.

Local (no keys — offline extractor, folder in / folder out):
    python main.py --mode local --inbox samples/inbox --out output

Archil (needs ARCHIL_API_KEY + ARCHIL_REGION):
    python main.py --mode archil --disk-id dsk-... --inbox-prefix inbox/
    python main.py --mode archil --create-disk --inbox-prefix inbox/

Optional: --exec-mode sandbox runs the ingest inside an Archil sandbox
(implemented, not yet verified live — see BUILD_REPORT.md).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from archil_notebook.agent import run_agent
from archil_notebook.archil_client import run_in_sandbox
from archil_notebook.config import Config


def main() -> int:
    p = argparse.ArgumentParser(description="Architecture research-notebook agent on Archil")
    p.add_argument("--mode", choices=["local", "archil"], default="local")
    p.add_argument("--inbox", default="samples/inbox", help="local inbox folder")
    p.add_argument("--out", default="output", help="local output folder")
    p.add_argument("--inbox-prefix", default="inbox/", help="Archil disk prefix to scan")
    p.add_argument("--disk-id", default=None, help="Archil disk id (or ARCHIL_DISK_ID)")
    p.add_argument("--create-disk", action="store_true", help="create a disk named research-notebook")
    p.add_argument("--exec-mode", choices=["local", "sandbox"], default="local",
                   help="run the ingest in-process (local) or inside an Archil sandbox")
    args = p.parse_args()

    cfg = Config.from_env()
    if args.mode == "archil" and not cfg.has_archil_key:
        print("error: --mode archil needs ARCHIL_API_KEY (see .env.example)", file=sys.stderr)
        return 2

    if args.exec_mode == "sandbox":
        if args.mode != "archil":
            print("error: --exec-mode sandbox needs --mode archil", file=sys.stderr)
            return 2
        cmd = (
            "python main.py --mode archil"
            + (f" --disk-id {args.disk_id}" if args.disk_id else " --create-disk")
            + f" --inbox-prefix {args.inbox_prefix}"
        )
        print(f"running in Archil sandbox: {cmd}")
        print(run_in_sandbox(cfg, cmd))
        return 0

    if args.mode == "archil":
        result = run_agent(cfg, inbox=args.inbox_prefix, disk_id=args.disk_id,
                           create_disk=args.create_disk)
    else:
        result = run_agent(cfg, local_root=Path(args.inbox),
                           local_out=Path(args.out) / "notebook")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
