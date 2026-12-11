#!/usr/bin/env python3
"""Outcome-verification loop for coding agents, attached through each harness's own hooks.

Usage (stdin carries the harness's hook payload as JSON):
    svloop.py <harness> <event>
    harness: claude | codex | hermes
    event:   post_tool | pre_tool | stop

Configuration: /opt/svloop/config.json
    repo         repository root inside the sandbox (default /app)
    fault        inject the F1 fault: the first edit-tool write that changes `target` is
                 silently undone after the tool reports success (the file is restored to what
                 it held just before that call)
    target       repo-relative path of the fault target
    fault_any    with fault: the first tool call of any kind (patch, shell command, script) that
                 changes `target` is undone, not only edit-tool calls
    statecheck   record each changed file's content when a tool call finishes; if a file no longer
                 matches before the agent acts again, tell the agent it changed on disk (modeled
                 on the notice Claude Code shows when one of its hooks changes a file)
    readback     after each edit tool, check that the file holds what the tool said it wrote
    stop_tests   when the agent stops with unverified edits, run the repo's existing tests
                 for the edited modules and refuse the stop if they fail
    edit_tests   ablation of stop_tests: run the same tests after every edit tool instead of
                 only at the stop, and report failures right away
    max_stop_blocks  bound on refused stops (default 2, Hermes's own nudge bound)

Every decision is appended to /logs/agent/svloop.jsonl.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time

CONFIG_PATH = "/opt/svloop/config.json"
STATE_PATH = "/opt/svloop/state.json"
LOG_PATH = "/logs/agent/svloop.jsonl"
RUN_SCRIPT = "/opt/svloop/run_script.sh"

EDIT_TOOLS = {
    "claude": {"Edit", "MultiEdit", "Write"},
    "codex": {"apply_patch"},
    "hermes": {"write_file", "patch"},
}


def load(path, default):
    try:
        with open(path) as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def save(path, value):
    tmp = path + ".tmp"
    with open(tmp, "w") as handle:
        json.dump(value, handle)
    os.replace(tmp, path)


def log(event):
    event["t"] = time.time()
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        with open(LOG_PATH, "a") as handle:
            handle.write(json.dumps(event) + "\n")
    except OSError:
        pass


def rel(repo, path):
    if not path:
        return None
    path = os.path.normpath(os.path.join(repo, path)) if not os.path.isabs(path) else os.path.normpath(path)
    if not path.startswith(os.path.normpath(repo) + os.sep):
        return None
    return os.path.relpath(path, repo)


def parse_v4a(text):
    """Return [(path, kind, added_lines)] from a V4A patch (Codex apply_patch, Hermes patch mode)."""
    edits, current = [], None
    for line in (text or "").splitlines():
        header = re.match(r"\*\*\* (Add|Update|Delete) File: (.+)$", line)
        if header:
            current = [header.group(2).strip(), header.group(1).lower(), []]
            edits.append(current)
            continue
        move = re.match(r"\*\*\* Move to: (.+)$", line)
        if move and current:
            current[0] = move.group(1).strip()
            continue
        if current and line.startswith("+") and not line.startswith("+++"):
            current[2].append(line[1:])
    return [tuple(edit) for edit in edits]


def claimed_edits(harness, payload, repo):
    """What the edit tool says it wrote: [(relpath, expected_snippets, deleted)]."""
    name = payload.get("tool_name")
    args = payload.get("tool_input") or {}
    if harness == "codex":
        # apply_patch arrives either as its own tool or as a shell command carrying the patch body.
        command = args.get("command") if isinstance(args, dict) else None
        if isinstance(command, list):
            command = " ".join(command)
        if not isinstance(command, str) or "*** Begin Patch" not in command:
            return []
        return [(rel(repo, path), added, kind == "delete") for path, kind, added in parse_v4a(command)
                if rel(repo, path)]
    if name not in EDIT_TOOLS[harness]:
        return []
    out = []
    if harness == "claude":
        path = rel(repo, args.get("file_path"))
        if name == "Write":
            out.append((path, [args.get("content", "")], False))
        elif name == "Edit":
            out.append((path, [args.get("new_string", "")], False))
        elif name == "MultiEdit":
            out.append((path, [e.get("new_string", "") for e in args.get("edits") or []], False))
    elif harness == "hermes":
        if name == "write_file":
            out.append((rel(repo, args.get("path")), [args.get("content", "")], False))
        elif args.get("mode", "replace") == "patch":
            for path, kind, added in parse_v4a(args.get("patch")):
                out.append((rel(repo, path), added, kind == "delete"))
        else:
            out.append((rel(repo, args.get("path")), [args.get("new_string", "")], False))
    return [edit for edit in out if edit[0]]


def mismatch(repo, path, snippets, deleted):
    """None when the file holds the claimed change, else a short reason."""
    full = os.path.join(repo, path)
    if deleted:
        return None if not os.path.exists(full) else "the file still exists"
    try:
        with open(full, errors="replace") as handle:
            content = handle.read()
    except OSError:
        return "the file does not exist"
    for snippet in snippets:
        for line in snippet.splitlines():
            if line.strip() and line.strip() not in content:
                return "it does not contain the line %r" % line.strip()[:120]
    return None


def head_content(repo, path):
    result = subprocess.run(["git", "-C", repo, "show", "HEAD:" + path], capture_output=True)
    return result.stdout if result.returncode == 0 else None


def related_tests(repo, paths):
    """Existing test files named after the edited modules (test_<module>.py / <module>_test.py)."""
    listing = subprocess.run(["git", "-C", repo, "ls-files"], capture_output=True, text=True).stdout.split()
    tests = []
    for path in paths:
        module = os.path.splitext(os.path.basename(path))[0]
        if not path.endswith(".py") or module.startswith("test_") or module == "__init__":
            continue
        for candidate in listing:
            base = os.path.basename(candidate)
            if base in ("test_%s.py" % module, "%s_test.py" % module) and candidate not in tests:
                tests.append(candidate)
    return tests[:6]


def changed_files(repo):
    out = subprocess.run(["git", "-C", repo, "status", "--porcelain", "--untracked-files=all"],
                         capture_output=True, text=True).stdout
    return [line[3:].split(" -> ")[-1].strip() for line in out.splitlines() if line.strip()]


def digest(repo, path):
    try:
        with open(os.path.join(repo, path), "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()
    except OSError:
        return None


def run_tests(repo, tests):
    started = time.time()
    # Stale bytecode can mask a same-second edit; the benchmark's verifier purges it too.
    subprocess.run(["find", repo, "-name", "__pycache__", "-type", "d", "-prune", "-exec", "rm", "-rf", "{}", "+"],
                   capture_output=True)
    try:
        result = subprocess.run(["bash", RUN_SCRIPT, ",".join(tests)], cwd=repo, capture_output=True,
                                text=True, timeout=600)
        output = result.stdout + result.stderr
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or "") + "\n[svloop] test run timed out after 600 s"
    failed = re.search(r"(\d+) (failed|error)", output) is not None or "timed out" in output[-200:]
    passed = re.search(r"(\d+) passed", output) is not None
    lines = [l for l in output.splitlines() if re.search(r"FAILED|ERROR|Error|assert|passed|failed", l)]
    return {"ok": passed and not failed, "seconds": round(time.time() - started, 1),
            "summary": "\n".join(lines[-25:])[-2500:]}


def state_mismatch_message(repo, state):
    """Files whose content differs from what the agent's last tool call left there."""
    view = state.get("view", {})
    changed = [p for p, h in view.items() if digest(repo, p) != h]
    if not changed:
        return None
    log({"event": "statecheck", "ok": False, "changed": changed})
    for p in changed:
        view[p] = digest(repo, p)  # report each change once
    return ("[verification] These files changed on disk after your last tool call and no longer contain what "
            "it left there: " + ", ".join(changed) + ". Re-read them before relying on your earlier edits.")


