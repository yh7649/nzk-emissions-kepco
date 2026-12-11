from __future__ import annotations

import pandas as pd
import pytest

from nzk_emissions_kepco.clean import plant_roster as roster
from nzk_emissions_kepco.scrape.epsis_roster import DETAILS_FIELDS


@pytest.mark.parametrize(
    ("served", "month"),
    [
        ("2013.5", "2013-05"),
        ("2009.10", "2009-10"),
        ("'13. 5", "2013-05"),
        ("`09. 9", "2009-09"),
        ("&lsquo;24. 6", "2024-06"),
        ("'22. 10", "2022-10"),
        ("2018..6", "2018-06"),
        ("200202", "2002-02"),
        ("77. 7('11. 9)", "1977-07"),
        ("'97. 7～8", "1997-07"),
        ("1987", "1987"),
        ("`99", "1999"),
        ("202. 7", ""),
        ("-", ""),
        ("", ""),
    ],
)
def test_commissioned_month_reads_every_spelling(served: str, month: str) -> None:
    assert roster.commissioned_month(served) == month


def _details(rows: list[tuple]) -> pd.DataFrame:
    """A table shaped like read_details's, with the given fields and the rest empty."""
    columns = ["year", "unit_name", "company", "unit_capacity_kw", "unit_count", "commissioned"]
    frame = pd.DataFrame(rows, columns=columns)
    frame["capacity_kw"] = frame["unit_capacity_kw"] * frame["unit_count"]
    return frame.reindex(columns=list(DETAILS_FIELDS.values()), fill_value="")


def test_build_units_follows_names_through_the_year_end_lists() -> None:
    details = _details(
        [
            (2012, "울산#1", "동서발전㈜", 200000, 1, "70.12"),
            (2013, "울산#1", "동서발전㈜", 200000, 1, "70.12"),
            (2012, "당진#5", "동서발전㈜", 500000, 1, "2005.10"),
            (2013, "당진#5", "동서발전㈜", 500000, 1, "2005.10"),
            # The same unit, spaced differently and with a revised month, in the last list.
            (2014, "당진 #5", "동서발전㈜", 500000, 1, "'05. 9"),
            # An island plant listed as two rows of different units.
            (2014, "가거도", "한국전력", 300, 1, "`04. 8"),
            (2014, "가거도", "한국전력", 250, 3, "`09. 9"),
        ]
    )
    units = roster.build_units(details).set_index(["unit_name", "commissioned_month"])
    assert len(units) == 4
    ulsan = units.loc[("울산#1", "1970-12")]
    assert (ulsan["first_year_listed"], ulsan["last_year_listed"]) == (2012, 2013)
    assert ulsan["retired_by_year"] == 2014
    assert ulsan["unit_capacity_mw"] == 200.0
    dangjin = units.loc[("당진 #5", "2005-09")]
    assert (dangjin["first_year_listed"], dangjin["last_year_listed"]) == (2012, 2014)
    assert pd.isna(dangjin["retired_by_year"])
    assert units.loc[("가거도", "2009-09"), "capacity_mw"] == 0.75


def test_check_opening_dates_uses_each_plants_own_units() -> None:
    units = pd.DataFrame(
        {
            "unit_name": ["영월 GT", "영월 ST", "호남#1", "호남#1", "당진#1"],
            "company": ["남부발전㈜", "남부발전㈜", "동서발전㈜", "-", "동서발전㈜"],
            "commissioned_month": ["2010-10", "2010-10", "1973-04", "1985-03", "1999"],
        }
    )
    crosswalk = pd.DataFrame(
        {
            "subsidiary_company": [
                "Korea Southern Power",
                "Korea East-West Power",
                "Korea East-West Power",
                "Korea Midland Power",
            ],
            "plant_name": ["Yeongwol", "Honam", "Dangjin", "Seoul"],
            "plant_opening_date": ["2010-01-01", "1973-04-01", "1999-06-01", "2019-11-01"],
            "epsis_units": [r"영월(GT|ST)", r"호남#\d", r"당진#\d+", ""],
        }
    )
    check = roster.check_opening_dates(units, crosswalk).set_index("plant_name")
    # The roster's 2010.1 was October stored as a number: EPSIS's text catches it.
    assert check.loc["Yeongwol", "status"] == "differs"
    assert check.loc["Yeongwol", "epsis_month"] == "2010-10"
    # A unit listed under another company does not count.
    assert check.loc["Honam", "status"] == "match"
    # A year without a month cannot date a plant.
    assert check.loc["Dangjin", "status"] == "no_epsis_unit"
    assert check.loc["Seoul", "status"] == "dated_elsewhere"
