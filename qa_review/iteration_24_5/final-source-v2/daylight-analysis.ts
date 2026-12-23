import * as T from 'three';
/** Resolve the brightest upper-hemisphere source in the actual local HDR panorama. */
export function analyzeDaylight(data:Uint16Array|Float32Array,width:number,height:number,rotation=.35){
  const channels=data.length/(width*height),read=(i:number)=>data instanceof Uint16Array?T.DataUtils.fromHalfFloat(data[i]):data[i];
  const luminance=(i:number)=>.2126*read(i)+.7152*read(i+1)+.0722*read(i+2);
  let peak=0;
  for(let y=0;y<height*.48;y+=2)for(let x=0;x<width;x+=2)peak=Math.max(peak,luminance((y*width+x)*channels));
  const direction=new T.Vector3();let weight=0;
  for(let y=0;y<height*.48;y+=2)for(let x=0;x<width;x+=2){const l=luminance((y*width+x)*channels);if(l<peak*.75)continue;const latitude=Math.PI*(.5-(y+.5)/height),longitude=2*Math.PI*((x+.5)/width-.5),w=l*Math.cos(latitude);direction.addScaledVector(new T.Vector3(Math.cos(latitude)*Math.cos(longitude),Math.sin(latitude),Math.cos(latitude)*Math.sin(longitude)),w);weight+=w;}
  if(weight)direction.normalize().applyAxisAngle(T.Object3D.DEFAULT_UP,rotation);else direction.set(-55,100,-65).normalize();
  const horizon=new T.Color(0,0,0);let samples=0;
  for(let x=0;x<width;x+=8){const i=(Math.floor(height*.49)*width+x)*channels;horizon.r+=read(i);horizon.g+=read(i+1);horizon.b+=read(i+2);samples++;}
  horizon.multiplyScalar(1/Math.max(1,samples));horizon.multiplyScalar(.65/Math.max(.01,.2126*horizon.r+.7152*horizon.g+.0722*horizon.b));
  return {direction,horizon,peakRadiance:peak};
}
