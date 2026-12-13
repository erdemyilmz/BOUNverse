import path from 'node:path';import {readFile} from 'node:fs/promises';
export const campusTestRoot=path.resolve(process.env.BOUNVERSE_CAMPUS_ROOT||'public/campus');
/** Optional read-only snapshot isolates tests from concurrent publisher exports. */
export async function serveCampusSnapshot(page){
  if(!process.env.BOUNVERSE_CAMPUS_ROOT)return;
  await page.route('**/campus/**',async route=>{
    const rel=decodeURIComponent(new URL(route.request().url()).pathname.slice('/campus/'.length)),file=path.resolve(campusTestRoot,rel);
    if(!file.startsWith(campusTestRoot+path.sep)){await route.fulfill({status:400,body:'Invalid asset path'});return;}
    try{await route.fulfill({body:await readFile(file),contentType:({'.json':'application/json','.glb':'model/gltf-binary','.png':'image/png','.jpg':'image/jpeg','.txt':'text/plain'})[path.extname(file)]||'application/octet-stream'});}catch{await route.fulfill({status:404,body:'Absent from fixed test snapshot'});}
  });
}
