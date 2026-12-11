"""Replay a recorded ToolSandbox timing case through native tools without a model key.

Feeds the recorded model responses back in order and checks that tool calls, dialogue,
final state, the native score and the timing counters all match the recording.
    python -m scripts.replay_toolsandbox_timing outputs/native_matrix/timing/<case>
The ToolSandbox checkout must be on PYTHONPATH.
"""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from openai.types.chat import ChatCompletion
from tool_sandbox.cli.utils import resolve_scenarios
from tool_sandbox.common.execution_context import RoleType
from tool_sandbox.common.tool_discovery import ToolBackend

from .toolsandbox_pilot import PilotAgent, PilotUser
from .toolsandbox_timing import Timing, TimingAgentMixin, TimingEnvironment


class OrderedResponses:
    def __init__(self, records):
        self.records = records
        self.index = 0

    def complete(self, role, messages, tools):
        if self.index >= len(self.records):
            raise ValueError(f"Missing response to {role} at position {self.index}")
        row = self.records[self.index]
        if row["role"] != role:
            raise ValueError(f"Response {self.index} belongs to {row['role']}, requested by {role}")
        self.index += 1
        return ChatCompletion.model_validate(row["response"])


class ReplayTimingAgent(TimingAgentMixin, PilotAgent):
    pass


def read_trajectory(directory, scenario):
    trajectory = directory / "trajectories" / scenario
    conversation = json.loads((trajectory / "conversation.json").read_text())
    calls = [(entry["role"], call["function"]["name"], json.loads(call["function"]["arguments"]))
             for entry in conversation for call in entry.get("tool_calls", ())]
    spoken = [(entry["role"], entry["content"]) for entry in conversation
              if entry["role"] in {"user", "assistant"} and entry.get("content")]
    db = json.loads((trajectory / "execution_context.json").read_text())["_dbs"]
    # ToolSandbox generates new IDs and clock values even for the same effect.
    # Preserve all semantic setting and message fields in the final snapshot.
    state = {}
    for namespace in ("SETTING", "MESSAGING"):
        rows = db[namespace]
        final_index = max(row["sandbox_message_index"] for row in rows)
        state[namespace] = [{key: value for key, value in row.items()
                             if key not in {"sandbox_message_index", "message_id", "creation_timestamp"}}
                            for row in rows if row["sandbox_message_index"] == final_index]
    return calls, spoken, state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    args = parser.parse_args()
    summary = json.loads((args.recording / "summary.json").read_text())
    scenario = summary["scenario"]
    rows = [json.loads(line) for line in (args.recording / "model_calls.jsonl").read_text().splitlines()]
    recorder = OrderedResponses(rows)
    timing = Timing(summary["policy"], scenario, summary["timing"]["fault_assigned"])
    actor = ReplayTimingAgent(recorder)
    actor.timing = timing
    selected = resolve_scenarios([scenario], ToolBackend.DEFAULT)[scenario]
    with TemporaryDirectory(prefix="cs329z-toolsandbox-replay-") as temp:
        result = selected.play_and_evaluate(
            roles={RoleType.USER: PilotUser(recorder), RoleType.AGENT: actor,
                   RoleType.EXECUTION_ENVIRONMENT: TimingEnvironment(timing)},
            output_directory=Path(temp),
            scenario_name=scenario,
        )
        if read_trajectory(args.recording, scenario) != read_trajectory(Path(temp), scenario):
            raise ValueError("Replay produced different calls, spoken dialogue, or persisted state")
        if abs(result.evaluation_result.similarity - summary["similarity"]) > 1e-8:
            raise ValueError("Replay changed the native benchmark score")
    if recorder.index != len(rows):
        raise ValueError("Replay left unused model responses")
    checks = {key: getattr(timing, key) for key in ("fault_triggered", "blocked_dependencies",
                                                  "bad_dependencies_executed")}
    if any(value != summary["timing"][key] for key, value in checks.items()):
        raise ValueError("Replay took a different controller path")
    print(json.dumps({"replayed_model_responses": recorder.index, "scenario": scenario,
                      "native_similarity": summary["similarity"], **checks}))


if __name__ == "__main__":
    main()
