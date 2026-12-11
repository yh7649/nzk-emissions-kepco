"""The packaged factor table, the one file nzk-emissions reads from this plug-in."""

from __future__ import annotations

import numpy as np
import pandas as pd

from nzk_emissions_kepco import FACTOR_COLUMNS, FACTOR_TABLE_PATH, factor_table_path
from nzk_emissions_kepco.factors.refresh import BC_METHOD, MEASURED_METHOD, SIZE_METHOD


def load_table() -> pd.DataFrame:
    with factor_table_path().open(encoding="utf-8") as handle:
        return pd.read_csv(handle, dtype=str, keep_default_na=False)


def test_the_factor_table_ships_inside_the_package() -> None:
    assert factor_table_path().is_file()
    assert str(factor_table_path()) == str(FACTOR_TABLE_PATH)


def test_its_columns_are_the_interface_with_nzk_emissions() -> None:
    assert tuple(load_table().columns) == FACTOR_COLUMNS


def test_every_factor_is_a_positive_measured_number() -> None:
    # A reported zero is not a measurement, and nan would become a missing mass (K3).
    table = load_table()
    factors = pd.to_numeric(table["factor"])
    assert np.isfinite(factors).all() and (factors > 0).all()
    assert table["uncalibrated_id"].is_unique
    assert set(table["unit"]) == {"kg/MWh"}


def test_every_row_names_its_kepco_class_and_year() -> None:
    table = load_table()
    assert table["source_key"].str.fullmatch(r"[a-z_]+/[a-z_]+").all()
    assert table["source_year"].str.fullmatch(r"\d{4}").all()
    assert (table["basis"] != "").all()


def test_it_covers_only_power_groups_with_the_models_methods() -> None:
    table = load_table()
    assert set(table["group_id"]) <= {"pwr_coal", "pwr_gas", "pwr_oil", "pwr_biomass"}
    assert set(table["factor_method"]) == {MEASURED_METHOD, SIZE_METHOD, BC_METHOD}
    assert set(table.loc[table["factor_method"] == MEASURED_METHOD, "pollutant"]) <= {
        "NOx",
        "SOx",
        "TSP",
    }
    sized = table.loc[table["factor_method"] == SIZE_METHOD]
    assert set(sized["pollutant"]) == {"PM10", "PM2.5"}
    # BC (K6) only follows a PM2.5 factor of the same class. CAPSS has no biomass BC, so the
    # plug-in has no biomass BC row. nzk-emissions' non-CO2 files set it
    # (N23 (biomass-bc-oc-shares-of-pm25)).
    bc = table.loc[table["factor_method"] == BC_METHOD]
    assert set(bc["pollutant"]) == {"BC"}
    pm25 = sized.loc[sized["pollutant"] == "PM2.5"]
    assert set(zip(bc["group_id"], bc["source_key"])) <= set(
        zip(pm25["group_id"], pm25["source_key"])
    )
    assert "pwr_biomass" not in set(bc["group_id"])


def test_gas_has_nox_only() -> None:
    # KEPCO's reported zeros for gas SOx and dust are not measurements (K3), so gas has NOx only:
    # combined cycle from KEPCO's 2021 class, steam/CT from its one 2022 plant (K1).
    table = load_table()
    gas = table.loc[table["group_id"] == "pwr_gas"].set_index("uncalibrated_id")
    assert set(gas["pollutant"]) == {"NOx"}
    assert gas.at["kepco_gas_cc_nox", "source_key"] == "natural_gas/combined_cycle_gas_turbine"
    assert gas.at["kepco_gas_cc_nox", "source_year"] == "2021"
    assert gas.at["kepco_gas_steam_nox", "source_key"] == "natural_gas/conventional_steam_turbine"
    assert gas.at["kepco_gas_steam_nox", "source_year"] == "2022"


def test_git_tracks_the_package_data_folder() -> None:
    # A bare `data/` in .gitignore would also hide src/nzk_emissions_kepco/data/.
    gitignore = (FACTOR_TABLE_PATH.parents[3] / ".gitignore").read_text(encoding="utf-8")
    assert "data/" not in [line.strip() for line in gitignore.splitlines()]
