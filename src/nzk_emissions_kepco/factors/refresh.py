"""Check or refresh the KEPCO rows of the factor table.

Reads: data/uncalibrated_power_factors.csv (packaged), reference/kepco_capss_pm_size_ratios.csv
  and KEPCO's factors from r/kepco_monthly_analysis.R
  (kepco_annual_ef_distribution_long_by_fuel_technology.csv in
  data/processed/kepco/emission_factors/). It also reads CAPSS 2021
  (data/raw/capss/capss_2021_sigungu_source_fuel.xlsx) with nzk-emissions, and
  nzk-emissions's gcam_kaist_ef_group_capss_rules.csv for the BC fractions.
Writes: results/diagnostics/factors/uncalibrated_power_factors.csv (nothing with --check).
Decisions: K3, K4, K6 (nzk-emissions decisions).

The KEPCO pipeline (``nzk_emissions_kepco``, docs/factors.md) turns the generation companies'
stack-monitoring reports into generation-weighted factors per fuel, technology and year
(``kepco_annual_ef_distribution_long_by_fuel_technology.csv`` in the workspace). Each row of
``uncalibrated_power_factors.csv`` names its fuel-technology class (``source_key`` =
fuel/technology) and year, and its ``factor`` must equal KEPCO's factor for that class.
``--check`` fails when they differ, and ``--output`` writes a refreshed table to review and
copy into the package. Code never edits the package itself.

KEPCO measures NOx, SOx and total dust (TSP) only. PM10 and PM2.5 rows (``factor_method``
``kepco_tsp_capss_size``) take KEPCO's TSP factor times CAPSS 2021's PM10/TSP or PM2.5/TSP for
the power-plant category ``kepco_capss_pm_size_ratios.csv`` matches to the class (K4,
power-pm-from-kepco-tsp). CAPSS takes power-plant TSP from CEMS but computes PM10 and PM2.5
from fuel use, uncontrolled factors and control efficiency, so the ratio is a computed fine
fraction over a measured total, not a measured size split (docs/factors.md §2).

BC follows that PM2.5 (K6, power-bc-from-kepco-pm25). A ``kepco_pm25_capss_bc`` row is the
class's PM2.5 factor times CAPSS 2021's own BC/PM2.5 for the factor group (``pwr_oil`` and so
on), so BC can no longer exceed the PM2.5 it is part of. A group whose CAPSS BC is zero or not
estimated gets no BC row. The refresh adds missing BC rows and flags BC rows CAPSS no longer
supports. CAPSS has no BC for biomass, so ``pwr_biomass`` gets no BC row here, and
nzk-emissions' factor table and bundle leave biomass power BC blank (NE). Only nzk-emissions'
non-CO2 files for GCAM-KAIST write it, as 3.3% of CAPSS's PM2.5 (EMEP/EEA Guidebook 2023, 1.A.1 Table 3-8,
N23 (biomass-bc-oc-shares-of-pm25)).

The factor groups and the CAPSS reader belong to nzk-emissions, so the CAPSS ratios need it
installed next to this plug-in (the ``model`` extra). The rest of the module does not.

A KEPCO factor or ratio that is not a positive finite number is refused, not written. A
reported zero is not a measurement (K3, kepco-zeros-are-unmeasured), and ``nan`` would become a
missing mass downstream.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd

from nzk_emissions_kepco import (
    CAPSS_2021_PATH,
    FACTOR_COLUMNS,
    FACTOR_TABLE,
    FACTOR_TABLE_PATH,
    KEPCO_EMISSION_FACTORS_DIR,
    REFERENCE_DIR,
    RESULTS_DIAGNOSTICS_DIR,
)

# The three factor methods (``factor_method``), as nzk-emissions knows them.
MEASURED_METHOD = "kepco_annual_ef"
SIZE_METHOD = "kepco_tsp_capss_size"
BC_METHOD = "kepco_pm25_capss_bc"
PM_SIZE_RATIOS_FILENAME = "kepco_capss_pm_size_ratios.csv"
SIZE_POLLUTANTS = ("PM10", "PM2.5")
CAPSS_POWER_SOURCE = "에너지산업 연소"
CAPSS_POWER_FACILITIES = ("공공발전시설", "민간발전시설")
SCREENING_RULE = "operational_primary"
KEPCO_POLLUTANT_NAMES = {"NOx": "nox", "SOx": "sox", "TSP": "dust_tsp"}
DEFAULT_OUTPUT = RESULTS_DIAGNOSTICS_DIR / "factors" / FACTOR_TABLE
DEFAULT_KEPCO = (
    KEPCO_EMISSION_FACTORS_DIR / "kepco_annual_ef_distribution_long_by_fuel_technology.csv"
)


def model() -> SimpleNamespace:
    """What this plug-in takes from nzk-emissions: its CAPSS reader, factor groups and columns."""
    try:
        from nzk_emissions.config.paths import REFERENCE_DIR as MODEL_REFERENCE_DIR
        from nzk_emissions.factors.mapping import capss_group_mass, load_capss
        from nzk_emissions.factors.tables import (
            CAPSS_RULE_COLUMNS,
            CAPSS_RULES_FILENAME,
            UNCALIBRATED_COLUMNS,
        )
    except ImportError as error:
        raise ImportError(
            "the CAPSS ratios need nzk-emissions installed next to this plug-in "
            "(pip install -e .[model] after installing nzk-emissions; README.md)"
        ) from error
    return SimpleNamespace(
        REFERENCE_DIR=MODEL_REFERENCE_DIR,
        CAPSS_RULES_FILENAME=CAPSS_RULES_FILENAME,
        CAPSS_RULE_COLUMNS=CAPSS_RULE_COLUMNS,
        UNCALIBRATED_COLUMNS=UNCALIBRATED_COLUMNS,
        load_capss=load_capss,
        capss_group_mass=capss_group_mass,
    )


def load_kepco(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; build it with make factors (docs/factors.md)")
    kepco = pd.read_csv(path)
    return kepco.loc[kepco["ef_specification"] == SCREENING_RULE]


def capss_pm_size_ratios(capss: pd.DataFrame, split: pd.DataFrame) -> pd.DataFrame:
    """CAPSS PM10/TSP and PM2.5/TSP of the power-plant category matched to each KEPCO class."""
    power = capss.loc[
        (capss["capss_level1"] == CAPSS_POWER_SOURCE)
        & capss["capss_level2"].isin(CAPSS_POWER_FACILITIES)
    ]
    rows = []
    for row in split.itertuples(index=False):
        selected = power.loc[
            (power["capss_level3"] == row.capss_level3) & (power["capss_fuel"] == row.capss_fuel)
        ]
        label = f"{row.capss_level3} / {row.capss_fuel}"
        if row.capss_fuel_detail != "*":
            selected = selected.loc[selected["capss_fuel_detail"] == row.capss_fuel_detail]
            label += f" / {row.capss_fuel_detail}"
        tsp = float(selected["TSP"].sum())
        if tsp <= 0:
            raise ValueError(f"CAPSS has no power-plant TSP for {label}")
        for pollutant in SIZE_POLLUTANTS:
            rows.append(
                {
                    "source_key": f"{row.kepco_fuel}/{row.kepco_technology}",
                    "pollutant": pollutant,
                    "share": float(selected[pollutant].sum()) / tsp,
                    "capss_category": label,
                }
            )
    return pd.DataFrame(rows)


def load_pm_size_ratios(capss_path: Path = CAPSS_2021_PATH) -> pd.DataFrame:
    split = pd.read_csv(REFERENCE_DIR / PM_SIZE_RATIOS_FILENAME, dtype=str, keep_default_na=False)
    return capss_pm_size_ratios(model().load_capss(capss_path), split)


def capss_bc_fractions(capss_by_group: pd.DataFrame) -> dict[str, float]:
    """CAPSS's own BC/PM2.5 per factor group, for groups where CAPSS estimates both (K6)."""
    frame = capss_by_group.set_index("group_id")
    bc, pm25 = frame["BC"].astype(float), frame["PM2.5"].astype(float)
    keep = (bc > 0) & (pm25 > 0)
    return {str(group): float(bc[group] / pm25[group]) for group in frame.index[keep]}


