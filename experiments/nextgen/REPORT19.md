# Step 19A report: photoreal scene completion

Judged against 10 registered real frames (`eval19/final_a.jpg`, `eval19/final_b.jpg`: photo | app before | app after publishing | QA renderer with everything that still needs Codex binding).

## Visible in the app now (drop-in, verified at the reference cameras)
- All 18A trees: foliage regraded to the photographed crowns, alpha edges dilated, translucency rims removed, sky specular reduced. The pale grey-blue, sparkly canopies are gone (r02, r03, r05 most clearly).
- Seven white placeholders replaced: Theodorus Hall (buff ashlar, gable roof, from the university photo), John Freely Hall, Institute of Social Sciences, Data Science Institute, two huts and the security kiosk. Inferred parts are labelled in each spec. Visible in r01 and r02 (white block left of the roundabout is now a building).
- Lightmaps for these buildings baked with the 18A set-up.

## Ready but needs Codex to bind (shown in the QA column)
- Lawn material `bounverse.lawn.v1`: 5 CC0 photo layers with evidence-based control maps (shade, drip lines, path-edge wear, convex dry areas), no-tile sampling, normal/roughness; calibrated to the lawn luminance and hue in r03/r04.
- New weeping tree (mound with trunk, closed crown instead of the umbrella with strings) and tiered cedars for the 5 campus.json cedars (today drawn as cypresses).
- Granite-sett half of the lawn-to-Hamlin footpath (observed in the walk frames); chain-link material for the court fence (r09/r10).

## Findings for Codex (physics untouched)
- The dark lines across the cobbled square and the raised slabs at the Hamlin west approach and the foot of stair 162852684 are steps between support floors in the app's support data, not texture defects (`work/v19/square_steps.json`, app screenshots in `eval19/app_stairs/`). Merge the floors, then the ground is regenerated and its lightmap rebaked.
- Bench at the cedar square stands on its end; chain-link fence drawn as green bars.

## Still different from the photos
- Lawn and weeping trees until Codex binds them. The photo trees are mostly leafless (March); ours are in leaf.
- r01 camera sits inside the large tree at gm-001 (registration ~2 m off from the real position), so that row isn't a fair comparison.
- No pedestrians, cars or seasonal state; sky and exposure differ (the camera's wide-angle profile is very saturated).

## Licences
All new sources CC0 (Poly Haven, ambientCG Grass001/003/005, Ground037, Fence003) or the university GIS photo used as reference only. Details in `production/licenses19.json` and LICENSES.md.
