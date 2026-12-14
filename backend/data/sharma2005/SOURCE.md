# CIEDE2000 test data (Sharma, Wu and Dalal, 2005)

- **File:** `ciede2000testdata.txt` (unchanged, as downloaded)
- **Source URL:** https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/dataNprograms/ciede2000testdata.txt
- **Linked from:** the authors' CIEDE2000 page, https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/
- **Downloaded:** 2026-12-01
- **SHA-256:** `44aebb39107128328add54fbef5ac8ee89909e50508f448a1580adea2058a4b8`
- **Paper:** G. Sharma, W. Wu, E. N. Dalal, "The CIEDE2000 color-difference formula:
  Implementation notes, supplementary test data, and mathematical observations",
  *Color Research & Application* 30(1), 21-30, 2005.

## Format
34 rows, tab-separated, 7 columns: `L1 a1 b1 L2 a2 b2 dE00`
(Lab values of the two colours and the expected CIEDE2000 difference, kL = kC = kH = 1).

## Use
Read by `backend/tests/test_color_math.py` (TC-CI-01). The values are never typed by hand.
`.gitattributes` marks this folder as binary so Git does not change line endings
(which would change the SHA-256).
