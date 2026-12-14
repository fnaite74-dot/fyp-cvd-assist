"""Reading the raw XKCD colour list (data/xkcd/raw/rgb.txt)."""

from pathlib import Path

from app.config import DATA_DIR

XKCD_RAW = DATA_DIR / "xkcd" / "raw" / "rgb.txt"
XKCD_RAW_SHA256 = "450cca88fa6fa9a1e79c969969e05e6900b41a94f0a3a5f134e3d0b79077f890"


def hex_to_rgb(hex_code: str) -> tuple[int, int, int]:
    h = hex_code.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def read_raw_xkcd(path: Path = XKCD_RAW) -> list[tuple[str, str]]:
    """Return [(name, '#rrggbb'), ...] in file order. Skips the '#' licence comment line."""
    entries = []
    for line in path.read_text(encoding="ascii").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, hex_code = line.split("\t")[:2]
        entries.append((name.strip(), hex_code.strip().lower()))
    return entries
