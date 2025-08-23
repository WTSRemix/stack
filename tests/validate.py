import os, yaml, json, sys
ok=True
for base in ['workflows','simulations','interop','docker']:
  if not os.path.isdir(base): continue
  for dp,_,fns in os.walk(base):
    for fn in fns:
      path=os.path.join(dp,fn)
      if fn.endswith(('.yml','.yaml')):
        try: yaml.safe_load(open(path, 'r', encoding='utf-8'))
        except Exception as e: print("YAML ERROR:",path,e); ok=False
      if fn.endswith('.json'):
        try: json.load(open(path, 'r', encoding='utf-8'))
        except Exception as e: print("JSON ERROR:",path,e); ok=False
sys.exit(0 if ok else 1)
