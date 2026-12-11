"""KEPCO plant pipeline: the generation companies' monthly reports to measured factors.

Reads: nothing on import. ``factor_table_path()`` points at data/uncalibrated_power_factors.csv.
Writes: nothing.
Decisions: none.

nzk-emissions reads the factor table through ``factor_table_path()`` (the same file as
``importlib.resources.files("nzk_emissions_kepco") / "data" / FACTOR_TABLE``) only when a run
asks for it with ``--power-factors kepco``. By default it uses power factors calibrated to
CAPSS, whether or not this plug-in is installed.

The rest of the package rebuilds that table from raw data. ``scrape`` downloads the reports of
the five KEPCO generation companies and KHNP, ``clean`` turns each company's report into one
schema, and ``combine`` and ``qc`` check and combine them into the monthly plant panel.
``r/kepco_monthly_analysis.R`` then computes the generation-weighted factors per fuel,
technology and year, and ``factors`` checks the packaged table against them.
``scrape.stack_properties`` builds the coal stack table from CREA 2021. ``plausibility``
checks the factors against the literature and against CAPSS, for research only.

The paths below are the workspace layout. Reference tables ship inside the package
(``REFERENCE_DIR``). Everything generated goes under the workspace root, which is
``NZK_EMISSIONS_KEPCO_HOME`` when set and the current directory otherwise.
"""

from __future__ import annotations

from importlib.resources import files
from importlib.resources.abc import Traversable
import os
from pathlib import Path

__version__ = "1.0.1"

# The interface with nzk-emissions: the factor table and its columns, which must be exactly
# nzk-emissions's UNCALIBRATED_COLUMNS (its factors/tables.py).
FACTOR_TABLE = "uncalibrated_power_factors.csv"
FACTOR_COLUMNS = (
    "uncalibrated_id",
    "group_id",
    "sector",
    "subsector",
    "technology",
    "pollutant",
    "factor",
    "unit",
    "activity_flow",
    "activity_flow_names",
    "factor_method",
    "source_key",
    "source_year",
    "basis",
    "note",
)


def factor_table_path() -> Traversable:
    """The packaged factor table nzk-emissions reads (``data/uncalibrated_power_factors.csv``)."""
    return files(__name__) / "data" / FACTOR_TABLE


# Packaged, read-only tables. Code never writes to them.
PACKAGE_ROOT = Path(__file__).resolve().parent
REFERENCE_DIR = PACKAGE_ROOT / "reference"
FACTOR_TABLE_PATH = PACKAGE_ROOT / "data" / FACTOR_TABLE


def _workspace_root() -> Path:
    configured = os.environ.get("NZK_EMISSIONS_KEPCO_HOME")
    return Path(configured).expanduser().resolve() if configured else Path.cwd().resolve()


# Generated files: disposable, never tracked.
WORKSPACE_ROOT = _workspace_root()
DATA_DIR = WORKSPACE_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
RESULTS_DIR = WORKSPACE_ROOT / "results"
RESULTS_DIAGNOSTICS_DIR = RESULTS_DIR / "diagnostics"
RESULTS_TABLES_DIR = RESULTS_DIR / "tables"
RESULTS_FIGURES_DIR = RESULTS_DIR / "figures"

# The generation companies' raw snapshots, one cleaned table per company, the combined
# monthly panel, and the factors R computes from it.
KEPCO_RAW_DIR = RAW_DIR / "kepco"
KEPCO_INTERIM_DIR = INTERIM_DIR / "kepco"
KEPCO_PROCESSED_DIR = PROCESSED_DIR / "kepco"
KEPCO_EMISSION_FACTORS_DIR = KEPCO_PROCESSED_DIR / "emission_factors"

# CAPSS 2021 (as nzk-emissions's `make inputs` fetches it), for the PM10, PM2.5 and BC shares
# and the EPSIS check.
CAPSS_2021_PATH = RAW_DIR / "capss" / "capss_2021_sigungu_source_fuel.xlsx"
