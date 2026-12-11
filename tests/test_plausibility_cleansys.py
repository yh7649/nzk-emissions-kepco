from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from test_scrape_cleansys_annual import MIDLAND_2024, write_response

from nzk_emissions_kepco import REFERENCE_DIR
from nzk_emissions_kepco.plausibility import cleansys
from nzk_emissions_kepco.scrape import cleansys_annual


def panel_rows(company: str, plant: str, year: int, months: int, nox: float, **other) -> list:
    """``months`` monthly rows that add up to ``nox`` (and the other pollutants given)."""
    rows = []
    for month in range(1, months + 1):
        row = {
            "subsidiary_company": company,
            "plant_name": plant,
            "date": f"{year}-{month:02d}-01",
            "nox": nox / months,
            "sox": other.get("sox", 0.0) / months,
            "dust_tsp": other.get("dust_tsp", 0.0) / months,
        }
        rows.append(row)
    return rows


MIDLAND = "Korea Midland Power"


def midland_panel() -> pd.DataFrame:
    """A made-up Midland panel against CleanSYS's real 2024 rows (the panel has no Midland)."""
    rows = [
        # Boryeong: the same as CleanSYS but for 0.4 t of NOx.
        *panel_rows(MIDLAND, "Boryeong", 2024, 12, 1212644.0, sox=1831366.0, dust_tsp=142993.0),
        # Seocheon (Shin-Seocheon): 6% below CleanSYS's NOx.
        *panel_rows(MIDLAND, "Seocheon", 2024, 12, 150000.0, sox=69631.0, dust_tsp=3459.0),
        # Sejong: CleanSYS has no SOx or TSP, and the panel only six months of NOx.
        *panel_rows(MIDLAND, "Sejong", 2024, 6, 120000.0),
        # Jeju: not in this CleanSYS fixture.
        *panel_rows(MIDLAND, "Jeju", 2024, 12, 5000.0),
    ]
    return pd.DataFrame(rows)


def test_the_facility_table_names_panel_plants_and_one_unit_per_plant() -> None:
    facilities = cleansys.load_facilities()
    plants = pd.read_csv(REFERENCE_DIR / "kepco_plant_geography.csv")
    named = facilities.loc[facilities["plant_name"] != "", ["subsidiary_company", "plant_name"]]
    known = set(zip(plants["subsidiary_company"], plants["plant_name"]))
    assert set(zip(named["subsidiary_company"], named["plant_name"])) <= known
    assert facilities["fact_code"].str.fullmatch(r"\d{6}").all()
    companies = {name for _, name in cleansys_annual.COMPANIES.values()}
    assert set(facilities["subsidiary_company"]) == companies


def test_the_facility_table_rejects_a_plant_in_two_units(tmp_path: Path) -> None:
    table = pd.read_csv(cleansys.FACILITIES_PATH, dtype=str, keep_default_na=False)
    table.loc[table["fact_code"] == "150611", "comparison_unit"] = "Pyeongtaek construction"
    path = tmp_path / "facilities.csv"
    table.to_csv(path, index=False)
    with pytest.raises(ValueError, match="more than one comparison unit"):
        cleansys.load_facilities(path)


def test_compare_flags_each_plant_year_and_pollutant(tmp_path: Path) -> None:
    annual = cleansys_annual.read_annual(write_response(tmp_path, "midland_power", MIDLAND_2024))
    table = cleansys.compare(midland_panel(), annual, cleansys.load_facilities())
    flags = table.set_index(["comparison_unit", "pollutant"])["flag"]

    assert flags[("Boryeong", "NOx")] == "match"
    assert flags[("Boryeong", "SOx")] == "match"
    assert flags[("Seocheon", "NOx")] == "differs"
    assert flags[("Sejong", "NOx")] == "partial_year"
    assert flags[("Sejong", "SOx")] == "not_measured"
    assert flags[("Jeju", "NOx")] == "cleansys_missing"
    wonju = "한국중부발전㈜ 서울발전본부 원주그린열병합발전소"
    assert flags[(wonju, "NOx")] == "not_in_panel"

    seocheon = table.set_index(["comparison_unit", "pollutant"]).loc[("Seocheon", "NOx")]
    assert seocheon["ratio"] == pytest.approx(150000.0 / 159597.0)
    assert seocheon["fact_codes"] == "170070"
    assert seocheon["known_exception"] == ""


def test_compare_keeps_to_the_years_each_company_is_in_the_panel(tmp_path: Path) -> None:
    older = [dict(row, examin_year="2016") for row in MIDLAND_2024]
    path = write_response(tmp_path, "midland_power", MIDLAND_2024 + older)
    table = cleansys.compare(
        midland_panel(), cleansys_annual.read_annual(path), cleansys.load_facilities()
    )
    assert set(table["year"]) == {2024}


def test_compare_adds_facilities_and_plants_that_share_a_unit(tmp_path: Path) -> None:
    southern = "Korea Southern Power"
    panel = pd.DataFrame(
        [
            *panel_rows(southern, "Namjeju Steam", 2024, 12, 60000.0),
            *panel_rows(southern, "Namjeju Combined", 2024, 12, 57706.0),
        ]
    )
    namjeju = [dict(MIDLAND_2024[0], fact_code="114002", nox_dscamt=117706)]
    path = write_response(tmp_path, "southern_power", namjeju)
    table = cleansys.compare(
        panel, cleansys_annual.read_annual(path), cleansys.load_facilities()
    ).set_index(["comparison_unit", "pollutant"])
    assert table.loc[("Namjeju", "NOx"), "flag"] == "match"
    assert table.loc[("Namjeju", "NOx"), "plant_names"] == "Namjeju Combined;Namjeju Steam"


def test_an_unknown_facility_code_is_reported_not_dropped(tmp_path: Path) -> None:
    unknown = [dict(MIDLAND_2024[0], fact_code="999999", fact_manage_nm="새 발전소")]
    path = write_response(tmp_path, "midland_power", unknown)
    table = cleansys.compare(
        midland_panel(), cleansys_annual.read_annual(path), cleansys.load_facilities()
    )
    assert set(table.loc[table["comparison_unit"] == "새 발전소", "flag"]) == {"unmapped_facility"}


def test_main_skips_without_the_panel_or_responses(tmp_path: Path, capsys) -> None:
    cleansys.main(["--panel", str(tmp_path / "panel.csv"), "--raw-dir", str(tmp_path)])
    out = capsys.readouterr().out
    assert "skipped" in out and "make panel" in out and "make cleansys" in out


def test_main_reads_the_latest_response_and_writes_the_table(tmp_path: Path) -> None:
    write_response(tmp_path, "midland_power", [], end=2024)
    write_response(tmp_path, "midland_power", MIDLAND_2024, end=2025)
    panel_path = tmp_path / "panel.csv"
    midland_panel().to_csv(panel_path, index=False)
    output = tmp_path / "comparison.csv"
    cleansys.main(
        ["--panel", str(panel_path), "--raw-dir", str(tmp_path), "--output", str(output)]
    )
    table = pd.read_csv(output)
    assert list(table.columns) == cleansys.COLUMNS
    assert "match" in set(table["flag"])
