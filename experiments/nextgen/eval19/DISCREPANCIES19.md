# Step 19A visual discrepancy inventory (real photographs vs the running app)

Method: 10 frames from the two walking videos whose cameras are registered in the campus frame (COLMAP, 697 frames, `work/v19/refs/registered_cams.json`), captured in Codex's running app (`?dev&production=baked`, same position, heading, pitch and vertical field of view; roll is not available in the app). Sheets: `eval19/before_a.jpg`, `eval19/before_b.jpg`. Supporting photographs: university GIS POI photos (Güney Kampüs 19/134–139, Theodorus Hall 54/49) and Wikimedia Commons (Anderson Hall, Albert Long Hall, Rectorate, Quidditch on the lawn).

Ranked by the share of the image they affect and how strongly they read as "game".

| # | Discrepancy | Where | Evidence | Impact | Owner / action |
|---|---|---|---|---|---|
| 1 | Lawn is one flat, dark, blue-green colour with a blurry tile; real lawn is a yellow-green, sunlit, finely textured sward with mowing variation, darker and thinner under trees, worn edges along paths | every lawn view (r01–r05) | r01, r03, r04, POI 19/134, Commons Anderson lawn | very high (30–50 % of frame) | asset: multilayer lawn material + control map (19A); Codex binds it on the terrain |
| 2 | Broadleaf foliage pale grey-blue with light fringes and white sparkles; real canopies are dark-mid green (evergreens) or bare in early spring | r02, r03, r06 | zoom `eval19/zoom_tree.png` vs r05/r06 | very high | asset: foliage atlas edge dilation, colour grade, translucency (19A) |
| 3 | The three big cedars by Hamlin (registered `tree_conifer_cedar`) are drawn as thin pale cypresses | r01, r06 | r01, r06, POI 19/135 | high | asset: cedar species (19A); Codex maps `cedar` types to it |
| 4 | Weeping trees are an umbrella dome with hanging strings | r02 | r02 (weeping tree at the roundabout), POI 19/134 (clipped weeping trees on the lawn) | high | asset: new weeping tree under the existing id (19A) |
| 5 | White placeholder blocks: Theodorus Hall and two 9–12 m "towers" that are really small huts (BSC-064, BSC-066) | r02, Güney Meydan, Anderson | ray-cast visibility ranking `work/v19/placeholder_visibility.json` | high (focal) | asset: new building models (19A) |
| 6 | Paths: real paths are concrete slabs with granite-sett borders and cobbled (granite sett) squares in warm grey-beige; app paths are smooth light grey, cobbles too cool and regular | r03, r04, r05, r06 | photos | medium-high | asset: sett border decals + paving colour (19A) |
| 7 | Dark lines across the cobbled square: vertical curb faces of 3–15 cm between support regions that are one continuous surface in reality | r06, r07 | app capture | medium | asset: ground small-step blending (19A); collision unchanged |
| 8 | Raised slab platforms and a dark hole in front of Hamlin's west door; real: cobbles slope to a stair with railings | r07 | app capture vs r07 | medium | asset: ground around stair 162852684 / Hamlin west (19A) |
| 9 | Clipped evergreen shrubs and low hedges line every path in reality; the app has few, small ones | r03, r04, r05 | photos | medium | asset: clipped shrub/hedge assets placed on evidence (19A) |
| 10 | Basketball court fence: real is chain-link mesh on posts; app is green vertical bars | r09, r10 | photos | medium | asset: chain-link fence (19A) if the fence is a pipeline asset; else Codex |
| 11 | Bench at the cedar square stands on its end | r06 | app capture | low-medium | Codex (placement scale/axes of `painted_wooden_bench`) |
| 12 | Light: real sun is harsher with strong cast shadows and deep contrast; app is soft | all | photos | medium | Codex (lighting); not changed by assets |
| 13 | Distant horizon: real shows stone-pine silhouettes and the Bosphorus; app shows green hills | r04, r09 | photos | low | out of scope (beyond the priority area) |
| 14 | Season: the spring video shows bare deciduous trees; the app is in full leaf (as the summer video) | r02, r05 | photos | info | keep full leaf (summer video, Commons, POI photos); noted in comparisons |
