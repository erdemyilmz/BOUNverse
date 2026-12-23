import * as T from 'three';
export type CharacterPose={feet:readonly[number,number,number];velocity:readonly[number,number,number];heading:number;grounded:boolean;flying:boolean};
export interface CharacterVisualAdapter {
 /** Publisher-owned asset instance; geometry/material ownership remains with the adapter. */
 readonly root:T.Object3D;
 readonly forwardAxis?:'+Z'|'-Z';
 update(dt:number,pose:CharacterPose):void;
 dispose():void;
}
/** Visual observer only: cannot move the player, camera, Rapier body or navigation world.
 * Empty until the verified character is supplied. No placeholder avatar is created.
 */
export class CharacterVisualBridge {
 readonly group=new T.Group();private adapter?:CharacterVisualAdapter;private firstPerson=true;private pose?:CharacterPose;
 constructor(scene:T.Scene){this.group.name='character visual integration (independent physics)';this.group.visible=false;scene.add(this.group);}
 attach(adapter?:CharacterVisualAdapter){if(adapter===this.adapter)return;this.adapter?.root.removeFromParent();this.adapter?.dispose();this.adapter=adapter;if(adapter)this.group.add(adapter.root);this.group.visible=!!adapter&&!this.firstPerson;}
 setFirstPerson(value:boolean){this.firstPerson=value;this.group.visible=!!this.adapter&&!value;}
 update(dt:number,pose:CharacterPose){if(!this.adapter)return;if(![...pose.feet,...pose.velocity,pose.heading,dt].every(Number.isFinite))return;this.pose=Object.freeze({...pose,feet:Object.freeze([...pose.feet]) as unknown as CharacterPose['feet'],velocity:Object.freeze([...pose.velocity]) as unknown as CharacterPose['velocity']});this.group.position.fromArray(pose.feet);this.group.rotation.y=pose.heading+(this.adapter?.forwardAxis==='+Z'?Math.PI:0);this.adapter?.update(Math.min(.1,Math.max(0,dt)),this.pose);}
 snapshot(){return {attached:!!this.adapter,firstPerson:this.firstPerson,pose:this.pose,physicsOwner:false,cameraOwner:false};}
 dispose(){this.attach();this.group.removeFromParent();}
}