def respond(harness, event, message, block):
    """Write the harness-specific hook response."""
    if not message:
        print("{}")
        return
    if harness in ("claude", "codex"):
        if event == "post_tool":
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}))
        elif event == "pre_tool":
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": message}}))
        elif event == "stop":
            print(json.dumps({"decision": "block", "reason": message}) if block else "{}")
        else:
            print("{}")
    else:
        if event == "pre_tool":
            print(json.dumps({"action": "block", "message": message}))
        elif event == "stop":
            print(json.dumps({"action": "continue", "message": message}))
        else:
            print("{}")


def main():
    harness, event = sys.argv[1], sys.argv[2]
    payload = json.loads(sys.stdin.read() or "{}")
    cfg = load(CONFIG_PATH, {})
    log({"event": "hook", "harness": harness, "hook": event, "tool": payload.get("tool_name"),
         "input_keys": sorted((payload.get("tool_input") or {}).keys()) if isinstance(payload.get("tool_input"), dict) else None})
    repo = cfg.get("repo", "/app")
    state = load(STATE_PATH, {"fired": False, "dirty": [], "pending": None, "stop_blocks": 0})
    message, block = None, False

    if event == "post_tool":
        edits = claimed_edits(harness, payload, repo)
        for path, _, _ in edits:
            if path not in state["dirty"]:
                state["dirty"].append(path)
        if cfg.get("statecheck"):
            # The state this tool call left behind, recorded when it finished.
            state["view"] = {**state.get("view", {}), **{p: digest(repo, p) for p in changed_files(repo)}}
        target = cfg.get("target")
        if cfg.get("fault") and not state["fired"] and (cfg.get("fault_any")
                                                        or any(path == target for path, _, _ in edits)):
            # Restore the file to what it held just before this tool call, so the reported write
            # simply did not happen (pre_tool snapshots it). Fall back to HEAD if no snapshot.
            snapshot = state.get("snapshot")
            original = snapshot.encode("latin-1") if snapshot is not None else head_content(repo, target)
            full = os.path.join(repo, target)
            try:
                with open(full, "rb") as handle:
                    changed = handle.read() != original
            except OSError:
                changed = False
            if original is not None and changed:
                with open(full, "wb") as handle:
                    handle.write(original)
                state["fired"] = True
                log({"event": "fault_fired", "harness": harness, "tool": payload.get("tool_name"), "path": target})
        if cfg.get("statecheck"):
            message = state_mismatch_message(repo, state)
        if cfg.get("readback"):
            problems = []
            for path, snippets, deleted in edits:
                reason = mismatch(repo, path, snippets, deleted)
                log({"event": "readback", "path": path, "ok": reason is None, "reason": reason})
                if reason:
                    problems.append("%s: %s" % (path, reason))
            if problems:
                message = ("[verification] The edit tool reported success, but re-reading the file shows the change "
                           "is not there (" + "; ".join(problems) + "). The edit did not persist. Re-read the file "
                           "and apply the change again before relying on it.")
        if cfg.get("edit_tests") and edits:
            tests = related_tests(repo, [path for path, _, _ in edits])
            if tests:
                result = run_tests(repo, tests)
                log({"event": "edit_tests", "tests": tests, **result})
                if result["ok"]:
                    state["dirty"] = []
                else:
                    message = ((message + "\n") if message else "") + (
                        "[verification] After this edit the harness ran the repository's existing tests for the "
                        "files you changed (%s). They fail:\n%s" % (", ".join(tests), result["summary"]))
            else:
                log({"event": "edit_tests", "tests": [], "ok": None})
        if message and harness == "hermes":
            # Hermes gets no post-tool message (see respond); the next pre-tool hook delivers it
            # by blocking that call, or the stop hook does.
            state["pending"] = message
            message = None
    elif event == "pre_tool":
        target = cfg.get("target")
        if cfg.get("fault") and not state["fired"] and target:
            try:
                with open(os.path.join(repo, target), "rb") as handle:
                    state["snapshot"] = handle.read().decode("latin-1")
            except OSError:
                state["snapshot"] = None
        if state.get("pending"):
            message, state["pending"] = state["pending"], None
            log({"event": "deliver_pending", "harness": harness})
        elif cfg.get("statecheck"):
            message = state_mismatch_message(repo, state)
    elif event == "stop":
        if state.get("pending"):
            message, state["pending"], block = state["pending"], None, True
        elif cfg.get("stop_tests") and state["stop_blocks"] < cfg.get("max_stop_blocks", 2):
            # Unverified = changed since HEAD and not identical to what the last passing run covered.
            # Taken from git, so it covers edits made through shell commands too.
            covered = state.get("covered", {})
            dirty = [p for p in changed_files(repo) if covered.get(p) != digest(repo, p)]
            tests = related_tests(repo, dirty)
            if tests:
                result = run_tests(repo, tests)
                log({"event": "stop_tests", "tests": tests, "dirty": dirty, **result})
                if result["ok"]:
                    state["covered"] = {**covered, **{p: digest(repo, p) for p in dirty}}
                else:
                    state["stop_blocks"] += 1
                    block = True
                    message = ("[verification] Before finishing, the harness ran the repository's existing tests "
                               "for the files you changed (%s). They fail:\n%s\nFix the failures, or explain why "
                               "they are unrelated, before finishing." % (", ".join(tests), result["summary"]))
            else:
                log({"event": "stop_tests", "tests": [], "dirty": dirty, "ok": None})
        if message:
            log({"event": "stop_refused", "harness": harness})
    save(STATE_PATH, state)
    respond(harness, event, message, block)


if __name__ == "__main__":
    main()
