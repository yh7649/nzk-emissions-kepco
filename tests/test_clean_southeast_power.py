from __future__ import annotations

import pandas as pd
import pytest

from nzk_emissions_kepco.clean.schema import THERMAL_OUTPUT_COLUMNS
from nzk_emissions_kepco.clean.southeast_power import cleaner


def generation_row(plant: str = "삼천포", unit: str = "3") -> pd.DataFrame:
    return pd.DataFrame(
        [[plant, unit, "202606", 560, 123456, 40, 30, "석탄"]],
        columns=cleaner.GENERATION_SOURCE_COLUMNS,
    )


def test_clean_southeast_power_derives_monthly_mass() -> None:
    raw = pd.DataFrame(
        [
            {
                "사업소": "삼천포",
                "호기": "3A호기",
                "일자": "20260611",
                "SOX": "11.78",
                "NOX": "27.37",
                "먼지": "5.01",
                "산소": "6.61",
                "유량": "72495.55",
                "온도": "91.87",
            },
            {
                "사업소": "삼천포",
                "호기": "3A호기",
                "일자": "20260612",
                "SOX": "1",
                "NOX": "2",
                "먼지": "122.41",
                "산소": None,
                "유량": "1000",
                "온도": None,
            },
            {
                "사업소": "삼천포",
                "호기": "3B호기",
                "일자": "20260612",
                "SOX": "3",
                "NOX": "4",
                "먼지": "6",
                "산소": None,
                "유량": "2000",
                "온도": None,
            },
        ],
        columns=cleaner.SOURCE_COLUMNS,
    )

    result = cleaner.clean_southeast_power(raw, generation_row())

    assert list(result.columns) == THERMAL_OUTPUT_COLUMNS
    assert len(result) == 1
    assert result.loc[0, "date"] == pd.Timestamp("2026-06-01")
    assert result.loc[0, "plant_name"] == "Samcheonpo"
    assert result.loc[0, "plant_number"] == 3
    assert result.loc[0, "original_korean_unit_name"] == "3A호기; 3B호기"
    expected_nox = (
        27.37 * 72495.55 * 46 / (22.4 * 1_000_000) * 288
        + 2 * 1000 * 46 / (22.4 * 1_000_000) * 288
        + 4 * 2000 * 46 / (22.4 * 1_000_000) * 288
    )
    expected_sox = (
        11.78 * 72495.55 * 64 / (22.4 * 1_000_000) * 288
        + 1 * 1000 * 64 / (22.4 * 1_000_000) * 288
        + 3 * 2000 * 64 / (22.4 * 1_000_000) * 288
    )
    expected_dust = 5.01 * 72495.55 / 1_000_000 * 288 + 6 * 2000 / 1_000_000 * 288
    assert result.loc[0, "nox"] == pytest.approx(expected_nox)
    assert result.loc[0, "sox"] == pytest.approx(expected_sox)
    assert result.loc[0, "dust_tsp"] == pytest.approx(expected_dust)
    assert pd.isna(result.loc[0, "oxygen"])
    assert pd.isna(result.loc[0, "flue_gas_flow"])
    assert pd.isna(result.loc[0, "temperature_celsius"])
    assert result.loc[0, "pollutant_measurement_basis"] == "mass"
    assert result.loc[0, "nox_unit"] == "kilograms"
    assert result.loc[0, "emissions_mass_unit"] == "kilograms"
    assert "dust concentration rows >30 mg/Sm3" in result.loc[0, "original_korean_note"]
    assert result.loc[0, "component_count"] == 2
    assert result.loc[0, "energy_generated_mwh"] == 123456
    assert result.loc[0, "energy_capacity_mw"] == 560
    assert result.loc[0, "fuel_type"] == "coal"
    assert result.loc[0, "technology"] == "conventional_steam_turbine"
    assert result.loc[0, "observation_level"] == "generating_unit"
    assert str(result["plant_number"].dtype) == "Int64"
    assert str(result["nox"].dtype) == "Float64"


def test_clean_southeast_power_rejects_unknown_plant() -> None:
    raw = pd.DataFrame(
        [["새발전소", "1호기", "20260611", 1, 2, 3, 4, 5, 6]],
        columns=cleaner.SOURCE_COLUMNS,
    )

    with pytest.raises(ValueError, match="Unknown South-East Power plant names"):
        cleaner.clean_southeast_power(raw, generation_row())


