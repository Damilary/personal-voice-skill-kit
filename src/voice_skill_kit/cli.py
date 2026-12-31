"""Command-line interface for personal-voice-skill-kit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ._version import __version__
from .clock import get_local_clock
from .config import load_voice_config
from .linter import audit_plain_words, lint_draft, split_casual_text
from .scaffold import scaffold_voice_skill
from .skill_audit import audit_skill_directory


def _read_text_input(text_arg: str | None, file_arg: Path | None) -> str:
    if text_arg is not None:
        return text_arg
    if file_arg is not None:
        return file_arg.read_text(encoding="utf-8")
    return sys.stdin.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="voice-kit",
        description="Build, audit, and lint personal communication agent skills.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_clock = sub.add_parser("clock", help="Print local time and greeting for a configured timezone.")
    p_clock.add_argument("--tz", default="UTC", help="UTC offset (e.g. UTC+1, UTC-5) or IANA timezone.")
    p_clock.add_argument("--json", action="store_true", help="Output JSON.")

    p_lint = sub.add_parser("lint", help="Lint a drafted message against a voice config.")
    p_lint.add_argument("--config", type=Path, default=None, help="Path to voice-config.json.")
    p_lint.add_argument("--mode", default=None, help="Mode name defined in the voice config.")
    p_lint.add_argument("--channel", default=None, help="Channel name (e.g. chat, dm, email).")
    p_lint.add_argument("--allow-emdash", action="store_true", help="Permit em/en-dashes for formal prose.")
    p_lint.add_argument("--allow-brand-mention", action="store_true", help="Permit isolated brand mentions.")
    p_lint.add_argument("--plain-words", action="store_true", help="Include plain-words suggestions.")
    p_lint.add_argument("--text", default=None, help="Inline draft text.")
    p_lint.add_argument("--file", type=Path, default=None, help="Path to draft text file.")
    p_lint.add_argument("--json", action="store_true", help="Output JSON.")

    p_split = sub.add_parser("split", help="Split a long message into short chat bubbles.")
    p_split.add_argument("--max-words", type=int, default=18, help="Target max words per bubble.")
    p_split.add_argument("--text", default=None, help="Inline message text.")
    p_split.add_argument("--file", type=Path, default=None, help="Path to text file.")
    p_split.add_argument("--json", action="store_true", help="Output JSON.")

    p_init = sub.add_parser("init", help="Scaffold a blank voice skill folder from templates.")
    p_init.add_argument("--slug", required=True, help="Lowercase hyphenated skill folder name.")
    p_init.add_argument("--name", required=True, help="Human-readable display name for the voice skill.")
    p_init.add_argument("--tz", default="UTC", help="Default timezone offset or IANA name.")
    p_init.add_argument("--output-dir", type=Path, default=Path("."), help="Parent directory for the new skill.")
    p_init.add_argument("--force", action="store_true", help="Allow overwriting scaffold files in a non-empty target.")

    p_audit = sub.add_parser("audit-skill", help="Validate frontmatter, references, config, dashes, and PII.")
    p_audit.add_argument("--skill-dir", required=True, type=Path, help="Path to a voice skill directory.")

    args = parser.parse_args(argv)

    try:
        if args.command == "clock":
            info = get_local_clock(args.tz)
            if args.json:
                print(json.dumps(info, indent=2))
            else:
                print(
                    f"{info['day']} {info['date']} {info['time_12h']} "
                    f"({info['timezone']}) -> Greeting: {info['recommended_greeting']}"
                )
            return 0

        if args.command == "lint":
            config = load_voice_config(args.config)
            draft = _read_text_input(args.text, args.file)
            result = lint_draft(
                draft,
                mode=args.mode,
                channel=args.channel,
                config=config,
                allow_emdash=args.allow_emdash,
                allow_brand_mention=args.allow_brand_mention,
            )
            if args.plain_words:
                result["plainWordSuggestions"] = audit_plain_words(draft)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                metrics = result["metrics"]
                print(
                    f"[{result['status']}] mode={result['mode']} lines={metrics['lines']} "
                    f"words={metrics['words']} emojis={metrics['emojis']}"
                )
                for error in result["errors"]:
                    print(f"  ERROR [{error['rule']}]: {error['message']}")
                for warning in result["warnings"]:
                    print(f"  WARN  [{warning['rule']}]: {warning['message']}")
                for tip in result.get("plainWordSuggestions", []):
                    print(f"  TIP   [{tip['rule']}]: {tip['suggestion']}")
            return 0 if result["status"] == "PASS" else 1

        if args.command == "split":
            raw = _read_text_input(args.text, args.file)
            bubbles = split_casual_text(raw, max_words_per_bubble=args.max_words)
            if args.json:
                print(json.dumps(bubbles, indent=2))
            else:
                for bubble in bubbles:
                    print(bubble)
            return 0

        if args.command == "init":
            summary = scaffold_voice_skill(
                args.output_dir,
                skill_slug=args.slug,
                display_name=args.name,
                timezone_spec=args.tz,
                force=args.force,
            )
            print(json.dumps(summary, indent=2))
            return 0

        if args.command == "audit-skill":
            report = audit_skill_directory(args.skill_dir)
            print(json.dumps(report, indent=2))
            return 0 if report["valid"] else 1

    except (FileNotFoundError, FileExistsError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
