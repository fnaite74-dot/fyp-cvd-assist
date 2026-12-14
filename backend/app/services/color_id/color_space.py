"""Colour space conversions: sRGB -> linear RGB -> XYZ (D65) -> CIELAB -> LCh.

Why CIELAB: distances in RGB do not match how different two colours *look*.
CIELAB is designed so that equal distances look roughly equally different,
and CIEDE2000 (ciede2000.py) refines that further.

All functions accept NumPy arrays of shape (..., 3), so one call can convert
a single colour or every pixel of an image.

Constants:
- sRGB transfer curve and RGB->XYZ matrix: IEC 61966-2-1:1999 (the sRGB standard).
- CIELAB formulas: CIE 15:2004.
They are cross-checked against OpenCV's independent implementation in
tests/test_color_math.py (TC-CI-06), so a typo here would make that test fail.
"""

import numpy as np

# sRGB (linear) -> XYZ, D65 white. Rows give X, Y, Z.
_RGB_TO_XYZ = np.array(
    [
        [0.4124, 0.3576, 0.1805],
        [0.2126, 0.7152, 0.0722],
        [0.0193, 0.1192, 0.9505],
    ]
)

# Reference white = XYZ of sRGB white (1, 1, 1). Deriving it from the matrix
# (instead of typing a separate D65 value) guarantees white maps to L=100, a=b=0.
_WHITE_XYZ = _RGB_TO_XYZ.sum(axis=1)

# CIELAB piecewise function constants (CIE 15): delta = 6/29.
_DELTA = 6 / 29


def srgb_to_linear(rgb: np.ndarray) -> np.ndarray:
    """sRGB values in [0, 1] -> linear light in [0, 1] (removes the gamma curve)."""
    rgb = np.asarray(rgb, dtype=np.float64)
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(lin: np.ndarray) -> np.ndarray:
    """Linear light in [0, 1] -> sRGB values in [0, 1] (adds the gamma curve back)."""
    lin = np.asarray(lin, dtype=np.float64)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)


def _f(t: np.ndarray) -> np.ndarray:
    # Cube root, replaced by a straight line near zero so dark colours stay stable.
    return np.where(t > _DELTA**3, np.cbrt(t), t / (3 * _DELTA**2) + 4 / 29)


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """sRGB in [0, 1], shape (..., 3) -> CIELAB (L in 0..100, a and b roughly -128..127)."""
    xyz = srgb_to_linear(rgb) @ _RGB_TO_XYZ.T
    fx, fy, fz = (_f(xyz[..., i] / _WHITE_XYZ[i]) for i in range(3))
    L = 116 * fy - 16
    a = 500 * (fx - fy)
    b = 200 * (fy - fz)
    return np.stack([L, a, b], axis=-1)


def srgb8_to_lab(rgb8: np.ndarray) -> np.ndarray:
    """8-bit sRGB (0..255) -> CIELAB. Convenience wrapper for pixels and HEX colours."""
    return srgb_to_lab(np.asarray(rgb8, dtype=np.float64) / 255.0)


def _f_inv(t: np.ndarray) -> np.ndarray:
    return np.where(t > _DELTA, t**3, 3 * _DELTA**2 * (t - 4 / 29))


def lab_to_linear_rgb(lab: np.ndarray) -> np.ndarray:
    """CIELAB -> linear RGB, NOT clipped. Values outside [0, 1] mean the colour is outside
    the sRGB gamut (a screen cannot show it exactly)."""
    lab = np.asarray(lab, dtype=np.float64)
    fy = (lab[..., 0] + 16) / 116
    fx = fy + lab[..., 1] / 500
    fz = fy - lab[..., 2] / 200
    xyz = np.stack([_f_inv(fx), _f_inv(fy), _f_inv(fz)], axis=-1) * _WHITE_XYZ
    return xyz @ np.linalg.inv(_RGB_TO_XYZ).T


def lab_to_srgb8(lab: np.ndarray) -> np.ndarray:
    """CIELAB -> 8-bit sRGB (0..255 ints). Exact inverse of srgb_to_lab, then clipped and rounded.

    Used to turn a cluster centre (an average in Lab) back into a displayable colour.
    """
    lin = np.clip(lab_to_linear_rgb(lab), 0, 1)
    return np.rint(linear_to_srgb(lin) * 255).astype(np.uint8)


def lab_to_lch(lab: np.ndarray) -> np.ndarray:
    """CIELAB -> LCh: L (lightness), C (chroma = colourfulness), h (hue angle, 0..360 degrees)."""
    lab = np.asarray(lab, dtype=np.float64)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    C = np.hypot(a, b)
    h = np.degrees(np.arctan2(b, a)) % 360
    return np.stack([L, C, h], axis=-1)
