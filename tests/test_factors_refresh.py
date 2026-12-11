"""The check that recomputes the factor table from KEPCO's factors (make factors-check)."""

from __future__ import annotations

import sys

import pandas as pd
import pytest

from nzk_emissions_kepco import FACTOR_COLUMNS, FACTOR_TABLE_PATH
from nzk_emissions_kepco.factors.refresh import (
    BC_METHOD,
    CAPSS_POWER_SOURCE,
    MEASURED_METHOD,
    SCREENING_RULE,
    SIZE_METHOD,
    capss_bc_fractions,
    capss_pm_size_ratios,
    model,
    refresh,
)


def kepco_factor(value: float, pollutant: str = "nox") -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "ef_specification": SCREENING_RULE,
                "fuel_type_clean": "coal",
                "technology": "conventional_steam_turbine",
                "year": 2021,
                "pollutant": pollutant,
                "ef_kg_per_mwh": value,
                "plant_count": 9,
                "generation_coverage_pct": 0.98,
            }
        ]
    )


def rows(*rows: dict[str, str]) -> pd.DataFrame:
    return pd.DataFrame(
        [{column: row.get(column, "") for column in FACTOR_COLUMNS} for row in rows]
    )


def coal_nox_row() -> pd.DataFrame:
    table = pd.read_csv(FACTOR_TABLE_PATH, dtype=str, keep_default_na=False)
    return table.loc[table["uncalibrated_id"] == "kepco_coal_conv_nox"].reset_index(drop=True)


def test_a_measured_row_takes_kepcos_factor_and_reports_any_change() -> None:
    row = coal_nox_row()
    packaged = row.at[0, "factor"]
    refreshed, changes = refresh(row, kepco_factor(float(packaged)))
    assert refreshed.at[0, "factor"] == packaged
    assert not [change for change in changes if "factor" in change]
    refreshed, changes = refresh(row, kepco_factor(0.2))
    assert refreshed.at[0, "factor"] == "0.2"
    assert "9 plant(s), 98%" in refreshed.at[0, "basis"]
    assert f"kepco_coal_conv_nox: factor {packaged} -> 0.2" in changes
    _, again = refresh(refreshed, kepco_factor(0.2))
    assert again == []


@pytest.mark.parametrize("measured", [float("nan"), float("inf"), 0.0])
def test_a_factor_that_is_not_a_positive_number_is_refused_not_written(measured: float) -> None:
    # A reported zero is not a measurement, and nan would become a missing mass (K3).
    with pytest.raises(ValueError, match="positive measured number"):
        refresh(coal_nox_row(), kepco_factor(measured))


def test_size_ratios_are_capss_pm_over_tsp_for_the_matched_power_category() -> None:
    capss = pd.DataFrame(
        [
            {
                "capss_level1": CAPSS_POWER_SOURCE,
                "capss_level2": level2,
                "capss_level3": "1,2,3종(보일러)",
                "capss_fuel": "유연탄",
                "capss_fuel_detail": "",
                "TSP": tsp,
                "PM10": pm10,
                "PM2.5": pm25,
            }
            for level2, tsp, pm10, pm25 in (
                ("공공발전시설", 80.0, 72.0, 60.0),
                ("민간발전시설", 20.0, 18.0, 15.0),
                ("지역난방시설", 100.0, 0.0, 0.0),  # district heat is not power
            )
        ]
    )
    split = pd.DataFrame(
        [
            {
                "kepco_fuel": "coal",
                "kepco_technology": "conventional_steam_turbine",
                "capss_level3": "1,2,3종(보일러)",
                "capss_fuel": "유연탄",
                "capss_fuel_detail": "*",
            }
        ]
    )
    ratios = capss_pm_size_ratios(capss, split)
    assert ratios.set_index("pollutant").at["PM10", "share"] == pytest.approx(0.9)
    assert ratios.set_index("pollutant").at["PM2.5", "share"] == pytest.approx(0.75)

    # A PM2.5 row is KEPCO's TSP times that ratio (K4).
    pm25 = rows(
        {
            "uncalibrated_id": "coal_pm25",
            "pollutant": "PM2.5",
            "factor": "1",
            "factor_method": SIZE_METHOD,
            "source_key": "coal/conventional_steam_turbine",
            "source_year": "2021",
        }
    )
    refreshed, _ = refresh(pm25, kepco_factor(0.008, "dust_tsp"), ratios)
    assert float(refreshed.at[0, "factor"]) == pytest.approx(0.006)
    assert "PM2.5/TSP 0.750" in refreshed.at[0, "basis"]


def oil_rows(group_id: str) -> pd.DataFrame:
    return rows(
        {
            "uncalibrated_id": f"{group_id}_pm25",
            "group_id": group_id,
            "pollutant": "PM2.5",
            "factor": "0.5",
            "factor_method": SIZE_METHOD,
            "source_key": "oil/conventional_steam_turbine",
            "source_year": "2021",
        },
        {
            "uncalibrated_id": f"{group_id}_nox",
            "group_id": group_id,
            "pollutant": "NOx",
            "factor": "0.3",
            "factor_method": MEASURED_METHOD,
            "source_key": "oil/conventional_steam_turbine",
            "source_year": "2021",
        },
    )


def test_bc_is_the_kepco_pm25_times_capss_bc_fraction() -> None:
    # K6: a group without CAPSS BC gets no fraction, never a zero.
    mass = pd.DataFrame(
        {"group_id": ["pwr_oil", "pwr_biomass"], "BC": [20.0, 0.0], "PM2.5": [100.0, 100.0]}
    )
    fractions = capss_bc_fractions(mass)
    assert fractions == {"pwr_oil": pytest.approx(0.2)}

    # An empty KEPCO table leaves the measured rows as they are, so only BC moves.
    nothing = pd.DataFrame(
        columns=["year", "fuel_type_clean", "technology", "pollutant", "ef_kg_per_mwh"]
    )
    refreshed, changes = refresh(oil_rows("pwr_oil"), nothing, bc_fractions=fractions)
    assert list(refreshed["uncalibrated_id"]) == ["pwr_oil_pm25", "pwr_oil_bc", "pwr_oil_nox"]
    assert "pwr_oil_bc: added, factor 0.1 (K6)" in changes
    bc = refreshed.set_index("uncalibrated_id").loc["pwr_oil_bc"]
    assert bc["pollutant"] == "BC" and bc["factor_method"] == BC_METHOD
    assert float(bc["factor"]) == pytest.approx(0.1)
    assert "BC/PM2.5 0.200 of pwr_oil" in bc["basis"]
    _, again = refresh(refreshed, nothing, bc_fractions=fractions)
    assert not [change for change in again if "_bc" in change]

    biomass, _ = refresh(oil_rows("pwr_biomass"), nothing, bc_fractions=fractions)
    assert "BC" not in set(biomass["pollutant"])
    stale = pd.concat(
        [
            biomass,
            refreshed.loc[refreshed["uncalibrated_id"] == "pwr_oil_bc"].assign(
                group_id="pwr_biomass"
            ),
        ]
    )
    _, flagged = refresh(stale, nothing, bc_fractions=fractions)
    assert any("remove this row (K6)" in change for change in flagged)


def test_reading_capss_without_nzk_emissions_says_what_to_install(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Every module model() imports, so the test holds when another test imported them already.
    for name in (
        "nzk_emissions",
        "nzk_emissions.config.paths",
        "nzk_emissions.factors.mapping",
        "nzk_emissions.factors.tables",
    ):
        monkeypatch.setitem(sys.modules, name, None)
    with pytest.raises(ImportError, match="nzk-emissions installed"):
        model()
