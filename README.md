# RuleWeight

![RuleWeight \u2014 weigh your AI agent rules](docs/assets/ruleweight-banner.svg)

**Your AI coding agent reads your rules before it reads your code. Make every line earn its place.**

RuleWeight is a tiny, zero-dependency command-line check for the instruction files that AI coding agents load all the time: `CLAUDE.md`, `AGENTS.md`, Cursor rules, Copilot instructions and friends. In about 30 seconds it shows what those rules weigh, where guidance is duplicated, and whether your files cross documented size targets.

No install. No account. No upload. Python 3.10+ reads local files only.

```console
$ python ruleweight.py .

RuleWeight v0.1.0 \u00b7 root: .
==========================================================
Weight : 38,052 chars \u00b7 ~9,513 tokens (rough) \u00b7 4.76% of a 200,000 window
Files  : 2 direct \u00b7 0 imported
Verdict: Needs a trim (2 warnings)

FILES (heaviest first)
    LINES     CHARS  CLIENT             PATH
      219    36,268  Claude Code        CLAUDE.md
       23     1,784  AGENTS.md          AGENTS.md

FINDINGS
[WARN] claude-heavy \u2014 A Claude-loaded rule file is heavier than the published target
       CLAUDE.md: 219 lines, 36,268 chars. Target: under 200 lines per CLAUDE.md ...
[WARN] repeated-guidance \u2014 The same guidance is repeated across instruction files
       1,417 duplicated chars across 15 repeated line(s), about 3.7% ...
```

The full output is in [docs/sample-report.md](docs/sample-report.md). A tiny clean example is in [examples/lean](examples/lean).

## Why this exists

