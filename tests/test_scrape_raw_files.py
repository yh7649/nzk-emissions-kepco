from __future__ import annotations

from pathlib import Path

import pytest

from nzk_emissions_kepco.scrape.raw_files import asset_name, build, classify


def test_each_raw_folder_is_sorted_by_whether_its_source_can_serve_it_again() -> None:
    assert classify("khnp/khnp_daily_generation.csv").availability == "release"
    assert classify("midland_power/generation/midland.csv").availability == "release"
    assert classify("epsis_roster/epsis_generator_details_2021.js").availability == "source"
    assert classify(
        "epsis_roster/epsis_generators_2026-12-03/epsis_generators_04.js"
    ).availability == ("release")
    assert classify("crea/HIA_South-Korea_April-2021.pdf").availability == "source"
    assert classify("cleansys/cleansys_annual_midland_power_2015_2025.json").availability == (
        "source"
    )
    with pytest.raises(ValueError, match="matched 0"):
        classify("unknown_company/file.csv")
    # The teammate's roster was replaced by EPSIS's lists, and Midland's data-request
    # workbook by CleanSYS: neither is an input any more.
    with pytest.raises(ValueError, match="matched 0"):
        classify("province_level_power/province_level_power.xlsx")
    with pytest.raises(ValueError, match="matched 0"):
        classify("midland_power/provider_responses/workbook.xlsx")


def test_asset_names_are_flat_and_ascii() -> None:
    assert asset_name("khnp/khnp_daily_generation.csv") == "khnp__khnp_daily_generation.csv"
    korean = asset_name("southeast_power/영흥 배출량(2021년).xlsx")
    assert korean.isascii() and korean.endswith(".xlsx") and "/" not in korean


def test_build_records_every_file_with_its_checksum(tmp_path: Path) -> None:
    (tmp_path / "khnp").mkdir()
    (tmp_path / "khnp" / "a.csv").write_bytes(b"alpha")
    (tmp_path / "crea").mkdir()
    (tmp_path / "crea" / "report.pdf").write_bytes(b"pdf")
    table = build(tmp_path).set_index("path")
    assert table.loc["kepco/khnp/a.csv", "release_asset"] == "khnp__a.csv"
    assert table.loc["kepco/crea/report.pdf", "release_asset"] == ""
    assert table.loc["kepco/crea/report.pdf", "availability"] == "source"
    assert table.loc["kepco/khnp/a.csv", "sha256"].startswith("8ed3f6ad")
