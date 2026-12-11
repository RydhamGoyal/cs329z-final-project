"""Rerun every (cell, task) of the preregistered matrix that has no valid trial yet.

    python coding/rerun_missing.py --jobs <jobs dir> --sbp <SWE-bench_Pro-os> --harbor <harbor> --env <.env> \
        --round 2 [--dry-run]

The first launch ran about 80 agents at once and most Codex trials ended on HTTP 429 from the
model API. Reruns use lower concurrency. Job names get a -r<round> suffix; the analysis keeps the
valid trial for each (cell, task). The Codex silent-edit-fault cells (docs/predictions/codex_fault.md)
are not in launch_main.sh and start here, from --round 1; --only picks cells.
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

from valid import infra_failure

HERE = Path(__file__).resolve().parent
CELLS = {
    "cc-luna-shipped-clean": ("cc", "gpt-6-luna", ""),
    "cc-luna-shipped-f1": ("cc", "gpt-6-luna", "fault"),
    "cc-luna-loop-clean": ("cc", "gpt-6-luna", "readback,stop_tests"),
    "cc-luna-loop-f1": ("cc", "gpt-6-luna", "fault,readback,stop_tests"),
    "cc-luna-every-clean": ("cc", "gpt-6-luna", "readback,edit_tests"),
    "cc-luna-every-f1": ("cc", "gpt-6-luna", "fault,readback,edit_tests"),
    "codex-luna-shipped-clean": ("codex", "gpt-6-luna", ""),
    "codex-luna-loop-clean": ("codex", "gpt-6-luna", "stop_tests"),
    "codex-sol-shipped-clean": ("codex", "gpt-6.2-sol", ""),
    "codex-sol-loop-clean": ("codex", "gpt-6.2-sol", "stop_tests"),
    # Addendum 2 (docs/predictions/codex_fault.md)
    "codex-luna-shipped-f1": ("codex", "gpt-6-luna", "fault,fault_any"),
    "codex-luna-loop-f1": ("codex", "gpt-6-luna", "fault,fault_any,statecheck,stop_tests"),
    "codex-sol-shipped-f1": ("codex", "gpt-6.2-sol", "fault,fault_any"),
    "codex-sol-loop-f1": ("codex", "gpt-6.2-sol", "fault,fault_any,statecheck,stop_tests"),
}
CONCURRENCY = {"cc": 3, "codex": 3}


def valid_tasks(jobs: Path, cell: str, block: str = "main") -> set[str]:
    done = set()
    for job in jobs.glob(f"{block}-{cell}*"):
        if not job.is_dir() or not (job.name == f"{block}-{cell}" or job.name.startswith(f"{block}-{cell}-r")):
            continue
        for trial in job.iterdir():
            config = trial / "config.json"
            if config.exists() and infra_failure(trial) is None:
                done.add(Path(json.loads(config.read_text())["task"]["path"]).name)
    return done


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=Path, required=True)
    parser.add_argument("--sbp", type=Path, required=True)
    parser.add_argument("--harbor", required=True)
    parser.add_argument("--env", required=True)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--block", default="main", choices=["main", "hard"])
    parser.add_argument("--only", help="comma list of cells to run (default: all of the block)")
    args = parser.parse_args()
    # harbor runs with cwd=<sbp>; relative paths would resolve there
    args.jobs, args.sbp, args.env = args.jobs.resolve(), args.sbp.resolve(), os.path.abspath(args.env)
    if os.sep in args.harbor:
        args.harbor = os.path.abspath(args.harbor)
    tasks = json.loads((HERE / ("tasks_40.json" if args.block == "main" else "tasks_hard20.json")).read_text())
    cells = CELLS if args.block == "main" else {k: v for k, v in CELLS.items()
                                                 if k.startswith("cc-") and "every" not in k}
    if args.only:
        cells = {k: v for k, v in cells.items() if k in args.only.split(",")}
    for cell, (harness, model, arm) in cells.items():
        missing = [t for t in tasks if t not in valid_tasks(args.jobs, cell, args.block)]
        print(f"{cell}: {len(missing)} to run")
        if not missing or args.dry_run:
            continue
        name = f"{args.block}-{cell}-r{args.round}"
        cmd = [args.harbor, "run", "-p", "v2/tasks"]
        for task in missing:
            cmd += ["-i", task]
        cmd += ["-e", "modal", "-n", str(CONCURRENCY[harness])]
        if harness == "cc":
            cmd += ["-a", "sv_agents:SVClaudeCode", "-m", "openrouter/openai/gpt-6-luna",
                    "--base-url", "https://openrouter.ai/api", "--api-key-name", "OPENROUTER_API_KEY",
                    "--ak", "version=2.1.340", "--ak", "reasoning_effort=high",
                    "--ak", "disallowed_tools=WebFetch,WebSearch", "--allow-agent-host", "openrouter.ai"]
        else:
            cmd += ["-a", "sv_agents:SVCodex", "-m", f"openai/{model}",
                    "--ak", f"config={HERE / 'configs' / 'codex_openai.toml'}", "--allow-agent-host", "api.openai.com"]
        cmd += ["--env-file", args.env, "-o", str(args.jobs), "--job-name", name, "-y", "-q"]
        env = {**os.environ, "SVLOOP_ARM": arm,
               "PYTHONPATH": f"{HERE / 'tooling'}:{args.sbp / 'v2' / 'tooling'}"}
        log = open(args.jobs / f"{name}.log", "w")
        subprocess.Popen(cmd, cwd=args.sbp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print(f"  launched {name}")


if __name__ == "__main__":
    main()
