# personal-voice-skill-kit

Version 0.1.1.

A zero-dependency framework, blank skill template, and deterministic anti-AI draft linter for building a personal or founder communication skill from your own writing.

No private voice data is included. Keep real message exports and calibration pairs in a private local directory. This repository provides the reusable structure, templates, and automated checks.

## Why this exists

Generic drafting tools can produce stiff greetings, excessive punctuation, padded boundaries, and repetitive assistant filler. This project turns writing preferences into concrete, testable guardrails instead of vague instructions such as "sound natural."

The engine is separated from private voice data. It includes a blank template, configurable JSON modes, a timezone-aware clock, and a deterministic Python linter.

## Workflow

1. Scaffold a new skill with voice-kit init.
2. Add private calibration material to the generated files on your own machine.
3. Check the local time with voice-kit clock.
4. Draft in the selected mode.
5. Run voice-kit lint and review the result manually.

## What is included

- template/: blank skill skeleton and reference templates, also bundled in built wheels.
- src/voice_skill_kit/: installable standard-library-only Python package.
- clock.py: fixed UTC offsets and IANA timezone clock helper.
- config.py: JSON voice profile schema with configurable modes, line and word caps, emoji caps, banned phrases, isolated brand terms, and hard redlines.
- linter.py: deterministic dash, cliché, assistant-filler, opener, brand, weak-phrasing, pressure-leak, emoji, question, and exclamation checks.
- scaffold.py: creates a private skill folder from packaged templates and refuses non-empty targets unless --force is passed.
- skill_audit.py: checks flat frontmatter, references, configuration, dash bans, and common PII patterns.
- scripts/validate_draft.py: thin repository wrapper for the installed package. It is not a standalone copy-and-run script.
- scripts/check_repo.py: repository privacy, attribution, packaging, and template-parity scanner.
- scripts/verify_wheel.py: installs and tests a wheel in a temporary environment outside the checkout.
- examples/fictional-founder-voice/: fictional config and sample drafts.

## Quickstart

Install the package from a checkout with:

**python -m pip install .**

Then use the CLI:

- **voice-kit clock --tz UTC-5**
- **voice-kit init --slug my-voice --name "Sample Founder" --output-dir ./private-skills**
- **voice-kit lint --config ./private-skills/my-voice/voice-config.json --mode boundary --text "The draft to check."**
- **voice-kit audit-skill --skill-dir ./private-skills/my-voice**

A non-empty target directory is protected. Pass **--force** to overwrite scaffold files intentionally. The command does not remove unrelated files from that directory.

To run the repository wrapper at scripts/validate_draft.py, install personal-voice-skill-kit first. For an installed command, prefer voice-kit lint or python -m voice_skill_kit lint directly.

## Configuration behavior

Top-level settings inherit the package defaults. A user-provided modes object replaces DEFAULT_CONFIG["modes"] wholesale. Individual mode objects are not deep-merged, so include every setting needed by each custom mode.

Regex rules and numeric caps are validated when the configuration is loaded. Invalid regex syntax, boolean values used as integer caps, and unknown defaultMode names fail closed with a ValueError.

## Privacy boundary

Keep personal message exports, names, phone numbers, email addresses, and real calibration pairs in a private directory that is never committed to a public repository. Review your generated skill before sharing it. Run python scripts/check_repo.py before opening a pull request.

## Tests and hygiene checks

Run source-mode tests with:

**VOICE_KIT_TEST_SRC=1 python -m unittest discover -s tests -v**

Run repository checks with:

**python scripts/check_repo.py**

Build and verify a wheel outside the checkout with:

**python -m build --wheel --outdir dist**

**python scripts/verify_wheel.py**

The wheel verification creates a fresh virtual environment, installs the wheel without runtime dependencies, checks pip metadata, runs a copied test and example fixture outside the checkout, and smoke-tests each CLI command.

## Origin and attribution

Created and maintained by Veloce Creative:
https://github.com/veloce-creative

Licensed under the MIT License. See LICENSE and NOTICE for attribution details.
