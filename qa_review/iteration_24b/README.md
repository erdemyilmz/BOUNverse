# Step 24B evidence and repeat instructions

Use the existing local Vite server; do not restart publisher jobs or user browsers. Chromium is `qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe`. Run GPU work sequentially, with no runtime/public edits during a capture. These scripts overwrite their chosen phase: choose a **new** name for repetitions.

`before/` and `before.json` are the actual Step 23 running application, before the Step 24 runtime changes. `snapshot/` preserves its frontend source. `normal-control/` isolates the float-normal correction without the other new effects. `after/` is a retained **failed** full-scene attempt (repeated distant-window shader patch). `final/` is the corrected pre-bollard comparison. `accepted/` includes the final mapped path-bollard lighting and is the acceptance comparison. The initial verification queue deliberately stopped with code 77 at the saved PAUSE marker before a walk; no active capture was interrupted. All stills use 2560×1440, DPR 1, High, 62° FOV and the exact same scripted poses. Istanbul is explicitly a diagnostic aerial pose, not a walkable destination.

Earlier `lighting-air-wake` failed GLSL parsing; `shader-fixed` exceeded the fragment sampler budget. `sampler-packed` is a successful early-loading shader check, **not** proof that the city was fully loaded. Keep these attempts; the final scripts wait for `scenery23.committed`.

From the repository root in PowerShell:

```powershell
node qa_review/iteration_24b/after-probe.mjs NEW_STILL_PHASE
$env:BOUNVERSE_PHASE='NEW_WALK_PHASE'
node qa_review/iteration_24b/walk.mjs
node qa_review/iteration_24b/mode-regression.mjs NEW_MODE_PHASE
```

Set `BOUNVERSE_VIDEO=1` for CDP JPEG plus the real Web Audio master; `ATMOSPHERE=production-bosphorus-night` or `production-sunset` selects a period. `SHORT=1` selects the passage/stairs/court/terrace portion, both ways. Unset VIDEO, ATMOSPHERE and SHORT afterwards. The baseline and final unrecorded full routes measure walking independently of screenshot/video overhead. The route initializes the player once, then uses actual W/A/D and mouse input, including rotations, rather than teleporting between destinations.

Encode **after** timing runs:

```powershell
& C:/Users/serha/AppData/Local/Programs/Python/Python314/python.exe qa_review/iteration_24b/encode.py qa_review/iteration_24b/VIDEO_PHASE
```

15 FPS output is a timestamp-resampled capture timeline. `encoding.json` records distinct captured cadence; it is not engine FPS. Retained JPEGs, audio and ledgers are authoritative. Standard regression commands from `frontend`: `npm test`, `npm run build`, `npm run test:browser`, `npm run test:campus`, `npm run test:splats`. Set `BOUNVERSE_CHROMIUM` to the executable above if needed.

Private runtime rollback is `?production=1&legacyRendering24=1`. This restores the Step 23 rendering paths without touching publisher files, physics or source assets. No public deployment is part of this iteration.


After accepted stills closed, the foam-tail expression was changed from reversed smoothstep edges to `1 - smoothstep(ascending edges)` for defined GLSL behaviour. Standard regressions, sustained walks and the dedicated actual-vessel captures use this final expression. Ground, light, camera and atmosphere settings did not change; the stills are not used to establish wake motion.

`accepted/` and `walk-accepted/` preserve the pre-fastpath implementation. Its forward walking regression prompted two algebraically equivalent shader fast paths: skip haze at distances ≤140 m and skip coverage noise for fully resident/fully excluded LODs. `optimized/`, `walk-optimized/`, `mode-optimized.json` and the videos are the final runtime evidence. `mode-accepted` completed parity checks but its isolated distance-material harness omitted the reference PointLight required by Three.js; the corrected harness supplies that shadow context. No impostor publication was activated.

## Authoritative final evidence after 24A publication

Claude published the final package while this task was in progress, under production/env/v24 (not the provisional distant/v24 directory). **final24/** and final24.json are the final matched 24A-plus-renderer captures; **walk-final24/**, **mode-final24.json**, **verification-final24.json**, **video-*-final/** and **fallback-final.json** are final runtime evidence. Earlier complete/ is pre-final near-building atmosphere-hook correction. Root staging/shader/quality checks are retained, not overwritten. See QA_REPORT.md and index.html.

Final reproduction: complete-probe.mjs NEW_PHASE waits for all four v24 layers; verify-final24.ps1 shows the exact executed sequence, but choose new phase/log names before rerunning. The current PAUSE_QA contains RESUMED and is inactive; any nonempty content without that prefix holds the next walking script before browser launch. Prior hold contents are preserved in the renamed marker files. The live app sources/public assets must remain frozen during capture.

The last build/unit set has 107 tests. Source hashes are in final-source-hashes.json, all tested source in final-source/, and source/publication preservation in integrity.json. Encoding and media verification use Python314 and existing local tools; no package install, asset publisher, paid API or cloud service was used. Final videos were encoded only after all timing work and GPU QA closed.
