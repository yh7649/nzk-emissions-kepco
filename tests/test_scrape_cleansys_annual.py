from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd
import pytest

from nzk_emissions_kepco.scrape import cleansys_annual as cleansys

# Four rows of Midland's 2024 response (fetched 2026-12-03), without the address and
# business-number fields.
MIDLAND_2024 = [
    {
        "hcl_dscamt": None,
        "dscamt_sm": 3186603,
        "tsp_dscamt": 142993,
        "nox_dscamt": 1212244,
        "hf_dscamt": None,
        "examin_year": "2024",
        "nh3_dscamt": None,
        "co_dscamt": None,
        "sox_dscamt": 1831366,
        "fact_manage_nm": "한국중부발전㈜보령발전본부",
        "fact_code": "170030",
    },
    {
        "hcl_dscamt": None,
        "dscamt_sm": 232687,
        "tsp_dscamt": 3459,
        "nox_dscamt": 159597,
        "hf_dscamt": None,
        "examin_year": "2024",
        "nh3_dscamt": None,
        "co_dscamt": None,
        "sox_dscamt": 69631,
        "fact_manage_nm": "한국중부발전㈜신서천발전본부",
        "fact_code": "170070",
    },
    {
        "hcl_dscamt": 356,
        "dscamt_sm": 25154,
        "tsp_dscamt": 199,
        "nox_dscamt": 21347,
        "hf_dscamt": None,
        "examin_year": "2024",
        "nh3_dscamt": None,
        "co_dscamt": 3247,
        "sox_dscamt": 5,
        "fact_manage_nm": "한국중부발전㈜ 서울발전본부 원주그린열병합발전소",
        "fact_code": "170116",
    },
    {
        "hcl_dscamt": None,
        "dscamt_sm": 252064,
        "tsp_dscamt": None,
        "nox_dscamt": 252064,
        "hf_dscamt": None,
        "examin_year": "2024",
        "nh3_dscamt": None,
        "co_dscamt": None,
        "sox_dscamt": None,
        "fact_manage_nm": "한국중부발전㈜세종발전본부",
        "fact_code": "170301",
    },
]


def response(company: str, rows: list[dict], start: int = 2015, end: int = 2025) -> bytes:
    body = {
        "result": "S",
        "annualResultList": rows,
        "selectOrder": "",
        "s_year": str(start),
        "selectArea": "",
        "e_year": str(end),
        "selectCompDrop": "",
        "selectComp": cleansys.COMPANIES[company][0],
    }
    return json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()


def write_response(raw_dir: Path, company: str, rows: list[dict], end: int = 2025) -> Path:
    path = cleansys.raw_path(company, 2015, end, raw_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response(company, rows, end=end))
    return path


class Reply:
    def __init__(self, content: bytes) -> None:
        self.content = content

    def raise_for_status(self) -> None:
        pass


class Session:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.posts: list[dict] = []

    def post(self, url: str, **kwargs) -> Reply:
        self.posts.append({"url": url, **kwargs})
        return Reply(self.content)


def test_the_latest_year_follows_the_page_rule() -> None:
    assert cleansys.latest_year(dt.date(2026, 12, 3)) == 2025
    assert cleansys.latest_year(dt.date(2026, 6, 1)) == 2025
    assert cleansys.latest_year(dt.date(2026, 5, 31)) == 2024


def test_fetch_posts_the_page_form_as_an_xhr() -> None:
    session = Session(response("midland_power", MIDLAND_2024))
    content = cleansys.fetch(session, "midland_power", 2015, 2025)
    post = session.posts[0]
    assert content == session.content
    assert post["url"] == cleansys.QUERY_URL
    assert post["headers"]["X-Requested-With"] == "XMLHttpRequest"
    assert post["data"] == {
        "s_year": "2015",
        "e_year": "2025",
        "selectArea": "",
        "selectComp": "중부발전",
        "selectCompDrop": "",
        "selectOrder": "",
    }


def test_fetch_fails_when_the_server_does_not_answer_the_query() -> None:
    with pytest.raises(ValueError, match="session cookie"):
        cleansys.fetch(Session(b"{}"), "midland_power", 2015, 2025)
    with pytest.raises(ValueError, match="did not answer"):
        cleansys.fetch(Session(response("western_power", [])), "midland_power", 2015, 2025)


def test_read_annual_keeps_kg_and_leaves_unreported_pollutants_missing(tmp_path: Path) -> None:
    annual = cleansys.read_annual(write_response(tmp_path, "midland_power", MIDLAND_2024))
    boryeong = annual.set_index("fact_code").loc["170030"]
    assert boryeong["subsidiary_company"] == "Korea Midland Power"
    assert boryeong["year"] == 2024
    assert boryeong["nox_kg"] == 1212244.0
    sejong = annual.set_index("fact_code").loc["170301"]
    assert pd.isna(sejong["tsp_kg"]) and pd.isna(sejong["sox_kg"])


def test_read_annual_checks_the_file_is_the_named_query(tmp_path: Path) -> None:
    wrong_name = tmp_path / "midland.json"
    wrong_name.write_bytes(response("midland_power", MIDLAND_2024))
    with pytest.raises(ValueError, match="not named"):
        cleansys.read_annual(wrong_name)
    mismatch = cleansys.raw_path("western_power", 2015, 2025, tmp_path)
    mismatch.write_bytes(response("midland_power", MIDLAND_2024))
    with pytest.raises(ValueError, match="서부발전"):
        cleansys.read_annual(mismatch)


def test_facility_list_gives_each_code_its_years(tmp_path: Path) -> None:
    older = [dict(MIDLAND_2024[0], examin_year="2015")]
    annual = cleansys.read_annual(write_response(tmp_path, "midland_power", MIDLAND_2024 + older))
    listed = cleansys.facility_list(annual).set_index("fact_code")
    assert listed.loc["170030", "first_year"] == 2015
    assert listed.loc["170030", "last_year"] == 2024
    assert len(listed) == 4
