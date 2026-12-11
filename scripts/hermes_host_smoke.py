"""Exercise the installed plugin via the real Hermes loader and tool dispatcher, with no model key.

Run it with the Hermes checkout on PYTHONPATH and its own interpreter:
    PYTHONPATH=/path/to/hermes-agent:$PWD /path/to/hermes-agent/.venv/bin/python -m scripts.hermes_host_smoke
"""

import argparse
import json
import logging
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from selective_verify.hermes_host import CONSUME, PLUGIN, READ, WRITE, install_plugin


def smoke(home):
    os.environ["HERMES_HOME"] = str(home)
    # The plugin's demo adapter stores a wrong value on the first write only.
    os.environ["SV_HERMES_DEMO_WRONG_WRITE_ONCE"] = "1"
    install_plugin(home)
    (home / "config.yaml").write_text(f"plugins:\n  enabled:\n    - {PLUGIN}\n")

    from agent.turn_finalizer import apply_llm_output_transform
    from hermes_cli.plugins import get_plugin_manager, invoke_hook
    from plugins.plugin_storage import plugin_data_dir
    from tools.calls import handle_function_call
    from tools.registry import registry

    manager = get_plugin_manager()
    manager.discover_and_load()
    assert all(registry.get_entry(tool) is not None for tool in (WRITE, READ, CONSUME))
    assert manager.has_hook("transform_llm_output")
    session = "offline-smoke"
    expected = "ready"
    record = {"record_id": "sample"}

    def turn(index):
        turn_id = f"turn-{index}"
        invoke_hook("pre_llm_call", session_id=session, turn_id=turn_id,
                    user_message=f"Set demo record sample to {expected}, then use it.")
        return turn_id

    def call(tool, args, turn_id, suffix):
        response = handle_function_call(tool, args, session_id=session, turn_id=turn_id,
                                        tool_call_id=f"{turn_id}-{suffix}", task_id=session)
        return response if isinstance(response, dict) else json.loads(response)

    def transform(turn_id):
        agent = SimpleNamespace(session_id=session, model="recorded-smoke", platform="cli")
        return apply_llm_output_transform(
            agent, "Demo record sample has been updated.", turn_id=turn_id,
            logger=logging.getLogger("selective-verification-smoke"),
        )

    first = turn(1)
    assert call(WRITE, {**record, "value": expected}, first, "write")["ok"]
    observed = call(READ, record, first, "read")
    assert observed["value"] == "injected_wrong_value", observed
    blocked = call(CONSUME, record, first, "use")
    assert "error" in blocked and "user requested ready" in blocked["error"], blocked
    text, transformed, _ = transform(first)
    assert transformed and "can’t confirm" in text and "injected_wrong_value" in text
    invoke_hook("post_llm_call", session_id=session, turn_id=first)

    second = turn(2)
    assert call(WRITE, {**record, "value": expected}, second, "repair")["ok"]
    assert call(CONSUME, record, second, "use")["used_value"] == expected
    assert not transform(second)[1]
    invoke_hook("post_llm_call", session_id=session, turn_id=second)
    third = "turn-3"
    invoke_hook("pre_llm_call", session_id=session, turn_id=third,
                user_message="Do not set demo record sample to other.")
    assert "error" in call(WRITE, {**record, "value": "other"}, third, "no-auth")
    assert call(READ, record, third, "read")["value"] == expected
    receipts = [json.loads(line) for line in (plugin_data_dir(PLUGIN) / "receipts.jsonl").read_text().splitlines()]
    assert [(row["checkpoint"], row["status"]) for row in receipts] == [
        ("dependent_action", "MISMATCH"), ("success_claim", "MISMATCH"),
        ("dependent_action", "MATCH"), ("success_claim", "MATCH"),
    ]
    print("Hermes plugin loaded. Blocked the bad dependent write, qualified the success claim, and used the repaired value.")


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    with TemporaryDirectory(prefix="selective-hermes-smoke-") as temp:
        smoke(Path(temp))


if __name__ == "__main__":
    main()
