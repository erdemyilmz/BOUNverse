import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
const root='frontend/dist';
const files=[];
for(const entry of fs.readdirSync(root,{recursive:true,withFileTypes:true})){
 if(!entry.isFile()) continue;
 const file=path.join(entry.parentPath,entry.name),name=path.relative(root,file).replaceAll('\\','/');
 const data=fs.readFileSync(file);
 const entryInfo={name,bytes:data.length,sha256:createHash('sha256').update(data).digest('hex')};
 const flags=[];
 if(/(?:^|\/)\.|(?:^|\/)(?:key|secret|credentials)|\.(?:key|pem|env|pfx)$/i.test(name))flags.push('sensitive-name');
 if(/\.(mov|mp4|webm|avi)$/i.test(name))flags.push('video');
 if(/recon|pilot|\.spz|splat|experimental|review|\.html$/i.test(name))flags.push('research or tool');
 if(/(?:[A-Z]:[\\/]+Users[\\/]|\/Users\/|\/home\/[^/]+\/|BEGIN [A-Z ]*PRIVATE KEY|github_pat_[a-zA-Z0-9_]{30,}|gh[pousr]_[a-zA-Z0-9]{32,}|AIza[\w-]{35}|(?:password|access_token|api_key)\s*[:=]\s*["'][^"']{12,})/.test(data.toString('latin1')))flags.push('inspect string');
 files.push({...entryInfo,flags});
}
files.sort((a,b)=>b.bytes-a.bytes);
const summary={fileCount:files.length,total:files.reduce((t,f)=>t+f.bytes,0),above25MiB:files.filter(f=>f.bytes>25*1024**2).length,flags:{}};
for(const {flags} of files)for(const flag of flags)summary.flags[flag]=(summary.flags[flag]||0)+1;
console.log(summary);
fs.writeFileSync(path.join(import.meta.dirname,'private-inventory.json'),JSON.stringify({summary,files},null,2));
