# Changelog

All notable changes to this project will be documented in this file.

The format follows Keep a Changelog and Semantic Versioning.

## [0.1.0] - 2026-12-31

### Added
- Initial public release of `personal-voice-skill-kit`.
- Blank voice skill template bundle under `template/`.
- Installable zero-dependency Python package (`voice_skill_kit`) and `voice-kit` CLI.
- Configurable JSON voice profile schema with fictional default modes (`casual`, `boundary`, `executive`, `builder`).
- Deterministic anti-AI draft linter with em/en-dash bans, emoji caps, repeated-emoji warnings, brand isolation firewall, hard redlines, weak-phrasing checks, pressure-leak checks, plain-words audit, and casual text splitter.
- Timezone-aware local greeting clock supporting fixed UTC offsets and IANA timezones.
- Skill directory scaffolder (`voice-kit init`) and structural/PII auditor (`voice-kit audit-skill`).
- Standalone drop-in CLI wrapper (`scripts/validate_draft.py`).
- Fictional example profile and pass/fail sample drafts under `examples/fictional-founder-voice/`.
- Strict repository hygiene and privacy scanner (`scripts/check_repo.py`).
- Cross-OS GitHub Actions CI for Ubuntu (Python 3.11, 3.14) and Windows (Python 3.14).
