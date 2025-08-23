#!/usr/bin/env python3
import sys, json, yaml, datetime

def parse_time(s):
    return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))

def load_log(path):
    # CSV-ish lines: t, actor, action, detail, impact, evidence
    entries = []
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line=line.strip()
            if not line or line.startswith('#') or line.startswith('t,'): 
                continue
            parts=[p.strip() for p in line.split(',')]
            if len(parts)<3: 
                continue
            entry={'t':parts[0],'actor':parts[1],'action':parts[2],'detail':parts[3] if len(parts)>3 else ''}
            entries.append(entry)
    return entries

def score(sim_cfg, log):
    # Very simple scorer: time to first decision after first inject; counts for key actions
    inject_t = parse_time(sim_cfg['injects'][0]['t'])
    first_decision = None
    for e in log:
        try:
            et = parse_time(e['t'])
        except:
            continue
        if et >= inject_t:
            first_decision = et
            break
    score_total = 0.0
    weight_sum = 0.0
    report = {}
    if 'time_to_first_decision_m' in sim_cfg.get('scoring',{}):
        target = sim_cfg['scoring']['time_to_first_decision_m']['target']
        weight = sim_cfg['scoring']['time_to_first_decision_m']['weight']
        weight_sum += weight
        if first_decision:
            minutes = (first_decision - inject_t).total_seconds()/60.0
            val = max(0.0, min(1.0, (target / max(minutes, 1.0))))
            score_total += val*weight
            report['time_to_first_decision_m'] = {'actual': minutes, 'target': target, 'score': val}
        else:
            report['time_to_first_decision_m'] = {'actual': None, 'target': target, 'score': 0.0}
    # Add simple presence checks for common actions
    actions = [e['action'].lower() for e in log]
    for key,kw,wt in [('reroute_start_m','reroute',0.3),
                      ('manual_settlement_windows','manual settlement',0.2),
                      ('design_downgrade_plan_h','design',0.3)]:
        if key in sim_cfg.get('scoring',{}):
            weight_sum += sim_cfg['scoring'][key].get('weight',wt)
            found = any(kw in a for a in actions)
            score_total += (1.0 if found else 0.0)*sim_cfg['scoring'][key].get('weight',wt)
            report[key] = {'present': found, 'score': (1.0 if found else 0.0)}
    return {'score': round(score_total,3), 'weights': round(weight_sum,3), 'details': report}

def main():
    if len(sys.argv)<3:
        print("Usage: simulation_scorer.py <simulation.yaml> <scribe_log.csv>")
        sys.exit(1)
    sim = yaml.safe_load(open(sys.argv[1],'r',encoding='utf-8'))
    log = load_log(sys.argv[2])
    result = score(sim, log)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
