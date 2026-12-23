# Step 25A / renderer interface prepared in Step 24.5

The renderer exposes `CharacterVisualBridge` and `CharacterVisualAdapter` in frontend/src/character-bridge.ts. The bridge is empty until a verified asset adapter is attached. No temporary avatar or third-person camera has been enabled. First-person gameplay is unchanged.

The adapter supplies an owned Three Object3D instance, update(dt, pose), and dispose(). Pose feet/velocity are immutable copied campus-space metres, +X east/+Y up/+Z south; heading is the existing controller yaw. The host translates to the capsule feet and rotates about Y. Do not apply campus placement or controller yaw again to the model root. Pose includes grounded/flying. Delta is bounded to 0.1 s for animation; animation must never drive Rapier/root motion.

Claude owns source meshes, textures, rigs, animations and publications. Please publish immutable URLs, SHA-256/byte sizes, units/axes, foot/root origin, nominal standing height, rig/skeleton/clip names and durations, licences, LOD and texture variants. Identify in-place locomotion clips, optional root-motion tracks to disable, and mesh/skin material requirements. No asset publication path is assumed or repinned by this interface. Exact final 25A handoff remains required before integration.

Only a future explicitly integrated camera controller should call setFirstPerson(false); that method controls avatar visibility, not camera placement or player movement. The private developer attachCharacterVisual hook mounts an adapter but leaves first-person avatar visibility off. Disposing/replacing the adapter calls its resource owner once. Shared publisher/cache resources must be reference-counted by the adapter; the bridge does not dispose shared geometry or textures indiscriminately.

Physics, stairs, boundaries and interaction remain owned by the existing fixed-step Rapier controller. Visual-only representations and character animation observe that world. Future third-person collision-aware camera and avatar tests are additional work, not claimed complete here.

## Preliminary 25A publication inspected (22 December)

CHARACTER_HANDOFF_25A.md and characters/v25/manifest.json now specify schema bounverse.character.v25, status preliminary, +Y up / +Z forward, a feet-centred origin and 1.78 m barefoot height. The final file is pending; the stand-in is not activated. Set adapter.forwardAxis='+Z': the host adds pi to the controller camera yaw so the character faces the movement convention (-Z at yaw zero). Do not add that correction again to the asset root. Quantized SkinnedMesh transforms stay intact; use SkeletonUtils.clone for separately owned instances. Read final clip durations/speeds from the eventual immutable manifest; current values may change. Existing capsule dimensions remain unchanged.

Final review, 23 December: the publisher manifest now says status=final. This task deliberately leaves both final model and stand-in unloaded; the interface is prepared, while actual character/animation/third-person integration remains a subsequent stage. Read and verify that final publication afresh before loading it.
