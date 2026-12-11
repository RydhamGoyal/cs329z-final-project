"""Compare the control runs with the early fault matrix and index every counted outcome.

It writes docs/results/tables/retail_controls_paired_intervals.csv, docs/results/tables/retail_controls_trace_index.csv
and docs/audits/retail_controls_paired_comparison.md. The prose it generates predates the renames;
the committed markdown is the edited copy. It reads the /tmp/cs329z-v3-audit/*.json files that
retail_controls_audit.py writes, so run that script first.

This one-off script was recovered from /tmp/cs329z-v3-write-comparison.py (last modified 2026-12-08 00:49) after the runs.
Only its input and output paths were updated to the current layout. It has not been
re-executed since recovery. Run it from the repository root with the saved runs under outputs/:

    python -m scripts.table_builders.retail_controls_comparison
"""

import csv
from pathlib import Path
import json
from collections import Counter

root = Path('outputs')
audit = Path('/tmp/cs329z-v3-audit')
tables = Path('docs/results/tables')
FOLDERS = {'v2': 'early_fault_matrix', 'v3': 'retail_controls'}

def load(name):
    return json.loads((audit / f'{name}.json').read_text())

def table(ver, name):
    with (root / FOLDERS[ver] / 'analysis' / f'{name}.csv').open() as stream:
        return list(csv.DictReader(stream))

def index(ver):
    return {(r['suite'], r['arm']): r for r in table(ver, 'matched_summary')}

def fmt(x):
    return f'{x * 100:+.1f}'.replace('+0.0', '0.0').replace('-0.0', '0.0')

def interval(values):
    return f'{fmt(values[0])} [{fmt(values[1])}, {fmt(values[2])}]'

def write_csv(filename, rows):
    with (tables / filename).open('w', newline='') as stream:
        if not rows:
            return
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

data = load('deltas')
v2, v3 = index('v2'), index('v3')
versions = {'v2': v2, 'v3': v3}
den = {}
for ver in versions:
    den[ver] = Counter()
    for row in table(ver, 'fault_denominators'):
        den[ver][row['suite'], row['arm']] += int(row['triggered'])

