import fs from 'node:fs/promises';import path from 'node:path';import assert from 'node:assert/strict';
const root=path.resolve('qa_review/iteration_05');
const read=async p=>JSON.parse(await fs.readFile(path.join(root,p),'utf8'));
const before=await read('before.json'),after=await read('after.json'),acceptance=await read('acceptance.json'),integrity=await read('source_integrity.json');
const matched=after.captures.map(a=>{const b=before.captures.find(b=>b.name===a.name);assert.deepEqual(a.snapshot.camera,b.snapshot.camera);assert.deepEqual(a.snapshot.reconstruction.transform,b.snapshot.reconstruction.transform);return {name:a.name,before:b,after:a};});
assert.equal(matched.length,7);assert.deepEqual(after.errors,[]);assert.ok(acceptance.tests.every(t=>t.pass));assert.equal(integrity.changed.length,0);
assert.deepEqual(await read('inputs/registration.before.json'),JSON.parse(await fs.readFile('frontend/src/reconstructions/hamlin-washburn.json','utf8')));
const walk=acceptance.tests.find(t=>t.walks),wall=acceptance.tests.find(t=>t.secondPush!==undefined),passage=matched.find(t=>t.name.startsWith('07-'));
const rows=matched.map(({name,before:b,after:a})=>`| ${name.replace('.png','')} | ${b.performance.fps.toFixed(1)} | ${a.performance.fps.toFixed(1)} | ${b.performance.p95.toFixed(1)} / ${a.performance.p95.toFixed(1)} | [before](${b.file}) · [after](${a.file}) |`).join('\n');
const tests=acceptance.tests.map(t=>`| ${t.name} | PASS |`).join('\n');
const report=`# BOUNverse iteration 05 — reconstruction integration

2026-12-13, Europe/Istanbul. Existing local Vite server: http://127.0.0.1:5173/.

## Outcome

**QA-01 is resolved in the tested spawn/quad/outer-campus views. QA-05's automatic 220 m photographic/mesh switch is removed. QA-04 is mitigated locally, with remaining ground-edge seams.** The original Hamlin–Washburn facade detail remains visible in its captured passage. Collision and continuous movement tests pass.

This iteration changes only frontend integration, frontend tests and documentation/QA artifacts. No SPZ, GLB, campus.json, pipeline or data file was edited. All **${integrity.checked} checked Claude-owned published files** have matching SHA256 hashes, and the original frontend raw registration descriptor is unchanged. No paid service calls, alignment, mesh generation or reconstruction jobs were run. No shared campus schema changes were made.

[Open matched screenshot viewer](index.html) · [runtime configuration and Spark capability analysis](../../contracts/RECONSTRUCTION_REGIONS.md) · [cleanup requirements for Claude](CLAUDE_CLEANUP_REQUIREMENTS.md).

## Primary evidence and comparison method

The independent [original QA report](../QA_REPORT.md), [original screenshots](../screenshots/) and camera snapshots in audit_results.json were the primary evidence. Seven relevant original screenshots were copied into [original_qa_before/](original_qa_before/) without alteration.

The current pre-change frontend was then captured at those exact original camera positions to establish [before/](before/), followed by [after/](after/) with the final implementation. Position, yaw, pitch, FOV and parent reconstruction transform deep-match in **all seven pairs**. QHD PNGs are unedited, 2560×1440, DPR 1. Diagnostic CDP positioning/holding is limited to QA setup; the movement test uses ordinary keyboard input after setup. Aerial QA forces normal mesh chunks resident for coverage in that browser only.

Claude was concurrently updating geography. To isolate the rendering change, both paired runs route campus requests to a read-only byte copy in inputs/campus/. This changes no production source or dataset routing. Independent existing campus and splat tests also ran against the actual live published files. The original audit and new baseline are separately retained, rather than attributing any intervening dataset differences to this fix.

Chromium 160 / Playwright 1.66, ANGLE D3D11 on NVIDIA RTX 4080 Laptop GPU, existing Balanced graphics. Per-view measurement uses independent requestAnimationFrame timestamps for 4 s after 1.7 s warmup, then saves the screenshot. FPS overlay uses a different rolling window. These are single-run local observations, not statistically established speedups; browser/system load and shader warmup vary. The rendering change intentionally adds masking work, and performance is not improved at every view.

## Findings and implemented behavior

| Finding | Result | Evidence |
| --- | --- | --- |
| QA-01 — enormous peripheral images and reconstructed sky obscure normal campus | Native visibility now follows the recorded path and height envelope. World-space center masking and conservative size/needle filtering reject peripheral/sky data inside that envelope. Spawn and quad show clean normal geometry, both before and after visiting/loading the passage. | Pairs 01, 03; acceptance warm-return screenshots |
| QA-04 — procedural ground covers photographed ground | A runtime, confidence/height mask from upward-facing retained ground surfels suppresses only nearby procedural ground/path fragments while native imagery is visible. The central opaque path stripe is substantially reduced. Some green/beige edges and sparse speckled seams remain. | Pair 07; ground-mask-enabled/disabled diagnostic images |
| QA-05 — hard native/mesh switch around 220 m | Replaced by smooth 3–12 m path-distance and 3–6 m vertical view margins, with a 0.4 s exponential transition. Prefetch at 28 m; native resource release beyond 75 m after fade. Both old boundary cameras now show the same clean representation. | Pairs 09/10; two-direction keyboard transition trace |
| Damaged fallback could reintroduce photographic ribbons | Automatic fallback uses existing clean core meshes. Damaged atlas_facades appears only in explicit mesh comparison within valid views, with spatial clipping. Loading/failure/outer views use clean geometry. | Pair 17; existing missing-SPZ regression |
| Physics could follow visual clipping | No collider generation, geometry, movement-controller or terrain-height changes. Visual material/visibility changes do not remove physics. | Native wall push, unchanged comparison collider counts, movement and streaming suites |

## Runtime configuration and outlier investigation

The reusable ReconstructionRegion class implements reference-world bounds, optional include/exclude box/ellipsoid volumes, a polyline viewing corridor, vertical validity and damped transitions. ReconstructionEffects supplies reversible native filtering, clean/comparison material transitions and local ground masking. The frontend sidecar carries the existing asset transform into its reference frame; no accepted position, rotation or scale is changed.

Spark 2.4.0 exposes SplatEdit/SDF opacity masks and Dyno object/world modifiers. A custom worldModifier was selected because it can combine center masks and Gaussian-axis filtering in the existing renderer without a conversion or source mutation. Installed API behavior was checked, including shader compilation in Chromium. See the linked configuration guide for official references and limitations.

The raw source contains 524,288 Gaussians. Profiling found 80,923 centers above world Y=4; the bounded set has median largest sigma 0.099 m, p99 0.847 m, with multi-meter outliers. Final runtime rules fully reject 112,571 by spatial masks and another 1,152 by size/needle weight. **410,565 remain, including feathered/partially attenuated samples.** This is not an exported/cleaned count: all 524,288 remain decoded and allocated. Size attenuation starts at largest sigma 1.0 m and reaches zero at 1.4 m. Needle attenuation uses largest/middle axis ratio 20–36 only when largest sigma >0.6 m, avoiding false rejection of thin planar facade surfels.

The ground confidence texture contains 1,438 populated 0.5 m cells; suppression is bounded by camera-path proximity, source height and procedural fragment height. Uncertain or uncovered ground is preserved. Filter/mask overrides are diagnostic and reversible; originals remain intact. [Raw profile](profile.json).

## Performance at matched original QA cameras

| Camera | Before FPS | After FPS | p95 frame ms before / after | Matched screenshots |
| --- | ---: | ---: | ---: | --- |
${rows}

Native load/decode/setup: **${(passage.before.snapshot.reconstruction.loadMs/1000).toFixed(2)} s before / ${(passage.after.snapshot.reconstruction.loadMs/1000).toFixed(2)} s after**. Mesh initialization: ${(passage.before.snapshot.reconstruction.meshLoadMs/1000).toFixed(2)} / ${(passage.after.snapshot.reconstruction.meshLoadMs/1000).toFixed(2)} s. Grounded startup: ${(before.groundedMs/1000).toFixed(2)} / ${(after.groundedMs/1000).toFixed(2)} s. These exclude later GPU warmup and the visibility fade. The before implementation loads SPZ at spawn; after defers it until path prefetch range, so competing startup work and scheduling differ. Do not interpret these two initialization samples as a decoder optimization claim. SPZ transfer remains 8,798,369 bytes; resident splat allocation is unchanged.

The passage sample is ${(100*(1-passage.after.performance.fps/passage.before.performance.fps)).toFixed(1)}% slower in this pair. Runtime masking adds work, while outside-region rendering avoids splat overdraw. Campus draw/vegetation budgets were not changed.

## Acceptance and regressions

| Test | Result |
| --- | --- |
${tests}
| npm test | PASS — 11 tests, including region/anchor transform, transition continuity, clip volume rules and facade-safe outlier classification |
| npm run build | PASS — TypeScript and Vite; existing large-bundle warning remains |
| npm run test:browser | PASS — WASD/mouse, jump, sprint, building collision, scene replacement, GLTF streaming/unload/reload and perimeter safety |
| npm run test:campus | PASS — actual campus terrain, walking/landing, reset, minimap/source metadata and synthetic fallback; campus hashes unchanged |
| npm run test:splats | PASS — 524,288 decoding, identical-camera comparison, exclusive settled visuals, independent colliders and failed-SPZ clean fallback |

Continuous W/S walking crossed the local reconstruction margin in both directions, with intermediate opacity values. Maximum sampled horizontal step **${walk.maxStep.toFixed(3)} m**, maximum opacity change **${walk.maxOpacityStep.toFixed(3)}**, grounded samples **${(walk.groundedFraction*100).toFixed(0)}%**. No teleport or blocking loading screen is invoked by the integration. The explicit native wall test advanced only **${wall.secondPush.toFixed(3)} m** during the second 1.8 s push. These are sampled routes, not proof that every campus collision is correct. The pre-existing stair snag QA-03 was not changed.

[Raw before](before.json) · [raw after](after.json) · [acceptance trace](acceptance.json) · [source hashes/integrity](source_integrity.json) · [camera/assertion verification](verification.json).

## Diagnostic matched images

- Ground handling: [mask disabled](acceptance/ground-mask-disabled.png) / [mask enabled](acceptance/ground-mask-enabled.png).
- Native source filtering at the same held passage camera: [disabled](acceptance/filters-disabled.png) / [enabled](acceptance/filters-enabled.png).
- Warm return to [spawn](acceptance/warm-01-spawn-native-ground.png.png) and [quad](acceptance/warm-03-guney-meydan-native-ground.png.png) after the reconstruction has loaded.

## Remaining limitations

1. **QA-04 remains partially open:** missing/uncertain photographic ground still exposes procedural patches. A screen-door transition and confidence-mask edges can appear stippled; the mask avoids excavating unsupported parts of the terrain. There is no new traversable photographic geometry.
2. This capture is useful within its recorded walk, not a complete exterior building reconstruction. Small floating vegetation fragments, view-dependent streaks and incomplete distant context remain inside valid views. Bounds and sigma thresholds are integration safeguards, not semantic cleanup.
3. Center-based clipping cannot exactly cut projected Gaussian footprints. The runtime filters retain legitimate facade surfels conservatively; stronger automatic filtering risks removing useful detail. Precise offline cleanup requirements are documented for Claude, but no source cleanup was executed.
4. Transitioning to clean generic cores is visibly a representation change, now gradual rather than an abrupt damaged-mesh pop. Core shapes/materials remain temporary, existing assets. A slow first load keeps these cores visible while decoding; later fade-in is asynchronous.
5. Full source allocation and the runtime CPU mask-generation pass remain. Baked SH0 appearance is not relit by campus lights and does not supply dynamic shadows. No new LoD was generated.
6. Existing unrelated QA issues (terrain fidelity, stair snag, minimap proportions, vegetation, estimated heights) remain outside scope. No geography was corrected by this frontend patch.

## Reproduction

Use the existing dev server. From the repository root:

\`\`\`powershell
node qa_review/iteration_05/replay.mjs after
node qa_review/iteration_05/acceptance.mjs acceptance
\`\`\`

These scripts use the QA-local Chromium binary and fixed archive; change the executable path if necessary. They write only under iteration_05. The before/ source was captured before implementation; rerunning replay with a before argument on the fixed frontend would overwrite that baseline, so retain the supplied before files. Existing frontend suites accept BOUNVERSE_CHROMIUM for a Chromium executable, and otherwise keep their Edge default.
`;
await fs.writeFile(path.join(root,'REPORT.md'),report.replaceAll('\\`','`'));
await fs.writeFile(path.join(root,'verification.json'),JSON.stringify({matchedCameras:matched.map(p=>({name:p.name,camera:true,parentTransform:true})),registrationUnchanged:true,sourceIntegrity:integrity,qaErrors:after.errors,acceptanceChecks:acceptance.tests.map(t=>({name:t.name,pass:t.pass})),regressionCommands:{'npm test':'11 passed','npm run build':'passed','npm run test:browser':'passed','npm run test:campus':'passed','npm run test:splats':'passed'}},null,2));
const data=matched.map(p=>({name:p.name,before:p.before.file,after:p.after.file,beforeFps:p.before.performance.fps.toFixed(1),afterFps:p.after.performance.fps.toFixed(1)}));
await fs.writeFile(path.join(root,'index.html'),`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>BOUNverse iteration 05 comparisons</title><style>body{font:16px system-ui;background:#10191b;color:#eaf0ef;margin:24px}a{color:#b3dacf}select,input{font:inherit}header{display:flex;gap:24px;align-items:center;flex-wrap:wrap}figure{position:relative;margin:22px 0;max-width:1600px}img{width:100%;display:block}#over{position:absolute;inset:0;overflow:hidden;clip-path:inset(0 50% 0 0)}label{display:block;margin:12px 0}input{width:min(100%,800px)}.tag{position:absolute;top:12px;padding:7px;background:#152327dc}#left{left:12px}#right{right:12px}p{max-width:1000px;line-height:1.5}</style><header><h1>BOUNverse iteration 05</h1><a href="REPORT.md">QA report</a><a href="CLAUDE_CLEANUP_REQUIREMENTS.md">Cleanup handoff</a></header><p>Seven exact matched cameras from the original QA audit. Left: pre-change frontend. Right: final region implementation. QHD screenshots, same fixed campus dataset. Photographic passage detail is retained; distant views intentionally use clean building cores. Move the divider or select another camera.</p><select id="view"></select><label>Before / after divider <input id="divider" type="range" min="0" max="100" value="50"></label><div id="metrics"></div><figure><img id="after" alt="After region integration"><div id="over"><img id="before" alt="Before region integration"></div><span class="tag" id="left">BEFORE</span><span class="tag" id="right">AFTER</span></figure><script>const views=${JSON.stringify(data)};const select=document.querySelector('#view');views.forEach((v,i)=>select.add(new Option(v.name,i)));function show(){const v=views[select.value||0];document.querySelector('#before').src=v.before;document.querySelector('#after').src=v.after;document.querySelector('#metrics').textContent='Before '+v.beforeFps+' FPS · After '+v.afterFps+' FPS · 2560 × 1440 · single 4-second local samples';}select.onchange=show;document.querySelector('#divider').oninput=e=>document.querySelector('#over').style.clipPath='inset(0 '+(100-e.target.value)+'% 0 0)';show();</script></html>`);
console.log('Saved report, interactive matched gallery and verification for',matched.length,'pairs');
