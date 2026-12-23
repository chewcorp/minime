# Local forge-equivalent preflight

Run this after `ready` and before opening or promoting a pull request. Reuse
the same gate; do not invent a second loop.

Discover the checks the forge will run from the repository's workflows,
documented commands and `AGENTS.md`. Run every required check that can run in
this environment. Pass each check as one command; do not join steps with
shell operators:

```sh
python3 "$GATE" <task> preflight --base "$BASE" --check '<local lint>' --check '<local test>'
```

`open` means those local checks passed on the current head. A nonzero exit
blocks opening, even when `ready` already printed `merge-ready`.

If a required check can run only on the hosted forge, name it and the exact
reason it cannot run here. Local checks must still pass:

```sh
python3 "$GATE" <task> preflight --base "$BASE" --check '<local test>' \
  --hosted-only '<name>: <exact reason>'
```

That prints `draft <name>: <exact reason>`. Open a draft pull request, wait
for the hosted check on that commit, then promote:

```sh
python3 "$GATE" <task> preflight --base "$BASE" --hosted-pass '<name>'
```

`--hosted-pass` requires the draft record from the current head commit. A
failed local rerun stays blocked until those checks pass again. A head or
accepted-scope change invalidates the recorded preflight with the rest of
the current-diff evidence. Rerun `review`, proof, approval, `ready` and
preflight on the new head.
