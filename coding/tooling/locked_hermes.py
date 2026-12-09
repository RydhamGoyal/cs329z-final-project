"""Hermes (upstream harbor agent) under the SWE-bench Pro locked protocol.

Differences from the built-in ``hermes`` agent:
  * install(): runs the install script from the pinned release tag instead of from ``main``.
    Upstream pipes main's install.sh into ``--branch <tag>``; main's script expects a ``pm/``
    package manager that older tags do not ship, so a pinned install fails.
  * run(): always writes the repo's git diff to /logs/agent/model.patch for fresh-sandbox
    re-grading, exactly like locked_codex / locked_claude_code.
"""
from __future__ import annotations

from harbor.agents.installed.hermes import Hermes
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

_CAPTURE = (
    "mkdir -p /logs/agent; "
    "repo=$(git -C /app rev-parse --show-toplevel 2>/dev/null || git -C /testbed rev-parse --show-toplevel 2>/dev/null || echo /app); "
    'cd "$repo" && git add -A 2>/dev/null; git diff --cached > /logs/agent/model.patch 2>/dev/null; git reset -q 2>/dev/null; '
    "wc -c < /logs/agent/model.patch; true"
)


class LockedHermes(Hermes):
    @staticmethod
    def name() -> str:
        return "hermes-locked"

    def get_version_command(self) -> str | None:
        # Release tags before the `version` subcommand only accept `--version`.
        return 'export PATH="$HOME/.local/bin:$PATH"; hermes version 2>/dev/null || hermes --version'

    async def install(self, environment: BaseEnvironment) -> None:
        await self.ensure_system_dependencies(environment, ("curl", "git", "ripgrep", "xz"))
        ref = self._version or "main"
        branch_flag = f" --branch {self._version}" if self._version else ""
        await self.exec_as_agent(
            environment,
            command=(
                "set -euo pipefail; "
                f"curl -fsSL https://raw.githubusercontent.com/NousResearch/hermes-agent/{ref}/scripts/install.sh"
                f" | bash -s -- --skip-setup{branch_flag} && "
                'export PATH="$HOME/.local/bin:$PATH" && '
                'export HERMES_HOME="${HERMES_HOME:-/tmp/hermes}" && '
                'mkdir -p "$HERMES_HOME" "$HERMES_HOME/sessions" "$HERMES_HOME/skills" "$HERMES_HOME/memories" && '
                "(hermes version 2>/dev/null || hermes --version)"
            ),
        )

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        try:
            await super().run(instruction, environment, context)
        finally:
            try:
                r = await environment.exec(command=_CAPTURE, user="root", timeout_sec=300)
                self.logger.info(f"model.patch bytes: {(r.stdout or '').strip()}")
            except Exception as e:  # never mask the trial outcome
                self.logger.warning(f"patch capture failed: {e}")
