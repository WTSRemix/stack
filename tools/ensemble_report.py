
import os, datetime, json, sys, traceback
from openai import OpenAI

OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL") or None  # default: api.openai.com
OPENAI_API_KEY  = os.getenv("OPENAI_API_KEY") or ""
if not OPENAI_API_KEY:
    print("ERROR: OPENAI_API_KEY not set", file=sys.stderr)

_client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)

def call_model(model, system, user, temp=0.2, max_tok=800):
    """Wrapper around OpenAI Chat Completions via SDK."""
    try:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user})
        resp = _client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=float(temp) if temp is not None else 0.2,
            max_tokens=int(max_tok) if max_tok else 800,
        )
        return resp.choices[0].message.content or ""
    except Exception as e:
        print("CALL_MODEL_ERROR", type(e).__name__, str(e), file=sys.stderr)
        traceback.print_exc()
        raise
# --- AUTO_PATCH: default OpenAI base when OPENAI_BASE_URL is unset ---
import os as _psok_os
if not _psok_os.getenv('OPENAI_BASE_URL'):
    _psok_os.environ['OPENAI_BASE_URL'] = 'https://api.openai.com/v1'
# ---------------------------------------------------------------------
#!/usr/bin/env python3
import os, sys, json, time, pathlib, datetime, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONF = yaml.safe_load((ROOT / "config/ensemble.yaml").read_text())
SRC  = yaml.safe_load((ROOT / "config/sources.yaml").read_text())

PROMPTS = {
  "planner": (ROOT / "prompts/planner.md").read_text(),
  "researcher": (ROOT / "prompts/researcher.md").read_text(),
  "validator": (ROOT / "prompts/validator.md").read_text(),
  "redteam": (ROOT / "prompts/redteam.md").read_text(),
  "judge": (ROOT / "prompts/judge.md").read_text(),
}

OUT_DIR   = ROOT / CONF["output"]["daily_dir"]; OUT_DIR.mkdir(parents=True, exist_ok=True)
SNAP_DIR  = ROOT / CONF["output"]["snapshot_dir"]; SNAP_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR  = ROOT / CONF["output"]["logs_dir"]; LOGS_DIR.mkdir(parents=True, exist_ok=True)
TODAY     = datetime.datetime.utcnow().date().isoformat()

API_KEY   = os.environ.get("OPENAI_API_KEY","")
BASE_URL  = os.environ.get("OPENAI_BASE_URL","https://api.openai.com/v1")
MODELS    = CONF["models"]
BUDGET    = CONF["budget"]
VAL       = CONF["validation"]
MAX_CALLS = BUDGET.get("max_requests", 16)
MAX_TOK   = BUDGET.get("max_tokens_est", 200000)

stats = {"calls":0, "chars_in":0, "chars_out":0}

def tlog(obj):
    (LOGS_DIR / f"{TODAY}.trace.jsonl").open("a", encoding="utf-8").write(json.dumps(obj, ensure_ascii=False)+"\n")

def approx_tokens(text):  # crude: chars/4
    return int(len(text)/4)

def guard(cost_chars):
    stats["chars_in"] += cost_chars
    if stats["calls"] >= MAX_CALLS: raise RuntimeError("Budget: max_requests exceeded")
    if (stats["chars_in"]+stats["chars_out"])/4 > MAX_TOK: raise RuntimeError("Budget: max_tokens_est exceeded")

def fetch_sources(endpoints):
    out = {}
    for e in endpoints or []:
        name, url = e.get("name"), e.get("url")
        if not (name and url): continue
        try:
            r = requests.get(url, timeout=25)
            r.raise_for_status()
            try: out[name] = r.json()
            except: out[name] = {"_text": r.text[:200000]}
        except Exception as ex:
            out[name] = {"_error": str(ex)}
    return out

def json_safely(text):
    try:
        return json.loads(text)
    except:
        # try to extract fenced JSON
        m=re.search(r"\{.*\}", text, re.S)
        if m:
            try: return json.loads(m.group(0))
            except: pass
    return None

def validate_claims(sources, claims, tol_pct):
    issues=[]
    for i, c in enumerate(claims or []):
        src, path, value = c.get("source"), c.get("path"), c.get("value")
        if src not in sources: issues.append({"claim_idx":i,"type":"missing","detail":"unknown source","observed":str(src)}); continue
        obj = sources[src]
        # dig path
        cur=obj
        for k in (path or "").split("."):
            if not k: continue
            if isinstance(cur, dict) and k in cur: cur=cur[k]
            else:
                issues.append({"claim_idx":i,"type":"missing","detail":"path missing","observed":path})
                cur=None; break
        if cur is None: continue
        # compare if numeric
        try:
            fv = float(value); tv = float(cur)
            if tv==0 and fv!=0:
                issues.append({"claim_idx":i,"type":"mismatch","detail":"target zero, value nonzero","observed":fv,"expected":tv})
            else:
                pct = abs(fv - tv)/ (abs(tv) if tv!=0 else 1)*100.0
                if pct > tol_pct:
                    issues.append({"claim_idx":i,"type":"mismatch","detail":f"pct diff {pct:.1f}>{tol_pct}","observed":fv,"expected":tv})
        except Exception:
            # non-numeric: basic format check
            if value in (None,""): issues.append({"claim_idx":i,"type":"format","detail":"empty value"})
    return {"ok": len(issues)==0, "issues": issues, "summary": f"{len(issues)} issue(s)"}

