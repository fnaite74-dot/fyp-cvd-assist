# Okabe-Ito colour palette

- **Authors:** Masataka Okabe and Kei Ito, "Color Universal Design (CUD): How to make figures and
  presentations that are friendly to Colorblind people".
- **Source page:** https://jfly.uni-koeln.de/color/ , section "Set of colors that is unambiguous both
  to colorblinds and non-colorblinds", **Fig. 16 "Colorblind barrier-free color pallet"**.
- **Downloaded:** 2026-12-08 (curl `--ssl-no-revoke`, as for the Machado page).
  - Page `raw/color_index.html`: SHA-256 `b2f97100088d8e562814c8ccb3ba66f1bca4463cae668fb00ae2992e930306d0` (51,552 bytes)
  - Figure `raw/pallete.jpg` (https://jfly.uni-koeln.de/color/image/pallete.jpg):
    SHA-256 `15f0d06df51bd13619d515525db9d4916f3ada1c87fcdc484ffcd395111e24d3` (67,119 bytes, 600x236)
  - Both kept locally and **not committed** (no licence stated).
- **Values file:** `okabe_ito.json`, SHA-256 `009951528d49949eb8f7d5e1378cededf9409c223c8c001269115ac7471b9666`.

## How the values were obtained (differs from Sharma and Machado)
- On this page the numbers exist **only inside the figure image** (column "R,G,B (0-255)"); the page
  text has no RGB values. They could not be extracted by script, so they were **typed from the
  published figure** (not from memory) on 2026-12-08.
- **Check:** each typed value was compared with the median colour of its swatch in the figure's
  "Original" column. The 7 chromatic colours agree within 0.70-2.38 dE00 (JPEG compression):
  Orange 1.07, Sky Blue 0.70, bluish Green 1.75, Yellow 0.74, Blue 1.58, Vermilion 2.38,
  reddish Purple 1.07. A misread digit would normally give a much larger difference.
- The Black swatch is drawn as dark grey (41,41,41; 10.23 dE00 from the printed 0,0,0); the printed
  value is used. Black is neutral and is not used by the chart check, which leaves out neutrals.
- Names are spelled as in the figure ("Vermilion", "bluish Green", "reddish Purple").
