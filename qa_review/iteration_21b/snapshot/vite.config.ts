import { defineConfig } from "vite";
import {readFile} from 'node:fs/promises';import {resolve,sep,extname} from 'node:path';
export default defineConfig({
  plugins:[{name:'live-campus-static-assets',configureServer(server){
    // Ignoring publisher writes must not freeze Vite's startup-only public file set.
    server.middlewares.use(async(req,res,next)=>{const name=decodeURIComponent(new URL(req.url??'','http://localhost').pathname);if(!name.startsWith('/reconstruction-assets/')&&!name.startsWith('/campus/'))return next();const base=resolve(import.meta.dirname,'public'),file=resolve(base,'.'+name);if(!file.startsWith(base+sep)){res.statusCode=403;res.end();return;}try{const bytes=await readFile(file);res.setHeader('Content-Type',({'.json':'application/json','.glb':'model/gltf-binary','.png':'image/png','.jpg':'image/jpeg','.html':'text/html','.js':'application/javascript'} as Record<string,string>)[extname(file)]??'application/octet-stream');res.setHeader('Cache-Control','no-store');res.setHeader('Content-Length',bytes.byteLength);res.end(req.method==='HEAD'?undefined:bytes);}catch{res.statusCode=404;res.end('Asset not published');}});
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
