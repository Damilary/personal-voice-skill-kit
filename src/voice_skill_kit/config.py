"""Configurable voice profile schema and loader."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "profileName": "default-voice",
    "timezone": "UTC",
    "banEmDash": True,
    "banEnDash": True,
    "maxExclamationRatePerDraft": 1,
    "casualChannels": ["chat", "dm", "sms", "text"],
    "defaultChannel": "chat",
    "defaultMode": "casual",
    "modes": {
        "casual": {
            "description": "Short, natural everyday messages with friends or peers.",
            "maxLines": 4,
            "maxWords": 55,
            "maxEmojis": 3,
            "maxQuestions": 2,
            "banAiFiller": False,
        },
        "boundary": {
            "description": "Direct, calm standard-setting with zero fluff or apologies.",
            "maxLines": 3,
            "maxWords": 45,
            "maxEmojis": 0,
            "maxQuestions": 1,
            "banAiFiller": True,
            "banWeakPhrasing": True,
        },
        "executive": {
            "description": "Clear, professional client, partner, or stakeholder messages.",
            "maxLines": 8,
            "maxWords": 140,
            "maxEmojis": 0,
            "maxQuestions": 2,
            "banAiFiller": True,
            "banPressureLeaks": True,
        },
        "builder": {
            "description": "Terse imperative prompts, reviews, and technical notes.",
            "maxLines": 10,
            "maxWords": 160,
            "maxEmojis": 0,
            "maxQuestions": 2,
            "banAiFiller": True,
        },
    },
    "bannedCliches": [
        {"id": "AI_CLICHE_MOMENT", "pattern": r"\bi\s+just\s+wanted\s+to\s+take\s+a\s+moment\b"},
        {"id": "AI_CLICHE_UNDERSTAND", "pattern": r"\bi\s+understand\s+where\s+you(?:'re|\s+are)\s+coming\s+from\b"},
        {"id": "AI_CLICHE_ESTABLISH", "pattern": r"\bit(?:'s|\s+is)\s+important\s+that\s+we\s+establish\b"},
        {"id": "AI_CLICHE_EOD", "pattern": r"\bat\s+the\s+end\s+of\s+the\s+day\b"},
        {"id": "AI_CLICHE_INTENTIONAL", "pattern": r"\bi\s+want\s+us\s+to\s+be\s+intentional\s+about\b"},
        {"id": "AI_CLICHE_DELVE", "pattern": r"\b(?:delve\s+into|tapestry|game[- ]changer|synergy)\b"},
        {"id": "THERAPY_SPEAK", "pattern": r"\b(?:protecting\s+my\s+peace|holding\s+space\s+for\s+my\s+healing|resetting\s+my\s+energy)\b"},
    ],
    "aiFillerPatterns": [
        r"(?<!\w)as\s+an\s+ai(?!\w)",
        r"(?<!\w)certainly!(?!\w)",
        r"\b(?:happy\s+to\s+help|great\s+question)\b",
        r"\b(?:let\s+me\s+know\s+if\s+you(?:'d|\s+would)\s+like|hope\s+this\s+helps|feel\s+free\s+to\s+ask)\b",
    ],
    "stiffCasualOpeners": [
        r"\bi\s+hope\s+this\s+(?:message|email)\s+finds\s+you\s+well\b",
        r"\bper\s+my\s+last\s+message\b",
        r"\bkindly\s+be\s+advised\b",
    ],
    "weakPhrasingPatterns": [
        r"\b(?:after\s+everything\s+i(?:'ve|\s+have)\s+done\s+for\s+you|please\s+just\s+tell\s+me\s+what\s+i\s+did\s+wrong)\b",
        r"\b(?:i(?:'m|\s+am)\s+sorry\s+to\s+bother\s+you|hate\s+to\s+be\s+a\s+burden)\b",
    ],
    "pressureLeakPatterns": [
        r"\b(?:desperate\s+for\s+cash|my\s+lowest\s+price|fallback\s+rate|need\s+money\s+urgently)\b",
    ],
    "isolatedBrandTerms": [],
    "hardRedlines": [],
}

REGEX_LIST_KEYS = (
    "aiFillerPatterns",
    "stiffCasualOpeners",
    "weakPhrasingPatterns",
    "pressureLeakPatterns",
    "hardRedlines",
)


def _compile_pattern(pattern: str, *, field: str, index: int) -> None:
    try:
        re.compile(pattern)
    except re.error as exc:
        raise ValueError(f"Invalid regex in '{field}' at item {index}: {exc}") from exc


def _validate_string_list(value: Any, *, field: str) -> None:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValueError(f"'{field}' must be a list of strings.")


def validate_voice_config(config: dict[str, Any]) -> dict[str, Any]:
    """Validate and return a normalized copy of a voice profile config.

    Top-level settings inherit defaults. A supplied modes object replaces the
    complete default modes object; individual mode objects are not deep-merged.
    """
    if not isinstance(config, dict):
        raise ValueError("Voice config must be a JSON object.")

    merged = copy.deepcopy(DEFAULT_CONFIG)
    merged.update(config)

    modes = merged.get("modes")
    if not isinstance(modes, dict) or not modes:
        raise ValueError("Voice config must define a non-empty 'modes' object.")

    for mode_name, spec in modes.items():
        if not isinstance(mode_name, str) or not mode_name.strip():
            raise ValueError("Every mode name must be a non-empty string.")
        if not isinstance(spec, dict):
            raise ValueError(f"Mode '{mode_name}' configuration must be an object.")
        for key in ("maxLines", "maxWords", "maxEmojis", "maxQuestions"):
            if key in spec:
                value = spec[key]
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError(
                        f"Mode '{mode_name}' field '{key}' must be a non-negative integer."
                    )

    max_exclamation_rate = merged.get("maxExclamationRatePerDraft")
    if (
        isinstance(max_exclamation_rate, bool)
        or not isinstance(max_exclamation_rate, int)
        or max_exclamation_rate < 0
    ):
        raise ValueError(
            "'maxExclamationRatePerDraft' must be a non-negative integer."
        )

    default_mode = merged.get("defaultMode")
    if not isinstance(default_mode, str) or default_mode.strip() not in modes:
        raise ValueError(f"Unknown defaultMode '{default_mode}'. Choose one of: {sorted(modes)}.")
    merged["defaultMode"] = default_mode.strip()

    banned_cliches = merged.get("bannedCliches")
    if not isinstance(banned_cliches, list):
        raise ValueError("'bannedCliches' must be a list of objects with string id and pattern fields.")
    for index, entry in enumerate(banned_cliches, start=1):
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("id"), str)
            or not entry["id"].strip()
            or not isinstance(entry.get("pattern"), str)
        ):
            raise ValueError(
                f"'bannedCliches' item {index} must include a non-empty string id and a string pattern."
            )
        _compile_pattern(entry["pattern"], field="bannedCliches", index=index)

    for key in REGEX_LIST_KEYS:
        values = merged.get(key)
        _validate_string_list(values, field=key)
        for index, pattern in enumerate(values, start=1):
            _compile_pattern(pattern, field=key, index=index)

    for key in ("isolatedBrandTerms", "casualChannels"):
        _validate_string_list(merged.get(key), field=key)

    return merged


def load_voice_config(path: Path | None) -> dict[str, Any]:
    """Load and validate a voice config JSON file, or return DEFAULT_CONFIG."""
    if path is None:
        return copy.deepcopy(DEFAULT_CONFIG)
    data = json.loads(path.read_text(encoding="utf-8"))
    return validate_voice_config(data)
