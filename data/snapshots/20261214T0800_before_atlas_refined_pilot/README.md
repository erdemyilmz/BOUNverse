# Baseline before the refined Atlas pilot (2026-12-14 08:00 UTC)

Recoverable copy of the playable campus as it was before the refined Atlas
reconstruction pilot. Nothing in this folder is read by the pipeline.

- frontend_public_campus/  full copy of frontend/public/campus (campus.json, models, splats, textures)
- processed/               every data/processed/*.json (asset registries, registry, reports)
- georef.json etc.         the original Hamlin-Washburn Atlas alignment files
- GIT_HEAD.txt             commit of the repository at snapshot time

Restore: copy frontend_public_campus/* back to frontend/public/campus/ and processed/*.json
back to data/processed/.
