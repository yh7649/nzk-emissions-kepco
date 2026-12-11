from __future__ import annotations

import pandas as pd
import pytest

from nzk_emissions_kepco import REFERENCE_DIR
from nzk_emissions_kepco.clean.schema import THERMAL_OUTPUT_COLUMNS
from nzk_emissions_kepco.clean.southern_power import cleaner

BUSAN = "한국남부발전㈜부산빛드림본부"
YEONGWOL = "한국남부발전㈜영월빛드림본부"


def emissions_rows(site: str, units: list[str], month: str = "2025-01") -> pd.DataFrame:
    return pd.DataFrame(
        [[month, site, "100", "1", unit, "10"] for unit in units],
        columns=cleaner.EMISSIONS_COLUMNS,
    )


def generation_rows(plant: str, components: dict[str, float]) -> pd.DataFrame:
    """One day of generation (kWh) for each named component."""
    return pd.DataFrame(
        [
            ["2025-01-01", plant, "LNG", plant, hogi, "150000", "", str(kwh), ""]
            for hogi, kwh in components.items()
        ],
        columns=cleaner.GENERATION_COLUMNS,
    )


def test_combined_cycle_blocks_include_their_steam_turbine() -> None:
    emissions = emissions_rows(BUSAN, ["1", "2", "3", "4"])
    generation = generation_rows(
        "부산복합",
        {"CG1": 1000, "CG2": 2000, "CS1": 1500, "CG3": 4000, "CG4": 4000, "CS2": 4000},
    )

    result = cleaner.clean_southern_power(emissions, generation).set_index("plant_number")

    assert result.loc[1, "energy_generated_mwh"] == 4.5
    assert result.loc[2, "energy_generated_mwh"] == 12.0
    assert result.loc[1, "nox"] == 200
    assert result.loc[1, "component_count"] == 3
    assert result.loc[1, "observation_level"] == "generation_block"
    assert result.loc[1, "original_korean_unit_name"] == "1|2"
    assert result.loc[1, "reporting_unit_id"] == "southern_power:Busan:1"
    assert result.loc[1, "technology"] == "combined_cycle_gas_turbine"


def test_single_block_plant_is_one_row_with_its_steam_turbine() -> None:
    emissions = emissions_rows(YEONGWOL, ["1", "2", "3"])
    generation = generation_rows("영월복합", {"CG1": 1000, "CG2": 1000, "CG3": 1000, "CS1": 1500})

    result = cleaner.clean_southern_power(emissions, generation)

    assert len(result) == 1
    assert result.loc[0, "energy_generated_mwh"] == 4.5
    assert result.loc[0, "nox"] == 300
    assert result.loc[0, "observation_level"] == "plant"
    assert result.loc[0, "reporting_unit_id"] == "southern_power:Yeongwol:all"


def test_plant_mwh_equals_every_component_it_generates_with() -> None:
    components = {f"CG{n}": 1000.0 * n for n in range(1, 9)} | {
        f"CS{n}": 700.0 * n for n in range(1, 5)
    }
    generation = generation_rows("부산복합", components)

    monthly = cleaner.aggregate_generation(generation)

    assert monthly["energy_generated_mwh"].sum() == pytest.approx(sum(components.values()) / 1000)
    assert sorted(monthly["plant_number"]) == [1, 2, 3, 4]


def test_block_missing_a_gas_turbine_keeps_its_pollutants_missing() -> None:
    emissions = pd.concat(
        [emissions_rows(BUSAN, ["1", "2"], "2024-12"), emissions_rows(BUSAN, ["1"])],
        ignore_index=True,
    )
    generation = generation_rows("부산복합", {"CG1": 1000, "CG2": 1000, "CS1": 1000})

    result = cleaner.clean_southern_power(emissions, generation).set_index("date")

    january = result.loc[pd.Timestamp("2025-01-01")]
    assert pd.isna(january["nox"])
    assert january["row_status"] == "active_partial"
    assert january["row_status_basis"] == "pollutants_missing_for_part_of_reporting_boundary"
    assert result.loc[pd.Timestamp("2024-12-01"), "nox"] == 200


