# Renderer maritime registration · Step 23B

The registry pins Claude's actual Step 23A publication under `/campus/production/maritime/v23/manifest.json`. Source GLBs and routes remain publisher-owned and are not copied or modified. See `MARITIME_HANDOFF_23A.md` and the source manifest rights. Vessels are publisher-authored CC0; routes infer ambient patterns from OSM-derived water/pier data (ODbL attribution), not live AIS or official sailing instructions.

The loader uses +X bow, Y up, origin on waterline, metres. A child rotation of -pi/2 maps that frame onto the simulation wrapper's +Z forward convention. Sea Y is checked against the existing campus datum. It loads only selected vessel classes and requested LODs, verifies every fetched byte count/SHA-256, and retains no physical colliders.

Source polylines are restricted to their longest safe section on the currently installed water mesh with beam clearance; smoothing is rechecked and a source-segment interpolation is attempted before rejecting a route. No arbitrary land shortcut is created. The original 23A routes are unchanged. Revalidate against future water publications.

Temporary self-authored hulls remain a development-only fallback when registry.publication is null; the current pinned registration does not use them. No public release inputs or deployment were changed.
