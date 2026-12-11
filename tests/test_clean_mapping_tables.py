"""The fuel and technology evidence tables say what the cleaners hard-code.

The cleaners classify with their own rules, and the tables are the evidence behind those
rules (docs/factors.md §4). Nothing reads the tables at run time, so these tests are what
keeps an edit to one from silently disagreeing with the other.
"""

from __future__ import annotations

import pandas as pd

from nzk_emissions_kepco import REFERENCE_DIR
from nzk_emissions_kepco.clean.eastwest_power import cleaner as eastwest
from nzk_emissions_kepco.clean.technology import (
    CCGT_PLANTS,
    CHP_PLANTS,
    CONVENTIONAL_STEAM_PLANTS,
    classify_technology,
)
from nzk_emissions_kepco.clean.western_power import cleaner as western


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(REFERENCE_DIR / name, dtype="string", keep_default_na=False)


def units(pattern: str, every: range) -> list[int]:
    if pattern == "all":
        return list(every)
    first, last = (int(value) for value in pattern.split("-"))
    return list(range(first, last + 1))


def months(start: str, end: str) -> list[pd.Timestamp]:
    """The first and last month of a table window (an open end is checked at 2026-01)."""
    return [pd.Timestamp(f"{start}-01"), pd.Timestamp(f"{end or '2026-01'}-01")]


def test_eastwest_fuel_table_matches_the_cleaner() -> None:
    table = read("kepco_eastwest_power_fuel_type_mapping.csv")
    assert set(table["plant_name_korean"]) == set(eastwest.PLANT_NAMES)
    for row in table.itertuples():
        for unit in units(row.unit_pattern, range(1, 15)):
            assert eastwest.classify_fuel_type(row.plant_name_korean, unit) == row.fuel_type, (
                row.plant_name_korean,
                unit,
            )


def test_western_fuel_table_matches_the_cleaner_in_every_window() -> None:
    table = read("kepco_western_power_fuel_type_mapping.csv")
    assert set(table["plant_name_korean"]) == set(western.PLANT_NAMES)
    samples = {"all": "1호기", "기력": "기력 1호기", "복합": "복합 1CC"}
    for row in table.itertuples():
        for month in months(row.start_month, row.end_month):
            unit = samples[row.unit_pattern]
            assert western.classify_fuel_type(row.plant_name_korean, unit, month) == (
                row.fuel_type
            ), (row.plant_name_korean, unit, month)


# Table rows whose unit_pattern names a reporting boundary rather than every unit, with a
# reporting_unit_id the cleaners give that boundary.
BOUNDARY_PROBES = {
    ("Boryeong", "steam"): "midland_power:보령기력",
    ("Boryeong", "combined"): "midland_power:보령복합",
    ("Jeju", "combined"): "midland_power:제주복합",
    ("Jeju", "steam"): "midland_power:제주기력",
    ("Jeju", "internal_combustion"): "midland_power:제주내연",
    ("Incheon", "combined"): "midland_power:인천복합",
    ("Pyeongtaek combined", "all"): "western_power:Pyeongtaek:복합 1CC",
    ("Pyeongtaek steam", "all"): "western_power:Pyeongtaek:기력 1호기",
    ("Taean", "units_1-10"): "western_power:Taean:1호기",
    ("Taean", "IGCC"): "western_power:Taean:IGCC",
}


def technology_probes(plant: str, pattern: str) -> list[pd.Series]:
    if (plant, pattern) in BOUNDARY_PROBES:
        reporting_id = BOUNDARY_PROBES[(plant, pattern)]
        name = plant.split()[0]
        return [
            pd.Series({"plant_name": name, "plant_number": 1, "reporting_unit_id": reporting_id})
        ]
    numbers = units(pattern, range(1, 3))
    return [
        pd.Series({"plant_name": plant, "plant_number": number, "reporting_unit_id": ""})
        for number in numbers
    ]


def test_technology_table_matches_the_classifier() -> None:
    table = read("kepco_technology_mapping.csv")
    listed: set[str] = set()
    for row in table.itertuples():
        for plant in row.plant_name.split("; "):
            for probe in technology_probes(plant, row.unit_pattern):
                listed.add(probe["plant_name"])
                assert classify_technology(probe) == row.technology, (plant, row.unit_pattern)

    hard_coded = CONVENTIONAL_STEAM_PLANTS | CHP_PLANTS | CCGT_PLANTS
    assert hard_coded - listed == set(), "plants the classifier knows but the table omits"
    assert not CONVENTIONAL_STEAM_PLANTS & CHP_PLANTS
    assert not CONVENTIONAL_STEAM_PLANTS & CCGT_PLANTS
    assert not CHP_PLANTS & CCGT_PLANTS
