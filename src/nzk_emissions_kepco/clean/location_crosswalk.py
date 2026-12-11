"""Fill plant location and commissioning-date columns from the documented crosswalk.

Reads: reference/kepco_plant_location_dates.csv and kepco_plant_geography.csv.
Writes: nothing.
Decisions: none.

No subsidiary's generation/emissions API gives plant coordinates or
opening/closing dates. They come from EPSIS's unit list (발전기 세부내역, built by
`clean/plant_roster.py`, which checks the dates), official operator pages and
mapped OpenStreetMap plant footprints. The hand-reviewed result and its evidence
are packaged reference tables. The main `kepco_plant_location_dates.csv` is the
source of truth the cleaners use.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from nzk_emissions_kepco import REFERENCE_DIR

DEFAULT_CROSSWALK_PATH = REFERENCE_DIR / "kepco_plant_location_dates.csv"
DEFAULT_GEOGRAPHY_PATH = REFERENCE_DIR / "kepco_plant_geography.csv"
LOCATION_COLUMNS = [
    "plant_latitude",
    "plant_longitude",
    "plant_province",
    "plant_district",
    "plant_opening_date",
    "plant_closing_date",
]
JOIN_KEY = ["subsidiary_company", "plant_name"]


def load_location_crosswalk(
    path: Path = DEFAULT_CROSSWALK_PATH,
    geography_path: Path = DEFAULT_GEOGRAPHY_PATH,
) -> pd.DataFrame:
    """Load the documented plant location/date crosswalk."""
    crosswalk = pd.read_csv(path, encoding="utf-8-sig")
    crosswalk["plant_opening_date"] = pd.to_datetime(
        crosswalk["plant_opening_date"], errors="raise"
    )
    crosswalk["plant_closing_date"] = pd.to_datetime(
        crosswalk["plant_closing_date"], errors="raise"
    )
    geography = pd.read_csv(geography_path, encoding="utf-8-sig")
    crosswalk = crosswalk.merge(
        geography[[*JOIN_KEY, "plant_province", "plant_district"]],
        on=JOIN_KEY,
        how="left",
        validate="one_to_one",
    )
    return crosswalk[[*JOIN_KEY, *LOCATION_COLUMNS]]


def apply_location_crosswalk(
    cleaned: pd.DataFrame, crosswalk: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Return `cleaned` with plant_latitude/longitude/opening_date/closing_date filled in.

    Joins on (subsidiary_company, plant_name). Every plant present in
    `cleaned` must have a row in the crosswalk -- a missing plant means a
    scraper started reporting a plant the crosswalk has never seen, which
    should fail loudly rather than silently leave it unmatched.
    """
    crosswalk = crosswalk if crosswalk is not None else load_location_crosswalk()

    known_plants = cleaned[JOIN_KEY].drop_duplicates()
    missing = known_plants.merge(
        crosswalk[JOIN_KEY], on=JOIN_KEY, how="left", indicator=True
    ).query("_merge == 'left_only'")
    if not missing.empty:
        unresolved = list(missing[JOIN_KEY].itertuples(index=False, name=None))
        raise ValueError(
            "Plants present in cleaned data are missing from the location crosswalk "
            f"(src/nzk_emissions_kepco/reference/kepco_plant_location_dates.csv): {unresolved}. "
            "Add a row for each, even if its match_status is 'review' or 'unmatched'."
        )

    original_dtypes = cleaned.dtypes
    base = cleaned.drop(columns=LOCATION_COLUMNS)
    joined = base.merge(crosswalk, on=JOIN_KEY, how="left")

    # Merging against the crosswalk's plain object-dtype join-key columns
    # silently downgrades the caller's pandas "string"-dtype columns (e.g.
    # plant_name) to "object". Restore every untouched column to its
    # pre-merge dtype so this join is invisible to columns it isn't meant
    # to affect.
    for column in base.columns:
        joined[column] = joined[column].astype(original_dtypes[column])

    # A plain merge produces numpy float64/datetime64 columns regardless of
    # what dtype the caller's placeholder columns had. Enforce the schema's
    # nullable types explicitly so callers get a consistent result no matter
    # when in their own dtype-casting sequence they call this.
    joined["plant_latitude"] = joined["plant_latitude"].astype("Float64")
    joined["plant_longitude"] = joined["plant_longitude"].astype("Float64")
    joined["plant_province"] = joined["plant_province"].astype("string")
    joined["plant_district"] = joined["plant_district"].astype("string")
    joined["plant_opening_date"] = pd.to_datetime(joined["plant_opening_date"])
    joined["plant_closing_date"] = pd.to_datetime(joined["plant_closing_date"])

    return joined[cleaned.columns]
