"""Compare the panel's annual plant totals with CleanSYS's annual stack emissions.

Reads: data/processed/kepco/kepco_monthly_generation_emissions.csv (make panel),
  data/raw/kepco/cleansys/cleansys_annual_*.json (make cleansys) and
  reference/kepco_cleansys_facilities.csv.
Writes: results/tables/kepco/cleansys/cleansys_annual_comparison.csv.
Decisions: none.

Research only. Nothing here feeds the factor table. CleanSYS publishes each facility's
annual TMS mass, and the companies' reports carry the same stacks month by month, so a
plant's twelve months should add up to CleanSYS's year. The comparison sums the panel by
plant, year and pollutant (TSP is the panel's dust), maps CleanSYS's facility codes to
the panel's plants with ``kepco_cleansys_facilities.csv``, and compares the two over the
years each company is in both. ``ratio`` is the panel's mass over CleanSYS's. Each
row gets one ``flag`` (``FLAGS``), and rows the project already knows about carry a
``known_exception`` (``KNOWN_EXCEPTIONS``, docs/plausibility.md). Without the panel or the
CleanSYS responses it says what is missing and stops without error.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from nzk_emissions_kepco import KEPCO_PROCESSED_DIR, REFERENCE_DIR, RESULTS_TABLES_DIR
from nzk_emissions_kepco.scrape.cleansys_annual import (
    DEFAULT_RAW_DIR,
    FILE_PATTERN,
    read_annual,
)

PANEL_PATH = KEPCO_PROCESSED_DIR / "kepco_monthly_generation_emissions.csv"
FACILITIES_PATH = REFERENCE_DIR / "kepco_cleansys_facilities.csv"
OUTPUT_PATH = RESULTS_TABLES_DIR / "kepco" / "cleansys" / "cleansys_annual_comparison.csv"
# Pollutant: (the panel's column, CleanSYS's column), both kg.
POLLUTANTS = {"TSP": ("dust_tsp", "tsp_kg"), "SOx": ("sox", "sox_kg"), "NOx": ("nox", "nox_kg")}
# A match is within this share of CleanSYS's mass, or within ABSOLUTE_TOLERANCE_KG (the
# companies publish some months in whole tonnes).
RELATIVE_TOLERANCE = 0.01
ABSOLUTE_TOLERANCE_KG = 1000.0
FLAGS = {
    "unmapped_facility": "CleanSYS facility code missing from kepco_cleansys_facilities.csv",
    "not_in_panel": "CleanSYS facility with no plant in the panel",
    "panel_missing": "the panel has no mass for this plant, year and pollutant",
    "not_measured": "CleanSYS reports none and the panel zero (e.g. SOx and TSP at gas plants)",
    "cleansys_missing": "CleanSYS reports no mass for this plant, year and pollutant",
    "both_zero": "both report zero",
    "match": "within 1% or 1 tonne of CleanSYS",
    "partial_year": "differs, and the panel has fewer than 12 months of this pollutant",
    "differs": "differs over a full year",
}
# (subsidiary_company, comparison_unit or None for all, year or None for all, note).
KNOWN_EXCEPTIONS = (
    (
        "Korea East-West Power",
        None,
        2024,
        "East-West's own 2024 mass is wrong in both its data.go.kr datasets (15099768: "
        "0.18-0.70 of CleanSYS, e.g. Ulsan NOx 75 t against 418 t; 15083317: columns "
        "shifted, e.g. Dangjin NOx 75 t), so the panel withholds it "
        "(clean/eastwest_power/cleaner.py); CleanSYS's 2024 is in line with its 2023 and 2025",
    ),
    (
        "Korea East-West Power",
        "Donghae",
        None,
        "East-West's Donghae NOx and dust have run short of CleanSYS "
        "(clean/eastwest_power/cleaner.py)",
    ),
)
COLUMNS = [
    "subsidiary_company",
    "comparison_unit",
    "plant_names",
    "fact_codes",
    "year",
    "pollutant",
    "panel_kg",
    "cleansys_kg",
    "difference_kg",
    "ratio",
    "panel_months",
    "flag",
    "known_exception",
]
KEYS = ["subsidiary_company", "comparison_unit", "year", "pollutant"]


def load_facilities(path: Path = FACILITIES_PATH) -> pd.DataFrame:
    facilities = pd.read_csv(path, dtype=str, keep_default_na=False)
    units = facilities.loc[facilities["plant_name"] != ""]
    per_plant = units.groupby(["subsidiary_company", "plant_name"])["comparison_unit"].nunique()
    if (per_plant > 1).any():
        raise ValueError(f"{path.name}: a plant belongs to more than one comparison unit")
    if ((facilities["plant_name"] == "") != (facilities["comparison_unit"] == "")).any():
        raise ValueError(f"{path.name}: a row with a plant needs a comparison unit, and only then")
    return facilities


def latest_responses(raw_dir: Path = DEFAULT_RAW_DIR) -> list[Path]:
    """Each company's response with the latest end year (then the earliest start year)."""
    best: dict[str, tuple[tuple[int, int], Path]] = {}
    for path in sorted(raw_dir.glob("cleansys_annual_*.json")):
        match = FILE_PATTERN.fullmatch(path.stem)
        if match is None:
            continue
        rank = (int(match["end"]), -int(match["start"]))
        if match["company"] not in best or rank > best[match["company"]][0]:
            best[match["company"]] = (rank, path)
    return [path for _, path in best.values()]


