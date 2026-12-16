# Step 17A: light baking and completing the campus environment

Published to `frontend/public/campus/production/`. The manifest keeps the `bounverse.production.v1` schema, so the app's validator still accepts it; every Step 17A field is additive. The 16A manifest is saved as `manifest.v16.json`, and all 16A files are kept.

## 1. Indirect-illumination bake

**What is baked.** Only light that is not direct sunlight:

- **Sky pass:** DIRECT diffuse light from the sky. It uses `daylight.hdr` with its sun disk removed: the 61 pixels around the peak are replaced by the surrounding sky, the image is rotated by 0.35 rad as the app does, at strength 0.95.
- **Bounce pass:** INDIRECT diffuse light, from both sky and sun light reflected between buildings, the ground and terrain.

The direct sun term is never baked, so the app keeps its dynamic sun and shadows. Photographed shadows, AO maps and darkened albedo play no part in the bake. Occlusion, the light reflected between buildings and onto them from the ground, and the darkening where parts meet all come from Cycles path tracing (8 bounces: 6 diffuse, 2 glossy).

**Tools.** Blender 4.5 LTS (official package), Cycles on OptiX on the local RTX 4080 Laptop GPU. Sky pass at 512 spp, bounce pass at 1024 spp. The full set (7 buildings, the ground, 2 LODs each) bakes in about 12 minutes.

**Units.** Each texel holds irradiance E in three.js units, so `lightMapIntensity = 1` reproduces the app's diffuse sky light (Lambert × E). This was checked against a test sun: strength 1 bakes E = 1. Cycles sun strength 3 matches the app's directional light at intensity 3.

**The app's HDR contains the sun.** `daylight.hdr` has its sun disk in it, about 3 of its ~4.8 units of horizontal irradiance. As a result, the app's IBL diffuse lights surfaces with unshadowed sunlight even in shade, on top of the real-time directional sun. Replacing the IBL diffuse term with this lightmap removes that double count. Shaded courts and passages therefore get darker with the bake on. That darkening is the correct result.

**Lightmap layout.** TEXCOORD_2 holds a non-overlapping xatlas layout, checked to be a single page. Texel size at LOD0 is 7–9 cm on the large buildings and 3 cm on the Infirmary; at LOD1 it is 18–31 cm. Some parts have no lightmap and stay lit by the app's sky: window frames, glazing bars, railings, ornaments smaller than 0.05 m², glass, and faces buried in the terrain. Where such a part shared a material with a lightmapped part, its copy of the material is named `<material>_rt`.

**Validity.** Some walls continue behind quoins and pilasters, so 16–29% of texels sit inside another part of the same model. A dedicated pass bakes light emitted only from back faces to find those texels. They are then refilled from visible texels of the same chart. This removed the black blotches the first bakes showed.

**Output.**
- `lightmaps/v17/<asset>_lod{0,1}.hdr`: Radiance RGBE, linear. LOD0 maps are 2048 px (about 13 MB each); LOD1 maps are 1024 px (about 3 MB each).
- `lightmaps/v17/lightmaps.json` follows the app's `bounverse.indirect.v1` contract: one entry per asset, LOD and material; `uvChannel` 2, `encoding` rgbe, `intensity` 1, `indirectOnly` true, `includesSkyBounce` true, and `includesAO` true (the bake already contains occlusion).
- KTX2/BC6H would make the maps about 4× smaller, but it needs an external encoder binary, which was not run.

## 2. Architectural realism (all 7 production buildings)

- **Windows.** Each window's glass gets one cell of a simplified-interior atlas (16 rooms: walls, floor, shelves, doors, desks, lamps, curtains and blinds, with depth falloff). These rooms are inferred stand-ins, not observed. Each window also gets its own roughness with smudges and a faint waviness in the panes. The zero normals carried over from 16A are repaired. Windows now read as glass with rooms behind them instead of black holes.
- **Masonry.** The stone texture offset changes per facade plane, so the texture no longer repeats in line across walls. Weathering is in COLOR_0:
  - darker stone from splashing and rising damp in the lowest 0.9 m;
  - grime on upward-facing ledges;
  - a ±2.5% tone per facade;
  - broad mottling of about ±10%.