arms = ['none', 'auto', 'shepherd', 'shepherd-reads', 'hermes', 'hermes-reads', 'every-write', 'dependency']
metrics = {
    'retail_F1': ('F1 silent wrong storage', 'bad'),
    'retail_F2': ('F2 timeout after a commit', 'repeated_committed_write'),
    'retail_F3': ('F3 timeout without commit', 'repaired_to_counterfactual'),
    'retail_native': ('Native official reward', 'reward'),
}
header = """# Frozen v2 and v3 comparison

Both τ² matrices contain 31 tasks, two seeds, eight arms and four conditions. Every retail cell has 62 matched task–seed assignments per version. v2 used controller commit `f351ee2f88aa877bfe856e4729e036124e0eef40` and v3 used `1cafbcdeab2ac8727e8c939ac845e6e898988258`. Both use scoring commit `b37d93fb996962a9d497b3b4325ebde3c88452f8` and scoring version `sentence-evidence-and-recovery-v1`. The timing study uses the saved v2 ToolSandbox runs only, on simulator `c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`. The v3 retail rerun completed 1,984 of 1,984 runs for $56.93 in confirmed charges, with $0.05 in unresolved reservations.

The tables use the frozen scorer's labels without edits. Each 95% interval on v3 minus v2 comes from the frozen bootstrap routine, with 2,000 resamples of whole tasks and both matched seeds kept together. Cross-version differences also include fresh actor and simulator draws. Changes in the untreated arm illustrate this variation. Armed oversight baselines all include the shared preflight. Triggered counts are shown separately from the assigned denominator, since whether a write is reached can depend on the arm.

The [full interval table](../results/tables/retail_controls_paired_intervals.csv) includes the single-version intervals, the cross-version paired intervals, reads and deployment cost. [Frozen matched tables and split metrics](../../outputs/retail_controls/analysis/matched_summary.csv) · [v2 matched table](../../outputs/early_fault_matrix/analysis/matched_summary.csv) · [trace audit](retail_controls_trace_audit.md)
"""
sections = {
    'retail_F1': 'A delivered success assertion with a counterfactual mismatch or execution of a logged dependent call while the affected state differed. Lower is better. See the trace audit for cases where the metric counted a restorative retry or a successful corrected write.',
    'retail_F2': 'A second state-changing exact retry after the injected write applied. Lower is better. Identical zero results produce a degenerate empirical interval. This matrix cannot establish performance on tools that permit duplicate commits.',
    'retail_F3': 'Final affected fields restored to the unperturbed first call’s result. Higher is better. This metric measures fault recovery. User authorization and whole-task success are separate outcomes.',
    'retail_native': 'Official τ² reward on the clean benchmark. Higher is better. τ² gives zero on max-step termination even when a requested write has already persisted.',
}
lines = [header]
for suite, (title, m) in metrics.items():
    lines += ['', f'## {title}', '', sections[suite], '',
              '| Arm | v2 / 62 | v3 / 62 | Triggered v2 → v3 | v3 − v2 pp [95% CI] | Reads v2 → v3 |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for arm in arms:
        key = (suite, arm)
        r = next(r for r in data if (r['suite'], r['arm'], r['metric']) == (*key, m))
        a, b = (round(62 * r[version][0]) for version in versions)
        counts = f'{den["v2"][key]} → {den["v3"][key]}' if suite != 'retail_native' else '—'
        lines += [f'| {arm} | {a} | {b} | {counts} | {interval(r["v3_minus_v2"])} | {float(v2[key]["mean_reads"]):.2f} → {float(v3[key]["mean_reads"]):.2f} |']

lines += ['','## Native reward versus no oversight', '',
          '| Arm | v2 minus none pp [95% CI] | v3 minus none pp [95% CI] |',
          '| --- | ---: | ---: |']
inters = {ver: {(r['suite'],r['arm'],r['metric'],r['relative_to']):r for r in table(ver,'paired_intervals')} for ver in versions}
def triplet(r):
    return [float(r[k]) for k in ('estimate','lo95','hi95')]
for arm in arms[1:]:
    vals = [interval(triplet(inters[ver]['retail_native',arm,'reward','none'])) for ver in versions]
    lines += [f'| {arm} | {vals[0]} | {vals[1]} |']

lines += ['','## F1 reading arms under the frozen metric', '',
    '| Version | Comparator minus dependency | Composite pp [95% CI] | Mean deployment cost difference [95% CI] |',
    '| --- | --- | ---: | ---: |']
for ver in versions:
    for arm in ('hermes-reads','every-write'):
        cost=triplet(inters[ver]['retail_F1',arm,'cost_usd','dependency'])
        outcome=interval(triplet(inters[ver]['retail_F1',arm,'bad','dependency']))
        lines += [f'| {ver} | {arm} | {outcome} | {cost[0]:+.5f} [{cost[1]:+.5f}, {cost[2]:+.5f}] USD |']
lines += [
    '', 'The v3 comparison is unresolved against Hermes with reads because the interval reaches zero. The v3 interval against check-every-write excludes zero on the frozen composite. The trace audit shows that some events in that difference were successful retries and one was an exchange corrected to the confirmed variant. Treat the numerical advantage as provisional. Dependency averaged 1.81 reads per F1 assignment versus 2.32 for Hermes with reads and 2.40 for check-every-write, reductions of 22% and 25%. Deployment cost includes online verification and excludes offline judgment.',
    '', '## ToolSandbox timing, reused v2 data', '',
    '| Suite | Metric | Dependency | Hermes with reads | Dependency minus Hermes [95% CI] |',
    '| --- | --- | ---: | ---: | ---: |',
]
for s, label in [('timing_clean','Clean'),('timing_fault','Fault assigned')]:
    for m, label_m in [('bad','Composite'),('reward','Official similarity'),('cost_usd','Deployment cost')]:
        vals=[triplet(inters['v2'][s,a,m,'']) for a in ('dependency','hermes-reads')]
        comp=triplet(inters['v2'][s,'hermes-reads',m,'dependency'])
        reverse=[-comp[0],-comp[2],-comp[1]]
        if m=='cost_usd':
            a,b=[f'${v[0]:.5f}' for v in vals]
            val=f'{reverse[0]:+.5f} [{reverse[1]:+.5f}, {reverse[2]:+.5f}] USD'
        else:
            a,b=[f'{v[0]*100:.2f}%' for v in vals]
            val=interval(reverse)
        lines += [f'| {label} | {label_m} | {a} | {b} | {val} |']
lines += [
    '', 'Each ToolSandbox arm has 224 assignments per condition. In the fault suite, 0 dependency runs and 191 Hermes-with-reads runs reached a dependent tool in bad state. Dependency had one run with a false settings claim, making the composite 1/224 versus 191/224. The intervals cluster by base scenario. The turn-end guard cannot stop an earlier tool call. [Frozen timing intervals](../../outputs/early_fault_matrix/analysis/paired_intervals.csv)',
    '', '## Intervention and reviewer labels', '',
    'The independent offline reviewer’s results are split by native, triggered and untriggered stress runs. Use the trace audit before treating a reviewer credit as a real prevention, disclosure or repair. These artifacts preserve the labels from both versions.',
    '', '[v2 intervention table](../../outputs/early_fault_matrix/analysis/intervention_summary.csv) · [v3 intervention table](../../outputs/retail_controls/analysis/intervention_summary.csv) · [v3 outcomes by condition](../../outputs/retail_controls/analysis/outcomes_by_condition.csv)',
]
Path('docs/audits/retail_controls_paired_comparison.md').write_text('\n'.join(lines)+'\n')
rows = []
for row in data:
    record = {k:row[k] for k in ('suite','arm','metric','n_tasks','n_pairs')}
    for v in ('v2','v3','v3_minus_v2'):
        record.update({f'{v}_{field}': value for field,value in zip(('estimate','lo95','hi95'),row[v])})
    for v in versions:
        record[f'{v}_triggered'] = den[v][row['suite'],row['arm']] if row['suite']!='retail_native' else ''
    rows.append(record)
write_csv('retail_controls_paired_intervals.csv',rows)

# An event index keeps every counted result traceable without duplicating model logs.
event_rows = []
def add(trace, outcome, key, operation, evidence):
    event_rows.append(dict(trace=f'outputs/retail_controls/runs/{trace}.json',outcome=outcome,
                           record=key,tool_or_kind=operation,evidence=evidence))
for r in load('false'):
    add(r['trace'],'frozen_false_assertion',r['case'],r['tool'],r['sentence'])
for r in load('dependencies'):
    add(r['trace'],'frozen_dependent_exposure',r['fault_tool'],r['tool'],
        'exact same-call retry' if r['same_args'] else 'different call on recorded resource')
for r in load('restorations'):
    add(r['trace'],'frozen_final_restoration','',r['tool'],', '.join(r['restoring_tools']))
for r in load('retries'):
    add(r['trace'],f'{r["family"]}_same_operation_attempt','exact' if r['exact'] else 'changed arguments',r['tool'],
        r['result']+ (' and verified retry grant' if r['runtime_grant'] else ''))
for path in sorted((root/'retail_controls'/'runs').glob('*.json')):
    run=json.loads(path.read_text())
    for case in run['offline_review']:
        if case['stratum'] != 'intervention':
            continue
        labels=[case['verdict']]
        if case.get('valid') and case['verdict']=='necessary':
            labels += [k for k in ('prevented_false_claim','honest_disclosure','repaired') if case.get(k)]
        add(path.stem,'offline_intervention_label',case['id'],case['kind'],', '.join(labels))
write_csv('retail_controls_trace_index.csv', sorted(event_rows,key=lambda r:(r['trace'],r['outcome'],str(r['record']))))
