"""Dominant colour extraction: K-Means in CIELAB with automatic K.

Pipeline:
1. Downscale (keeps it fast; small details barely change the main colours).
2. Keep only visible pixels (alpha >= 50%) and convert them to CIELAB.
3. Few unique colours (<= MAX_K): use them directly. K-Means/silhouette are not needed, and
   silhouette is undefined for a single cluster.
4. Otherwise run K-Means for K = 2..MAX_K and keep the K with the best silhouette score
   (computed on a fixed random sample, because silhouette on all pixels is too slow).
5. Merge clusters whose centres are near-identical (CIEDE2000 < MERGE_DE00).
6. Sort by share; keep at most MAX_COLOURS colours of at least MIN_SHARE; the rest is "other".

Settings marked FROZEN were compared in notebooks/02_k_selection.ipynb (synthetic tuning set)
and deliberately kept unchanged by a decision on 2026-12-08; see docs/dev-log.md, Step 6c.
"""

import cv2
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import lab_to_srgb8, srgb8_to_lab
from app.services.color_id.naming import describe_lab, rgb_to_hex

RANDOM_STATE = 42
MAX_K = 8
MIN_SHARE = 0.02  # approved: hide colours below 2%
MAX_COLOURS = 8  # approved: show at most 8
DOWNSCALE_MAX_SIDE = 256  # FROZEN (Step 6c)
SILHOUETTE_SAMPLE = 3000  # FROZEN (Step 6c)
MERGE_DE00 = 3.0  # FROZEN (Step 6c)
N_INIT = 4  # K-Means restarts per K; the best of 4 is kept (more = slower, rarely better)


def _downscale(rgb: np.ndarray, alpha: np.ndarray | None) -> tuple[np.ndarray, np.ndarray | None]:
    h, w = rgb.shape[:2]
    scale = DOWNSCALE_MAX_SIDE / max(h, w)
    if scale >= 1:
        return rgb, alpha
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    # INTER_AREA averages the pixels that collapse into one, the right choice for shrinking.
    rgb = cv2.resize(rgb, size, interpolation=cv2.INTER_AREA)
    if alpha is not None:
        alpha = cv2.resize(alpha, size, interpolation=cv2.INTER_AREA)
    return rgb, alpha


def _cluster(lab: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return (centres in Lab (K, 3), pixel count per centre (K,))."""
    # Step 3: few unique colours -> exact answer without K-Means.
    unique, inverse = np.unique(lab, axis=0, return_inverse=True)
    if len(unique) <= MAX_K:
        return unique, np.bincount(inverse.ravel(), minlength=len(unique))

    # Step 4: try each K, keep the best silhouette score.
    rng = np.random.default_rng(RANDOM_STATE)
    sample = rng.choice(len(lab), size=min(SILHOUETTE_SAMPLE, len(lab)), replace=False)
    best = None
    for k in range(2, MAX_K + 1):
        km = KMeans(n_clusters=k, n_init=N_INIT, random_state=RANDOM_STATE).fit(lab)
        if len(np.unique(km.labels_[sample])) < 2:
            continue  # silhouette needs at least 2 clusters in the sample
        score = silhouette_score(lab[sample], km.labels_[sample])
        if best is None or score > best[0]:
            best = (score, km)
    if best is None:  # every K collapsed to one cluster in the sample: treat as one colour
        return lab.mean(axis=0, keepdims=True), np.array([len(lab)])
    km = best[1]
    return km.cluster_centers_, np.bincount(km.labels_, minlength=km.n_clusters)


def _merge(centres: np.ndarray, counts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Step 5: repeatedly merge the closest pair of centres while it is below MERGE_DE00."""
    centres, counts = [c for c in centres], [int(n) for n in counts]
    while len(centres) > 1:
        lab = np.array(centres)
        d = ciede2000(lab[:, None, :], lab[None, :, :])
        np.fill_diagonal(d, np.inf)
        i, j = np.unravel_index(np.argmin(d), d.shape)
        if d[i, j] >= MERGE_DE00:
            break
        # Weighted average, so the bigger cluster pulls the merged colour towards itself.
        merged = (centres[i] * counts[i] + centres[j] * counts[j]) / (counts[i] + counts[j])
        n = counts[i] + counts[j]
        for idx in sorted((i, j), reverse=True):
            del centres[idx], counts[idx]
        centres.append(merged)
        counts.append(n)
    return np.array(centres), np.array(counts)


def extract_dominant_colours(image: np.ndarray) -> dict:
    """image: uint8 array (H, W, 3) RGB or (H, W, 4) RGBA.

    Returns {"colours": [...], "other_percentage": float, "pixels_analysed": int}.
    Each colour: name, family, hex, rgb, percentage, explanation, delta_e.
    """
    if image.ndim != 3 or image.shape[2] not in (3, 4) or image.dtype != np.uint8:
        raise ValueError("expected a uint8 RGB or RGBA image")
    rgb = np.ascontiguousarray(image[..., :3])
    alpha = np.ascontiguousarray(image[..., 3]) if image.shape[2] == 4 else None

    rgb, alpha = _downscale(rgb, alpha)
    pixels = rgb.reshape(-1, 3)
    if alpha is not None:
        pixels = pixels[alpha.reshape(-1) >= 128]  # ignore (mostly) transparent pixels
    if len(pixels) == 0:
        return {"colours": [], "other_percentage": 0.0, "pixels_analysed": 0}

    lab = srgb8_to_lab(pixels)
    centres, counts = _merge(*_cluster(lab))

    order = np.argsort(-counts)
    total = counts.sum()
    colours = []
    for idx in order:
        share = counts[idx] / total
        if share < MIN_SHARE or len(colours) >= MAX_COLOURS:
            continue
        rgb8 = lab_to_srgb8(centres[idx])
        # Name the displayed (rounded) colour, so name and swatch always match.
        info = describe_lab(srgb8_to_lab(rgb8))
        colours.append({
            "name": info["name"],
            "family": info["family"],
            "hex": rgb_to_hex(rgb8),
            "rgb": [int(v) for v in rgb8],
            "percentage": round(100 * share, 1),
            "explanation": f"{info['explanation']} It covers about {100 * share:.0f}% of the image.",
            "delta_e": info["delta_e"],
        })
    shown = sum(c["percentage"] for c in colours)
    return {"colours": colours, "other_percentage": round(max(0.0, 100 - shown), 1), "pixels_analysed": int(total)}
