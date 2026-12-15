# XKCD colour survey names

- **File:** `raw/rgb.txt` (unchanged, as downloaded; never edit it)
- **Source URL:** https://xkcd.com/color/rgb.txt
- **Licence:** CC0 1.0 (public domain), stated on the first line of the file
- **Downloaded:** 2026-12-01
- **SHA-256:** `450cca88fa6fa9a1e79c969969e05e6900b41a94f0a3a5f134e3d0b79077f890`
- **Format:** first line is the licence comment, then 949 lines of `name<TAB>#hex<TAB>`.

Cleaning is never done by editing `raw/rgb.txt`. Every change is a row in
`cleaning_decisions.csv` (every row reviewed and approved), applied by
`backend/scripts/build_color_dataset.py`.
