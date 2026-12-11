from __future__ import annotations

import pandas as pd
import pytest

from nzk_emissions_kepco.clean.eastwest_power import cleaner
from nzk_emissions_kepco.clean.schema import THERMAL_OUTPUT_COLUMNS, WITHHELD_POLLUTANTS_BASIS


def test_clean_eastwest_power_standardizes_schema_and_preserves_rows() -> None:
    raw = pd.DataFrame(
        [
            {
                "날짜": "2023-12-01",
                "먼지(TSP)": "1.25",
                "발전량(MWh)": "2000.5",
                "발전소명": "한국동서발전㈜ 당진발전본부",
                "발전용량(MW)": "500",
                "질소산화물(NOx)": "10.5",
                "호기": "1",
                "황산화물(SOx)": "",
            },
            {
                "날짜": "2023-12-01",
                "먼지(TSP)": None,
                "발전량(MWh)": "1000",
                "발전소명": "한국동서발전㈜울산발전본부",
                "발전용량(MW)": "150",
                "질소산화물(NOx)": "2",
                "호기": "10",
                "황산화물(SOx)": None,
            },
        ],
        columns=cleaner.SOURCE_COLUMNS,
    )

    result = cleaner.clean_eastwest_power(raw)

    assert list(result.columns) == THERMAL_OUTPUT_COLUMNS
    assert len(result) == 2
    assert result.loc[0, "date"] == pd.Timestamp("2023-12-01")
    assert result.loc[0, "plant_name"] == "Dangjin"
    assert result.loc[0, "plant_number"] == 1
    assert result.loc[0, "plant_opening_date"] == pd.Timestamp("1999-06-01")
    assert pd.isna(result.loc[0, "plant_closing_date"])
    assert result.loc[0, "plant_latitude"] == pytest.approx(37.0578508)
    assert result.loc[0, "plant_longitude"] == pytest.approx(126.5084675)
    assert result.loc[0, "fuel_type"] == "coal"
    assert result.loc[0, "technology"] == "conventional_steam_turbine"
    assert result.loc[1, "fuel_type"] == "natural_gas"
    assert pd.isna(result.loc[0, "sox"])
    assert result.loc[0, "emissions_mass_unit"] == "metric_tonnes"
    assert str(result["plant_number"].dtype) == "Int64"
    assert str(result["plant_latitude"].dtype) == "Float64"
    assert str(result["nox"].dtype) == "Float64"
    assert result.loc[0, "reporting_unit_id"] == "eastwest_power:Dangjin:1"
    assert result.loc[0, "reporting_start_date"] == pd.Timestamp("2023-12-01")
    assert pd.isna(result.loc[0, "reporting_end_date"])
    assert result.loc[0, "observation_level"] == "generating_unit"
    assert result.loc[0, "generation_source"] == "eastwest_monthly_combined_source"
    assert result.loc[0, "generation_coverage_status"] == "reported"
    assert result.loc[0, "row_status"] == "active_reported"
    assert result.loc[0, "row_status_basis"] == "generation_and_at_least_one_pollutant_reported"
    assert result.loc[0, "pollutant_data_pattern"] == "nox_dust"
    assert result.loc[1, "row_status"] == "active_reported"
    assert result.loc[1, "row_status_basis"] == "generation_and_at_least_one_pollutant_reported"
    assert result.loc[1, "pollutant_data_pattern"] == "nox_only"


@pytest.mark.parametrize(
    ("plant", "unit", "expected"),
    [
        ("한국동서발전㈜ 당진발전본부", 10, "coal"),
        ("한국동서발전㈜동해바이오발전본부", 1, "coal"),
        ("한국동서발전㈜신호남건설추진본부", 2, "coal"),
        ("한국동서발전㈜울산발전본부", 6, "oil"),
        ("한국동서발전㈜울산발전본부", 7, "natural_gas"),
        ("한국동서발전㈜일산발전본부", 1, "natural_gas"),
    ],
)
def test_classify_fuel_type(plant: str, unit: int, expected: str) -> None:
    assert cleaner.classify_fuel_type(plant, unit) == expected


def test_clean_eastwest_power_rejects_source_schema_change() -> None:
    with pytest.raises(ValueError, match="Unexpected East-West Power source columns"):
        cleaner.clean_eastwest_power(pd.DataFrame({"날짜": ["2023-12-01"]}))


