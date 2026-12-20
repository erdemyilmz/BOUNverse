# BOUNverse

**An immersive, browser-based 3D recreation of Boğaziçi University's South Campus.**

🌐 **Explore it live: [bounverse.github.io](https://bounverse.github.io)**

BOUNverse is an independent project at the intersection of computer vision, computer graphics, geospatial data and real-time 3D reconstruction. It recreates Boğaziçi University as a freely explorable virtual environment, so students, prospective students and visitors can experience the campus directly in their browser, with no installation.

## Features

- **Open-world exploration:** continuous first-person walking with physics-based movement and collision.
- **Geographic accuracy:** buildings, terrain, paths and staircases aligned to real geographic and elevation data.
- **Photographic reconstruction:** Gaussian Splatting and photogrammetry combined with detailed PBR architectural models.
- **Bosphorus surroundings:**
  - Istanbul shorelines, both bridges and wooded slopes;
  - a reflective water surface and passing ferries and cargo ships.
- **Rendering:** real-time lighting, dynamic shadows, atmospheric haze, and day, sunset, blue-hour and night profiles.
- **Performance:** distance-based asset streaming, levels of detail and instanced vegetation.
- **Interface:** interactive minimap and adjustable graphics settings.

## Technical approach

Real-world photographs, video footage, geographic datasets (OpenStreetMap, Overture Maps) and elevation data (Copernicus DEM) are processed into 3D assets. Mesh-based geometry is combined with photographic reconstruction to create one continuously explorable environment.

Visual reconstruction and physical geometry are kept independent, so movement is unrestricted while the visuals stay photographic.

Generated content is labelled as *observed*, *estimated* or *inferred*, so measured geography is never replaced by invented detail.

## Technology stack

| Technology | Purpose |
|---|---|
| TypeScript | Application development |
| Three.js & WebGL2 | Real-time 3D rendering |
| Vite | Web development infrastructure |
| Rapier | Physics and collision detection |
| Spark | Gaussian Splat rendering |
| COLMAP | Camera calibration and spatial reconstruction |
| Brush | Local Gaussian Splat training |
| GIS & DEM | Geographic mapping and terrain generation |
| Python, Blender, gltfpack | Reconstruction and asset-processing pipelines, mesh compression |

## Running locally

```bash
cd frontend
npm install
npm run dev        # http://127.0.0.1:5173/?production=1
```

Other scripts:

| Script | What it does |
|---|---|
| `npm test` | unit tests |
| `npm run test:browser` | browser smoke and streaming tests |
| `npm run build` | production build |

Publishing is described in [DEPLOYMENT.md](DEPLOYMENT.md).

## Repository layout

| Path | Contents |
|---|---|
| `frontend/` | The web application (renderer, physics, streaming, UI) and published runtime assets in `frontend/public/` |
| `pipeline/` | Python asset pipelines (campus, Bosphorus geography, buildings, vegetation, terrain, props) |
| `data/` | Source datasets, reference metadata and generated masters |
| `contracts/` | Integration contracts and schemas between the pipelines and the runtime |
| `experiments/` | Rendering experiments and matched-camera evaluations |
| `qa_review/` | Archived QA iterations: screenshots, measurements, reports |
| `*_HANDOFF_*.md`, `*_EVIDENCE_*.md`, `PERFORMANCE_ASSETS_*.md` | Step-by-step technical handoffs. Start with [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md). |

## Current development

Development started at Güney Meydan and its historical buildings and is expanding across South Campus and the Bosphorus surroundings.

Current priorities:
- high-fidelity architecture and photorealistic materials;
- realistic vegetation and terrain;
- advanced lighting;
- browser performance.

## Vision

A geographically grounded, visually immersive digital Boğaziçi University that captures its architecture, natural surroundings and distinctive atmosphere, accessible to anyone through a browser.

## Data and licences

Map data © OpenStreetMap contributors (ODbL) and Overture Maps Foundation. Elevation data from Copernicus DEM. Textures from Poly Haven and ambientCG (CC0). Reference photographs come from Wikimedia Commons under their stated licences and are used only for comparison.

---

**Status:** Active development · Experimental prototype

*BOUNverse is an independent student project and is not officially affiliated with Boğaziçi University.*
