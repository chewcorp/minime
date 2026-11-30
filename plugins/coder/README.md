# minime-coder

The coder plugin of [minime](https://github.com/chewcorp/minime): a staged delivery loop (clarify, chart, build, prove, converge, land-learn, routed by `deliver`) with planner, researcher, implementor, reviewer, approver and advisor subagents. Install it from the minime marketplace; see [AGENTS.md](AGENTS.md) for layout, development and releases. History before October 2026 comes from chewcorp/kilo-mms.

opencode installs via minime's root `install.sh`:

```bash
git clone https://github.com/chewcorp/minime && minime/install.sh
```

When upgrading a coder-only OpenCode install from v0.2.3 or earlier, the
installer leaves the old `skills/goldfish-review/` directory beside
`skills/coder-goldfish-review/`. Inspect the old `SKILL.md` in your install
directory before removing it: remove only the old coder copy (which calls
`reviewer`). Keep the recruitment copy (which calls `agent-review`). If both
plugins are installed and the old path still holds coder's copy, reinstall
both plugins to restore recruitment's skill.

The loop uses portable [delivery gates](skills/deliver/references/gates.md)
(Git and Python 3.9+) and conditional [statechart/prototype investigations](skills/deliver/references/investigation.md).
See the [dogfood design and verification map](docs/delivery-gates.md) for the
ordering rules and rerunnable CLI checks. These gates check recorded evidence;
they do not replace independent review, forge checks, or human merging.

MIT License. See [LICENSE](LICENSE).
