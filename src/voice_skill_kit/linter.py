"""Deterministic anti-AI draft linter, plain-words audit, and text splitter."""

from __future__ import annotations

import re
from typing import Any

from .config import DEFAULT_CONFIG, validate_voice_config

# Match common pictographic and emoticon Unicode ranges without raw emojis in source.
EMOJI_CLASS = (
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F1E6-\U0001F1FF"
)
EMOJI_RE = re.compile(f"[{EMOJI_CLASS}]")
REPEATED_EMOJI_RE = re.compile(f"([{EMOJI_CLASS}])\\1+")

PLAIN_WORD_REPLACEMENTS: list[tuple[str, str, str]] = [
    ("UTILIZE", r"\butilize\b", "use"),
    ("LEVERAGE_VERB", r"\bleverage\b", "use"),
    ("FACILITATE", r"\bfacilitate\b", "help or run"),
    ("SUBSEQUENTLY", r"\bsubsequently\b", "later or then"),
    ("COMMENCE", r"\bcommence\b", "start"),
    ("ENDEAVOR", r"\bendeavor\b", "try"),
    ("IN_ORDER_TO", r"\bin\s+order\s+to\b", "to"),
]


def lint_draft(
    text: str,
    *,
    mode: str | None = None,
    channel: str | None = None,
    config: dict[str, Any] | None = None,
    allow_emdash: bool = False,
    allow_brand_mention: bool = False,
) -> dict[str, Any]:
    """Validate a drafted message against configurable voice-authenticity rules."""
    cfg = validate_voice_config(config if config is not None else DEFAULT_CONFIG)
    mode_name = (mode or cfg["defaultMode"]).strip().lower()
    modes_lc = {k.lower(): (k, v) for k, v in cfg["modes"].items()}
    if mode_name not in modes_lc:
        valid = sorted(cfg["modes"].keys())
        raise ValueError(f"Unknown mode '{mode}'. Valid modes: {valid}")

    canonical_mode, mode_spec = modes_lc[mode_name]
    channel_name = (channel or cfg.get("defaultChannel", "chat")).strip().lower()
    casual_channels = {str(ch).lower() for ch in cfg.get("casualChannels", [])}

    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    raw = text.strip()
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    words = raw.split()
    emojis = EMOJI_RE.findall(raw)

    # 1. Punctuation bans (em-dash and en-dash)
    if cfg.get("banEmDash", True) and not allow_emdash and "\u2014" in raw:
        errors.append({
            "rule": "EM_DASH_BANNED",
            "message": "Contains em-dash (U+2014). Replace with a comma, period, hyphen, or line break.",
        })
    if cfg.get("banEnDash", True) and not allow_emdash and "\u2013" in raw:
        errors.append({
            "rule": "EN_DASH_BANNED",
            "message": "Contains en-dash (U+2013). Replace with a hyphen or plain prose.",
        })

    # 2. Configurable AI cliche / tone blacklist
    for item in cfg.get("bannedCliches", []):
        if re.search(item["pattern"], raw, re.I):
            errors.append({
                "rule": str(item["id"]),
                "message": f"Matched banned phrase rule '{item['id']}'. Rewrite in plain human language.",
            })

    # 3. Configurable hard redlines (always fail regardless of mode)
    for idx, pattern in enumerate(cfg.get("hardRedlines", []), start=1):
        if re.search(pattern, raw, re.I):
            errors.append({
                "rule": f"HARD_REDLINE_{idx}",
                "message": "Matched a hard redline rule configured in this voice profile.",
            })

    # 4. Stiff openers on casual messaging channels
    if channel_name in casual_channels:
        for pattern in cfg.get("stiffCasualOpeners", []):
            if re.search(pattern, raw, re.I):
                errors.append({
                    "rule": "STIFF_CASUAL_OPENER",
                    "message": f"Overly formal opener detected for channel '{channel_name}'.",
                })
                break

    # 5. Multi-brand isolation firewall
    if not allow_brand_mention:
        for term in cfg.get("isolatedBrandTerms", []):
            if re.search(rf"\b{re.escape(str(term))}\b", raw, re.I):
                errors.append({
                    "rule": "BRAND_ISOLATION_FIREWALL",
                    "message": f"Blocked isolated brand term '{term}' inside this voice profile.",
                })
                break

    # 6. Mode-specific structural caps
    max_lines = mode_spec.get("maxLines")
    if max_lines is not None and len(lines) > max_lines:
        errors.append({
            "rule": "MODE_LINE_CAP",
            "message": f"Mode '{canonical_mode}' allows at most {max_lines} lines (got {len(lines)}).",
        })

    max_emojis = mode_spec.get("maxEmojis")
    if max_emojis is not None and len(emojis) > max_emojis:
        errors.append({
            "rule": "MODE_EMOJI_CAP",
            "message": f"Mode '{canonical_mode}' allows at most {max_emojis} emoji(s) (got {len(emojis)}).",
        })

    if mode_spec.get("banAiFiller"):
        for pattern in cfg.get("aiFillerPatterns", []):
            if re.search(pattern, raw, re.I):
                errors.append({
                    "rule": "AI_FILLER_BANNED",
                    "message": f"Mode '{canonical_mode}' bans generic assistant filler phrasing.",
                })
                break

    if mode_spec.get("banWeakPhrasing"):
        for pattern in cfg.get("weakPhrasingPatterns", []):
            if re.search(pattern, raw, re.I):
                errors.append({
                    "rule": "WEAK_PHRASING",
                    "message": f"Mode '{canonical_mode}' flags apologetic or guilt-tripping phrasing.",
                })
                break

    if mode_spec.get("banPressureLeaks"):
        for pattern in cfg.get("pressureLeakPatterns", []):
            if re.search(pattern, raw, re.I):
                errors.append({
                    "rule": "PRESSURE_LEAK",
                    "message": f"Mode '{canonical_mode}' blocks disclosing personal financial pressure or floor rates.",
                })
                break

    # 7. Style warnings
    max_words = mode_spec.get("maxWords")
    if max_words is not None and len(words) > max_words:
        warnings.append({
            "rule": "MODE_WORD_DENSITY",
            "message": f"Mode '{canonical_mode}' target is {max_words} words (got {len(words)}).",
        })

    max_questions = mode_spec.get("maxQuestions")
    q_count = raw.count("?")
    if max_questions is not None and q_count > max_questions:
        warnings.append({
            "rule": "QUESTION_STACKING",
            "message": f"Draft contains {q_count} questions (suggested max {max_questions}).",
        })

    max_excl = cfg.get("maxExclamationRatePerDraft", 1)
    excl_count = raw.count("!")
    if excl_count > max_excl:
        warnings.append({
            "rule": "EXCLAMATION_SPAM",
            "message": f"Draft contains {excl_count} exclamation marks (suggested max {max_excl}).",
        })

    rep_match = REPEATED_EMOJI_RE.search(raw)
    if rep_match:
        warnings.append({
            "rule": "REPEATED_EMOJI",
            "message": "Repeated identical emoji detected. Vary or drop the extra character.",
        })

    return {
        "status": "PASS" if not errors else "FAIL",
        "mode": canonical_mode,
        "channel": channel_name,
        "metrics": {
            "lines": len(lines),
            "words": len(words),
            "chars": len(raw),
            "emojis": len(emojis),
        },
        "errors": errors,
        "warnings": warnings,
    }


