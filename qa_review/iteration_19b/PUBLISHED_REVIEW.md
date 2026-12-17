# Güney Meydan in Production daylight · 19B with the 19A publication

[Open the matched gallery](published.html) · [Route and performance](PUBLISHED_QA.md) · [Screen measurements](published-stats.json) · [Original reference registration](../../experiments/nextgen/work/v19/refs/refs19.json)

## What holds up at walking height

The approach from the lawn toward the two stone façades is much easier to read. Two different ground surfaces meet at a recognizable path edge, and the sett ribbon leads toward the square. The new crowns give the route more depth. In the passage, buildings, railings, shaded paving and tables now read as parts of one place. Looking back uphill and turning toward the water still breaks that impression. The upper path bends sharply around the stairs, the terrace feels empty, and the shore and background hills lack the overlapping detail visible in the photographs. Keep daylight as the playable default. This remains a prototype.

## Comparing like views

All ten registered video frames have actual 1280 × 720 daylight and experimental indirect counterparts. The [camera ledger](shared/report.json) records requested and returned positions, rotations and vertical FOV. The app camera levels roll. Sun angle, season, exposure, lens distortion, transient vehicles and people differ. The viewer also pairs seven 2560 × 1440 Balanced shots with 18B and two stair inspections with the open-edge diagnostic. These comparisons include publication changes and different wind phases.

- **01–02, lawn and roundabout.** The first position is inside the crown at gm-001. The blocked frame is a failed composition match in both modes. It cannot measure lawn color. The roundabout now has a distinct hanging crown. The photo shows more sky through branches, the street has more context and the tree spacing reads differently. Check survey registration before changing any plant location.
- **03–05, path and setts.** The center strip helps. Edges are still too straight and regular, with few transition shadows, curb joints or dense hedges. The lawn has dry and green areas beyond the blade patches. The close view still has conspicuous tufts and pale tips. At the same QHD grass crop, mean display RGB changed from 62/86/27 to 90/107/37. At Quad 5 it changed from 64/88/34 to 78/102/38. The r04 lower right sample is 105/104/63 in the photo, 101/116/69 in daylight and 102/118/70 baked. Green remains strong relative to red.
- **06–07, square and approach.** Compare the broad shadow in the recording with the open plaza. The lower center of r06 reads 157/136/116 in the photo, 147/145/148 in daylight and 154/154/160 baked. More indirect light brightens already cool paving. The angular red bench at left needs a geometry and orientation review. A bounding box and end-on view alone do not establish a rotation error. The entrance lacks a convincing stepped transition.
- **08, passage.** The shaded right façade sample reads 97/89/90 in the photo, 62/67/82 in daylight and 62/64/71 baked. The bake reduces the blue cast but leaves the wall too dark. The railing-side opening is closed in the two detail views. Folded paving and a steep bank beside the treads remain. Thin poles need more convincing contact with the ground.
- **09–10, café.** The court now has see-through diamond infill and the gate stays open. The mesh can shimmer at glancing angles. The sky remains strong and clean against a pale flat horizon, with an abrupt loss of buildings and tree cover. Empty pavement and uniformly arranged furniture stand out in both seasons.

Values are means over fixed normalized rectangles in display space. They include edges, shadows and occlusions. They cannot establish physical albedo or justify a global grade.

## Canopy and lighting decisions

The front and backlit QHD views have deeper, greener crowns and stronger internal contrast than 18B. In the backlit rectangle the mean changed from 111/129/117 to 69/88/63, including the sky between leaves. Some branches still read as overlapping cards. The earlier [controlled tests](ab.json) on 18A with provisional color calibration changed the backlit crop by just 1.02 RGB codes without normals and 1.48 without transmission. Neither alone accounted for the old cast. These are diagnostic results on the earlier textures. The new publication supplies its own color, dilation and specular data. No second legacy color correction is applied.

Four-sample MSAA with a centered alpha coverage ramp, the publisher mips and matched wind deformation reduce hard cutout edges. No temporal history is blended into moving leaf cards. Fine leaf edges, thin wire and density changes at LOD boundaries remain visible in motion. Shadow passes use the same displaced positions. Coverage across every mip and every GPU has not been certified.

In the held 18A passage crop, narrowing PCF from 1.5 to 0.7 changed the mean absolute display value by 0.19, reducing glass environment intensity from 1.1 to 0.6 by 0.004 and baking a 128 px local cubemap with PMREM by 0.37. The cold probe setup took about 7.7 s. No runtime probe or global filter change was justified. Keep direct sun, suppressed-sun IBL and existing shadow filtering. Address contact issues in supports and authored occlusion. Global GTAO stays bypassed in Production.

## Prioritized follow-up

1. **Publisher and registration** — resolve the gm-001 camera obstruction against surveyed positions. Inspect the uphill landing, entrance and path side profiles. Re-export corrected visual paving with fresh LOD-specific bakes. Review any proposed physical support change separately.
2. **Renderer and publisher** — isolate long frames during travel. Reduce redundant high-detail draws and costly uploads while retaining the connected route and fallback. Check the same walk with and without capture.
3. **Publisher** — fill exposed skyline, missing low planting and curb transitions, review the r06 bench and add terrace contact detail. Preserve real openings and the view corridor.
4. **Renderer** — test leaf and fence coverage through motion and at grazing angles. Recheck indirect color on the shaded wall and the sunlit square together before considering baked mode as default.

