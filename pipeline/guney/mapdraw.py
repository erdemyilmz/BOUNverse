"""Top-down evidence maps of the Güney Meydan area (PIL, local metres: X east, Z south)."""
import json
import pyproj
from PIL import Image, ImageDraw, ImageFont
from common import DATA_DIR

ROOT = DATA_DIR.parent
TR = pyproj.Transformer.from_crs("EPSG:4326", "+proj=tmerc +lat_0=41.08413696 +lon_0=29.05080132 +k=1 +x_0=0 +y_0=0 +ellps=WGS84", always_xy=True)


def L(lon, lat):
    x, y = TR.transform(lon, lat)
    return x, -y


class Map:
    def __init__(self, x0, z0, x1, z1, ppm=5):
        self.x0, self.z0, self.ppm = x0, z0, ppm
        self.im = Image.new("RGB", (int((x1 - x0) * ppm), int((z1 - z0) * ppm)), "white")
        self.d = ImageDraw.Draw(self.im, "RGBA")
        try:
            self.f = ImageFont.truetype("arial.ttf", 11)
        except OSError:
            self.f = ImageFont.load_default()
        for gx in range(int(x0) // 10 * 10, int(x1) + 1, 10):
            self.d.line([self.P(gx, z0), self.P(gx, z1)], fill=(0, 0, 0, 25 if gx % 50 else 70))
        for gz in range(int(z0) // 10 * 10, int(z1) + 1, 10):
            self.d.line([self.P(x0, gz), self.P(x1, gz)], fill=(0, 0, 0, 25 if gz % 50 else 70))
        for gx in range(int(x0) // 50 * 50, int(x1) + 1, 50):
            self.d.text(self.P(gx + 1, z0 + 1), str(gx), fill="black", font=self.f)
        for gz in range(int(z0) // 50 * 50, int(z1) + 1, 50):
            self.d.text(self.P(x0 + 1, gz + 1), str(gz), fill="black", font=self.f)

    def P(self, x, z):
        return ((x - self.x0) * self.ppm, (z - self.z0) * self.ppm)

    def poly(self, pts, fill=None, outline=None, width=1):
        q = [self.P(p[0], p[-1]) for p in pts]
        if len(q) > 2:
            self.d.polygon(q, fill=fill, outline=outline, width=width)

    def line(self, pts, fill, width=2):
        self.d.line([self.P(p[0], p[-1]) for p in pts], fill=fill, width=width)

    def dot(self, x, z, r, fill, outline=None):
        X, Z = self.P(x, z)
        self.d.ellipse([X - r, Z - r, X + r, Z + r], fill=fill, outline=outline)

    def text(self, x, z, s, fill="black"):
        self.d.text(self.P(x, z), s, fill=fill, font=self.f)


def base_map(x0=-20, z0=-60, x1=260, z1=200, ppm=5, campus=None):
    c = campus or json.load(open(ROOT / "frontend/public/campus/campus.json", encoding="utf-8"))
    o = json.load(open(DATA_DIR / "raw/osm/features_cfd1c3bcef73.json", encoding="utf-8"))
    m = Map(x0, z0, x1, z1, ppm)
    for e in o["elements"]:
        t = e.get("tags", {})
        if "geometry" not in e:
            continue
        P = [L(g["lon"], g["lat"]) for g in e["geometry"]]
        if t.get("landuse") == "grass" or t.get("leisure") == "park":
            m.poly(P, fill=(120, 200, 120, 90), outline=(60, 140, 60, 200))
        elif t.get("leisure") == "pitch" or t.get("area") == "yes" or t.get("highway") == "pedestrian":
            m.poly(P, fill=(230, 210, 120, 90), outline=(180, 150, 40, 200))
        elif t.get("barrier"):
            m.line(P, (150, 60, 20, 255), 3)
    for b in c["buildings"]:
        m.poly(b["footprint"], fill=(120, 120, 120, 170), outline=(40, 40, 40, 255))
    for p in c["paths"]:
        col = {"steps": (220, 0, 0, 255), "footway": (170, 100, 0, 255), "service": (60, 60, 60, 255)}.get(p["type"], (0, 0, 0, 255))
        m.line(p["points"], col, 2)
    for v in c["vegetation"]:
        m.dot(v["position"][0], v["position"][2], 3, (0, 120, 0, 200))
    for l in c["landmarks"]:
        m.text(l["position"][0], l["position"][2], l["name"][:26], fill=(120, 0, 120))
    g = json.load(open(DATA_DIR / "raw/official/ykr_poi.geojson", encoding="utf-8"))
    for f in g["features"]:
        x, z = L(*f["geometry"]["coordinates"][:2])
        m.dot(x, z, 4, (0, 0, 255, 255))
        m.text(x + 1, z + 1, f["properties"]["adi"][:26], fill=(0, 0, 200))
    return m
