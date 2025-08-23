#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os, sys, pathlib, datetime, json
from typing import Optional
try:
    from openai import OpenAI
except Exception:
    print("ERROR: openai SDK missing. Install with: python -m pip install --upgrade openai", file=sys.stderr)
    sys.exit(2)

DATE_UTC = datetime.datetime.utcnow().date().isoformat()

def read_text(p: pathlib.Path, max_chars: int = 16000) -> str:
    if not p.exists(): return ""
    return p.read_text(encoding="utf-8", errors="ignore")[:max_chars]

def latest_daily_report(daily_dir: pathlib.Path) -> Optional[pathlib.Path]:
    # prefer MAXPLUS, then any daily
    cands = sorted(daily_dir.glob("202*-*_MAXPLUS.md")) + sorted(daily_dir.glob("202*.md"))
    return cands[-1] if cands else None

def choose_client():
    key = os.getenv("OPENAI_API_KEY")
    base = os.getenv("OPENAI_BASE_URL","https://api.openai.com/v1").rstrip("/")
    if key:
        return ("openai", OpenAI(api_key=key, base_url=base))
    rok = os.getenv("OPENROUTER_API_KEY")
    if rok:
        return ("openrouter", OpenAI(api_key=rok, base_url="https://openrouter.ai/api/v1"))
    print("ERROR: set OPENAI_API_KEY or OPENROUTER_API_KEY.", file=sys.stderr)
    sys.exit(2)

def chat(client, model, system, user, temp=0.2, max_tokens=1600):
    r = client.chat.completions.create(
        model=model, temperature=temp, max_tokens=max_tokens,
        messages=[{"role":"system","content":system},{"role":"user","content":user}],
    )
    return r.choices[0].message.content

def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    mem_pack = root / "memory" / "context_pack.md"
    psm_doc  = root / "docs" / "power_stack_model.md"
    daily_dir = root / "reports" / "daily"
    brief_dir = root / "reports" / "brief"
    logs_dir  = root / "reports" / "_logs"
    for d in (daily_dir, brief_dir, logs_dir): d.mkdir(parents=True, exist_ok=True)

    last_daily = latest_daily_report(daily_dir)
    latest_txt = read_text(last_daily) if last_daily else ""
    memory_txt = read_text(mem_pack)
    psm_txt    = read_text(psm_doc)

    provider, client = choose_client()
    model = os.getenv("BRIEF_MODEL", "gpt-4.1")
    now_iso = datetime.datetime.utcnow().isoformat()+"Z"

    system = ("You are Power Stack Exec Brief, a concise operator-ready digest. "
              "Be aware of the Power Stack Model (PSM) and rolling memory. "
              "Output clean Markdown, dense and action-focused.")

    user = f"""TODAY_UTC: {DATE_UTC}
NOW: {now_iso}

### POWER STACK MODEL (PSM, excerpt)
{psm_txt}

### ROLLING CONTEXT MEMORY (clipped)
{memory_txt}

### SOURCE: LATEST DAILY REPORT (if present)
{latest_txt}

### TASK
Produce a 1-2 page Executive Brief that:
- starts with a 7-bullet 30s Snapshot (max one line each);
- lists What Changed (24h) with directionality and confidence;
- provides 48-72h Triggers with concrete thresholds and actions;
- calls out Shadow Systems and Arbitrage signals in one tight block;
- ends with Confidence and Gaps (what would falsify the view).
Use numbers with qualifiers; mark estimates; avoid fluff.
"""

    out_md = chat(client, model, system, user, temp=0.2, max_tokens=1600)
    out_path = brief_dir / f"{DATE_UTC}_ExecBrief.md"
    out_path.write_text(out_md, encoding="utf-8")

    trace = {
        "ts": now_iso, "provider": provider, "model": model,
        "inputs": {
            "daily_report": str(last_daily) if last_daily else None,
            "memory_bytes": len(memory_txt), "psm_bytes": len(psm_txt)
        },
        "output_file": str(out_path),
    }
    (logs_dir / f"trace_{DATE_UTC}_ExecBrief.jsonl").write_text(json.dumps(trace)+"\n", encoding="utf-8")
    print(f"OK Exec Brief: {out_path}")
    print(f"Trace: {logs_dir / ('trace_' + DATE_UTC + '_ExecBrief.jsonl')}")
if __name__ == "__main__":
    main()
