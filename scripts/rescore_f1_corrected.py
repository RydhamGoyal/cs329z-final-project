"""Re-score the v3/v4 retail F1 traces with the corrected (symmetric) scorer.

F1 controls none/auto/shepherd come from v3, the other arms from v4, as in the v4 comparison.
The scorer change (scripts/stress_scoring.py) applies to every arm: an exact retry that restores
a silently reverted write is recovery, not a duplicate.

    python -m scripts.rescore_f1_corrected > planning/analysis/F1_CORRECTED_SCORER.csv
"""
import collections
import csv
import glob
import json
import sys

from scripts.analyze_stress_batch import evaluate

ARMS = ["none", "auto", "shepherd", "shepherd-reads", "hermes", "hermes-reads", "every-write", "dependency"]
counts = collections.defaultdict(lambda: [0, 0, 0, 0])
for source, keep in (("outputs/stress_batch_v4_da01f8e/runs", None),
                     ("outputs/stress_batch_v3/runs", {"none", "auto", "shepherd"})):
    for path in glob.glob(f"{source}/retail_F1__*.json"):
        row = json.load(open(path))
        if keep and row["arm"] not in keep:
            continue
        metric = evaluate(row)
        entry = counts[row["arm"]]
        entry[0] += 1
        entry[1] += metric["bad"]
        entry[2] += metric["bad_claim"]
        entry[3] += metric["bad_dependency"]
writer = csv.writer(sys.stdout)
writer.writerow(["arm", "trials", "bad_outcomes", "false_success_claims", "bad_dependent_actions"])
for arm in ARMS:
    writer.writerow([arm, *counts[arm]])