def test_clean_southeast_power_rejects_source_schema_change() -> None:
    with pytest.raises(ValueError, match="Unexpected South-East Power source columns"):
        cleaner.clean_southeast_power(pd.DataFrame({"사업소": ["영흥"]}), generation_row())


def test_crosswalks_bundang_and_yeosu_unit_labels() -> None:
    # Bundang's eight gas-turbine stacks and its ten generators, the two steam turbines
    # included, meet at plant level.
    assert cleaner.generation_unit_identity("분당", "8호기", emissions=True) == "all"
    assert cleaner.generation_unit_identity("분당", "CG8", emissions=False) == "all"
    assert cleaner.generation_unit_identity("분당", "CS2", emissions=False) == "all"
    assert cleaner.generation_unit_identity("분당연료전지", "1", emissions=False) == "1"
    assert cleaner.generation_unit_identity("여수", "-", emissions=True) == "2"


def daily_rows(plant: str, stack: str, month: str, days: int, **values: object) -> list[dict]:
    """One stack's export rows for the first ``days`` days of a YYYYMM month."""
    row = {"SOX": "1", "NOX": "10", "먼지": "1", "산소": "6", "유량": "1000", "온도": "90"}
    row.update({key: str(value) for key, value in values.items()})
    return [
        {"사업소": plant, "호기": stack, "일자": f"{month}{day:02d}", **row}
        for day in range(1, days + 1)
    ]


def raw_frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=cleaner.SOURCE_COLUMNS)


def gas_mass(ppm: float, flow: float, weight: int, days: int) -> float:
    return ppm * flow * weight / (22.4 * 1_000_000) * 288 * days


def test_bundang_is_one_plant_row_with_its_steam_turbines_output() -> None:
    raw = raw_frame(
        daily_rows("분당", "1호기", "202101", 31, SOX="", 먼지="")
        + daily_rows("분당", "2호기", "202101", 31, SOX="", 먼지="")
    )
    generation = pd.DataFrame(
        [
            ["분당", "CG1", "202101", 77.76, 50000, 30, 80, "복합"],
            ["분당", "CG2", "202101", 77.76, 40000, 30, 80, "복합"],
            ["분당", "CS1", "202101", 185, 45000, 30, 80, "복합"],
            ["분당연료전지", "1", "202101", 5, 900, 0, 80, "기타"],
        ],
        columns=cleaner.GENERATION_SOURCE_COLUMNS,
    )

    result = cleaner.clean_southeast_power(raw, generation)

    assert len(result) == 1
    row = result.iloc[0]
    assert row["energy_generated_mwh"] == 135000
    assert row["energy_capacity_mw"] == pytest.approx(77.76 * 2 + 185)
    assert row["observation_level"] == "plant"
    assert pd.isna(row["plant_number"])
    assert row["reporting_unit_id"] == "southeast_power:분당:all"
    assert row["technology"] == "cogeneration_chp"
    assert row["nox"] == pytest.approx(2 * gas_mass(10, 1000, 46, 31))
    assert row["row_status"] == "active_reported"


def test_generation_panel_mwh_equals_every_generator_of_the_plant() -> None:
    generation = pd.DataFrame(
        [
            ["분당", unit, "202101", 77.76, mwh, 30, 80, "복합"]
            for unit, mwh in [("CG1", 10.0), ("CG8", 20.0), ("CS1", 7.0), ("CS2", 3.0)]
        ]
        + [["영흥", "3", "202101", 870, 100.0, 40, 80, "석탄"]],
        columns=cleaner.GENERATION_SOURCE_COLUMNS,
    )

    clean = cleaner.clean_generation(generation)

    totals = clean.groupby("original_korean_plant_name")["energy_generated_mwh"].sum()
    assert totals.to_dict() == {"분당": 40.0, "영흥": 100.0}


@pytest.mark.skipif(
    not cleaner.DEFAULT_GENERATION_INPUT_PATH.exists(),
    reason="needs KOEN's raw monthly generation; run make inputs",
)
def test_raw_plant_generation_is_kept_whole() -> None:
    """Each thermal plant's MWh equals the sum of all its generators in KOEN's export."""
    raw = pd.read_csv(
        cleaner.DEFAULT_GENERATION_INPUT_PATH, encoding="utf-8-sig", dtype={"호기": "string"}
    )
    clean = cleaner.clean_generation(raw)
    thermal = raw[raw["사업소"].isin(cleaner.PLANT_NAMES)]
    expected = thermal.groupby("사업소")["발전량(MWh)"].sum()
    observed = clean.groupby("original_korean_plant_name")["energy_generated_mwh"].sum()
    pd.testing.assert_series_equal(
        observed.astype(float).sort_index(),
        expected.astype(float).sort_index(),
        check_names=False,
    )


