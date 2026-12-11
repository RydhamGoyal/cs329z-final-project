"""Which trials count. A trial is valid when it finished with a verifier reward and no exception,
and the model API did not end it (Codex turn failure on HTTP 429 after its own retries).

Imported by the analysis scripts and rerun_missing.py; infra_failure returns None for a valid trial.
"""
import json
from pathlib import Path


def infra_failure(trial: Path) -> str | None:
    result_path = trial / "result.json"
    if not result_path.exists():
        return "incomplete"
    result = json.loads(result_path.read_text())
    if result.get("exception_info"):
        return "exception:" + str(result["exception_info"].get("exception_type"))
    if ((result.get("verifier_result") or {}).get("rewards") or {}).get("reward") is None:
        return "no_reward"
    codex_log = trial / "agent" / "codex.txt"
    if codex_log.exists():
        text = codex_log.read_text(errors="replace")
        if '"turn.failed"' in text and "429" in text:
            return "rate_limited"
    return None
