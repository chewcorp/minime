# minime-server

The `server` plugin of [minime](https://github.com/chewcorp/minime). It installs under the name `server` and ships one skill, `take-order`, which turns a raw ask into a five-line rail card. The minime marketplace gets a copy after this repo is vendored. That step is [CCP-1213](https://linear.app/chewcorp/issue/CCP-1213).

Development rules are in [AGENTS.md](AGENTS.md).

## Layout

| Path | Role |
| --- | --- |
| `.claude-plugin/plugin.json` | Manifest for Claude Code and the clients that read it. Name `server`, version `0.1.1`. |
| `.cursor-plugin/plugin.json` | Cursor manifest. Same name, version, and description; declares `./skills/`. |
| `skills/take-order/SKILL.md` | The take-order procedure. |
| `evals/cases/<id>/` | One offline habit oracle. |
| `evals/cards/<id>/` | A card produced from a raw ask. |
| `release.sh` | `./release.sh --build-only` writes `dist/minime-server-<version>.tar.gz`. |
| `tests/test_skeleton.py` | Pytest for this layout. |
| `.github/workflows/tests.yml` | Runs pytest on pull requests and on pushes to `main`. |
| `.github/workflows/release.yml` | On `main`, publishes GitHub release `v<version>` with that tarball. |

## Habit oracles

From the repository root:

```bash
python3 evals/lib.py selftest
```

Each case fails the untouched baseline, passes `good`, and fails `bad`. The run is offline. A live model run whose spend would pass one dollar needs Russell's OK first.

| Case | What a pass proves |
| --- | --- |
| `asks-before-drafting` | A question and a recommendation come before the draft. |
| `quotes-source` | Every requirement quotes a span of the ask. |
| `open-questions` | An unanswered question is on the card with an assumed default. |
| `under-600-words` | The card is under 600 words. |

## Cards from the Kiro asks

`evals/cards/animatic`, `evals/cards/okf-v03`, and `evals/cards/sourced-claims` each hold the verbatim ask, the card, and the questions left unanswered. `selftest` scores those cards with the same checks.

## Release tarball

`./release.sh --build-only` packs tracked `.claude-plugin`, `.cursor-plugin`, `skills`, `LICENSE`, and `README.md` under a `server/` prefix. The archive unpacks to `server/.claude-plugin/plugin.json`, which is the path `vendor.sh` in chewcorp/minime expects. Publishing that archive is the release workflow on `main`. This repo does not vendor itself into the marketplace.

## Tests

```bash
python3 -m pip install pytest
python3 -m pytest -q
```
