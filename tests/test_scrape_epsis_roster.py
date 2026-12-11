from __future__ import annotations

from pathlib import Path

from nzk_emissions_kepco.scrape import epsis_roster as epsis

# Two rows of 발전기 세부내역 for 2021 as served (fetched 2026-12-03), shortened to the fields
# the parser needs. The second row sets only the variables that change.
DETAILS_2021 = """
\tc1 = "기력";
\tc2 = "남제주#1";
\tc3 = "100000";
\tc4 = "1";
\tc5 = "100000";
\tc6 = "2006.9";
\tc7 = "신재생";
\tc8 = "바이오중유";
\tc12 = "남부발전㈜";
\tc18 = "제주 서귀포시 안덕면";

\tgridData.push({"year": "2021",
\t                "c1":c1,
\t                "c2":c2,
\t                "c3":c3,
\t                "c4":c4,
\t                "c5":c5,
\t                "c6":c6,
\t                "c7":c7,
\t                "c8":c8,
\t                "c12":c12,
\t                "c18":c18
\t                });

\tc2 = "남제주#2";
\tc6 = "2007.3";

\tgridData.push({"year": "2021",
\t                "c1":c1,
\t                "c2":c2,
\t                "c3":c3,
\t                "c4":c4,
\t                "c5":c5,
\t                "c6":c6,
\t                "c7":c7,
\t                "c8":c8,
\t                "c12":c12,
\t                "c18":c18
\t                });
"""

# One row of 발전기별 발전설비 (coal, 2026-12-03): three fields are variables, the rest literals.
GENERATORS_COAL = """
            var c1,c2,c3,c4,c5,c6,c7,c8,c9,c10,c11;
            gridData = [];
            \t\t\tc1 = "(주)GS반월열병합발전";
\t\t\t\t\t\tc2 = "반월열병합";
\t\t\t            c11 = "경기도 안산시";
                        gridData.push({"c1":c1,
                        \t\t\t"c2":c2,
                                    "c3":"1",
                                    "c4":"82.25",
                                    "c5":"정회원",
                                    "c6":"비중앙",
                                    "c7":"석탄",
                                    "c8":"기력",
                                    "c9":"집단에너지사업",
                                    "c10":"경기",
                                    "c11": c11

                                    });
"""


def test_parse_grid_reads_variables_and_literals_in_order() -> None:
    rows = epsis.parse_grid(DETAILS_2021)
    assert [row["c2"] for row in rows] == ["남제주#1", "남제주#2"]
    # A variable keeps its value until set again, as in the browser.
    assert rows[1]["c12"] == "남부발전㈜" and rows[1]["c6"] == "2007.3"
    assert rows[0]["year"] == "2021"
    (row,) = epsis.parse_grid(GENERATORS_COAL)
    assert row["c1"] == "(주)GS반월열병합발전" and row["c4"] == "82.25"
    assert row["c11"] == "경기도 안산시"


def test_read_details_names_the_grid_columns(tmp_path: Path) -> None:
    path = epsis.details_path(2021, tmp_path)
    path.write_text(DETAILS_2021, encoding="utf-8")
    details = epsis.read_details(path)
    assert path.name == "epsis_generator_details_2021.js"
    assert details["unit_name"].tolist() == ["남제주#1", "남제주#2"]
    assert details["year"].tolist() == [2021, 2021]
    assert details["unit_capacity_kw"].tolist() == [100000.0, 100000.0]
    assert details.loc[0, "company"] == "남부발전㈜"
    assert details.loc[0, "commissioned"] == "2006.9"
    assert details.loc[0, "boiler_maker"] == ""


def test_read_generators_takes_the_snapshot_date_from_its_folder(tmp_path: Path) -> None:
    import datetime as dt

    path = epsis.generators_path(dt.date(2026, 12, 3), "04", tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(GENERATORS_COAL, encoding="utf-8")
    generators = epsis.read_generators(path)
    assert path.parent.name == "epsis_generators_2026-12-03"
    assert generators.loc[0, "snapshot_date"] == "2026-12-03"
    assert generators.loc[0, "capacity_mw"] == 82.25
    assert generators.loc[0, "energy_source"] == "석탄"
    assert generators.loc[0, "district"] == "경기도 안산시"


def test_forms_match_what_the_pages_post() -> None:
    assert epsis.details_form(2021) == {
        "srchDate": "2021",
        "selGenGubun": "",
        "srchNm": "",
        "srchYn": "Y",
    }
    form = epsis.generators_form("10")
    assert form["selGensource"] == "10" and form["menuId"] == "020400"
    assert form["srchDate"] == ""
    assert set(epsis.ENERGY_SOURCES) >= {"01", "04", "10"}
