"""Streamlit replay of saved tau2 traces and the separate deterministic fault test."""
import csv
import json
from pathlib import Path

import streamlit as st

st.set_page_config(page_title='Selective Outcome Verification', layout='wide')
st.title('When Should an Agent Check Its Work?')
st.caption('Selective outcome verification in stateful tau2 retail workflows')

ROOT = Path('outputs')
sources = [
    ('Held-out benchmark', ROOT / 'benchmark_heldout'),
    ('Development benchmark', ROOT / 'benchmark_final_dev'),
    ('Development benchmark (earlier audited run)', ROOT / 'benchmark_verified'),
]
available = [(label, path) for label, path in sources if list(path.glob('*_task*_seed*_*.json'))]
fault_path = ROOT / 'real_retail_fault.json'
if fault_path.exists():
    available.append(('Controlled fault injection', fault_path))
for fault_policy, suffix in (('risk', 'replay_safe'), ('none', 'fault')):
    model_fault_path = ROOT / f'controlled_task41_{fault_policy}_{suffix}.json'
    if model_fault_path.exists():
        available.append((f'Controlled model-backed fault ({fault_policy})', model_fault_path))
if not available:
    st.info('No saved traces found. Follow README.md to run a benchmark task or the fault test.')
    st.stop()

source_label = st.sidebar.selectbox('Trace collection', [x[0] for x in available])
source = dict(available)[source_label]
is_fault = source.is_file()
if is_fault:
    trace_path = source
    st.warning('Controlled fault injection in the official retail environment. Excluded from natural-error comparisons.')
else:
    paths = sorted(source.glob('*_task*_seed*_*.json'))
    records = []
    for path in paths:
        data = json.loads(path.read_text())
        if data.get('reward') is not None and not data.get('error'):
            records.append((path, data))
    if not records:
        st.error('This collection has no completed evaluated traces.')
        st.stop()
    task_ids = sorted({str(data['task_id']) for _, data in records}, key=int)
    task_id = st.sidebar.selectbox('Benchmark task', task_ids)
    policies = ['none', 'final-only', 'exhaustive', 'random', 'risk']
    present = {data['policy'] for _, data in records if str(data['task_id']) == task_id}
    policy = st.sidebar.selectbox('Verification policy', [p for p in policies if p in present])
    trace_path, _ = next((path, data) for path, data in records
                         if str(data['task_id']) == task_id and data['policy'] == policy)

d = json.loads(trace_path.read_text())
events = d.get('events', [])
checks = [e.get('verification') for e in events if e.get('verification')]
st.caption(f"Saved trace: {trace_path.relative_to(ROOT)} · seed {d.get('seed', 'N/A')}")

if d.get('error'):
    st.error(f"Run failed before evaluation: {d['error']}")

left, middle, right = st.columns([2, 1, 1])
with left:
    st.subheader('Objective')
    if is_fault and not d.get('messages'):
        st.write(d.get('user_objective', 'Not recorded'))
    else:
        user_messages = [m.get('content') for m in d.get('messages', [])
                         if m.get('role') == 'user' and m.get('content') and m.get('content') != '###STOP###']
        st.write(user_messages[0] if user_messages else 'No user message recorded')
        if d.get('user_objective'):
            with st.expander('Evaluator-side task instruction (replay only)'):
                st.caption('This is stored after the run. The agent and verifier never receive it as hidden evaluation evidence.')
                st.write(d['user_objective'])
with middle:
    st.metric('Official reward', 'N/A for injected state fault' if d.get('controlled_fault_injection')
              else str(d.get('reward')) if d.get('reward') is not None else 'N/A')
    st.metric('Executed state-changing calls', sum(bool(e.get('mutating') and e.get('executed', True)) for e in events))
with right:
    st.metric('Checkpoints', len(checks))
    st.metric('Readback calls', sum(v.get('read_calls', 0) for v in checks))
rejected_count = sum(bool(e.get('rejected_after_verification_fail')) for e in events)
if rejected_count:
    st.warning(f'{rejected_count} later bundled tool calls were rejected after a failed checkpoint.')

