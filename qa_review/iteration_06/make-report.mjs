import fs from 'node:fs/promises';import path from 'node:path';import {createHash} from 'node:crypto';import assert from 'node:assert/strict';
const root=path.resolve('qa_review/iteration_06');const read=async p=>JSON.parse(await fs.readFile(path.join(root,p),'utf8'));
const before=await read('before.json'),after=await read('after.json'),presets=await read('presets.json'),materialCheck=await read('materials-check.json'),source=await read('inputs/source_hashes.before.json');
assert.equal(after.captures.length,9);assert.equal(presets.metrics.length,12);assert.deepEqual(after.errors,[]);assert.ok(presets.tests.every(t=>t.pass));assert.ok(materialCheck.pass);
const pairs=after.captures.map(a=>{const b=before.captures.find(b=>b.name===a.name);assert.deepEqual(a.snapshot.camera,b.snapshot.camera);assert.deepEqual(a.snapshot.reconstruction.transform,b.snapshot.reconstruction.transform);return {name:a.name,before:b,after:a};});
const changed=[],unchanged=[];for(const [file,hash]of Object.entries(source)){const actual=createHash('sha256').update(await fs.readFile(file)).digest('hex');(actual===hash?unchanged:changed).push(file);}
const reconstructionSources=Object.keys(source).filter(p=>p.includes('seg_TMsyf4WBJ9Q_385-500s')&&/\.(spz|glb)$/.test(p));assert.ok(reconstructionSources.length>=3);assert.ok(reconstructionSources.every(p=>unchanged.includes(p)));
const integrity={checked:Object.keys(source).length,unchanged:unchanged.length,externalChangesObserved:changed,reconstructionSourcesUnchanged:reconstructionSources,notes:'Published geography changed during the task, as expected from concurrent Claude work. This renderer never writes to public/campus, pipeline, or data. Paired screenshots use the immutable QA archive; live-campus regression hash checks passed during their final run.'};await fs.writeFile(path.join(root,'source_integrity.json'),JSON.stringify(integrity,null,2));
const geometry=presets.tests.find(t=>t.checked),plants=presets.tests.find(t=>t.plants),first=after.captures[0].snapshot.environment;
const label=name=>({'01-':'Normal spawn','03-':'Güney Meydan — ground','05-':'Anderson Hall — ground','07-':'Hamlin–Washburn passage','08-':'Reconstruction/procedural transition','13-':'Western hillside','14-':'Güney Meydan — above','15-':'Anderson Hall — above','17-':'Hamlin–Washburn — above'}[name.slice(0,3)]||name);
const perfRows=pairs.map(p=>`| ${label(p.name)} | ${p.before.performance.fps.toFixed(1)} | ${p.after.performance.fps.toFixed(1)} | ${p.before.performance.p95.toFixed(1)} / ${p.after.performance.p95.toFixed(1)} | [before](${p.before.file}) · [after](${p.after.file}) |`).join('\n');
const presetRows=['03-','05-','07-','13-'].map(prefix=>{const rows=presets.metrics.filter(m=>m.name.startsWith(prefix));return `| ${label(rows[0].name)} | ${['low','medium','high'].map(q=>{const m=rows.find(m=>m.quality===q);return `[${m.performance.fps.toFixed(1)}](${m.file})`;}).join(' | ')} |`;}).join('\n');
const checks=presets.tests.map(t=>`| ${t.name} | PASS |`).join('\n');
const report=`# BOUNverse iteration 06 — environmental rendering

2026-12-13, Europe/Istanbul. Existing development server: http://127.0.0.1:5173/.

## Result

**Procedural grounds now have real PBR surfaces; primitive/cone vegetation has been replaced with instanced branching tree models and multi-view canopy LOD. HDR daylight, material/contact AO and consistent shadow presets improve the environment without changing geography or the Gaussian Splat pipeline.**

[Open the matched before/after viewer](index.html) · [asset source URLs and licenses](../../frontend/public/environment/ATTRIBUTION.md) · [rendering configuration](../../contracts/ENVIRONMENT_RENDERING.md) · [PBR material calibration](materials.png).

No paid APIs, AI image generation, new photographic reconstructions or building geometry redesign were used. Rendering assets live separately under frontend/public/environment/. Native decoding, accepted transforms, region-aware containment, outlier filtering, ground masking and independent colliders remain active.

## What changed

| Area | Final implementation |
| --- | --- |
| Grass | ambientCG Grass004 color, OpenGL normal, roughness and AO at **1.4 m** repeat; 15 m macro texture and gentle tint variation break up uniform fields. Dry roughness remapping retains map variation while removing excessive HDR sun glints. |
| Paving | Poly Haven cobblestone at **1.5 m**, slate/stone pavement at **2 m**, asphalt at **3 m**, concrete at **2 m**. World-metre projection handles the source's stretched/zero UVs. Existing path types select finishes; concrete is supported for explicit pedestrian/concrete types and was separately GPU-tested, rather than inferred as a surveyed campus finish. |
| Vegetation assets | Six reusable GLBs: two broadleaf, two flattened umbrella-pine-like needle-canopy and two conifer appearances. EZ-Tree 1.1.0 MIT geometry/foliage, plus CC0 PBR bark. Detailed models contain **9,760–15,532 triangles**. All **${plants.plants}** supplied plant anchors are retained. Unknown records receive seeded appearance variation, not botanical identification. |
| Vegetation LOD | Instanced branches/alpha foliage near the camera; branch skeleton and canopy-boundary/tip cards retained at mid distance while interior leaves thin; **eight directional plus one canopy view** from the same model at distance. Complementary screen-door bands smooth LOD changes. No cone or empty 190 m level remains. Far visibility fades between 620 and 760 m. |
| Lighting and atmosphere | CC0 partly cloudy HDR sky plus PMREM image-based light, warm directional sunlight, restrained hemisphere fill and longer atmospheric perspective. Forward rendering remains in use; no depth-override/post-processing pass is imposed on Gaussian Splats. |
| Shadows and AO | 2048 Balanced / 4096 High PCF shadow maps with a tighter local frustum and texel-sized target steps. Real nearby foliage casts alpha-tested contact shadows. Source AO maps plus localized footprint/trunk indirect-light occlusion strengthen contacts. Low disables cast shadows/contact AO. |
| QA-13 | One qualitySettings/setQuality policy drives startup and reselecting presets. **Initial Balanced exactly matches reselected Balanced**, including map size, frustum and enabled state. |
| Resource lifecycle | Shared texture/material caches and instanced vegetation batches are released with the world. Cached paving materials survive individual streamed stair unloads. Campuses with no vegetation skip tree asset downloads entirely. |

Color maps use sRGB; normal/roughness/AO maps use linear data. Grass roughness is calibrated to 0.82–1.0, asphalt/concrete to 0.8–1.0 and stone/cobble to 0.68–1.0, preserving the source maps' relative variation. No terrain displacement was introduced.

## Matched original QA cameras

The nine cameras come directly from the independent original [QA audit](../QA_REPORT.md), including Güney Meydan, Anderson Hall, western hillside, the passage, the transition and aerial views. The **before** baseline is the containment-fixed prototype captured at the start of this iteration; **after** is the final environmental renderer. Position, yaw, pitch, FOV and reconstruction parent transform deep-match in all nine pairs.

Screenshots are unedited **2560×1440 PNGs**, DPR 1. The inspection/ JPEGs are resized review conveniences and are not the authoritative matched images. Camera holds/CDP positioning are QA-only; normal gameplay controls are preserved. Aerial captures force regular mesh chunks resident in that QA browser for coverage.

Claude independently changed published geography during the task. Both paired runs route campus reads to the same archived bytes under inputs/campus/. That archive isolates rendering changes without overwriting the live dataset or changing production routing. Existing regression suites also ran against the current live published campus.

### Balanced performance

Chromium 160 / Playwright 1.66, ANGLE D3D11, NVIDIA RTX 4080 Laptop GPU. Each camera warms for 4 s, then an independent requestAnimationFrame sampler measures 4 s. The in-game overlay uses a different rolling window. Values below are observed local samples, not hardware-independent guarantees or statistically isolated speedups. Concurrent pipeline/system load and GPU warmup differed between sessions; compare the raw samples as well as FPS.

| Camera | Before FPS | After FPS | p95 frame ms before / after | Matched PNGs |
| --- | ---: | ---: | ---: | --- |
${perfRows}

### Graphics presets

Each number links to its QHD screenshot at the same original camera. Preset changes retain the camera and collider count.

| Camera | Low FPS | Balanced FPS | High FPS |
| --- | ---: | ---: | ---: |
${presetRows}

| Budget | Low | Balanced | High |
| --- | --- | --- | --- |
| DPR cap | 1 | 1.5 | 2 |
| Directional shadows | Off | 2048, 55 m half-width | 4096, 85 m half-width |
| Full / mid tree distance | 24 / 85 m | 42 / 130 m | 65 / 190 m |
| Anisotropy | 2 | 8 | 16 |
| Footprint/trunk contact AO | Off | On | On |

In the final paired run, tree model/texture setup measured **${(first.vegetation.loadMs/1000).toFixed(2)} s** and HDR/PMREM setup **${(first.lighting.loadMs/1000).toFixed(2)} s**. Grounded startup was ${(before.groundedMs/1000).toFixed(2)} s before / ${(after.groundedMs/1000).toFixed(2)} s after. These are overlapping local asynchronous tasks, not additive durations; later GPU warmup and screenshot time are excluded. Rendering assets are local, and normal exploration does not trigger a loading screen or teleport. First-use shader/texture work can still cause startup stutter. Raw per-view draw, triangle and resource counters are included in the environment snapshots.

## Validation

| Check | Result |
| --- | --- |
| npm test | PASS — 15 tests, including original registration checks and new material units, deterministic appearances, continuous LOD coverage and preset budgets |
| npm run build | PASS — TypeScript and Vite; existing large-bundle warning remains |
| npm run test:browser | PASS — WASD, mouse capture, sprint, jump, building collision, live scene replacement, GLTF streaming/unload/reload, safety terrain and perimeter collisions |
| npm run test:campus | PASS on current published data — terrain, walking/landing, minimap/source metadata, reset and synthetic fallback; campus hashes stable during final test |
| npm run test:splats | PASS — 524,288 native decoding, identical-camera comparison, independent colliders, contained visibility and missing-SPZ clean fallback; source hashes stable during final test |
| Five PBR types | PASS — color, normal, roughness and AO maps render without shader errors, including concrete in the calibration scene |
${checks}

The sampled geometry test checked **${geometry.matched}/${geometry.checked} terrain/stair meshes**: rendered position and index buffers match the original archived GLB bytes. Some source GLBs omit normals and rely on flat source materials; the renderer adds an in-memory normal attribute for PBR shading. No position/index, terrain elevation, staircase shape, footprint or collision mesh is rewritten.

The smoke/streaming harness now explicitly waits for Chromium pointer lock before sending movement keys, and waits for new asynchronous environmental assets before fixed-duration movement budgets. A previous zero-travel failure came from input arriving before pointer capture. Original movement thresholds and collision bounds were retained.

## Ownership and concurrent source updates

No renderer action writes into public/campus/, pipeline/ or data/. Original SPZ, reconstruction mesh and collider hashes still match the initial archive. Of ${integrity.checked} initially published files checked at completion, **${changed.length} changed externally** during the known concurrent geographical work. These are recorded individually in [source_integrity.json](source_integrity.json); do not attribute those geography/stair updates to this renderer. The final live-campus and native regression runs independently passed their own before/after source hash assertions.

No shared campus schema change was needed. Source URLs, original authors where provided, license files, source download checksums and derived asset hashes are in [sources.json](../../frontend/public/environment/sources.json). Poly Haven and ambientCG assets are CC0; EZ-Tree geometry/leaf imagery is MIT with its full notice retained.

## Remaining limitations

- Existing building shells, unvalidated roof forms and coarse terrain still limit overall architectural realism. Those data/geometry concerns were intentionally left to the separate geographical work.
- Photographic SH0 splats retain baked lighting and cannot receive the procedural sun/ambient relighting or cast equivalent dynamic building shadows. Existing capture floaters, incomplete surfaces and ground-mask seams remain; containment was not weakened.
- Distant trees are view-sampled impostors. They preserve the authored canopy outline better than cones, including overhead views, but approximate parallax and can change silhouette when selecting another view. Mid LOD thins interior foliage. Foliage is static, with no new wind or subsurface scattering simulation.
- PCF shadows can show texel structure at close range, especially on dense foliage. Contact AO is a local proximity approximation, not screen-space/global-illumination AO. Far tree impostors do not cast directional shadows.
- High can draw several million vegetation triangles and allocate a 4096 shadow map. Low reduces geometry/shadow cost but still uses the same locally stored 1K PBR textures. Startup/model setup is heavier than primitives; memory/slow-device performance needs separate hardware profiling.
- Finishes and unknown tree appearances are artistic defaults. They are not claims about surveyed path materials or exact campus species. Concrete support is not a license to silently reinterpret untyped geography.

## Evidence and reproduction

- [Before raw measurements](before.json), [after raw measurements](after.json), [preset/geometry checks](presets.json), [material check](materials-check.json), [verification](verification.json).
- [Movement/streaming log](regression-browser.log), [current campus log](regression-campus.log), [native splat log](regression-splats.log), [unit log](unit-tests.log), [build log](build.log).
- [Before PNGs](before/), [after PNGs](after/), [all preset PNGs](presets/), [asset calibration](materials.png).

From the project root, with the existing Vite server running, run node qa_review/iteration_06/replay.mjs after and node qa_review/iteration_06/presets.mjs presets. Those replay the fixed dataset and original camera poses. Do not overwrite the supplied before baseline by rerunning it on the new frontend. Asset authoring and configuration details are in the linked rendering guide.
`;
await fs.writeFile(path.join(root,'REPORT.md'),report);
await fs.writeFile(path.join(root,'verification.json'),JSON.stringify({matchedCameras:pairs.map(p=>({name:p.name,positionRotationFov:true,reconstructionTransform:true})),presets:presets.tests.map(t=>({name:t.name,pass:t.pass})),materialCheck,sourceIntegrity:integrity,unitTests:15,build:'passed',browserRegressionLogs:['regression-browser.log','regression-campus.log','regression-splats.log']},null,2));
const data=pairs.map(p=>({name:label(p.name),before:p.before.file,after:p.after.file,beforeFps:p.before.performance.fps.toFixed(1),afterFps:p.after.performance.fps.toFixed(1)}));
await fs.writeFile(path.join(root,'index.html'),`<!doctype html><html lang="en"><meta charset="utf-8"><link rel="icon" href="data:,"><meta name="viewport" content="width=device-width"><title>BOUNverse iteration 06 — matched environment views</title><style>body{font:16px system-ui;background:#132023;color:#ebf2ef;margin:24px}a{color:#b6deca}header{display:flex;gap:24px;align-items:center;flex-wrap:wrap}select,input{font:inherit}figure{position:relative;max-width:1800px;margin:20px 0}img{display:block;width:100%}#over{position:absolute;inset:0;clip-path:inset(0 50% 0 0)}input{width:min(800px,100%)}p{max-width:1100px;line-height:1.5}.tag{position:absolute;top:12px;background:#14262ce0;padding:8px}#left{left:12px}#right{right:12px}label{display:block;margin:12px 0}</style><header><h1>BOUNverse — environment upgrade</h1><a href="REPORT.md">QA report and preset measurements</a><a href="../../frontend/public/environment/ATTRIBUTION.md">Sources and licenses</a><a href="materials.png">PBR calibration</a></header><p>Same archived campus dataset, exact original QA cameras, unedited 2560×1440 screenshots. Before: containment-fixed prototype. After: final PBR grounds, instanced tree models and HDR daylight. Both use Balanced. Move the divider to compare. Building/terrain geometry remains a separate source-data concern.</p><select id="view"></select><label>Before / after divider <input id="divider" type="range" min="0" max="100" value="50"></label><div id="metrics"></div><figure><img id="after" alt="After environment upgrade"><div id="over"><img id="before" alt="Before environment upgrade"></div><span class="tag" id="left">BEFORE</span><span class="tag" id="right">AFTER</span></figure><script>const views=${JSON.stringify(data)},select=document.querySelector('#view');views.forEach((v,i)=>select.add(new Option(v.name,i)));select.value='5';function show(){const v=views[select.value];document.querySelector('#before').src=v.before;document.querySelector('#after').src=v.after;document.querySelector('#metrics').textContent=v.beforeFps+' → '+v.afterFps+' FPS · single local 4-second samples; see report for caveats';}select.onchange=show;document.querySelector('#divider').oninput=e=>document.querySelector('#over').style.clipPath='inset(0 '+(100-e.target.value)+'% 0 0)';show();</script></html>`);
console.log('Saved final report/gallery:',pairs.length,'matched views,',presets.metrics.length,'preset samples,',geometry.matched,'geometry checks; external source changes:',changed.length);
