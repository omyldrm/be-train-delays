# Data model: Infrabel punctuality data

## Source datasets

| Dataset (Infrabel Open Data) | Portal ID | Grain | Status |
|---|---|---|---|
| Raw punctuality data D-1 | `ruwe-gegevens-van-stiptheid-d-1` | 1 row = 1 train at 1 stop, yesterday | ✅ explored in `notebooks/01_first_look.ipynb` |
| Monthly raw punctuality files | `stiptheid-gegevens-maandelijksebestanden` | same, 1 CSV per month since Jan 2014 | same structure as D-1, but short-code column names and 4 extra columns: `PTCAR_NO` (stop ID), `CIRC_TYP`, `OP1_COD`, `THOP1_COD` |
| Operational points of the network | `operationele-punten-van-het-netwerk` | 1 row = 1 station/junction, with coordinates | later: for maps |

The punctuality export is **one flat table**: each row is a stop event, and train, relation and operator details repeat on every row. The ERD below is the logical model hidden inside it.

## Columns

Short English names are what the code uses after cleaning. The mapping lives in `src/columns.py`.

| # | D-1 column (Dutch label) | Monthly column (code) | Short name | Type in CSV | Example | Notes |
|---|---|---|---|---|---|---|
| 0 | Datum van vertrek | `DATDEP` | `departure_date` | text | `2026-12-11` | date of the train run; one value per file |
| 1 | Treinnummer | `TRAIN_NO` | `train_no` | int | `521` | reused every day |
| 2 | Relatie | `RELATION` | `relation` | text | `IC 01`, `S1-2`, `P` | 104 values on one day |
| 3 | Spoorwegoperatoren | `TRAIN_SERV` | `operator` | text | `SNCB/NMBS` | `SNCB/NMBS`, `THI-FACT`, `EURSLEEPER` |
| – | *(not in D-1)* | `PTCAR_NO` | `stop_id` | text | | stop ID; only in monthly files |
| 4 | Spoorlijn van vertrek | `LINE_NO_DEP` | `line_dep` | text | `36`, `96N`, `0/1` | not numeric |
| 5 | Uur van reële aankomst | `REAL_TIME_ARR` | `actual_arr_time` | text | `23:59:23` | to the second |
| 6 | Uur van reële vertrek | `REAL_TIME_DEP` | `actual_dep_time` | text | `00:01:27` | |
| 7 | Uur van geplande aankomst | `PLANNED_TIME_ARR` | `planned_arr_time` | text | `00:00:00` | nearly always whole minutes |
| 8 | Uur van geplande vertrek | `PLANNED_TIME_DEP` | `planned_dep_time` | text | `00:01:00` | whole minutes |
| 9 | Vertraging bij aankomst | `DELAY_ARR` | `delay_arr_s` | float | `-37.0` | seconds; float only because of NaN |
| 10 | Vertraging bij vertrek | `DELAY_DEP` | `delay_dep_s` | float | `27.0` | seconds |
| 11 | Richting van de relatie | `RELATION_DIRECTION` | `direction` | text | `IC 01: OOSTENDE -> EUPEN` | always empty for `P` and `EXTRA` |
| 12 | Naam van de halte | `PTCAR_LG_NM_NL` | `stop_name` | text | `WAREMME` | 611 values; the only stop identifier in D-1 |
| 13 | Spoorlijn van aankomst | `LINE_NO_ARR` | `line_arr` | text | `36N` | |
| 14 | Datum van geplande aankomst | `PLANNED_DATE_ARR` | `planned_arr_date` | text | `2026-12-12` | can be the day after `departure_date` |
| 15 | Datum van geplande vertrek | `PLANNED_DATE_DEP` | `planned_dep_date` | text | `2026-12-12` | |
| 16 | Datum van reële aankomst | `REAL_DATE_ARR` | `actual_arr_date` | text | `2026-12-11` | |
| 17 | Datum van reële vertrek | `REAL_DATE_DEP` | `actual_dep_date` | text | `2026-12-12` | |
| – | *(not in D-1)* | `CIRC_TYP`, `OP1_COD`, `THOP1_COD` | – | text | | only in monthly files, meaning not documented; skipped by `src/clean.py`, see `02_monthly_data` |

## ERD

