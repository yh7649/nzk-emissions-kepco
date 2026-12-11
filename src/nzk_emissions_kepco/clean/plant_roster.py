"""Build the public plant roster from KPX EPSIS's two generator lists.

Reads: data/raw/kepco/epsis_roster/epsis_generator_details_<year>.js (every year), the
  latest data/raw/kepco/epsis_roster/epsis_generators_<date>/ snapshot, and
  reference/kepco_plant_location_dates.csv.
Writes: data/interim/kepco/plant_roster/epsis_units.csv, epsis_generators.csv and
  results/diagnostics/kepco/plant_opening_dates_check.csv.
Decisions: none.

``epsis_units.csv`` follows each unit name of 발전기 세부내역 (spaces removed) through every
year-end list from 2012. It keeps the rows of the last list that names the unit (EPSIS lists
identical units as one row with ``unit_count`` 2, and a few names, such as island diesel
plants, as several rows) and adds ``first_year_listed``, ``last_year_listed`` and
``retired_by_year``, the first year-end list without the name, when there is one. A renamed
unit therefore shows as one name retired and another new. Commissioning is served in a dozen
spellings ("2013.5", "'13. 5", "`13.5", "201305"). ``commissioned_month`` reads them as
YYYY-MM (or YYYY), and ``commissioned`` keeps the text as served. Take care with the listed
years. EPSIS's 2021 list repeats its 2020 list unchanged, and later lists add some units a few
years after they were commissioned (Shin-Seocheon, commissioned 2021, first appears in 2024).
The listed years therefore bound a unit's life only loosely. Use ``commissioned_month`` for
when it started.

``epsis_generators.csv`` is the latest 발전기별 발전설비 snapshot, every energy source, one
row per registered generator (solar included), with capacity in MW, region and district.

A plant of the location crosswalk whose ``epsis_units`` names its units (a regular
expression on EPSIS unit names with spaces removed) must open in the month its earliest such
unit of its own company was commissioned. That is the check. A plant dated from an official page leaves
``epsis_units`` empty. ``make roster`` fails when a dated plant differs.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re

import pandas as pd

from nzk_emissions_kepco import KEPCO_INTERIM_DIR, REFERENCE_DIR, RESULTS_DIAGNOSTICS_DIR
from nzk_emissions_kepco.scrape.epsis_roster import (
    DEFAULT_RAW_DIR,
    read_details,
    read_generators,
)

DEFAULT_OUTPUT_DIR = KEPCO_INTERIM_DIR / "plant_roster"
CROSSWALK_PATH = REFERENCE_DIR / "kepco_plant_location_dates.csv"
CHECK_PATH = RESULTS_DIAGNOSTICS_DIR / "kepco" / "plant_opening_dates_check.csv"
# How EPSIS names each generation company (발전회사), e.g. 동서발전㈜.
EPSIS_COMPANY = {
    "Korea East-West Power": "동서발전",
    "Korea Midland Power": "중부발전",
    "Korea South-East Power": "남동발전",
    "Korea Southern Power": "남부발전",
    "Korea Western Power": "서부발전",
}
UNIT_COLUMNS = [
    "unit_name",
    "company",
    "generation_type",
    "unit_type",
    "fuel",
    "unit_capacity_mw",
    "unit_count",
    "capacity_mw",
    "commissioned_month",
    "commissioned",
    "first_year_listed",
    "last_year_listed",
    "retired_by_year",
    "location",
    "use",
    "membership",
    "market",
    "dispatch",
    "rated_voltage",
    "boiler_maker",
    "turbine_maker",
    "generator_maker",
]
_QUOTES = re.compile(r"[`'’‘]|&lsquo;|&rsquo;")
_YEAR_MONTH = re.compile(r"^(\d{4}|\d{2})\s*\.+\s*(\d{1,2})(?!\d)")
_YEAR = re.compile(r"^(\d{4}|\d{2})$")


def _full_year(text: str) -> int:
    year = int(text)
    if len(text) == 2:
        year += 1900 if year >= 50 else 2000
    return year


def commissioned_month(value: str) -> str:
    """EPSIS's 준공 as YYYY-MM, or YYYY when it gives no month. Empty when unreadable."""
    text = _QUOTES.sub("", str(value)).strip()
    if re.fullmatch(r"\d{6}", text):
        return f"{text[:4]}-{text[4:]}"
    match = _YEAR_MONTH.match(text)
    if match and 1 <= int(match[2]) <= 12:
        return f"{_full_year(match[1])}-{int(match[2]):02d}"
    match = _YEAR.match(text)
    if match:
        return str(_full_year(match[1]))
    return ""


def load_details(raw_dir: Path = DEFAULT_RAW_DIR) -> pd.DataFrame:
    """Every year of 발전기 세부내역 in the workspace, one table."""
    paths = sorted(raw_dir.glob("epsis_generator_details_*.js"))
    if not paths:
        raise FileNotFoundError(f"no EPSIS generator details in {raw_dir}; run make roster-fetch")
    return pd.concat([read_details(path) for path in paths], ignore_index=True)


