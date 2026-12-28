# Dev log

One entry per work session, newest on top.

<!--
Template

## YYYY-MM-DD: short title

**Did**
-

**Found / learned**
-

**Decisions**
-

**Problems**
-

**Next**
-

**Commits:**
-->

## 2026-12-28: First monthly file and cleaning script

**Did**
- Downloaded the first monthly file, November 2026 (337.4 MB), and compared its columns with the D-1 export using `--check`
- Added `notebooks/02_monthly_data.ipynb`: columns, date and time formats, completeness, new columns and delay mismatches
- Added `src/clean.py`: parses timestamps, recomputes delays, adds a late flag and stop order, and saves one Parquet file per month
- Updated the README (setup steps, structure, roadmap) and the data model

**Found / learned**
- The monthly file has 22 columns, not the 20 in the dataset metadata. New: `CIRC_TYP`, `OP1_COD` and `THOP1_COD`
- All 18 D-1 columns are in the monthly file, plus `PTCAR_NO` (stop ID)
- November 2026 is complete: 30 days, 1,996,546 rows
- After cleaning (SNCB/NMBS only): 1,965,362 rows and 101,916 train runs
- 90.7% of arrivals punctual (< 6 min), using the recomputed delay
- The delay column differs from the times on 7.20% of arrivals, so train 453 at EKEREN was not a one-off

**Decisions**
- Save each month as Parquet: smaller (49.5 MB instead of 337.4 MB) and dates keep their type
- Keep Infrabel's delay column next to the recomputed one until the mismatch is explained
- A first stop has no arrival, so its late flag is empty, not "on time"
- Skip the three new columns in the clean data for now

**Problems**
- `ModuleNotFoundError: No module named 'pandas'`: the venv wasn't active. Fixed with `source .venv/Scripts/activate`

**Next**
- Find out why the delays differ and choose which one `is_late` uses
- Find out what `CIRC_TYP` means
- Download more months

## 2026-12-17: Open questions answered

**Did**
- Ran the open-question cells in `01_first_look.ipynb` and wrote an answer under each one
- Rewrote the Findings cell and updated the verification table in `docs/data-model.md`

**Found / learned**
- 91.8% of arrivals punctual (< 6 min); 90.4% at each train's last stop
- 3 operators: SNCB/NMBS (98.7% of rows), THI-FACT (likely Eurostar ex-Thalys) and EURSLEEPER (night train to Prague)
- (date, train, stop) is not quite unique: one train passes WEZEMAAL twice, so the key needs the planned time
- 308 trains have no first stop and 313 no last stop, mostly international trains starting or ending abroad
- Missing directions only affect `P` and `EXTRA` trains
- The 19.5-min-early arrival was a night train skipping 18 minutes of timetable slack: large early values reflect slack, not speed
- The delay column doesn't always match the times (train 453 at EKEREN: +104 s by the times, −856 s in the column)

**Decisions**
- Focus on SNCB/NMBS trains for domestic punctuality
- Add the planned time to the stop-event key

**Next**
- Download several months and confirm the monthly columns with `--check`
- Recompute delays from the times and count mismatches
- Write the cleaning script

**Commits:**

## 2026-12-17: First-look findings and data model

**Did**
- Wrote the findings section of `notebooks/01_first_look.ipynb`
- Rewrote `docs/data-model.md` around the real export: column dictionary (Dutch → short English names), ERD and verification table
- Added notebook cells answering the open questions (punctual share, key uniqueness, first/last stops, operators, earliest arrival, missing directions)
- Added `src/columns.py` (one mapping for both naming styles) and `src/download_monthly.py` (list, download and column check for monthly files)

**Found / learned**
- The export uses Dutch column labels, not the short codes I expected, and has no stop ID: stops are identified by name only
- Delay = actual − planned, in seconds (checked by hand on two rows)
- Trains cross midnight, so timestamps must come from each event's own date + time columns
- The monthly files (since Jan 2014) have the same structure as D-1 but use short codes (`DELAY_ARR`) instead of Dutch labels, and add a stop ID (`PTCAR_NO`)

**Decisions**
- Use short English column names in code after cleaning, with the mapping documented in `data-model.md`
- Report the median and the share of punctual trains, not the mean: delays are strongly right-skewed
- Use the monthly files for all further analysis: more history, and they include a stop ID

**Next**
- Run the open-question cells and write the answers into the findings

**Commits:**

## 2026-12-14: First look at the raw data

**Did**
- Downloaded the D-1 file (trains of Friday 11 Dec 2026) from the Infrabel portal
- Created `notebooks/01_first_look.ipynb`: shape, sample rows, columns and types, missing values, duplicates, unique values, arrival-delay statistics

**Found / learned**
- One day = 78,254 rows: 3,886 train numbers, 104 relations, 611 stops
- About 4.6% of arrival and departure values are missing, consistent with first and last stops of each journey
- Median arrival delay 40 s, mean 125 s; earliest −19.5 min, latest +2 h 06 min

**Problems**
- `FileNotFoundError` on the first load: the notebook runs from `notebooks/`, so the path needs `../data/raw/`
- Column names turned out to be Dutch, so code written for `DELAY_ARR`-style names did not apply

**Next**
- Write up the findings and update the data model

**Commits:** `eb77f38` Add first-look notebook and data setup instructions

## 2026-12-13: Project setup

**Did**
- Chose the project: analysing and predicting Belgian train delays with Infrabel open data
- Created the public GitHub repo `omyldrm/be-train-delays` (README, Python `.gitignore`, MIT licence)
- Set up branches: `main` (stable) ← `dev` (work in progress) ← `feature/*`
- Protected `main` with a ruleset (pull request required, no force push, no deletion) and `dev` (no force push, no deletion)
- Created a project venv with Python 3.13 on Windows; `requirements.txt` with pandas and requests
- Ignored `data/`, `.env` and PyCharm's `.idea/`; added `.gitattributes` for consistent line endings

**Decisions**
- Raw data is not committed: it is large and changes daily, and anyone can re-download it
- One venv per project, so `requirements.txt` only lists what this project uses
- SHA-1 repo: SHA-256 is still a preview and not supported by all tools
- Add libraries only when first used (no scikit-learn or TensorFlow yet)

**Problems**
- `.idea/` was committed by accident; removed with `git rm -r --cached` and amended the commit
- `.venv/bin/activate` doesn't exist on Windows; the right path is `.venv/Scripts/activate`

**Next**
- Explore the raw data in a first-look notebook