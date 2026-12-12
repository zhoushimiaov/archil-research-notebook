"""Orchestration: scan inbox -> extract -> summarise -> write notebook.

Flow per source (each step audited):
  1. list inbox files on the store (local folder or Archil disk)
  2. download + extract text (page-aware, for citations)
  3. summarise + structured facts (LLM if a model key exists, else offline)
  4. render notebook (Markdown + JSON) back to the same store
  5. write audit.jsonl
"""

from __future__ import annotations

import io
import json
import shutil
import tempfile
from pathlib import Path

from .archil_client import ArchilDiskStore, LocalDiskStore, download_to_temp
from .audit import AuditLog
from .config import Config
from .extract import extract_file
from .llm import summarise_source
from .notebook import SourceResult, write_notebook


def run_agent(cfg: Config, inbox: str = "inbox/", out_prefix: str = "notebook/",
              disk_id: str | None = None, create_disk: bool = False,
              local_root: Path | None = None,
              local_out: Path | None = None) -> dict:
    audit = AuditLog()
    mode = "archil" if (cfg.has_archil_key and local_root is None) else "local"

    if mode == "archil":
        with audit.timed("archil.connect", f"disk={disk_id or cfg.archil_disk_id or 'new'}"):
            store = ArchilDiskStore(cfg, disk_id=disk_id or cfg.archil_disk_id,
                                    create_if_missing=create_disk)
        disk_label = f"archil disk {store.disk_id}"
    else:
        root = (local_root or Path("samples/inbox")).resolve()
        store = LocalDiskStore(root)
        disk_label = f"local folder {root}"

    with audit.timed("disk.list", disk_label):
        keys = store.list_files(prefix="" if mode == "local" else inbox)
    audit.record("disk.list", f"{len(keys)} source(s) in {disk_label}",
                 source_count=len(keys))

    results: list[SourceResult] = []
    for key in keys:
        name = Path(key).name
        with audit.timed("extract", name):
            tmp = download_to_temp(store, key) if mode == "archil" else (store.root / key)
            source = extract_file(tmp, display_name=name)
        if mode == "archil":
            shutil.rmtree(tmp.parent, ignore_errors=True)
        with audit.timed("llm", f"{name} via {cfg.model_provider}"):
            summary = summarise_source(source, cfg)
        results.append(SourceResult(
            source=source, summary=summary["summary"], facts=summary["facts"],
            unknowns=summary["unknowns"], provider=summary["provider"],
            model=summary.get("model"),
        ))
        audit.record("source.done", name, provider=summary["provider"],
                     unknowns=len(summary["unknowns"]))

    # Render to a temp dir, then publish through the store (same notebook
    # either way, so local and Archil outputs are identical).
    tmp_out = Path(tempfile.mkdtemp(prefix="archil-nb-out-"))
    try:
        with audit.timed("notebook.render", f"{len(results)} source(s)"):
            written = write_notebook(results, cfg.model_provider, tmp_out)
        with audit.timed("notebook.publish", disk_label):
            for rel, path in written.items():
                text = path.read_text(encoding="utf-8")
                if mode == "archil":
                    store.write_text(f"{out_prefix.rstrip('/')}/{rel}", text)
                else:
                    dest = (local_out or Path.cwd() / "output" / "notebook") / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(text, encoding="utf-8")
    finally:
        shutil.rmtree(tmp_out, ignore_errors=True)

    if mode == "local":
        out_dir = local_out or Path.cwd() / "output" / "notebook"
        audit.write(out_dir / "audit.jsonl")
    else:
        buf = io.StringIO()
        for e in audit.entries:
            buf.write(json.dumps(e, ensure_ascii=False) + "\n")
        store.write_text(f"{out_prefix.rstrip('/')}/audit.jsonl", buf.getvalue())

    return {
        "mode": mode,
        "disk": disk_label,
        "sources": len(results),
        "provider": cfg.model_provider,
        "unknowns_total": sum(len(r.unknowns) for r in results),
        "audit_entries": len(audit.entries),
    }
