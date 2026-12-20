# Step 23B evidence and rerun guide

Use QA_REPORT.md, index.html, final-publication.json and walking-metrics.json. `before/` is the pre-change capture, `final-publication/` is the actual final maritime publication. `accepted/` is the earlier shared-texture renderer validation and contains the 15-second reflection timing windows. It predates the final maritime metadata revision; use final-publication for the final vessel evidence. Original failed probes and intermediate scenery runs are retained.

Run GPU tests sequentially against the existing local Vite server. Do not edit frontend source or public assets while they run. Use a NEW phase/output directory: the scripts overwrite matching names. Do not run the archived patch helpers (`integrate.py`, `normalize-textures.py`, `release-staging.py`) as setup. `snapshot/` is a selective pre-change source copy, not a clean checkout.

From repository root in PowerShell:

```powershell
node qa_review/iteration_23b/final-publication.mjs unique-stills-phase
$env:BOUNVERSE_PHASE='unique-walk-phase'
node qa_review/iteration_23b/walk.mjs
$env:BOUNVERSE_VIDEO='1'
$env:BOUNVERSE_PHASE='unique-video-phase'
node qa_review/iteration_23b/walk.mjs
```

For blue-hour footage also set ATMOSPHERE=production-bluehour and SHORT=1. LEGACY=1 selects the pre-23B water/context. Clear those variables before the current environment run. Keep the temporary PAUSE_QA sentinel absent from the exact checked name; the renamed publication-verified sentinel documents the pause for Claude's concurrent update.

After ALL GPU timing and capture runs finish:

```powershell
pipeline/.venv/Scripts/python.exe -X utf8 qa_review/iteration_23b/encode.py qa_review/iteration_23b/unique-video-phase
```

The encoder uses the existing packaged ffmpeg, captured CDP JPEG timestamps and recorded Web Audio. It creates QHD H.264/AAC without optical interpolation. Capture cadence is separate from renderer FPS. Standard regression commands remain npm test, npm run build, test:browser, test:campus, test:splats in frontend. Set BOUNVERSE_CHROMIUM to the existing qa_review/.browser-cache Chromium executable if needed.
