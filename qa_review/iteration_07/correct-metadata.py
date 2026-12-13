"""Correct only provenance labels, preserving all recorded test observations."""
import json
from pathlib import Path
root=Path('qa_review/iteration_07')
for name in ['live-walks.json','final-live-walks.json','resumed-live-walks.json','developer-walks.json','diagnostics-walks.json']:
 p=root/name
 if p.exists():
  r=json.loads(p.read_text());r['dataset']='Live campus export at time of run; no archived request interception.';p.write_text(json.dumps(r,indent=2))
p=root/'fixtures-walks.json'
r=json.loads(p.read_text());r['dataset']='Isolated synthetic infrastructure fixture served through Playwright routing; no campus source files were changed.';p.write_text(json.dumps(r,indent=2))
