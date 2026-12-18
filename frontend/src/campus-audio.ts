import {siteFetch} from "./site";
import type { CampusWorld } from './world';

type Surface = 'stone'|'concrete'|'stairs'|'grass';
export function footSurface(world:CampusWorld,x:number,z:number):Surface {
  let hard=false;
  for(const path of world.data.paths){
    const radius=path.width*.5;
    for(let i=1;i<path.points.length;i++){
      const [ax,,az]=path.points[i-1], [bx,,bz]=path.points[i];
      const dx=bx-ax,dz=bz-az;
      const t=Math.max(0,Math.min(1,((x-ax)*dx+(z-az)*dz)/(dx*dx+dz*dz||1)));
      if((x-ax-t*dx)**2+(z-az-t*dz)**2>radius*radius)continue;
      if(path.type==='steps')return 'stairs';
      if(!['path','track','footway'].includes(path.type))hard=true;
      break;
    }
  }
  if(hard)return 'concrete';
  return world.production?.base.vegetation.isLawn(x,z)?'grass':'stone';
}

// Integrate fractional steps over interpolated displacement. A 60 Hz physics
// tick can span several render frames, so never emit on a stationary sample.
export function strideProgress(distance:number,dt:number){
  if(distance<=0||!Number.isFinite(distance)||dt<=0||distance>1.6)return 0;
  const speed=distance/dt;
  return Math.min(dt*3.55,distance/(.55+.22*speed));
}

