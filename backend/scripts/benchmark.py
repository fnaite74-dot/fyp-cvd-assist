"""Time the colour identification endpoint on your own photos (end-to-end inside the server).

Run from backend/:
    .venv\\Scripts\\python -m scripts.benchmark path\\to\\photo1.jpg path\\to\\photo2.jpg

Each photo is sent RUNS times through the real API (in-process, so no network time).
Photos are read from disk by this script only; the API itself still never writes them.
Record your laptop's CPU and RAM next to the results (RAM is not detected here).
"""

import os
import platform
import statistics
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

RUNS = 5


def main(paths: list[str]) -> None:
    print(f"CPU: {platform.processor() or platform.machine()}, {os.cpu_count()} logical cores; "
          f"Python {platform.python_version()}; {platform.system()} {platform.release()}")
    with TestClient(app) as client:
        for p in paths:
            data = Path(p).read_bytes()
            with Image.open(p) as im:
                mp = im.width * im.height / 1e6
            times, stages = [], []
            for _ in range(RUNS):
                t = time.perf_counter()
                r = client.post("/api/color-id/analyze", content=data, headers={"Content-Type": "image/jpeg"})
                times.append(time.perf_counter() - t)
                if r.status_code != 200:
                    print(f"{p}: HTTP {r.status_code} {r.json()}")
                    break
                stages.append(r.json()["timing_ms"])
            else:
                times.sort()
                p95 = times[min(len(times) - 1, round(0.95 * (len(times) - 1)))]
                last = stages[-1]
                print(f"{Path(p).name}: {mp:.1f} MP, {len(data) / 1e6:.1f} MB | median {statistics.median(times):.2f} s, "
                      f"p95 {p95:.2f} s | last run stages (ms): {last}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
