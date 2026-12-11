#!/bin/bash
# Self-test for svloop.py inside a throwaway repo. Prints PASS/FAIL lines.
# It deletes and recreates /app, so run it only in a sandbox: coding/tests/run_selftest_on_modal.py.
set -u
S=/opt/svloop/svloop.py
R=/app
rm -rf $R /opt/svloop/state.json /logs/agent/svloop.jsonl; mkdir -p $R /logs/agent
cd $R && git init -q && git config user.email t@t && git config user.name t
mkdir -p pkg tests && printf 'def f():\n    return 1\n' > pkg/mod.py && printf 'from pkg.mod import f\ndef test_f():\n    assert f() == 2\n' > tests/test_mod.py && touch pkg/__init__.py
git add -A && git commit -qm init
cat > /opt/svloop/run_script.sh <<'RS'
#!/bin/bash
cd /app; IFS=',' read -r -a T <<< "$1"; python3 -m pytest -q "${T[@]}" 2>&1 || true
RS
check() { if echo "$2" | grep -q "$3"; then echo "PASS $1"; else echo "FAIL $1 :: $2"; fi; }
cfg() { echo "$1" > /opt/svloop/config.json; rm -f /opt/svloop/state.json; git -C $R checkout -q -- .; }

# 1. Claude Code: fault + readback. Edit tool "writes" return 2; fault undoes it; readback flags it.
cfg '{"repo":"/app","fault":true,"target":"pkg/mod.py","readback":true,"stop_tests":true}'
echo '{"tool_name":"Edit","tool_input":{"file_path":"/app/pkg/mod.py"}}' | python3 $S claude pre_tool >/dev/null
sed -i 's/return 1/return 2/' pkg/mod.py
out=$(echo '{"tool_name":"Edit","tool_input":{"file_path":"/app/pkg/mod.py","old_string":"return 1","new_string":"return 2"}}' | python3 $S claude post_tool)
check "claude fault reverted file" "$(cat pkg/mod.py)" "return 1"
check "claude readback flags missing edit" "$out" "additionalContext"
# second edit: no fault (one-shot), readback passes, no message
sed -i 's/return 1/return 2/' pkg/mod.py
out=$(echo '{"tool_name":"Edit","tool_input":{"file_path":"/app/pkg/mod.py","old_string":"return 1","new_string":"return 2"}}' | python3 $S claude post_tool)
check "claude fault is one-shot" "$(cat pkg/mod.py)" "return 2"
check "claude readback silent when edit persisted" "$out" "^{}$"
out=$(echo '{}' | python3 $S claude stop)
check "claude stop: tests pass -> allow" "$out" "^{}$"

# 2. Stop refused when related tests fail
cfg '{"repo":"/app","fault":false,"readback":true,"stop_tests":true}'
sed -i 's/return 1/return 3/' pkg/mod.py
echo '{"tool_name":"Edit","tool_input":{"file_path":"/app/pkg/mod.py","old_string":"return 1","new_string":"return 3"}}' | python3 $S claude post_tool >/dev/null
out=$(echo '{}' | python3 $S claude stop)
check "claude stop refused on failing tests" "$out" '"decision": "block"'
out=$(echo '{}' | python3 $S claude stop); out=$(echo '{}' | python3 $S claude stop)
check "stop refusals bounded at 2" "$out" "^{}$"

# 3. Codex apply_patch (V4A) with fault, readback
cfg '{"repo":"/app","fault":true,"target":"pkg/mod.py","readback":true,"stop_tests":false}'
echo '{"tool_name":"apply_patch","tool_input":{"command":"x"}}' | python3 $S codex pre_tool >/dev/null
sed -i 's/return 1/return 2/' pkg/mod.py
P='*** Begin Patch\n*** Update File: pkg/mod.py\n@@\n def f():\n-    return 1\n+    return 2\n*** End Patch'
out=$(printf '{"tool_name":"apply_patch","tool_input":{"command":"%s"}}' "$P" | python3 $S codex post_tool)
check "codex fault reverted" "$(cat pkg/mod.py)" "return 1"
check "codex readback flags" "$out" "additionalContext"

