# Audio and material sources

All audio samples distributed under `frontend/public/environment/audio` use [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). They are environmental approximations. None purports to be recorded on this campus. No music, speech track, external audio service or microphone is used.

| Output | Author and source | Use |
|---|---|---|
| wind.ogg | klangfabrik, [windinleaves.wav](https://freesound.org/people/klangfabrik/sounds/159606/) | Filtered normalized excerpt from the high-quality preview. Crossfaded random windows follow wind strength and gusts. |
| birds.ogg | Thimras, [Park ambiences](https://opengameart.org/content/park-ambiences) | Selected high frequencies of the birds field recording from Adelaide. Short, infrequent excerpts. The first test used the same pack's wind file. Distant speech was audible, so the final wind bed comes from klangfabrik. |
| city.ogg | Félix Blume, [Botanical Park, Cayenne](https://freesound.org/people/felix.blume/sounds/868991/) | Low-passed traffic ambience from a park surrounded by roads. |
| grass.ogg | GiocoSound, [Footstep Grass 3](https://freesound.org/people/GiocoSound/sounds/421129/) | Grass contact on top of the softer left/right footfalls. |
| Fantozzi-Stone and Fantozzi-Sand | Fantozzi via qubodup, [Fantozzi’s Footsteps](https://opengameart.org/content/fantozzis-footsteps-grasssand-stone) | Twelve original Ogg clips. Stone, concrete and steps share hard-surface recordings with different playback rates. The sand clips provide soft movement variation on grass. |
| cafe1–3.ogg | Vehicle / Jan Schupke, [Fantasy Accessory SFX Library](https://opengameart.org/content/fantasy-accessory-sfx-library) | Three wood-bowl and metal-spoon samples, filtered by distance and panned around the evidenced table row. |

The renderer's lawn directory contains derivatives of the Step 19A working package under `experiments/nextgen/work/v19/lawn`. The original lawn.json is retained as the CC0 layer ledger. Base, dry, lush and thin use ambientCG Grass005, Grass003, Grass001 and Ground037. Soil uses Poly Haven park_dirt. See source URLs and license fields in that ledger. The two control PNGs are packed as raw 512 × 512 RGBA slices in controls.gz. All other source textures, buildings and geography retain their own licenses. The registered video frames are linked locally for QA only.

See `qa_review/iteration_19b/final-provenance.json` for SHA-256 hashes, `pack.py` for the conversion parameters and `calibration.json` for the leaf source hashes and linear means. The calibration table stores numerical factors only. No tree geometry, alpha atlas or source file was replaced.