def test_rows_carry_identity_status_and_reporting_window() -> None:
    emissions = pd.concat(
        [
            emissions_rows("한국남부발전㈜하동빛드림본부", ["1"], "2024-12"),
            emissions_rows("한국남부발전㈜하동빛드림본부", ["1"]),
        ],
        ignore_index=True,
    )
    generation = generation_rows("하동화력", {"1": 1000})

    result = cleaner.clean_southern_power(emissions, generation).set_index("date")

    december, january = (
        result.loc[pd.Timestamp("2024-12-01")],
        result.loc[pd.Timestamp("2025-01-01")],
    )
    assert january["reporting_unit_id"] == "southern_power:Hadong:1"
    assert january["row_status"] == "active_reported"
    assert december["row_status"] == "active_partial"
    assert december["row_status_basis"] == "pollutants_reported_without_generation"
    assert january["reporting_start_date"] == pd.Timestamp("2024-12-01")
    assert january["reporting_window_basis"] == "first_reported_activity"
    assert january["pollutant_data_pattern"] == "nox_sox_dust"
    assert result[["reporting_unit_id", "row_status", "row_status_basis"]].notna().all().all()


def test_block_rule_agrees_with_the_source_unit_codes() -> None:
    """Gas turbines per block and plant- or block-level rows, as the unit-code table has them."""
    codes = pd.read_csv(
        REFERENCE_DIR / "kepco_southern_power_generation_unit_codes.csv", dtype="string"
    )
    combined = codes[codes["unit_code"].str.fullmatch(r"\d+C[GS]")].copy()
    combined["block"] = combined["unit_code"].str[0]
    combined["kind"] = combined["unit_code"].str[-2:]
    for plant, group in combined.groupby("plant_name_korean"):
        target = cleaner.generation_target(pd.Series({"ipptnm": plant, "hogi": "CG1"}))
        assert target is not None, plant
        name = target[0]
        blocks = group.groupby("block")["kind"].value_counts().unstack(fill_value=0)
        assert (blocks["CS"] == 1).all(), plant
        if len(blocks) == 1:
            assert cleaner.observation_level(name) == "plant", plant
        else:
            assert cleaner.observation_level(name) == "generation_block", plant
            assert (blocks["CG"] == cleaner.GAS_TURBINES_PER_BLOCK[name]).all(), plant


def test_site_rules_agree_with_the_fuel_mapping_table() -> None:
    table = pd.read_csv(
        REFERENCE_DIR / "kepco_southern_power_fuel_type_mapping.csv", dtype="string"
    ).set_index("plant_name_korean")
    assert set(table.index) == set(cleaner.SITE_RULES)
    for site, (name, fuel, granularity) in cleaner.SITE_RULES.items():
        assert table.loc[site, "output_plant_name"] == name
        assert table.loc[site, "fuel_type"] == fuel
        assert table.loc[site, "output_granularity"] == granularity


@pytest.mark.skipif(
    not cleaner.DEFAULT_GENERATION_PATH.exists(),
    reason="needs Southern's raw daily generation; run make inputs",
)
def test_raw_plant_generation_is_kept_whole() -> None:
    """Every thermal plant's monthly MWh equals all its generators' raw output."""
    raw = pd.read_csv(
        cleaner.DEFAULT_GENERATION_PATH,
        encoding="utf-8-sig",
        dtype="string",
        usecols=cleaner.GENERATION_REQUIRED_COLUMNS,
    )
    monthly = cleaner.aggregate_generation(raw)
    components = raw[["ipptnm", "hogi"]].drop_duplicates()
    components["target"] = components.apply(cleaner.generation_target, axis=1)
    combined_cycle = {"부산복합", "신인천복합", "영월복합", "안동복합", "한림복합"}
    dropped = components[components["ipptnm"].isin(combined_cycle) & components["target"].isna()]
    assert dropped.empty, f"combined-cycle generators left out: {dropped.to_dict('records')}"

    kept = raw.merge(components.dropna(subset=["target"]), on=["ipptnm", "hogi"])
    kept["plant_name"] = kept["target"].map(lambda target: target[0])
    kept["mwh"] = pd.to_numeric(kept["qvodgen"], errors="coerce").astype(float) / 1000
    expected = kept.groupby("plant_name")["mwh"].sum()
    observed = monthly.groupby("plant_name")["energy_generated_mwh"].sum().astype(float)
    pd.testing.assert_series_equal(observed.sort_index(), expected.sort_index(), check_names=False)


