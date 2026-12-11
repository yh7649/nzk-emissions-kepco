from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from nzk_emissions_kepco import KEPCO_PROCESSED_DIR, REFERENCE_DIR
from nzk_emissions_kepco.scrape.stack_properties import (
    COORDINATE_OFFSETS_KM,
    EVIDENCE_COLUMNS,
    REFERENCE_COLUMNS,
    UNIT_MAP_COLUMNS,
)

STACK_PROPERTIES_PATH = REFERENCE_DIR / "kepco_stack_properties.csv"
STACK_UNIT_MAP_PATH = REFERENCE_DIR / "kepco_stack_unit_map.csv"
STACK_EVIDENCE_PATH = REFERENCE_DIR / "kepco_stack_properties_official_evidence.csv"
KEPCO_PANEL_PATH = KEPCO_PROCESSED_DIR / "kepco_monthly_generation_emissions.csv"


def load_stack_reference() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    reference = pd.read_csv(STACK_PROPERTIES_PATH, dtype="string", keep_default_na=False)
    unit_map = pd.read_csv(STACK_UNIT_MAP_PATH, dtype="string", keep_default_na=False)
    evidence = pd.read_csv(STACK_EVIDENCE_PATH, dtype="string", keep_default_na=False)
    return reference, unit_map, evidence


def test_stack_crosswalk_schema_keys_and_evidence_links() -> None:
    reference, unit_map, evidence = load_stack_reference()

    assert list(reference.columns) == REFERENCE_COLUMNS
    assert list(unit_map.columns) == UNIT_MAP_COLUMNS
    assert list(evidence.columns) == EVIDENCE_COLUMNS
    assert reference["stack_id"].ne("").all()
    assert not reference["stack_id"].duplicated().any()
    assert evidence["evidence_id"].ne("").all()
    assert not evidence["evidence_id"].duplicated().any()
    assert set(reference["match_status"]) == {"matched", "unmatched"}
    assert set(reference["evidence_id"]).issubset(set(evidence["evidence_id"]))
    assert set(unit_map["stack_id"]).issubset(set(reference["stack_id"]))


def test_matched_rows_have_physical_stack_properties_and_unmatched_rows_do_not() -> None:
    reference, _, _ = load_stack_reference()
    property_columns = [
        "stack_height_m",
        "stack_diameter_m",
        "exit_gas_temperature_c",
        "exit_gas_velocity_m_s",
        "stack_latitude",
        "stack_longitude",
    ]

    matched = reference["match_status"].eq("matched")
    assert reference.loc[matched, property_columns].ne("").all().all()
    for column in property_columns:
        pd.to_numeric(reference.loc[matched, column], errors="raise")

    unmatched = reference["match_status"].eq("unmatched")
    assert reference.loc[unmatched, property_columns].eq("").all().all()
    assert reference.loc[unmatched, ["subsidiary_company", "plant_name"]].to_dict("records") == [
        {"subsidiary_company": "Korea Midland Power", "plant_name": "Boryeong"},
        {"subsidiary_company": "Korea Midland Power", "plant_name": "Shin-Boryeong"},
        {"subsidiary_company": "Korea South-East Power", "plant_name": "Yeongdong"},
    ]


@pytest.mark.skipif(not KEPCO_PANEL_PATH.exists(), reason="needs the KEPCO panel; run make panel")
def test_every_current_kepco_coal_plant_has_stack_reference_status() -> None:
    reference, unit_map, _ = load_stack_reference()
    panel = pd.read_csv(
        KEPCO_PANEL_PATH,
        dtype="string",
        keep_default_na=False,
        usecols=["subsidiary_company", "plant_name", "fuel_type", "reporting_unit_id"],
    )
    coal = panel[panel["fuel_type"].eq("coal")]

    coal_plants = set(
        map(tuple, coal[["subsidiary_company", "plant_name"]].drop_duplicates().to_numpy())
    )
    stack_plants = set(
        map(tuple, reference[["subsidiary_company", "plant_name"]].drop_duplicates().to_numpy())
    )
    assert coal_plants - stack_plants == set()

    statuses = {
        key: set(group["match_status"])
        for key, group in reference.groupby(["subsidiary_company", "plant_name"])
    }
    assert all(status_set <= {"matched", "unmatched"} for status_set in statuses.values())
    assert statuses[("Korea Midland Power", "Boryeong")] == {"unmatched"}
    assert statuses[("Korea Midland Power", "Shin-Boryeong")] == {"unmatched"}
    assert statuses[("Korea South-East Power", "Yeongdong")] == {"unmatched"}

    # Every coal row names its reporting unit. A blank would hide a company from the map.
    # (A panel built before 2026-11-12 has Southern's blank: rebuild it with make panel.)
    blank = coal.loc[coal["reporting_unit_id"].eq(""), "plant_name"].unique()
    assert len(blank) == 0, (
        f"coal rows without reporting_unit_id: {sorted(blank)}; rebuild with make panel"
    )
    # Midland's coal plants have stacks but no panel rows (the panel has no Midland emissions).
    coal_reporting_units = set(coal["reporting_unit_id"])
    in_panel = reference["subsidiary_company"].isin(coal["subsidiary_company"])
    referenced_units = set(reference.loc[in_panel, "reporting_unit_id"]) - {""}
    mapped_units = set(unit_map["reporting_unit_id"]) - set(
        reference.loc[~in_panel, "reporting_unit_id"]
    )
    assert referenced_units.issubset(coal_reporting_units)
    assert mapped_units.issubset(coal_reporting_units)


def test_every_matched_stack_maps_to_a_reporting_unit() -> None:
    reference, unit_map, _ = load_stack_reference()
    matched = set(reference.loc[reference["match_status"].eq("matched"), "stack_id"])

    assert matched - set(unit_map["stack_id"]) == set()
    assert unit_map["reporting_unit_id"].ne("").all()


def test_far_off_crea_coordinates_are_the_ones_the_evidence_names() -> None:
    """CREA's stack coordinates are kept as printed, and those far from the plant are flagged."""
    reference, _, evidence = load_stack_reference()
    plants = pd.read_csv(REFERENCE_DIR / "kepco_plant_location_dates.csv")
    matched = reference[reference["match_status"].eq("matched")].merge(
        plants, on=["subsidiary_company", "plant_name"], validate="many_to_one"
    )
    lat1, lon1, lat2, lon2 = (
        np.radians(pd.to_numeric(matched[column]))
        for column in ("stack_latitude", "stack_longitude", "plant_latitude", "plant_longitude")
    )
    chord = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    matched["km"] = 6371 * 2 * np.arcsin(np.sqrt(chord))
    median = matched.groupby("plant_name")["km"].median()

    assert set(median[median > 5].index) == set(COORDINATE_OFFSETS_KM)
    assert (median[median <= 5] < 1).all()
    for plant, offset in COORDINATE_OFFSETS_KM.items():
        assert abs(float(offset.split()[0]) - median[plant]) <= 1, plant
        assert plant in evidence.loc[0, "evidence"]


def test_crea_aliases_resolve_to_project_canonical_plants() -> None:
    reference, _, _ = load_stack_reference()

    assert "Samcheok GreenPower" not in set(reference["plant_name"])
    assert ("Korea Southern Power", "Samcheok") in set(
        map(tuple, reference[["subsidiary_company", "plant_name"]].to_numpy())
    )
    assert "Shin Seocheon" not in set(reference["plant_name"])
    assert ("Korea Midland Power", "Seocheon") in set(
        map(tuple, reference[["subsidiary_company", "plant_name"]].to_numpy())
    )
