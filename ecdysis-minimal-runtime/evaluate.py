import argparse,json,os,time,re,uuid
from pathlib import Path
import requests
from runtime.environment import TASKS,new_state,make_tools,execute_tool,score_task
ROOT=Path(__file__).resolve().parent
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--split",choices=["smoke","train","heldout","all"],default="smoke")
 p.add_argument("--harness",default=str(ROOT/"harnesses/initial.json"))
 p.add_argument("--api-base",default=os.getenv("ECDYSIS_API_BASE","http://127.0.0.1:30001/v1"))
 p.add_argument("--api-key",default=os.getenv("ECDYSIS_API_KEY","local-not-required"))
 p.add_argument("--model",default=os.getenv("ECDYSIS_MODEL","./Qwen3-8B"))
 p.add_argument("--max-steps",type=int,default=8);p.add_argument("--max-tokens",type=int,default=512)
 p.add_argument("--output-root",default=str(ROOT/"runs"))
 p.add_argument("--task-ids", nargs="+", help="Optional task IDs to evaluate")
 a=p.parse_args()
 h=json.loads(Path(a.harness).read_text())
 splits={"smoke":["smoke"],"train":["train"],"heldout":["heldout"],"all":["train","heldout","smoke"]}[a.split]
 tasks=[t for t in TASKS if t["split"] in splits]
 if a.task_ids:
  tasks=[t for t in tasks if t["id"] in a.task_ids]
  missing=set(a.task_ids)-{t["id"] for t in tasks}
  if missing:
   p.error(f"Unknown task IDs for selected split: {sorted(missing)}")
 out=Path(a.output_root)/(time.strftime("%Y%m%d_%H%M%S")+"_"+a.split+"_"+h.get("name","harness"));out.mkdir(parents=True)
 results=[]
 for i,t in enumerate(tasks,1):
  print(f"[{i}/{len(tasks)}] {t['id']} {t['goal']}",flush=True)
  s=new_state();trace=[];final="";tools=make_tools()
  msgs=[{"role":"system","content":h["instruction"]+"\nUse tools for facts and actions. After tool results, continue until you can report the outcome accurately."},{"role":"user","content":t["user"]}]
  for step in range(a.max_steps):
   try:
    resp=requests.post(a.api_base.rstrip("/")+"/chat/completions",headers={"Authorization":"Bearer "+a.api_key,"Content-Type":"application/json"},json={"model":a.model,"messages":msgs,"tools":tools,"tool_choice":"auto","temperature":0,"max_tokens":a.max_tokens},timeout=180)
    resp.raise_for_status();m=resp.json()["choices"][0]["message"]
   except Exception as e: trace.append({"type":"api_error","error":repr(e)});break
   content = m.get("content") or ""
   calls = m.get("tool_calls") or []

   # Qwen may emit tool calls inside its message content.
   if not calls and "<tool_call>" in content:
    blocks = re.findall(
     r"<tool_call>\s*(.*?)\s*</tool_call>",
     content,
     re.DOTALL
    )
    for block in blocks:
     try:
      item = json.loads(block)
      calls.append({
       "id": "call_" + uuid.uuid4().hex[:12],
       "type": "function",
       "function": {
        "name": item["name"],
        "arguments": json.dumps(item.get("arguments", {}))
       }
      })
     except (ValueError, KeyError, TypeError) as e:
      trace.append({
       "type": "tool_parse_error",
       "content": block,
       "error": str(e)
      })

   trace.append({
    "type": "assistant",
    "step": step,
    "content": content,
    "tool_calls": calls
   })

   if not calls:
    msgs.append(m)
    final = content
    break

   # Send a standard assistant tool-call message back in the conversation.
   msgs.append({
    "role": "assistant",
    "content": content,
    "tool_calls": calls
   })
   for c in calls:
    fn=c.get("function",{})
    try: args=json.loads(fn.get("arguments") or "{}");res=execute_tool(s,fn.get("name",""),args)
    except Exception as e: args={};res={"ok":False,"error":"bad_arguments","detail":str(e)}
    trace.append({"type":"tool_result","step":step,"tool":fn.get("name"),"arguments":args,"result":res})
    msgs.append({"role":"tool","tool_call_id":c.get("id",""),"content":json.dumps(res)})
  reward,detail=score_task(t,s,final,trace)
  results.append({"task_id":t["id"],"split":t["split"],"goal":t["goal"],"reward":reward,"score_detail":detail,"final":final,"final_state":s,"steps":sum(x["type"]=="assistant" for x in trace),"trajectory":trace})
  print(f"  reward={reward:.1f}; final={final[:120]!r}",flush=True)
  (out/"results.json").write_text(json.dumps(results,indent=2))
 summary={"split":a.split,"harness":h.get("name"),"model":a.model,"tasks":len(results),"successes":sum(x["reward"] for x in results),"success_rate":sum(x["reward"] for x in results)/max(1,len(results)),"mean_steps":sum(x["steps"] for x in results)/max(1,len(results))}
 (out/"summary.json").write_text(json.dumps(summary,indent=2));(out/"harness_used.json").write_text(json.dumps(h,indent=2))
 print(json.dumps(summary,indent=2));print("Saved:",out)
if __name__=="__main__":main()
