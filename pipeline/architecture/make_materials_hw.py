"""Hamlin and Washburn material set. Run: python -m architecture.make_materials_hw

Stone comes from a facade orthophoto made from the calibrated walk-through video (architecture.ortho):
data/architecture/ortho_hi/ham_low_w00.jpg samples Hamlin's passage wall at 157 px per reconstruction metre,
which is 128 px per true metre after the 1.226 scale correction (see data/architecture/hw/scale_check.json).
The closest frames are 3-4 m from the wall, so the source holds about 140 px per true metre: nothing is upscaled.
"""
from architecture.materials import photo_material, flat_material, slate_roof

ORTHO = "data/architecture/ortho_hi/ham_low_w00.jpg"
VID = {"licence": "video used with the creator's permission (per project owner)", "video": "https://www.youtube.com/watch?v=TMsyf4WBJ9Q",
       "window_s": [448, 500]}
HAM_PATCHES = [
    {"quad": [[584, 651], [787, 651], [787, 860], [584, 860]], "w_m": 203 / 128, "h_m": 209 / 128},
    {"quad": [[975, 640], [1185, 640], [1185, 855], [975, 855]], "w_m": 210 / 128, "h_m": 215 / 128},
]
ALH_SRC = "data/raw/references/commons/hires/Albert_Long_Hall_Cultural_Center.jpg"
STONE_ALH = [{"quad": [[955, 710], [1285, 775], [1275, 1260], [935, 1225]], "w_m": 2.6, "h_m": 3.1, "crop_px": [12, 6, 310, 392]}]
TRIM_ALH = [{"quad": [[655, 660], [708, 668], [706, 1060], [652, 1052]], "w_m": 0.42, "h_m": 3.0, "crop_px": [8, 0, 54, 384]}]
ALH_LIC = {"licence": "CC BY-SA 3.0", "author": "Jwslubbock",
           "source_page": "https://commons.wikimedia.org/wiki/File:Albert_Long_Hall_Cultural_Center.jpg"}


def main():
    # The video holds only about 3 m2 of sharp Hamlin wall (closest frames, between the ground-floor windows);
    # quilting a 16 m tile from it repeats visibly (tried: data/architecture/hw/stone_trials/). The crisp Albert Long
    # rubble-ashlar grain (Commons photo, 129 px/m) is therefore used, re-toned to Hamlin's wall colour measured on
    # the de-lit video orthophoto. Grain: estimated. Tone: observed.
    photo_material("ham_stone", {**ALH_LIC, "source": ALH_SRC, "ppm": 128, "tile_px": 2048, "block_m": 0.75, "seed": 9,
                   "delight_sigma_m": 0.8, "patches": STONE_ALH, "relief_mm": 16, "roughness": [0.72, 0.95],
                   "target_rgb": [139, 123, 119],
                   "note": "grain from Albert Long rubble ashlar (estimated); tone = Hamlin passage wall in the de-lit video orthophoto (observed)"})
    photo_material("ham_trim", {**ALH_LIC, "source": ALH_SRC, "ppm": 128, "tile_px": 512, "block_m": 0.28, "seed": 11,
                   "delight_sigma_m": 0.5, "patches": TRIM_ALH, "relief_mm": 3, "roughness": [0.55, 0.8],
                   "target_rgb": [195, 175, 167],
                   "note": "dressed-stone grain from Albert Long; colour = Hamlin quoins measured in the video orthophoto (observed tone, estimated grain)"})
    photo_material("wash_stone", {**ALH_LIC, "source": ALH_SRC, "ppm": 128, "tile_px": 2048, "block_m": 0.75, "seed": 10,
                   "delight_sigma_m": 0.8, "patches": STONE_ALH, "relief_mm": 14, "roughness": [0.7, 0.95],
                   "target_rgb": [158, 144, 131],
                   "note": "Washburn grey panels: Albert Long grain (estimated); tone = Hamlin tone x Washburn/Hamlin ratio in frame t=456 s (estimated)"})
    photo_material("wash_trim", {**ALH_LIC, "source": ALH_SRC, "ppm": 128, "tile_px": 512, "block_m": 0.28, "seed": 12,
                   "delight_sigma_m": 0.5, "patches": TRIM_ALH, "relief_mm": 3, "roughness": [0.5, 0.75],
                   "target_rgb": [214, 206, 194],
                   "note": "Washburn white dressed stone: grain from Albert Long, cream-white tone estimated from the sunlit video frames"})
    slate_roof("hw_slate", (98, 102, 112), source="mansard slate, blue-grey, video frames t=440-462 s (tone estimated, backlit)")
    flat_material("hw_iron", (214, 213, 207), 0.45, source="white-painted iron balconies, video orthophoto of Hamlin's passage face")
    flat_material("hw_frame", (58, 52, 48), 0.55, source="dark window frames, video orthophoto")
    flat_material("hw_fascia", (88, 90, 96), 0.6, source="zinc/slate eaves, estimated")


if __name__ == "__main__":
    main()