```mermaid
erDiagram
    OPERATOR ||--o{ TRAIN_RUN : operates
    RELATION ||--o{ TRAIN_RUN : "scheduled as"
    TRAIN_RUN ||--|{ STOP_EVENT : "stops at"
    STOP ||--o{ STOP_EVENT : "location of"
    LINE ||--o{ STOP_EVENT : "arrives / departs via"
    STOP |o--o| OPERATIONAL_POINT : "stop_id = ptcarid (to verify)"

    TRAIN_RUN {
        date departure_date PK "Datum van vertrek"
        int train_no PK "Treinnummer"
        string relation FK "Relatie"
        string operator FK "Spoorwegoperatoren"
        string direction "Richting van de relatie"
    }
    STOP_EVENT {
        date departure_date PK, FK
        int train_no PK, FK
        string stop_name PK, FK "Naam van de halte"
        date planned_arr_date
        time planned_arr_time
        date actual_arr_date
        time actual_arr_time
        float delay_arr_s "actual - planned, seconds"
        date planned_dep_date
        time planned_dep_time
        date actual_dep_date
        time actual_dep_time
        float delay_dep_s "actual - planned, seconds"
        string line_arr FK
        string line_dep FK
    }
    STOP {
        string stop_id PK "PTCAR_NO, monthly files only"
        string stop_name "e.g. ANTWERPEN-CENTRAAL"
    }
    RELATION {
        string relation PK "e.g. IC 01, S1-2, P"
        string train_type "derived: IC, S, L, P, ..."
    }
    OPERATOR {
        string operator PK "e.g. SNCB/NMBS"
    }
    LINE {
        string line_no PK "e.g. 36, 96N, 0/1"
    }
    OPERATIONAL_POINT {
        string ptcarid PK
        string name
        geo geo_point
    }
```

## Rules

- **Train run** = (`departure_date`, `train_no`). Train numbers repeat every day.
- **Stop event** = (`departure_date`, `train_no`, `stop_name`, planned time). Without the planned time there was 1 duplicate: a train passing the same stop twice.
- **Delay** = actual − planned, in seconds. Negative = early. Not always consistent with the time columns (see verification table).
- **Large early values** mostly mean slack in the timetable at stops a train passes through, not a fast train.
- **Punctual** = arrival delay < 360 s (6 min), Infrabel's definition.
- **First stop:** no arrival columns. **Last stop:** no departure columns. Trains that start or end abroad have no such row.
- **Overnight trains:** a planned or actual date can be the day after `departure_date`. Always build timestamps from the `*_date` + `*_time` pair of the same event.

## Verification status

✅ checked in real data · ❓ not yet checked · ❌ assumption turned out wrong

| Item | Status | Evidence / notes |
|---|---|---|
| Column names | ✅ | 18 Dutch labels, listed above (`01_first_look`) |
| Short codes like `DELAY_ARR` | ✅ | used by the monthly files (dataset metadata); the D-1 export uses Dutch labels |
| Stop ID column | ✅ / ❌ | `PTCAR_NO` exists in the monthly files; missing from the D-1 export |
| Date / time formats | ✅ | `YYYY-MM-DD`, `HH:MM:SS`; planned times nearly always whole minutes (exception: 19:00:37) |
| Delay unit and sign | ✅ | seconds, actual − planned (checked by hand on several rows) |
| Delay column matches the time columns | ❌ | train 453 at EKEREN: times give +104 s, column says −856 s. In Nov 2026, 7.20% of arrivals differ; cause not known yet |
| Trains cross midnight | ✅ | one `departure_date`, planned dates span 11–12 Dec |
| Fully duplicated rows | ✅ | 0 |
| Missing arrivals = first stops | ✅ | max. 1 row without arrival and 1 without departure per train; no row lacks both |
| Stop-event key unique | ❌ | 1 duplicate (train 1721 twice at WEZEMAAL); add the planned time to the key |
| Every run has a first and last stop | ❌ | 308 trains without first stop, 313 without last stop; mostly international (`EURST`, `INT`, `IC 33`, `S41-1`). Domestic cases (`L 41`, `L 42`) unexplained |
| Missing direction | ✅ | only relations `P` and `EXTRA`, 100% of their rows |
| The 3 operators | ✅ | SNCB/NMBS 3,814 trains, THI-FACT 70, EURSLEEPER 2 |
| Monthly files have the same columns | ✅ | checked on Nov 2026: all 18 D-1 columns + `PTCAR_NO`, and 3 undocumented ones: `CIRC_TYP`, `OP1_COD`, `THOP1_COD` |
| `stop_id` joins to operational points | ❓ | `PTCAR_NO` = `ptcarid`? check % matched |