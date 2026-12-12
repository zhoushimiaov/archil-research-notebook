"""DiskStore — one interface, two backends.

LocalDiskStore: a folder stands in for the disk (offline, no credits).
ArchilDiskStore: the real Archil disk via the Python SDK
(`archil.configure` + `get_disk` / `create_disk`, `list_objects` /
`get_object` / `put_object`). All reads/writes are audited by the caller.

Serverless / sandbox execution: `run_in_sandbox()` creates an Archil
sandbox and runs a command in it. It is implemented against the real
SDK, but was NOT verified live in v0 (no live key during the build) —
see BUILD_REPORT.md. Disk I/O is the verified Archil path.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from .config import Config


class LocalDiskStore:
    """A folder acting as a disk: inbox/ in, notebook/ out."""

    def __init__(self, root: Path):
        self.root = root

    def list_files(self, prefix: str = "") -> list[str]:
        base = self.root / prefix if prefix else self.root
        if not base.exists():
            return []
        return sorted(
            str(p.relative_to(self.root))
            for p in base.rglob("*")
            if p.is_file() and p.suffix.lower() in
            {".pdf", ".md", ".txt", ".png", ".jpg", ".jpeg"}
        )

    def read_bytes(self, key: str) -> bytes:
        return (self.root / key).read_bytes()

    def write_text(self, key: str, text: str) -> None:
        p = self.root / key
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def write_bytes(self, key: str, data: bytes) -> None:
        p = self.root / key
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


class ArchilDiskStore:
    """A real Archil disk. Requires ARCHIL_API_KEY (+ region)."""

    def __init__(self, cfg: Config, disk_id: str | None = None,
                 create_if_missing: bool = False, disk_name: str = "research-notebook"):
        if not cfg.has_archil_key:
            raise RuntimeError("ARCHIL_API_KEY is not set — cannot use Archil mode.")
        import archil

        archil.configure(api_key=cfg.archil_api_key, region=cfg.archil_region)
        self._archil = archil
        if disk_id:
            self.disk = archil.get_disk(disk_id)
        elif create_if_missing:
            result = archil.create_disk(name=disk_name)
            self.disk = archil.get_disk(result.disk.id)
        else:
            raise RuntimeError("no disk: pass --disk-id or --create-disk.")
        self.disk_id = self.disk.id

    def list_files(self, prefix: str = "") -> list[str]:
        out: list[str] = []
        for page in self.disk.list_objects_pages(prefix=prefix):
            for obj in page.objects:
                key = getattr(obj, "key", None) or getattr(obj, "name", None) or str(obj)
                if Path(key).suffix.lower() in {".pdf", ".md", ".txt", ".png", ".jpg", ".jpeg"}:
                    out.append(key)
        return sorted(out)

    def read_bytes(self, key: str) -> bytes:
        result = self.disk.get_object(key)
        # SDK returns bytes-like or an object with .data / .read()
        if isinstance(result, (bytes, bytearray)):
            return bytes(result)
        if hasattr(result, "data"):
            return bytes(result.data)
        if hasattr(result, "read"):
            return result.read()
        return bytes(result)

    def write_text(self, key: str, text: str) -> None:
        self.disk.put_object(key, text.encode("utf-8"))

    def write_bytes(self, key: str, data: bytes) -> None:
        self.disk.put_object(key, data)


def run_in_sandbox(cfg: Config, command: str, sandbox_name: str = "research-notebook-agent",
                   mounts: list | None = None) -> str:
    """Run `command` inside an Archil sandbox; return its stdout.

    Implemented against archil 0.27.0 (create_sandbox / sandbox.exec).
    NOT verified live in v0 — no live key was available during the build.
    The repo must already be present in the sandbox (mount the disk or
    sync the code in first); this helper only starts the box and runs.
    """
    if not cfg.has_archil_key:
        raise RuntimeError("ARCHIL_API_KEY is not set — cannot run in a sandbox.")
    import archil

    archil.configure(api_key=cfg.archil_api_key, region=cfg.archil_region)
    sandbox = archil.create_sandbox(name=sandbox_name, mounts=mounts or [])
    try:
        result = sandbox.exec(command)
        return getattr(result, "stdout", "") or str(result)
    finally:
        # Leave the sandbox paused (not deleted) so its files survive for inspection.
        try:
            sandbox.pause()
        except Exception:
            pass


def download_to_temp(store, key: str) -> Path:
    """Fetch one disk object into a temp file for local extraction."""
    data = store.read_bytes(key)
    suffix = Path(key).suffix
    tmp = Path(tempfile.mkdtemp(prefix="archil-nb-")) / Path(key).name
    tmp.write_bytes(data)
    return tmp
