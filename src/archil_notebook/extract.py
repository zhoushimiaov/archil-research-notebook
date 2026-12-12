"""Extract text from sources, keeping page numbers for citations.

Supported: PDF (via pypdf, page-aware), .md / .txt (page 1),
images (.png/.jpg — no OCR in v0; the file is recorded and its
content is flagged 待检测, never guessed from the filename).

Every extracted chunk carries (source_file, page, text) so the
notebook can cite exactly where a claim came from.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED_SUFFIXES = {".pdf", ".md", ".txt", ".png", ".jpg", ".jpeg"}


@dataclass
class Page:
    source: str       # file name as stored on the disk, e.g. "brief-01.pdf"
    page: int         # 1-based page number (1 for plain text / images)
    text: str


@dataclass
class Source:
    name: str
    kind: str         # "pdf" | "text" | "image"
    pages: list[Page] = field(default_factory=list)
    note: str = ""    # e.g. "image — no OCR in v0, content 待检测"

    @property
    def full_text(self) -> str:
        return "\n".join(p.text for p in self.pages)

    @property
    def page_count(self) -> int:
        return len(self.pages)


def extract_file(path: Path, display_name: str | None = None) -> Source:
    """Extract one file. Raises ValueError on unsupported types."""
    name = display_name or path.name
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _extract_pdf(path, name)
    if suffix in {".md", ".txt"}:
        text = path.read_text(encoding="utf-8", errors="replace")
        return Source(name=name, kind="text", pages=[Page(source=name, page=1, text=text)])
    if suffix in {".png", ".jpg", ".jpeg"}:
        return Source(
            name=name, kind="image", pages=[],
            note="图片未做 OCR，内容待检测——未从文件名推测内容。",
        )
    raise ValueError(f"unsupported file type: {name}")


def _extract_pdf(path: Path, name: str) -> Source:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages: list[Page] = []
    for i, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        pages.append(Page(source=name, page=i, text=text))
    return Source(name=name, kind="pdf", pages=pages)


def find_page_for(text: str, source: Source, needle: str) -> int:
    """Page on which `needle` first appears in this source (1 if unknown)."""
    for p in source.pages:
        if needle and needle.strip() in p.text:
            return p.page
    return 1


# --- Offline structured extraction (no model key) -------------------------
# Heuristics only. Anything not found is returned as None -> 待检测.

_DATE_PATTERNS = [
    re.compile(r"20\d{2}[-/年]\d{1,2}[-/月]\d{1,2}"),
    re.compile(r"20\d{2}[-/]\d{1,2}[-/]\d{1,2}"),
    re.compile(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+20\d{2}", re.I),
    re.compile(r"\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+20\d{2}", re.I),
]
_AREA_RE = re.compile(r"(\d[\d,\.]*(?:\.\d+)?)\s*(㎡|m²|m2|sqm|平方米|sq\.?\s*m)", re.I)
_SITE_RES = [re.compile(p, re.I) for p in
             (r"site[:：]\s*(.+)", r"场地[:：]\s*(.+)", r"地点[:：]\s*(.+)",
              r"location[:：]\s*(.+)", r"address[:：]\s*(.+)")]
_PROGRAM_RES = [re.compile(p, re.I) for p in
                (r"program(?:me)?[:：]\s*(.+)", r"功能[:：]\s*(.+)",
                 r"业态[:：]\s*(.+)", r"programme[:：]\s*(.+)")]


def _program_from_heading(text: str) -> str | None:
    """Program written as a section heading, e.g. '## 功能 Program'
    followed by bullet lines, rather than '功能：...' on one line."""
    lines = text.splitlines()
    head_re = re.compile(r"^#{0,3}\s*(功能|业态|programme|program)\b", re.I)
    stop_re = re.compile(r"^#{0,3}\s*(要求|时间|补充|现状|requirements|schedule|existing)", re.I)
    for i, line in enumerate(lines):
        if head_re.search(line.strip()):
            # Same-line remainder after the heading word, if it is real
            # content (not just the heading word itself, e.g. "Program").
            rest = head_re.sub("", line.strip()).strip(" :：-")
            collected: list[str] = (
                [rest] if rest and rest.lower() not in
                {"program", "programme", "功能", "业态"} and len(rest) > 1 else []
            )
            for nxt in lines[i + 1:]:
                s = nxt.strip()
                if not s:
                    continue  # blank lines never end the section
                if stop_re.search(s) or s.startswith("#"):
                    break
                collected.append(s.lstrip("-•·* ").strip())
                if len(collected) >= 4:
                    break
            if collected:
                # Join fragments: a fragment starting lowercase / with a
                # unit is a wrapped continuation (PDF line-wrap), not a
                # new item — join with a space, else with "；".
                out = collected[0]
                for frag in collected[1:]:
                    if frag and (frag[0].islower() or frag[0].isdigit()):
                        out += " " + frag
                    else:
                        out += "；" + frag
                return out[:300]
    return None


def _first_match(text: str, patterns) -> str | None:
    for pat in patterns:
        m = pat.search(text)
        if m:
            v = m.group(1).strip() if m.lastindex else m.group(0).strip()
            if v:
                return v
    return None


def offline_facts(source: Source) -> dict:
    """Heuristic facts. Keys with None mean 'not found in the source'."""
    text = source.full_text
    # Deadlines: prefer dates on lines that actually talk about a
    # deadline / submission / review; a site-visit date is not a 截止.
    deadline_lines = [
        ln for ln in text.splitlines()
        if re.search(r"截止|提交|报名|评审|deadline|closes|submission|review", ln, re.I)
    ]
    pool = "\n".join(deadline_lines) if deadline_lines else text
    deadlines = sorted(set(m.group(0) for pat in _DATE_PATTERNS for m in pat.finditer(pool)))
    area_m = _AREA_RE.search(text)
    # Requirements: bullet lines and 要求 / must / shall lines.
    reqs: list[str] = []
    for line in text.splitlines():
        s = line.strip().lstrip("-•·* ").strip()
        if not s:
            continue
        if s.startswith(("要求", "须", "必须", "应")) or re.search(r"\b(must|shall|should|required)\b", s, re.I):
            reqs.append(s[:200])
    return {
        "site": _first_match(text, _SITE_RES),
        "area": area_m.group(0) if area_m else None,
        "program": _first_match(text, _PROGRAM_RES) or _program_from_heading(text),
        "deadlines": deadlines,
        "requirements": reqs[:8],
    }


def offline_summary(source: Source, max_sentences: int = 3) -> str:
    """First-sentences summary. Clearly an extract, not a model summary."""
    text = re.sub(r"\s+", " ", source.full_text).strip()
    text = re.sub(r"#+\s*", "", text)  # drop markdown heading marks
    if not text:
        return "（无可提取文本）"
    sentences = re.split(r"(?<=[。！？.!?])\s+", text)
    return " ".join(s for s in sentences if s)[:600] if sentences else text[:600]