def split_casual_text(text: str, max_words_per_bubble: int = 18) -> list[str]:
    """Split a long casual paragraph into short, natural chat bubbles."""
    cleaned = re.sub(r"\s+", " ", text.strip())
    if not cleaned:
        return []
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", cleaned) if part.strip()]
    bubbles: list[str] = []
    for sentence in sentences:
        words = sentence.split()
        if len(words) <= max_words_per_bubble:
            bubbles.append(sentence)
            continue
        clauses = [part.strip() for part in re.split(r",\s+", sentence) if part.strip()]
        current: list[str] = []
        current_count = 0
        for clause in clauses:
            c_words = clause.split()
            if current and current_count + len(c_words) > max_words_per_bubble:
                bubbles.append(", ".join(current))
                current = [clause]
                current_count = len(c_words)
            else:
                current.append(clause)
                current_count += len(c_words)
        if current:
            bubbles.append(", ".join(current))
    return bubbles


def audit_plain_words(text: str) -> list[dict[str, str]]:
    """Suggest simpler everyday replacements for stiff corporate vocabulary."""
    findings: list[dict[str, str]] = []
    for rule_id, pattern, replacement in PLAIN_WORD_REPLACEMENTS:
        match = re.search(pattern, text, re.I)
        if match:
            findings.append({
                "rule": rule_id,
                "matched": match.group(0),
                "suggestion": f"Consider replacing '{match.group(0)}' with '{replacement}'.",
            })
    return findings
