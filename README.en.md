# skills

[한국어](README.md) | English

A collection of agent skills, installable both as a Claude Code plugin and with `npx skills add`.

## Install

```bash
# skills.sh
npx skills add seungdeok/skills

# Claude Code plugin
/plugin marketplace add seungdeok/skills
/plugin install seungdeok@skills
```

## Skills

| Skill | Description |
|---|---|
| [skill-audit](skills/skill-audit) | Audits a skill with deterministic checks, then semantic review, and grades it S/A/B/C/F |
| [gh-attach](skills/gh-attach) | Uploads images and videos to issues, PRs and comments with gh CLI `--attach`, after checking version, files and permissions |

## External skills

External skills in regular use. Linked, never copied. Rows with a **Pairs with** entry are used directly by a skill in this repo.

| Skill | Source | Use | Pairs with |
|---|---|---|---|
| `skills-lint` | [jha0313/skills_repo](https://github.com/jha0313/skills_repo) (MIT) | Deterministic format checks. Plugs into CI via `--root` · `--json` · `--fail-on` | Run first in `skill-audit` step 1 when installed |
| `codex-review` | 〃 | Local gate that delegates review to another provider's model (Codex) | |
| `pr-review-lite` | 〃 | Remote gate that runs on every PR in GitHub Actions | |
| `into` | 〃 | Restructures material into a reading order (skeleton) | |
| `improve-token-efficiency` | 〃 | Per-project token and cost totals from session logs | |
| `ai-readiness-cartography` | 〃 | Scores how agent-friendly a repo is | |
| `chief-of-staff-lite` · `chief-recap` | 〃 | Main → lead → worker session assignment and reporting. Use both; they read the same tracker | |
| `pstack` | [cursor/plugins](https://github.com/cursor/plugins) | Strict agent workflow, principles and review (plugin) | |
| `cloudflare` | [cloudflare/skills](https://github.com/cloudflare/skills) (Apache-2.0) | Workers · Agents SDK · MCP servers | |
| `marketing-skills` | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | SEO · copywriting · CRO · pricing · launch and more (plugin) | |

- [anthropics/skills](https://github.com/anthropics/skills) — Anthropic's official skills
- `workflow-orchestrator` (jha0313/skills_repo) only coordinates and delegates everything, which conflicts with human-gated pipelines. **Left out of the setup script.**

### Install in one go

[`scripts/setup-external.sh`](scripts/setup-external.sh) installs the skills above and the plugins (`pstack`, `marketing-skills`) at user scope.
Requires `npx` and the `claude` CLI.

```bash
./scripts/setup-external.sh
```

`npx skills add` always fetches the latest. What is reproduced is **the same skill list, not the same versions.**

### Installing plugins by hand

This repo does not commit plugin settings to `.claude/settings.json`. To install by hand instead of the script:

```
/plugin marketplace add cursor/plugins
/plugin install pstack@cursor-plugins

/plugin marketplace add coreyhaines31/marketingskills
/plugin install marketing-skills@marketingskills

# only if you also want Cloudflare's MCP servers (the script covers the skills)
/plugin marketplace add cloudflare/skills
/plugin install cloudflare@cloudflare
```

## Layout

```
skills/<skill-name>/
├── SKILL.md            # under 100 lines
├── references/         # detailed docs (read only when needed)
├── scripts/            # fixed behavior, calculations, validation
├── tests/run_tests.py  # standard library only
└── evals/cases.json    # 3+ eval cases (written before the instructions)
```

Start a new skill by copying `skills/_template/`. Authoring rules: [CLAUDE.md](CLAUDE.md) (Korean). PR rules: [CONTRIBUTING.md](CONTRIBUTING.md) (Korean).

## Consistency check

```bash
python3 scripts/check_repo.py          # structure + lists + personal info
python3 scripts/check_repo.py --tests  # + each skill's tests/run_tests.py
python3 scripts/test_check_repo.py      # regression tests for check_repo.py itself
python3 skills/skill-audit/scripts/check.py skills --fail-on major  # skill quality (rules 14, 15, ...)
```

CI runs it with `--tests` on every push and PR.

> The script only catches **structure and list mismatches**. Passing it does not mean the rules are followed —
> standard-library-only scripts, section layout, approval policy and the like are checked in review.

## License

[MIT](LICENSE)
