from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from nzk_emissions_kepco.scrape.midland_power import generation_scraper


def test_generation_build_params_preserves_filters_and_replaces_secret() -> None:
    base_url, params = generation_scraper.build_params(
        api_url="https://example.test/data?ServiceKey=old&fixed=value",
        service_key="new-secret",
        page=2,
        per_page=500,
        start_month="202401",
        end_month="202402",
        plant_code="8414",
        unit_start="004",
        unit_end="005",
    )

    assert base_url == "https://example.test/data"
    assert params == {
        "fixed": "value",
        "ServiceKey": "new-secret",
        "pageNo": 2,
        "numOfRows": 500,
        "strDateS": "202401",
        "strDateE": "202402",
        "strOrgNo": "8414",
        "strHokiS": "004",
        "strHokiE": "005",
    }


def test_generation_fetches_until_header_total(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = [
        _generation_page(["원주", "제주"], total_count=3),
        _generation_page(["신서천"], total_count=3),
    ]

    def fake_request_page(**kwargs: object) -> tuple[ET.Element, str]:
        page = int(kwargs["page"])
        return responses[page - 1], f"https://example.test?pageNo={page}"

    monkeypatch.setattr(generation_scraper, "request_page", fake_request_page)
    rows, pages, urls = generation_scraper.fetch_all_pages(
        api_url="https://example.test",
        service_key="secret",
        start_month="202401",
        end_month="202401",
        per_page=2,
    )

    assert [row["orgnm"] for row in rows] == ["원주", "제주", "신서천"]
    assert len(pages) == 2
    assert urls == [
        "https://example.test?pageNo=1",
        "https://example.test?pageNo=2",
    ]


def test_existing_raw_outputs_are_protected(tmp_path: Path) -> None:
    existing = tmp_path / "raw.xml"
    existing.write_text("original", encoding="utf-8")

    with pytest.raises(FileExistsError, match="--overwrite"):
        generation_scraper.ensure_outputs_available([existing], overwrite=False)

    assert existing.read_text(encoding="utf-8") == "original"


def _generation_page(plants: list[str], total_count: int) -> ET.Element:
    items = "".join(f"<item><orgnm>{plant}</orgnm></item>" for plant in plants)
    return ET.fromstring(
        f"""\
<response>
  <header>
    <resultCode>00</resultCode>
    <resultMsg>정상입니다.</resultMsg>
    <totalCount>{total_count}</totalCount>
  </header>
  <body><items>{items}</items></body>
</response>
"""
    )
