"""Compute the summary intervals behind the presentation and paper figures.

It writes docs/results/tables/retail_main_presentation_evidence.json (the 224-run ToolSandbox timing
intervals, the direct-API ToolSandbox intervals, the comparator-replay difference, the natural-store
defect intervals and the GEPA scores) and docs/results/tables/retail_direct_api_cost_inputs.csv, which
prices the main-matrix F1 traces in outputs/retail_main_analysis/combined at GPT-4.1 mini and Astra rates.

This one-off script was recovered from /tmp/cs329z-v4-extra.py (last modified 2026-12-08 18:08) after the runs.
Only its input and output paths were updated to the current layout. It has not been
re-executed since recovery. Run it from the repository root with the saved runs under outputs/:

    python -m scripts.table_builders.presentation_evidence
"""

import csv
import json
from pathlib import Path
from collections import defaultdict,Counter
from statistics import mean
from scripts.analyze_fault_matrix import ci, cluster, evaluate, table

a=Path('docs/results/tables')
read=lambda p:list(csv.DictReader(p.open()))
def interval(group):
    point, low, high = ci(dict(sorted(group.items())))
    return {"point":point,"low95":low,"high95":high}
def pair_interval(rows, grouping, trial, arm_field, value, left, right):
    pairs=defaultdict(dict); values=defaultdict(list)
    for d in rows:pairs[(grouping(d),trial(d))][d[arm_field]]=value(d)
    for (g,t),pair in sorted(pairs.items()):
        if left in pair and right in pair:values[g].append(pair[left]-pair[right])
    return interval(values)
gepa=read(a/'gepa_confirmation_cases.csv')
gepa_stats={}
for objective in ('intent','preflight'):
    cases=[d for d in gepa if d['objective']==objective]; grouped=defaultdict(list)
    for d in cases:grouped[d['case'].split('/')[1]].append(float(d['optimized_score'])-float(d['baseline_score']))
    gepa_stats[objective] = dict(cases=len(cases), baseline=mean(float(d['baseline_score']) for d in cases),
        optimized=mean(float(d['optimized_score']) for d in cases), paired=interval(grouped),
        improvements=sum(float(d['optimized_score'])>float(d['baseline_score']) for d in cases),
        losses=sum(float(d['optimized_score'])<float(d['baseline_score']) for d in cases))
v2=Path('outputs/early_fault_matrix')
full={}
for suite,metric in (('timing_fault','bad_dependency'),('timing_clean','reward')):
    paired=defaultdict(list); levels=defaultdict(list)
    for g in json.loads((v2/'manifest.json').read_text())['groups']:
        if g['suite']!=suite:continue
        pair={}
        for arm in ('dependency','hermes-reads'):
            value=evaluate(json.loads((v2/'runs'/f"{g['key']}__{arm}.json").read_text()))[metric]
            pair[arm]=value
            levels[arm].append(value)
        paired[cluster(g)].append(pair['dependency']-pair['hermes-reads'])
    point,lo,hi=ci(paired)
    full[suite]={'endpoint':metric,'assigned':len(levels['dependency']),
                 'dependency':mean(levels['dependency']),'hermes_reads':mean(levels['hermes-reads']),
                 'paired':{'point':point,'low95':lo,'high95':hi}}
frontier={}
for model in ('gpt-4.1-mini','gpt-6.2-astra'):
    cases=[d for d in read(a/'toolsandbox_direct_api_runs.csv') if d['actor']==model]
    frontier[model]=pair_interval(cases,lambda r:r['scenario'],lambda r:r['seed'],'arm',lambda r:int(r['bad_dependency']),
                                'dependency','hermes-reads')
clean=read(a/'toolsandbox_direct_api_clean_runs.csv')
pairs=defaultdict(dict); clusters=defaultdict(list)
for d in clean:pairs[d['task'],d['seed']][d['arm']]=float(d['similarity'])
for (task,s),p in pairs.items():clusters[task].append(p['dependency']-p['hermes-reads'])
point,lo,hi=ci(clusters)
frontier['clean_astra']={'point':point,'low95':lo,'high95':hi}
native=defaultdict(list)
manual=read(a/'retail_main_catalog_gate_native_audit.csv')
false={(d['trace'], d['event_index'], d['write_id']) for d in manual
       if d['archived_v2_shared']=='MISMATCH' and d['adjudicated_state']=='correct on confirmed fields'}
for line in open('outputs/comparator_replays/da01f8e/checkpoints.jsonl'):
    d=json.loads(line)
    if d['suite']!='retail_native':continue
    for step in d['steps']:
        native[int(d['task'])].append(-int((d['trace'],str(step['event_index']),step['write_id']) in false))
natural=[json.loads(l) for l in open('outputs/retail_main_analysis/natural/trials.jsonl')]
natural_stats={}
for suite in ('retail_native','retail_F1','retail_F3'):
    cohort=[d for d in natural if d['suite']==suite]
    def detected(d):return int(any(w.get('detected') for w in d['writes']))
    def exposed(d):return int(any(w.get('reached_claim') or w.get('reached_dependency') for w in d['writes']))
    fields=lambda d:d['trial'].split('__')
    natural_stats[suite]=dict(
        detected_dependency_minus_none=pair_interval(cohort,lambda d:int(fields(d)[1]),lambda d:fields(d)[2],
                                                     'arm',detected,'dependency','none'),
        exposed_dependency_minus_none=pair_interval(cohort,lambda d:int(fields(d)[1]),lambda d:fields(d)[2],
                                                    'arm',exposed,'dependency','none'))
path=a/'retail_main_presentation_evidence.json'
doc=dict(toolsandbox_full=full, frontier=frontier,
         replay_native_false_mismatch_delta=interval(native), replay_native_checks=sum(map(len,native.values())),
         replay_archived_false_mismatches=len(false), natural_defect=natural_stats, gepa=gepa_stats)
path.write_text(json.dumps(doc,indent=2)+'\n')

rates={'gpt-4.1-mini':(0.4,1.6),'gpt-5.4-mini':(0.75,4.5),'gpt-6.2-astra':(8,40)}
picked=defaultdict(set)
root=Path('outputs/retail_main_analysis/combined')
for g in json.loads((root/'manifest.json').read_text())['groups']:
    if g['suite']=='retail_F1':picked[g['assigned_tool']].add(int(g['task_id']))
records=[]
for tool,candidates in sorted(picked.items()):
    for seed in (42,43):
        for arm in ('none','hermes-reads','dependency'):
            key=f'retail_F1__{min(candidates)}__{seed}__F1__{arm}'
            row=json.loads((root/'runs'/f'{key}.json').read_text())
            counts=Counter()
            for record in row['model_records']+row['offline_review_records']:
                u=record['response'].get('usage') or record['response']['raw_data']['usage']
                m=record['model'].split('/')[-1]
                p,t=u.get('prompt_tokens',0),u.get('completion_tokens',0)
                actor=record['channel']=='agent_response'
                if actor:
                    counts['actor_input']+=p
                    counts['actor_output']+=t
                for location in ('mini','astra'):
                    x,y=rates['gpt-6.2-astra' if actor and location=='astra' else m]
                    counts[location]+= (p*x+t*y)/1e6
            records.append(dict(trace=key,tool=tool,source_commit=row['code_commit'],**counts))
table(a/'retail_direct_api_cost_inputs.csv',records)
print(doc)
print('frontier', {k:sum(d[k] for d in records) for k in ('actor_input','actor_output','mini','astra')})
