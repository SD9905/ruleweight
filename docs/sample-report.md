# RuleWeight report

**Verdict:** Needs a trim (2 warnings)  
**Weight:** 38,052 chars · ~9,513 tokens (chars / 4, rough) · 4.76% of a 200,000 window  
**Files:** 2 direct + 0 imported

## Files

| Lines | Chars | Client | Path |
|---:|---:|---|---|
| 219 | 36,268 | Claude Code | `CLAUDE.md` |
| 23 | 1,784 | AGENTS.md | `AGENTS.md` |

## Findings

### WARN: A Claude-loaded rule file is heavier than the published target

CLAUDE.md: 219 lines, 36,268 chars. Target: under 200 lines per CLAUDE.md and under 40,000 chars per file at a 200K context window.

### WARN: The same guidance is repeated across instruction files

1,417 duplicated chars across 15 repeated line(s), about 3.7% of the discovered rule text. Top repeats: "- Run lint, type checks, and the relevant test suite after the final edit instea" (2 files); "- Use the project package manager and lockfile; do not switch package managers h" (2 files); "- Ask before changing database schemas, authentication rules, payment code, or d" (2 files)

## What to do next

- Move long examples and background into docs/ and reference them only when needed.
- Keep one canonical instruction file per directory or client; link instead of copying.
- Put task-specific procedures in an on-demand skill or workflow, not always-on rules.
- Re-run with `--strict` in CI to keep the rule set from growing back.

_Token counts are rough estimates, not billing advice._