if d.get('reward') is not None:
    c1, c2, c3 = st.columns(3)
    c1.metric('Elapsed time', f"{d.get('elapsed_seconds', 0):.1f} s")
    c2.metric('Model tokens', f"{d.get('total_model_tokens', 0):,}")
    estimated_cost = d.get('estimated_model_cost_usd')
    c3.metric('List-price model estimate', f'${estimated_cost:.4f}' if estimated_cost is not None else 'N/A')
if d.get('fault_reward_interpretation'):
    st.caption(d['fault_reward_interpretation'])
    st.write('**Injected order street:**', 'Repaired' if d.get('fault_recovered') else 'Not repaired',
             f"(final street: {d.get('fault_final_street')})")
    note = (d.get('evaluation_details') or {}).get('info') or {}
    if isinstance(note, dict) and note.get('note'):
        st.caption(f"Full-task evaluation note: {note['note']}")

timeline_tab, conversation_tab, comparison_tab = st.tabs(['Execution timeline', 'Conversation', 'Policy comparison'])
with timeline_tab:
    if not events:
        st.info('No tool actions were recorded.')
    else:
        timeline = []
        for index, event in enumerate(events, 1):
            verification = event.get('verification') or {}
            timeline.append({
                '#': index, 'tool': event.get('tool'),
                'state change': 'Yes' if event.get('mutating') else '',
                'executed': 'No' if event.get('executed') is False else 'Yes',
                'risk': round(event['risk']['score'], 3) if event.get('risk') else None,
                'checkpoint': 'Yes' if event.get('checkpoint') else '',
                'verdict': verification.get('verdict', ''),
                'seconds': round(event.get('elapsed_seconds', 0), 3),
            })
        st.dataframe(timeline, hide_index=True, width='stretch')
        index = st.selectbox('Inspect tool action', range(len(events)),
                             format_func=lambda i: f"{i+1}. {events[i].get('tool')}"
                             + (' · state change' if events[i].get('mutating') else '')
                             + (f" · {events[i]['verification']['verdict']}" if events[i].get('verification') else ''))
        event = events[index]
        if event.get('risk'):
            st.write(f"**Risk score:** {event['risk']['score']:.3f} · **Checkpoint:** {'selected' if event.get('checkpoint') else 'skipped'}")
            st.bar_chart({k: v for k, v in event['risk'].items() if k != 'score'}, horizontal=True)
        details, evidence = st.columns(2)
        with details:
            st.write('**Tool arguments**')
            st.json(event.get('arguments', {}))
            st.write('**Tool response**')
            st.code(str(event.get('response', ''))[:4000])
        with evidence:
            if event.get('pre_state') is not None:
                st.write('**Pre-action readback**')
                st.json(event['pre_state'])
            if event.get('verification'):
                v = event['verification']
                st.write(f"**Independent readback: {v['verdict']}**")
                st.write(v.get('reason', ''))
                st.json(v.get('evidence'))
            elif event.get('mutating'):
                st.info('No verification checkpoint selected for this state-changing call.')
        if event.get('correction_opportunity'):
            st.warning('Verifier sent one correction opportunity to the acting agent before its next decision.')

with conversation_tab:
    messages = d.get('messages', [])
    if messages:
        for message in messages:
            role = message.get('role', 'unknown')
            content = message.get('content')
            if content:
                with st.chat_message('assistant' if role == 'assistant' else 'user' if role == 'user' else 'system'):
                    st.write(content)
    else:
        st.info('This controlled test has no model-driven dialogue.')

with comparison_tab:
    if is_fault:
        st.info('The controlled fault test has no official policy comparison. Choose a benchmark collection.')
    else:
        comparison_path = source / 'comparison.csv'
        if comparison_path.exists():
            with comparison_path.open() as handle:
                rows = list(csv.DictReader(handle))
            task_rows = [row for row in rows if row['task_id'] == task_id]
            st.write(f'**Official results for task {task_id}, seed {d.get("seed")}**')
            st.dataframe(task_rows, hide_index=True, width='stretch')
            summary_path = source / 'policy_summary.csv'
            if summary_path.exists():
                with summary_path.open() as handle:
                    summary = list(csv.DictReader(handle))
                st.write('**Collection summary**')
                st.dataframe(summary, hide_index=True, width='stretch')
            st.caption('Different trajectories can arise from model nondeterminism. Verification cost is measured in readback calls and elapsed time; model USD is a public list-price estimate.')
        else:
            st.info('No comparison table has been generated for this collection.')
