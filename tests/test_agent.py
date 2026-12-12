"""Smoke test — offline, no keys, no network.

Run:  python tests/test_agent.py   (from repo root)
   or: python -m pytest tests/ -q
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from archil_notebook.agent import run_agent
from archil_notebook.config import Config


def test_offline_pipeline():
    root = Path(__file__).resolve().parent.parent
    tmp = Path(tempfile.mkdtemp(prefix="archil-nb-test-"))
    try:
        result = run_agent(Config.from_env(), local_root=root / "samples" / "inbox",
                           local_out=tmp / "notebook")
        assert result["mode"] == "local", result
        assert result["sources"] == 3, result
        assert result["provider"] == "offline", result

        nb = tmp / "notebook"
        index = (nb / "index.md").read_text(encoding="utf-8")
        data = json.loads((nb / "index.json").read_text(encoding="utf-8"))
        audit = (nb / "audit.jsonl").read_text(encoding="utf-8")
        assert len(data["sources"]) == 3

        by_file = {s["file"]: s for s in data["sources"]}

        # Brief 01: facts present and cited
        b1 = by_file["brief-01-riverside-pavilion.md"]
        assert b1["facts"]["site"], b1
        assert b1["facts"]["area"], b1
        assert b1["facts"]["program"] and "观景亭" in b1["facts"]["program"], b1
        assert b1["facts"]["deadlines"], b1

        # Brief 02 (PDF): facts extracted from the PDF, not the .md twin
        b2 = by_file["brief-02-hillside-library.pdf"]
        assert b2["pages"] >= 1 and b2["facts"]["area"], b2
        assert any("2027-03-01" in d for d in b2["facts"]["deadlines"]), b2
        assert b2["facts"]["program"] and "reading" in b2["facts"]["program"].lower(), b2
        # Site-visit date (2027-01-18) is not a deadline
        assert not any("2027-01-18" in d for d in b2["facts"]["deadlines"]), b2

        # Brief 03: missing area + deadline must be 待检测, NOT invented
        b3 = by_file["brief-03-market-hall.md"]
        assert b3["facts"]["area"] is None, b3
        assert b3["facts"]["deadlines"] == [], b3
        assert any("面积" in u for u in b3["unknowns"]), b3
        assert any("截止" in u or "日期" in u for u in b3["unknowns"]), b3
        assert "待检测" in index

        # Audit log records every stage
        tools = [json.loads(line)["tool"] for line in audit.strip().splitlines()]
        assert "disk.list" in tools and "extract" in tools and "llm" in tools
        assert "notebook.publish" in tools

        # No key material anywhere in the output
        blob = (nb / "index.md").read_text(encoding="utf-8") + json.dumps(data)
        for secret in ("sk-ant-", "ARCHIL_API_KEY=", "key-"):
            assert secret not in blob
        print("smoke test passed:", result)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_offline_pipeline()
