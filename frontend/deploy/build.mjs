import {build} from 'vite';
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
process.chdir(path.resolve(import.meta.dirname,'..'));
const sha=b=>createHash('sha256').update(b).digest('hex');
const base=process.env.PAGES_BASE||'/';
assert(['/', '/BOUNverse/'].includes(base));
const remote=process.env.VITE_ASSET_BASE||'';
if(remote){
 const u=new URL(remote);
 assert((u.protocol==='https:'||u.hostname==='127.0.0.1')&&u.href===remote&&remote.endsWith('/')&&!u.username&&!u.password&&!u.search&&!u.hash);
}
const raw=fs.readFileSync('deploy/review.json');
const list=JSON.parse(raw),version=sha(raw).slice(0,20);
const target=base==='/'?'site-root':'site-project';
const release='content/'+version;
const scan=(file,buf)=>{
 let value=buf.toString('latin1');
 if(file.endsWith('.js')){
  // Scan embedded WASM as bytes. Random substrings of the base64 encoding
  // can match credential formats even when the binary contains no such text.
  value=value.replace(/["'](AGFzbQ[A-Za-z0-9+/=]{3000,})["']/g,(_,encoded)=>{
   scan(file+'.embedded.wasm',Buffer.from(encoded,'base64'));
   return '""';
  });
 }
 assert(!/AKIA[0-9A-Z]{16}/.test(value),'AWS identifier in '+file);
 assert(!/(?:[A-Za-z]:[\\/]+Users[\\/]|\/Users\/|\/home\/[^/ ]+\/|BEGIN [A-Z ]*PRIVATE KEY|github_pat_[a-zA-Z0-9_]{30,}|gh[pousr]_[a-zA-Z0-9]{32,}|AIza[\w-]{35}|(?:password|access_token|api_key)\s*[:=]\s*["'][^"']{12,})/i.test(value),'Sensitive pattern in '+file);
};
const files=new Map();
for(const [name,{sha256,rights}] of Object.entries(list)){
 assert(/^(campus|environment)\/[\w./-]+\.(glb|png|jpg|hdr|ogg|json|txt|bin|gz|ktx2|wasm|js)$/.test(name)&&!name.includes('..')&&rights);
 assert(!/reconstruct|pilot|debug|footage|review|experiment|\.env/i.test(name));
 const file='pages-input/'+name;
 assert(fs.realpathSync(file).startsWith(fs.realpathSync('pages-input')+path.sep));
 const bytes=fs.readFileSync(file);
 assert.equal(sha(bytes),sha256,'Review changed file '+name);
 scan(name,bytes);
 if(name.endsWith('.glb')){
  const info=JSON.parse(bytes.subarray(20,20+bytes.readUInt32LE(12)));
  assert(!info.buffers.some(b=>b.uri));
  for(const i of info.images??[])if(i.uri){
   assert(/^[\w./-]+$/.test(i.uri)&&!i.uri.includes('..')&&list[path.posix.join(path.posix.dirname(name),i.uri)],i.uri);
  }
  if(name.includes('/architecture/')){
   assert(/^campus\/models\/architecture\/BSC-(018|021|023|050|057)(_collider)?\.glb$/.test(name));
   assert(rights.includes('CC BY-SA 3.0')&&!info.images?.some(i=>i.uri));
  }
 }
 files.set(name,bytes);
}
const data=JSON.parse(files.get('campus/campus.json'));
assert(!data.representations&&!data.assets.some(a=>a.type==='reconstruction'));
for(const name of [data.terrain.modelUrl,...data.assets.flatMap(a=>[a.url,a.colliderUrl].filter(Boolean))])assert(files.has('campus/'+name));
process.env.VITE_CONTENT_VERSION=version;
process.env.VITE_ASSET_BASE=remote;
// Remove upstream Rust build-machine prefixes from panic diagnostics only.
// Preserve every offset, validate the module and let Rollup hash the result.
const redact={name:'public-wasm-diagnostics',enforce:'pre',transform(code,id){
 if(!id.includes('rapier3d-compat')||!code.includes('AGFzbQ'))return;
 return code.replace(/AGFzbQ[A-Za-z0-9+/=]+/g,encoded=>{
  const bytes=Buffer.from(encoded,'base64');
  const prefix=Buffer.from('/Users/sebcrozet/');
  for(let i=bytes.indexOf(prefix);i>=0;i=bytes.indexOf(prefix,i+prefix.length)){
   Buffer.from('/rust/dependency/').copy(bytes,i);
  }
  assert(WebAssembly.validate(bytes));
  return bytes.toString('base64');
 });
}};
await build({plugins:[redact],mode:'pages',base,publicDir:false,envFile:false,build:{outDir:target,emptyOutDir:true,sourcemap:false}});
const put=(name,b)=>{const file=target+'/'+name;fs.mkdirSync(path.dirname(file),{recursive:true});fs.writeFileSync(file,b)};
for(const [name,buf] of files)put(release+'/'+name,buf);
put(release+'/inventory.json',raw);
let licenses='Rapier WASM modified by BOUNverse to redact upstream build paths in panic messages.\n';
for(const name of ['three','@sparkjsdev/spark','ajv','fast-deep-equal','fast-uri','json-schema-traverse','require-from-string','@dimforge/rapier3d-compat']){
 const dir='node_modules/'+name;
 const file=name==='@dimforge/rapier3d-compat'?'deploy/Apache-2.0.txt':dir+'/'+fs.readdirSync(dir).find(n=>/^license$/i.test(n));
 licenses+=name+' '+JSON.parse(fs.readFileSync(dir+'/package.json')).version+'\n'+fs.readFileSync(file,'utf8')+'\n\n';
}
put('licenses.txt',licenses);
put('.nojekyll','');
const output={};
for(const f of fs.readdirSync(target,{recursive:true,withFileTypes:true})){
 assert(!f.isSymbolicLink());
 if(f.isDirectory())continue;
 const abs=path.join(f.parentPath,f.name),name=path.relative(target,abs).replaceAll('\\','/');
 assert(['index.html','licenses.txt','.nojekyll',release+'/inventory.json'].includes(name)||/^assets\/[\w.-]+\.(css|js|wasm)$/.test(name)||name.startsWith(release+'/')&&files.has(name.slice(release.length+1)),name);
 const bytes=fs.readFileSync(abs);scan(name,bytes);
 assert(bytes.length<=100*1024**2);
 output[name]={size:bytes.length,sha256:sha(bytes)};
}
const total=Object.values(output).reduce((s,f)=>s+f.size,0);
assert(total<1e9);
const digest=sha(JSON.stringify(Object.entries(output).sort(([a],[b])=>a<b?-1:a>b?1:0)));
fs.writeFileSync(target+'.audit.json',JSON.stringify({base,remote,version,total,digest,output},null,2));
console.log({base,version,total,digest,files:Object.keys(output).length});
