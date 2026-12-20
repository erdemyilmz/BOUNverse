// One cover, one committed configuration. Superseded work can finish in its
// owning loader, but only the current request may release input or the cover.
export type Progress={ready:boolean;stage:string;detail:string;error?:string};
export class SceneTransition<T extends object>{
 busy=false;
 startup=true;
 private serial=0;
 private applied=false;
 private target:T;
 private committed:T;
 error='';
 private stage='';
 private detail='';
 private started=0;
 lastMs=0;
 constructor(initial:T,private panel:HTMLElement,private apply:(value:T)=>void,private probe:(value:T)=>Progress,private warm:()=>Promise<unknown>,private pause:()=>void,private failure:(message:string)=>void){
  this.target=this.committed=initial;
  panel.querySelector('button')!.onclick=()=>this.cancel();
 }
 snapshot(){return {busy:this.busy,startup:this.startup,stage:this.stage,detail:this.detail,error:this.error,target:this.target,committed:this.committed,lastMs:this.lastMs};}
 cancel(){if(this.busy&&!this.startup)void this.run(this.committed,true);}
 request(change:Partial<T>){return this.run({...this.target,...change},false);}
 private status(stage:string,detail:string){
  this.stage=stage;this.detail=detail;
  this.panel.querySelector('p')!.textContent=stage;
  this.panel.querySelector('small')!.textContent=detail;
 }
 private async run(next:T,recovering:boolean):Promise<boolean>{
  const id=++this.serial,current=()=>id===this.serial;
  const sleep=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
  const boot=this.startup;
  this.busy=true;this.target=next;this.started=performance.now();
  if(!recovering)this.error='';
  this.pause();
  const el=this.panel;
  el.querySelector('button')!.hidden=boot||recovering;
  this.status(recovering?'Restoring scene':'Preparing the campus','Checking surroundings');
  el.hidden=false;if(!el.matches(":popover-open"))el.showPopover();el.getBoundingClientRect();el.classList.remove('clear');
  if(!boot)await sleep(300);
  if(!current())return false;
  try{
   if(this.applied||!boot)this.apply(next);
   this.applied=true;
   let stable=0;
   const deadline=this.started+(recovering?45000:import.meta.env?.MODE==='pages'?420000:90000);
   for(;;){
    if(!current())return false;
    if(performance.now()>deadline)throw Error('Scene preparation timed out');
    const p=this.probe(next);
    this.status(p.stage,p.detail);
    if(p.error)throw Error(p.error);
    stable=p.ready?stable+1:0;
    if(stable===3){
     this.status('Preparing shaders',p.detail);
     let timer=0;
     try{
      await Promise.race([this.warm(),new Promise((_,reject)=>{timer=window.setTimeout(()=>reject(Error('Shader preparation timed out')),Math.max(1,deadline-performance.now()));})]);
     }finally{clearTimeout(timer);}
    }
    if(stable>=5)break;
    await sleep(95);
   }
  }catch(e){
   if(!current())return false;
   this.error=e instanceof Error?e.message:String(e);
   if(!recovering){
    this.applied=true;
    this.failure(this.error);
    await this.run(this.committed,true);
    if(!this.busy)this.failure(this.error);
    return false;
   }
   this.failure(this.error);
   this.status('Unable to prepare this scene','Retry the last working configuration');
   const retry=el.querySelector('button')!;
   retry.textContent='Retry';retry.hidden=false;
   retry.onclick=()=>{retry.textContent='Cancel';retry.onclick=()=>this.cancel();void this.run(this.committed,true);};
   return false;
  }
  if(!current())return false;
  this.committed=next;
  this.status('Campus ready','');
  el.classList.add('clear');
  await sleep(310);
  if(!current())return false;
  el.hidePopover();el.hidden=true;this.busy=false;this.startup=false;
  this.lastMs=performance.now()-this.started;
  return true;
 }
}

// A transition renders the new scene behind its cover. Fence the actual
// submitted work, so streaming may dispose off-screen materials at any time.
// compileAsync stays in the individual asset loader, where ownership is stable.
export function waitForScene(gl:WebGL2RenderingContext){
 return new Promise<void>((resolve,reject)=>{
  const fence=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0);
  if(!fence){reject(Error('Unable to check GPU readiness'));return;}
  gl.flush();
  const until=performance.now()+30000;
  function poll(){
   const status=gl.clientWaitSync(fence!,0,0);
   if(status===gl.TIMEOUT_EXPIRED&&performance.now()<until){setTimeout(poll,20);return;}
   gl.deleteSync(fence);
   if(status===gl.CONDITION_SATISFIED||status===gl.ALREADY_SIGNALED)resolve();
   else reject(Error('The graphics device did not finish the scene'));
  }
  poll();
 });
}
