# be-train-delays
 
Analysing and predicting Belgian train delays with Infrabel open data: stop-level punctuality since 2014, EDA, and a delay-prediction model.
 
> **Status:** v0.1.0 — first look at the raw data is done. Next: loading months of history.
 
## Why
 
Every Belgian commuter knows the feeling: *"Will my train be late today?"* Infrabel, the manager of the Belgian rail network, publishes the planned and actual time of every passenger train at every stop. This project uses that data to find out **when, where and why** trains are late, and later to **predict** delays.
 
## First findings
 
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
 
python explore.py                  # downloads the D-1 data to data/raw/ and prints a summary
```
 
Then open `notebooks/01_first_look.ipynb` in Jupyter or PyCharm.
 
## Project structure
 
```
be-train-delays/
├── data/raw/            # downloaded data (git-ignored)
├── docs/
│   ├── data-model.md    # columns, ERD, rules, verification status
│   └── devlog.md        # what I did, decided and learned, per session
├── notebooks/
│   └── 01_first_look.ipynb
├── explore.py           # download + quick inspection of the D-1 data
└── requirements.txt
```
 
## Roadmap
 
- [x] **v0.1 — First look:** understand the raw data, document columns and quality issues
- [ ] **Monthly data:** download script for 2014–now, column check
- [ ] **Cleaning:** one tidy dataset with parsed timestamps, recomputed delays, late flag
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
 
