// Prepare an isolated, history-free directory for local review. No Git or network writes.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
process.chdir(path.resolve(import.meta.dirname,'../..'));
const dest=path.resolve('qa_review/iteration_22c',process.argv[2]||'organization-source');
assert.equal(path.dirname(dest),path.resolve('qa_review/iteration_22c'));
assert(!fs.existsSync(dest),'Choose a fresh review directory');
const review=JSON.parse(fs.readFileSync('frontend/deploy/review.json'));
const names=['.github/workflows/pages.yml','contracts/campus.schema.json','frontend/.gitattributes',
 ...['package.json','package-lock.json','index.html','tsconfig.json','vite.config.ts','deploy/build.mjs','deploy/review.json','deploy/Apache-2.0.txt','deploy/stage.mjs','deploy/static.mjs','deploy/smoke.mjs'].map(n=>'frontend/'+n),
 ...Object.keys(review).map(n=>'frontend/pages-input/'+n)];
for(const file of fs.readdirSync('frontend/src',{recursive:true})){
 const n=file.replaceAll('\\','/');
 if(!/^(?:fixtures\/demo|[\w-]+|reconstructions\/hamlin-washburn(?:-region)?)\.(?:ts|css|json)$/.test(n)&&!['vite-env.d.ts','site.test.ts','scene-transition.test.ts','strait22.test.ts'].includes(n))continue;
 names.push('frontend/src/'+n);
}
const digest=b=>createHash('sha256').update(b).digest('hex');
const verified={};
for(const name of names){
 assert(!name.includes('..')&&!fs.lstatSync(name).isSymbolicLink());
 const bytes=fs.readFileSync(name);
 const hash=digest(bytes);
 if(name.startsWith('frontend/pages-input/'))assert.equal(hash,review[name.slice('frontend/pages-input/'.length)].sha256);
 else assert(!/(?:[A-Z]:[\\/]+Users[\\/]|\/home\/[^/]+\/|BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|github_pat_[a-zA-Z0-9_]{30,}|gh[pousr]_[a-zA-Z0-9]{32,}|AIza[\w-]{35})/.test(bytes.toString()),name);
 verified[name]=hash;
}
for(const name of names){
 const target=path.join(dest,name);
 fs.mkdirSync(path.dirname(target),{recursive:true});
 fs.copyFileSync(name,target,fs.constants.COPYFILE_EXCL);
}
fs.writeFileSync(dest+'-sha256.json',JSON.stringify(verified,null,2));
console.log(names.length+' reviewed input paths copied');
