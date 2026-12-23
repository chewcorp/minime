# minime
A me flavoured development workflow

minime is a family of agent plugins, published as one marketplace that works across agent clients. Each plugin is developed and versioned in its own repo (`chewcorp/minime-<plugin>`) and vendored here on release under `plugins/<plugin>/`.

| Plugin | What it does |
|---|---|
| [`coder`](plugins/coder/) | Staged delivery loop: clarify, chart, build, prove, converge, land-learn, routed by `deliver`, with planner, researcher, implementor, reviewer, approver and advisor subagents. Source: [chewcorp/minime-coder](https://github.com/chewcorp/minime-coder). |
| [`agents`](plugins/agents/) | Recruit and onboard an agent like a new colleague: brief, role, routines, a TLC-checked chart for every wake, and a trial that shows each safeguard fires, routed by `recruit`, with a reviewer subagent. Source: [chewcorp/minime-agents](https://github.com/chewcorp/minime-agents). |
| [`server`](plugins/server/) | Turn a raw ask into a five-line rail card with `take-order`. Source: [chewcorp/minime-server](https://github.com/chewcorp/minime-server). |

## Requirements

- `coder`'s `deliver` and `agents`' `recruit` need Git and Python 3.9+.
- `agents`' `chart-duties` also needs Java and TLC 1.7.4. Set `TLA2TOOLS` to the path to `tla2tools.jar`; the skill passes `$TLA2TOOLS` to Java as the classpath.

## Install

| Client | Install | Gets |
|---|---|---|
| Claude Code | `/plugin marketplace add chewcorp/minime` then `/plugin install coder@minime` | skills, agents |
| Codex | `codex plugin marketplace add chewcorp/minime` then `codex plugin add coder@minime` | skills |
| GitHub Copilot CLI | `copilot plugin marketplace add chewcorp/minime` then `copilot plugin install coder@minime` | skills; agents untested |
| Cursor | Add `chewcorp/minime` as a team marketplace, then install `coder` | skills, agents |
| Factory Droid | `droid plugin marketplace add https://github.com/chewcorp/minime` then `droid plugin install coder@minime` | skills, droids |
| Grok Build | Add `chewcorp/minime` as a marketplace source, then install `coder` from `/marketplace` | skills, agents |
| Devin | `devin plugins install chewcorp/minime#plugins/coder` | skills, agents (CLI and Desktop only) |
| pi | `pi install git:github.com/chewcorp/minime` | skills |
| opencode | `git clone https://github.com/chewcorp/minime && minime/install.sh` (`--project` for one repo; name plugins to install only some) | skills, agents |
| skills CLI | `npx skills add chewcorp/minime` | skills only; does not install `deliver`'s six subagents (planner, researcher, implementor, reviewer, approver and advisor) or `recruit`'s `agent-review` subagent |
| Manual install | Copy the complete [coder skill directories](plugins/coder/skills/), preserving scripts and references. To run `deliver`, register the [coder agent definitions](plugins/coder/agents/) using the client's subagent setup. The client must support named subagents and be able to run Git and Python 3.9+. | skills, agents if configured |

For `agents` or `server`, swap `coder` for the plugin name in the plugin rows (for example `/plugin install agents@minime`, or `devin plugins install chewcorp/minime#plugins/agents`). `server` ships only the `take-order` skill. pi and `install.sh` install every plugin.

Installs are verified with Claude Code, Codex, Copilot CLI, pi, opencode and the skills CLI (with Claude Code). The other rows follow each client's documented plugin format and haven't been tried yet.

Start the coder loop by asking for it by name, or run `/deliver` (`/coder:deliver` in Claude Code). Start agents with `/recruit` (`/agents:recruit`).

### Clean up after a coder-only OpenCode upgrade

Update skills installed with the skills CLI using `npx skills update --project`
(or `npx skills update --global`). It only updates tracked skills. To install
the renamed coder skill, run `npx skills add chewcorp/minime --skill coder-goldfish-review`
(add `--global` for a global install). For an `install.sh` install, rerun the
installer with the same scope.

If a coder-only upgrade from v0.2.3 or earlier left `goldfish-review` behind,
remove it only if its `SKILL.md` calls `reviewer` (the old coder copy). Keep it if
it calls `agent-review` (the recruitment copy).

- Project skills CLI install: `npx skills remove goldfish-review --agent opencode`.
- Global install: `npx skills remove goldfish-review --agent opencode --global`.
- Legacy `install.sh --project` install: the CLI does not scan `.opencode/skills/`; remove the old coder directory there manually.

## Layout

- `.claude-plugin/marketplace.json` is the catalog read by Claude Code, Codex, Copilot CLI and Factory Droid. `.cursor-plugin/marketplace.json` (Cursor), `.grok-plugin/marketplace.json` (Grok Build) and the `pi.skills` list in `package.json` carry the same plugins. `tests/catalogs.py` fails when they drift.
- `package.json` lists each plugin's skills for pi.
- `install.sh` copies plugin skills and agents into opencode, which has no marketplace.
- `plugins/<plugin>/` is a vendored release. Don't edit it here; change the plugin repo, release, then vendor.

## Checks

Run both required checks with `bash scripts/check.sh`. It runs `python3 tests/catalogs.py` and `bash tests/vendor.sh`, reports both results even if the first fails, and installs anything those tests need. GitHub's `Test catalog parity` job runs `bash scripts/check.sh catalogs`; `Test vendor verifier` runs `bash scripts/check.sh vendor`.

## Vendoring a release

```bash
./vendor.sh coder v0.2.0                                 # from the minime-coder GitHub release
./vendor.sh coder ../minime-coder/dist/minime-coder-0.2.0.tar.gz   # from a local ./release.sh --build-only
```

Commit the result with the tag in the message and open a PR.

`coder` and `agents` are vendored automatically: their release workflows run `./vendor.sh` and open a marketplace PR. [`REVIEW.md`](REVIEW.md) tells Devin Review to skip vendored files and keep reviewing the marketplace's own files. The `.gitattributes` marker remains for review tools that honor it.

The release workflows publish the exact tarball under the marketplace release tag `<plugin>-v<version>` before opening or updating the PR. **Verify vendored plugins** runs `vendor.sh` from the PR's base commit and compares the PR's committed payload with that public asset. The workflow file itself comes from the PR, so review any PR that edits it. It fails if the asset is missing or differs, and needs no additional secret. Maintainers can also run `./vendor.sh --verify <plugin>` locally with GitHub CLI authentication.

To remove a plugin, delete its entire directory and remove its entries from the marketplace catalogs and `package.json`.
