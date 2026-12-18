# BOUNverse web distribution: redistribution rights audit (Step 22D)

This covers every file the app downloads in production mode (measured on a cold load plus 8 campus viewpoints) and the Bosphorus package.

This is an engineering audit, not legal advice. Items marked **hold** must not be hosted publicly until the owner decides.

## Classes

| Class | Meaning | Public web |
|---|---|---|
| **open** | CC0 scans (Poly Haven, ambientCG), procedural geometry, our own GIS-based models | yes; credits kept in `LICENSES.md` as courtesy |
| **open:attribution** | OpenStreetMap (ODbL), Overture Maps (ODbL; Microsoft ML footprints inside it), Copernicus GLO-30 DEM, GEDTM30 (CC BY 4.0) | yes, **with the notices below** |
| **derived:own-bake** | lightmaps baked by us from the models and the CC0 sky | yes (inherits the model's class) |
| **hold:video-derived** | pixels, colours or geometry taken from the four YouTube walk-through videos (TMsyf4WBJ9Q, HWS0S5J4CrM, kmAyQmmXuNQ, VVJPXdi_8Rc) | **no**, unless the video owners give permission, or the assets are rebuilt without video pixels |
| **hold:service** | outputs of the Atlas reconstruction service | **no**, until its terms for redistribution are checked (they are also video-derived) |

## Findings

1. **Three production buildings carry video-derived textures and colours.**
   - Hamlin Hall (`arch-BSC-021`): the `ham_stone_photo` / `ham_trim_photo` / `hw_fascia_photo` materials, the 17A photo-projected walls and the de-lit vertex albedo.
   - Washburn Hall (`arch-BSC-018`): vertex albedo observed from the video.
   - Albert Long Hall (`arch-BSC-057`): `alh_stone_photo` / `alh_trim_photo`.

   The 16A `LICENSES.md` line "the project's own video frames" is inaccurate. The footage is third-party YouTube uploads that the owner placed locally; it is not project-owned.
2. **Video- or service-derived reconstructions** (all held):
   - `campus/models/reconstructions/seg_TMsyf4WBJ9Q_385-500s.glb`, which is loaded today;
   - all `.spz` splats;
   - `campus/atlas_pilot`, `local_pilot`, `local_multiview` and `nextgen`;
   - Codex's `reconstruction-assets/*` (including `surfaces/colour-atlas.png`, loaded today).

   The splats and pilots are not loaded in production mode. Keep them out of the public build.
3. **Reference photographs** (Wikimedia Commons CC BY-SA, university GIS POI photos, the owner's own photos) were only looked at. They are not in any served file, and stay in `data/references`. Nothing to do.
4. **Raw footage and training data** (`data/videos`, COLMAP / OpenMVS / splat training work folders) are outside `frontend/public`. They are already excluded.

   But `frontend/dist` (2.6 GB) is a `vite build` that copies all of `frontend/public`, so today a public deployment of `dist` **would publish the held reconstructions**. The web build must serve the web package instead of `public/campus`, `public/reconstruction-assets` and the pilots.
5. **Map data is share-alike.** We publish the data files themselves (building and tree instance tables, coastline GeoJSON, water and terrain meshes), not just pictures of them. Under ODbL, derivative databases must be offered under ODbL with attribution.
   - Ship `distant/v22` with a `LICENSE-ODbL.txt` stating that the derived database files are licensed under ODbL 1.0.
   - Attribution: "© OpenStreetMap contributors"; "Building data © OpenStreetMap contributors, Microsoft (via Overture Maps Foundation)".
   - Also: "Contains modified Copernicus DEM data (DLR / Airbus, provided under COPERNICUS by the EU and ESA)".
   - The terrain heightfield uses GEDTM30 (OpenLandMap, CC BY 4.0), credited in `campus/ATTRIBUTION.txt`.
6. **Codex-owned `environment/*`:** `sources.json` lists Poly Haven CC0 materials with file hashes. These are open. Codex should confirm the provenance of `environment/strait22`, `vegetation`, `nextgen` and `lawn19` in the same way.

## What the web package does now

- `packages.json` gives every file a `rights` field.
- The default web profile still contains the three held buildings and the held reconstruction mesh, so that it runs identically to the local build for measurement.
- **Before any public hosting**, one of these is needed:
  - **A.** written permission from the video owners; or
  - **B.** public-safe versions of Hamlin, Washburn and Albert Long that use the CC0 masonry library (as Anderson Hall already does) and the calibrated median colours, plus dropping the reconstruction mesh (production buildings already replace it).

  Option B is recommended.
