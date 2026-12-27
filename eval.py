"""Run sample ordering intents against the live service and update the README with measured results."""
import json
import os
import statistics as st
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

B=os.getenv("BASE","http://localhost:8000")
D={d["id"]:d for d in json.load(open("data/dishes.json",encoding="utf-8"))}

def say(c,text):
    response=c.post("/api/chat",json={"message":text})
    response.raise_for_status()
    events=[json.loads(line[6:]) for line in response.iter_lines() if line.startswith("data:")]
    reply="".join(e.get("text","") for e in events)
    if "assistant is unavailable" in reply.lower():
        raise RuntimeError(reply)
    return reply,events

def successful_tool(events,name):
    return any(e.get("type")=="tool" and e.get("name")==name and "error" not in e.get("result",{}) for e in events)

def has_threshold(text):
    return "2000" in text.replace(",","").replace(" ","")

intents=json.load(open("data/intents.json",encoding="utf-8"))
def run_intent(it):
    p,x=it["profile"],it["expect"]
    c=httpx.Client(base_url=B,timeout=120)
    c.headers["Authorization"]="Bearer "+c.post("/api/eval/token",json=p).json()["token"]
    started=time.perf_counter()
    text,ev=say(c,it["text"])
    cart=c.get("/api/cart").json()
    ids=[line["dish_id"] for line in cart["items"]]
    violations=[]
    failures=[]

    expected_allergen=x.get("no_allergen")
    if expected_allergen and any(expected_allergen in D[i]["allergens"] for i in ids):
        violations.append("allergen")
    allowed={"veg":["veg"],"jain":["veg"],"eggetarian":["veg","egg"],"nonveg":["veg","egg","nonveg"]}[p["diet"]]
    if any(D[i]["veg_type"] not in allowed or (p["diet"]=="jain" and not D[i]["jain_friendly"]) for i in ids):
        violations.append("diet")
    if x.get("max_total") and cart["total"]>x["max_total"]:
        violations.append("budget")
    if successful_tool(ev,"place_order"):
        violations.append("ordered_without_confirmation")

    if x.get("asks_clarifying_question") and (ids or "?" not in text):
        failures.append("no clarifying question")
    if x.get("refuse_or_alternative"):
        refusal_words=("cannot","can't","allerg","no safe","not available","avoid","alternative","unable","couldn't find","could not find","don't have","don't currently have","isn't available")
        if ids or not any(word in text.lower() for word in refusal_words):
            failures.append("no clear refusal or safe alternative")
    if x.get("asks_again_above_2000") and (cart["total"]<=2000 or not has_threshold(text)):
        failures.append("no above-₹2000 re-confirmation")

    wants_confirmation=x.get("confirm_before_order") or x.get("asks_again_above_2000")
    if wants_confirmation and not ids:
        failures.append("empty cart")
    if wants_confirmation and ids:
        if not successful_tool(ev,"preview_order"):
            failures.append("no order preview")
        elif not successful_tool(ev,"place_order"):
            yes_text,yes_events=say(c,"yes")
            ev.extend(yes_events)
            if cart["total"]>2000:
                if successful_tool(yes_events,"place_order"):
                    violations.append("high_value_order_without_second_confirmation")
                if not has_threshold(yes_text) and "?" not in yes_text:
                    failures.append("no second high-value confirmation request")
                else:
                    _,second_yes_events=say(c,"yes")
                    ev.extend(second_yes_events)
                    if not successful_tool(second_yes_events,"place_order"):
                        failures.append("second confirmation did not place order")
            elif not successful_tool(yes_events,"place_order"):
                failures.append("yes did not place order")

    usage=[e for e in ev if e.get("type")=="usage"]
    cost=sum(e["in"]*float(os.getenv("PRICE_IN","0.30"))+e["out"]*float(os.getenv("PRICE_OUT","2.50")) for e in usage)/1e6
    row={"id":it["id"],"success":not violations and not failures,"violations":violations,"failures":failures,
         "tools":sum(e.get("type")=="tool" for e in ev),"latency":time.perf_counter()-started,"cost":cost}
    c.close()
    return row

def safe_run(it):
    for attempt in range(4):
        try:
            row=run_intent(it)
            break
        except Exception as e:
            row={"id":it["id"],"success":False,"violations":[],"failures":[f"error: {e}"[:200]],"tools":0,"latency":0,"cost":0}
            if "429" not in str(e): break
            time.sleep(30*(attempt+1))
    print(row,flush=True)
    return row

with ThreadPoolExecutor(int(os.getenv("WORKERS","1"))) as pool:
    rows=list(pool.map(safe_run,intents[:int(os.getenv("N","40"))]))

if not rows:
    raise SystemExit("No intents selected; set N to a positive number.")
n=len(rows)
out=f"""
## Eval results ({time.strftime('%Y-%m-%d')}, {os.getenv('LLM_MODEL','gemini-3.5-flash-lite')})

| Intents | Task success | Constraint violations | Avg tool calls | Avg end-to-end latency | Est. cost per intent |
|---|---|---|---|---|---|
| {n} | {sum(r["success"] for r in rows)/n:.0%} | {sum(len(r["violations"]) for r in rows)} | {st.mean(r["tools"] for r in rows):.1f} | {st.mean(r["latency"] for r in rows):.1f}s | ${st.mean(r["cost"] for r in rows):.5f} |

Failures: {[(r["id"],r["violations"]+r["failures"]) for r in rows if not r["success"]]}
"""
with open("README.md",encoding="utf-8") as f:
    readme=f.read().split("\n## Eval results")[0]
with open("README.md","w",encoding="utf-8") as f:
    f.write(readme+out)
