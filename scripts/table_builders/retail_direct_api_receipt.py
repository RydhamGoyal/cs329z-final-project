"""Write the run receipt and the catalog scan for the direct-API retail replication.

It writes docs/results/tables/retail_direct_api_receipt.json and docs/results/tables/retail_direct_api_natural_store.json.

This one-off script was recovered from /tmp/cs329z-frontier-receipt.py (last modified 2026-12-08 18:37) after the runs.
Only its input and output paths were updated to the current layout. It has not been
re-executed since recovery. Run it from the repository root with the saved runs under outputs/
and the pinned tau2-bench checkout at ../tau2-bench:

    python -m scripts.table_builders.retail_direct_api_receipt
"""

from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3
from scripts.analyze_natural_store_defects import evaluate_run, pinned_catalog

root = Path('outputs/retail_direct_api')
out = Path('docs/results/tables')
read = lambda p: json.loads(p.read_text())
progress = read(root / 'progress.json')
manifest = read(root / 'manifest.json')
assert progress['status'] == 'complete' and progress['completed'] == progress['total'] == 112 and not progress['errors']
write = lambda name, data: (out / f'retail_direct_api_{name.lower()}.json').write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
trials = {}
for task in manifest['matrix']:
    path = root / 'runs' / f"{task['trial']}.json"
    trials[task['trial']] = (read(path), hashlib.sha256(path.read_bytes()).hexdigest())
statuses = Counter()
requests = defaultdict(Counter)
model_versions = defaultdict(set)
log_rows = {}
for path in sorted((root / 'calls').glob('*.jsonl')):
    for line in path.read_text().splitlines():
        row = json.loads(line)
        statuses[str(row['status'])] += 1
        model = row['model']
        rid = row['reservation']
        assert rid not in log_rows
        log_rows[rid] = row
        assert row['provider'] == 'openai'
        if row['status'] != 'completed':
            continue
        model_versions[model].add(row['response_model'])
        totals = requests[f"{row['channel']}::{model}"]
        usage = row['usage']; details = usage['prompt_tokens_details'] or {}; output = usage['completion_tokens_details'] or {}
        totals.update(calls=1, input_tokens=usage['prompt_tokens'], output_tokens=usage['completion_tokens'],
                      cached_input_tokens=details.get('cached_tokens') or 0,
                      cache_write_tokens=details.get('cache_write_tokens') or 0,
                      reasoning_tokens=output.get('reasoning_tokens') or 0,
                      charge_nano_usd=round(row['cost_usd'] * 10**9))
with sqlite3.connect(root / 'budget.sqlite') as ledger:
    entries = ledger.execute('SELECT id, reserved, actual FROM requests').fetchall()
    unresolved = [{"id": rid, "reservation_usd": cost / 10**9, "status": log_rows[rid]['status']}
                  for rid, cost, actual in entries if actual is None]
    assert len(entries) == len(log_rows) and {rid for rid, _, _ in entries} == log_rows.keys()
    assert progress['spent_usd'] == sum(actual or 0 for _, _, actual in entries) / 10**9
    assert progress['reserved_usd'] == sum(cost for _, cost, actual in entries if actual is None) / 10**9
    assert all(actual == round(log_rows[rid]['cost_usd'] * 10**9) for rid, _, actual in entries
               if log_rows[rid]['status'] == 'completed')
accepted_cost = round(sum(trace['provider_cost_usd'] for trace, _ in trials.values()), 9)
terminal = Counter(trace['termination_reason'] for trace, _ in trials.values())
write('RECEIPT', {**progress, 'runtime': manifest['runtime'], 'retail_pin': manifest['benchmark'],
                 'launch_pid': read(root / 'launch.json')['pid'], 'provider': 'openai', 'smoke': read(root / 'smoke.json'),
                 'predispatch_estimate_usd': 43.7874509, 'accepted_trace_cost_usd': accepted_cost,
                 'diagnostic_metered_usd': round(progress['spent_usd'] - accepted_cost, 9),
                 'requests_by_channel_and_model': requests, 'request_statuses': statuses,
                 'unsettled_requests': unresolved, 'termination_counts': terminal,
                 'response_model_versions': {key: sorted(values) for key, values in model_versions.items()},
                 'trace_sha256': {key: digest for key, (_, digest) in trials.items()}})
catalogs = pinned_catalog(Path('../tau2-bench'))
writes = []
for key, (trial, _) in trials.items():
    writes.extend({'trial': key, 'actor': trial['actor'], 'arm': trial['arm'], **event}
                  for event in evaluate_run(trial, catalogs))
write('NATURAL_STORE', writes)
print(accepted_cost, progress['reserved_usd'], terminal, statuses)
