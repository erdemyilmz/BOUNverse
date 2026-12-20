# Step 24A: geographic evidence

Step 24A changes how the environment looks, not where things are.

- **Unchanged:** terrain heights, shoreline, sea level (y = −101.118), building footprints, building heights,
  campus geometry and colliders.
- **Unchanged evidence labels:** the labels on those measurements are the same as in GEOGRAPHIC_EVIDENCE_23A.
- **New in Step 24A:** visual content (species, crown shapes, materials, architectural detail, prop models). Most of
  it is inferred.

The tables say which inputs are observed, estimated or inferred. No AI-generated geometry was used, and none
stands in for a measurement.

Labels used:
- **observed:** taken directly from a measured or mapped source;
- **estimated:** derived from measured data with a model;
- **inferred:** chosen to be typical and plausible, not measured at that place.

## 1. Vegetation

| Item | Label | Basis |
|---|---|---|
| Where woodland exists (zone A) | observed class plus estimated canopy | OSM landuse/natural (wood, scrub, park, cemetery) and the 23A canopy mask (Copernicus GLO-30 DSM minus DTM, as 23A) |
| Individual tree positions (zone A) | inferred | Jittered 7.5 m stocking inside the observed woodland; no tree is individually surveyed |
| Tree positions (zone B, 1.6–5 km) | as 22A | 22A crown placements |
| Exclusions: sea, roads, buildings + 4.5 m, campus keep-out | observed | OSM coastline (sea); 23A coast-road centrelines with class widths (roads, widths inferred); Overture/OSM footprints (buildings); app campus extent (keep-out) |
| Species mix | inferred | Regional Bosphorus grove flora; stone pine and cypress identified in the 2005/2015 photographs and campus video frames; the share per stand is not measured |
| Species by slope, ridge or valley | inferred | Rules on the Copernicus/campus DEM; the terrain is observed, the preference is ecological, not surveyed |
| Tree heights (zone A) | inferred, with an estimated cap | Library heights × stand factor; the view-corridor cap is derived from the playable-area elevation (observed DEM) so that the photographed views stay open |
| Tree heights (zone B) | estimated or inferred | 22A labels (DSM where available) |
| Campus trees | unchanged | The app's `campus.json`; the optional species map labels each type's evidence (`observed` species for 21A-identified pines and planes, else `inferred`) |
| Crown and branch form | inferred | Procedural growth inside typical species envelopes |

## 2. Terrain materials

| Item | Label | Basis |
|---|---|---|
| Heights, slopes, shoreline | observed (unchanged) | 22A chunks and campus heightfield |
| Forest-floor extent | observed class plus inferred edge | Canopy mask / OSM wood; the boundary is softened with 12–40 m noise |
| Rock | estimated | Slope over 32° from the DEM, plus OSM natural=bare_rock |
| Exposed soil | inferred | Steep open slopes, road verges outside built-up land, stand edges, OSM beach |
| Grass | inferred | The remaining natural land |
| Urban land, roofs, streets | unchanged | 22A land-cover albedo (weights sum to 0 there) |
| Inside the playable campus | unchanged | Control weights are 0 except forest floor under `campus.json` trees |

## 3. Near-band buildings

| Item | Label | Basis |
|---|---|---|
| Footprints | observed | Overture / OSM, the 23A records reproduced exactly (69,751 records, the same order and seed) |
| Heights and storeys | 23A labels | Observed (OSM height or levels), estimated (Overture or DSM) or inferred (family default) |
| Family (yalı, traditional, apartment old/modern, civic) | 23A labels | Mostly inferred from position, size and tags |
| Facade colour | 23A | Inferred palette per family |
| Window and bay rhythm, shutters, reveals | inferred | Typical Bosphorus street proportions; the same layout as 23A |
| Balconies, cumba bays, chimneys, eaves, parapets | inferred | Typical forms; placed only on the bays the facade texture already shows as balcony doors |
| Hip tile roofs | inferred | 23A roof choice (hip vs flat), with real 2.5 m tile scale |
| Stone plinths and retaining walls | estimated | Built where the footprint's ground drops more than 2.5 m across the building (observed DEM); the height comes from that drop. Known issue: too tall on the steepest lots |

No building was moved, resized or added, and none was removed. Each v24 chunk contains exactly the buildings of
the 23A chunk it replaces (11,605 = 11,605).

## 4. Campus props

| Prop | Position | Dimensions | Basis |
|---|---|---|---|
| Post bins (7) | observed / estimated (21A placements) | estimated | Campus video TMsyf4WBJ9Q 385–440 s: green perforated bin on a post; size typical of the product |
| 1100 l dumpsters (2) | observed (21A) | standard | EN 840-3 container dimensions; green HDPE and castors seen at 476–482 s |
| Basketball units (2) | hoop-1 observed, hoop-3 inferred (21A court geometry) | standard | FIBA board, target box and rim height (3.05 m); green padded post from the court frames (r09/r10) |
| Benches, picnic tables, cafe sets | observed / estimated (21A) | estimated | Video frames 414–482 s; cafe chair angles use the 21A seeds |
| Globe lamps, bollard lights, banner lamp | observed / estimated (21A) | estimated | Video frames; typical catalogue sizes |
| Flagpole | estimated (21A) | estimated | Frames HWS0S5J4CrM 600 s and 762 s; flag in official proportions (simplified star and crescent) |
| Stair railing | observed line (`campus.json` structure) | estimated offsets | Green steel railing, frames 460–470 s |

Collider boxes are the 21A boxes, unchanged.

## 5. Matched-photo checks

The solved photo cameras from 23A (`work/v23/photo_solve23.json`) were reused unchanged:
- ref_b876, ref_b877 and ref23_kandilli are Commons photographs;
- ref_pano05 is the 2005 Panoramio view.

Step 23 and Step 24 were rendered from identical cameras. The horizon, Bosphorus outline, bridges and the
Kandilli/Rumeli skyline register as in 23A; Step 24A did not alter them. The differences visible in `S_A` are only
vegetation, materials and building detail. The remaining mismatches are listed in ENVIRONMENT_HANDOFF_24A
section 4:
- the near-crown occlusion at ref_b877;
- the season of the photographs.
