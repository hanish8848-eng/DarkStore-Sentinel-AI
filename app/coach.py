"""Opt-in external coach: only scenario summary, no raw order data."""
import os
import httpx

def coach(summary):
    key=os.getenv("OPENAI_API_KEY")
    if not key:return {"advice":None,"status":"No API key configured. The deterministic recommendation remains available."}
    try:
        r=httpx.post("https://api.openai.com/v1/chat/completions",
           headers={"Authorization":"Bearer "+key},
           json={"model":os.getenv("OPENAI_MODEL","gpt-4o-mini"),"max_tokens":350,
                 "messages":[{"role":"system","content":"You are an operations planning assistant. Give 3 concise review checks and explain uncertainty. This is a hypothetical scenario, not a real order. Do not invent data, action confirmations, suppliers, costs or change quantities."},
                             {"role":"user","content":str(summary)}]},timeout=20)
        r.raise_for_status();return {"advice":str(r.json()["choices"][0]["message"]["content"])[:3000],"status":"Generated advice; human verification required."}
    except Exception:return {"advice":None,"status":"AI coach unavailable. Use the deterministic recommendation."}
