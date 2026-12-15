# CVD simulation matrices (Machado, Oliveira and Fernandes, 2009)

- **Paper:** G. M. Machado, M. M. Oliveira, L. A. F. Fernandes, "A Physiologically-based Model for
  Simulation of Color Vision Deficiency", *IEEE Transactions on Visualization and Computer
  Graphics* 15(6), 1291-1298, 2009 (IEEE Visualization 2009).
- **Source page (authors):** https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html
  ("Table 1: Simulation matrices", severities 0.0 to 1.0 in steps of 0.1, for protanomaly,
  deuteranomaly and tritanomaly).
- **Downloaded:** 2026-12-08 (curl with `--ssl-no-revoke`: the Windows certificate revocation
  server was unreachable; the certificate itself was still verified).
- **Raw page SHA-256:** `379c549025f91ac05a611631114ff8202fa2d802bc29e15f79479c7985373346`
  (46,839 bytes). The raw page is kept locally in `raw/` and **not committed** (no licence stated).
- **Extracted file:** `machado2009_matrices.json`, written by `backend/scripts/extract_machado.py`
  (numbers copied exactly as printed, 6 decimals; no hand typing, no interpolation).
  **SHA-256:** `62d71590da14962f660e4ac41ca0d6aaf456e18efd383444ad0d8ebd325451aa` (LF line endings;
  before 2026-12-08 the recorded value `46ad721e...da91` was of a CRLF copy, same data)
- Check: the severity 1.0 block was compared number by number with the page text (27/27 equal).

## Notes from the page
- **Erratum:** the page states that Eqs. (17) and (18) in the Vis 2009 paper contain a typo, and
  that the images and matrices supplied by the authors are correct.
- The page describes simulation as one matrix multiplication of an RGB vector. **It does not say
  whether RGB is linear or gamma-encoded.** This project applies the matrices in linear RGB
  (converted from sRGB, then back); that is our choice, not a statement by the authors.
- Observed in the data: every row of every matrix sums to 1 (max deviation 1e-6, from rounding),
  so white and greys are unchanged by the simulation.
