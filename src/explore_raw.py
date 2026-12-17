"""Profile a raw Infrabel punctuality CSV: structure, quality and delays.

Usage:
  python explore_raw.py                                   # default file
  python explore_raw.py data/raw/punctuality_d-1.csv      # any file
  python explore_raw.py --save                            # also write reports/raw_profile_<date>.txt

Column names differ per export (Dutch labels vs. codes), so the key columns
are detected by keyword. If detection picks the wrong one, set it in COLUMNS.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd

DEFAULT_FILE = Path("data/raw/ruwe-gegevens-van-stiptheid-d-1.csv")
LATE_THRESHOLD_S = 360  # Infrabel: punctual = less than 6 minutes late

# Set a value to force a column name, e.g. "delay_arr": "Vertraging bij aankomst".
# Leave None to auto-detect.
COLUMNS: dict[str, str | None] = {
    "delay_arr": None,
    "delay_dep": None,
    "train_no": None,
    "station": None,
    "relation": None,
    "date": None,
}

# Each role: list of keyword groups; a column matches a group if it contains ALL its words.
KEYWORDS: dict[str, list[list[str]]] = {
    "delay_arr": [["vertraging", "aankomst"], ["delay", "arr"], ["retard", "arriv"]],
    "delay_dep": [["vertraging", "vertrek"], ["delay", "dep"], ["retard", "dép"], ["retard", "dep"]],
    "train_no": [["treinnummer"], ["trein", "nummer"], ["train_no"], ["train", "num"], ["numéro", "train"]],
    "station": [["halte"], ["stopplaats"], ["station"], ["ptcar", "nm"], ["ptcar_lg"], ["gare"]],
    "relation": [["relatie"], ["relation"]],
    "date": [["datum", "vertrek"], ["datdep"], ["datum"], ["date"]],
}


# ---------- helpers ----------

class Tee:
    """Write to several streams at once (console + report file)."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for s in self.streams:
            s.write(text)

    def flush(self):
        for s in self.streams:
            s.flush()


def section(title: str) -> None:
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


def fmt_seconds(s: float) -> str:
    sign = "-" if s < 0 else ""
    m, sec = divmod(int(round(abs(s))), 60)
    h, m = divmod(m, 60)
    return f"{sign}{h}h {m:02d}m {sec:02d}s" if h else f"{sign}{m}m {sec:02d}s"


def sniff_sep(path: Path) -> str:
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        first = f.readline()
    return ";" if first.count(";") > first.count(",") else ","


def detect_columns(columns: list[str]) -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    taken: set[str] = set()
    for role, groups in KEYWORDS.items():
        if COLUMNS.get(role):
            found[role] = COLUMNS[role] if COLUMNS[role] in columns else None
            continue
        match = None
        for words in groups:
            for col in columns:
                low = col.lower()
                if col not in taken and all(w in low for w in words):
                    match = col
                    break
            if match:
                break
        found[role] = match
        if match:
            taken.add(match)
    return found


# ---------- sections ----------

def overview(df: pd.DataFrame, path: Path) -> None:
    section("1. OVERVIEW")
    print(f"File:    {path}  ({path.stat().st_size / 1e6:.1f} MB)")
    print(f"Rows:    {len(df):,}")
    print(f"Columns: {df.shape[1]}")
    print(f"Memory:  {df.memory_usage(deep=True).sum() / 1e6:.1f} MB in pandas")


def column_profile(df: pd.DataFrame) -> None:
    section("2. COLUMNS")
    rows = []
    for col in df.columns:
        s = df[col]
        non_null = s.dropna()
        rows.append({
            "column": col,
            "dtype": str(s.dtype),
            "missing_%": round(s.isna().mean() * 100, 1),
            "unique": s.nunique(),
            "example": str(non_null.iloc[0])[:30] if len(non_null) else "",
        })
    with pd.option_context("display.max_rows", None, "display.width", 200, "display.max_colwidth", 40):
        print(pd.DataFrame(rows).to_string(index=False))


def numeric_summary(df: pd.DataFrame) -> None:
    section("3. NUMERIC COLUMNS")
    num = df.select_dtypes("number")
    if num.empty:
        print("No numeric columns.")
        return
    with pd.option_context("display.width", 200, "display.max_columns", None):
        print(num.describe().T.round(1).to_string())


def text_summary(df: pd.DataFrame, top: int = 5) -> None:
    section(f"4. TEXT COLUMNS (top {top} values)")
    text_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
    for col in text_cols:
        vc = df[col].value_counts(dropna=True).head(top)
        print(f"\n{col}  ({df[col].nunique():,} unique)")
        for value, count in vc.items():
            print(f"  {str(value)[:50]:<50} {count:>8,}  ({count / len(df):.1%})")


def duplicates(df: pd.DataFrame, cols: dict[str, str | None]) -> None:
    section("5. DUPLICATES")
    print(f"Fully identical rows: {df.duplicated().sum():,}")
    key = [cols[r] for r in ("date", "train_no", "station") if cols[r]]
    if len(key) == 3:
        n = df.duplicated(subset=key).sum()
        print(f"Duplicate keys on {key}: {n:,}")
        if n:
            print("Examples:")
            dup = df[df.duplicated(subset=key, keep=False)].sort_values(key).head(6)
            print(dup.to_string())
    else:
        print("Key columns (date, train, station) not all detected; set them in COLUMNS.")