def build_units(details: pd.DataFrame) -> pd.DataFrame:
    """Each unit name's rows in the last list naming it, with the years it is listed."""
    frame = details.copy()
    frame["commissioned_month"] = frame["commissioned"].map(commissioned_month)
    frame["name_key"] = frame["unit_name"].str.replace(r"\s+", "", regex=True)
    years = frame.groupby("name_key")["year"].agg(first_year_listed="min", last_year_listed="max")
    units = frame.join(years, on="name_key")
    units = units[units["year"] == units["last_year_listed"]].copy()
    last_list = int(frame["year"].max())
    units["retired_by_year"] = (units["last_year_listed"] + 1).where(
        units["last_year_listed"] < last_list
    )
    units["retired_by_year"] = units["retired_by_year"].astype("Int64")
    units["unit_capacity_mw"] = units["unit_capacity_kw"] / 1000
    units["capacity_mw"] = units["capacity_kw"] / 1000
    units["unit_count"] = units["unit_count"].astype("Int64")
    return (
        units[UNIT_COLUMNS]
        .sort_values(["generation_type", "unit_name", "commissioned_month"], kind="stable")
        .reset_index(drop=True)
    )


def latest_snapshot(raw_dir: Path = DEFAULT_RAW_DIR) -> Path:
    snapshots = sorted(p for p in raw_dir.glob("epsis_generators_*") if p.is_dir())
    if not snapshots:
        raise FileNotFoundError(f"no EPSIS generator snapshot in {raw_dir}; run make roster-fetch")
    return snapshots[-1]


def build_generators(snapshot: Path) -> pd.DataFrame:
    """Every generator of one 발전기별 발전설비 snapshot, all energy sources."""
    frames = [read_generators(path) for path in sorted(snapshot.glob("epsis_generators_*.js"))]
    return pd.concat([f for f in frames if not f.empty], ignore_index=True)


def check_opening_dates(units: pd.DataFrame, crosswalk: pd.DataFrame) -> pd.DataFrame:
    """Each EPSIS-dated plant's opening month against its earliest unit's commissioning."""
    names = units["unit_name"].str.replace(r"\s+", "", regex=True)
    rows = []
    for plant in crosswalk.itertuples(index=False):
        pattern = plant.epsis_units if isinstance(plant.epsis_units, str) else ""
        opening = str(plant.plant_opening_date)[:7]
        row = {
            "subsidiary_company": plant.subsidiary_company,
            "plant_name": plant.plant_name,
            "epsis_units": pattern,
            "opening_month": opening,
            "epsis_month": "",
            "epsis_unit": "",
            "status": "dated_elsewhere",
        }
        if pattern:
            own = units["company"].str.contains(EPSIS_COMPANY[plant.subsidiary_company], na=False)
            matched = units[own & names.str.fullmatch(pattern)]
            matched = matched[matched["commissioned_month"].str.len() == 7]
            if matched.empty:
                row["status"] = "no_epsis_unit"
            else:
                first = matched.sort_values("commissioned_month", kind="stable").iloc[0]
                row["epsis_month"] = first["commissioned_month"]
                row["epsis_unit"] = first["unit_name"]
                row["status"] = "match" if first["commissioned_month"] == opening else "differs"
        rows.append(row)
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--check-output", type=Path, default=CHECK_PATH)
    args = parser.parse_args(argv)
    try:
        units = build_units(load_details(args.raw_dir))
        snapshot = latest_snapshot(args.raw_dir)
    except FileNotFoundError as error:
        raise SystemExit(str(error)) from error
    generators = build_generators(snapshot)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    units.to_csv(args.output_dir / "epsis_units.csv", index=False, encoding="utf-8-sig")
    generators.to_csv(args.output_dir / "epsis_generators.csv", index=False, encoding="utf-8-sig")
    print(f"{len(units)} unit groups, {len(generators)} generators ({snapshot.name})")
    print(f"wrote {args.output_dir}")
    crosswalk = pd.read_csv(CROSSWALK_PATH, encoding="utf-8-sig", keep_default_na=False)
    check = check_opening_dates(units.fillna({"company": "", "commissioned_month": ""}), crosswalk)
    args.check_output.parent.mkdir(parents=True, exist_ok=True)
    check.to_csv(args.check_output, index=False, encoding="utf-8-sig")
    print(check["status"].value_counts().to_string())
    failed = check[check["status"].isin(["differs", "no_epsis_unit"])]
    if not failed.empty:
        raise SystemExit(
            f"{len(failed)} plants' opening dates differ from EPSIS ({args.check_output}):\n"
            + failed.to_string(index=False)
        )
    print(f"every EPSIS-dated plant opens with its earliest unit ({args.check_output})")


if __name__ == "__main__":
    main()