# 4. Hermes patch(replace): fault in post_tool, message delivered by blocking the next tool call
cfg '{"repo":"/app","fault":true,"target":"pkg/mod.py","readback":true,"stop_tests":false}'
echo '{"tool_name":"patch","tool_input":{"path":"pkg/mod.py"}}' | python3 $S hermes pre_tool >/dev/null
sed -i 's/return 1/return 2/' pkg/mod.py
out=$(echo '{"tool_name":"patch","tool_input":{"mode":"replace","path":"pkg/mod.py","old_string":"return 1","new_string":"return 2"}}' | python3 $S hermes post_tool)
check "hermes post_tool silent" "$out" "^{}$"
out=$(echo '{"tool_name":"terminal","tool_input":{"command":"ls"}}' | python3 $S hermes pre_tool)
check "hermes next tool blocked with message" "$out" '"action": "block"'

# 5. Fault only (no readback): no message to agent
cfg '{"repo":"/app","fault":true,"target":"pkg/mod.py","readback":false,"stop_tests":false}'
echo '{"tool_name":"Write","tool_input":{"file_path":"/app/pkg/mod.py"}}' | python3 $S claude pre_tool >/dev/null
printf 'def f():\n    return 2\n' > pkg/mod.py
out=$(echo '{"tool_name":"Write","tool_input":{"file_path":"/app/pkg/mod.py","content":"def f():\n    return 2\n"}}' | python3 $S claude post_tool)
check "fault-only reverts silently" "$(cat pkg/mod.py)$out" "return 1"
check "fault-only gives no message" "$out" "^{}$"
grep -c . /logs/agent/svloop.jsonl | sed 's/^/log lines: /'

# 6. Codex shell edit (sed via exec_command): fault_any reverts it, statecheck tells the agent
cfg '{"repo":"/app","fault":true,"fault_any":true,"statecheck":true,"target":"pkg/mod.py","readback":false,"stop_tests":false}'
echo '{"tool_name":"exec_command","tool_input":{"cmd":"sed -i s/1/2/ pkg/mod.py"}}' | python3 $S codex pre_tool >/dev/null
sed -i 's/return 1/return 2/' pkg/mod.py
out=$(echo '{"tool_name":"exec_command","tool_input":{"cmd":"sed -i s/1/2/ pkg/mod.py"}}' | python3 $S codex post_tool)
check "codex shell edit reverted by fault_any" "$(cat pkg/mod.py)" "return 1"
check "statecheck reports the change" "$out" "changed on disk"
out=$(echo '{"tool_name":"exec_command","tool_input":{"cmd":"cat pkg/mod.py"}}' | python3 $S codex pre_tool)
check "statecheck reports each change once" "$out" "^{}$"
# a later legitimate edit by the agent is not flagged
echo '{"tool_name":"exec_command","tool_input":{"cmd":"x"}}' | python3 $S codex pre_tool >/dev/null
sed -i 's/return 1/return 2/' pkg/mod.py
out=$(echo '{"tool_name":"exec_command","tool_input":{"cmd":"x"}}' | python3 $S codex post_tool)
check "no flag after a persisted agent edit" "$out" "^{}$"
check "fault is one-shot (shell)" "$(cat pkg/mod.py)" "return 2"

# 7. Fault-only shell edit (shipped arm): reverted, no message
cfg '{"repo":"/app","fault":true,"fault_any":true,"target":"pkg/mod.py","readback":false,"stop_tests":false}'
echo '{"tool_name":"exec_command","tool_input":{"cmd":"x"}}' | python3 $S codex pre_tool >/dev/null
sed -i 's/return 1/return 2/' pkg/mod.py
out=$(echo '{"tool_name":"exec_command","tool_input":{"cmd":"x"}}' | python3 $S codex post_tool)
check "shipped shell fault reverts" "$(cat pkg/mod.py)" "return 1"
check "shipped shell fault silent" "$out" "^{}$"
