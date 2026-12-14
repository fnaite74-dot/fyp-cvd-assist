"""Extract Table 1 (CVD simulation matrices) from the authors' page into a JSON file.

Run from backend/:  .venv\\Scripts\\python -m scripts.extract_machado

Input:  data/machado2009/raw/CVD_Simulation.html (downloaded unchanged; git-ignored, no licence)
Output: data/machado2009/machado2009_matrices.json (committed)
         {"protan": {"0.0": [[...],[...],[...]], ..., "1.0": ...}, "deutan": ..., "tritan": ...}

The page is only read as text. Numbers are copied exactly as printed (6 decimals); nothing is
typed by hand and nothing is interpolated.
"""

import hashlib
import json
import re

from app.config import DATA_DIR

RAW = DATA_DIR / "machado2009" / "raw" / "CVD_Simulation.html"
RAW_SHA256 = "379c549025f91ac05a611631114ff8202fa2d802bc29e15f79479c7985373346"
OUT = DATA_DIR / "machado2009" / "machado2009_matrices.json"
TYPES = ["protan", "deutan", "tritan"]  # column order on the page: Protanomaly, Deuteranomaly, Tritanomaly
SEVERITIES = [f"{i / 10:.1f}" for i in range(11)]


def extract() -> dict:
    raw = RAW.read_bytes()
    if hashlib.sha256(raw).hexdigest() != RAW_SHA256:
        raise RuntimeError("raw page differs from the recorded download (SHA-256 mismatch)")
    html = raw.decode("utf-8")

    # Only the Table 1 block: from its caption to the end of the tutorial table.
    start = html.index("Table 1:")
    block = html[start:]
    rows = re.split(r'<div align="center">\s*(\d\.\d)\s*</div>', block)
    # rows = [before, "0.0", body0, "1.0"?...]: severity label followed by its row body.
    found = {}
    for label, body in zip(rows[1::2], rows[2::2]):
        if label not in SEVERITIES or label in found:
            continue
        numbers = [float(x) for x in re.findall(r"<td>\s*(-?\d+\.\d+)\s*</td>", body)[:27]]
        if len(numbers) != 27:
            raise ValueError(f"severity {label}: expected 27 numbers, found {len(numbers)}")
        found[label] = numbers
        if label == "1.0":
            break

    if list(found) != SEVERITIES:
        raise ValueError(f"severities found: {list(found)}")
    matrices = {t: {} for t in TYPES}
    for sev, nums in found.items():
        for k, t in enumerate(TYPES):
            m = nums[9 * k : 9 * k + 9]
            matrices[t][sev] = [m[0:3], m[3:6], m[6:9]]
    return matrices


def main() -> None:
    matrices = extract()
    # newline="\n": always LF, so the file (and its recorded SHA-256) is the same on Windows and Linux.
    OUT.write_text(json.dumps(matrices, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(DATA_DIR.parent)}")
    print("SHA-256:", hashlib.sha256(OUT.read_bytes()).hexdigest())
    for t in TYPES:
        print(f"{t} 1.0:", matrices[t]["1.0"])


if __name__ == "__main__":
    main()
