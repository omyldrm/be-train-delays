# be-train-delays

Analysing and predicting Belgian train delays with Infrabel open data: stop-level punctuality since 2014, EDA, and a delay-prediction model.

> **Status:** v0.2.0 — monthly data can be downloaded, checked and cleaned (first version). Next: explain why 7.2% of the arrival delays don't match the timestamps.

## Why

Every Belgian commuter knows the feeling: *"Will my train be late today?"* Infrabel, the manager of the Belgian rail network, publishes the planned and actual time of every passenger train at every stop. This project uses that data to find out **when, where and why** trains are late, and later to **predict** delays.

## First findings

### One month

From November 2026 (1,965,362 stop events, 101,916 train runs, SNCB/NMBS only):

- **90.7%** of arrivals were punctual (less than 6 minutes late)
- **7.2%** of arrivals have a delay that doesn't match the planned and actual times. Cause not known yet

Details: [`notebooks/02_monthly_data.ipynb`](notebooks/02_monthly_data.ipynb)

### One day

From one day of data (Friday 11 December 2026, 78,254 stop events, 3,886 trains):

- **91.8%** of arrivals were punctual (less than 6 minutes late, Infrabel's definition)
- **Median delay 40 s**, mean 125 s: most trains are close to schedule, and a few large delays pull the average up
- **Large early arrivals come from timetable slack**, not fast trains: the most extreme case (19.5 min early) was a night train skipping 18 minutes of buffer
- **Data quality:** the delay column doesn't always match the planned and actual times, and international trains have no first or last stop in Belgium

Details: [`notebooks/01_first_look.ipynb`](notebooks/01_first_look.ipynb)

## Data

| Dataset | What | Link |
|---|---|---|
| Raw punctuality data D-1 | every passenger train at every stop, yesterday | [Infrabel Open Data](https://opendata.infrabel.be/explore/dataset/ruwe-gegevens-van-stiptheid-d-1/) |
| Monthly raw punctuality files | the same, one file per month since 2014 | [Infrabel Open Data](https://opendata.infrabel.be/explore/dataset/stiptheid-gegevens-maandelijksebestanden/) |

- One row = one train at one stop, with planned vs. actual arrival and departure times
- Delays are in seconds (negative = early)
- **Data is not included in this repo.** Download it with the script below.

Column meanings, keys and known quirks: [`docs/data-model.md`](docs/data-model.md)

## Getting started

Requires Python 3.13.

```bash
git clone https://github.com/omyldrm/be-train-delays.git
cd be-train-delays

python -m venv .venv
source .venv/Scripts/activate      # Windows (Git Bash)
# source .venv/bin/activate        # macOS / Linux

pip install -r requirements.txt

# download a month (about 340 MB) and clean it
python src/download_monthly.py --months 2026-11 2026-11
python src/clean.py
```

Then open `notebooks/02_monthly_data.ipynb` in Jupyter or PyCharm.

`01_first_look.ipynb` uses the D-1 file instead: download the CSV from the link above and save it as `data/raw/ruwe-gegevens-van-stiptheid-d-1.csv`.

## Project structure

```
be-train-delays/
├── data/                      # not in git
│   ├── raw/                   # downloaded files
│   └── clean/                 # one Parquet file per month
├── docs/
│   ├── data-model.md          # columns, ERD, rules, verification status
│   └── devlog.md              # what I did, decided and learned, per session
├── notebooks/
│   ├── 01_first_look.ipynb    # one day of data
│   └── 02_monthly_data.ipynb  # one month: structure, formats, delay check
├── src/
│   ├── columns.py             # raw column names -> short English names
│   ├── download_monthly.py    # list, download and check monthly files
│   ├── clean.py               # raw CSV -> tidy Parquet
│   └── explore_raw.py         # quick profile of any raw file
└── requirements.txt
```

## Roadmap

- [x] **v0.1 — First look:** understand the raw data, document columns and quality issues
- [x] **v0.2 — Monthly data:** download script for 2014–now, column check
- [ ] **Cleaning:** one tidy dataset with parsed timestamps, recomputed delays, late flag *(first version works, delay mismatch open)*
- [ ] **EDA:** punctuality by hour, weekday, month, train type, station; delay build-up along a journey
- [ ] **Enrichment:** weather and Belgian holidays
- [ ] **Model:** predict whether a train arrives ≥ 6 min late (LightGBM, time-based validation)
- [ ] **Demo:** Streamlit app to explore a station or train

## How I work

- `main` is stable; work happens on `dev` and `feature/*` branches, merged through pull requests
- Every session is logged in [`docs/devlog.md`](docs/devlog.md)
- Assumptions about the data are tracked as ✅ / ❓ / ❌ in [`docs/data-model.md`](docs/data-model.md)

## Licence

Code: [MIT](LICENSE). Data: Infrabel Open Data, free to reuse.

## Author

**Omer Yildirim** — Applied Computer Science (AI), Karel de Grote University College, Antwerp
[github.com/omyldrm](https://github.com/omyldrm)