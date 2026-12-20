# Step 23A: geographic accuracy and evidence report

How the v23 Bosphorus and Istanbul environment was checked against real photographs, what was corrected, and what each
value rests on. Every value is labelled with one of three evidence levels:

- **Observed:** measured or drawn in an open dataset or official source.
- **Estimated:** derived from measured data with a known error.
- **Inferred:** a typology, a planning rule or a judgement from photographs.

## 1. References

| Reference | Licence | Viewpoint | How it was used |
|---|---|---|---|
| Panoramio 2005 (22A) | CC BY-SA 3.0 | South Campus slope, GPS 41.083395 N 29.055276 E | Matched camera `ref_pano05` (GPS position, heading solved from the Vaniköy pylon) |
| J. Lubbock 2015, no. 876 (22A) | CC BY-SA 3.0 | Bebek road above campus | Matched camera `ref_b876` (approximate viewpoint) |
| J. Lubbock 2015, no. 877 (22A) | CC BY-SA 3.0 | Same, telephoto | Matched camera `ref_b877` (5,600 px focal length solved from the FSM tower) |
| 2007 Bosporus Rumelihisarı (Commons) | CC BY-SA 3.0 | Water level under FSM, looking south | Qualitative reference only (see §4) |
| Arnavutköy quarter (Commons) | CC BY-SA 3.0 | From the water | Waterfront typology: building height, colours, quay |
| Bosphorus, FSM Bridge 001 (Commons) | CC BY-SA 3.0 | From the water | Bridge hangers, cargo-ship proportions |
| Istanbul Bosphorus IMG 7789 (Commons) | CC BY-SA 4.0 | Under FSM | Deck soffit and hanger spacing; hillside housing in trees |
| Istanbul Bosphorus IMG 7826 (Commons) | CC BY-SA 4.0 | Off Bebek, towards Kandilli and the Vaniköy pylon | Asian-shore typology. Its GPS tag does not fit the scene (scale is off by about 3×), so it is used for comparison by eye only |

All references are kept in `data/references/bosphorus22/` and `data/references/bosphorus23/`, with authors and licences
listed in `bosphorus23.json`. They are used only for comparison: no pixel from any photograph is part of a v23 asset.

## 2. What the photographs showed, and what v23 changed

| Finding (22A vs photographs) | Evidence | v23 change |
|---|---|---|
| The far shores read as grey and white boxes. The photos show cream, white and pastel walls with red-tiled hip roofs, and windows on every building | Photos 876/877, Arnavutköy, Kandilli | Five facade families (yalı, traditional, older apartment, modern apartment, civic) with window textures, a ground floor, and pitched tile roofs (§3) |
| Hillside buildings near the water were too tall | Bosphorus Law 2960 (1983): foreshore and back-view zones limit height (inferred zone width of 700 m) | Inferred heights inside 700 m of the water are 2–4 storeys. Of these buildings, 85 % of older apartments and 50 % of modern ones get pitched roofs |
| Houses on steep slopes floated or showed walls with no support | Photos: stone terrace and retaining walls under hillside houses | Walls below the uphill ground line are drawn as stone plinths |
| Woods read as identical dark balls on bright grass | Photos: closed canopy of mixed greens, with dark stone pines and cypresses | 60 km² of continuous canopy. Existing crowns reshaped into broadleaf 78 %, stone pine 9 %, cypress 8 % and pine 5 % (inferred mix) |
| Gardens between shore houses were bare | Photos of Kandilli, Arnavutköy and Rumelihisarı: houses half hidden in trees | Garden canopy across residential land within 700 m of the water (inferred) |
| Water too pale | All photos: dark blue-green water | Water `#14303d` with roughness 0.22, applied to both seas (environment23.json `water.look23`) |
| Bridges were simple boxes | KGM data and photos | Structural towers, box deck, parabolic main cables, hangers, lamp posts (§5) |
| No shore edge, no piers, no ships | Photos: continuous stone quay, ferry piers, constant traffic | Sea wall and quay, piers, ferry-pier pavilions, and the 23A maritime set |
| Hanger lines read as a white fence | Photo IMG 7789 | Hanger lines in a dark, semi-transparent material |

The before and after sheets show these changes at 8 campus viewpoints, together with the three matched photographs:
`S_matched_photos.jpg`, `S_day_before_after*.jpg`, `S_sunset_before_after.jpg`, `S_night_before_after.jpg` and `S_tod.jpg`
in `experiments/nextgen/eval23/sheets/`.

## 3. Buildings: 69,751 real footprints

**Footprints:** Overture Maps and OSM (ODbL). Observed. They are the same as in 22A, with mosques taken from the landmark set.

**Heights:**

| Source | Buildings | Evidence |
|---|---|---|
| OSM height tag or `building:levels` | 1,492 | Observed |
| Copernicus DSM minus DTM ≥ 4 m | 292 | Estimated (±5 m) |
| Footprint-area typology, with the Bosphorus zoning rule | 67,967 | Inferred |

**Families:**

