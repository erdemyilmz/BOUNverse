# Environment assets handoff: Step 20A (for Codex)

The assets are published and the app already picks them up. No frontend change is required. Production tests `npx tsx --test src/production*.test.ts` pass 13 out of 13, and the app reports "PRODUCTION · BAKED INDIRECT".

## A. What changed in `frontend/public/campus/production/`

- **`manifest.json` step `20A`.** The 19A copy is kept as `manifest.v19.json`.
  - `arch-BSC-050` (Anderson Hall) and `arch-BSC-018` (Washburn Hall) now point to `buildings/v20/*_lod0/1.glb`.
  - Position, rotation and scale are unchanged: exactly the campus transform.
  - Each entry has a `step20` block with the change, evidence, spec path, builder, lightmap files and the replaced 17A LODs.
- **`lightmaps` → `lightmaps/v20/lightmaps.json`.** The 19A contract, with every entry of these two assets replaced.
  - Material names follow `<B>_<part>`: `BSC-050_stone`, `_trim`, `_roof` and the others.
  - Bindings are the same as before: TEXCOORD_2, RGBE `.hdr`, indirectOnly, includesAO, includesSkyBounce.
  - Runtime-lit duplicates are named `*_rt`, as in 17A.
- **`compression.step18.index` → `compressed/v20/compressed.json`.** The 19A index, with `lightmaps.BSC-050_lod0/1` and `BSC-018_lod0/1` replaced by KTX2 rgba16f files. These are keyed by master url and sha256, as before.
  - A new optional key `buildings20` lists meshopt + KTX2 variants of the two buildings, with float TEXCOORD_2 kept.
  - The current loader ignores `buildings20`. Use it if you want compressed buildings.
- **`materials20`.** The reusable architectural material library at `materials/v20/a20_*` (CC0 scans). The geometry components that go with it live in `pipeline/architecture/components20.py`.

## B. Physical geometry: nothing changed. Please check these points.

- **Colliders.** Footprints, bases and heights are unchanged, so `models/architecture/BSC-050_collider.glb` and `BSC-018_collider.glb` stay valid. Two pieces of visual relief stand proud of the collider wall:
  - Anderson's two front bays: +0.45 m over a 5 m width, with ground-floor entrance arches;
  - Washburn's east-corner tower faces: +0.42 m.

  If walking into those faces shows a gap, extend the collider by those amounts. The geometry is in the GLBs.
- **Anderson's terrace** (the evidence for your stairs and terrace pass; I did not change any physical surface). Measured on the solved photo cameras and the refined DEM:
  - The front wall base is at y -9.9. The roundabout edge is at -13.1, so the ground falls 3.2 m over 20–25 m.
  - The twin stairs (OSM 162852665 and 162852674) run from about y -9.9 / -10.6 at the top to -13.1 at the foot. Their projected positions match both photographs.
  - In 1922 there was a sloped grass bank with two broad straight flights to the two bay entrances. Today there is a terraced central garden with hedges and steps, side stairs with a lamp at the north foot, and a retaining edge along the roundabout. The 2016 photograph shows all three.
  - Sections: `experiments/nextgen/eval20/sheets/F_anderson_section.png`.
- **Night lighting** (optional, if you want night mode). The owner's photograph shows a warm, even floodlight wash from the terrace, plus a white LED lamp at the north stair foot. The QA approximation is in `atlas_pilot/render.html` (`setup.night`) and `render20.py night_lights()`: 9 spots about 7 m in front of the facade, colour #ffbe5a. Nothing night-related is baked.

## C. Coordinates

- Anderson: campus asset position [43.458, -9.896, 46.773]. The facade frame starts at origin (55.76, 27.82) and runs in direction (-7.19, 40.87).
- Washburn tower plan in world (x, z): (223.2, 52.8), (227.7, 56.8), (222.7, 62.5), (218.2, 58.5), plus 0.42 m of relief. The cornice top is 22.0 m above the Washburn base y -18.668.
