"""Synthetic charts drawn with matplotlib (dev dependency) for the chart tests.

Charts are rendered in memory (no files): 800x600 px, white background, black axis text,
grey gridlines, anti-aliasing on (matplotlib default).
"""

import io

import numpy as np
import pytest

matplotlib = pytest.importorskip("matplotlib")  # in requirements-dev.txt; tests skip without it
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402


def _hex(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def render(fig) -> np.ndarray:
    """Figure -> RGB array via an in-memory PNG."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)
    plt.close(fig)
    return np.asarray(Image.open(io.BytesIO(buf.getvalue())).convert("RGB"))


def to_jpeg(arr: np.ndarray, quality=90) -> np.ndarray:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "JPEG", quality=quality)
    return np.asarray(Image.open(io.BytesIO(buf.getvalue())).convert("RGB"))


def bar_chart(colours) -> np.ndarray:
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.bar(range(len(colours)), [3, 5, 2, 4, 6, 3, 4][: len(colours)], color=[_hex(c) for c in colours])
    ax.set_title("Synthetic bar chart"); ax.set_xlabel("Category"); ax.set_ylabel("Value")
    ax.grid(axis="y", color="#bbbbbb")
    return render(fig)


def line_chart(colours, linewidth=2.0) -> np.ndarray:
    fig, ax = plt.subplots(figsize=(8, 6))
    x = np.linspace(0, 10, 50)
    for i, c in enumerate(colours):
        ax.plot(x, np.sin(x + i) + 2 * i, color=_hex(c), linewidth=linewidth, label=f"Series {i + 1}")
    ax.legend(); ax.set_title("Synthetic line chart"); ax.grid(color="#bbbbbb")
    return render(fig)
