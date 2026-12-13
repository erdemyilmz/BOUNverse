# Geometry requests for Claude — iteration 07

No Claude-owned files were edited by the frontend integration. The frontend now
accepts polygon areas, court materials/markings, stairs/landings, ramps, retaining
walls, fences/railings and a playable boundary. See `PEDESTRIAN_INFRASTRUCTURE.md`.

Please export the following only when verified; do not turn DEM uncertainty into
surveyed geometry:

1. **Footway osm-way-746783188**, east of the basketball court: its current profile
   drops approximately 12 m over 11 m. Supply actual stair flights, landing extents,
   endpoint heights and connectivity, or mark the route inaccessible. A new support
   ramp has deliberately not been invented here.
2. **Café terrace**: supply its exact accessible polygon, level(s), holes, entry
   connections and retaining edge. The mapped approach paths are supported, but the
   photographic terrace's full extent is not verified by the current data.
3. **Five mapped wall lines**: supply base and top elevations (or measured height),
   thickness and all openings. Current height is null. Four inferred level-change
   bands may be walls or steep banks; resolve their identity before export.
4. **Railings/fences observed in video**: supply aligned local-coordinate lines,
   heights, gate/opening intervals and which edge they protect. Existence alone
   does not locate a collider safely.
5. **Stair landings/Anderson entrances**: supply flight boundaries, level landings,
   entrance threshold heights and clear widths. Current legacy GLBs and DEM-based
   profiles are estimates; the frontend uses reversible smooth collision proxies.
6. **Two northern pitches**: resolve their level elevations; current DEM varies
   approximately 9 m and the areas remain disabled. The known basketball court
   `osm-way-162852693` uses the supplied estimated level -17.22 m.
7. **Passage photographic ground**: for wider pedestrian coverage beyond the
   conservative 1.8 m recorded camera route, provide verified accessible polygons
   or ground samples classified as walking surfaces, with excluded vegetation,
   walls, drops, roofs and inaccessible courtyards. Preserve the accepted Atlas
   registration and original SPZ/GLB assets.

On new terrain exports regenerate the rendering-owned adapter from the current
read-only source data and rerun continuous bidirectional routes. A terrain SHA
mismatch disables stale supports rather than applying old heights to a new export.
This file is a shared contract handoff; it is not a claim that these measurements
or a direct conversation with Claude have already occurred.
