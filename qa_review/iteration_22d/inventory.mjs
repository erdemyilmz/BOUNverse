import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import assert from 'node:assert/strict';
import path from 'node:path';
process.chdir(import.meta.dirname);
const read=n=>JSON.parse(fs.readFileSync(n+'.json'));
const sha=b=>createHash('sha256').update(b).digest('hex');
const old=read('delta'),audit=read('../../frontend/site-root.audit');
const files=read('../../frontend/deploy/review');
const match=new Map(),root='private-dist/';
const requests=new Set(['local','localextra'].flatMap(k=>read(k+'/requests').filter(v=>v[1].startsWith('http')).map(v=>new URL(v[1]).pathname.slice(1))));
for(const [k,v] of Object.entries(files)){
 const p='../../frontend/site-root/content/'+audit.version+'/'+k;
 const b=fs.readFileSync(p);
 assert.equal(sha(b),v.sha256);
 const packed=k.endsWith('.hdr.gz');
 const key=packed?k.slice(0,-3):k;
 match.set(key,{publicName:k,expandedHash:sha(packed?gunzipSync(b):b),oldStatus:old.find(x=>x.file===k).status});
}
const rows=[];
for(const f of fs.readdirSync(root,{recursive:true,withFileTypes:true})){
 if(!f.isFile())continue;
 const p=path.join(f.parentPath,f.name),k=path.relative(root,p).replaceAll('\\','/');
 const m=match.get(k),b=fs.readFileSync(p),hash=sha(b);
 const status=m?(hash===m.expandedHash?'identical':'adapted'):k.startsWith('assets/')||k==='index.html'?'bundle':requests.has(k)?'excluded reconstruction':'outside observed and published dependency sets';
 rows.push({k,hash,bytes:b.length,requested:requests.has(k),status,...m});
}
fs.writeFileSync('inventory.json',JSON.stringify(rows,null,2));
for(const [name,values] of Object.entries(Object.groupBy(rows,r=>r.status)))console.log(name,values.length,values.filter(v=>v.requested).length,values.length<10?values.map(v=>v.k):'');
console.log('Only public',Array.from(match.keys()).filter(k=>!fs.existsSync(root+k)));
console.log('Identical dependency lock',sha(fs.readFileSync('../../frontend/package-lock.json'))===sha(fs.readFileSync('../iteration_22c/bounverse.github.io/frontend/package-lock.json')));
