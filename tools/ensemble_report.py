import os, sys, json, datetime, pathlib, argparse
from typing import List
try:
    from openai import OpenAI
except Exception:
    print('ERROR: openai package not installed (CI installs it).'); sys.exit(1)

TODAY = (datetime.datetime.now(datetime.UTC).date().isoformat()
         if hasattr(datetime, 'UTC') else datetime.date.today().isoformat())

PLANNER    = os.getenv('PLANNER_MODEL',    'gpt-4.1')
RESEARCHER = os.getenv('RESEARCHER_MODEL', 'gpt-4.1')
VALIDATOR  = os.getenv('VALIDATOR_MODEL',  'gpt-4.1-mini')
REDTEAM    = os.getenv('REDTEAM_MODEL',    'gpt-4.1')
JUDGE      = os.getenv('JUDGE_MODEL',      'gpt-4.1')
FALLBACKS = ['gpt-4.1', 'gpt-4.1-mini']

def client():
    key = os.getenv('OPENAI_API_KEY')
    if not key:
        print('ERROR: OPENAI_API_KEY not set for this process.'); sys.exit(2)
    base = os.getenv('OPENAI_BASE_URL') or 'https://api.openai.com/v1'
    return OpenAI(api_key=key, base_url=base)

def call(model, system, user, max_tokens=800, temperature=0.2):
    c = client()
    tried = []
    chain = [model] + [m for m in FALLBACKS if m != model]
    for m in chain:
        tried.append(m)
        try:
            r = c.chat.completions.create(
                model=m,
                messages=[{'role':'system','content':system}, {'role':'user','content':user}],
                max_tokens=max_tokens,
                temperature=temperature,
            )
            out = (r.choices[0].message.content if r and r.choices else '')
            if isinstance(out, str) and out.strip():
                return out
        except Exception:
            continue
    raise RuntimeError(f'All models failed: {tried}')

def read(path, default=''):
    p = pathlib.Path(path)
    return p.read_text(encoding='utf-8') if p.exists() else default

DEFAULT_PLANNER = (
  'You are the Chief Planner. Produce a concrete research plan: '
  '3–5 focused questions and which model should answer them (bullets).'
)
DEFAULT_RESEARCHER = (
  'You are the Researcher. For each question, draft concise findings '
  '(~200–300 words total). Keep claims crisp and checkable.'
)
DEFAULT_VALIDATOR = (
  'You are the Validator. Identify weak spots, contradictions, or '
  'unsupported claims. Provide a corrected, tighter version.'
)
DEFAULT_REDTEAM = (
  'You are the Adversary. Stress test assumptions. What could be wrong, '
  'missing, or adversarially exploited?'
)
DEFAULT_JUDGE = (
  'You are the Judge. Merge validator corrections + red-team risks. '
  'Output final brief: Summary (5 bullets), Key Signals (3–5), Actions (3).'
)

def load_topics(cfg_path):
    p = pathlib.Path(cfg_path)
    if not p.exists():
        return ['General systemic risk landscape']
    try:
        import yaml
        data = yaml.safe_load(p.read_text(encoding='utf-8')) or {}
        topics = data.get('topics') or []
        topics = [t for t in topics if isinstance(t, str)]
        return topics or ['General systemic risk landscape']
    except Exception:
        return ['General systemic risk landscape']

def append_trace(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as f:
        f.write(json.dumps(obj, ensure_ascii=False) + '\n')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sources', default='config/sources.yaml')
    ap.add_argument('--out-dir', default='reports')
    args = ap.parse_args()

    out_root = pathlib.Path(args.out_dir)
    daily = out_root / 'daily'
    logs  = out_root / '_logs'
    daily.mkdir(parents=True, exist_ok=True)
    logs.mkdir(parents=True, exist_ok=True)
    trace = logs / 'trace.jsonl'
    topics = load_topics(args.sources)
    append_trace(trace, {'ts': TODAY, 'stage':'start', 'topics': topics})

    planner_p   = read('prompts/planner.md', DEFAULT_PLANNER)
    researcher_p= read('prompts/researcher.md', DEFAULT_RESEARCHER)
    validator_p = read('prompts/validator.md', DEFAULT_VALIDATOR)
    redteam_p   = read('prompts/redteam.md',   DEFAULT_REDTEAM)
    judge_p     = read('prompts/judge.md',     DEFAULT_JUDGE)

    plan = call(PLANNER,    planner_p,    'Topics: ' + '; '.join(topics), max_tokens=900,  temperature=0.1)
    append_trace(trace, {'stage':'planner','model':PLANNER,'out':plan})
    research = call(RESEARCHER, researcher_p, plan,                  max_tokens=1100, temperature=0.2)
    append_trace(trace, {'stage':'research','model':RESEARCHER,'out':research})
    validated = call(VALIDATOR,  validator_p,  research,              max_tokens=900,  temperature=0.1)
    append_trace(trace, {'stage':'validator','model':VALIDATOR,'out':validated})
    critique = call(REDTEAM,    redteam_p,    validated,             max_tokens=700,  temperature=0.5)
    append_trace(trace, {'stage':'redteam','model':REDTEAM,'out':critique})
    final = call(JUDGE,      judge_p,      'Validated:\n'+validated+'\n\nRed-team:\n'+critique,
                 max_tokens=900, temperature=0.1)
    append_trace(trace, {'stage':'judge','model':JUDGE,'out':final})

    md = '# Power Stack Daily Ensemble Brief — ' + TODAY + '\n\n'
    md += '## Summary\n' + final + '\n\n---\n\n'
    md += '### Research Plan\n' + plan + '\n\n'
    md += '### Research Draft\n' + research + '\n\n'
    md += '### Validator Corrections\n' + validated + '\n\n'
    md += '### Red-Team Critique\n' + critique + '\n'
    out_md = (daily / (TODAY + '.md'))
    out_md.write_text(md, encoding='utf-8')
    print('Wrote:', out_md)
    print('Trace:', trace)

if __name__ == '__main__':
    main()
