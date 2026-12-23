# Step 24.5 local QA and reproduction

Read [QA_REPORT.md](QA_REPORT.md), [IMPLEMENTATION.md](IMPLEMENTATION.md) and [the matched gallery](index.html). Evidence is local only. All GPU captures are finished; no public deployment occurred. Near-photorealism, sustained 90 FPS and p95 below 20 ms remain open.

## Evidence and chronology

- Baseline source matches iteration_24b/final-source exactly. `baseline-hashes.json` pins the initial inputs. Final runtime is `final-source-v2/` and `final-source-hashes-v2.json`; all 116 entries still matched after capture.
- `baseline-retry.json` contains the 27 sequential single-feature controls; `baseline.json` preserves an earlier startup timeout. GPU elapsed queries are disjoint-checked and time individual render calls, not the full RAF frame. CPU render wall time includes driver backpressure. Costs are not additive and sequential drift matters.
- Final timing pairs: `walk-before-uncapped` versus `walk-after-lod-final`, and the later fresh `walk-before-repeat` versus `walk-after-repeat`. Keep both; the first final forward run regressed with a 1.35 s stall. `walk-after-uncapped` is an intermediate pre-LOD-fix result, not final acceptance.
- `accepted.json` / `accepted/` contain final daylight/night stills; `sunset-final.json` adds sunset. `camera-parity.json` verifies all 24 cameras/FOVs against retained 24B evidence. Full-resolution images are 2560x1440. Wind/vessel phases vary.
- `modes-final.json`, `fallback-final.json` and `integrity.json` cover representation/preset/physical parity, intentional manifest failure, and publisher/protected-file integrity. Native-splat failure intentionally returns 404.
- `unit-lod-final.log` is the final 114-test unit run. `build-final.log`, `browser-final-retry.log`, `campus-final.log`, `splats-final.log` pass. The earlier browser-final failure was a test pointer-lock ordering race; both input harnesses now await pointerlockchange before injecting WASD. Assertions were preserved.
- Day/night recordings and raw frames/audio/timestamps are under `video-day-final/` and `video-night-final/`. `media-verification.json` confirms full decode, audio and capture integrity. Capture cadence is about 10 distinct frames/s on a 15 FPS timeline; it is not renderer FPS.
- Rejected static-cache, multi-draw and parallel-startup experiments remain archived. Do not execute archived implementation/patch scripts or restore their prototype build as production.

## Run the current application

Use the existing server, normally `http://127.0.0.1:5173/?production=1`; night is `?production=night`. Add `dev=1` for inspection. Check listener/process identity before acting. Do not stop the owner's server, browsers or publisher jobs.

From repository root in PowerShell:

```powershell
npm --prefix frontend test
npm --prefix frontend run build
$env:BOUNVERSE_CHROMIUM=(Resolve-Path 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe').Path
npm --prefix frontend run test:browser
npm --prefix frontend run test:campus
npm --prefix frontend run test:splats
```

If no server is running, start `npm --prefix frontend run dev -- --host 127.0.0.1` in an owned terminal. Avoid starting a second server on another port and mistaking it for the tested one.

## Repeat performance or capture work

GPU QA must run sequentially, with sources/public assets frozen. Use a new iteration/output directory for a new task. These helpers embed this iteration's root; when reusing them, copy them to the new iteration and change only the output root. Never reuse existing phase names or blindly run verify.ps1/verify-rest.ps1: those historical queues overwrite evidence, and one intentionally stopped at the pointer-lock failure.

For a one-off additional phase in this iteration, choose a never-used name. Examples from repository root:

```powershell
$env:UNCAPPED='1'
$env:BOUNVERSE_PHASE='UNIQUE-current-walk'
node qa_review/iteration_24_5/walk.mjs
$env:LEGACY245='1'
$env:BOUNVERSE_PHASE='UNIQUE-legacy-walk'
node qa_review/iteration_24_5/walk.mjs
Remove-Item Env:LEGACY245
Remove-Item Env:UNCAPPED
node qa_review/iteration_24_5/profile.mjs UNIQUE-cost-control
node qa_review/iteration_24_5/capture-final.mjs UNIQUE-matched-stills
```

Clear `BOUNVERSE_VIDEO`, `ATMOSPHERE`, `SHORT`, `ROUTE` and `LEGACY245` when not intended. `BOUNVERSE_VIDEO=1` enables real gameplay recording; `ATMOSPHERE=production-bosphorus-night` selects night. Video capture has overhead: measure RAF timing separately. Actual ANGLE/RTX identity is recorded; a software renderer is not comparable. Retain GPU clocks/temperature/power readings and do not change the owner's desktop power settings/processes.

Encode only after all GPU tests exit. `encode.py` and `verify-media.py` use the locally installed Python 3.14 plus the existing imageio-ffmpeg binary. They target the retained final media names; copy/adapt output paths for new recordings. Do not run them over old evidence. `summarize245.py` regenerates only derived metrics/gallery from preserved results. `recover-handoff.py` is a read-only historical documentation recovery utility, not application setup.

## Rollback and preservation

`legacyPerformance245=1` restores Step 24 render paths; `legacyNight245=1` isolates older night calibration with current optimizations. `legacyRendering24=1` also disables 24.5. These flags do not change physical geometry. Selective pre-change source copies are retained in `baseline-source/`; do not restore the whole tree over concurrent work.

Claude's character/v25 files, pipeline/char25 and publisher QA appeared concurrently and are untouched. Root Markdown is ignored by the existing Git rule. Its pre-24.5 history is backed up explicitly in PROJECT_HANDOFF-before.md and AGENTS-before.md. The handoff recovery audit retains chronological document string edits; no archived script or publisher job was executed. Use explicit UTF-8 for text I/O.
