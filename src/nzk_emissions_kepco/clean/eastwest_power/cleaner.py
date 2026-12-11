"""Clean Korea East-West Power monthly generation and air pollutant data.

Reads: data/raw/kepco/eastwest_power/eastwest_power_air_pollutants_generation.csv,
  reference/kepco_plant_location_dates.csv and kepco_plant_geography.csv.
Writes: data/interim/kepco/eastwest_power/eastwest_power_monthly_generation_emissions.csv and
  eastwest_power_pollutants_withheld.csv.
Decisions: none.

The source reports pollutant mass in metric tonnes. Fuel type comes from the
rules in ``classify_fuel_type``. The evidence for them, from official East-West
Power reports, is recorded in the table below. The cleaner does not read it, and
tests/test_clean_mapping_tables.py keeps the two in step.

    src/nzk_emissions_kepco/reference/kepco_eastwest_power_fuel_type_mapping.csv

The published pollutant mass of the years in ``WITHHELD_POLLUTANT_YEARS`` (2024) is withheld.
Generation and capacity stay, the three pollutant columns are left missing, and
``row_status_basis`` says why (docs/factors.md §5). The withheld values, as published, are
written beside the cleaned file (``withheld_pollutants``).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from nzk_emissions_kepco import KEPCO_INTERIM_DIR, KEPCO_RAW_DIR
from nzk_emissions_kepco.clean.location_crosswalk import apply_location_crosswalk
from nzk_emissions_kepco.clean.schema import THERMAL_OUTPUT_COLUMNS, WITHHELD_POLLUTANTS_BASIS
from nzk_emissions_kepco.clean.technology import apply_technology_mapping

DEFAULT_INPUT_PATH = (
    KEPCO_RAW_DIR / "eastwest_power" / "eastwest_power_air_pollutants_generation.csv"
)
DEFAULT_OUTPUT_PATH = (
    KEPCO_INTERIM_DIR / "eastwest_power" / "eastwest_power_monthly_generation_emissions.csv"
)
DEFAULT_WITHHELD_PATH = (
    KEPCO_INTERIM_DIR / "eastwest_power" / "eastwest_power_pollutants_withheld.csv"
)

# Years whose published pollutant mass is withheld, and why (docs/factors.md §5, checked
# 2026-11-12). The file as fetched (2026-06-29) carries 2024's pollutants in the wrong columns
# (published NOx is dust, SOx is NOx, dust is SOx), and the provider's replacement (2026-08-10,
# the "_20251201" file of data.go.kr 15099768) moves them back. Even in the corrected columns,
# 2024 is 0.51-0.70 of the annual CleanSYS mass that Korea Environment Corporation publishes for
# the same plants (CleanSYS, cleansys.or.kr, 연간 배출량), and Ulsan's is 0.18. In 2015-2023 and
# 2025 the file matches CleanSYS to the tonne at Dangjin, Ulsan and Ilsan (Honam to 2021), and
# East-West's total is 0.98-1.00 of it (Donghae's NOx and dust run short). Generation is not in
# question.
WITHHELD_POLLUTANT_YEARS = {
    2024: (
        "published 2024 mass is 0.18-0.70 of CleanSYS's annual TMS mass for the same plants "
        "(in the wrong columns as fetched 2026-06-29)"
    ),
}

SUBSIDIARY_COMPANY = "Korea East-West Power"
SOURCE_COLUMNS = [
    "날짜",
    "먼지(TSP)",
    "발전량(MWh)",
    "발전소명",
    "발전용량(MW)",
    "질소산화물(NOx)",
    "호기",
    "황산화물(SOx)",
]
PLANT_NAMES = {
    "한국동서발전㈜ 당진발전본부": "Dangjin",
    "한국동서발전㈜동해바이오발전본부": "Donghae",
    "한국동서발전㈜동해발전본부": "Donghae",
    "한국동서발전㈜신호남건설추진본부": "Honam",
    "한국동서발전㈜울산발전본부": "Ulsan",
    "한국동서발전㈜일산발전본부": "Ilsan",
}

REPORTING_ID_PREFIX = "eastwest_power"
GENERATION_SOURCE = "eastwest_monthly_combined_source"
MEASURE_COLUMNS = ["발전량(MWh)", "질소산화물(NOx)", "황산화물(SOx)", "먼지(TSP)"]
POLLUTANT_COLUMNS = ["질소산화물(NOx)", "황산화물(SOx)", "먼지(TSP)"]


def make_reporting_unit_id(plant_name: str, unit_number: int) -> str:
    """Return a stable ID that preserves the source reporting boundary."""
    return f"{REPORTING_ID_PREFIX}:{PLANT_NAMES[plant_name]}:{unit_number}"


def pollutant_data_pattern(source: pd.DataFrame) -> pd.Series:
    """Describe reported pollutant fields. Source blanks remain missing."""
    reported = source[POLLUTANT_COLUMNS].notna()
    labels = {
        (True, True, True): "nox_sox_dust",
        (True, True, False): "nox_sox",
        (True, False, True): "nox_dust",
        (False, True, True): "sox_dust",
        (True, False, False): "nox_only",
        (False, True, False): "sox_only",
        (False, False, True): "dust_only",
        (False, False, False): "none",
    }
    return reported.apply(lambda row: labels[tuple(row)], axis=1).astype("string")


def derive_reporting_windows(source: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Derive the first reported activity month per generating unit.

    The source has no retirement-note column, so the reporting window can only
    establish a start, never an explicit end.
    """
    identity = source["발전소명"].astype(str) + "\x1f" + source["호기"].astype(str)
    activity = source[MEASURE_COLUMNS].notna().any(axis=1)
    start = source["_date"].where(activity).groupby(identity).transform("min")

    basis = pd.Series("not_established", index=source.index, dtype="string")
    basis.loc[start.notna()] = "first_reported_activity"
    return start, basis