| Family | Count | Rule | Evidence |
|---|---|---|---|
| Yalı | 511 | Within 45 m of the water, at most 15 m high and 60–1,500 m², or named yalı or köşk in OSM | Inferred, or observed where named |
| Traditional house | 42,885 | Under 10 m and under 250 m² | Inferred |
| Older apartment | 13,915 | 10–19 m (60 % of them) | Inferred |
| Modern apartment | 9,265 | 19 m or more, or 40 % of 10–19 m | Inferred |
| Civic | 1,060 | OSM school, university, hospital or public building tag | Observed class |
| Shed or industrial | 2,115 | OSM tag | Observed class |

Colours are inferred from the reference photographs: white, cream, ochre, pastel pink and green, and oxblood for yalıs.
Roof tiles are inferred terracotta in five shades. Window and storey rhythm follow typical Istanbul bays of 2.6–4.0 m and
storeys of 3.1 m (3.6 m for civic buildings). These are inferred, not measured.

## 4. Matched-photo validation

| View | Result |
|---|---|
| `ref_pano05` (GPS photo) | The Vaniköy pylon, the Kandilli headland and the FSM bridge sit where the photo has them (22A registration, unchanged). v23 adds the low red-roofed shore houses, the wooded ridge and the bridge structure the photo shows |
| `ref_b877` (telephoto) | The FSM towers, deck height and far-shore skyline line up. v23 corrects the building colours and roofs, and the far headland is now wooded as in the photo |
| `ref_b876` | Viewpoint approximate. The shoreline silhouettes on both sides agree |

**Documented, not fixed:**

- **Rumelihisarı:** from the water under FSM, the photo shows the fortress on a wooded hill. The model shows more
  buildings on that slope than the photo does. These are real footprints of houses that are mostly hidden by trees.
  This area lies inside the campus near field, where the canopy surface is turned off (it reads as a slab closer than
  about 150 m). Only the individual crowns cover it there, and they are too sparse. The camera pose for this photo
  could not be solved reliably from its GPS tag, so it is not a matched view.
- **Kandilli photo:** the GPS tag puts the photographer about 3× too far from the shore for the scale of the scene.
  It is used for comparison by eye only.

## 5. Bridges

| | 15 July Martyrs | Fatih Sultan Mehmet | Yavuz Sultan Selim |
|---|---|---|---|
| Plan and axis | OSM outline (observed) | OSM outline (observed) | OSM outline (observed) |
| Main span | 1,074 m (observed) | 1,090 m (observed) | 1,408 m (observed) |
| Tower top above the sea | 165 m (observed) | 169 m (estimated: 105 m above the road plus the road height) | 322 m (observed; KGM gives 330) |
| Deck width | 33.4 m (observed) | **39.4 m (observed; 22A used 44.4 m from the OSM outline, now corrected)** | 58.5 m (observed) |
| Hangers | Inclined zig-zag every 18 m (observed type, inferred spacing) | Vertical double hangers every 24 m (observed type) | Hybrid stays and hangers (observed type) |
| Towers | Portal with 3 cross beams (inferred) | Portal with 3 cross beams (inferred) | A-towers (observed type) |

Night-lighting metadata (cable LED lines, tower floodlights, aviation lights, road lamps) is placed from the geometry.
Colours and light programmes are not modelled.

## 6. Shoreline

| Element | Count | Evidence |
|---|---|---|
| Sea wall and 5 m quay | 85 km within 7 km of campus | Coastline observed (OSM); wall height of 1.6 m above the sea inferred |
| Piers | 40 | Outlines observed (OSM); deck height of 1.2 m inferred |
| Ferry-pier pavilions | 14 | Position observed (OSM `ferry_terminal`); form inferred |
| Breakwater | 1 | Observed line; section inferred |

The 23A ferry piers for the maritime routes are 12 OSM ferry terminals (observed) plus Kuruçeşme and Rumelihisarı (estimated).

## 7. Forest

The canopy mask combines these sources:

- OSM wood and forest (observed class);
- OSM park, cemetery and scrub at lower density (observed class);
- shore-zone gardens and unclassified campus slopes (inferred).

Boundaries are broken up with multi-octave noise, and patches smaller than 400 m² are removed. Buildings (with a 2 m
margin), major roads and the sea are cut out.

Canopy height is inferred at 13 m × (0.75–1.3). The Copernicus 30 m DSM minus DTM reads under 2 m almost everywhere,
so it could not be used. The canopy surface sits at 0.62 × tree height as a darker understory fill, with the individual
crowns rising above it.

## 8. Campus materials (texture-scale audit)

Every textured material of the 14 production buildings was measured: metres per texture repeat and texels per metre.
`campus_texture_scale.jpg` shows each one at true scale on a 1 m grid. Two corrections came out of it, and both
buildings use only CC0 material:

| Building | Problem | Correction |
|---|---|---|
| Theodorus Hall | Rubble scan read as 0.08–0.10 m courses. The POI photo shows coursed buff ashlar | CC0 ashlar scan at 0.40 m courses, toned to the 21A buff |
| Anderson Hall | Clay tile rows were 0.12 m | Rows enlarged to about 0.33 m (typical Marseille tile; inferred) |

Glass, frames, weathering and the other roofs measured within a normal range and were left alone. Hamlin, Washburn and
Albert Long were not touched (22D rights hold).