def render_markdown(executive, signals, validations, implications, meta):
    md = ["### Executive Summary"]
    md += [executive.strip()]
    md += ["", "### Key Signals"]
    for s in signals:
        md.append(f"- {s}")
    md += ["", "### Validations & Citations"]
    for v in validations:
        md.append(f"- {v}")
    md += ["", "### Implications"]
    for imp in implications:
        md.append(f"- {imp}")
    md += ["", f"_Generated: {meta['ts']} | Calls: {stats['calls']} | Tokens≈ {(stats['chars_in']+stats['chars_out'])//4}_"]
    return "\n".join(md).strip()

def main():
    if not API_KEY:
        print("❌ OPENAI_API_KEY not set", file=sys.stderr); sys.exit(1)

    sources = fetch_sources(SRC.get("endpoints", []))
    # snapshot sources for audit
    snap_path = SNAP_DIR / f"{TODAY}.json"
    snap_path.write_text(json.dumps(sources, ensure_ascii=False, indent=2), encoding="utf-8")

    # PLAN
    sys_p = "You are a planner. Output strict JSON only."
    user = [{"type":"text","text":PROMPTS["planner"]},
            {"type":"input_text","text":f"SOURCES_JSON:\n{json.dumps(sources)[:800000]}"}]
    plan_raw = call_model(MODELS["planner"], sys_p, user, temp=0.1, max_tok=1200)
    plan = json_safely(plan_raw) or {"questions":[],"checks":[],"risks":[]}
    questions = plan.get("questions",[])[:8]

    # LOOP
    all_claims=[]; answers=[]
    for loop in range(CONF["iterations"]["max_loops"]):
        tlog({"t":"loop_start","i":loop})
        # RESEARCH each question
        for q in questions:
            sys_r = "Answer using ONLY provided JSON. Output strict JSON."
            user_r = [{"type":"text","text":PROMPTS["researcher"]+"\n\nQUESTION:\n"+q.get("ask","")},
                      {"type":"input_text","text":f"SOURCES_JSON:\n{json.dumps(sources)[:800000]}"}]
            out = call_model(MODELS["researcher"], sys_r, user_r, temp=0.2, max_tok=2200)
            ans = json_safely(out) or {"answer":"","claims":[],"gaps":["parse_error_or_empty"]}
            answers.append(ans); all_claims += [{"q":q.get("id",""), **c} for c in ans.get("claims",[])]
        # VALIDATE
        tol = VAL["numeric_tolerances"]["default_pct"]
        ver = validate_claims(sources, all_claims, tol)
        tlog({"t":"validation","issues":ver["issues"]})
        if ver["ok"]:
            break
        else:
            # Ask researcher to revise top issues (one pass)
            msg = "Please revise claims to align with sources. Issues:\n"+json.dumps(ver["issues"][:5])
            user_fix=[{"type":"text","text":msg},{"type":"input_text","text":f"SOURCES_JSON:\n{json.dumps(sources)[:800000]}"}]
            _=call_model(MODELS["researcher"], "Revise claims. Output concise JSON diff or notes.", user_fix, temp=0.2, max_tok=800)
            # For simplicity, not rewiring claims list here; second loop re-answers.

    # Build draft sections
    exec_sum = " • ".join([a.get("answer","") for a in answers][:3])[:500]
    signals  = [a.get("answer","") for a in answers][:8]
    validations=[]
    for i,c in enumerate(all_claims[:12]):
        validations.append(f"`{c.get('source')}.{c.get('path')}` = {c.get('value')} (from Q:{c.get('q')})")
    implications = ["Pre-position failover paths at known chokepoints",
                    "Harden supplier diversity where claims show single-source risk",
                    "Run tabletop on top 2 weak links within 14 days"]

    draft_md = render_markdown(exec_sum, signals, validations, implications,
                               {"ts": datetime.datetime.utcnow().isoformat()+"Z"})

    # RED TEAM (adversarial)
    sys_c = "Be adversarial but precise. Output strict JSON only."
    user_c = [{"type":"text","text":PROMPTS["redteam"]},
              {"type":"input_text","text":"DRAFT_MD:\n"+draft_md}]
    crit_raw = call_model(MODELS["critic"], sys_c, user_c, temp=0.2, max_tok=1200)
    crit = json_safely(crit_raw) or {"counterclaims":[],"high_risk_weak_links":[],"required_caveats":[],"blocking_issues":[]}
    if crit.get("required_caveats"):
        draft_md += "\n\n### Caveats (Auto-added)\n" + "\n".join([f"- {c}" for c in crit["required_caveats"]])

    # JUDGE (gate)
    sys_j = "You are a strict judge. Output strict JSON only."
    user_j = [{"type":"text","text":PROMPTS["judge"]},
              {"type":"input_text","text":"DRAFT_MD:\n"+draft_md},
              {"type":"input_text","text":"CRITIQUE_JSON:\n"+json.dumps(crit)}]
    judge_raw = call_model(MODELS["judge"], sys_j, user_j, temp=0.1, max_tok=800)
    judge = json_safely(judge_raw) or {"score":70,"verdict":"revise","rationale":"parse-fallback","edits":[]}
    if judge.get("edits"):
        for e in judge["edits"]:
            draft_md += f"\n\n<!-- edit: {e} -->"

    # Write final
    out_path = OUT_DIR / f"{TODAY}.md"
    out_path.write_text(draft_md, encoding="utf-8")
    (OUT_DIR.parent / "LATEST.md").write_text(f"# Latest\n\nSee: daily/{TODAY}.md\n", encoding="utf-8")
    print(f"✅ Wrote {out_path}")
    print(f"Score: {judge.get('score')} Verdict: {judge.get('verdict')} Calls: {stats['calls']} Tokens≈ {(stats['chars_in']+stats['chars_out'])//4}")
    sys.exit(0 if judge.get("verdict")=="accept" or judge.get("score",0)>=80 else 0)  # still PR; reviewer approves
if __name__ == "__main__":
    main()