def load_bc_fractions(capss_path: Path = CAPSS_2021_PATH) -> dict[str, float]:
    nzk = model()
    rules = pd.read_csv(
        nzk.REFERENCE_DIR / nzk.CAPSS_RULES_FILENAME, dtype=str, keep_default_na=False
    )
    # capss_group_mass also returns the CAPSS mass no group takes, which BC does not need.
    mass, _ = nzk.capss_group_mass(nzk.load_capss(capss_path), rules[list(nzk.CAPSS_RULE_COLUMNS)])
    return capss_bc_fractions(mass)


def _positive(value: float, what: str) -> float:
    """Refuse a factor or ratio that is not a positive finite number (K3)."""
    if not math.isfinite(value) or value <= 0:
        raise ValueError(
            f"{what} is {value!r}; an uncalibrated factor must be a positive measured number, so "
            "the row cannot be refreshed (remove it, or fix the KEPCO table, instead of writing it)"
        )
    return value


def _bc_id(pm25_id: str) -> str:
    return re.sub(r"pm25$", "bc", pm25_id) if pm25_id.endswith("pm25") else f"{pm25_id}_bc"


def refresh(
    uncalibrated: pd.DataFrame,
    kepco: pd.DataFrame,
    size_ratios: pd.DataFrame | None = None,
    bc_fractions: dict[str, float] | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """The factor table with KEPCO's factors and bases filled in, and every change made.

    ``bc_fractions`` (CAPSS BC/PM2.5 per group) turns on BC (K6): each PM2.5 row of a group with
    a fraction gets a BC row, added if missing. Without it, existing BC rows are reported
    unrefreshed.
    """
    uncalibrated = uncalibrated.copy()
    changes: list[str] = []
    rows = uncalibrated.loc[uncalibrated["factor_method"].isin({MEASURED_METHOD, SIZE_METHOD})]
    for index, row in rows.iterrows():
        row_id = row["uncalibrated_id"]
        fuel, technology = row["source_key"].split("/")
        sized = row["factor_method"] == SIZE_METHOD
        measured = "TSP" if sized else row["pollutant"]
        match = kepco.loc[
            (kepco["fuel_type_clean"] == fuel)
            & (kepco["technology"] == technology)
            & (kepco["year"] == int(row["source_year"]))
            & (kepco["pollutant"] == KEPCO_POLLUTANT_NAMES.get(measured, ""))
        ]
        if len(match) != 1:
            changes.append(f"{row_id}: KEPCO has {len(match)} rows for this fuel-technology class")
            continue
        found = match.iloc[0]
        measured_value = _positive(
            float(found["ef_kg_per_mwh"]),
            f"{row_id}: KEPCO's {measured} factor for {row['source_key']} {row['source_year']}",
        )
        factor = f"{measured_value:.6g}"
        basis = (
            f"KEPCO CEMS, generation-weighted over {int(found['plant_count'])} plant(s), "
            f"{float(found['generation_coverage_pct']):.0%} of fuel-technology class generation"
        )
        if sized:
            share = (
                size_ratios.loc[
                    (size_ratios["source_key"] == row["source_key"])
                    & (size_ratios["pollutant"] == row["pollutant"])
                ]
                if size_ratios is not None
                else pd.DataFrame()
            )
            if len(share) != 1:
                changes.append(f"{row_id}: no CAPSS size ratio for this fuel-technology class")
                continue
            ratio = _positive(
                float(share.iloc[0]["share"]),
                f"{row_id}: CAPSS {row['pollutant']}/TSP for {row['source_key']}",
            )
            factor = f"{measured_value * ratio:.6g}"
            basis = (
                f"KEPCO TSP {measured_value:.6g} kg/MWh ({basis}) x CAPSS 2021 "
                f"{row['pollutant']}/TSP {ratio:.3f} ({share.iloc[0]['capss_category']}, "
                "public and private power plants)"
            )
        _record(uncalibrated, index, row, factor, basis, changes)
    uncalibrated = _refresh_bc(uncalibrated, bc_fractions, changes)
    return uncalibrated, changes


def _record(
    uncalibrated: pd.DataFrame,
    index: object,
    row: pd.Series,
    factor: str,
    basis: str,
    changes: list[str],
) -> None:
    old = pd.to_numeric(pd.Series([row["factor"]]).replace("", np.nan), errors="coerce").iloc[0]
    if pd.isna(old) or not np.isclose(float(old), float(factor), rtol=1e-6):
        changes.append(f"{row['uncalibrated_id']}: factor {row['factor']} -> {factor}")
    if row["basis"] != basis:
        changes.append(f"{row['uncalibrated_id']}: basis changed")
    uncalibrated.at[index, "factor"] = factor
    uncalibrated.at[index, "basis"] = basis


def _refresh_bc(
    uncalibrated: pd.DataFrame, bc_fractions: dict[str, float] | None, changes: list[str]
) -> pd.DataFrame:
    """BC rows from the (refreshed) PM2.5 rows and each group's CAPSS BC/PM2.5 (K6)."""
    existing = uncalibrated.loc[uncalibrated["factor_method"] == BC_METHOD]
    if bc_fractions is None:
        changes += [
            f"{row_id}: no CAPSS BC fraction to refresh it"
            for row_id in existing["uncalibrated_id"]
        ]
        return uncalibrated
    pm25 = uncalibrated.loc[
        (uncalibrated["factor_method"] == SIZE_METHOD) & (uncalibrated["pollutant"] == "PM2.5")
    ]
    covered = set()
    added: dict[object, pd.Series] = {}
    for position, row in pm25.iterrows():
        match = existing.loc[
            (existing["group_id"] == row["group_id"])
            & (existing["source_key"] == row["source_key"])
        ]
        share = bc_fractions.get(row["group_id"])
        if share is None:
            # CAPSS has no BC for this group: no BC row, never a zero (K6).
            changes += [
                f"{row_id}: CAPSS 2021 has no BC for {row['group_id']}; remove this row (K6)"
                for row_id in match["uncalibrated_id"]
            ]
            covered.update(match.index)
            continue
        share = _positive(share, f"CAPSS BC/PM2.5 of {row['group_id']}")
        pm25_factor = _positive(float(row["factor"]), f"{row['uncalibrated_id']}: PM2.5 factor")
        factor = f"{pm25_factor * share:.6g}"
        basis = (
            f"KEPCO PM2.5 {pm25_factor:.6g} kg/MWh ({row['uncalibrated_id']}) x CAPSS 2021 "
            f"BC/PM2.5 {share:.3f} of {row['group_id']} (K6)"
        )
        if match.empty:
            new = row.copy()
            new["uncalibrated_id"] = _bc_id(row["uncalibrated_id"])
            new["pollutant"] = "BC"
            new["factor_method"] = BC_METHOD
            new["factor"] = factor
            new["basis"] = basis
            added[position] = new
            changes.append(f"{new['uncalibrated_id']}: added, factor {factor} (K6)")
            continue
        for index, bc in match.iterrows():
            covered.add(index)
            _record(uncalibrated, index, bc, factor, basis, changes)
    for _, bc in existing.drop(index=list(covered), errors="ignore").iterrows():
        changes.append(
            f"{bc['uncalibrated_id']}: no PM2.5 row for its fuel-technology class to derive it from"
        )
    if not added:
        return uncalibrated
    # Each new BC row goes right after the PM2.5 row it is derived from.
    rows = []
    for index, row in uncalibrated.iterrows():
        rows.append(row)
        if index in added:
            rows.append(added[index])
    return pd.DataFrame(rows).reset_index(drop=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--kepco", type=Path, default=DEFAULT_KEPCO, help="KEPCO factor table")
    parser.add_argument(
        "--capss",
        type=Path,
        default=CAPSS_2021_PATH,
        help="CAPSS 2021 for the size ratios and BC fractions",
    )
    parser.add_argument("--check", action="store_true", help="fail if the package differs")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    uncalibrated = pd.read_csv(FACTOR_TABLE_PATH, dtype=str, keep_default_na=False)
    sized = (uncalibrated["factor_method"] == SIZE_METHOD).any()
    try:
        size_ratios = load_pm_size_ratios(args.capss) if sized else None
        bc_fractions = load_bc_fractions(args.capss) if sized else None
        refreshed, changes = refresh(
            uncalibrated, load_kepco(args.kepco), size_ratios, bc_fractions
        )
    except (ImportError, FileNotFoundError, ValueError) as error:
        sys.exit(f"factor table not refreshed: {error}")
    if args.check:
        if changes:
            sys.exit("factor table differs from KEPCO:\n  " + "\n  ".join(changes))
        print(f"{FACTOR_TABLE}: KEPCO rows match {args.kepco.name}")
        return
    args.output.parent.mkdir(parents=True, exist_ok=True)
    refreshed[list(FACTOR_COLUMNS)].to_csv(args.output, index=False)
    print("\n".join(changes) or "no changes")
    print(f"wrote {args.output}; review it and copy it to {FACTOR_TABLE_PATH}")


if __name__ == "__main__":
    main()
