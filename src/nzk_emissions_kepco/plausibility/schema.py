"""Shared constants for the KEPCO emission factor plausibility check.

Reads: nothing.
Writes: nothing.
Decisions: none.
"""

from __future__ import annotations

from pathlib import Path

from nzk_emissions_kepco import (
    KEPCO_PROCESSED_DIR,
    REFERENCE_DIR,
    RESULTS_FIGURES_DIR,
    RESULTS_TABLES_DIR,
)

INPUT_PATH = KEPCO_PROCESSED_DIR / "kepco_monthly_generation_emissions.csv"
# The literature tables (literature_*.csv) ship with the other reference tables.
TABLE_OUTPUT_DIR = RESULTS_TABLES_DIR / "kepco" / "emission_factor_plausibility"
FIGURE_OUTPUT_DIR = RESULTS_FIGURES_DIR / "kepco" / "emission_factor_plausibility"

POLLUTANT_COLUMNS = {"NOx": "nox", "SOx": "sox", "TSP": "dust_tsp"}
COMBINED_POLLUTANT = "combined"
COMBINED_SCOPE = "NOx+SOx+TSP"
SEVERE_QC_SEVERITIES = {"critical"}

REFERENCE_FILES = {
    "benchmarks": "literature_benchmarks.csv",
    "crosswalk": "literature_plant_crosswalk.csv",
    "comparison_rules": "literature_comparison_rules.csv",
    "catalog": "literature_catalog.csv",
    "pdf_inventory": "literature_pdf_inventory.csv",
}

COMPARISON_CLASSES = {
    "A_exact_reproduction",
    "B_plant_pipeline_check",
    "C_aggregate_consistency_check",
    "D_contextual_benchmark",
    "X_not_comparable",
}
DIRECT_CHECK_CLASSES = {"A_exact_reproduction", "B_plant_pipeline_check"}
SMALL_EXTERNAL_EF_THRESHOLD = 1e-6

ANALYSIS_VARIANTS = {
    "reported": "All physically valid matched observations, retaining QC flags.",
    "qc_clean": "Reported variant excluding rows with severe QC errors.",
}


def reference_path(name: str, reference_dir: Path = REFERENCE_DIR) -> Path:
    """Return one tracked reference path of the plausibility check."""
    return reference_dir / REFERENCE_FILES[name]