def test_nonoperating_days_are_left_out_of_every_pollutant() -> None:
    raw = raw_frame(daily_rows("영흥", "3호기", "202101", 31))
    idle, no_oxygen = raw.index[29], raw.index[30]
    raw.loc[idle, ["산소", "NOX", "SOX", "먼지"]] = ["20.9", "500", "90", "9"]
    raw.loc[no_oxygen, "산소"] = None

    result = cleaner.clean_southeast_power(raw, generation_row("영흥", "3").assign(일자="202101"))
    excluded = cleaner.excluded_nonoperating_mass(raw)

    # 29 operating days and one day without an oxygen reading count, but the idle day does not.
    assert result.loc[0, "nox"] == pytest.approx(gas_mass(10, 1000, 46, 30))
    assert result.loc[0, "sox"] == pytest.approx(gas_mass(1, 1000, 64, 30))
    assert result.loc[0, "dust_tsp"] == pytest.approx(1 * 1000 / 1_000_000 * 288 * 30)
    assert result.loc[0, "row_status"] == "active_reported"
    assert excluded.loc[0, "nonoperating_stack_days"] == 1
    assert excluded.loc[0, "nox_kg_excluded"] == pytest.approx(gas_mass(500, 1000, 46, 1))
    assert excluded.loc[0, "nox_kg_unfiltered"] == pytest.approx(
        gas_mass(10, 1000, 46, 30) + gas_mass(500, 1000, 46, 1)
    )


def test_an_idle_month_reads_zero_and_an_unmeasured_pollutant_stays_missing() -> None:
    raw = raw_frame(
        daily_rows("영흥", "1호기", "202201", 31, 산소="20.8", NOX="40", 먼지="80")
        + daily_rows("분당", "1호기", "202201", 31, 산소="20.9", SOX="", 먼지="")
    )
    generation = pd.concat(
        [
            generation_row("영흥", "1").assign(일자="202201", **{"발전량(MWh)": 0}),
            generation_row("분당", "CG1").assign(
                일자="202201", **{"발전량(MWh)": 0, "발전원": "복합"}
            ),
        ],
        ignore_index=True,
    )

    result = cleaner.clean_southeast_power(raw, generation).set_index("plant_name")

    idle = result.loc["Yeongheung"]
    assert (idle["nox"], idle["sox"], idle["dust_tsp"]) == (0, 0, 0)
    assert idle["row_status"] == "active_reported"
    assert idle["row_status_basis"] == cleaner.IDLE_MONTH_BASIS
    bundang = result.loc["Bundang"]
    assert bundang["nox"] == 0
    assert pd.isna(bundang["sox"]) and pd.isna(bundang["dust_tsp"])


def test_a_month_the_export_covers_in_part_is_marked_partial() -> None:
    # The export starts on 2020-07-16: sixteen days of mass against a month of generation.
    raw = raw_frame(
        [row for row in daily_rows("영흥", "3호기", "202007", 31) if row["일자"] >= "20200716"]
        + daily_rows("영흥", "3호기", "202008", 31)
    )
    generation = pd.concat(
        [generation_row("영흥", "3").assign(일자=month) for month in ("202007", "202008")],
        ignore_index=True,
    )

    result = cleaner.clean_southeast_power(raw, generation).set_index("date")

    july, august = result.loc["2020-07-01"], result.loc["2020-08-01"]
    assert july["row_status"] == "active_partial"
    assert july["row_status_basis"] == cleaner.PARTIAL_MONTH_BASIS
    assert august["row_status"] == "active_reported"
    assert august["row_status_basis"] == "generation_and_derived_pollutants_reported"


def test_a_stack_missing_from_a_month_makes_its_unit_partial() -> None:
    raw = raw_frame(
        daily_rows("삼천포", "3A호기", "202101", 31)
        + daily_rows("삼천포", "3B호기", "202101", 31)
        + daily_rows("삼천포", "3A호기", "202102", 28)
    )
    generation = pd.concat(
        [generation_row().assign(일자=month) for month in ("202101", "202102")],
        ignore_index=True,
    )

    result = cleaner.clean_southeast_power(raw, generation).set_index("date")

    assert result.loc["2021-01-01", "row_status"] == "active_reported"
    assert result.loc["2021-02-01", "row_status_basis"] == cleaner.PARTIAL_MONTH_BASIS
