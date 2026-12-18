import {createHash} from 'node:crypto';
import { defineConfig } from "vite";
import {readFile,stat} from 'node:fs/promises';import {resolve,sep,extname} from 'node:path';
export default defineConfig({
  plugins:[{name:'live-campus-static-assets',configureServer(server){
    // Ignoring publisher writes must not freeze Vite's startup-only public file set.
    server.middlewares.use(async(req,res,next)=>{const name=decodeURIComponent(new URL(req.url??'','http://localhost').pathname);if(!name.startsWith('/reconstruction-assets/')&&!name.startsWith('/campus/'))return next();const base=resolve(import.meta.dirname,'public'),file=resolve(base,'.'+name);if(!file.startsWith(base+sep)){res.statusCode=403;res.end();return;}try{
      // Always revalidate mutable campus paths. Publisher writes and replacements
      // change mtime/ctime or file identity even when the new length is identical.
      const binary=['.glb','.ktx2','.hdr','.png','.jpg','.webp'].includes(extname(file))&&name.startsWith('/campus/');
      if(binary){
        const info=await stat(file,{bigint:true});
        const tag='W/"'+[info.ino,info.size,info.mtimeNs,info.ctimeNs].join('-')+'"';
        res.setHeader('Cache-Control','private, max-age=0, must-revalidate');
        res.setHeader('ETag',tag);
        if((req.method==='GET'||req.method==='HEAD')&&req.headers['if-none-match']===tag){
          res.statusCode=304;res.end();return;
        }
      }
      const bytes=await readFile(file);res.setHeader('Content-Type',({'.json':'application/json','.glb':'model/gltf-binary','.png':'image/png','.jpg':'image/jpeg','.html':'text/html','.js':'application/javascript'} as Record<string,string>)[extname(file)]??'application/octet-stream');res.setHeader('Content-Length',bytes.byteLength);
      // Immutable only after verifying the requested digest against the actual response.
      const hash=new URL(req.url??'','http://localhost').searchParams.get('sha256');
      const verified=binary&&hash&&/^[a-f0-9]{64}$/.test(hash)&&createHash('sha256').update(bytes).digest('hex')===hash;
      res.setHeader('Cache-Control',verified?'private, max-age=31536000, immutable':binary?'private, max-age=0, must-revalidate':'no-store');
      res.end(req.method==='HEAD'?undefined:bytes);}catch{res.statusCode=404;res.end('Asset not published');}});
  }}],
  // Pipeline publishes independently; runtime JSON polling owns campus refresh.
  server:{watch:{ignored:['**/public/campus/**','**/public/reconstruction-assets/**','**/public/reconstruction-zones.json']}},
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("@dimforge")) return "physics";
          if (id.includes("three")) return "three";
          if (id.includes("ajv")) return "validation";
        },
      },
    },
  },
});
