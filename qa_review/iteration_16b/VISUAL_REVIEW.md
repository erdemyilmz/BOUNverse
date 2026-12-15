# Step 16B visual review

Review target: a coherent conventional mesh environment across unrestricted camera headings. A visible Gaussian, successful build or high FPS does not count as photorealism. This review uses actual QHD game screenshots and the walking recording, not reconstruction-viewer renders.

## Observed improvements

- Güney Meydan has real curved grass blades, branching textured tree models and three-dimensional foliage at hedges and registered shrubs. Ground detail is geometric rather than a colour-noise filter. Paths and painted sports surfaces exclude grass.
- The world stays present during rotations and lateral walking. There is no heading-triggered whole-scene swap in NextGen. Existing architectural geometry supplies roofs, frames, openings and trim.
- Hamlin and Washburn masonry use separately prepared experimental materials. Low-confidence or dark/blue photographic projections fall back to physically lit stone, rather than treating filmed shadows or sky as stone reflectance. Close-ups preserve actual window geometry; unreliable photo detail is deliberately limited.
- Paving uses consistent stochastic material sampling; furniture has real wood maps, and tree bases receive localized soil and leaf detail. Court paint remains intact.
- Distant DEM land and approximate urban context replace the formerly empty distant horizon. These are visual context, not newly reconstructed or walkable districts.
- Review of the first walking recording exposed a large black band behind the court. A rendering-only sea plane at the published sea-level datum and lower sky hemisphere remove the large exposed band. The original diagnostic and pre-correction captures are retained under `background-diagnostic/` and `attempts/before-sky-completion/`; the main comparison and recording are regenerated after the correction.

## Remaining problems, ordered by visual impact

| Severity | Category | Finding / evidence |
|---|---|---|
| High | Asset completeness | Large plain white background buildings and simplified ancillary structures break realism, especially reverse views and the café approach. These are existing source limitations; geographic assets were not overwritten. |
| High | Architectural material | Many windows remain dark opaque planes; stone and trim are repetitive and some source stonework has soft, smeared contrast. The scene does not meet a contemporary photorealistic game target. |
| Medium | Vegetation | Hedges retain a visibly planar core underneath leaf canopies. Leaf clusters can look like dense curtains; grass reads as repeated scattered clumps rather than a fully continuous maintained lawn. Some large authored weeping-tree canopies still have domed/curtain-like silhouettes. Distant/near tree silhouette changes remain discernible. |
| Medium | Terrain / infrastructure source | Existing path/terrain edges and step-to-paving seams remain visible in close views. Photographic material changes cannot correct source topology; physical traversal is separately tested. |
| Medium | Background approximation | Distant land is faceted at the 60 m grid scale and urban buildings are proxy boxes. A thin dark shoreline contrast seam remains in the east-facing court close-up. The source supports a geographic horizon, not detailed Bosphorus architectural reconstruction. |
| Medium | Lighting | The current HDR, real-time sun, AO and calibrated fill improve readability but provide no true static indirect-illumination bake. Courtyard bounce, window reveals and vegetation contact still look simpler than the target. Bright stair-edge patches remain conspicuous in the return-walk views. |
| Low | Detail / consistency | Ground dirt and weathering are localized; facade weathering, furniture variety, shrub diversity and ground transitions need better authored assets. No claim that every lawn or facade is photographically observed. |

The result is more detailed and stable in every direction, but remains an experimental rendered campus. It must not be labelled a fully photographic world or a final material publication. Unsupported photographic material is preferable to show as clean mesh fallback, not as ghost windows or reconstructed sky.

## Evidence and review method

[Interactive comparison](comparison.html) contains 36 matched before/after camera views: quad, approach, passage and café terrace at 45-degree increments, including return to the starting heading. Six additional Architectural/NextGen pairs cover court, distant scenery, stone close-up, sunlit passage, grass close-up and café. The two baselines are labelled separately.

[Continuous walking recording](walking-recorded/continuous-two-way-walk.webm) covers the actual application, both route directions, lawn and court visits, lateral wall approach and repeated rotations. The recording is 2560 × 1440 VP9 at 25 video frames/s; this encoding cadence is not renderer FPS. Contact sheets in `video-review/` are sampled approximately every five seconds for navigation, not a substitute for full-resolution images or continuous playback. Initial loading/setup and screenshot pauses remain visible rather than edited out.

See [QA report](QA_REPORT.md) for collision parity, staircase tests and measured performance; see [pipeline and lighting findings](PIPELINE_AND_LIGHTING.md) for the lightmap investigation and asset handoff.
