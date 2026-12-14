"""Find the garment in a photo (OpenCV GrabCut) and its main colour.

Why segment at all: in a typical clothing photo the floor, bed or wall can cover more of the
image than the garment, so the "main colour of the image" would be the background.

Method:
1. Shrink the photo (GrabCut is slow on large images; colour extraction downsizes anyway).
2. GrabCut, started from a central rectangle (a 10% margin on each side is assumed to be
   background). It models foreground and background colours and separates them.
3. Pixels outside the garment become transparent; the existing dominant-colour extraction
   already ignores transparent pixels, so it measures the garment only.
4. The garment colour is the largest colour inside the garment.

Approved cut: no click-to-correct. If detection looks wrong, the user can choose
"use the whole image" instead (use_whole_image=True).
Limitation (approved): patterned or multiple garments -> only the largest colour is used.
"""

import cv2
import numpy as np

from app.services.color_id.dominant import extract_dominant_colours

SEG_MAX_SIDE = 320  # chosen for speed; not tuned. Detection quality is checked by TC-CM-01.
RECT_MARGIN = 0.10  # share of width/height on each side assumed to be background
GRABCUT_ITERATIONS = 5
GRABCUT_SEED = 0  # GrabCut's internal start is random; a fixed seed makes results repeatable
# If the detected garment is tiny or fills almost everything, detection is treated as failed.
MIN_GARMENT_SHARE, MAX_GARMENT_SHARE = 0.05, 0.95


def _shrink(rgb: np.ndarray) -> np.ndarray:
    h, w = rgb.shape[:2]
    s = SEG_MAX_SIDE / max(h, w)
    if s >= 1:
        return rgb
    return cv2.resize(rgb, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)


def segment_garment(rgb: np.ndarray) -> np.ndarray:
    """uint8 RGB (H, W, 3), already small -> boolean garment mask (H, W)."""
    h, w = rgb.shape[:2]
    mx, my = max(1, int(w * RECT_MARGIN)), max(1, int(h * RECT_MARGIN))
    rect = (mx, my, w - 2 * mx, h - 2 * my)
    mask = np.zeros((h, w), np.uint8)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.setRNGSeed(GRABCUT_SEED)
    # OpenCV expects BGR; the colour order matters for its colour models only through consistency.
    cv2.grabCut(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), mask, rect, bgd, fgd, GRABCUT_ITERATIONS, cv2.GC_INIT_WITH_RECT)
    return (mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)


def analyse_garment(image: np.ndarray, use_whole_image: bool = False) -> dict:
    """image: uint8 RGB or RGBA (H, W, 3|4), any size.

    Returns:
      garment_colour   the largest colour (name, family, hex, rgb, percentage of garment, explanation)
      garment_colours  all colours found inside the garment (same format)
      mask             boolean (h, w) at the shrunk size (for showing the detected area)
      garment_share    detected garment area / image area
      segmentation     "grabcut", "whole_image" (user's choice) or "failed_used_whole_image"
    """
    rgb = np.ascontiguousarray(image[..., :3])
    alpha = image[..., 3] if image.shape[2] == 4 else None
    small = _shrink(rgb)
    visible = np.ones(small.shape[:2], bool)
    if alpha is not None:
        visible = cv2.resize(alpha, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_AREA) >= 128

    if use_whole_image:
        mask, how = visible, "whole_image"
    else:
        mask = segment_garment(small) & visible
        share = mask.sum() / visible.sum() if visible.any() else 0.0
        how = "grabcut"
        if not (MIN_GARMENT_SHARE <= share <= MAX_GARMENT_SHARE):
            mask, how = visible, "failed_used_whole_image"

    rgba = np.dstack([small, np.where(mask, 255, 0).astype(np.uint8)])
    colours = extract_dominant_colours(rgba)["colours"]
    return {
        "garment_colour": colours[0] if colours else None,
        "garment_colours": colours,
        "mask": mask,
        "garment_share": round(float(mask.sum() / mask.size), 3),
        "segmentation": how,
    }
