import fs from 'node:fs';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const root='qa_review/iteration_22c/bounverse.github.io/';
const git=(...args)=>execFileSync('git',['-C',root,...args],{encoding:'utf8'}).trim();
assert.equal(git('remote','get-url','origin'),'https://github.com/bounverse/bounverse.github.io.git');
assert.equal(git('branch','--show-current'),'main');
assert.equal(git('status','--porcelain'),'');
const list=JSON.parse(fs.readFileSync('frontend/deploy/review.json'));
const prev=JSON.parse(fs.readFileSync(root+'frontend/deploy/review.json'));
const audit=JSON.parse(fs.readFileSync('frontend/site-root.audit.json'));
const paths=[],diff=[];
for(const [k,v] of Object.entries(list)){
 const file='frontend/pages-input/'+k;
 assert(!k.includes('..')&&audit.output['content/'+audit.version+'/'+k].sha256===v.sha256);
 assert.equal(createHash('sha256').update(fs.readFileSync(file)).digest('hex'),v.sha256);
 const status=!prev[k]?'missing':prev[k].sha256!==v.sha256?'changed':'same';
 diff.push({file:k,status,...v});
 if(status!=='same')paths.push(file);
}
fs.writeFileSync(import.meta.dirname+'/delta.json',JSON.stringify(diff,null,2));
for(const f of ['aligned-meshes','court-mesh','landscape21','main','nextgen-world','photographic-lawn','production-assets','production-atmosphere','production-compression','production-lightmaps','production-world','scene-transition','site','strait22','world'])paths.push('frontend/src/'+f+'.ts');
paths.push('frontend/deploy/build.mjs','frontend/deploy/review.json','frontend/deploy/smoke.mjs');
for(const f of paths){fs.mkdirSync(path.dirname(root+f),{recursive:true});fs.copyFileSync(f,root+f)}
const workflow='.github/workflows/pages.yml';
fs.writeFileSync(root+workflow,fs.readFileSync(root+workflow,'utf8').replace(/ +include-hidden-files: true\s*\n/,'\n'));
paths.push(workflow);
for(let i=0;i<paths.length;i+=40)git('add','--',...paths.slice(i,i+40));
assert.deepEqual(git('diff','--cached','--name-only').split('\n').sort(),paths.sort());
console.log(paths.length,git('diff','--cached','--shortstat'));
