# CVD Assist

**Developing an Artificial Intelligence System to Support Color Vision Deficiency in Daily Tasks**
Final Year Project, BSc (Hons) Computer Science (Artificial Intelligence), Asia Pacific University (APU).

CVD Assist is a web application that supports people with colour vision deficiency (CVD) in everyday
tasks that depend on colour. A user uploads an image and receives the main colours with plain names and
codes, matching colours for a garment, or a check of a map or chart for colours that may be hard to tell
apart. The analysis uses K-Means clustering in the CIELAB colour space, colour naming with the CIEDE2000
colour difference, and simulation of colour vision deficiency with the Machado et al. (2009) model. A
short, non-diagnostic screening can set a colour vision profile that personalises the other tools.

> **CVD Assist is an assistive tool. It is not a medical diagnosis tool and does not diagnose colour
> vision deficiency.** The screening gives a possible tendency only and advises users with concerns to
> see an eye-care professional.

## Services

| Service | What it does | Page |
|---|---|---|
| Colour identification | Finds the main colours in a photo (K-Means in CIELAB) and gives each a plain name, a colour family, HEX and RGB codes and its share of the image. A single point can also be identified by clicking the image. | `/color-id` |
| Clothing colour matching | Separates the garment from the background (OpenCV GrabCut), names its colour and suggests matching colours (complementary, analogous, triadic, and rules for neutrals), with a warning if a pair may look similar for the user's CVD profile. | `/clothing` |
| Map and chart check | Extracts the palette of a map or chart, shows a simulated view (protan, deutan or tritan), and lists colour pairs that may be hard to tell apart, with plain suggestions. | `/chart-check` |
| Colour vision screening | A short dot-plate test (11 original plates generated with Pillow, never Ishihara plates) that reports a possible tendency and can set a profile. Not a diagnosis. | `/screening` |
| Results dashboard | Shows results the user chose to save, from all services, in one place; each can be deleted, or all at once. No account is used. | `/dashboard` |

## Architecture

CVD Assist has two parts that run separately. The **frontend** (Next.js, React, TypeScript) runs in
the browser: it resizes an image before upload when it is larger than 1600 px and shows the results.
The browser sends the image directly to the **backend** (FastAPI, Python) as the raw request body. All
routes are under `/api`: `/api/color-id`, `/api/clothing`, `/api/charts`, `/api/screening`,
`/api/session` and `/api/results`, plus `/api/health`. Each route calls a service in
`backend/app/services/`. These services use OpenCV, Pillow, NumPy and scikit-learn, and they process
the image in memory only. CVD simulation (Machado et al., 2009) is shared by the clothing and chart
services. The backend uses SQLAlchemy to store **result data only** (never images) in SQLite. The
schema is portable to PostgreSQL through `DATABASE_URL`. The colour vision profile, the optional
welcome name and the anonymous session ID are kept in the browser's `localStorage`.

```
Browser (Next.js pages)  --HTTP /api/...-->  FastAPI routes  -->  services (image analysis)
                                                   |
                                                   +-->  SQLite (saved result data only)
```

## Requirements

| Component | Version | Notes |
|---|---|---|
| Python | **3.12** (tested with 3.12.2) | The image libraries are pinned for 3.12. |
| Node.js | **24** (tested with 24.12.0) | npm 11 (tested with 11.6.2). |
| Git | any recent version | |
| Operating system | Tested on **Windows 11**. | Linux commands are given below; the code uses no Windows-only features, but a full Linux run has not yet been recorded. |

All Python packages are pinned in `backend/requirements.txt` (needed to run the application and the
tests) and `backend/requirements-dev.txt` (adds Jupyter and matplotlib for the notebooks and the
synthetic chart tests). Frontend packages are pinned in `frontend/package-lock.json`.

## Installation

Clone the repository and open a terminal in its root folder.

### Backend (Windows, PowerShell)

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install matplotlib==3.11.2
cd ..
```

### Backend (Linux)

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install matplotlib==3.11.2
cd ..
```

`requirements.txt` is all the application needs. matplotlib (the version pinned in
`requirements-dev.txt`) is used only by the tests that draw synthetic charts; without it those tests
are skipped. The notebooks need the full `requirements-dev.txt` (adds Jupyter).

| Install | Runs the app | Runs every test that can run on a fresh copy | Runs the notebooks |
|---|---|---|---|
| `requirements.txt` only | yes | no (synthetic chart tests skipped) | no |
| `requirements.txt` + `matplotlib==3.11.2` (commands above) | yes | yes | no |
| `requirements-dev.txt` (`pip install -r requirements-dev.txt`; includes `requirements.txt`) | yes | yes | yes |

