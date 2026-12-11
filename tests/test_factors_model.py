"""What nzk-emissions takes from the plug-in, and what the factor check takes from nzk-emissions.

These run only when nzk-emissions is installed next to the plug-in.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
from pathlib import Path

import pandas as pd
import pytest

from nzk_emissions_kepco import FACTOR_COLUMNS, FACTOR_TABLE_PATH, REFERENCE_DIR
from nzk_emissions_kepco.factors.refresh import model

pytest.importorskip("nzk_emissions", reason="nzk-emissions is not installed next to the plug-in")


def test_the_model_reads_the_same_factor_columns() -> None:
    assert tuple(model().UNCALIBRATED_COLUMNS) == FACTOR_COLUMNS


def test_the_model_offers_what_the_capss_ratios_need() -> None:
    nzk = model()
    assert callable(nzk.load_capss) and callable(nzk.capss_group_mass)
    assert (nzk.REFERENCE_DIR / nzk.CAPSS_RULES_FILENAME).is_file()
    assert {"group_id", "assignment"} <= set(nzk.CAPSS_RULE_COLUMNS)


def test_the_model_loads_and_checks_the_packaged_table() -> None:
    from nzk_emissions.factors.power_factors import load_power_factors
    from nzk_emissions.factors.tables import load_ef_tables

    # Installing the plug-in does not change the default. A run asks for KEPCO's factors.
    assert load_power_factors().choice == "capss_only"
    power = load_power_factors("kepco")
    assert power.choice == "kepco"
    assert power.plugin_version == importlib.metadata.version("nzk-emissions-kepco")
    assert power.table_sha256 == hashlib.sha256(FACTOR_TABLE_PATH.read_bytes()).hexdigest()
    tables = load_ef_tables(power_factors=power)  # runs the model's validate_ef_tables
    assert len(tables.uncalibrated) == len(power.uncalibrated) > 0


def test_the_models_power_rows_with_this_table_are_the_pinned_ones(tmp_path: Path) -> None:
    # The power rows nzk-emissions's factor build gives with this table, on the reference
    # scenario: kepco_expected_power_rows.csv pins them as nzk-emissions's expected factor table
    # pins the rest (its make ef-groups POWER_FACTORS=kepco writes them as a candidate).
    from nzk_emissions.config.paths import DEFAULT_CAPSS_PATH
    from nzk_emissions.factors.cli import build_ef_groups
    from nzk_emissions.factors.expected import compare_expected
    from nzk_emissions.run.activity import ACTIVITY_FILENAME, DEFAULT_OUTPUT_DIR

    activity = DEFAULT_OUTPUT_DIR / ACTIVITY_FILENAME
    if not (activity.exists() and DEFAULT_CAPSS_PATH.exists()):
        pytest.skip("needs nzk-emissions's workspace: its activity table and CAPSS 2021")
    build_ef_groups(power_factors="kepco", capss_2015_path=None, output_dir=tmp_path)
    built = pd.read_csv(tmp_path / "gcam_kaist_ef_group_detail.csv")
    built = built.loc[built["group_status"].str.startswith("kepco_")]
    pinned = pd.read_csv(
        REFERENCE_DIR / "kepco_expected_power_rows.csv", dtype=str, keep_default_na=False
    )
    assert compare_expected(pinned, built) == []
