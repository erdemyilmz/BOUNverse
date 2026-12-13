"""Turn Overpass `out geom` JSON into shapely features (lon/lat)."""
from __future__ import annotations

from dataclasses import dataclass, field

from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import linemerge, polygonize, unary_union
from shapely.validation import make_valid

AREA_KEYS = {"building", "building:part", "landuse", "leisure", "amenity", "area:highway",
             "place", "tourism", "historic", "man_made", "sport"}
NATURAL_LINEAR = {"tree_row", "coastline", "cliff", "ridge", "arete", "earth_bank"}
LEISURE_LINEAR = {"track", "slipway"}
BARRIER_AREA = {"hedge"}  # hedges can be closed lines; treated as lines anyway


@dataclass
class Feature:
    osm_type: str
    osm_id: int
    tags: dict
    geom: object  # shapely geometry, lon/lat
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.osm_type}/{self.osm_id}"


def _is_area(tags: dict, closed: bool) -> bool:
    if not closed:
        return False
    if tags.get("area") == "no":
        return False
    if tags.get("area") == "yes":
        return True
    if "highway" in tags and "area:highway" not in tags:
        return False  # closed highway loops are roads unless area=yes
    if tags.get("natural") in NATURAL_LINEAR or tags.get("leisure") in LEISURE_LINEAR:
        return False
    if "barrier" in tags and not (AREA_KEYS & tags.keys()):
        return False
    if "natural" in tags:
        return True
    return bool(AREA_KEYS & tags.keys())


def _way_geom(el) -> LineString | None:
    pts = [(p["lon"], p["lat"]) for p in el.get("geometry", []) if p]
    if len(pts) < 2:
        return None
    return LineString(pts)


def _multipolygon(el) -> MultiPolygon | Polygon | None:
    outers, inners = [], []
    for m in el.get("members", []):
        if m.get("type") != "way" or not m.get("geometry"):
            continue
        pts = [(p["lon"], p["lat"]) for p in m["geometry"] if p]
        if len(pts) < 2:
            continue
        (inners if m.get("role") == "inner" else outers).append(LineString(pts))
    if not outers:
        return None
    outer_polys = list(polygonize(linemerge(outers)))
    inner_polys = list(polygonize(linemerge(inners))) if inners else []
    if not outer_polys:
        return None
    shape = unary_union(outer_polys)
    if inner_polys:
        shape = shape.difference(unary_union(inner_polys))
    shape = make_valid(shape)
    if shape.is_empty:
        return None
    return shape


def parse_elements(data: dict) -> list[Feature]:
    feats: list[Feature] = []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        t = el["type"]
        if t == "node":
            if not tags:
                continue
            feats.append(Feature("node", el["id"], tags, Point(el["lon"], el["lat"])))
        elif t == "way":
            line = _way_geom(el)
            if line is None:
                continue
            closed = line.coords[0] == line.coords[-1] and len(line.coords) >= 4
            if _is_area(tags, closed):
                poly = make_valid(Polygon(line.coords))
                if poly.is_empty:
                    continue
                feats.append(Feature("way", el["id"], tags, poly))
            else:
                feats.append(Feature("way", el["id"], tags, line))
        elif t == "relation":
            rtype = tags.get("type")
            if rtype in ("multipolygon", "boundary", "building") or "building" in tags:
                g = _multipolygon(el)
                if g is not None:
                    feats.append(Feature("relation", el["id"], tags, g))
            # route relations etc. are ignored; their member ways are already present
    return feats


def boundary_polygon(el: dict) -> Polygon:
    if el["type"] == "way":
        return Polygon([(p["lon"], p["lat"]) for p in el["geometry"]])
    g = _multipolygon(el)
    if g is None:
        raise ValueError("Cannot build boundary polygon")
    return g