On Windows, installing
Jupyter can fail with "No such file or directory" if the project folder path is long, because of the
260-character path limit: clone the project into a short path (for example `C:\fyp-cvd`) or enable
Windows long path support.

### Frontend (Windows and Linux)

```bash
cd frontend
npm ci
cd ..
```

`npm ci` installs the exact versions in `package-lock.json` (`npm install` also works).

## Running the application

Use two terminals, both starting in the repository root.

**Terminal 1, backend** (FastAPI on port 8000; interactive API documentation at
http://localhost:8000/docs):

```powershell
cd backend
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

On Linux use `.venv/bin/python` instead of `.venv\Scripts\python`.

**Terminal 2, frontend** (Next.js on port 3000):

```bash
cd frontend
npm run dev
```

Open http://localhost:3000. The footer should show **"Server status: Online"**. The health check of the
backend is http://localhost:8000/api/health.

For a production build of the frontend, run `npm run build` and then `npm start` (also port 3000).

### Ports and configuration

| Setting | Default | How to change |
|---|---|---|
| Backend port | 8000 | `--port` option of uvicorn |
| Frontend port | 3000 | `npm run dev -- -p 3001` (or `npm start -- -p 3001`) |
| Backend address used by the frontend | `http://localhost:8000` | `NEXT_PUBLIC_API_URL` in `frontend/.env.local` (for a production build, set it before `npm run build`) |
| Frontend origins allowed by the backend | `http://localhost:3000` | `CORS_ORIGINS` environment variable (comma-separated) |
| Database | SQLite file `backend/cvd_assist.db`, created on first start | `DATABASE_URL` environment variable |

If a port is changed, the other side must be told: for example, a frontend on port 3001 needs
`CORS_ORIGINS=http://localhost:3001` for the backend.

## Tests

Backend tests use pytest. Each test has an ID (for example TC-CI-01) that maps to the test table in
the report. Run them from the `backend` folder:

```powershell
cd backend
.venv\Scripts\python -m pytest -q                       # normal run
.venv\Scripts\python -m pytest -q -m slow               # the slow, full-size variants only
.venv\Scripts\python -m pytest -q -m "slow or not slow" # everything
```

Expected results on a fresh copy with matplotlib installed as above: the normal run gives
**170 passed, 1 skipped, 3 deselected**. The skipped test re-extracts the Machado matrices from the
authors' downloaded web page, which is kept only on the developer's machine because the page states no
licence; the committed matrices are still checked by the other tests (including their SHA-256). On the
developer's machine, where that page exists, the normal run gives 171 passed, 3 deselected. Without
matplotlib, the synthetic chart tests are also skipped. The timings recorded for this README are in the
section "Verification of these instructions" below.

**Test dependencies in full.** The suite has 174 test cases (171 normal + 3 slow). To run them you need
`requirements.txt` (includes pytest and httpx) plus matplotlib, or simply `requirements-dev.txt`.
One case, TC-CV-02, also needs the authors' Machado web page in `backend/data/machado2009/raw/`, which
is not distributed (no licence), so on a fresh copy it is always skipped. The all-variants run on a
fresh copy therefore gives **173 passed, 1 skipped** (measured on 15 December 2026 on a copy made from
the repository, with `requirements.txt` + matplotlib).

Frontend checks (there are no frontend unit tests; the frontend is checked with manual test
checklists):

```bash
cd frontend
npm run lint
npm run build        # must come before tsc on a fresh copy (see below)
npx tsc --noEmit
```

**Why the order matters.** Next.js generates some TypeScript type definitions (for example the
`LayoutProps` type used in `src/app/layout.tsx`) into the `.next/` folder when it builds or starts the
development server. That folder is not part of the repository. On a fresh copy, `npx tsc --noEmit`
run before any build fails with `error TS2304: Cannot find name 'LayoutProps'`; after `npm run build`
(or one `npm run dev`) it passes. This is not a code error. `npm run build` itself also checks all
types.

## Folder structure

```
backend/
  app/            FastAPI application: api/ (routes), services/ (colour identification, clothing,
                  charts, screening, CVD simulation), db/ (SQLAlchemy models and session)
  data/           Colour names, simulation matrices, palette and test data, each with a SOURCE.md
  scripts/        Scripts that build the colour dataset, extract the matrices and write the test report
  tests/          pytest tests
frontend/
  src/app/        Next.js pages (home, color-id, clothing, chart-check, screening, dashboard)
  src/components/ User interface components
  src/lib/        API client, image preparation, browser-only profile and name storage
docs/
  test-report.csv   Test table (ID, input, expected, actual, status), generated by scripts/test_report.py
  labelling/        Labelling instructions and templates for the evaluation set
notebooks/        Experiments (K selection, confusion threshold)
```

## Data sources and licences

| Data | Source | Licence / use |
|---|---|---|
| Colour names | XKCD colour survey, https://xkcd.com/color/rgb.txt (949 names) | CC0 1.0 (public domain). Cleaned to 906 names; every change is listed in `backend/data/xkcd/cleaning_decisions.csv`. |
| CVD simulation matrices | Machado, G. M., Oliveira, M. M. and Fernandes, L. A. F. (2009) "A Physiologically-based Model for Simulation of Color Vision Deficiency", *IEEE Transactions on Visualization and Computer Graphics*, 15(6), pp. 1291-1298. Matrices from the authors' page. | The page states no licence. Only the extracted numbers are committed, with the citation; the downloaded page is not redistributed. |
| Colour-blind-safe palette | Okabe, M. and Ito, K., "Color Universal Design (CUD): How to make figures and presentations that are friendly to Colorblind people", https://jfly.uni-koeln.de/color/ | The page states no licence. Only the eight RGB values are committed, with the citation; the page and figure are not redistributed. |
| CIEDE2000 test data | Sharma, G., Wu, W. and Dalal, E. N. (2005) "The CIEDE2000 color-difference formula: Implementation notes, supplementary test data, and mathematical observations", *Color Research & Application*, 30(1), pp. 21-30. | Published test data, used only to test the CIEDE2000 implementation, with the citation. |

Each data folder in `backend/data/` has a `SOURCE.md` with the download date, the SHA-256 checksum
and how the values were obtained. The checksums are verified by the tests.

**Fonts.** The user interface uses the **Geist** and **Geist Mono** typefaces by Vercel
(https://github.com/vercel/geist-font), licensed under the **SIL Open Font License, Version 1.1**
(licence text: https://github.com/vercel/geist-font/blob/main/OFL.txt). The font files are not stored
in this repository: `next/font/google` downloads them from Google Fonts during `npm run build` (or
`npm run dev`) and serves them with the application, so building needs access to Google Fonts.

## Privacy design

- **Images are processed in memory and never stored.** They are not written to disk or to the database,
  and the backend reads uploads as a raw request body to avoid temporary files.
- Results are saved **only when the user clicks "Save this result to my dashboard"**. The database
  stores result data only (colour names, codes, percentages, flagged pairs, the screening outcome
  sentence); never images, simulated views or file names.
- There are no accounts. Saved results are linked to an anonymous random ID kept in the browser. The
  optional welcome name and the colour vision profile are stored only in the browser and are never sent
  to the server.
- A privacy notice is shown before every upload.

## Known limitations

The main limitations are:

- The screening is short, runs on uncalibrated screens and is not a diagnosis; it cannot separate
  protan from deutan (measured), so it reports a possible red-green or blue-yellow tendency only.
- CVD simulation is shown at full severity (dichromacy) only; milder forms are not simulated.
- The chart check can miss 1-pixel lines and line charts saved as JPEG; gradient charts receive
  approximate colours.
- Clothing suggestions are a documented rule set, not proven fashion advice; garment detection was
  tested on synthetic images.
- The evaluation set is small, and user testing with people who have CVD depends on ethics approval.

## Test images

My own test photos are **not included** in the repository (privacy; they stay in the
git-ignored folder `backend/data/photos_local/`). All automated tests use synthetic images generated by the tests themselves, so the test suite runs
without the photos.

## Verification of these instructions

These instructions were followed on a fresh clone of the repository on 9 December 2026 (Windows 11,
Python 3.12.2, Node.js 24.12.0, npm 11.6.2). Ports 8010 and 3010 were used because 8000 and 3000 were
busy, configured as described under "Ports and configuration".

| Step | Result | Time |
|---|---|---|
| Create the virtual environment, install `requirements.txt` and matplotlib | Installed; `pip check`: no broken requirements | 189 s |
| `npm ci` | Installed | 65 s |
| `npm run lint` | No problems | |
| `npm run build` | Compiled; 7 routes generated | 36 s |
| `npx tsc --noEmit` (after the build) | No errors | |
| `pytest -q` (normal run) | 170 passed, 1 skipped, 3 deselected | 175 s |
| `pytest -q -m slow` | 3 passed, 171 deselected | 197 s (run at the same time as the build) |
| Backend started; `GET /api/health` | `200 {"status":"ok","version":"0.1.0","database":"ok"}`; database file created | |
| Frontend started; home page and dashboard | 200; footer shows "Server status: Online" | |

Times depend on the computer and the network.
