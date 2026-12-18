// Stage a Pages directory from a verified build. With a CDN, keep content
// separate and use inventory metadata for a future publisher. No network I/O.
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {mime} from './static.mjs';
process.chdir(path.resolve(import.meta.dirname,'..'));
const folder=process.argv[2];
assert(['site-project','site-root'].includes(folder));
const report=JSON.parse(fs.readFileSync(folder+'.audit.json'));
const ready=folder+'-pages-'+report.digest.slice(0,12);
const objects=[];
const digest=b=>createHash('sha256').update(b).digest('hex');
assert.equal(digest(JSON.stringify(Object.entries(report.output).sort(([a],[b])=>a<b?-1:a>b?1:0))),report.digest);
assert(!fs.existsSync(ready),'Use a clean build workspace to stage the artifact');
for(const [name,meta] of Object.entries(report.output)){
 assert(/^[\w./-]+$/.test(name)&&!name.includes('..')&&!name.startsWith('/'));
 const source=folder+'/'+name,bytes=fs.readFileSync(source);
 assert.equal(digest(bytes),meta.sha256);
 if(name.startsWith('content/')){
  assert(name.startsWith('content/'+report.version+'/'));
  const type=mime[path.extname(name)];
  assert(type,'Unknown content type '+name);
  objects.push({key:name,contentType:type,cacheControl:'public, max-age=31536000, immutable',...meta});
  if(report.remote)continue;
 }
 const to=ready+'/'+name;
 fs.mkdirSync(path.dirname(to),{recursive:true});
 fs.writeFileSync(to,bytes,{flag:'wx'});
}
fs.writeFileSync(folder+'.objects.json',JSON.stringify(objects,null,2));
if(process.env.GITHUB_OUTPUT)fs.appendFileSync(process.env.GITHUB_OUTPUT,'directory=frontend/'+ready+'\n');
console.log(ready,report.remote?'CDN shell':'complete site');
