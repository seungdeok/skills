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

Linked, never copied into this repo.

- [anthropics/skills](https://github.com/anthropics/skills) — Anthropic's official skills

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