- **Foundations.** Faces more than 0.1 m below the terrain are left out of the bake. The wall-foot weathering hides the joint between building and ground.
- **Roofs.** Eaves are darker and dirtier than ridges, each roof plane gets its own tone, and there is faint lichen toward the eaves.
- **Ground.** Paving albedo is now in the weathered-paving range, and strips at wall feet are darker.

## 3. New buildings around Güney Meydan

| Model | Replaces | Evidence |
|---|---|---|
| Van Millingen Hall (Rectorate), BSC-053 | `bldg-osm-way-162852672` | **Observed:** off-white plaster, timber sash windows with glazing bars, white surrounds (Commons photo, Ks2754, CC BY-SA 4.0). **Probable:** hipped clay roof (Commons "South Campus Detail"). **Inferred:** three storeys and all dimensions. The ivy is not modelled. |
| Henrietta Washburn Hall with Dodge Hall, BSC-041 (+ BSC-074) | `bldg-osm-way-162852671`, also `bldg-osm-way-350966143` | Dodge Hall's OSM outline lies entirely inside Henrietta Washburn Hall's, so it is the `dodge_hall` block of one model. **Observed:** grey rubble stone and pale dressed surrounds (university GIS photo of the Orta Kantin, which is in this building). **Inferred:** storeys, heights, roofs, and the split into blocks. |
| Infirmary (Revir), BSC-048 | `bldg-osm-way-162852660` | **Observed:** light grey render, white two-light windows, flat roof with a projecting edge (university GIS photo). **Inferred:** storeys on the downhill side. |

The models are built by the architecture pipeline from the GIS footprints with new specs (`pipeline/config/architecture/BSC-0xx.json`, all marked inferred or observed field by field). Each has new materials: a CC0 plaster tinted to the photographed colour, and flat colours for the frames. Each also has production LODs, the realism pass and a lightmap. In the manifest, each new building's `assetId` is the id of the placeholder it replaces, so the app hides the white box. `campus.json` is unchanged.

## 4. Trees

- **Stone pine (Pinus pinea), `stonepine_a/b/c`.** Three canopy variants, 12–14.5 m tall with crowns 10.4–12.4 m across. The pads of the umbrella crown are placed first, then branches grow to clusters of pads and limbs to clusters of branches, all from a curved trunk. Needle pads are alpha-tested cards rendered from Poly Haven `pine_sapling_small` twig geometry (CC0). The bark is Poly Haven `pine_bark` (CC0). LOD0 has about 10–11k triangles; LOD1 has about 2.7–3.1k.
- **Oriental plane (Platanus orientalis), `plane_a/b`.** Mature broadleaf trees 15.5–18 m tall with ovoid crowns, using the `bark_platanus` bark (CC0). This adds a variety the library lacked.
- **All trees:** pivot at the trunk base, +Y up, metres. Alpha is MASK 0.42 and double-sided, and card normals follow the crown. Wind data is in the custom vertex attribute `_WIND` (x = sway weight from 0 at the trunk to 1 at the foliage, y = per-branch phase).

## 5. Screenshots

`eval17/final_*`: the published files rendered from the same cameras with the bake on and off, under BOUNverse and neutral lighting. With the bake on, the lightmap replaces all diffuse sky light; the sun, its shadows and the IBL specular stay real-time.

## 6. Limits

- The ivy on the Rectorate and the interiors behind the windows are not observed geometry. The interiors are generic and simplified.
- Lightmaps are RGBE. KTX2 was not produced.
- Vegetation is not in the bake.
- The placeholder colliders of the replaced buildings are still in `campus.json`. The new models ship their own colliders in `models/architecture/`.
