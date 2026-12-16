# Step 17B rendering-owned source notes

The production GLBs are read from `campus/production/`; see that publication's unchanged LICENSES.md and manifest for all original 25 library sources, authors and CC0 asset licenses. Building geometry/photographic data are project-supplied; do not relabel the entire building collection CC0.

Optional Ultra 4K sky: https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky — CC0-1.0, https://polyhaven.com/license . Exact source URL, official MD5 and local SHA-256 are in `qa_review/iteration_17b/sky-ledger.json`. The original HDR file is unchanged. Balanced does not request this 20.7 MB resource.

Opposite-shore map data: © OpenStreetMap contributors, ODbL-1.0, https://www.openstreetmap.org/copyright . One free Overpass extract supplied footprint outlines and park/wood polygons. Original data are available alongside the derivative as `opposite-shore-source.osm.json`; the query, retrieval date, license and SHA-256 are in `scenery-source.json`. Derived OSM data remain available under ODbL. Building heights/roof shapes/colours and individual canopy positions are generally inferred. This is geographically grounded visual scenery, not an accurate digital twin or navigable geometry. No paid API was used.

Existing Copernicus DSM terrain, ambientCG maintained-lawn maps, Poly Haven soil/wood/foliage and MIT EZ-Tree distant canopy atlases retain the attribution recorded in the parent environment ATTRIBUTION.md. No source geographical file is overwritten by these visual layers.

The later 17A publication adds five tree appearance variants (30 registered library assets total), seven production buildings and genuine RGBE indirect maps. Source observations, inferred geometry/interiors and any photographic credits retain the publisher licensing in campus/production/LICENSES.md and experiments/nextgen/REPORT17.md; they are not relabelled CC0. No publisher file is overwritten by the renderer.

Step 18B consumes the publisher's versioned 18A tree/grass/decal assets and compressed derivatives in campus/production. Their sources and CC0 licenses remain in campus/production/LICENSES.md and licenses18.json. No source asset was modified. Renderer-owned curved far grass is generated locally.

The renderer-owned basis/ copies come from the installed Three.js 0.182 examples/jsm/libs/basis distribution: https://github.com/mrdoob/three.js/tree/r182/examples/jsm/libs/basis . Three.js integration is MIT; Basis Universal transcoder is Apache-2.0: https://github.com/BinomialLLC/basis_universal/blob/master/LICENSE . The accompanying upstream README is preserved.