export class CampusAudio {
  private ctx?:AudioContext;
  private buffers=new Map<string,AudioBuffer>();
  private master!:GainNode;
  private wind!:GainNode;
  private ambience!:GainNode;
  private feet!:GainNode;
  private x=NaN;private z=NaN;private progress=0;
  private nextBird=0;private nextCafe=0;
  private beds={wind:0,city:0};
  private counts={stone:0,stairs:0,grass:0,concrete:0};
  private steps=0;private calls=0;private cafeSounds=0;
  private failed:string[]=[];
  constructor(dialog:HTMLDialogElement){
    dialog.insertAdjacentHTML('beforeend',`<section><h3>Sound</h3>
    <label class="check">Mute sound<input id="mute" type="checkbox"/></label>
    <label>Ambience<input id="ambience" type="range" min="0" max="100" value="45"/></label>
    <label>Footsteps<input id="footsteps" type="range" min="0" max="100" value="55"/></label></section>`);
    for(const id of ['mute','ambience','footsteps']){
      const input=document.getElementById(id) as HTMLInputElement;
      const saved=localStorage.getItem('bounverse.sound.'+id);
      if(saved!==null){if(id==='mute')input.checked=saved==='1';else input.value=saved;}
      input.oninput=()=>{localStorage.setItem('bounverse.sound.'+id,id==='mute'?String(+input.checked):input.value);this.mix();};
    }
    document.addEventListener('visibilitychange',()=>this.mix());
    document.addEventListener('pointerlockchange',()=>{this.start();this.mix();});

  }
  private mix(){
    if(!this.ctx)return;
    const input=(id:string)=>document.getElementById(id) as HTMLInputElement,t=this.ctx.currentTime;
    this.master.gain.setTargetAtTime(input('mute').checked||document.hidden||!document.pointerLockElement?0:1,t,.04);
    this.ambience.gain.setTargetAtTime(+input('ambience').value/100,t,.04);
    this.feet.gain.setTargetAtTime(+input('footsteps').value/100,t,.04);
  }
  start(){
    if(this.ctx){if(this.ctx.state==='suspended')void this.ctx.resume();return;}
    if(!window.AudioContext)return;
    const c=this.ctx=new AudioContext();
    this.master=c.createGain();this.master.gain.value=0;this.master.connect(c.destination);
    this.ambience=c.createGain();this.ambience.connect(this.master);
    this.wind=c.createGain();this.wind.gain.value=0;this.wind.connect(this.ambience);
    this.feet=c.createGain();
    const shoe=c.createBiquadFilter();shoe.type='lowpass';shoe.frequency.value=4100;shoe.Q.value=-2;
    this.feet.connect(shoe).connect(this.master);this.mix();
    const names=['wind','birds','city','grass','cafe1','cafe2','cafe3'];
    for(const type of ['Sand','Stone'])for(const side of ['L','R'])for(let i=1;i<=3;i++)names.push('Fantozzi-'+type+side+i);
    void Promise.all(names.map(async name=>{
      try{
        const response=await siteFetch('/environment/audio/'+name+'.ogg',{priority:'low'});
        if(!response.ok)throw Error(name);
        this.buffers.set(name,await c.decodeAudioData(await response.arrayBuffer()));
      }catch{this.failed.push(name);}
    }));
  }
  private play(name:string,bus:GainNode,volume:number,pan:number,rate:number,length?:number,fade=.03){
    const c=this.ctx!,buffer=this.buffers.get(name);if(!buffer)return false;
    const source=c.createBufferSource(),gain=c.createGain(),stereo=c.createStereoPanner();
    const duration=length??buffer.duration/rate,t=c.currentTime;
    source.buffer=buffer;source.playbackRate.value=rate;stereo.pan.value=Math.max(-1,Math.min(1,pan));
    gain.gain.setValueAtTime(0,t).linearRampToValueAtTime(volume,t+(length?fade:.002))
      .setValueAtTime(volume,t+duration-Math.min(duration*.4,fade)).linearRampToValueAtTime(0,t+duration);
    source.connect(gain).connect(stereo).connect(bus);
    source.start(t,Math.random()*Math.max(0,buffer.duration-duration*rate),duration*rate);
    return true;
  }
  update(world:CampusWorld,x:number,z:number,yaw:number,walking:boolean,dt:number){
    const d=Math.hypot(x-this.x,z-this.z);this.x=x;this.z=z;
    if(!this.ctx||document.hidden||!document.pointerLockElement)return;
    const time=this.ctx.currentTime,w=world.production?.wind;
    const gust=w?(w.enabled.value*w.strength.value*(1+.24*w.gusts.value*Math.sin(w.time.value*.71))):.6;
    this.wind.gain.setTargetAtTime(gust,time,.45);
    for(const name of ['city','wind'] as const){
      if(time<this.beds[name])continue;
      const duration=11+Math.random()*6;
      if(this.play(name,name==='wind'?this.wind:this.ambience,name==='wind'?.42:.14,.28*Math.sin(yaw+1),.94+Math.random()*.1,duration,3))this.beds[name]=time+duration-3;
    }
    if(time>this.nextBird&&this.play('birds',this.ambience,.24,Math.sin(yaw+time),.94+.1*Math.random(),3+Math.random()*3,.55)){this.nextBird=time+12+Math.random()*22;this.calls++;}
    const dx=209.34-x,dz=91.86-z,r=Math.hypot(dx,dz);
    if(world.production?.enabled && r<24&&time>this.nextCafe&&this.play('cafe'+(1+Math.floor(Math.random()*3)),this.ambience,.24*(1-r/24)**2,(dx*Math.cos(yaw)-dz*Math.sin(yaw))/Math.max(1,r),.88+.2*Math.random())){this.nextCafe=time+2+Math.random()*6;this.cafeSounds++;}
    if(!walking||!Number.isFinite(d)||d>1.6){this.progress=0;return;}
    this.progress+=strideProgress(d,dt);
    if(this.progress<1)return;
    this.progress%=1;
    const surface=footSurface(world,x,z),side=this.steps++%2?'L':'R';
    const rate={stone:1,stairs:1.14,concrete:.86,grass:1.05}[surface];
    const clip='Fantozzi-'+(surface==='grass'?'Sand':'Stone')+side+(1+Math.floor(Math.random()*3));
    if(surface==='grass')this.play('grass',this.feet,.45,side==='L'?-.13:.13,.9+.2*Math.random());
    if(this.play(clip,this.feet,surface==='grass'?.15:.18,side==='L'?-.13:.13,rate*(.96+.08*Math.random())))this.counts[surface]++;
  }
  snapshot(){return {birdCalls:this.calls,cafeSounds:this.cafeSounds,state:this.ctx?.state,clips:this.buffers.size,failed:this.failed,steps:this.counts,wind:this.wind?.gain.value,master:this.master?.gain.value};}
}
