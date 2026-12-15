# BOUNverse

**An immersive, browser-based 3D recreation of Boğaziçi University's South Campus.**

BOUNverse is an independent project exploring the intersection of computer vision, computer graphics, geospatial data and real-time 3D reconstruction.

The project aims to recreate Boğaziçi University as a freely explorable virtual environment, allowing students, prospective students and visitors to experience the campus directly through their browsers.

## Features

- Continuous open-world, first-person exploration.
- Geographically aligned buildings, terrain, pathways and staircases.
- Physics-based movement and collision detection.
- Photographic 3D reconstruction using Gaussian Splatting and photogrammetry.
- Detailed architectural models with physically based materials.
- Real-time lighting, dynamic shadows and environmental rendering.
- Distance-based asset streaming and level-of-detail optimization.
- Interactive minimap and customizable graphics settings.

## Technical Approach

BOUNverse combines multiple reconstruction and rendering techniques to balance visual realism, geographical accuracy and real-time performance.

Real-world photographs, video footage, geographic datasets and elevation data are processed into detailed 3D assets. Conventional mesh-based geometry is combined with photographic reconstruction techniques to create a continuously explorable environment.

Visual reconstruction and physical geometry operate independently, allowing unrestricted movement throughout the environment.

## Technology Stack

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
| Python | Reconstruction and asset-processing pipelines |

## Current Development

BOUNverse is under active development, with the initial focus on Güney Meydan and its surrounding historical buildings.

Current development priorities include:

- High-fidelity architectural reconstruction.
- Photorealistic materials and textures.
- Realistic vegetation and environmental animation.
- Advanced lighting and global illumination.
- Bosphorus and surrounding geographical scenery.
- Expansion across South Campus.
- Browser rendering and performance optimization.

## Vision

The long-term goal of BOUNverse is to create a geographically grounded, visually immersive digital representation of Boğaziçi University that captures its architecture, natural surroundings and distinctive atmosphere.

Accessible through a browser, without requiring a dedicated game installation.

---

**Status:** Active development · Experimental prototype

*BOUNverse is an independent student project and is not officially affiliated with Boğaziçi University.*