def test_clean_southern_power_aggregates_daily_generation_and_stack_rows() -> None:
    emissions = pd.DataFrame(
        [
            ["2025-01", "한국남부발전㈜삼척빛드림본부", "10", "1", "1A", "2"],
            ["2025-01", "한국남부발전㈜삼척빛드림본부", "20", "3", "1B", "4"],
        ],
        columns=cleaner.EMISSIONS_COLUMNS,
    )
    generation = pd.DataFrame(
        [
            ["2025-01-01", "삼척", "복합", "삼척#1", "1", "1022000", "", "1000000", ""],
            ["2025-01-02", "삼척", "복합", "삼척#1", "1", "1022000", "", "2000000", ""],
        ],
        columns=cleaner.GENERATION_COLUMNS,
    )

    result = cleaner.clean_southern_power(emissions, generation)

    assert list(result.columns) == THERMAL_OUTPUT_COLUMNS
    assert len(result) == 1
    assert result.loc[0, "plant_name"] == "Samcheok"
    assert result.loc[0, "plant_number"] == 1
    assert result.loc[0, "plant_opening_date"] == pd.Timestamp("2016-12-01")
    assert pd.isna(result.loc[0, "plant_closing_date"])
    assert result.loc[0, "plant_latitude"] == pytest.approx(37.1861751)
    assert result.loc[0, "plant_longitude"] == pytest.approx(129.3408451)
    assert result.loc[0, "fuel_type"] == "coal"
    assert result.loc[0, "technology"] == "conventional_steam_turbine"
    assert result.loc[0, "energy_generated_mwh"] == 3000
    assert result.loc[0, "energy_capacity_mw"] == 1022
    assert result.loc[0, "observation_level"] == "generating_unit"
    assert result.loc[0, "component_count"] == 1
    assert result.loc[0, "generation_days_reported"] == 2
    assert result.loc[0, "generation_days_expected"] == 31
    assert result.loc[0, "generation_coverage_status"] == "partial"
    assert result.loc[0, "nox"] == 30
    assert result.loc[0, "sox"] == 6
    assert result.loc[0, "dust_tsp"] == 4
    assert result.loc[0, "emissions_mass_unit"] == "kilograms"
    assert str(result["plant_latitude"].dtype) == "Float64"
    assert result.loc[0, "original_korean_unit_name"] == "1A|1B"


def test_clean_emissions_preserves_total_reported_mass() -> None:
    emissions = pd.DataFrame(
        [
            ["2025-01", "한국남부발전㈜하동빛드림본부", "10", "1", "1", "2"],
            ["2025-01", "한국남부발전㈜하동빛드림본부", "20", "3", "2", "4"],
            ["2025-01", "한국남부발전㈜남제주빛드림본부(복합)", "5", "2", "1", "1"],
            ["2025-01", "한국남부발전㈜남제주빛드림본부(복합)", "7", "4", "11", "3"],
        ],
        columns=cleaner.EMISSIONS_COLUMNS,
    )

    result = cleaner.clean_emissions(emissions)

    assert result["nox"].sum() == 42
    assert result["sox"].sum() == 10
    assert result["dust_tsp"].sum() == 10
    assert len(result) == 3


def test_generation_target_ignores_missing_plant_name() -> None:
    row = pd.Series({"ipptnm": pd.NA, "hogi": pd.NA})

    assert cleaner.generation_target(row) is None


def test_hourly_source_fills_missing_primary_and_records_provenance() -> None:
    emissions = pd.DataFrame(
        [["2025-01", "한국남부발전㈜하동빛드림본부", "10", "1", "1", "2"]],
        columns=cleaner.EMISSIONS_COLUMNS,
    )
    primary = pd.DataFrame(columns=cleaner.GENERATION_COLUMNS)
    alternate = pd.DataFrame(
        [["2025-01-01", "하동화력", "1", "1000000"]],
        columns=cleaner.GENERATION_REQUIRED_COLUMNS,
    )

    result = cleaner.clean_southern_power(emissions, primary, alternate)

    assert result.loc[0, "energy_generated_mwh"] == 1000
    assert result.loc[0, "generation_source"] == "hourly_api_fallback"
    assert result.loc[0, "generation_reconciliation_status"] == "alternate_fill"


def test_annual_validation_compares_at_plant_year_boundary() -> None:
    cleaned = pd.DataFrame(
        {
            "date": ["2025-01-01"],
            "plant_name": ["Hadong"],
            "energy_generated_mwh": [1000.0],
            "generation_coverage_status": ["complete"],
        }
    )
    annual = pd.DataFrame(
        [[2025, "석탄", "하동빛드림본부", "제1호기", 500000, 1000000]],
        columns=cleaner.ANNUAL_GENERATION_COLUMNS,
    )

    result = cleaner.build_annual_validation(cleaned, annual)

    assert result.loc[0, "annual_reported_generation_mwh"] == 1000
    assert result.loc[0, "validation_status"] == "incomplete_monthly_coverage"
