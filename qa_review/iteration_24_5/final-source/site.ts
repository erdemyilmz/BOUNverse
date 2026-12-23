export const publicSite=import.meta.env?.MODE==='pages';
export function resolveAsset(path:string,base:string){
 if(!/^\/(campus\/|environment\/|infrastructure\/|reconstruction-assets\/|reconstruction-zones\.json)/.test(path))return path;
 const root=new URL(base);
 const url=new URL(path.slice(1),root);
 if(url.origin!==root.origin||!url.pathname.startsWith(root.pathname))throw Error('Asset outside the release');
 return url.href;
}
export function siteAsset(path:string){
 if(!publicSite)return path;
 if(/^https?:/.test(path)){
  const u=new URL(path);
  if(u.origin===location.origin&&/^\/(campus|environment)\//.test(u.pathname))path=u.pathname+u.search;
 }
 const base=new URL(import.meta.env.VITE_ASSET_BASE || import.meta.env.BASE_URL,location.origin);
 return resolveAsset(path,new URL('content/'+import.meta.env.VITE_CONTENT_VERSION+'/',base).href);
}
export function siteFetch(path:string,init?:RequestInit){
 if(!publicSite)return fetch(path,init);
 return fetch(siteAsset(path),{...init,cache:'default',credentials:'omit'});
}
export function recommend(memory:number,threads:number,texture:number){
 if(memory<=4||threads<=4||texture<8192)return 'low';
 if(memory>=8&&threads>=12&&texture>=16384)return 'high';
 return 'medium';
}