def assign_row_status(source: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Assign conservative row statuses from observed activity, without imputation."""
    activity = source[MEASURE_COLUMNS].notna().any(axis=1)
    generation = source["발전량(MWh)"].notna()
    pollutants = source[POLLUTANT_COLUMNS].notna().any(axis=1)

    identity = source["발전소명"].astype(str) + "\x1f" + source["호기"].astype(str)
    activity_dates = source["_date"].where(activity)
    first_activity = activity_dates.groupby(identity).transform("min")
    before_first_activity = first_activity.notna() & source["_date"].lt(first_activity)

    status = pd.Series("unknown_status", index=source.index, dtype="string")
    basis = pd.Series("no_generation_or_pollutant_value", index=source.index, dtype="string")

    complete_pair = generation & pollutants
    status.loc[complete_pair] = "active_reported"
    basis.loc[complete_pair] = "generation_and_at_least_one_pollutant_reported"

    partial = activity & ~complete_pair
    status.loc[partial] = "active_partial"
    basis.loc[partial & generation] = "generation_reported_without_pollutants"
    basis.loc[partial & pollutants] = "pollutants_reported_without_generation"

    status.loc[before_first_activity] = "inactive_placeholder"
    basis.loc[before_first_activity] = "before_first_reported_activity"
    return status, basis


def withheld_rows(source: pd.DataFrame) -> pd.Series:
    """Rows of a withheld year that publish at least one pollutant value."""
    year = pd.to_datetime(source["날짜"], errors="raise").dt.year
    published = source[POLLUTANT_COLUMNS].apply(pd.to_numeric, errors="coerce").notna()
    return year.isin(WITHHELD_POLLUTANT_YEARS) & published.any(axis=1)


def withheld_pollutants(raw: pd.DataFrame) -> pd.DataFrame:
    """The published pollutant values the cleaner withholds, as published (metric tonnes)."""
    validate_source_columns(raw)
    rows = raw.loc[withheld_rows(raw)]
    date = pd.to_datetime(rows["날짜"], errors="raise")
    return pd.DataFrame(
        {
            "date": date.dt.to_period("M").dt.to_timestamp(),
            "plant_name": rows["발전소명"].map(PLANT_NAMES),
            "plant_number": pd.to_numeric(rows["호기"], errors="raise").astype("Int64"),
            "original_korean_plant_name": rows["발전소명"],
            "energy_generated_mwh": pd.to_numeric(rows["발전량(MWh)"], errors="coerce"),
            "published_nox_tonnes": pd.to_numeric(rows["질소산화물(NOx)"], errors="coerce"),
            "published_sox_tonnes": pd.to_numeric(rows["황산화물(SOx)"], errors="coerce"),
            "published_dust_tsp_tonnes": pd.to_numeric(rows["먼지(TSP)"], errors="coerce"),
            "reason": date.dt.year.map(WITHHELD_POLLUTANT_YEARS),
        }
    ).reset_index(drop=True)


def classify_fuel_type(plant_name: str, unit_number: int) -> str:
    """Map source plant and unit identifiers to documented primary fuels."""
    if plant_name in {
        "한국동서발전㈜ 당진발전본부",
        "한국동서발전㈜동해바이오발전본부",
        "한국동서발전㈜동해발전본부",
        "한국동서발전㈜신호남건설추진본부",
    }:
        return "coal"
    if plant_name == "한국동서발전㈜일산발전본부":
        return "natural_gas"
    if plant_name == "한국동서발전㈜울산발전본부":
        return "oil" if unit_number <= 6 else "natural_gas"

    raise ValueError(f"Unknown East-West Power plant/unit: {plant_name!r} / {unit_number!r}")


def validate_source_columns(df: pd.DataFrame) -> None:
    """Fail clearly if the upstream source schema changes."""
    actual = list(df.columns)
    if actual != SOURCE_COLUMNS:
        raise ValueError(
            "Unexpected East-West Power source columns. "
            f"Expected {SOURCE_COLUMNS!r}, received {actual!r}."
        )


def clean_eastwest_power(raw: pd.DataFrame) -> pd.DataFrame:
    """Return every East-West source row in the shared monthly schema."""
    validate_source_columns(raw)
    source = raw.copy()
    date = pd.to_datetime(source["날짜"], errors="raise").dt.to_period("M").dt.to_timestamp()
    source["_date"] = date
    unit_number = pd.to_numeric(source["호기"], errors="raise").astype("Int64")

    for column in MEASURE_COLUMNS + ["발전용량(MW)"]:
        source[column] = pd.to_numeric(source[column], errors="coerce")

    unknown_plants = sorted(set(source["발전소명"].dropna()) - set(PLANT_NAMES))
    if unknown_plants:
        raise ValueError(f"Unknown East-West Power plant names: {unknown_plants}")

    # Windows, statuses and the data pattern describe the source as published. Then the
    # withheld years lose their pollutant values and say so.
    reporting_start, reporting_window_basis = derive_reporting_windows(source)
    row_status, row_status_basis = assign_row_status(source)
    data_pattern = pollutant_data_pattern(source)
    withheld = withheld_rows(raw)
    source.loc[withheld, POLLUTANT_COLUMNS] = float("nan")
    row_status = row_status.mask(withheld, "active_partial")
    row_status_basis = row_status_basis.mask(withheld, WITHHELD_POLLUTANTS_BASIS)

    cleaned = pd.DataFrame(
        {
            "date": date,
            "plant_name": source["발전소명"].map(PLANT_NAMES),
            "plant_number": unit_number,
            "plant_opening_date": pd.Series(pd.NaT, index=source.index),
            "plant_closing_date": pd.Series(pd.NaT, index=source.index),
            "plant_latitude": pd.Series(pd.NA, index=source.index, dtype="Float64"),
            "plant_longitude": pd.Series(pd.NA, index=source.index, dtype="Float64"),
            "subsidiary_company": SUBSIDIARY_COMPANY,
            "fuel_type": [
                classify_fuel_type(plant, int(unit))
                for plant, unit in zip(source["발전소명"], unit_number, strict=True)
            ],
            "energy_generated_mwh": source["발전량(MWh)"],
            "energy_capacity_mw": source["발전용량(MW)"],
            "reporting_unit_id": [
                make_reporting_unit_id(plant, unit)
                for plant, unit in zip(source["발전소명"], unit_number, strict=True)
            ],
            "reporting_start_date": reporting_start,
            "reporting_end_date": pd.Series(pd.NaT, index=source.index),
            "reporting_window_basis": reporting_window_basis,
            "observation_level": "generating_unit",
            "generation_source": GENERATION_SOURCE,
            "generation_coverage_status": source["발전량(MWh)"]
            .notna()
            .map({True: "reported", False: "missing"}),
            "row_status": row_status,
            "row_status_basis": row_status_basis,
            "nox": source["질소산화물(NOx)"],
            "sox": source["황산화물(SOx)"],
            "dust_tsp": source["먼지(TSP)"],
            "pollutant_data_pattern": data_pattern,
            "pollutant_measurement_basis": "mass",
            "nox_unit": "metric_tonnes",
            "sox_unit": "metric_tonnes",
            "dust_tsp_unit": "metric_tonnes",
            "emissions_mass_unit": "metric_tonnes",
            "temperature_celsius": pd.Series(pd.NA, index=source.index, dtype="Float64"),
            "original_korean_plant_name": source["발전소명"],
            "original_korean_unit_name": source["호기"].astype("string"),
            "original_korean_note": pd.Series(pd.NA, index=source.index, dtype="string"),
        },
        columns=THERMAL_OUTPUT_COLUMNS,
    )

    cleaned["plant_number"] = cleaned["plant_number"].astype("Int64")
    for column in [
        "energy_generated_mwh",
        "energy_capacity_mw",
        "nox",
        "sox",
        "dust_tsp",
        "temperature_celsius",
        "plant_latitude",
        "plant_longitude",
    ]:
        cleaned[column] = cleaned[column].astype("Float64")

    for column in [
        "plant_name",
        "subsidiary_company",
        "fuel_type",
        "reporting_unit_id",
        "reporting_window_basis",
        "observation_level",
        "generation_source",
        "generation_coverage_status",
        "row_status",
        "row_status_basis",
        "pollutant_data_pattern",
        "pollutant_measurement_basis",
        "nox_unit",
        "sox_unit",
        "dust_tsp_unit",
        "emissions_mass_unit",
        "original_korean_plant_name",
        "original_korean_unit_name",
        "original_korean_note",
    ]:
        cleaned[column] = cleaned[column].astype("string")

    return apply_technology_mapping(apply_location_crosswalk(cleaned))


def load_and_clean(input_path: Path) -> pd.DataFrame:
    raw = pd.read_csv(input_path, encoding="utf-8-sig")
    return clean_eastwest_power(raw)


def save_cleaned(df: pd.DataFrame, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-path", type=Path, default=DEFAULT_INPUT_PATH)
    parser.add_argument("--output-path", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--withheld-path", type=Path, default=DEFAULT_WITHHELD_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    raw = pd.read_csv(args.input_path, encoding="utf-8-sig")
    cleaned = clean_eastwest_power(raw)
    save_cleaned(cleaned, args.output_path)
    print(f"Saved {len(cleaned)} cleaned rows to {args.output_path}")
    print(f"Monthly coverage: {cleaned['date'].min():%Y-%m} to {cleaned['date'].max():%Y-%m}")
    withheld = withheld_pollutants(raw)
    save_cleaned(withheld, args.withheld_path)
    print(f"Withheld the published pollutants of {len(withheld)} rows: {args.withheld_path}")


if __name__ == "__main__":
    main()
