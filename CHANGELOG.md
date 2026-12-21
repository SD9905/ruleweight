# Changelog

## 0.1.0 — 2026-12-21

First public release.

- One-command, read-only scan for common AI coding-agent instruction files.
- Claude-loaded line/character thresholds (200 lines, 40,000 chars by default).
- Local `@path` import following for CLAUDE.md, with cycle protection and repo-boundary checks.
- Repo-total AGENTS.md byte budget (32 KiB default).
- Duplicate-guidance detection across instruction files.
- Plain text, Markdown and JSON output; `--strict` for CI; `--exclude` for fixture folders.
- Zero runtime dependencies, Python 3.10+.
