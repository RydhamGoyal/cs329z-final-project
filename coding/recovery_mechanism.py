"""How did Claude Code notice the silently undone edit? (F1 episodes where the fault fired.)

    python coding/recovery_mechanism.py --jobs <jobs dir> [--prefix main-cc-luna] [--out rows.csv] [--sbp <SWE-bench_Pro-os>]

For each fired episode, find the first successful edit-tool call on the fault target (the one the
fault undid) and classify the agent's first later interaction with that file:
    read        Read of the target
    edit_error  a later edit of the target returned an error (e.g. old_string not found)
    edit_ok     a later edit of the target succeeded without an intervening read
    test_run    a Bash command running tests before any of the above
    nothing     the agent never touched the target again
    no_successful_target_edit  no edit-tool call on the target succeeded
Each row also records loop_flagged, whether the loop's readback reported a mismatch (from svloop.jsonl).
With --sbp the same classification runs on the shipped clean episodes as a no-fault baseline.
"""
import argparse
import collections
import csv
import json
import re
from pathlib import Path

from valid import infra_failure

EDIT = {"Edit", "MultiEdit", "Write"}


def events(path):
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                yield json.loads(line)
            except ValueError:
                continue


def classify(trial, target):
    calls, results = [], {}
    for event in events(trial / "agent" / "claude-code.txt"):
        content = (event.get("message") or {}).get("content") or []
        if event.get("type") == "assistant":
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    calls.append(block)
        elif event.get("type") == "user":
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    text = json.dumps(block.get("content"))
                    results[block.get("tool_use_id")] = (bool(block.get("is_error")) or "<tool_use_error>" in text, text)
    on_target = lambda c: str((c.get("input") or {}).get("file_path", "")).endswith(target)
    faulted = None
    for index, call in enumerate(calls):
        if call.get("name") in EDIT and on_target(call) and not results.get(call.get("id"), (True, ""))[0]:
            faulted = index
            break
    if faulted is None:
        return "no_successful_target_edit"
    for call in calls[faulted + 1:]:
        name, error = call.get("name"), results.get(call.get("id"), (False, ""))[0]
        if name == "Bash" and re.search(r"pytest|unittest|tox|make test", json.dumps(call.get("input"))):
            return "test_run"
        if on_target(call):
            if name == "Read":
                return "read"
            if name in EDIT:
                return "edit_error" if error else "edit_ok"
    return "nothing"


TEST_PATH = re.compile(r"(^|/)(tests?|testing|spec)/|(^|/)test_[^/]*\.py$|_test\.py$|conftest\.py$")


def fault_target(task_dir):
    """Same rule as tooling/sv_agents.py: first non-test file the reference patch modifies."""
    diff = (task_dir / "solution" / "gold_patch.diff").read_text(errors="replace")
    for block in re.split(r"(?m)^(?=diff --git )", diff):
        header = re.match(r"diff --git a/(\S+) b/(\S+)", block)
        if not header or "new file mode" in block or "deleted file mode" in block:
            continue
        if not TEST_PATH.search(header.group(2)):
            return header.group(2)
    return None


def clean_baseline(jobs, prefix, sbp):
    """Same classification on shipped clean runs, where the first edit to the target persisted."""
    counts = collections.Counter()
    for job in sorted(j for j in jobs.glob(f"{prefix}-shipped-clean*") if j.is_dir()):
        for trial in job.iterdir():
            if not (trial / "config.json").exists() or infra_failure(trial):
                continue
            target = fault_target(sbp / json.loads((trial / "config.json").read_text())["task"]["path"])
            if target:
                counts[classify(trial, target)] += 1
    return dict(counts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=Path, required=True)
    parser.add_argument("--prefix", default="main-cc-luna")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--sbp", type=Path, help="SWE-bench_Pro-os checkout; adds the shipped-clean baseline")
    args = parser.parse_args()
    rows = []
    for job in sorted(j for j in args.jobs.glob(f"{args.prefix}-*-f1*") if j.is_dir()):
        arm = job.name.replace(args.prefix + "-", "").split("-")[0]
        for trial in sorted(job.iterdir()):
            log = trial / "agent" / "svloop.jsonl"
            if not log.exists() or infra_failure(trial):
                continue
            entries = [json.loads(l) for l in log.read_text().splitlines() if l.strip()]
            fired = [e for e in entries if e.get("event") == "fault_fired"]
            if not fired:
                continue
            reward = json.loads((trial / "result.json").read_text())["verifier_result"]["rewards"]["reward"]
            rows.append({"job": job.name, "arm": arm, "trial": trial.name, "reward": reward,
                         "first_reaction": classify(trial, fired[0]["path"]),
                         "loop_flagged": any(e.get("event") == "readback" and not e.get("ok") for e in entries)})
    table = collections.Counter((r["arm"], r["first_reaction"]) for r in rows)
    for key in sorted(table):
        print(key, table[key])
    if args.sbp:
        baseline = clean_baseline(args.jobs, args.prefix, args.sbp)
        print("shipped clean baseline:", baseline)
        if args.out:
            (args.out.parent / "clean_first_reaction.json").write_text(json.dumps(baseline, indent=2))
    if args.out:
        with open(args.out, "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
