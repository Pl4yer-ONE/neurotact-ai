"""Heatmap generation using KDE (Kernel Density Estimation).

Generates heatmap overlays on CS2 minimaps using scipy's gaussian filter.
Returns base64-encoded PNGs for frontend display.
"""
import numpy as np
import io
import base64
import logging
from typing import Optional

logger = logging.getLogger("neurotact.analytics.heatmap")

try:
    from scipy.ndimage import gaussian_filter
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


# Color schemes for different event types
HEATMAP_COLORS = {
    "death": {
        "low": (0, 0, 180),       # Blue
        "mid": (255, 165, 0),     # Orange
        "high": (255, 40, 40),    # Red
    },
    "kill": {
        "low": (0, 80, 0),       # Dark green
        "mid": (0, 200, 0),      # Green
        "high": (0, 255, 100),   # Bright green
    },
    "smoke": {
        "low": (50, 50, 50),     # Dark gray
        "mid": (100, 100, 180),  # Light blue-gray
        "high": (180, 180, 255), # Bright blue-gray
    },
    "flash": {
        "low": (80, 80, 0),      # Dark yellow
        "mid": (200, 200, 0),    # Yellow
        "high": (255, 255, 100), # Bright yellow
    },
    "molotov": {
        "low": (80, 30, 0),      # Dark orange
        "mid": (200, 80, 0),     # Orange
        "high": (255, 120, 0),   # Bright orange
    },
}


def generate_heatmap(
    positions: list[tuple[int, int]],
    map_name: str,
    img_size: int = 1024,
    sigma: float = 15.0,
    event_type: str = "death",
    minimap_path: Optional[str] = None,
) -> str:
    """Generate a heatmap overlay and return as base64 PNG.
    
    Args:
        positions: List of (px, py) pixel coordinates
        map_name: CS2 map name (e.g. 'de_dust2')
        img_size: Output image dimensions
        sigma: Gaussian blur radius (higher = more spread)
        event_type: Type for color scheme selection
        minimap_path: Optional custom minimap image path
    
    Returns:
        Base64-encoded PNG string
    """
    if not SCIPY_AVAILABLE or not PIL_AVAILABLE:
        logger.error("scipy and Pillow required for heatmap generation")
        return _generate_fallback_heatmap(positions, img_size)

    # Create density grid
    grid = np.zeros((img_size, img_size), dtype=np.float32)
    for px, py in positions:
        if 0 <= px < img_size and 0 <= py < img_size:
            grid[py, px] += 1

    # Gaussian blur
    grid = gaussian_filter(grid, sigma=sigma)

    # Normalize to 0–1
    if grid.max() > 0:
        grid = grid / grid.max()

    # Get color scheme
    colors = HEATMAP_COLORS.get(event_type, HEATMAP_COLORS["death"])

    # Create RGBA heatmap layer
    heat_rgba = np.zeros((img_size, img_size, 4), dtype=np.uint8)

    for i in range(3):  # R, G, B channels
        low_val = colors["low"][i]
        mid_val = colors["mid"][i]
        high_val = colors["high"][i]

        # Two-segment interpolation: low→mid (0–0.5), mid→high (0.5–1.0)
        low_mask = grid <= 0.5
        high_mask = grid > 0.5

        channel = np.zeros((img_size, img_size), dtype=np.float32)
        channel[low_mask] = low_val + (mid_val - low_val) * (grid[low_mask] * 2)
        channel[high_mask] = mid_val + (high_val - mid_val) * ((grid[high_mask] - 0.5) * 2)

        heat_rgba[:, :, i] = channel.astype(np.uint8)

    # Alpha: proportional to density
    heat_rgba[:, :, 3] = (grid * 200).astype(np.uint8)

    heat_img = Image.fromarray(heat_rgba, mode="RGBA")

    # Try to load minimap base
    base = None
    if minimap_path:
        try:
            base = Image.open(minimap_path).convert("RGBA")
            base = base.resize((img_size, img_size))
        except Exception:
            logger.warning(f"Could not load minimap: {minimap_path}")

    if base is None:
        # Create a dark base
        base = Image.new("RGBA", (img_size, img_size), (15, 20, 35, 255))

    # Composite heatmap over minimap
    result = Image.alpha_composite(base, heat_img)

    # Encode to base64
    buf = io.BytesIO()
    result.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _generate_fallback_heatmap(positions: list[tuple[int, int]], img_size: int = 1024) -> str:
    """Fallback heatmap without scipy — just colored dots."""
    if not PIL_AVAILABLE:
        return ""

    img = Image.new("RGBA", (img_size, img_size), (15, 20, 35, 255))
    pixels = img.load()

    for px, py in positions:
        # Draw a small circle
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                nx, ny = px + dx, py + dy
                if 0 <= nx < img_size and 0 <= ny < img_size:
                    if dx * dx + dy * dy <= 9:
                        pixels[nx, ny] = (255, 60, 60, 160)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def generate_trajectory_image(
    positions: list[tuple[int, int]],
    map_name: str,
    img_size: int = 1024,
    color: tuple = (0, 150, 255, 180),
    minimap_path: Optional[str] = None,
) -> str:
    """Draw player trajectory lines on minimap. Returns base64 PNG."""
    if not PIL_AVAILABLE:
        return ""

    from PIL import ImageDraw

    # Load or create base
    base = None
    if minimap_path:
        try:
            base = Image.open(minimap_path).convert("RGBA")
            base = base.resize((img_size, img_size))
        except Exception:
            pass

    if base is None:
        base = Image.new("RGBA", (img_size, img_size), (15, 20, 35, 255))

    draw = ImageDraw.Draw(base)

    # Draw lines between consecutive positions
    for i in range(1, len(positions)):
        draw.line(
            [positions[i - 1], positions[i]],
            fill=color,
            width=2
        )

    buf = io.BytesIO()
    base.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")