def _join(values: pd.Series) -> str:
    return ";".join(sorted({str(value) for value in values if str(value)}))


def cleansys_long(annual: pd.DataFrame, facilities: pd.DataFrame) -> pd.DataFrame:
    """CleanSYS by comparison unit, year and pollutant. Facilities outside the panel go by name."""
    units = facilities.drop_duplicates("fact_code").set_index("fact_code")["comparison_unit"]
    frame = annual.assign(comparison_unit=annual["fact_code"].map(units))
    unmapped = frame["comparison_unit"].isna()
    outside = frame["comparison_unit"].eq("")
    frame["status"] = ""
    frame.loc[unmapped, "status"] = "unmapped_facility"
    frame.loc[outside, "status"] = "not_in_panel"
    frame.loc[unmapped | outside, "comparison_unit"] = frame["facility_name"]
    rows = []
    for pollutant, (_, column) in POLLUTANTS.items():
        grouped = frame.groupby(["subsidiary_company", "comparison_unit", "year"], as_index=False)
        part = grouped.agg(
            cleansys_kg=(column, lambda values: values.sum(min_count=1)),
            fact_codes=("fact_code", _join),
            status=("status", "first"),
        )
        rows.append(part.assign(pollutant=pollutant))
    return pd.concat(rows, ignore_index=True)


def panel_long(panel: pd.DataFrame, facilities: pd.DataFrame) -> pd.DataFrame:
    """The panel by comparison unit, year and pollutant: kg and months reported."""
    units = facilities.loc[facilities["plant_name"] != ""].drop_duplicates(
        ["subsidiary_company", "plant_name"]
    )
    frame = panel.merge(
        units[["subsidiary_company", "plant_name", "comparison_unit"]],
        on=["subsidiary_company", "plant_name"],
        how="left",
    )
    frame["comparison_unit"] = frame["comparison_unit"].fillna(frame["plant_name"])
    frame["year"] = pd.to_datetime(frame["date"]).dt.year
    frame["month"] = pd.to_datetime(frame["date"]).dt.month
    rows = []
    for pollutant, (column, _) in POLLUTANTS.items():
        values = pd.to_numeric(frame[column], errors="coerce")
        part = (
            frame.assign(value=values, reported_month=frame["month"].where(values.notna()))
            .groupby(["subsidiary_company", "comparison_unit", "year"], as_index=False)
            .agg(
                panel_kg=("value", lambda values: values.sum(min_count=1)),
                panel_months=("reported_month", "nunique"),
                plant_names=("plant_name", _join),
            )
        )
        rows.append(part.assign(pollutant=pollutant))
    return pd.concat(rows, ignore_index=True)


