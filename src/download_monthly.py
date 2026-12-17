"""Download Infrabel's monthly raw punctuality files.

Dataset: https://opendata.infrabel.be/explore/dataset/stiptheid-gegevens-maandelijksebestanden/
One CSV per month since January 2014.

Usage (from the project root):
  python src/download_monthly.py --list                     # which months are available
  python src/download_monthly.py --months 2026-01 2026-11   # download an inclusive range
  python src/download_monthly.py --check                    # compare monthly vs. D-1 columns
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from columns import COLUMNS, short_name  # noqa: E402

API = "https://opendata.infrabel.be/api/explore/v2.1/catalog/datasets"
DATASET = "stiptheid-gegevens-maandelijksebestanden"
ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "raw" / "monthly"
D1_DIR = ROOT / "data" / "raw"

URL_RE = re.compile(r"^https?://\S+$")
MONTH_RE = re.compile(r"(20\d{2})[-_/]?(0[1-9]|1[0-2])(?!\d)")


# ---------- finding the files ----------

def _strings(obj) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _strings(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings(v)]
    return []


def _file_entries(obj, parent_strings: list[str]):
    """Yield (url, context strings) for every URL in a nested record.

    Context = strings of the dict that holds the URL (e.g. the filename),
    then strings of the whole record as a fallback.
    """
    if isinstance(obj, dict):
        own = _strings(obj)
        for v in obj.values():
            if isinstance(v, str) and URL_RE.match(v):
                yield v, own + parent_strings
            else:
                yield from _file_entries(v, parent_strings)
    elif isinstance(obj, list):
        for v in obj:
            yield from _file_entries(v, parent_strings)


def parse_records(records: list[dict]) -> dict[str, str]:
    """Map "YYYY-MM" -> download URL from API records."""
    files: dict[str, str] = {}
    for rec in records:
        for url, context in _file_entries(rec, _strings(rec)):
            for text in context:
                if URL_RE.match(text):
                    continue
                m = MONTH_RE.search(text)
                if m:
                    files.setdefault(f"{m.group(1)}-{m.group(2)}", url)
                    break
    return dict(sorted(files.items()))


def list_files(debug: bool = False) -> dict[str, str]:
    records, offset = [], 0
    while True:
        r = requests.get(f"{API}/{DATASET}/records", params={"limit": 100, "offset": offset}, timeout=60)
        r.raise_for_status()
        payload = r.json()
        batch = payload.get("results", [])
        records += batch
        offset += 100
        if not batch or offset >= payload.get("total_count", 0):
            break
    if debug and records:
        print("First record from the API (for debugging):")
        print(records[0], "\n")
    return parse_records(records)


# ---------- downloading ----------

def month_range(start: str, end: str) -> list[str]:
    y, m = map(int, start.split("-"))
    ey, em = map(int, end.split("-"))
    months = []
    while (y, m) <= (ey, em):
        months.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return months


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    # Some files may be zipped; detect by content, not by name.
    with open(tmp, "rb") as f:
        is_zip = f.read(2) == b"PK"
    final = dest.with_suffix(".zip" if is_zip else ".csv")
    tmp.rename(final)
    print(f"  saved {final.relative_to(ROOT)} ({final.stat().st_size / 1e6:.1f} MB)")


def download_months(start: str, end: str) -> None:
    available = list_files()
    if not available:
        sys.exit("No monthly files found. Run with --list to see what the API returns.")
    for month in month_range(start, end):
        existing = [f for f in OUT_DIR.glob(f"punctuality_{month}.*") if f.suffix in {".csv", ".zip"}]
        if existing:
            print(f"{month}: already downloaded")
        elif month not in available:
            print(f"{month}: not available")
        else:
            print(f"{month}: downloading...")
            download(available[month], OUT_DIR / f"punctuality_{month}")


# ---------- comparing columns ----------

def _header(path: Path) -> list[str]:
    head = pd.read_csv(path, nrows=0, sep=None, engine="python", encoding="utf-8-sig")
    return [c.strip() for c in head.columns]


def check_columns() -> None:
    monthly = sorted(f for f in OUT_DIR.glob("punctuality_*.*") if f.suffix in {".csv", ".zip"})
    d1 = [p for p in sorted(D1_DIR.glob("*.csv")) if "d-1" in p.name.lower()]
    if not monthly:
        sys.exit("No monthly file yet. Download one first, e.g. --months 2026-11 2026-11")
    if not d1:
        sys.exit(f"No D-1 file (name containing 'd-1') in {D1_DIR}")

    m_cols, d_cols = _header(monthly[-1]), _header(d1[0])
    print(f"Monthly: {monthly[-1].name} ({len(m_cols)} columns)")
    print(f"D-1:     {d1[0].name} ({len(d_cols)} columns)\n")

    m_map = {short_name(c): c for c in m_cols}
    d_map = {short_name(c): c for c in d_cols}
    print(f"{'short name':<18} {'monthly':<20} {'D-1':<30} match")
    print("-" * 75)
    for short in COLUMNS:
        m, d = m_map.get(short, "-"), d_map.get(short, "-")
        status = "ok" if short in m_map and short in d_map else "MISSING"
        print(f"{short:<18} {m:<20} {d:<30} {status}")

    unknown = [c for c in m_cols + d_cols if short_name(c) is None]
    if unknown:
        print(f"\nUnknown columns (add them to src/columns.py): {unknown}")


# ---------- main ----------

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--list", action="store_true", help="list available months")
    g.add_argument("--months", nargs=2, metavar=("START", "END"), help="YYYY-MM YYYY-MM, inclusive")
    g.add_argument("--check", action="store_true", help="compare monthly vs. D-1 columns")
    args = p.parse_args()

    if args.list:
        files = list_files(debug=True)
        for month, url in files.items():
            print(month, url)
        print(f"\n{len(files)} monthly files found")
    elif args.months:
        download_months(*args.months)
    else:
        check_columns()


if __name__ == "__main__":
    main()
