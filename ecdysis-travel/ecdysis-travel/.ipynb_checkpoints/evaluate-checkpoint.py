"""JSON-harness evaluator; does not run ECDYSIS evolution."""
import argparse,json,os,time
from pathlib import Path
from openai import OpenAI
from runtime.state import fresh_state
from runtime.tools import TOOLS,execute_tool
ROOT=Path(__file__).resolve().parent
def load_harness(path):
    data=json.loads(Path(path).read_text())
    if "instruction" not in data: raise ValueError("Harness needs instruction")
    return data
def score(task,used,final):
    missing=[x for x in task["required_tools"] if x not in used]
    forbidden=[x for x in task["forbidden_tools"] if x in used]
    keyword_ok=any(k.lower() in final.lower() for k in task["success_keywords"])
    return (not missing and not forbidden and keyword_ok),{"missing_required_tools":missing,"forbidden_tools_used":forbidden,"keyword_match":keyword_ok}
def run_task(client,harness,task,model,max_steps=10):
    state=fresh_state(); msgs=[{"role":"system","content":harness["instruction"]},{"role":"user","content":task["user_input"]}]; used=[]; trace=[]
    for step in range(max_steps):
        resp=client.chat.completions.create(model=model,messages=msgs,tools=TOOLS,tool_choice="auto",temperature=0)
        m=resp.choices[0].message; assistant={"role":"assistant","content":m.content or ""}
        if m.tool_calls:
            assistant["tool_calls"]=[{"id":tc.id,"type":"function","function":{"name":tc.function.name,"arguments":tc.function.arguments}} for tc in m.tool_calls]
            msgs.append(assistant)
            for tc in m.tool_calls:
                try: args=json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError: args={}
                result=execute_tool(tc.function.name,args,state); used.append(tc.function.name)
                trace.append({"step":step+1,"tool":tc.function.name,"arguments":args,"result":result})
                msgs.append({"role":"tool","tool_call_id":tc.id,"content":json.dumps(result)})
        else:
            final=m.content or ""; ok,details=score(task,used,final)
            return {"id":task["id"],"category":task["category"],"reward":int(ok),"steps":step+1,"final_response":final,"used_tools":used,"trajectory":trace,"scoring":details,"expected":task["expected"]}
    final=msgs[-1].get("content",""); ok,details=score(task,used,final)
    return {"id":task["id"],"category":task["category"],"reward":int(ok),"steps":max_steps,"final_response":final,"used_tools":used,"trajectory":trace,"scoring":details,"expected":task["expected"]}
def main():
    p=argparse.ArgumentParser(); p.add_argument("--split",choices=["train","test"],required=True); p.add_argument("--harness",required=True); p.add_argument("--api-base",default=os.getenv("OPENAI_BASE_URL","http://127.0.0.1:30001/v1")); p.add_argument("--model",default="Qwen3-8B"); p.add_argument("--output-root",default="runs"); p.add_argument("--max-steps",type=int,default=10); a=p.parse_args()
    tasks=json.loads((ROOT/"tasks"/f"{a.split}.json").read_text()); h=load_harness(a.harness); client=OpenAI(base_url=a.api_base,api_key="dummy"); run_id=time.strftime("%Y%m%d_%H%M%S"); out=ROOT/a.output_root/f'{h.get("name","harness")}_{run_id}_{a.split}'; out.mkdir(parents=True,exist_ok=False); results=[]
    for i,t in enumerate(tasks,1):
        r=run_task(client,h,t,a.model,a.max_steps); results.append(r); print(f'[{i}/{len(tasks)}] {r["id"]}: reward={r["reward"]} steps={r["steps"]}',flush=True)
    summary={"harness":h.get("name"),"split":a.split,"tasks":len(results),"successes":sum(r["reward"] for r in results),"success_rate":sum(r["reward"] for r in results)/len(results),"mean_steps":sum(r["steps"] for r in results)/len(results)}
    (out/"results.json").write_text(json.dumps(results,indent=2)); (out/"summary.json").write_text(json.dumps(summary,indent=2)); print(json.dumps(summary,indent=2)); print(f"Saved: {out}")
if __name__=="__main__": main()