def _flag(row: pd.Series) -> str:
    if row["status"]:
        return row["status"]
    if pd.isna(row["panel_kg"]):
        return "panel_missing"
    if pd.isna(row["cleansys_kg"]):
        return "not_measured" if row["panel_kg"] == 0 else "cleansys_missing"
    if row["panel_kg"] == 0 and row["cleansys_kg"] == 0:
        return "both_zero"
    tolerance = max(RELATIVE_TOLERANCE * abs(row["cleansys_kg"]), ABSOLUTE_TOLERANCE_KG)
    if abs(row["panel_kg"] - row["cleansys_kg"]) <= tolerance:
        return "match"
    return "partial_year" if row["panel_months"] < 12 else "differs"


def _known_exception(row: pd.Series) -> str:
    notes = [
        note
        for company, unit, year, note in KNOWN_EXCEPTIONS
        if row["subsidiary_company"] == company
        and unit in (None, row["comparison_unit"])
        and year in (None, row["year"])
    ]
    return "; ".join(notes)


def compare(panel: pd.DataFrame, annual: pd.DataFrame, facilities: pd.DataFrame) -> pd.DataFrame:
    """One row per comparison unit, year and pollutant, over the years each company is in
    both the panel and CleanSYS."""
    ours = panel_long(panel, facilities)
    theirs = cleansys_long(annual, facilities)
    covered = (
        ours[["subsidiary_company", "year"]]
        .drop_duplicates()
        .merge(theirs[["subsidiary_company", "year"]].drop_duplicates())
    )
    ours = ours.merge(covered, on=["subsidiary_company", "year"], how="inner")
    theirs = theirs.merge(covered, on=["subsidiary_company", "year"], how="inner")
    table = ours.merge(theirs, on=KEYS, how="outer")
    table["status"] = table["status"].fillna("")
    table["plant_names"] = table["plant_names"].fillna("")
    table["fact_codes"] = table["fact_codes"].fillna("")
    table["panel_months"] = table["panel_months"].fillna(0).astype(int)
    table["difference_kg"] = table["panel_kg"] - table["cleansys_kg"]
    table["ratio"] = table["panel_kg"] / table["cleansys_kg"].where(table["cleansys_kg"] > 0)
    table["flag"] = table.apply(_flag, axis=1) if len(table) else pd.Series(dtype=str)
    table["known_exception"] = (
        table.apply(_known_exception, axis=1) if len(table) else pd.Series(dtype=str)
    )
    table["year"] = table["year"].astype(int)
    return table.sort_values(KEYS).reset_index(drop=True)[COLUMNS]


def summarize(table: pd.DataFrame) -> pd.DataFrame:
    """Rows per company and flag."""
    return table.groupby(["subsidiary_company", "flag"]).size().unstack(fill_value=0).reset_index()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--panel", type=Path, default=PANEL_PATH)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    responses = latest_responses(args.raw_dir)
    missing = []
    if not args.panel.exists():
        missing.append(f"the panel ({args.panel}; make panel)")
    if not responses:
        missing.append(f"the CleanSYS responses ({args.raw_dir}; make cleansys)")
    if missing:
        print("skipped the CleanSYS comparison: missing " + " and ".join(missing))
        return
    panel = pd.read_csv(args.panel, low_memory=False)
    annual = pd.concat([read_annual(path) for path in responses], ignore_index=True)
    table = compare(panel, annual, load_facilities())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.output, index=False)
    print(summarize(table).to_string(index=False))
    unexplained = table.loc[
        table["flag"].isin(["differs", "partial_year"]) & (table["known_exception"] == "")
    ]
    if len(unexplained):
        print(f"\n{len(unexplained)} rows differ without a known exception:")
        print(unexplained[KEYS + ["ratio", "panel_months"]].to_string(index=False))
    print(f"\nwrote {args.output}")


if __name__ == "__main__":
    main()
