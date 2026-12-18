import {createServer} from 'node:http';
import {createReadStream,statSync} from 'node:fs';
import {resolve,sep,extname} from 'node:path';
export const mime={'.html':'text/html; charset=utf-8','.js':'text/javascript','.css':'text/css','.glb':'model/gltf-binary','.gltf':'model/gltf+json','.json':'application/json','.wasm':'application/wasm','.ktx2':'image/ktx2','.png':'image/png','.jpg':'image/jpeg','.webp':'image/webp','.ogg':'audio/ogg','.txt':'text/plain; charset=utf-8','.spz':'application/octet-stream','.splat':'application/octet-stream','.bin':'application/octet-stream','.hdr':'application/octet-stream','.gz':'application/gzip'};
export async function serve(folder,base='/',port=0){
 const root=resolve(folder);
 const server=createServer((req,res)=>{
  try{
   const name=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
   if(!name.startsWith(base))throw Error();
   const key=name.slice(base.length)||'index.html',file=resolve(root,key);
   if(!file.startsWith(root+sep)||!statSync(file).isFile())throw Error();
   res.writeHead(200,{'Content-Type':mime[extname(file)]||'application/octet-stream','Content-Length':statSync(file).size,
    'Access-Control-Allow-Origin':'*','Timing-Allow-Origin':'*','X-Content-Type-Options':'nosniff',
    'Cache-Control':/^(assets|content)\//.test(key)?'public,max-age=31536000,immutable':'no-cache'});
   if(req.method==='HEAD')res.end();else createReadStream(file).pipe(res);
  }catch{res.writeHead(404);res.end('Unavailable')}
 });
 await new Promise((ok,fail)=>server.once('error',fail).listen(port,'127.0.0.1',ok));
 return {server,url:'http://127.0.0.1:'+server.address().port+base};
}
if(process.argv[1]===import.meta.filename)console.log((await serve(process.argv[2],process.argv[3],Number(process.argv[4]||8080))).url);
