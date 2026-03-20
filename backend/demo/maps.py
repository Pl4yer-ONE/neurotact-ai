"""CS2 map coordinate metadata and world-to-pixel conversion.

Each CS2 map has a known coordinate range in world space.
These values translate player positions from game coordinates
to pixel positions on minimap images.

Values sourced from community-maintained data and manual calibration.
"""

MAP_METADATA = {
    "de_dust2": {
        "x_min": -2476.0, "x_max": 1684.0,
        "y_min": -1211.0, "y_max": 3262.0,
        "display_name": "Dust II",
        "minimap": "maps/de_dust2.png",
    },
    "de_mirage": {
        "x_min": -3230.0, "x_max": 1713.0,
        "y_min": -3401.0, "y_max": 1233.0,
        "display_name": "Mirage",
        "minimap": "maps/de_mirage.png",
    },
    "de_inferno": {
        "x_min": -2121.0, "x_max": 2927.0,
        "y_min": -1145.0, "y_max": 3870.0,
        "display_name": "Inferno",
        "minimap": "maps/de_inferno.png",
    },
    "de_nuke": {
        "x_min": -3453.0, "x_max": 3500.0,
        "y_min": -4290.0, "y_max": 2887.0,
        "display_name": "Nuke",
        "minimap": "maps/de_nuke.png",
    },
    "de_overpass": {
        "x_min": -4831.0, "x_max": 380.0,
        "y_min": -3401.0, "y_max": 1781.0,
        "display_name": "Overpass",
        "minimap": "maps/de_overpass.png",
    },
    "de_ancient": {
        "x_min": -2953.0, "x_max": 2164.0,
        "y_min": -2181.0, "y_max": 2820.0,
        "display_name": "Ancient",
        "minimap": "maps/de_ancient.png",
    },
    "de_anubis": {
        "x_min": -2796.0, "x_max": 1640.0,
        "y_min": -1532.0, "y_max": 2898.0,
        "display_name": "Anubis",
        "minimap": "maps/de_anubis.png",
    },
    "de_vertigo": {
        "x_min": -3168.0, "x_max": 400.0,
        "y_min": -2476.0, "y_max": 1090.0,
        "display_name": "Vertigo",
        "minimap": "maps/de_vertigo.png",
    },
}

# Fallback for unknown maps
_DEFAULT_META = {
    "x_min": -4096.0, "x_max": 4096.0,
    "y_min": -4096.0, "y_max": 4096.0,
    "display_name": "Unknown",
    "minimap": None,
}


def get_map_meta(map_name: str) -> dict:
    """Get metadata for a map, with fallback for unknown maps."""
    return MAP_METADATA.get(map_name, _DEFAULT_META)


def get_supported_maps() -> list[str]:
    """List all supported map names."""
    return list(MAP_METADATA.keys())


def world_to_pixel(
    x: float, y: float,
    map_name: str,
    img_w: int = 1024,
    img_h: int = 1024
) -> tuple[int, int]:
    """Convert CS2 world coordinates to pixel position on minimap.
    
    CS2 uses a left-handed coordinate system:
    - X increases to the right
    - Y increases upward (we flip for image coords)
    - Z is vertical (ignored for 2D minimap)
    """
    meta = get_map_meta(map_name)
    
    x_range = meta["x_max"] - meta["x_min"]
    y_range = meta["y_max"] - meta["y_min"]
    
    # Avoid division by zero
    if x_range == 0 or y_range == 0:
        return (img_w // 2, img_h // 2)
    
    px = int((x - meta["x_min"]) / x_range * img_w)
    # Flip Y axis: game Y increases up, image Y increases down
    py = int((1 - (y - meta["y_min"]) / y_range) * img_h)
    
    # Clamp to image bounds
    px = max(0, min(px, img_w - 1))
    py = max(0, min(py, img_h - 1))
    
    return (px, py)


def pixel_to_world(
    px: int, py: int,
    map_name: str,
    img_w: int = 1024,
    img_h: int = 1024
) -> tuple[float, float]:
    """Inverse of world_to_pixel — for click-on-map features."""
    meta = get_map_meta(map_name)
    
    x = px / img_w * (meta["x_max"] - meta["x_min"]) + meta["x_min"]
    y = (1 - py / img_h) * (meta["y_max"] - meta["y_min"]) + meta["y_min"]
    
    return (x, y)
