"""Render the notebook: Markdown (human) + JSON index (machine).

Rules enforced here, not just promised in the README:
- every fact carries a citation `[file: p.N]`;
- a missing fact is rendered as 待检测, never as an invented value;
- one source = one file, one claim per section.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .extract import Source, find_page_for


@dataclass
class SourceResult:
    source: Source
    summary: str
    facts: dict
    unknowns: list[str]
    provider: str
    model: str | None = None


def slugify(name: str) -> str:
    stem = Path(name).stem
    slug = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", stem).strip("-").lower()
    return slug or "source"


def _cite(result: SourceResult, value: str | None) -> str:
    """`value [file: p.N]` — page looked up from where the value occurs."""
    if not value:
        return "待检测"
    page = find_page_for("", result.source, str(value)[:60])
    return f"{value} [{result.source.name}: p.{page}]"


def _provider_label(provider: str, model: str | None = None) -> str:
    if provider == "offline" or provider.startswith("offline (no model key"):
        return "离线抽取（offline，无模型 key，规则抽取）"
    if provider.startswith("offline"):
        return f"离线抽取（{provider}）"
    return provider + (f" / {model}" if model else "")


def render_source_note(result: SourceResult) -> str:
    s, f = result.source, result.facts
    lines = [
        f"# {s.name}",
        "",
        f"- 来源：`{s.name}`（{s.page_count} 页，{s.kind}）",
        f"- 生成方式：{_provider_label(result.provider, result.model)}",
        "",
        "## 摘要",
        "",
        result.summary or "（无摘要）",
        "",
        "## 关键事实（每条均有出处）",
        "",
        f"- 场地：{_cite(result, f.get('site'))}",
        f"- 面积：{_cite(result, f.get('area'))}",
        f"- 功能：{_cite(result, f.get('program'))}",
    ]
    deadlines = f.get("deadlines") or []
    if deadlines:
        for d in deadlines:
            lines.append(f"- 截止：{_cite(result, d)}")
    else:
        lines.append("- 截止：待检测")
    lines += ["", "## 要求", ""]
    reqs = f.get("requirements") or []
    if reqs:
        for r in reqs:
            lines.append(f"- {_cite(result, r)}")
    else:
        lines.append("- （原文未列出硬性要求）")
    lines += ["", "## 待检测（原文未给，不臆测）", ""]
    if result.unknowns:
        for u in result.unknowns:
            lines.append(f"- {u}")
    else:
        lines.append("- 无")
    if s.note:
        lines += ["", f"> 注：{s.note}", ""]
    lines.append("")
    return "\n".join(lines)


def render_index(results: list[SourceResult], provider: str) -> str:
    lines = [
        "# 研究笔记 · 索引",
        "",
        "档案优先：每条事实都注明出处；查不到的写待检测，不臆测。",
        "",
        f"- 来源数：{len(results)}",
        f"- 生成方式：{_provider_label(provider)}",
        "",
        "## 来源一览",
        "",
        "| 来源 | 页数 | 摘要 |",
        "|---|---|---|",
    ]
    for r in results:
        first = (r.summary or "").split("。")[0][:60]
        lines.append(f"| `{r.source.name}` | {r.source.page_count} | {first} |")
    lines += ["", "## 关键事实汇总", ""]
    for r in results:
        f = r.facts
        lines += [
            f"### {r.source.name}",
            "",
            f"- 场地：{_cite(r, f.get('site'))}",
            f"- 面积：{_cite(r, f.get('area'))}",
            f"- 功能：{_cite(r, f.get('program'))}",
        ]
        for d in (f.get("deadlines") or []):
            lines.append(f"- 截止：{_cite(r, d)}")
        if not (f.get("deadlines") or []):
            lines.append("- 截止：待检测")
        lines.append("")
    lines += ["## 待检测汇总", ""]
    all_unknowns = sorted({u for r in results for u in r.unknowns})
    if all_unknowns:
        for u in all_unknowns:
            who = ", ".join(f"`{r.source.name}`" for r in results if u in r.unknowns)
            lines.append(f"- {u} —— {who}")
    else:
        lines.append("- 无")
    lines.append("")
    return "\n".join(lines)


def build_index_json(results: list[SourceResult], provider: str) -> dict:
    out: dict = {"provider": provider, "sources": []}
    for r in results:
        f = r.facts
        out["sources"].append({
            "file": r.source.name,
            "kind": r.source.kind,
            "pages": r.source.page_count,
            "summary": r.summary,
            "facts": {
                "site": f.get("site"),
                "area": f.get("area"),
                "program": f.get("program"),
                "deadlines": f.get("deadlines") or [],
                "requirements": f.get("requirements") or [],
            },
            "unknowns": r.unknowns,
            "citations": {  # page per fact, for programmatic checking
                k: (find_page_for("", r.source, str(v)[:60]) if v else None)
                for k, v in [("site", f.get("site")), ("area", f.get("area")),
                             ("program", f.get("program"))]
            },
        })
    return out


def write_notebook(results: list[SourceResult], provider: str, out_dir: Path) -> dict[str, Path]:
    """Write index.md, sources/*.md, index.json. Returns paths written."""
    nb = out_dir / "notebook"
    (nb / "sources").mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}
    index_md = nb / "index.md"
    index_md.write_text(render_index(results, provider), encoding="utf-8")
    written["index.md"] = index_md
    for r in results:
        p = nb / "sources" / f"{slugify(r.source.name)}.md"
        p.write_text(render_source_note(r), encoding="utf-8")
        written[f"sources/{p.name}"] = p
    index_json = nb / "index.json"
    index_json.write_text(
        json.dumps(build_index_json(results, provider), ensure_ascii=False, indent=2),
        encoding="utf-8")
    written["index.json"] = index_json
    return written