def delay_analysis(df: pd.DataFrame, cols: dict[str, str | None]) -> None:
    section("6. DELAYS")
    col = cols["delay_arr"]
    if not col:
        print("Arrival delay column not detected; set COLUMNS['delay_arr'].")
        return

    d = pd.to_numeric(df[col], errors="coerce")
    valid = d.dropna()
    print(f"Column: {col!r} (seconds)")
    print(f"Arrivals with a value: {len(valid):,} of {len(df):,} rows "
          f"({len(df) - len(valid):,} missing: usually first stops)")
    if valid.empty:
        return

    print(f"\nMedian: {fmt_seconds(valid.median())}   Mean: {fmt_seconds(valid.mean())}")
    for q in (0.05, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99):
        print(f"  p{int(q * 100):<3} {fmt_seconds(valid.quantile(q)):>12}")
    print(f"\nEarly (< 0 s):            {(valid < 0).mean():.1%}")
    print(f"Punctual (< 6 min late):  {(valid < LATE_THRESHOLD_S).mean():.1%}")
    print(f"Late (>= 6 min):          {(valid >= LATE_THRESHOLD_S).mean():.1%}")
    print(f"Very late (>= 30 min):    {(valid >= 1800).mean():.2%}")

    print("\nDelay distribution (minutes):")
    bins = [-float("inf"), 0, 60, 180, 360, 600, 1800, float("inf")]
    labels = ["early", "0-1", "1-3", "3-6", "6-10", "10-30", "30+"]
    dist = pd.cut(valid, bins=bins, labels=labels, right=False).value_counts(sort=False)
    for label, count in dist.items():
        share = count / len(valid)
        print(f"  {label:>6} | {'#' * int(share * 60):<60} {share:5.1%}")

    show = [c for c in (cols["date"], cols["train_no"], cols["relation"], cols["station"]) if c]
    print("\nMost early arrival:")
    print(df.loc[valid.idxmin(), show + [col]].to_string())
    print("\nMost late arrival:")
    print(df.loc[valid.idxmax(), show + [col]].to_string())

    if cols["delay_dep"]:
        dep = pd.to_numeric(df[cols["delay_dep"]], errors="coerce")
        print(f"\nDeparture delay ({cols['delay_dep']!r}) median: {fmt_seconds(dep.median())}, "
              f"missing: {dep.isna().mean():.1%} (usually last stops)")


def group_delays(df: pd.DataFrame, cols: dict[str, str | None], min_arrivals: int = 50) -> None:
    section("7. WHERE ARE TRAINS LATE?")
    col = cols["delay_arr"]
    if not col:
        print("Arrival delay column not detected.")
        return
    d = pd.to_numeric(df[col], errors="coerce")
    for role in ("relation", "station"):
        g = cols[role]
        if not g:
            print(f"\n{role}: column not detected")
            continue
        stats = (
            pd.DataFrame({"key": df[g], "late": d >= LATE_THRESHOLD_S, "delay": d})
            .dropna(subset=["delay"])
            .groupby("key")
            .agg(arrivals=("late", "size"), pct_late=("late", "mean"), median_s=("delay", "median"))
            .query("arrivals >= @min_arrivals")
            .sort_values("pct_late", ascending=False)
            .head(10)
        )
        stats["pct_late"] = (stats["pct_late"] * 100).round(1)
        print(f"\nTop 10 {role}s by % late (min {min_arrivals} arrivals):")
        print(stats.to_string())


def follow_one_train(df: pd.DataFrame, cols: dict[str, str | None]) -> None:
    section("8. ONE TRAIN, STOP BY STOP")
    t, s, col = cols["train_no"], cols["station"], cols["delay_arr"]
    if not (t and s and col):
        print("Need train, station and delay columns; set them in COLUMNS.")
        return
    sizes = df.groupby(t).size()
    train = sizes[sizes.between(8, 25)].index
    train = train[0] if len(train) else sizes.idxmax()
    journey = df[df[t] == train]
    show = [c for c in (cols["relation"], s, col, cols["delay_dep"]) if c]
    print(f"Train {train} ({len(journey)} rows), in file order:")
    print(journey[show].to_string(index=False))


# ---------- main ----------

def main() -> None:
    p = argparse.ArgumentParser(description="Profile a raw Infrabel punctuality CSV.")
    p.add_argument("path", nargs="?", type=Path, default=DEFAULT_FILE)
    p.add_argument("--save", action="store_true", help="also write the output to reports/")
    args = p.parse_args()

    if not args.path.exists():
        sys.exit(f"File not found: {args.path}\nRun `python explore.py` first to download it.")

    report = None
    if args.save:
        out = Path("reports") / f"raw_profile_{date.today():%Y-%m-%d}.txt"
        out.parent.mkdir(exist_ok=True)
        report = open(out, "w", encoding="utf-8")
        sys.stdout = Tee(sys.__stdout__, report)

    try:
        df = pd.read_csv(args.path, sep=sniff_sep(args.path), encoding="utf-8-sig", low_memory=False)
        cols = detect_columns(list(df.columns))

        overview(df, args.path)
        print("\nDetected key columns:")
        for role, col in cols.items():
            print(f"  {role:<10} -> {col!r}")

        column_profile(df)
        numeric_summary(df)
        text_summary(df)
        duplicates(df, cols)
        delay_analysis(df, cols)
        group_delays(df, cols)
        follow_one_train(df, cols)
    finally:
        if report:
            sys.stdout = sys.__stdout__
            report.close()
            print(f"\nSaved report to {report.name}")


if __name__ == "__main__":
    main()
