#!/usr/bin/env python3
import os, sys, json, datetime, pathlib
from typing import List, Dict
from openai import OpenAI

"""
Minimal ensemble reporter using OpenAI SDK only.
Stages: planner -> researcher -> validator -> redteam -> judge
Outputs: reports/daily/YYYY-MM-DD.md, reports/_logs/trace.jsonl
Env models (with defaults): PLANNER_MODEL, RESEARCHER_MODEL, VALIDATOR_MODEL, REDTEAM_MODEL, JUDGE_MODEL
"""

TODAY = datetime.date.today().isoformat()
OUT_DIR = pathlib.Path(sys.argv[sys.argv.index("--out-dir")+1]) if "--out-dir" in sys.argv else pathlib.Path("reports")
SRC_YAML = pathlib.Path(sys.argv[sys.argv.index("--sources")+1]) if "--sources" in sys.argv else pathlib.Path("config/sources.yaml")

PLANNER   = os.getenv("PLANNER_MODEL",   "gpt-4.1")
RESEARCH  = os.getenv("RESEARCHER_MODEL","gpt-4.1")
VALIDATOR = os.getenv("VALIDATOR_MODEL", "gpt-4.1-mini")
REDTEAM   = os.getenv("REDTEAM_MODEL",   "gpt-4.1")
JUDGE     = os.getenv("JUDGE_MODEL",     "gpt-4.1")

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), base_url=(os.getenv("OPENAI_BASE_URL") or None))

def chat(model: str, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1200) -> str:
    msgs = []
    if system: msgs.append({"role":"system","content":system})
    msgs.append({"role":"user","content":user})
    r = client.chat.completions.create(model=model, messages=msgs, temperature=temperature, max_tokens=max_tokens)
    return (r.choices[0].message.content or "").strip()

def load_sources() -> Dict:
    # very simple loader; tolerate missing file
    if not SRC_YAML.exists():
        return {"topics":[
            "Semiconductor chokepoints (ASML EUV, TSMC 3nm, HBM)",
            "Climate-insurance stress (CA FAIR, FL uninsurance, reinsurance)",
            "Subsea + space infra (Red Sea cuts, Starlink scale)",
            "AI compute wars (capex, utilization, HBM bottleneck)",
            "Shadow systems (crypto illicit flows), info ops"
        ]}
    import yaml
    return yaml.safe_load(SRC_YAML.read_text(encoding="utf-8")) or {}

def write_trace(line: dict):
    tlog = OUT_DIR / "_logs" / "trace.jsonl"
    tlog.parent.mkdir(parents=True, exist_ok=True)
    with tlog.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    daily = OUT_DIR / "daily" / f"{TODAY}.md"
    daily.parent.mkdir(parents=True, exist_ok=True)

    src = load_sources()
    topics = src.get("topics", [])

    # 1) planner
    sys_p = "You are an ensemble planner that decomposes systemic risk monitoring into researchable tasks with clear acceptance criteria."
    user_p = "Given the following focus areas, produce 5-8 bullet tasks with specific, falsifiable checks and the exact figure(s) we must verify.\n\nFocus:\n- " + "\n- ".join(topics)
    plan = chat(PLANNER, sys_p, user_p, temperature=0.1, max_tokens=1000)
    write_trace({"stage":"planner","model":PLANNER,"content":plan})

    # 2) researcher
    sys_r = "You are a meticulous researcher. For each task, propose specific sources to check and list the 3-5 figures you expect to confirm. Do not fabricate links."
    research = chat(RESEARCH, sys_r, f"Tasks:\n{plan}\n\nReturn a structured plan with candidate sources (names/domains only).", temperature=0.2, max_tokens=1300)
    write_trace({"stage":"researcher","model":RESEARCH,"content":research})

    # 3) validator
    sys_v = "You are a validator. Identify claims that are high-risk of error, note missing caveats, and propose precise language with confidence labels."
    validate = chat(VALIDATOR, sys_v, f"Draft research plan:\n{research}\n\nReturn: bullet list of corrections/caveats + revised phrasing.", temperature=0.1, max_tokens=900)
    write_trace({"stage":"validator","model":VALIDATOR,"content":validate})

    # 4) red team
    sys_t = "You attack reasoning. Pose 5 strongest counterarguments or failure modes for the draft, and what additional data would falsify it."
    redteam = chat(REDTEAM, sys_t, f"Use this as the draft basis:\n{validate}", temperature=0.5, max_tokens=800)
    write_trace({"stage":"redteam","model":REDTEAM,"content":redteam})

    # 5) judge -> final brief
    sys_j = "You are the judge. Synthesize a concise, citable daily brief for executives. Include a 'What to watch' section with 3-5 items and a 'Confidence & Caveats'."
    brief = chat(JUDGE, sys_j, f"Inputs:\nPLAN:\n{plan}\n\nRESEARCH:\n{research}\n\nVALIDATION:\n{validate}\n\nREDTEAM:\n{redteam}\n\nReturn a 1-2 page Markdown brief.", temperature=0.2, max_tokens=1800)
    write_trace({"stage":"judge","model":JUDGE,"content":brief})

    # Write daily brief
    daily.write_text(brief + "\n", encoding="utf-8")
    print(f"Wrote {daily}")

if __name__ == "__main__":
    main()
