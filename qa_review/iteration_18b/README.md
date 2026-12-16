# Step 18B evidence

Final report: `QA_REPORT.md`. Final generator: `finalize18.py`.

The final evidence uses the actual 18A manifest, not C1/Atlas or the initial v17 vegetation phase. `phases/initial-v17` preserves the earlier engine-only comparison; `phases/partial-dropin18A` preserves the interim recording that consumed replacement files before full integration. Original Step 17B evidence remains under `before/` and its isolated source snapshot under `baseline-app/`.

Local gameplay: http://127.0.0.1:5173/?production=1&v=18b . Add `dev=1` for wind settings. Release pointer lock before opening settings.

Final QA is `capture.mjs` with `BOUNVERSE_PHASE=after`, followed by `final18.ps1`. It runs browser tests sequentially; offline video encoding runs last. The older `run-checks.ps1`, `refresh-final.ps1` and `finish.py` describe intermediate phases and should not be used to regenerate the final report. Do not edit application sources/public files during an active browser test: Vite reloads invalidate the run.

The video uses actual QHD CDP JPEG frames and timestamp-preserving offline VP9 encoding. Its 15 FPS output is not game FPS; renderer RAF samples are saved separately. `attempts/stalled-live-encoder` is retained as a failed attempt, not counted as a pass.

`implementation-final.json` freezes frontend hashes. `source-before.json` protects the old source collection; `publication18/source-before.json` protects the new publication. Only the two metadata files independently republished by Claude differ from the historical snapshot; the old manifest is preserved as manifest.v17.json. Changes to a protected source should be investigated, not bypassed in the assertions.

No application fixture replaces the campus for matched screenshots or walking measurements. Initial inspection camera setup uses the developer/debug interface; the walking route then uses real continuous keyboard and mouse controls with real collisions.

The final additional preset sweep is presets.mjs; preset-check.json verifies all four presets and both ground-LOD lightmap bindings. Video review sheets sample the final 4:35 recording, with approximate five-second chronological spacing.