def test_row_status_marks_rows_before_first_reported_activity() -> None:
    rows = [
        {
            "날짜": "2023-11-01",
            "먼지(TSP)": None,
            "발전량(MWh)": None,
            "발전소명": "한국동서발전㈜ 당진발전본부",
            "발전용량(MW)": "500",
            "질소산화물(NOx)": None,
            "호기": "1",
            "황산화물(SOx)": None,
        },
        {
            "날짜": "2023-12-01",
            "먼지(TSP)": "1.25",
            "발전량(MWh)": "2000.5",
            "발전소명": "한국동서발전㈜ 당진발전본부",
            "발전용량(MW)": "500",
            "질소산화물(NOx)": "10.5",
            "호기": "1",
            "황산화물(SOx)": "5.0",
        },
    ]
    result = cleaner.clean_eastwest_power(pd.DataFrame(rows, columns=cleaner.SOURCE_COLUMNS))

    assert result["row_status"].tolist() == ["inactive_placeholder", "active_reported"]
    assert result.loc[0, "row_status_basis"] == "before_first_reported_activity"
    assert result.loc[1, "reporting_start_date"] == pd.Timestamp("2023-12-01")
    assert result.loc[0, "reporting_unit_id"] == result.loc[1, "reporting_unit_id"]


def _dangjin(date: str, nox: str | None, sox: str | None, dust: str | None) -> dict[str, object]:
    return {
        "날짜": date,
        "먼지(TSP)": dust,
        "발전량(MWh)": "580883.746",
        "발전소명": "한국동서발전㈜ 당진발전본부",
        "발전용량(MW)": "1020",
        "질소산화물(NOx)": nox,
        "호기": "9",
        "황산화물(SOx)": sox,
    }


def test_withheld_year_keeps_generation_and_leaves_pollutants_missing() -> None:
    # Dangjin 9 as published: December 2023 reads normally, but January 2024 carries its
    # pollutants in the wrong columns (NOx 0.90 t beside dust 37.66 t).
    raw = pd.DataFrame(
        [
            _dangjin("2023-12-01", "45.471", "54.25", "1.302"),
            _dangjin("2024-01-01", "0.90", "33.18", "37.66"),
        ],
        columns=cleaner.SOURCE_COLUMNS,
    )

    result = cleaner.clean_eastwest_power(raw)

    assert 2024 in cleaner.WITHHELD_POLLUTANT_YEARS
    december, january = result.iloc[0], result.iloc[1]
    assert december["nox"] == pytest.approx(45.471)
    assert december["row_status"] == "active_reported"
    assert december["row_status_basis"] == "generation_and_at_least_one_pollutant_reported"
    assert january[["nox", "sox", "dust_tsp"]].isna().all()
    assert january["energy_generated_mwh"] == pytest.approx(580883.746)
    assert january["energy_capacity_mw"] == pytest.approx(1020)
    assert january["row_status"] == "active_partial"
    assert january["row_status_basis"] == WITHHELD_POLLUTANTS_BASIS
    # The data pattern still says what the source published.
    assert january["pollutant_data_pattern"] == "nox_sox_dust"


def test_withheld_year_row_without_published_pollutants_is_not_withheld() -> None:
    raw = pd.DataFrame([_dangjin("2024-01-01", None, None, None)], columns=cleaner.SOURCE_COLUMNS)

    result = cleaner.clean_eastwest_power(raw)

    assert result.loc[0, "row_status"] == "active_partial"
    assert result.loc[0, "row_status_basis"] == "generation_reported_without_pollutants"


def test_withheld_pollutants_records_the_published_values() -> None:
    raw = pd.DataFrame(
        [
            _dangjin("2023-12-01", "45.471", "54.25", "1.302"),
            _dangjin("2024-01-01", "0.90", "33.18", "37.66"),
        ],
        columns=cleaner.SOURCE_COLUMNS,
    )

    withheld = cleaner.withheld_pollutants(raw)

    assert len(withheld) == 1
    row = withheld.iloc[0]
    assert row["date"] == pd.Timestamp("2024-01-01")
    assert row["plant_name"] == "Dangjin"
    assert row["plant_number"] == 9
    assert row["published_nox_tonnes"] == pytest.approx(0.90)
    assert row["published_sox_tonnes"] == pytest.approx(33.18)
    assert row["published_dust_tsp_tonnes"] == pytest.approx(37.66)
    assert row["reason"] == cleaner.WITHHELD_POLLUTANT_YEARS[2024]
