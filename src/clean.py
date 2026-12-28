"""Clean Infrabel's monthly files: one tidy Parquet file per month.

For every month:
  1. read the raw CSV as text and rename the columns (src/columns.py)
  2. drop identical rows and keep the domestic operator (SNCB/NMBS)
  3. combine each date + time pair into one timestamp
  4. recompute the delays from those timestamps
  5. add is_late (>= 6 min, Infrabel's definition) and stop_seq (1st, 2nd, ... stop)

Usage (from the project root):
  python src/clean.py                              # every downloaded month
  python src/clean.py --months 2026-11             # one or more months
  python src/clean.py --all-operators              # keep international trains too
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from columns import COLUMNS, short_name, to_short_names  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "monthly"
CLEAN_DIR = ROOT / "data" / "clean"

LATE_THRESHOLD_S = 360  # punctual = less than 6 minutes late
DOMESTIC_OPERATOR = "SNCB/NMBS"
DATE_FORMATS = ["%Y-%m-%d", "%d%b%Y", "%d/%m/%Y"]  # 2026-11-01, 01NOV2026, 01/11/2026
EVENTS = ["planned_arr", "actual_arr", "planned_dep", "actual_dep"]

KEEP = [
    "departure_date", "train_no", "relation", "direction", "operator",
    "stop_id", "stop_name", "stop_seq", "line_arr", "line_dep",
    "planned_arr", "actual_arr", "delay_arr_s", "delay_arr_calc_s",
    "planned_dep", "actual_dep", "delay_dep_s", "delay_dep_calc_s",
    "is_late",
]


def read_raw(path: Path) -> pd.DataFrame:
    """Read one monthly file as text, with short column names."""
    sep = ";"
    header = pd.read_csv(path, sep=sep, nrows=0, encoding="utf-8-sig").columns
    if len(header) == 1:  # everything ended up in one column: wrong separator
        sep = ","
        header = pd.read_csv(path, sep=sep, nrows=0, encoding="utf-8-sig").columns

    known = [c for c in header if short_name(c)]
    skipped = [c for c in header if not short_name(c)]
    if skipped:
        print(f"  not in columns.py, skipped: {skipped}")
    df = to_short_names(pd.read_csv(path, sep=sep, usecols=known, dtype=str, encoding="utf-8-sig"))

    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        sys.exit(f"{path.name} misses columns: {missing}")
    return df


def parse_dates(s: pd.Series) -> pd.Series:
    """Text to dates. Parses each unique value once, which is much faster."""
    unique = s.dropna().unique()
    for fmt in DATE_FORMATS:
        parsed = pd.to_datetime(pd.Series(unique, index=unique), format=fmt, errors="coerce")
        if parsed.notna().all():
            return pd.to_datetime(s.map(parsed.to_dict()))
    sys.exit(f"Unknown date format in {s.name}, e.g. {unique[:3]}. Add it to DATE_FORMATS.")


def parse_times(s: pd.Series) -> pd.Series:
    """Text like 23:59:23 to a duration since midnight."""
    unique = s.dropna().unique()
    parsed = pd.to_timedelta(pd.Series(unique, index=unique), errors="coerce")
    if parsed.isna().any():
        sys.exit(f"Unknown time format in {s.name}, e.g. {parsed[parsed.isna()].index[0]!r}")
    return pd.to_timedelta(s.map(parsed.to_dict()))


def clean(df: pd.DataFrame, all_operators: bool = False) -> pd.DataFrame:
    df = df.drop_duplicates()
    if not all_operators:
        df = df[df["operator"] == DOMESTIC_OPERATOR]
        if df.empty:
            sys.exit(f"No rows for operator {DOMESTIC_OPERATOR!r}. Check the operator column.")
    df = df.copy()

    # Trains cross midnight, so every event uses its own date + time.
    for event in EVENTS:
        df[event] = parse_dates(df[f"{event}_date"]) + parse_times(df[f"{event}_time"])
    df["departure_date"] = parse_dates(df["departure_date"])
    df["train_no"] = pd.to_numeric(df["train_no"]).astype("Int64")

    # Keep Infrabel's own delay next to ours, so the two can be compared.
    for side in ("arr", "dep"):
        df[f"delay_{side}_s"] = pd.to_numeric(df[f"delay_{side}_s"])
        df[f"delay_{side}_calc_s"] = (df[f"actual_{side}"] - df[f"planned_{side}"]).dt.total_seconds()

    # No arrival (first stop) = unknown, not "on time".
    late = (df["delay_arr_calc_s"] >= LATE_THRESHOLD_S).astype("boolean")
    df["is_late"] = late.mask(df["delay_arr_calc_s"].isna())

    # Order the stops of each train run by planned time.
    run = ["departure_date", "train_no"]
    df["_order"] = df["planned_arr"].fillna(df["planned_dep"])
    df = df.sort_values(run + ["_order"], kind="stable")
    df["stop_seq"] = df.groupby(run).cumcount() + 1

    return df[KEEP].reset_index(drop=True)


def report(raw_rows: int, df: pd.DataFrame) -> None:
    both = df[["delay_arr_s", "delay_arr_calc_s"]].dropna()
    mismatch = ((both["delay_arr_s"] - both["delay_arr_calc_s"]).abs() > 1).mean()
    print(f"  rows: {raw_rows:,} raw -> {len(df):,} clean")
    print(f"  days: {df['departure_date'].nunique()}, "
          f"train runs: {df.groupby(['departure_date', 'train_no']).ngroups:,}")
    print(f"  punctual arrivals (< 6 min): {1 - df['is_late'].mean():.1%}")
    print(f"  delay column differs from the times: {mismatch:.2%} of arrivals")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--months", nargs="+", metavar="YYYY-MM", help="default: every downloaded month")
    p.add_argument("--all-operators", action="store_true", help="keep international trains too")
    args = p.parse_args()

    files = {f.stem.removeprefix("punctuality_"): f for f in sorted(RAW_DIR.glob("punctuality_*"))
             if f.suffix in {".csv", ".zip"}}
    months = args.months or list(files)
    if not months:
        sys.exit("No monthly files yet. Run src/download_monthly.py first.")

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    for month in months:
        if month not in files:
            print(f"{month}: not downloaded, skipped")
            continue
        print(f"{month}: cleaning...")
        raw = read_raw(files[month])
        df = clean(raw, args.all_operators)
        report(len(raw), df)
        out = CLEAN_DIR / f"punctuality_{month}.parquet"
        df.to_parquet(out, index=False)
        print(f"  saved {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
