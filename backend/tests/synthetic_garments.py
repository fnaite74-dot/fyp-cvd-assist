"""Synthetic clothing photos with a known garment mask and colour (used by test_garment.py).

Each image: 800x600, a two-tone background (wall above, floor below) with a lighting gradient and
noise, and a T-shirt shape in the middle (about 40% of the image, so the background is about 60%).
The garment colour is at least 20 dE00 from both background colours.
"""

import cv2
import numpy as np

from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import srgb8_to_lab

W, H = 800, 600


def tshirt_polygon(w: int, h: int) -> np.ndarray:
    """T-shirt outline (body + sleeves) as pixel points for an image of size w x h."""
    pts = [(0.30, 0.12), (0.42, 0.08), (0.58, 0.08), (0.70, 0.12), (0.86, 0.32), (0.76, 0.40),
           (0.70, 0.34), (0.70, 0.90), (0.30, 0.90), (0.30, 0.34), (0.24, 0.40), (0.14, 0.32)]
    return np.array([(round(x * w), round(y * h)) for x, y in pts], np.int32)


def true_mask(w: int, h: int) -> np.ndarray:
    m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [tshirt_polygon(w, h)], 1)
    return m.astype(bool)


def far_colour(rng, others, min_de=20.0):
    while True:
        c = rng.integers(0, 256, 3)
        if all(ciede2000(srgb8_to_lab(c), srgb8_to_lab(o)) >= min_de for o in others):
            return c


def make(seed: int, one_colour_background: bool = False) -> dict:
    """one_colour_background=True: the whole background (~63%) is one colour, so it is the
    largest colour in the image and only segmentation can find the garment colour."""
    rng = np.random.default_rng(seed)
    wall = rng.integers(0, 256, 3)
    floor = wall if one_colour_background else far_colour(rng, [wall], 10)
    garment = far_colour(rng, [wall, floor], 20)
    img = np.zeros((H, W, 3), np.float64)
    img[: int(H * 0.6)] = wall
    img[int(H * 0.6):] = floor
    img[true_mask(W, H)] = garment
    img *= np.linspace(0.9, 1.1, W)[None, :, None]  # gentle lighting gradient
    img += rng.normal(0, 4, img.shape)
    return {"image": np.clip(np.rint(img), 0, 255).astype(np.uint8), "garment": garment,
            "wall": wall, "floor": floor}
