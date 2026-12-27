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

## Recommended third-party skills

External skills that pair with the skills in this repo. Linked, never copied. Criteria: **useful together**, **no overlapping roles**.

[jha0313/skills_repo](https://github.com/jha0313/skills_repo) (MIT):

| Skill | Role |
|---|---|
| `skills-lint` | Deterministic format checks. Plugs into CI via `--root` · `--json` · `--fail-on` |
| `codex-review` | Local gate. Delegate here when a review from another provider's model is needed |
| `pr-review-lite` | Remote gate. Runs on every PR in GitHub Actions |
| `into` | Restructures material into a reading order (skeleton) |
| `improve-token-efficiency` | Per-project token and cost totals from session logs |
| `ai-readiness-cartography` | Scores how agent-friendly a repo is |
| `chief-of-staff-lite` · `chief-recap` | Main → lead → worker session assignment and reporting. Use both; they read the same tracker |
| `workflow-orchestrator` | Coordinates and delegates everything. Conflicts with human-gated pipelines, so **left out of the setup script** |

- [anthropics/skills](https://github.com/anthropics/skills) — Anthropic's official skills

## Frequently used skills

Domain and general-purpose skills used often, not tied to this repo.

| Skill | Source | Use |
|---|---|---|
| `pstack` | [cursor/plugins](https://github.com/cursor/plugins) | Strict agent workflow, principles and review (plugin) |
| `cloudflare` | [cloudflare/skills](https://github.com/cloudflare/skills) | Workers · Agents SDK · MCP servers (Apache-2.0) |
| `marketing-skills` | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | SEO · copywriting · CRO · pricing · launch and more (plugin) |

### Install in one go

Everything installable with the skills CLI is installed globally by [`scripts/setup-external.sh`](scripts/setup-external.sh).

```bash
./scripts/setup-external.sh
```

`npx skills add` always fetches the latest. What is reproduced is **the same skill list, not the same versions.**

### Plugin setup

Plugins cannot be installed by script. Claude Code does not allow `enabledPlugins` · `extraKnownMarketplaces`
in a committed `.claude/settings.json`, so each person installs them.
The settings land in `~/.claude/settings.json` (global) or `.claude/settings.local.json` (gitignored).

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
└── tests/run_tests.py  # standard library only
```

Start a new skill by copying `skills/_template/`. Authoring rules: [CLAUDE.md](CLAUDE.md) (Korean). PR rules: [CONTRIBUTING.md](CONTRIBUTING.md) (Korean).

## Consistency check

```bash
python3 scripts/check_repo.py          # structure + lists + personal info
python3 scripts/check_repo.py --tests  # + each skill's tests/run_tests.py
```

CI runs it with `--tests` on every push and PR.

> The script only catches **structure and list mismatches**. Passing it does not mean the rules are followed —
> standard-library-only scripts, section layout, approval policy and the like are checked in review.

## License

[MIT](LICENSE)
