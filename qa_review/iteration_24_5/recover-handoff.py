"""Recover only PROJECT_HANDOFF string edits from the local saved project history.
No archived script is executed, and no publisher/runtime file is accessed or written.
"""
from pathlib import Path
import sqlite3,json,shlex,ast,re
q=Path('qa_review/iteration_24_5');c=sqlite3.connect(Path('C:/Users/serha/.codex/thread_history_1.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)
rows=c.execute("select item_id,created_at_ms,item_type,item_json from thread_items where item_type in ('fileChange','commandExecution') and instr(item_json,'PROJECT_HANDOFF.md')>0 and created_at_ms<1797891000000 order by created_at_ms").fetchall()
doc='';audit=[];U=object()
class P:
 def __init__(self,s):self.path=str(s)
 @property
 def root(self):return self.path=='PROJECT_HANDOFF.md'
def ev(n,env):
 global doc
 if isinstance(n,ast.Constant):return n.value
 if isinstance(n,ast.Name):return env.get(n.id,U)
 if isinstance(n,(ast.List,ast.Tuple)):return [ev(x,env)for x in n.elts]
 if isinstance(n,ast.BinOp)and isinstance(n.op,ast.Add):
  a,b=ev(n.left,env),ev(n.right,env)
  return a+b if a is not U and b is not U else U
 if isinstance(n,ast.Subscript):
  v=ev(n.value,env)
  if v is U:return U
  if isinstance(n.slice,ast.Slice):return v[slice(ev(n.slice.lower,env)if n.slice.lower else None,ev(n.slice.upper,env)if n.slice.upper else None,ev(n.slice.step,env)if n.slice.step else None)]
  return v[ev(n.slice,env)]
 if isinstance(n,ast.UnaryOp)and isinstance(n.op,ast.USub):return -ev(n.operand,env)
 if isinstance(n,ast.Attribute):
  v=ev(n.value,env)
  return v.path if isinstance(v,P)and n.attr=='name' else U
 if isinstance(n,ast.Call):
  args=[ev(x,env)for x in n.args]
  if any(x is U for x in args):return U
  if isinstance(n.func,ast.Name):
   if n.func.id=='Path':return P(args[0])
   if n.func.id=='chr':return chr(*args)
   if n.func.id=='len':return len(*args)
   return U
  if isinstance(n.func,ast.Attribute):
   v=ev(n.func.value,env);a=n.func.attr
   if isinstance(v,P):
    if not v.root:return U
    if a=='read_text':return doc
    if a=='read_bytes':return doc.encode('utf-8')
    if a in ['write_text','write_bytes']:
     value=args[0].decode('utf-8')if isinstance(args[0],bytes)else args[0]
     if isinstance(value,str):doc=value
     return len(value)
    if a=='exists':return True
   if isinstance(v,(str,bytes))and a in ['index','count','replace','strip','lstrip','rstrip','split','splitlines','join','encode','decode','startswith','endswith']:return getattr(v,a)(*args)
  return U
 if isinstance(n,ast.Compare):
  a=ev(n.left,env);b=ev(n.comparators[0],env)
  if a is U or b is U:return False
  return a==b if isinstance(n.ops[0],ast.Eq)else a in b if isinstance(n.ops[0],ast.In)else a!=b if isinstance(n.ops[0],ast.NotEq)else False
 return U
def body(nodes,env):
 for n in nodes:
  try:
   if isinstance(n,ast.Assign):
    value=ev(n.value,env)
    for t in n.targets:
     if isinstance(t,ast.Name):env[t.id]=value
   elif isinstance(n,ast.Expr):ev(n.value,env)
   elif isinstance(n,ast.If):body(n.body if ev(n.test,env)not in [False,U,None]else n.orelse,env)
  except (TypeError,ValueError,AttributeError,IndexError):pass
def patch(text,diff):
 src=text.splitlines();out=[];cursor=0;lines=diff.splitlines();i=0
 while i<len(lines):
  m=re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@',lines[i])
  if not m:i+=1;continue
  start=int(m[1])-1;out+=src[cursor:start];cursor=start;i+=1
  while i<len(lines)and not lines[i].startswith('@@'):
   line=lines[i];i+=1
   if not line:continue
   if line[0]in ' -':
    assert cursor<len(src)and src[cursor]==line[1:],('context',cursor,src[cursor:cursor+1],line)
    if line[0]==' ':out.append(src[cursor])
    cursor+=1
   elif line[0]=='+':out.append(line[1:])
 out+=src[cursor:];return '\n'.join(out)+'\n'
for id,t,typ,j in rows:
 r=json.loads(j);before=doc
 if typ=='fileChange':
  for ch in r.get('changes',[]):
   if not ch['path'].endswith('PROJECT_HANDOFF.md'):continue
   if ch['kind']['type']=='add':doc=ch['diff']
   elif ch['kind']['type']=='update':
    try:
     try:doc=patch(doc,ch['diff'])
     except AssertionError:
      if id!='exec-4167f46b-ab56-4211-82bd-e8e97ab8b03a':raise
      additions='\n'.join(x[1:]for x in ch['diff'].splitlines()if x.startswith('+'))+'\n'
      anchor='1. Read AGENTS and this handoff, then the final visual review and actual production manifest. Check Git status and the live server without altering them.'
      assert doc.count(anchor)==1
      doc=doc.replace(anchor,additions+anchor)
    except AssertionError as e:audit.append({'id':id,'error':str(e)})
 else:
  command=r.get('command')or''
  try:s=shlex.split(command)[-1]
  except ValueError:continue
  for m in re.finditer(r"@'\r?\n(.*?)\r?\n'@",s,re.S):
   code=m[1]
   if 'PROJECT_HANDOFF.md'not in code:continue
   if 'from pathlib import Path'in code or "Path('PROJECT_HANDOFF.md')"in code:
    try:body(ast.parse(code).body,{})
    except SyntaxError as e:audit.append({'id':id,'parse':str(e)})
   elif 'appendFileSync'in code:
    mm=re.search(r"appendFileSync\([^,]+,('(?:\\.|[^'\\])*')(?:\+head\+('(?:\\.|[^'\\])*'))?",code,re.S)
    if mm:
     first=ast.literal_eval(mm[1]);second=ast.literal_eval(mm[2])if mm[2]else''
     doc+=first+('0119ee8443b2eb79a869b2eafe71ac2c16c73a77'if mm[2]else'')+second
  if "$p='PROJECT_HANDOFF.md'"in s and '$prefix=@\''in s:
   m=re.search(r"\$prefix=@'\r?\n(.*?)\r?\n'@",s,re.S)
   if m:doc=m[1]+'\n'+doc
 if doc!=before:audit.append({'id':id,'bytes':len(doc.encode('utf-8')),'chars':len(doc),'lines':len(doc.splitlines())})
(q/'PROJECT_HANDOFF-recovered.md').write_text(doc,encoding='utf-8');(q/'handoff-recovery-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8');print(json.dumps(audit,indent=2));print('RECOVERED',len(doc),len(doc.splitlines()))
