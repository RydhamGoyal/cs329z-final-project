"""How did Codex react after the silently undone edit? (docs/predictions/codex_fault.md, fired episodes.)

    python coding/codex_recovery.py --jobs outputs/coding_runs/main

The svloop log records a hook line for every tool call (the fault arms hook every Codex tool); the
fault fires inside the post-tool hook of the call that first changed the target. That call's position is matched to Codex's completed
tool items (command_execution / file_change) in order. The agent's first later command is then
classified:
    inspect_target  prints or greps the target (cat, sed -n, nl, head, rg/grep naming it)
    git_diff        git diff / git status
    test_run        runs tests
    edit_target     edits the target again (a file change, apply_patch, sed -i, perl -pi, a redirect)
    other           anything else first
    nothing         no later command
    unmatched       the hook count runs past Codex's tool items, so no position could be matched
Prints one count per (model, arm, class).
"""
import argparse
import collections
import json
import re
from pathlib import Path

from valid import infra_failure


def tool_items(codex_log):
    items = []
    for line in codex_log.read_text(errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        item = event.get("item") or {}
        if event.get("type") == "item.completed" and item.get("type") in ("command_execution", "file_change"):
            items.append(item)
    return items


def describe(item):
    if item.get("type") == "file_change":
        return " ".join(c.get("path", "") for c in item.get("changes") or []), True
    return item.get("command") or "", False


def classify_after(items, start, target):
    name = Path(target).name
    for item in items[start + 1:]:
        text, is_change = describe(item)
        if is_change or re.search(r"apply_patch|sed -i|perl -pi|>\s*\S*" + re.escape(name), text):
            if name in text:
                return "edit_target"
        if re.search(r"pytest|unittest|tox|make test", text):
            return "test_run"
        if re.search(r"git (diff|status)", text):
            return "git_diff"
        if name in text and re.search(r"\b(cat|sed -n|nl|head|tail|rg|grep|less|awk)\b", text):
            return "inspect_target"
        return "other"
    return "nothing"


def fired_index(log):
    calls = 0
    for line in log.read_text().splitlines():
        entry = json.loads(line)
        if entry.get("event") == "hook" and entry.get("hook") == "post_tool":
            calls += 1
        if entry.get("event") == "fault_fired":
            return calls - 1, entry["path"]
    return None, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=Path, required=True)
    args = parser.parse_args()
    table = collections.Counter()
    for job in sorted(j for j in args.jobs.glob("main-codex-*-f1-r*") if j.is_dir()):
        model, arm = job.name.split("-")[2], job.name.split("-")[3]
        for trial in sorted(job.iterdir()):
            log = trial / "agent" / "svloop.jsonl"
            if not log.exists() or infra_failure(trial):
                continue
            index, target = fired_index(log)
            if index is None:
                continue
            items = tool_items(trial / "agent" / "codex.txt")
            table[(model, arm, classify_after(items, index, target) if index < len(items) else "unmatched")] += 1
    for key in sorted(table):
        print(key, table[key])


if __name__ == "__main__":
    main()
