> **Current 19B results with the published 19A assets** — [QA](PUBLISHED_QA.md) · [Visual review](PUBLISHED_REVIEW.md) · [Gallery](published.html). The earlier 18A pass below is retained for comparison.

## Publication run

Use new names and folders in a future iteration. Scripts here can overwrite the named results. GPU checks ran sequentially against the existing server. Never change app files during a capture.

1. `check-publication.mjs` verifies current inputs and renderer derivatives. `binding-proof.mjs` also checks the GLB primitives and actual captured lightmap counts. `physical-parity.py` compares the two relevant files to the CRLF 18B source hashes with only declared visual edits excluded.
2. `publication.mjs live` was the initial 19A audit. `publication.mjs shared` and `inspect.mjs shared-details` are current. Keep the source tree fixed for the rest of the run. The local gallery needs the existing registered frames. `published-gallery.py` and `published-stats.py` consume these images.
3. The current route directory was selected by BOUNVERSE_PHASE=published. Run once without video and then separately with BOUNVERSE_VIDEO=1. The live-presets and live-geometry-proof drivers use the live directory for their separate checks. `encode.py published` from this directory runs only after timing completes. Encoding refuses existing files.
4. `published-metrics.mjs` and `published-verify.py` read the route ledgers, links, checks and MP4s. See [current QA](PUBLISHED_QA.md). Both `final` and `showcase` refer to earlier stages.
5. [Tree provenance](tree-derivatives.json) records shared copies. Do not run `share-trees.mjs` for ordinary setup. It writes renderer resources and the runtime lookup and requires revalidation against the publisher index.

# Step 19B evidence

Run the Node scripts from the repository root with the existing Vite server, the project Chromium cache and actual campus. Use new output names for future work. Do not regenerate 18B evidence or overwrite this run.

- `views.mjs benchmark` opened a fresh Chromium context, then navigated again and restored the ten registered cameras in each production lighting mode. The Performance Resource Timing buffer in this first run capped at 250. Use the separate `startup.mjs startup` capture for transfer totals. Vite serves campus files with no-store, so a repeat navigation can still transfer campus files.
- `inspect.mjs after` used the seven saved 18B poses and two new inspections of 162852684. Its upper-surface and base-terrain raycasts ignore shader discards deliberately. Compare hits with the runtime coverage bytes. The rendered views establish what actually remained visible. `diagnostic` preceded the side repair. `edge` tested the closure before final foliage calibration.
- `probe` failed with excessive sampler use and duplicate gzip decompression. `probe2` confirmed recovery. The first build logged a missing optional wind profile type, corrected in build2. Preserve these attempts.
- `route.mjs` derives from the offline 18B driver. Set BOUNVERSE_PHASE to a fresh directory, leave BOUNVERSE_VIDEO unset for timing and set it to 1 for the separate recorded pass. The route uses one initial developer setup, actual WASD/mouse controls and no mid-route teleport. Camera rotations use 144 small mouse moves. Setup and screenshot holds are excluded from sampled RAF times. Recorded audio taps the actual app master output in Chromium. This captures no microphone or desktop audio.
- From this directory run `../../pipeline/.venv/Scripts/python.exe -B encode.py final` only after GPU timing. Requires imageio-ffmpeg in .tools or the active environment. Raw CDP frame files are local. The MP4 holds the latest actual frame at each 15 Hz output time. Audio is Opus from MediaRecorder transcoded to AAC. No interpolated views or post-added soundtrack.
- `presets.mjs` and `geometry-proof.mjs` are scoped derivatives of the latest 18B checks. `ab.mjs ab` temporarily varies materials, PCF and a local reflection probe in a separate browser. None of these changes persist to the app.
- `node qa_review/iteration_19b/metrics.mjs` summarizes measured route windows. `gallery.py` asserts exact registered app camera parity and writes the local comparison gallery, linking the existing source frames without republishing them.
- `calibration.py` records matched opaque-texel means in linear RGB with each source material factor, indexed by exact 18A GLB SHA. The input albums are working files, so do not rerun after asset changes without checking the source version. `pack.py` documents the offline lawn and sound derivatives. It reads only local CC0 inputs and writes renderer-owned derivatives. Source and output SHA-256 values are in provenance.json and calibration.json.
- Run GPU checks one at a time. The project server must be running. The QA browser, temporary packages, staging archives and camera datasets are local dependencies. Do not bulk-stage any evidence or publisher work.