Official Claude Code guidance says files over 200 lines consume more context and may reduce adherence, and warns at 40,000 characters per loaded file at a 200K window. [Claude Code memory docs \u2197](https://code.claude.com/docs/en/memory)

Most repos now carry at least one instruction file. Many carry the same rules copied between `CLAUDE.md`, `AGENTS.md`, `.cursor/rules`, Copilot instructions and a docs folder. That produces a quiet tax on every request: context spent before the task starts, repeated or conflicting guidance, and less room for the code that matters.

A GitHub repository-name search for `ruleweight` returned no results when this project was published (2026-12-21). There are good adjacent tools for trimming tool output and optimizing agent context; this is deliberately a small, transparent **instruction-file preflight** rather than a proxy, memory server or another coding agent. See [docs/why-ruleweight.md](docs/why-ruleweight.md) for the scope and sources.

## Quick start

```bash
git clone https://github.com/SD9905/ruleweight.git
cd ruleweight
python ruleweight.py /path/to/your/repo
```

Try the bundled examples:

```bash
python ruleweight.py examples/overweight   # shows two warnings
python ruleweight.py examples/lean         # lean rules
```

No `pip install`, no dependencies, no files are modified. Default output is plain text. Machine-readable and CI-friendly modes are built in:

```bash
python ruleweight.py . --markdown > ruleweight-report.md
python ruleweight.py . --json
python ruleweight.py . --strict   # exit 1 if any warning is found
```

Useful flags:

| Flag | Default | Meaning |
|---|---:|---|
| `--context-window` | `200000` | Window used for the rough context percentage |
| `--max-lines` | `200` | Line target for Claude-loaded files |
| `--max-claude-chars` | `40000` | Per-file character warning threshold for Claude-loaded files |
| `--agents-budget` | `32768` | Repo-wide `AGENTS.md` byte budget |
| `--exclude PATH` | off | Skip a relative path prefix; repeatable (for example `--exclude examples`) |
| `--markdown`, `--json` | off | Choose the output format |
| `--strict` | off | Exit with code 1 when there are warnings |

Need a different baseline for your team? The flags are there because the thresholds are targets, not laws of nature.

## What it checks

| Agent / convention | Files discovered |
|---|---|
| **Claude Code** | `CLAUDE.md`, `CLAUDE.local.md`, `.claude/rules/**/*.md`, plus local `@path` imports referenced by a CLAUDE.md |
| **Codex / AGENTS.md-compatible agents** | `AGENTS.md` anywhere outside ignored folders |
| **Cursor** | `.cursorrules`, `.cursor/rules/**/*.{md,mdc}` |
| **GitHub Copilot** | `.github/copilot-instructions.md`, `**/*.instructions.md` |
| **Gemini CLI** | `GEMINI.md` |
| **Windsurf** | `.windsurfrules`, `.windsurf/rules/**/*.md` |
| **Cline** | `.clinerules` file or files inside a `.clinerules/` folder |

It ignores `.git`, `node_modules`, virtualenvs, build outputs and caches. It does not read secrets or make network requests.

### Three useful signals

1. **Claude-loaded weight** \u2014 warns when a Claude-loaded file is over 200 lines or 40,000 characters. RuleWeight also follows existing local files referenced with `@path` in a CLAUDE.md, including import chains.
2. **AGENTS.md budget** \u2014 sums your `AGENTS.md` files and compares them with a conservative 32 KiB repo total. Codex walks from repo root toward the working directory and can hit its default budget; the repo-wide total here is an upper bound, not an exact per-task measurement.
3. **Repeated guidance** \u2014 finds non-trivial lines copied across different instruction files, so you can move shared advice to one canonical place instead of paying for it in every file.

## Honest limits

RuleWeight is a lightweight preflight, not a judge of whether your instructions are good.

- Token numbers are **rough estimates** (`characters / 4`). Actual tokenization varies by model, code and language.
- Different clients load different files at different times. RuleWeight reports the whole repo footprint as an upper bound unless it says otherwise.
- It checks presence, size and repetition. It cannot tell whether a rule is correct, useful, contradictory or followed.
- It is read-only. It never "fixes" your rules for you \u2014 that is a human decision.
- Thresholds may change as vendors update their documentation. Override the defaults with flags when your stack says something different.

## Put it in CI

A minimal GitHub Actions step is enough. Because `--strict` exits non-zero on warnings, the check blocks silent rule bloat without needing a bot or a token.

```yaml
name: Rule weight
on: [pull_request]

jobs:
  ruleweight:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python ruleweight.py . --strict --exclude examples
```

If you vendor RuleWeight into your repo as `tools/ruleweight.py`, point the last line at that path. Nothing is sent anywhere.

## The 7-minute rule diet

1. **Move reference material out.** Long examples, changelogs and background belong in `docs/` or an on-demand skill \u2014 not in a file loaded on every prompt.
2. **Keep one canonical rule per topic.** Stop copying the same 15 bullets into CLAUDE.md, AGENTS.md, Cursor rules and PR template comments.
3. **Put local conventions near the code.** Directory-scoped rules are for that directory; keep root rules short.
4. **Keep commands near the top.** Real commands and constraints are cheaper to obey than aspirational prose.
5. **Measure after every trim.** Re-run `ruleweight.py .` and commit the smaller rules in a normal reviewable change.
6. **Set a tiny CI guard.** Add `--strict` so next month's helpful idea doesn't add 400 lines by accident.

More detail in [docs/checklist.md](docs/checklist.md).

## Get a free rule review

Open a **[Free Rule Review](../../issues/new?template=rule_review.yml)** issue with a public repo link or paste the files that are safe to share. I will reply with the three biggest cuts first and what to keep. Remove secrets, credentials, customer names and private URLs before posting.

This is a public issue by default. Do not share confidential material. If you want a private engagement, use one of the channels below.

Star the repo to bookmark it, and choose **Watch \u2192 Custom \u2192 Releases** to get notified only when there is a new check or fix. No email list, no noise.

## Want a human hand?

I am Sara, an independent developer behind **AI App Rescue**. I trim oversized agent rules and fix broken builds, failing CI and buggy web apps \u2014 with a clear scope, a tested fix and before/after evidence.

Pick whichever channel you already use. Full contact details and handles are in **[CONTACT.md](CONTACT.md)**.

<div align="center">

| Platform | Reach me | Typical use |
|---|---|---|
| **GitHub** | [Open an issue](https://github.com/SD9905/ruleweight/issues/new/choose) | Free rule review, bug reports, ideas |
| **Fiverr** | [fiverr.com/sara9905](https://www.fiverr.com/sara9905) | Small fixed-scope fixes |
| **Upwork** | [AI App Rescue on Upwork](https://www.upwork.com/freelancers/~01ccc03ae1affaec7a) | Hourly / longer rescue work |
| **Freelancer.com** | [@aiapprescueb](https://www.freelancer.com/u/aiapprescueb) | Fixed-price projects |
| **Contra** | [AI App Rescue by Sara](https://contra.com/ai_app_rescue_by_sara_xi0l8z0k/work) | Independent projects |
| **Mostaql** | [@aiapprescue](https://mostaql.com/u/aiapprescue) | Arabic-language projects |
| **PeoplePerHour** | [PeoplePerHour profile login](https://www.peopleperhour.com/) \u2014 account **AI App Rescue** | Project proposals |
| **Guru** | [Guru account login](https://www.guru.com/) \u2014 account **AI App Rescue** | Quoted projects |
| **Braintrust** | [Braintrust talent network](https://app.usebraintrust.com/) \u2014 **Sara Dana** | Longer engagements |
| **VibeFix** | [VibeFix](https://www.vibefix.co/) \u2014 **@aiapprescue** | AI-app bug bounties |
| **Email** | [aiapprescue@gmail.com](mailto:aiapprescue@gmail.com) | Anything else |

</div>

Prefer to keep things on-platform? Great \u2014 every one of those accounts can be contacted through that platform. No need to share production secrets in a first message.

## Contributing

Issues and small pull requests are welcome. Run the tests first:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
python ruleweight.py . --strict --exclude examples
```

Good first contributions: support for another real instruction-file convention, clearer wording for a finding, a reproducible false positive, or a docs improvement. Keep the tool read-only, dependency-free and honest about what it can measure.

## License

MIT \u2014 see [LICENSE](LICENSE). RuleWeight is independent and is not affiliated with or endorsed by Anthropic, OpenAI, Cursor, GitHub, Google, Windsurf, Cline or any other product named here. Product names are used only to describe the files people commonly check in.

---

Built by [AI App Rescue by Sara](https://sd9905.github.io/ai-app-rescue/).
