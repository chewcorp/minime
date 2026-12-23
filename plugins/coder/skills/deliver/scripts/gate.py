#!/usr/bin/env python3
"""Portable delivery bookkeeping gates, not a security boundary for the agent."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import tempfile


RESULTS = {"pass", "fail", "unproven"}


class DefaultBaseNeeded(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], text=True, stderr=subprocess.PIPE).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def review_token(state):
    canonical = json.dumps([state["scope"], state["base_tree"]], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def scope(work):
    acceptance = work / "acceptance.md"
    text = acceptance.read_text(encoding="utf-8")
    require("[TK]" not in text, "acceptance still has [TK] values")
    outcomes = re.findall(r"^\|\s*(O[1-9][0-9]*)\s*\|", text, re.MULTILINE)
    require(outcomes and len(outcomes) == len(set(outcomes)), "acceptance needs unique outcome table IDs")
    tickets = work / "tickets.md"
    if tickets.exists():
        headings = [line for line in tickets.read_text(encoding="utf-8").splitlines()
                    if line.lstrip().startswith("#")]
        require(headings, "tickets.md needs a ticket heading like '## T1'")
        require(all(re.fullmatch(r"## T[1-9][0-9]*", heading) for heading in headings),
                "tickets.md headings must be standalone '## T1' lines")
        ids = [heading[3:] for heading in headings]
        require(len(ids) == len(set(ids)), "tickets.md needs unique ticket headings")
        ids.sort()
    else:
        ids = ["T1"]
    return {"acceptance": digest(acceptance), "tickets": digest(tickets) if tickets.exists() else None}, outcomes, ids


def initial(work, rounds=0):
    fingerprints, outcomes, tickets = scope(work)
    return {"version": 1, "scope": fingerprints, "outcomes": outcomes,
            "tickets": dict.fromkeys(tickets, False), "rounds": rounds,
            "phase": "build", "tree": None, "evidence": {}}


def load(path):
    state = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(state, dict) and state.get("version") == 1, "invalid gate state version")
    require(type(state.get("rounds")) is int and state["rounds"] >= 0, "invalid round counter")
    require(state.get("phase") in {"build", "review", "repair"}, "invalid phase")
    require(isinstance(state.get("scope"), dict), "invalid scope")
    require(isinstance(state.get("outcomes"), list) and state["outcomes"], "invalid outcomes")
    require(isinstance(state.get("tickets"), dict) and state["tickets"]
            and all(type(v) is bool for v in state["tickets"].values()), "invalid tickets")
    require(isinstance(state.get("evidence"), dict), "invalid evidence")
    require(state.get("tree") is None or re.fullmatch(r"[0-9a-f]{40,64}", state["tree"]), "invalid tree")
    if "requester" in state:
        require(state["requester"] in {"bot", "human"}, "invalid requester")
    return state


@contextmanager
def locked(work):
    lock = work / "gate.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("gate lock exists; wait for its owner, or confirm it stopped before removing the lock") from None
    try:
        yield
    finally:
        lock.rmdir()


def save(path, state):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        name = stream.name
        json.dump(state, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def clean_tree():
    require(not git("status", "--porcelain", "--untracked-files=normal"), "a clean committed worktree is required")
    return git("rev-parse", "HEAD^{tree}")


def _group_killable():
    return hasattr(os, "killpg") and hasattr(os, "setsid")


def _taskkill():
    # A bare name is resolved from the process working directory before System32.
    root = os.environ.get("SystemRoot", r"C:\Windows")
    return root.rstrip("\\/") + "\\System32\\taskkill.exe"


def _stop_probe(probe):
    if _group_killable():
        try:
            os.killpg(probe.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        try:
            subprocess.run([_taskkill(), "/F", "/T", "/PID", str(probe.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=2, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            probe.kill()
        except OSError:
            pass
    # SIGKILL can still be pending when kill() returns. Reap before the
    # Popen object is discarded, or Python warns that it is still running.
    try:
        probe.wait(timeout=1)
    except subprocess.TimeoutExpired:
        pass


def probe_origin_head():
    # A captured pipe stays open while a transport child lives. Windows then
    # blocks in the reader until that child exits, past the deadline.
    args = ("git", "ls-remote", "--symref", "origin", "HEAD")
    stdout = tempfile.TemporaryFile()
    stderr = tempfile.TemporaryFile()
    probe = None
    try:
        popen_kwargs = {"stdout": stdout, "stderr": stderr}
        if _group_killable():
            popen_kwargs["start_new_session"] = True
        probe = subprocess.Popen(args, **popen_kwargs)
        try:
            returncode = probe.wait(timeout=2)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            _stop_probe(probe)
            raise
        if returncode:
            raise subprocess.CalledProcessError(returncode, args)
        stdout.seek(0)
        return stdout.read().decode("utf-8", "replace").strip()
    finally:
        if probe is not None and probe.poll() is None:
            _stop_probe(probe)
        # Windows TemporaryFile unlinks its name on close. A transport that
        # still holds the handle makes that raise, which would hide the timeout.
        for stream in (stdout, stderr):
            try:
                stream.close()
            except OSError:
                pass


def default_base(tracking=None, task=None):
    if not tracking and "origin" in git("remote").splitlines():
        try:
            advertised = probe_origin_head()
        except subprocess.TimeoutExpired:
            raise ValueError("timed out looking up origin's default branch; pass --base") from None
        except subprocess.CalledProcessError:
            raise ValueError("cannot contact origin to find its default branch; pass --base") from None
        match = re.search(r"^ref: refs/heads/([^\t]+)\tHEAD$", advertised, re.MULTILINE)
        if match:
            tracking = f"refs/remotes/origin/{match[1]}"
    if tracking and tracking.startswith("refs/remotes/origin/"):
        name = tracking.removeprefix("refs/remotes/origin/")
        if name == task:
            raise ValueError("the default branch cannot be a task branch")
        candidates = (tracking, f"refs/heads/{name}")
        error = f"cannot resolve origin's default branch {name}; pass --base"
    else:
        candidates = ("refs/heads/main", "refs/heads/master")
        error = "cannot find a default branch; pass --base"
    for ref in candidates:
        try:
            return git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
        except subprocess.CalledProcessError:
            pass
    raise ValueError(error)


def diff_base_tree(args):
    if args.base is not None:
        base_commit = git("rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
    elif args.origin_head:
        base_commit = default_base(args.origin_head, args.task)
    elif args.default_base_commit is not None:
        base_commit = args.default_base_commit
    else:
        raise DefaultBaseNeeded
    merge_base = git("merge-base", base_commit, "HEAD")
    return git("rev-parse", f"{merge_base}^{{tree}}")


def current(state, tree, base_tree):
    require(state["phase"] == "review" and state["tree"] == tree,
            "missing current review; use the admitted repair path for content changes")
    require(state.get("base_tree") == base_tree, "review diff base changed; rerun review and evidence")


def required(state, approvals=True):
    keys = ["review:all"] + [f"independent:{o}" for o in state["outcomes"]]
    if approvals:
        keys += [f"approval:{o}" for o in state["outcomes"]]
    return keys


def evidence_passes(state, work, approvals=True):
    for key in required(state, approvals):
        row = state["evidence"].get(key)
        require(isinstance(row, dict), f"missing evidence: {key}")
        require(row.get("tree") == state["tree"] and row.get("result") == "pass", f"non-passing evidence: {key}")
        require(row.get("scope") == review_token(state), f"non-current scope or diff evidence: {key}")
        require(row.get("base_tree") == state["base_tree"], f"non-current diff base evidence: {key}")
        report = (work / row["report"]).resolve()
        require(report.is_relative_to(work.resolve()) and report.is_file(), f"missing report: {key}")
        require(digest(report) == row["digest"], f"changed report: {key}; rerun and record its results")


def report_path(work, name):
    report = Path(name).resolve()
    require(report.is_relative_to(work.resolve()) and report.is_file() and report.stat().st_size > 0,
            "report must be a nonempty file inside the task folder")
    require(report.name != "gate.json", "gate state is not an evidence report")
    return report


def legacy_rounds(work):
    rounds = 0
    for folder in (work, work.parent.parent / ".kilo/run" / work.name):
        legacy = folder / "review-round"
        if legacy.exists():
            count = int(legacy.read_text().strip())
            require(count >= 0, "invalid legacy review-round; resolve with the human")
            rounds = max(rounds, count)
    return rounds


def run(args, work):
    path = work / "gate.json"
    if args.command == "init":
        require(not path.exists(), "gate state already exists; never reset it to retry")
        state = initial(work, legacy_rounds(work))
        output = "initialized"
    else:
        state = load(path)
        rounds = legacy_rounds(work)
        if rounds > state["rounds"]:
            state["rounds"] = rounds
            save(path, state)
        if args.command == "scope":
            report_path(work, args.ruling)
            require(scope(work)[0] != state["scope"], "scope is unchanged")
            state = initial(work, state["rounds"])
            output = "scope accepted; repair counter preserved"
        else:
            fingerprints, outcomes, tickets = scope(work)
            require(fingerprints == state["scope"] and outcomes == state["outcomes"]
                    and set(tickets) == set(state["tickets"]), "accepted scope changed; stop for a human ruling")
            try:
                output = advance(args, work, state)
            except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError):
                if args.command == "preflight":
                    save(path, state)
                raise
    if args.command not in {"next", "ready"}:
        save(path, state)
    return output


def parse_hosted_only(value):
    name, separator, reason = value.partition(":")
    name, reason = name.strip(), reason.strip()
    require(separator and name and reason, "hosted-only check needs an exact reason: NAME: reason")
    return name, reason


def has_active_shell_syntax(command):
    quote = None
    escaped = False
    index = 0
    operators = ("&&", "||", "|&", ">>", "<<", "|", ";", "&", ">", "<")
    while index < len(command):
        char = command[index]
        if escaped:
            escaped = False
            index += 1
            continue
        if quote == "'":
            if char == "'":
                quote = None
            index += 1
            continue
        if char == "\\" and quote != "'":
            escaped = True
            index += 1
            continue
        if quote == '"':
            if char == '"':
                quote = None
            elif char == "`" or command.startswith("$(", index):
                return True
            index += 1
            continue
        if char in "'\"":
            quote = char
            index += 1
            continue
        if char == "`" or command.startswith("$(", index):
            return True
        if any(command.startswith(operator, index) for operator in operators):
            return True
        index += 1
    return False


def run_local_check(command):
    require(not has_active_shell_syntax(command),
            "local check must be one command without shell operators; pass each command with its own --check")
    parts = shlex.split(command)
    require(parts, "local check command is empty")
    result = subprocess.run(parts, text=True, capture_output=True)
    return result.returncode, (result.stdout + result.stderr).strip()


def preflight_decision(record):
    failed = [row for row in record["local"] if row["result"] != "pass"]
    require(not failed, "local check failed: " + "; ".join(
        f"{row['command']} (exit {row['exit']})" for row in failed))
    pending = [row for row in record["hosted"] if row["result"] != "pass"]
    if pending:
        return "draft " + "; ".join(f"{row['name']}: {row['reason']}" for row in pending)
    return "open"


def run_preflight(args, work, state, tree, base_tree):
    token = review_token(state)
    head = git("rev-parse", "HEAD")
    record = state.get("preflight")
    current_record = (
        isinstance(record, dict)
        and record.get("tree") == tree
        and record.get("base_tree") == base_tree
        and record.get("scope") == token
        and record.get("head") == head
    )
    if args.hosted_pass:
        require(current_record, "missing current preflight; rerun local checks on this head")
        failed = [row for row in record["local"] if row["result"] != "pass"]
        require(not failed, "local check failed: " + "; ".join(
            f"{row['command']} (exit {row['exit']})" for row in failed))
        names = {row["name"] for row in record["hosted"]}
        for name in args.hosted_pass:
            require(name in names, f"unknown hosted-only check: {name}")
        for row in record["hosted"]:
            if row["name"] in args.hosted_pass:
                row["result"] = "pass"
        decision = preflight_decision(record)
        write_preflight_report(work, record, decision)
        return decision

    require(args.check or args.hosted_only, "preflight needs a local --check or a --hosted-only check")
    state.pop("preflight", None)
    local = []
    for command in args.check:
        code, output = run_local_check(command)
        local.append({
            "command": command,
            "exit": code,
            "result": "pass" if code == 0 else "fail",
            "output": output[:500],
        })
    hosted = []
    seen = set()
    for value in args.hosted_only:
        name, reason = parse_hosted_only(value)
        require(name not in seen, f"duplicate hosted-only check: {name}")
        seen.add(name)
        hosted.append({"name": name, "reason": reason, "result": "pending"})
    record = {
        "scope": token, "tree": tree, "base_tree": base_tree, "head": head,
        "local": local, "hosted": hosted,
    }
    try:
        require(clean_tree() == tree, "preflight check changed the worktree; rerun on a clean committed tree")
        state["preflight"] = record
        decision = preflight_decision(record)
    except ValueError:
        write_preflight_report(work, record, "blocked")
        raise
    write_preflight_report(work, record, decision)
    return decision


def write_preflight_report(work, record, decision):
    lines = [f"decision: {decision}", f"tree: {record['tree']}"]
    for row in record["local"]:
        lines.append(f"local {row['result']}: {row['command']} (exit {row['exit']})")
        if row.get("output"):
            lines.append(row["output"])
    for row in record["hosted"]:
        lines.append(f"hosted {row['result']}: {row['name']}: {row['reason']}")
    (work / "preflight.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def repair_label(state):
    if state.get("requester") == "human":
        return "human repair"
    return f"repair round {state['rounds']}"


def advance(args, work, state):
    command = args.command
    if command == "done":
        require(args.ticket in state["tickets"], "unknown ticket")
        if state["phase"] == "repair":
            clean_tree()
            state["phase"] = "build"
        state["tickets"][args.ticket] = True
        return f"done {args.ticket}"
    if command == "next":
        if state["phase"] == "repair":
            return "repair"
        if not all(state["tickets"].values()):
            return "build"
        if state["phase"] == "build":
            return "converge"
    if command == "fix":
        require(args.reason.strip(), "a verified blocker reason is required")
        if state["phase"] == "repair":
            return repair_label(state)
        tree = clean_tree()
        require(state["phase"] == "review", "review must start before repair admission")
        require(state["tree"] == tree, "content changed before repair admission; stop for human triage")
        current(state, tree, diff_base_tree(args))
        if args.by == "human":
            state.update(phase="repair", evidence={}, requester="human")
            state.pop("preflight", None)
        else:
            cap = os.environ.get("MINIME_BOT_REPAIR_CAP", "3")
            require(re.fullmatch(r"[0-9]+", cap), "MINIME_BOT_REPAIR_CAP must be a non-negative integer")
            require(state["rounds"] < int(cap), f"repair cap reached ({cap}); hand unresolved blocker to human")
            state.update(phase="repair", rounds=state["rounds"] + 1, evidence={}, requester="bot")
            state.pop("preflight", None)
        state["reason"] = args.reason
        return repair_label(state)
    tree = clean_tree()
    base_tree = diff_base_tree(args)
    if command == "review":
        require(all(state["tickets"].values()), "unfinished tickets; continue build")
        if state["phase"] == "review":
            require(state["tree"] == tree, "content changed without repair admission; stop and triage")
        if state["phase"] != "review" or state.get("base_tree") != base_tree:
            state.update(phase="review", tree=tree, base_tree=base_tree, evidence={})
            state.pop("preflight", None)
        output = f"review {review_token(state)} {tree}"
        return f"{output} {base_tree}" if args.base is not None else output
    if command == "next":
        try:
            current(state, tree, base_tree)
            evidence_passes(state, work)
        except (ValueError, OSError, KeyError, TypeError):
            return "converge"
        return "land-learn"
    current(state, tree, base_tree)
    if command == "preflight":
        evidence_passes(state, work)
        return run_preflight(args, work, state, tree, base_tree)
    if command == "record":
        require(args.base_tree is None or args.base_tree == base_tree,
                "evidence diff base differs from current diff; rerun the check")
        require(args.scope == review_token(state), "evidence scope or diff differs from the captured review; rerun the check")
        require(args.tree == tree, "evidence tree differs from current tree; rerun the check")
        require(args.outcome == "all" if args.kind == "review" else args.outcome in state["outcomes"], "unknown evidence outcome")
        if args.kind == "approval" and args.result == "pass":
            evidence_passes(state, work, approvals=False)
        report = report_path(work, args.report)
        if args.kind != "approval":
            for key in required(state):
                if key.startswith("approval:"):
                    state["evidence"].pop(key, None)
        state["evidence"][f"{args.kind}:{args.outcome}"] = {
            "scope": args.scope, "tree": tree, "base_tree": base_tree, "result": args.result,
            "report": str(report.relative_to(work.resolve())), "digest": digest(report)}
        return f"recorded {args.kind}:{args.outcome} {args.result}"
    evidence_passes(state, work)
    return "merge-ready"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", help="current task branch, in kebab-case")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    for name in ("review", "ready", "next"):
        commands.add_parser(name).add_argument("--base", help="base ref; defaults to the repository's default branch")
    preflight = commands.add_parser("preflight")
    preflight.add_argument("--base", help="base ref; defaults to the repository's default branch")
    preflight.add_argument("--check", action="append", default=[],
                           help="local forge-equivalent command; repeat for each check")
    preflight.add_argument("--hosted-only", action="append", default=[], dest="hosted_only",
                           help="hosted-only check as NAME: exact reason it cannot run locally")
    preflight.add_argument("--hosted-pass", action="append", default=[], dest="hosted_pass",
                           help="hosted-only check that has now passed; promotes a draft")
    commands.add_parser("done").add_argument("ticket")
    fix = commands.add_parser("fix")
    fix.add_argument("--base", help="base ref; defaults to the repository's default branch")
    fix.add_argument("reason")
    fix.add_argument("--by", choices=("bot", "human"), default="bot")
    commands.add_parser("scope").add_argument("--ruling", required=True)
    record = commands.add_parser("record")
    record.add_argument("kind", choices=("review", "independent", "approval"))
    record.add_argument("outcome")
    record.add_argument("result", choices=sorted(RESULTS))
    record.add_argument("--tree", required=True, help="tree captured BEFORE running the check")
    record.add_argument("--base", help="base ref; defaults to the repository's default branch")
    record.add_argument("--base-tree", help="merge-base tree captured BEFORE running the check")
    record.add_argument("--scope", required=True, help="review token captured BEFORE running the check")
    record.add_argument("--report", required=True, help="completed immutable report in the task folder")
    args = parser.parse_args()
    try:
        require(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.task), "task must be kebab-case")
        root = Path(git("rev-parse", "--show-toplevel"))
        os.chdir(root)
        require(args.task not in {"main", "master"}, "switch to the task branch first")
        default = subprocess.run(["git", "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"], text=True, capture_output=True)
        args.origin_head = default.stdout.strip()
        require(args.origin_head != f"refs/remotes/origin/{args.task}", "the default branch cannot be a task branch")
        work = root / ".minime" / args.task
        require(work.resolve().is_relative_to(root.resolve()) and work.is_dir(), "task folder must exist inside the repository")
        args.default_base_commit = None
        while True:
            try:
                with locked(work):
                    require(git("branch", "--show-current") == args.task, "switch to the task branch first")
                    print(run(args, work))
                break
            except DefaultBaseNeeded:
                args.default_base_commit = default_base(task=args.task)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print(f"gate: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
