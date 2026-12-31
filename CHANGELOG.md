# Changelog

All notable changes to this project will be documented in this file.

The format follows Keep a Changelog and Semantic Versioning.

## [0.1.1] - 2026-12-31

### Fixed
- Bundle template resources inside built wheels so init works after a non-editable install.
- Protect non-empty scaffold targets unless the caller passes --force.
- Escape display names for YAML values and reject newline or control-character injection.
- Validate integer caps, regex lists, and defaultMode values in voice configuration.
- Correct brand isolation boundaries, multi-match reporting, compound emoji counts, and punctuation-only word metrics.
- Expand skill auditing to references, voice-config.json, and additional PII patterns.
- Return concise CLI errors and reject UTC offsets outside the real-world range.

### Added
- Isolated wheel verification outside the repository checkout.
- Cross-platform CI hardening, repository privacy checks, template byte-parity checks, and regression coverage.
- Contributor Covenant 2.1 and LF line-ending attributes.
- PEP 639 metadata and a single-source package version.

## [0.1.0] - 2026-12-31

### Added
- Initial public release of personal-voice-skill-kit.
- Blank voice skill templates and an installable zero-dependency Python package.
- Configurable JSON voice profile schema with fictional default modes.
- Deterministic draft linter with punctuation, emoji, brand isolation, hard redline, weak phrasing, and pressure-leak checks.
- Timezone-aware local greeting clock supporting fixed UTC offsets and IANA timezones.
- Skill directory scaffolder and structural/PII auditor.
- Fictional example profile and pass/fail sample drafts.
- Repository hygiene and privacy scanner.
- Cross-platform GitHub Actions CI for Ubuntu and Windows.
