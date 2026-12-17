// bounverse.lawn.v1 reference implementation (three.js r16x, MeshStandardMaterial.onBeforeCompile).
// Extracted from the QA renderer frontend/public/campus/atlas_pilot/render.html. L = lawn.json zone + tiles:
//   {root: "<url of lawn/v19/>", x0, z0, x1, z1, tiles: [base, lush, dry, thin, soil] tile_m}
// Usage: await lawnPatch(terrainRoot, L) before adding the terrain to the scene. Five layers per map kind are packed
// into one sampler2DArray (albedo, normal, ORH) so the patch adds 5 texture units, not 17.
// Step 19A reference implementation of bounverse.lawn.v1 (multilayer photographic lawn on the terrain, world-xz mapped)
async function lawnArray(L, kind, srgb) {                 // the five layers of one map kind as one sampler2DArray
  const names = ["base", "lush", "dry", "thin", "soil"]; let w = 0, h = 0, data = null;
  for (let i = 0; i < names.length; i++) {
    const img = await new Promise((r, j) => { const im = new Image(); im.onload = () => r(im); im.onerror = j; im.src = L.root + `layers/${names[i]}_${kind}.jpg`; });
    if (!data) { w = img.width; h = img.height; data = new Uint8Array(w * h * 4 * names.length); }
    const c = document.createElement("canvas"); c.width = w; c.height = h; const g = c.getContext("2d"); g.drawImage(img, 0, 0, w, h);
    data.set(g.getImageData(0, 0, w, h).data, i * w * h * 4);
  }
  const t = new THREE.DataArrayTexture(data, w, h, names.length); t.format = THREE.RGBAFormat; t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 16;
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.needsUpdate = true; return t;
}
async function lawnPatch(root, L) {
  const tl = new THREE.TextureLoader(), U = {};
  U.lalb = { value: await lawnArray(L, "albedo", true) }; U.lnrm = { value: await lawnArray(L, "normal", false) }; U.lorhT = { value: await lawnArray(L, "orh", false) };
  for (const c of ["control_a", "control_b"]) { const t = await tl.loadAsync(L.root + c + ".png"); t.flipY = false; t.colorSpace = THREE.NoColorSpace; t.minFilter = THREE.LinearFilter; t.generateMipmaps = false; U[c] = { value: t }; }
  U.lzone = { value: new THREE.Vector4(L.x0, L.z0, L.x1 - L.x0, L.z1 - L.z0) }; U.ltile = { value: L.tiles };
  const decl = `precision highp sampler2DArray; uniform sampler2DArray lalb,lnrm,lorhT; uniform sampler2D control_a,control_b; uniform vec4 lzone; uniform float ltile[5]; varying vec3 lW;
  vec2 lh2(vec2 p){return fract(sin(vec2(dot(p,vec2(127.1,311.7)),dot(p,vec2(269.5,183.3))))*43758.5453);}
  vec4 lnt(sampler2DArray t, vec2 uv, float l){ vec2 c=floor(uv), f=fract(uv); f=f*f*(3.-2.*f); vec2 dx=dFdx(uv), dy=dFdy(uv);   // stochastic no-tile (per-cell random offset)
    vec4 a=vec4(0.); for(int j=0;j<2;j++)for(int i=0;i<2;i++){ vec2 cc=c+vec2(i,j), h=lh2(cc); float w=(i==0?1.-f.x:f.x)*(j==0?1.-f.y:f.y); a+=w*textureGrad(t,vec3(uv+h*7.3,l),dx,dy);} return a; }
  vec4 lsamp(sampler2DArray t, int k){ float tile=ltile[k]; float l=float(k); return mix(lnt(t, lW.xz/tile, l), lnt(t, lW.zx*vec2(-1.,1.)/(tile*3.7)+.31, l), .28); }
  `;
  root.traverse((n) => { if (!n.isMesh) return; const m = n.material.clone(); n.material = m;
    m.onBeforeCompile = (sh) => { Object.assign(sh.uniforms, U);
      sh.vertexShader = sh.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 lW;").replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\nlW=(modelMatrix*vec4(transformed,1.)).xyz;");
      sh.fragmentShader = sh.fragmentShader.replace("#include <common>", "#include <common>\n" + decl)
        .replace("#include <map_fragment>", `#include <map_fragment>
          vec2 lc=(lW.xz-lzone.xy)/lzone.zw; vec4 ca=texture2D(control_a,lc), cb=texture2D(control_b,lc); float lcov=(lc.x>0.&&lc.y>0.&&lc.x<1.&&lc.y<1.)?cb.r:0.;
          float lw[5]; lw[0]=max(0.,1.-ca.r-ca.g-ca.b-ca.a); lw[1]=ca.g; lw[2]=ca.r; lw[3]=ca.b; lw[4]=ca.a;   // base, lush, dry, thin, soil
          vec4 lo[5]; float lh[5]; float hm=-9.;
          for(int k=0;k<5;k++){ lo[k]=lsamp(lorhT,k); lh[k]=lw[k]>0.001?lo[k].b+lw[k]*1.6:-9.; hm=max(hm,lh[k]); }
          hm-=.35; float sw=1e-4; float lb[5]; for(int k=0;k<5;k++){ lb[k]=max(lh[k]-hm,0.); sw+=lb[k]; }
          vec3 lc3=vec3(0.); vec4 lorh=vec4(0.); vec3 lnm=vec3(0.);
          for(int k=0;k<5;k++){ float b=lb[k]/sw; if(b>0.){ lc3+=b*lsamp(lalb,k).rgb; lnm+=b*lsamp(lnrm,k).xyz; lorh+=b*lo[k]; } }
          lnm=lnm*2.-1.;
          lc3*=(1.+(cb.g-.5)); lc3=mix(lc3, lc3*vec3(1.06,1.0,.86), clamp((cb.b-.5)*4.,0.,1.)); lc3=mix(lc3, lc3*vec3(.94,1.0,1.08), clamp((.5-cb.b)*4.,0.,1.));
          diffuseColor.rgb=mix(diffuseColor.rgb, lc3, lcov);`)
        .replace("#include <roughnessmap_fragment>", "#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor, lorh.g, lcov);")
        .replace("#include <normal_fragment_maps>", "#include <normal_fragment_maps>\n{ vec3 nw=normalize(inverseTransformDirection(normal, viewMatrix)); vec3 t=normalize(cross(vec3(0.,0.,1.),nw)); vec3 b=cross(nw,t); vec3 pn=normalize(t*lnm.x*2.4 - b*lnm.y*2.4 + nw*max(lnm.z,.2)); normal=normalize(mix(normal, normalize((viewMatrix*vec4(pn,0.)).xyz), lcov)); }")
        .replace("#include <aomap_fragment>", "#include <aomap_fragment>\nreflectedLight.indirectDiffuse*=mix(1.,mix(1.,lorh.r,.8),lcov);")
        .replace("#include <dithering_fragment>", L.debug ? "#include <dithering_fragment>\ngl_FragColor=vec4(L_DBG,1.);".replace("L_DBG", L.debug) : "#include <dithering_fragment>");
    };
    m.needsUpdate = true; });
}

