# Step 18A report: natural environment assets

All assets are published in `frontend/public/campus/production/` under new `v18` paths. The 16A and 17A files are untouched, and the 17A manifest is kept as `manifest.v17.json`. Every source is CC0 (Poly Haven, ambientCG) and recorded in `LICENSES.md` and `licenses18.json`. Nothing paid was used. The new tools, KTX-Software 4.4.2 and gltfpack 1.3, are official releases installed after approval.

The contract for Codex is in `ENVIRONMENT_ASSETS_HANDOFF_18A.md` (project root). It covers wind, pivots, the grass library, decals, the ground, lighting and compression. Codex's `production.test.ts` passes (7 of 7) against the new manifest.

## What was made

### Trees

There are 14 trees, each with LOD0 and LOD1.

| Species | Variants | LOD0 triangles |
|---|---|---|
| Stone pine | a, b, c, young | 25–40k |
| Oriental plane | a, b, old, young | 65–178k |
| Italian cypress | a, b, c | 15–34k |
| Broadleaf | a, b, young | 28–53k |

- **Branching.** Space colonisation inside irregular crown envelopes. The stone pine is a flat umbrella; the cypress uses rule-based whorls.
- **Wood.** Pipe-model radii, collars at the junctions and a buttressed root flare.
- **Bark.** Poly Haven diffuse, normal and ARM maps.
- **Foliage.** Photographic leaf and needle clusters, with translucency and per-cluster tint.
- **Drop-in ids.** `stonepine_a/b/c`, `plane_a/b` and `cypress_procedural` replace the 17A models in place.
- **Pivot.** The trunk stays on the registered position even though the app recentres on the bounding box.

### Wind

The `bounverse.wind.v1` layout is compatible with the shader the app ships today, so the trees and grass animate without code changes. It carries:
- sway weight and per-branch phase;
- flutter;
- branch weight;
- branch pivots and stiffness in `_BRANCH`.

LODs share the same values. Compressed files carry the same data in standard attributes.

### Grass and ground vegetation

11 instancing-ready assets on one shared atlas:
- short lawn, long grass, dry grass and clover;
- two weeds;
- low shrub and ground cover;
- plane, mixed and needle litter.

### Decals

823 decals:
- wall-foot dirt on every production wall, traced from the models;
- moss on north-facing walls;
- grass–paving edges, only where the runtime lawn mask is green;
- soil rings and tree pits, needle mats and leaf litter;
- paving cracks and stains.

No exposed roots were added, because there is no evidence for them.

### Ground

- **Heights.** Every vertex is at the app's own support height + 0.015 m (p99 deviation 2.6e-6 m). Height steps become curb faces.
- **Stairs.** The paving is cut only where stair treads really lie, and the remaining gaps are paved at support height.
- **Collision.** Unchanged. No stair geometry was made from collision ramps.

### Lighting

- **Rebake.** All 7 buildings and the ground were rebaked with the app's own production-daylight numbers:
  - the same sun suppression as `makeSunless`;
  - environment 1.15;
  - sun 2.8 `#fff3df`, used for bounce only.
- **Ground in the bake.** The bake now includes the corrected ground.
- **Ambient.** The hemisphere is not baked. The duplicate ambient on unmapped materials is written up for Codex with numbers.

## Compression (measured)

| Set | Master | Runtime variant |
|---|---|---|
| Trees | 103.1 MB | 22.1 MB (meshopt + KTX2, textures shared per species) |
| Shared atlases | 22.5 MB PNG | 12.2 MB KTX2 (GPU memory 165 → 41 MB) |
| Lightmaps | 123.0 MB RGBE | 93.3 MB half-float KTX2 + zstd, bit-exact to the masters |

- **Not used:** 8-bit RGBM lightmaps (range-limited, 0.4 % p99 error).
- **Not possible with these tools:** BC6H / UASTC-HDR.
- **Masters:** published next to their variants.

## Comparisons (`experiments/nextgen/eval18/`)

| Sheet | Content |
|---|---|
| `h1_pedestrian.jpg` | Pedestrian height: 17A, 18A masters, and 18A compressed. |
| `h1_medium.jpg` | Medium distance: 17A, 18A with bake, and 18A without bake. |
| `h1_trees_close.jpg` | Tree close-ups: 17A, 18A LOD0, and 18A LOD1. |

All use the app's production lighting, reproduced in the QA renderer.

## Known limits

- **Stone pine from below.** The crowns still read slightly leafy rather than needle-tufted.
- **Cypress.** The surface is a little card-like at close range.
- **Passage stair (162852684).** The pale strip in the QA view is the campus terrain covering this stair: its collision ramp lies up to 0.8 m below the terrain, and the QA renderer does not cut terrain holes as the app does. This is reported to Codex.
- **Download size.** The v18 masters add about 262 MB. Using the compressed variants keeps the runtime download near 130 MB for everything new.
