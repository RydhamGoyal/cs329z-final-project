"""Deterministic fault injection for controller demonstration, not benchmark results."""
import csv
import random
from pathlib import Path
from selective_verify.core import risk, selected, verdict, save_trace

def main():
    out=Path('outputs'); out.mkdir(exist_ok=True)
    rows=[]
    for policy in ('none','final-only','exhaustive','random','risk'):
        score=risk('modify_pending_order_address').score
        check=selected(policy,score,random.Random(42),threshold=.55)
        evidence={'address':{'address1':'999 Wrong Road','zip':'94305'}}
        status,reason=verdict('modify_pending_order_address',{'address1':'999 Wrong Road'},evidence,'Please change my order address to 123 Main Street, 94305') if check else ('NOT_CHECKED','No checkpoint')
        row={'setting':'deterministic_fault_injection','policy':policy,'risk_score':score,'verification_calls':int(check),'detected_fault':int(status=='FAIL'),'official_reward':''}
        rows.append(row)
        save_trace(out/f'offline_{policy}.json',{'kind':'deterministic_fault_injection','user_objective':'Change address to 123 Main Street, 94305','events':[{'tool':'modify_pending_order_address','arguments':{'address1':'999 Wrong Road'},'mutating':True,'risk':score,'checkpoint':check,'verification':{'verdict':status,'reason':reason,'evidence':evidence} if check else None}],'official_reward':None})
    with (out/'offline_comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print(rows)
if __name__=='__main__':main()
