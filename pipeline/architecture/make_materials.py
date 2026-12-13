"""Build the shared PBR material library (data/architecture/materials/). Run: python -m architecture.make_materials"""
from architecture.materials import photo_material, roof_tiles, flat_material, clock_face

ALH_SRC = "data/raw/references/commons/hires/Albert_Long_Hall_Cultural_Center.jpg"
ALH_LIC = {"licence": "CC BY-SA 3.0", "author": "Jwslubbock",
           "source_page": "https://commons.wikimedia.org/wiki/File:Albert_Long_Hall_Cultural_Center.jpg"}


def main():
    photo_material("alh_stone", {**ALH_LIC, "source": ALH_SRC, "ppm": 128, "tile_px": 2048, "block_m": 0.75, "delight_sigma_m": 0.8,
                   "patches": [{"quad": [[955, 710], [1285, 775], [1275, 1260], [935, 1225]], "w_m": 2.6, "h_m": 3.1, "crop_px": [12, 6, 310, 392]}],
                   "relief_mm": 14, "roughness": [0.7, 0.95],
                   "note": "rubble ashlar between the NE-wing window groups; colour as photographed (overcast)"})
    photo_material("alh_trim", {**ALH_LIC, "source": ALH_SRC, "ppm": 128, "tile_px": 512, "block_m": 0.28, "delight_sigma_m": 0.5,
                   "patches": [{"quad": [[655, 660], [708, 668], [706, 1060], [652, 1052]], "w_m": 0.42, "h_m": 3.0, "crop_px": [8, 0, 54, 384]}],
                   "relief_mm": 3, "roughness": [0.55, 0.8], "note": "dressed limestone pilaster between window lights"})
    roof_tiles("alh_roof", (102, 89, 96), source=ALH_SRC + " roof pixels (sRGB), median of 4 samples")
    flat_material("alh_frame", (74, 65, 61), 0.55, source=ALH_SRC + " window-frame pixels (median)")
    flat_material("alh_glass", (25, 25, 30), 0.08, source=ALH_SRC + " glass pixels (dark percentile)")
    flat_material("dark_recess", (28, 28, 30), 0.9, source="entrance porch interior, unlit")
    flat_material("alh_fascia", (78, 58, 54), 0.6, source=ALH_SRC + " eaves fascia and gutter (brown)")
    # Anderson and Gates: no close photograph resolves their masonry, so the Albert Long stone (same campus,
    # same period, same rubble-and-dressed-trim system) is re-exposed to each building's tone, measured
    # relative to Albert Long in the same video (HWS0S5J4CrM) so camera exposure cancels out.
    stone_alh = [{"quad": [[955, 710], [1285, 775], [1275, 1260], [935, 1225]], "w_m": 2.6, "h_m": 3.1, "crop_px": [12, 6, 310, 392]}]
    trim_alh = [{"quad": [[655, 660], [708, 668], [706, 1060], [652, 1052]], "w_m": 0.42, "h_m": 3.0, "crop_px": [8, 0, 54, 384]}]
    for name, st, tr in (("and", [146 / 118, 144 / 116, 141 / 112], [210 / 196, 211 / 192, 210 / 184]),
                         ("gates", [116 / 118, 117 / 116, 116 / 112], [160 / 196, 160 / 192, 156 / 184])):
        photo_material(f"{name}_stone", {**ALH_LIC, "source": ALH_SRC, "ppm": 128, "tile_px": 2048, "block_m": 0.75, "seed": 7,
                       "delight_sigma_m": 0.8, "patches": stone_alh, "relief_mm": 14, "roughness": [0.7, 0.95], "brightness_ratio": st,
                       "note": f"masonry pattern from Albert Long; tone from the {name} wall colour measured in HWS0S5J4CrM relative to Albert Long (estimated)"})
        photo_material(f"{name}_trim", {**ALH_LIC, "source": ALH_SRC, "ppm": 128, "tile_px": 512, "block_m": 0.28, "seed": 7,
                       "delight_sigma_m": 0.5, "patches": trim_alh, "relief_mm": 3, "roughness": [0.55, 0.8], "brightness_ratio": tr,
                       "note": f"dressed-stone pattern from Albert Long; tone relative to Albert Long in the same video (estimated)"})
    roof_tiles("and_roof", (138, 72, 60), source="Anderson roof colour measured in HWS0S5J4CrM (v1 spec)")
    roof_tiles("gates_roof", (92, 80, 76), source="Gates roof colour measured in the aerial/video frames (v1 spec)")
    flat_material("gates_frame", (70, 52, 46), 0.55, source="Gates window colour (v1 spec)")
    clock_face("alh_clock", source=ALH_SRC + " (white dial, black Arabic numerals)")


if __name__ == "__main__":
    main()
