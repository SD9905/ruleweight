# Why RuleWeight exists

## The problem in one paragraph

AI coding agents now read project instructions before they read your code. That is useful — until the instruction set grows into a second codebase. Rules get appended after every incident, copied between `CLAUDE.md`, `AGENTS.md`, Cursor rules, Copilot instructions and subdirectory files. Nobody notices the cost because nothing breaks. The model just gets a little less room, and a little less attention, for the task in front of it.

## What vendors and users are already reporting

- The **Claude Code memory documentation** recommends targeting **under 200 lines** per `CLAUDE.md`, saying files over that length consume more context and may reduce adherence. It also says that at a 200K context window a warning appears at **40,000 characters** per loaded file and when files below that size add up past a combined limit. RuleWeight uses 200 lines and 40,000 chars as default *warning* thresholds. [Source](https://code.claude.com/docs/en/memory)
- A reported **Apache Zeppelin** issue describes the `AGENTS.md` chain exceeding the **32 KiB budget** applied by Codex CLI by default, and notes that the tail is what gets dropped when a merge hits the limit. The exact budget is configurable; RuleWeight uses 32 KiB as a conservative default and calls its repo-wide total an upper bound. [Issue](https://issues.apache.org/jira/browse/ZEPPELIN-6653)
- Context-engineering write-ups and tools are increasingly about context **quality and selection**, not just window size. Many teams have a memory file much bigger than their actual product requirements. [One practitioner write-up](https://raw.githubusercontent.com/rodrigorjsf/agent-engineering-toolkit/refs/heads/development/docs/context-engineering/agents-md-is-a-liability-paddo.md)

The exact numbers may change as vendors ship new loading behaviour. **Treat the defaults as smoke alarms, not universal laws.** Every threshold is a CLI flag so you can match your setup.

## The gap RuleWeight targets

Searching GitHub on 2026-12-21 for a repository named `ruleweight` returned no results. A repository search for the narrow phrase `CLAUDE.md context window analyzer` also returned no matches. Adjacent categories are active:

- context-diet and token-saving tools trim **tool output or sessions**;
- `dotenv-linter` and env checkers validate **runtime configuration**;
- security checklist repos focus on **app vulnerabilities**;
- agent "doctor" tools usually inspect **MCP or config health**.

`RuleWeight` does one deliberately small job: inventory the **checked-in instruction files that already sit in the context path**, show their footprint, follow CLAUDE.md imports, and find duplicated guidance. It is a preflight that takes seconds to run and has no backend, API key, model call or telemetry. There are not zero adjacent tools — that would be a strange claim in a fast-moving space — but this specific, transparent check is small and easy to adopt.

## Who it is for

- someone wondering why a 200-line `CLAUDE.md` felt lighter than a 2,000-line one;
- a team with six AI tools and no single source of truth for project rules;
- an agency or indie developer onboarding a new repo where nobody remembers which instructions are loaded;
- anyone who wants a cheap CI check that stops instruction files from growing unnoticed.

## What success looks like

1. Run the CLI before you edit a prompt file.
2. Move reference material out of always-loaded rules and link it on demand.
3. Make one place canonical for each rule.
4. Add `--strict --exclude examples` to CI so regressions get caught.
5. If you are stuck, open a public rule-review issue for a second pair of eyes.

If the check helps, star or watch the repo for new checks and fixes. If your real problem is a broken deploy or a bug in an AI-built app, the [contact routes](../CONTACT.md) are for you.
