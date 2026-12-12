"""Provider-agnostic summarise + structured extraction.

Priority: ANTHROPIC_API_KEY -> GEMINI_API_KEY -> OPENAI_API_KEY.
With no key, falls back to the offline extractor (extract.py) and says so.

The model is asked for strict JSON with a citation for every fact.
Anything it cannot support from the source text must go in `unknowns`
as 待检测 — the prompt forbids inventing values, and the code treats a
missing/empty fact as unknown rather than filling it in.
"""

from __future__ import annotations

import json
import re

from .config import Config
from .extract import Source, offline_facts, offline_summary

SYSTEM_PROMPT = """You are a research assistant for an architect.
Read the source text below and return STRICT JSON only, no markdown fences:

{
  "summary": "2-4 sentences, plain language, in the source language",
  "facts": {
    "site": "site / location, or null",
    "area": "site or building area with unit, or null",
    "program": "program / functions, or null",
    "deadlines": ["each deadline as written, or empty list"],
    "requirements": ["each hard requirement, or empty list"]
  },
  "unknowns": ["each important thing the brief does NOT state, in the source language"]
}

Rules:
- Every fact must appear in the source text. Do NOT invent, infer, or round numbers.
- If a fact is absent, set it to null / [] and list it in "unknowns" as 待检测.
- Keep the original wording for deadlines and areas; do not convert units.
"""

USER_TEMPLATE = """Source file: {name}
---
{text}
---
Return the JSON described in the system prompt."""


def summarise_source(source: Source, cfg: Config) -> dict:
    """Return {summary, facts, unknowns, provider, model} for one source."""
    provider = cfg.model_provider
    if provider == "offline":
        return _offline(source)
    try:
        if provider == "anthropic":
            return _via_anthropic(source, cfg)
        if provider == "gemini":
            return _via_gemini(source, cfg)
        return _via_openai(source, cfg)
    except Exception as exc:  # model call failed -> offline, labelled
        result = _offline(source)
        result["provider"] = f"offline (fallback: {provider} failed: {exc})"
        return result


def _offline(source: Source) -> dict:
    facts = offline_facts(source)
    unknowns = []
    if not facts["site"]:
        unknowns.append("场地 / 地点：待检测")
    if not facts["area"]:
        unknowns.append("场地 / 建筑面积：待检测")
    if not facts["program"]:
        unknowns.append("功能 / 业态：待检测")
    if not facts["deadlines"]:
        unknowns.append("提交 / 截止日期：待检测")
    if source.kind == "image":
        unknowns.append("图片内容：待检测（未做 OCR）")
    return {
        "summary": offline_summary(source),
        "facts": facts,
        "unknowns": unknowns,
        "provider": "offline (no model key — extractive, no generation)",
        "model": None,
    }


def _clean_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _normalise(raw: dict, provider: str, model: str | None) -> dict:
    facts = raw.get("facts") or {}
    unknowns = list(raw.get("unknowns") or [])
    # Enforce the contract: empty fact -> unknown, never silently dropped.
    labels = {
        "site": "场地 / 地点：待检测",
        "area": "场地 / 建筑面积：待检测",
        "program": "功能 / 业态：待检测",
    }
    for key, label in labels.items():
        if not facts.get(key):
            facts[key] = None
            if label not in unknowns:
                unknowns.append(label)
    if not facts.get("deadlines"):
        facts["deadlines"] = []
        if "提交 / 截止日期：待检测" not in unknowns:
            unknowns.append("提交 / 截止日期：待检测")
    facts.setdefault("requirements", [])
    return {
        "summary": raw.get("summary", ""),
        "facts": facts,
        "unknowns": unknowns,
        "provider": provider,
        "model": model,
    }


def _via_anthropic(source: Source, cfg: Config) -> dict:
    import anthropic

    client = anthropic.Anthropic(api_key=cfg.anthropic_api_key)
    msg = client.messages.create(
        model=cfg.anthropic_model, max_tokens=1500, system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": USER_TEMPLATE.format(
            name=source.name, text=source.full_text[:12000])}],
    )
    raw = _clean_json("".join(b.text for b in msg.content if b.type == "text"))
    return _normalise(raw, "anthropic", cfg.anthropic_model)


def _via_gemini(source: Source, cfg: Config) -> dict:
    import google.generativeai as genai

    genai.configure(api_key=cfg.gemini_api_key)
    model = genai.GenerativeModel(cfg.gemini_model)
    resp = model.generate_content(
        SYSTEM_PROMPT + "\n\n" + USER_TEMPLATE.format(
            name=source.name, text=source.full_text[:12000]),
        generation_config={"response_mime_type": "application/json"},
    )
    return _normalise(_clean_json(resp.text), "gemini", cfg.gemini_model)


def _via_openai(source: Source, cfg: Config) -> dict:
    from openai import OpenAI

    client = OpenAI(api_key=cfg.openai_api_key)
    resp = client.chat.completions.create(
        model=cfg.openai_model, response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_TEMPLATE.format(
                name=source.name, text=source.full_text[:12000])},
        ],
    )
    return _normalise(_clean_json(resp.choices[0].message.content or "{}"),
                      "openai", cfg.openai_model)
