"""Map geometry — radar coordinates, callout zones, bombsites for 9 CS2 maps.

Provides world_to_radar() conversion for rendering positions on radar images.
"""

from dataclasses import dataclass, field
from typing import Optional
import math


@dataclass
class Vector3:
    x: float
    y: float
    z: float

    def distance_2d(self, other: "Vector3") -> float:
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


@dataclass
class MapBounds:
    min_x: float
    max_x: float
    min_y: float
    max_y: float


@dataclass
class CalloutZone:
    name: str
    min_x: float
    max_x: float
    min_y: float
    max_y: float

    def contains(self, x: float, y: float) -> bool:
        return self.min_x <= x <= self.max_x and self.min_y <= y <= self.max_y


@dataclass
class MapGeometry:
    name: str
    display_name: str
    radar_origin_x: float
    radar_origin_y: float
    radar_scale: float
    bounds: MapBounds
    callout_zones: list[CalloutZone] = field(default_factory=list)
    bombsite_a: Optional[tuple[float, float]] = None
    bombsite_b: Optional[tuple[float, float]] = None

    def world_to_radar(self, x: float, y: float, img_size: int = 1024) -> tuple[float, float]:
        """Convert world coordinates to radar image pixel coordinates."""
        rx = (x - self.radar_origin_x) / self.radar_scale
        ry = (self.radar_origin_y - y) / self.radar_scale  # Y inverted
        return (rx, ry)

    def get_callout(self, x: float, y: float) -> str:
        for zone in self.callout_zones:
            if zone.contains(x, y):
                return zone.name
        return "unknown"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "radar_origin": [self.radar_origin_x, self.radar_origin_y],
            "radar_scale": self.radar_scale,
            "bounds": {
                "min_x": self.bounds.min_x, "max_x": self.bounds.max_x,
                "min_y": self.bounds.min_y, "max_y": self.bounds.max_y,
            },
            "callout_zones": [
                {"name": z.name, "min_x": z.min_x, "max_x": z.max_x, "min_y": z.min_y, "max_y": z.max_y}
                for z in self.callout_zones
            ],
            "bombsite_a": list(self.bombsite_a) if self.bombsite_a else None,
            "bombsite_b": list(self.bombsite_b) if self.bombsite_b else None,
        }


# ── Pre-defined CS2 map data ────────────────────────────────────

MAP_DATA: dict[str, MapGeometry] = {
    "de_dust2": MapGeometry(
        name="de_dust2", display_name="Dust II",
        radar_origin_x=-2476, radar_origin_y=3239, radar_scale=4.4,
        bounds=MapBounds(-2476, 2108, -1250, 3239),
        bombsite_a=(1210, 2440), bombsite_b=(-1352, 2523),
        callout_zones=[
            CalloutZone("A Site", 800, 1700, 2100, 2900),
            CalloutZone("A Long", 1100, 2200, 800, 2100),
            CalloutZone("A Short", 300, 900, 1800, 2800),
            CalloutZone("B Site", -1900, -900, 2200, 2900),
            CalloutZone("B Tunnels", -2400, -1400, 800, 2200),
            CalloutZone("Mid", -600, 400, 300, 1600),
            CalloutZone("CT Spawn", -300, 700, 2600, 3300),
            CalloutZone("T Spawn", -900, 100, -1200, -500),
        ],
    ),
    "de_mirage": MapGeometry(
        name="de_mirage", display_name="Mirage",
        radar_origin_x=-3230, radar_origin_y=1713, radar_scale=5.0,
        bounds=MapBounds(-3230, 1800, -3400, 1713),
        bombsite_a=(-286, -1897), bombsite_b=(-2153, 765),
        callout_zones=[
            CalloutZone("A Site", -700, 200, -2400, -1500),
            CalloutZone("A Ramp", -300, 500, -1500, -600),
            CalloutZone("A Palace", -1100, -400, -2700, -2100),
            CalloutZone("B Site", -2600, -1800, 400, 1200),
            CalloutZone("B Apps", -2300, -1500, -600, 400),
            CalloutZone("Mid", -800, 200, -600, 600),
            CalloutZone("Window", -600, 100, 400, 900),
            CalloutZone("CT Spawn", 500, 1400, -700, 200),
            CalloutZone("T Spawn", -1600, -800, -3500, -2800),
        ],
    ),
    "de_inferno": MapGeometry(
        name="de_inferno", display_name="Inferno",
        radar_origin_x=-2087, radar_origin_y=3870, radar_scale=4.9,
        bounds=MapBounds(-2087, 2500, -800, 3870),
        bombsite_a=(2050, 500), bombsite_b=(290, 2880),
        callout_zones=[
            CalloutZone("A Site", 1600, 2500, 0, 900),
            CalloutZone("Apartments", 1800, 2600, 1000, 2200),
            CalloutZone("Pit", 1400, 2000, -400, 200),
            CalloutZone("B Site", -200, 700, 2400, 3400),
            CalloutZone("Banana", 300, 1200, 1500, 2600),
            CalloutZone("Mid", 200, 1200, 300, 1300),
            CalloutZone("CT Spawn", -1800, -800, 600, 1600),
            CalloutZone("T Spawn", 400, 1400, -700, 100),
        ],
    ),
    "de_ancient": MapGeometry(
        name="de_ancient", display_name="Ancient",
        radar_origin_x=-2953, radar_origin_y=2164, radar_scale=5.0,
        bounds=MapBounds(-2953, 1500, -2400, 2164),
        bombsite_a=(-518, -1523), bombsite_b=(-1700, 500),
    ),
    "de_nuke": MapGeometry(
        name="de_nuke", display_name="Nuke",
        radar_origin_x=-3453, radar_origin_y=2887, radar_scale=7.0,
        bounds=MapBounds(-3453, 2000, -3000, 2887),
        bombsite_a=(638, -1019), bombsite_b=(479, -733),
    ),
    "de_overpass": MapGeometry(
        name="de_overpass", display_name="Overpass",
        radar_origin_x=-4831, radar_origin_y=1781, radar_scale=5.2,
        bounds=MapBounds(-4831, 1000, -3000, 1781),
    ),
    "de_anubis": MapGeometry(
        name="de_anubis", display_name="Anubis",
        radar_origin_x=-2796, radar_origin_y=3328, radar_scale=5.22,
        bounds=MapBounds(-2796, 2000, -2500, 3328),
    ),
    "de_vertigo": MapGeometry(
        name="de_vertigo", display_name="Vertigo",
        radar_origin_x=-3168, radar_origin_y=1762, radar_scale=4.0,
        bounds=MapBounds(-3168, 600, -2000, 1762),
    ),
    "de_train": MapGeometry(
        name="de_train", display_name="Train",
        radar_origin_x=-2432, radar_origin_y=2432, radar_scale=4.7,
        bounds=MapBounds(-2432, 2000, -2000, 2432),
    ),
}


def get_map(map_name: str) -> Optional[MapGeometry]:
    """Get map geometry by name, normalizing to de_ prefix."""
    name = map_name.lower()
    if not name.startswith("de_"):
        name = f"de_{name}"
    return MAP_DATA.get(name)


def get_available_maps() -> list[str]:
    return list(MAP_DATA.keys())


def get_callout(map_name: str, x: float, y: float) -> str:
    geo = get_map(map_name)
    return geo.get_callout(x, y) if geo else "unknown"
