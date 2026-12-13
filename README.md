# BOUNverse

A continuously walkable browser-based campus prototype built with TypeScript, Vite, Three.js, and Rapier. It includes a first-person capsule controller, slopes and gravity, jumping, sprinting, collision, a live minimap, graphics controls, and automatic campus integration.

The included campus is **synthetic demonstration data, not the real Boğaziçi University**. It works without API keys or external services. Real geography and reconstruction assets come from Claude's separate pipeline.

## Run on Windows

Requires Node.js 20.19+ or 22.12+ and a WebGL2-capable desktop browser. Run in PowerShell:

```powershell
cd "C:\Users\serha\Documents\ChatGPT\bogazici openworld\frontend"
npm install
npm run dev
```

Open the local URL printed by Vite (normally http://127.0.0.1:5173), then click **Start exploring**. The browser captures your mouse for free camera rotation. Esc releases it and pauses horizontal movement. A keyboard and mouse are required; touch controls are not implemented.

| Control       | Action                                                 |
| ------------- | ------------------------------------------------------ |
| WASD / arrows | Move                                                   |
| Mouse         | Look                                                   |
| Shift         | Sprint                                                 |
| Space         | Jump                                                   |
| R             | Reset to spawn                                         |
| Esc           | Release mouse / pause                                  |
| F             | Toggle FPS                                             |
| Gear button   | Graphics, speed, sensitivity, debug coordinates, reset |

The controller uses a fixed 60 Hz simulation with interpolated camera movement, acceleration, ground snapping, 35 cm autosteps, and a 45-degree climb limit. Low graphics disables dynamic shadows and reduces resolution. Balanced mode caps pixel ratio at 1.5. Trees use distance-based detail. Frame rate depends on hardware and supplied asset complexity.

## Build and verify

```powershell
cd frontend
npm test
npm run build
npm run preview
```

`npm test` checks schema validation, elevation array integrity, optional fields, and asset path restrictions. With the dev server running and Microsoft Edge installed, run `npm run test:browser` for both browser suites. They cover grounding, walking, sprinting, jump and landing, pointer lock, settings, reset, FPS, live campus replacement, GLTF mesh collision, distance unloading/reloading, missing asset and terrain recovery, building and perimeter collisions, and retention of a valid world after an invalid update. These tests intercept network responses; they never write to the pipeline-owned campus directory. They save a preview to `frontend/test-results/demo.png`.

## Integrating Claude's output

The generated South Campus manifest and all 245 referenced files have been checked against the contract and GLB headers. The real-data browser check loads the terrain, nearby buildings and stairs, follows the supplied spawn near Albert Long Hall, and tests walking, jump/landing, respawn, minimap labeling, source credits, and synthetic fallback. Run `npm run test:campus` with the dev server running and generated data present. It compares hashes of every campus file before and after testing. This dataset uses geographic footprints and elevation data with partly estimated architecture and vegetation; it is not a photogrammetric reconstruction. The live credits link opens Claude's supplied attribution file.

The latest published export uses GEDTM30 bare-earth terrain via OpenTopography, with origin elevation 101.118 m and spawn feet at local Y=-14.07 m. Paths, vegetation, landmarks, and building placements follow the new elevations. GLBs and credits bypass the browser cache; dependent textures and buffers receive a fresh per-scene revision URL so regenerated files at unchanged paths appear after a scene reload. The supplied attribution file identifies the current elevation source.

Claude's audited Hamlin–Washburn reconstruction is now published in `campus.json`. Spark 2.4.0 renders its original SPZ natively, using the accepted registration from Claude's `georef.json` and the published asset transform. The textured GLB is an explicit in-region comparison; clean core geometry supplies the loading/out-of-region/failure fallback. The separate collider GLB supplies physics in both visual modes. Other unregistered `.spz` files are not automatically placed.

Open settings, scroll to **Hamlin–Washburn reconstruction**, then choose **Visit Hamlin–Washburn passage**. Use **Visual representation** to switch between the original Gaussian Splat and textured mesh. **Hold camera for comparison** freezes the pose without changing the view when switching; WASD or jumping releases the hold. The normal FPS checkbox / F key still works. Native mode is enabled by default inside the valid recorded-camera region. It prefetches within 28 m of that path, fades over its 3–12 m viewing margin and releases native resources beyond 75 m. Clean building cores remain visible outside the capture and on load failure; damaged photographic geometry is never an automatic fallback. Runtime spatial/outlier filtering and a localized ground mask are reversible. See [reconstruction region configuration](contracts/RECONSTRUCTION_REGIONS.md) and [iteration 05 QA](qa_review/iteration_05/REPORT.md).

Run `npm run test:splats` with the dev server running to capture matched-camera screenshots and metrics under `frontend/test-results/splats/`, check separate collision preservation, verify missing-SPZ fallback, and hash-check Claude's campus files. `npm run sync:reconstruction` refreshes only the frontend registration descriptor from the accepted pipeline alignment after a future audit. See [the implementation and comparison report](contracts/GAUSSIAN_SPLATS.md) for format inspection, renderer evaluation, measurements, and remaining limitations.

Claude owns `pipeline/`, `data/`, and `frontend/public/campus/`. This engine owns `frontend/` except that campus subdirectory, `contracts/`, this README, and `.gitignore`. Do not overwrite generated assets when changing the engine.

Claude should publish `frontend/public/campus/campus.json` using [the schema](contracts/campus.schema.json) and [integration guide](contracts/INTEGRATION.md). Referenced GLB and texture paths are relative to `/campus/`. The engine reads the file at startup and every 15 seconds. Valid changed data replaces the current scene and resets the player to the new spawn. Missing or invalid initial data selects the separate fixture at `frontend/src/fixtures/demo.ts`; later invalid updates keep the working world. Missing optional assets are reported in a toast and retried without crashing.

The contract uses local meters: X east, Y up, Z south. Terrain GLB vertices use shared local coordinates. Individually positioned local building models belong in `assets`. Large meshes can be split into GLB chunks, which load within 220 m and unload beyond 300 m. Terrain stays resident. Native Gaussian Splatting is configured for the audited Hamlin–Washburn capture. Generic splat registration, Draco/KTX decoding, interiors and full geographic reconstruction are future work.

## Source layout

- `frontend/src/main.ts`: first-person input, fixed-step physics, renderer, HUD, minimap, settings, live-data polling.
- `frontend/src/world.ts`: world lifecycle interface, terrain, buildings, vegetation, GLTF streaming and mesh colliders.
- `frontend/src/native-splats.ts`: lazy Spark/SPZ decoding, exact reconstruction transforms, visual switching, streaming and cleanup.
- `frontend/src/reconstructions/hamlin-washburn.json`: frontend descriptor synchronized from Claude's accepted registration and recorded camera path.
- `frontend/src/data.ts`: validated, timeout-protected campus fetches and safe asset URLs.
- `frontend/src/fixtures/demo.ts`: synthetic sloping campus, paths, buildings, trees, landmarks, and boundaries.
- `contracts/`: shared schema and pipeline integration details.

No `.env` file is needed. Dependencies are open source. The renderer uses WebGL rather than a panorama viewer: the player can move continuously through the environment.


## Environmental rendering

Procedural grounds now use metre-scaled PBR lawn, stone, cobblestone, asphalt and concrete surfaces. Rendering-owned tree models replace primitive/cone vegetation with instanced branching meshes, canopy-preserving LOD and multi-view distant impostors. HDR sky/ambient lighting, directional contact shadows and material/contact AO share the existing forward renderer with native Gaussian Splats. Low, Balanced and High use one preset policy; startup and reselected Balanced shadows are identical.

All environmental assets are separate from campus data under `frontend/public/environment/`. [Asset sources and licenses](frontend/public/environment/ATTRIBUTION.md), [configuration/implementation](contracts/ENVIRONMENT_RENDERING.md), and [iteration 06 matched QA](qa_review/iteration_06/REPORT.md) describe the appearance defaults, metre scales, budgets and limitations. Tree appearances are visual choices and do not identify actual campus species. No geographical positions, footprints, stair vertex/index buffers or source reconstruction files were changed by this renderer.
