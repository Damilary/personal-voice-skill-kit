#!/usr/bin/env python3
"""Repository hygiene and generic PII/secret scanner.

Optionally pass `--denylist <path>` (one regex or literal term per line) to
enforce private personal or brand denylists locally without committing
sensitive terms to a public repository.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "build", "dist"}
TEXT_SUFFIXES = {
    ".py", ".md", ".txt", ".json", ".toml", ".yml", ".yaml", ".template", ".cfg", ".ini",
}
NO_SUFFIX_TEXT = {"LICENSE", "NOTICE", ".gitignore"}

EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF]"
)

GENERIC_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("PHONE_NUMBER", re.compile(r"\+\d{1,3}[\s-]?\d{3}[\s-]?\d{3}[\s-]?\d{4}")),
    ("WEBMAIL_ADDRESS", re.compile(r"[A-Za-z0-9._%+-]+@(?:gmail|yahoo|outlook|hotmail)\.com", re.I)),
    ("LOCAL_WINDOWS_PATH", re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+", re.I)),
    ("LOCAL_POSIX_HOME_PATH", re.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+/")),
    ("PRIVATE_KEY_HEADER", re.compile(r"BEGIN\s+(?:RSA|OPENSSH|EC|PGP)\s+PRIVATE\s+KEY")),
)


def _should_skip(rel_path: Path) -> bool:
    return any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel_path.parts)


def _load_denylist(denylist_path: Path | None) -> list[re.Pattern[str]]:
    if denylist_path is None:
        env_path = os.environ.get("CHECK_REPO_DENYLIST_FILE")
        if env_path:
            denylist_path = Path(env_path)
    if denylist_path is None or not denylist_path.is_file():
        return []
    patterns: list[re.Pattern[str]] = []
    for line in denylist_path.read_text(encoding="utf-8").splitlines():
        term = line.strip()
        if not term or term.startswith("#"):
            continue
        patterns.append(re.compile(term, re.I))
    return patterns


def check_repo(root: Path = ROOT, denylist_path: Path | None = None) -> list[str]:
    errors: list[str] = []
    extra_patterns = _load_denylist(denylist_path)

    for path in sorted(root.rglob("*")):
        if not path.is_file() or _should_skip(path.relative_to(root)):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in NO_SUFFIX_TEXT:
            continue

        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")

        if "\u2014" in text:
            errors.append(f"{rel}: contains em-dash (U+2014)")
        if "\u2013" in text:
            errors.append(f"{rel}: contains en-dash (U+2013)")
        if EMOJI_RE.search(text):
            errors.append(f"{rel}: contains raw emoji character")

        for label, pattern in GENERIC_PII_PATTERNS:
            match = pattern.search(text)
            if match:
                errors.append(f"{rel}: matched {label} ('{match.group(0)}')")

        for pattern in extra_patterns:
            match = pattern.search(text)
            if match:
                errors.append(f"{rel}: matched local denylist pattern '{pattern.pattern}'")

        if path.suffix.lower() == ".json":
            try:
                json.loads(text)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: invalid JSON ({exc})")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check repository hygiene, JSON validity, and PII safety.")
    parser.add_argument("--denylist", type=Path, default=None, help="Optional local denylist file (one regex per line).")
    args = parser.parse_args(argv)

    errors = check_repo(denylist_path=args.denylist)
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print("PASS: repository hygiene, JSON validity, dash, emoji, and generic PII checks clean.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
