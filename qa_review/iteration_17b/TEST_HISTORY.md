# Test execution history

The raw JSON and logs distinguish initial failures from final acceptance. No core collision assertion was weakened.

- Initial campus test: its exact source pill assertion expected `CAMPUS DATA CONNECTED`, but the new default correctly displayed `PRODUCTION LOADING · WALKING ACTIVE`. The original pipeline test now explicitly selects Architectural. Production-default loading is independently tested.
- Initial corrupted-asset test: its inspection assumed every streamed record already had a root. Adding an optional-root guard let it verify that the corrupted GLB was rejected and the original building and collider remained.
- Initial smoke attempt after a live dataset replacement left the player at the spawn, rather than demonstrating a collision failure. An unchanged rerun passed. The harness now brings the page to the foreground before keyboard exploration. The final full smoke/streaming run is reported separately.
- A recorded route initially missed a tight intermediate waypoint by about 3 cm after input/encoder latency. The final controller uses 0.85 m intermediate tolerance and a 12-second steering recovery, retains a tighter final target gate, and never teleports between waypoints. Both directions and the court excursion must pass.
- A real rendering defect produced duplicate wood shader declarations across two environment owners. Ownership is now separate.
- A real LOD defect left assets invisible when they completed during a disabled mode. The parent group now controls mode visibility and loaded children stay eligible. Final screenshot checks require every registered production building to be loaded and visible.
- High warm FPS initially concealed repeated material-rebuild stalls during walking. Stable clipping uniforms and resident masks removed the repeated >500 ms events in the unrecorded D16 route. Full frame-time tails remain in the final data.
- The cyan opening was investigated first as paving backing, then correctly identified as terrain missing beneath a supplied paving-polygon hole. The temporary backing was removed. Restored visual copies of removed source terrain triangles fix the view while preserving the collision index cut; a dedicated regression covers missing source normals too.

Earlier attempts remain under `attempts/`, `checks-before-final.json` and the initial logs. Use the final `publication17/checks.json`, matched screenshots, recorded traversal and performance JSON for acceptance.

- Recording review identified floating legacy conifer tips above replacement tree bounds. Known legacy plant visuals now use full-column replacement masks; furniture keeps bounded masks. Registered conifer appearances use the supplied cypress asset at existing positions, as an appearance proxy rather than an exact species identification. Final screenshots, walking, geometry parity, loading, performance and browser regression were repeated after this fix.
