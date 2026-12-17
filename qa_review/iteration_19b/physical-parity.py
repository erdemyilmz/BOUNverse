"""Compare sources to 18B allowing only visual setup and mesh metadata additions."""
from pathlib import Path
import json,hashlib,re
q=Path(__file__).resolve().parent
rows=json.loads((q/'../iteration_18b/physical-source-parity.json').read_text())
for row in rows:
 s=(q/'../../frontend/src'/row['file']).read_text(encoding='utf8')
 if row['file']=='world.ts':
  s=s.replace('this.environment.lawn.setEnabled(enabled&&!this.synthetic);if(this.production)this.production.wind.lawn=this.environment.lawn;','')
 if row['file']=='infrastructure.ts':
  s=re.sub(r"\n +if\(s.id==='gm-court-fence'&&n%6[^\n]+post.userData.courtInfill=true;\n +",'',s)
  s=re.sub(r"if\(s.id==='gm-court-fence'\)\{\s+wire.userData.courtInfill=true;\s+wire.userData.courtPanel=\[p,q,pa,qa,distance\+stations\[n\],distance\+stations\[n\+1\]\];\s+\}\s+","",s)
 row['after']=hashlib.sha256(s.replace('\n','\r\n').encode()).hexdigest()
 row['unchanged']=row['after']==row['before']
print(rows)
assert all(row['unchanged'] for row in rows)
(q/'published-physical-parity.json').write_text(json.dumps(rows,indent=2))
