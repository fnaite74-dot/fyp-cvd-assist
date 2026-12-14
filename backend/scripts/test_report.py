"""Run the pytest suite and write a CSV for the report's test table.

Run from backend/:  .venv\\Scripts\\python -m scripts.test_report [output.csv]
Default output: ../docs/test-report.csv

Columns: id, input, expected, actual, status, duration_s, test
- id, input and expected come from each test's docstring, written as
  "TC-XX-NN: <input> -> <expected>". If there is no "->", the whole sentence goes in "expected".
- actual: "As expected" for a pass (plus any values the test printed), or the failure message.
Nothing is invented: every row comes from a real pytest run.
"""

import csv
import importlib
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def docstring(classname: str, name: str) -> str:
    module = importlib.import_module(classname)
    func = getattr(module, name.split("[")[0])  # strip parametrize suffix, e.g. "[pair01]"
    return " ".join((func.__doc__ or "").split("\n\n")[0].split())


def split_doc(doc: str) -> tuple[str, str, str]:
    m = re.match(r"(TC-[A-Z]+-\d+):\s*(.*)", doc)
    if not m:
        return "", "", doc
    tc_id, text = m.groups()
    if " -> " in text:
        inp, exp = text.split(" -> ", 1)
        return tc_id, inp.strip(), exp.strip()
    return tc_id, "", text


def main(out: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        xml_path = Path(tmp) / "junit.xml"
        # "slow or not slow" = every test, including the full-size variants a normal run skips.
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "slow or not slow",
               f"--junitxml={xml_path}",
               "-o", "junit_logging=system-out", "-W", "ignore::DeprecationWarning"]
        proc = subprocess.run(cmd, cwd=BACKEND, capture_output=True, text=True)
        print(proc.stdout.strip().splitlines()[-1])
        root = ET.parse(xml_path).getroot()

    sys.path.insert(0, str(BACKEND))
    rows = []
    for case in root.iter("testcase"):
        name, classname = case.get("name"), case.get("classname")
        tc_id, inp, exp = split_doc(docstring(classname, name))
        problem = case.find("failure") if case.find("failure") is not None else case.find("error")
        skipped = case.find("skipped")
        printed = (case.findtext("system-out") or "")
        printed = " ".join(re.sub(r"-+ Captured Out -+", "", printed).split())  # drop pytest's banner
        if problem is not None:
            status, actual = "FAIL", (problem.get("message") or "").splitlines()[0]
        elif skipped is not None:
            status, actual = "SKIPPED", skipped.get("message", "")
        else:
            status, actual = "PASS", "As expected" + (f" ({printed})" if printed else "")
        param = re.search(r"\[(.*)\]$", name)
        rows.append({
            "id": tc_id + (f" [{param.group(1)}]" if param else ""),
            "input": inp, "expected": exp, "actual": actual, "status": status,
            "duration_s": f"{float(case.get('time', 0)):.2f}", "test": f"{classname}::{name}",
        })

    # Sort by ID number (TC-CI-2 before TC-CI-10), keeping parametrized cases in run order.
    def key(row):
        m = re.match(r"TC-([A-Z]+)-(\d+)", row["id"])
        return (m.group(1), int(m.group(2))) if m else ("~", 0)

    rows.sort(key=key)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else BACKEND.parent / "docs" / "test-report.csv")
