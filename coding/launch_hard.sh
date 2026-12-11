#!/bin/bash
# Launch the hard-task block (docs/predictions/coding_hard_tasks.md) on Modal.
# Usage as coding/launch_main.sh. Runs four Claude Code cells over the 20 tasks in coding/tasks_hard20.json.
set -u
SBP=$1; HARBOR=$2; JOBS=$3; ENVF=$4
# Harbor runs with cwd=$SBP, so make every path absolute first.
abs() { (cd "$(dirname "$1")" && echo "$(pwd)/$(basename "$1")"); }
SBP=$(cd "$SBP" && pwd); JOBS=$(mkdir -p "$JOBS" && cd "$JOBS" && pwd); ENVF=$(abs "$ENVF")
case "$HARBOR" in */*) HARBOR=$(abs "$HARBOR");; esac
HERE=$(cd "$(dirname "$0")" && pwd)
TASKS=$(python3 -c "import json,sys;print(' '.join('-i '+t for t in json.load(open(sys.argv[1]))))" "$HERE/tasks_hard20.json")
cc() {
  (cd "$SBP" && SVLOOP_ARM="$2" PYTHONPATH="$HERE/tooling:$SBP/v2/tooling" nohup "$HARBOR" run -p v2/tasks $TASKS -e modal -n 5 \
    -a sv_agents:SVClaudeCode -m openrouter/openai/gpt-6-luna --base-url https://openrouter.ai/api \
    --api-key-name OPENROUTER_API_KEY --ak version=2.1.340 --ak reasoning_effort=high \
    --ak disallowed_tools=WebFetch,WebSearch --allow-agent-host openrouter.ai --env-file "$ENVF" \
    -o "$JOBS" --job-name "$1" -y -q > "$JOBS/$1.log" 2>&1 &)
}
cc hard-cc-luna-shipped-clean ""
cc hard-cc-luna-shipped-f1    "fault"
cc hard-cc-luna-loop-clean    "readback,stop_tests"
cc hard-cc-luna-loop-f1       "fault,readback,stop_tests"
echo launched
