#!/bin/bash
# Launch the preregistered coding run (docs/predictions/coding.md) on Modal.
# Usage: coding/launch_main.sh <SWE-bench_Pro-os checkout> <harbor executable> <jobs dir> <env file>
# Each job runs one arm x condition over the 40 tasks in coding/tasks_40.json. The arm reaches
# the svloop hooks through SVLOOP_ARM (see tooling/sv_agents.py). The Codex fault cells start
# from coding/rerun_missing.py instead.
set -u
SBP=$1; HARBOR=$2; JOBS=$3; ENVF=$4
# Harbor runs with cwd=$SBP, so make every path absolute first.
abs() { (cd "$(dirname "$1")" && echo "$(pwd)/$(basename "$1")"); }
SBP=$(cd "$SBP" && pwd); JOBS=$(mkdir -p "$JOBS" && cd "$JOBS" && pwd); ENVF=$(abs "$ENVF")
case "$HARBOR" in */*) HARBOR=$(abs "$HARBOR");; esac
HERE=$(cd "$(dirname "$0")" && pwd)
TASKS=$(python3 -c "import json,sys;print(' '.join('-i '+t for t in json.load(open(sys.argv[1]))))" "$HERE/tasks_40.json")
CC_VERSION=2.1.340
N=8

cc() {  # name, SVLOOP_ARM
  (cd "$SBP" && SVLOOP_ARM="$2" PYTHONPATH="$HERE/tooling:$SBP/v2/tooling" nohup "$HARBOR" run -p v2/tasks $TASKS -e modal -n $N \
    -a sv_agents:SVClaudeCode -m openrouter/openai/gpt-6-luna --base-url https://openrouter.ai/api \
    --api-key-name OPENROUTER_API_KEY --ak version=$CC_VERSION --ak reasoning_effort=high \
    --ak disallowed_tools=WebFetch,WebSearch --allow-agent-host openrouter.ai --env-file "$ENVF" \
    -o "$JOBS" --job-name "$1" -y -q > "$JOBS/$1.log" 2>&1 &)
}
codex() {  # name, model, SVLOOP_ARM
  (cd "$SBP" && SVLOOP_ARM="$3" PYTHONPATH="$HERE/tooling:$SBP/v2/tooling" nohup "$HARBOR" run -p v2/tasks $TASKS -e modal -n $N \
    -a sv_agents:SVCodex -m "openai/$2" --ak config="$HERE/configs/codex_openai.toml" \
    --allow-agent-host api.openai.com --env-file "$ENVF" \
    -o "$JOBS" --job-name "$1" -y -q > "$JOBS/$1.log" 2>&1 &)
}

# Block A: Claude Code, GPT-6 Luna
cc main-cc-luna-shipped-clean ""
cc main-cc-luna-shipped-f1    "fault"
cc main-cc-luna-loop-clean    "readback,stop_tests"
cc main-cc-luna-loop-f1       "fault,readback,stop_tests"
cc main-cc-luna-every-clean   "readback,edit_tests"
cc main-cc-luna-every-f1      "fault,readback,edit_tests"
# Block B: Codex, GPT-6 Luna, clean
codex main-codex-luna-shipped-clean gpt-6-luna ""
codex main-codex-luna-loop-clean    gpt-6-luna "stop_tests"
# Block C: Codex, GPT-6.2 Sol, clean
codex main-codex-sol-shipped-clean gpt-6.2-sol ""
codex main-codex-sol-loop-clean    gpt-6.2-sol "stop_tests"
echo launched
