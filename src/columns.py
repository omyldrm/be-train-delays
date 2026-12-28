"""Column names for Infrabel's raw punctuality data.

The same data comes with two naming styles:
  * monthly files: short codes, e.g. DELAY_ARR  (22 columns: PTCAR_NO, plus 3 we skip)
  * D-1 export:    Dutch labels, e.g. "Vertraging bij aankomst"  (18 columns, no stop ID)

COLUMNS maps both to one short English name that the rest of the code uses.
"""
from __future__ import annotations

import pandas as pd

# short name: (monthly code, D-1 Dutch label)
COLUMNS: dict[str, tuple[str, str | None]] = {
    "departure_date":   ("DATDEP",             "Datum van vertrek"),
    "train_no":         ("TRAIN_NO",           "Treinnummer"),
    "relation":         ("RELATION",           "Relatie"),
    "operator":         ("TRAIN_SERV",         "Spoorwegoperatoren"),
    "stop_id":          ("PTCAR_NO",           None),
    "line_dep":         ("LINE_NO_DEP",        "Spoorlijn van vertrek"),
    "actual_arr_time":  ("REAL_TIME_ARR",      "Uur van reële aankomst"),
    "actual_dep_time":  ("REAL_TIME_DEP",      "Uur van reële vertrek"),
    "planned_arr_time": ("PLANNED_TIME_ARR",   "Uur van geplande aankomst"),
    "planned_dep_time": ("PLANNED_TIME_DEP",   "Uur van geplande vertrek"),
    "delay_arr_s":      ("DELAY_ARR",          "Vertraging bij aankomst"),
    "delay_dep_s":      ("DELAY_DEP",          "Vertraging bij vertrek"),
    "direction":        ("RELATION_DIRECTION", "Richting van de relatie"),
    "stop_name":        ("PTCAR_LG_NM_NL",     "Naam van de halte"),
    "line_arr":         ("LINE_NO_ARR",        "Spoorlijn van aankomst"),
    "planned_arr_date": ("PLANNED_DATE_ARR",   "Datum van geplande aankomst"),
    "planned_dep_date": ("PLANNED_DATE_DEP",   "Datum van geplande vertrek"),
    "actual_arr_date":  ("REAL_DATE_ARR",      "Datum van reële aankomst"),
    "actual_dep_date":  ("REAL_DATE_DEP",      "Datum van reële vertrek"),
}

_LOOKUP: dict[str, str] = {}
for short, (code, label) in COLUMNS.items():
    _LOOKUP[code.lower()] = short
    if label:
        _LOOKUP[label.lower()] = short


def short_name(column: str) -> str | None:
    """Short name for a raw column (code or Dutch label), or None if unknown."""
    return _LOOKUP.get(column.strip().lower())


def to_short_names(df: pd.DataFrame) -> pd.DataFrame:
    """Rename raw columns (either style) to short names. Unknown columns are kept as-is."""
    return df.rename(columns={c: short_name(c) or c for c in df.columns})