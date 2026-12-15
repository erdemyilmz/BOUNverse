# Environmental asset sources

All assets are rendering-owned and served locally. No paid APIs or new photographic reconstructions were used.

| Asset | Original source | License |
| --- | --- | --- |
| grass | [Source](https://polyhaven.com/a/leafy_grass) | CC0-1.0 |
| grass-macro | [Source](https://polyhaven.com/a/aerial_grass_rock) | CC0-1.0 |
| cobblestone | [Source](https://polyhaven.com/a/cobblestone_floor_01) | CC0-1.0 |
| stone | [Source](https://polyhaven.com/a/stone_tiles_02) | CC0-1.0 |
| asphalt | [Source](https://polyhaven.com/a/asphalt_02) | CC0-1.0 |
| concrete | [Source](https://polyhaven.com/a/concrete_floor_02) | CC0-1.0 |
| daylight sky | [Source](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) | CC0-1.0 |
| oak foliage texture (appearance only) | [Source](https://github.com/dgreenheck/ez-tree/tree/main/src/app/public/textures/leaves) | MIT |
| ash foliage texture (appearance only) | [Source](https://github.com/dgreenheck/ez-tree/tree/main/src/app/public/textures/leaves) | MIT |
| pine foliage texture (appearance only) | [Source](https://github.com/dgreenheck/ez-tree/tree/main/src/app/public/textures/leaves) | MIT |
| bark | [Source](https://polyhaven.com/a/bark_brown_02) | CC0-1.0 |
| maintained lawn (runtime grass) | [Source](https://ambientcg.com/view?id=Grass004) | CC0-1.0 |
| offline authored tree models and eight-view impostors | [Source](https://github.com/dgreenheck/ez-tree) | MIT |

Poly Haven assets: CC0, https://polyhaven.com/license . ambientCG assets: CC0, https://docs.ambientcg.com/license/ . Both permit redistribution and commercial use. Source maps retain their copyright/license status.

EZ-Tree by Daniel Greenheck, https://github.com/dgreenheck/ez-tree , MIT; complete notice in licenses/ez-tree-MIT.txt. Foliage image licensing is clarified in licenses/ez-tree-textures.md. Generated GLBs and directional/canopy atlases are local derivatives. Species words in source presets describe appearances, not identified campus species.

Exact original download URLs, authors where provided, source checksums, derived hashes and repeat dimensions are recorded in sources.json. The Poly Haven leafy-grass evaluation set is retained as reusable source material; maintained lawns use ambientCG Grass004 at a 1.4 m repeat.

Basis Universal KTX2 transcoder: bundled unchanged from Three.js 0.182 examples; [Binomial LLC source](https://github.com/BinomialLLC/basis_universal), Apache-2.0. The upstream README and complete license are included in `basis/`. Rendering-owned hedge detail reuses the existing licensed oak atlas; no new external vegetation asset was acquired.

## Step 16B NextGen asset provenance

All new third-party material/model downloads are free CC0 Poly Haven publications. Official source URLs and verification ledgers are retained locally; no paid API, paid asset or cloud GPU service was used.

| Runtime asset | Source | License / use |
|---|---|---|
| Branching broadleaf tree; derived hedge and shrub leaf canopies | [tree_small_02](https://polyhaven.com/a/tree_small_02) | CC0-1.0; near/far Meshopt/WebP derivatives |
| Conifer appearance | [pine_sapling_small](https://polyhaven.com/a/pine_sapling_small) | CC0-1.0; one variant from the source display row, near/far LOD |
| Calibrated facade stone maps | [stone_wall_02](https://polyhaven.com/a/stone_wall_02) | CC0-1.0; colour, normal and ARM |
| Existing wooden furniture surface detail | [wood_table_001](https://polyhaven.com/a/wood_table_001) | CC0-1.0; colour, normal and ARM |
| Localized ground soil detail | [brown_mud_03](https://polyhaven.com/a/brown_mud_03) | CC0-1.0; colour, normal and ARM; dry material response |

Source license: [Poly Haven CC0](https://polyhaven.com/license). Tree names describe appearances, not botanical identification of campus plants. The Bermuda grass, shrub_02 and searsia_lucida libraries were evaluated but rejected for active NextGen lawn/hedge rendering. Their retained downloads are not evidence of runtime use.

Maintained-lawn floor textures remain [ambientCG Grass004](https://ambientcg.com/view?id=Grass004), CC0-1.0. Three-dimensional lawn blades are rendering-owned curved/tapered geometry, not primitive cones and not the downloaded Bermuda display row. Existing foliage atlases and pavement/HDR licenses remain in the environment attribution file.

Claude's campus geometry, photographed materials and prepared partially delit maps are project-supplied assets, not relabelled CC0. Only separate masonry derivatives under `frontend/public/environment/nextgen/architecture/` are written. Original campus/nextgen publications remain unchanged. Photo-derived normal/ORM were evaluated; the final derivatives embed base colour only and use calibrated runtime PBR normal/ARM maps.

Distant terrain is derived from the existing Copernicus GLO-30 DSM. Attribution: Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. Geographic origin and source hash are recorded in the derived context metadata. Approximate distant urban massing is a visual proxy, not surveyed architecture or a new reconstruction.

Verification: [active asset audit](../../../qa_review/iteration_16b/asset-audit.json), [vegetation download ledger](../../../qa_review/iteration_16b/download-ledger.json), [detail ledger](../../../qa_review/iteration_16b/detail-download-ledger.json), [source preservation](../../../qa_review/iteration_16b/source-preservation.json). WebP is transfer compression; no GPU-resident texture compression improvement is claimed.
