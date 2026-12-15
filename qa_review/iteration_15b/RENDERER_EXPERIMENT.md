# Isolated browser renderer evaluation

The production application remains Three.js WebGL2 + Spark 2.4. The experiment is available at `/rendering-lab.html`, separate from the game loop and physics. It renders two existing architecture models with WebGPURenderer, reports adapter features and attempts Spark construction without changing the production renderer.

Observed Chromium result: WebGPU backend; BC texture compression supported; max 2D texture dimension 16384; two-model scene startup 620 ms and about 360 uncapped FPS. This tiny scene is not comparable to the fully streamed campus, shadows and Gaussian renderer. Spark failed with `TypeError: this.renderer.getContext(...).getExtension is not a function`. Evidence: webgpu-lab.json and webgpu-lab.png.

Three's [WebGPU migration guide](https://threejs.org/manual/pages/webgpurenderer) documents that ShaderMaterial/RawShaderMaterial and onBeforeCompile do not carry over directly. Our localized masks, projected photographic colour, vegetation wind and existing material overrides use those facilities. [SparkRenderer](https://sparkjs.dev/docs/spark-renderer/) expects a Three WebGLRenderer. A production switch is therefore not justified by the small test. It requires a TSL material/mask path plus a compatible splat renderer or separately composed WebGL surface, with measured synchronization cost.

| Capability | Current practical decision |
|---|---|
| Physically based materials | Retain authored base/normal/roughness/AO maps and HDR environment; projected colour enters base colour before lighting. |
| Indirect lighting | Retain authored AO; a true baked lightmap requires an agreed glTF extension/plugin (standard glTF has no lightMap field); no new global bake fabricated without suitable mesh/lighting assets. |
| Shadows / ambient occlusion | Existing configurable sunlight/contact shading and optional GTAO retained. Gaussian imagery already contains photographed light; do not double-apply screen AO to the photo layer. |
| Reflections | Existing HDR/material response retained. No screen-space mirror effect on arbitrary dark openings. Actual glass identification stays author-controlled. |
| High-resolution textures | GLB material roles retained; mipmapping, anisotropy and KTX2 loader prepared. Real compressed publication still needs decode/performance QA. |
| Mesh LOD | Hash-verified independently authored near/far GLBs, hysteresis and disposal implemented. |
| Splat streaming | Two smaller derived spatial/surface partitions; preloading and distance disposal. Monolithic SPZ still decodes as a whole. No claim of true per-cell network paging or Gaussian LOD. |

[GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html) supports the configured KTX2 and Meshopt decoders. [Spark on-demand rendering](https://sparkjs.dev/docs/on-demand-rendering/) describes paged RAD assets; that requires separately prepared assets. We did not submit generation requests or replace existing source SPZs.

Near-term browser ceiling: high-quality textured photogrammetry with LOD, compressed textures and validated local splats can coexist in WebGL2. The current dominant limitations are incomplete/warped source coverage, alignment, draw-call count and extra composition passes, not a missing bloom filter. RTX 4080 performance must be measured in the full game; the isolated WebGPU number is not a target achievement.
