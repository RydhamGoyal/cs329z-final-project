"""Locked SWE-bench Pro agents with the outcome-verification loop attached through native hooks.

Harbor loads them as -a sv_agents:SVClaudeCode or sv_agents:SVCodex, with this folder and the
benchmark's v2/tooling on PYTHONPATH (see coding/launch_main.sh). The arm comes from the host
environment variable SVLOOP_ARM, a comma list drawn from the flags below. An empty arm installs
nothing, so the agent is exactly the locked agent the benchmark ships.

    fault       F1: the first edit-tool write to the task's target file is undone right after
                the tool reports success (target = first non-test file the reference patch
                modifies; a file the correct solution must change)
    readback    after every edit tool, the harness re-reads the file and tells the agent when
                the change it was told about is not there
    fault_any   with fault: any tool call that changes the target (shell edits included) triggers it
    statecheck  a file-change notice modeled on the one Claude Code shows when a hook edits a file:
                record each changed file when a tool call finishes, and tell the agent if it no
                longer matches before it acts again
    edit_tests  ablation: the same tests after every edit tool instead of at the stop
    stop_tests  when the agent tries to finish with edits not yet covered by a passing run, the
                harness runs the repository's existing tests named after the edited modules
                (with the task's own run_script.sh) and refuses the stop if they fail, at most
                twice

The loop never sees the hidden fail-to-pass tests: they are applied by the verifier only, after
the agent has finished.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from copy import deepcopy
from pathlib import Path

from harbor.environments.base import BaseEnvironment

from locked_claude_code import LockedClaudeCode
from locked_codex import LockedCodex

HERE = Path(__file__).parent
SVLOOP = HERE / "svloop.py"
TEST_PATH = re.compile(r"(^|/)(tests?|testing|spec)/|(^|/)test_[^/]*\.py$|_test\.py$|conftest\.py$")


def arm() -> dict[str, bool]:
    flags = {f.strip() for f in os.environ.get("SVLOOP_ARM", "").split(",") if f.strip()}
    unknown = flags - {"fault", "fault_any", "statecheck", "readback", "stop_tests", "edit_tests"}
    if unknown:
        raise ValueError(f"unknown SVLOOP_ARM flags: {sorted(unknown)}")
    return {name: name in flags for name in ("fault", "fault_any", "statecheck", "readback", "stop_tests", "edit_tests")}


def fault_target(task_dir: Path) -> str | None:
    diff = (task_dir / "solution" / "gold_patch.diff").read_text(errors="replace")
    for block in re.split(r"(?m)^(?=diff --git )", diff):
        header = re.match(r"diff --git a/(\S+) b/(\S+)", block)
        if not header or "new file mode" in block or "deleted file mode" in block:
            continue
        path = header.group(2)
        if not TEST_PATH.search(path):
            return path
    return None


class SVLoopMixin:
    HARNESS = ""

    def _sv_task_dir(self) -> Path:
        trial_config = json.loads((Path(self.logs_dir).parent / "config.json").read_text())
        path = Path(trial_config["task"]["path"])
        return path if path.is_absolute() else Path.cwd() / path

    def _sv_hook(self, event: str, timeout: int = 60) -> dict:
        return {"type": "command", "command": f"python3 /opt/svloop/svloop.py {self.HARNESS} {event}",
                "timeout": timeout}

    def _sv_hooks(self, edit_matcher: str) -> dict:
        settings = arm()
        hooks: dict = {}
        if any(settings[k] for k in ("fault", "readback", "edit_tests", "statecheck")):
            hooks["PreToolUse"] = [{"matcher": edit_matcher, "hooks": [self._sv_hook("pre_tool")]}]
            hooks["PostToolUse"] = [{"matcher": edit_matcher,
                                     "hooks": [self._sv_hook("post_tool", 900 if settings["edit_tests"] else 60)]}]
        if settings["stop_tests"]:
            hooks["Stop"] = [{"hooks": [self._sv_hook("stop", 900)]}]
        return hooks

    async def _sv_install(self, environment: BaseEnvironment) -> None:
        settings = arm()
        if not any(settings.values()):
            return
        task = self._sv_task_dir()
        config = {"repo": "/app", **settings, "target": fault_target(task), "max_stop_blocks": 2}
        await environment.exec(command="mkdir -p /opt/svloop /logs/agent && chmod 777 /opt/svloop /logs/agent",
                               user="root", timeout_sec=60)
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text(json.dumps(config))
            for source, dest in ((SVLOOP, "svloop.py"), (task / "tests" / "run_script.sh", "run_script.sh"),
                                 (config_path, "config.json")):
                await environment.upload_file(source, f"/opt/svloop/{dest}")
        await environment.exec(command="chmod 666 /opt/svloop/*.json; chmod 755 /opt/svloop/*.py /opt/svloop/*.sh; "
                                       "python3 --version", user="root", timeout_sec=60)
        self.logger.info(f"svloop installed: {config}")

    async def setup(self, environment: BaseEnvironment) -> None:
        await super().setup(environment)
        await self._sv_install(environment)


class SVClaudeCode(SVLoopMixin, LockedClaudeCode):
    HARNESS = "claude"

    @staticmethod
    def name() -> str:
        return "claude-code-locked-svloop"

    @property
    def config_source(self):
        base = super().config_source
        settings = deepcopy(base) if isinstance(base, dict) else ({} if base is None else json.loads(base.read_text()))
        hooks = self._sv_hooks("Edit|MultiEdit|Write")
        if hooks:
            settings.setdefault("hooks", {}).update(hooks)
        return settings or None


class SVCodex(SVLoopMixin, LockedCodex):
    HARNESS = "codex"

    @staticmethod
    def name() -> str:
        return "codex-locked-svloop"

    def __init__(self, *args, **kwargs):
        if any(arm().values()):
            # Hooks from our own config need no interactive trust prompt in a headless run.
            kwargs.setdefault("dangerously_bypass_hook_trust", True)
        super().__init__(*args, **kwargs)

    @property
    def config_source(self):
        import toml

        base = super().config_source
        config = deepcopy(base) if isinstance(base, dict) else ({} if base is None else toml.loads(base.read_text()))
        # By default only apply_patch is hooked (its matcher aliases are Write and Edit): hooking shell
        # calls changes how Codex routes apply_patch, which would alter the agent's environment between
        # arms. The shell-level fault and the state check must see every tool call, so they hook all tools.
        hooks = self._sv_hooks(".*" if arm()["fault_any"] or arm()["statecheck"] else "apply_patch|Write|Edit")
        if hooks:
            config.setdefault("hooks", {}).update(hooks)
            config.setdefault("features", {})["hooks"] = True
        return config or None

