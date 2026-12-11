# factors

## What this step does
Checks the packaged factor table (`data/uncalibrated_power_factors.csv`) against the factors R
computes from the panel, and writes a refreshed table for review.

## Reads
KEPCO's factors per fuel, technology and year from `r/kepco_monthly_analysis.R`
(`data/processed/kepco/emission_factors/`), `reference/kepco_capss_pm_size_ratios.csv`, and
CAPSS 2021 through nzk-emissions's CAPSS reader and factor groups (the optional `model` extra).

## Writes
`make factors-refresh` writes `results/diagnostics/factors/uncalibrated_power_factors.csv`, to
review and copy into `data/` by hand. `make factors-check` writes nothing. `handoff_workbook.py`
writes the editable workbook of the factors to `results/tables/kepco/annual_handoff/`.

## How the files fit together
`refresh.py` recomputes each row. NOx, SOx and TSP are as KEPCO measured them, PM10 and PM2.5
are KEPCO's dust times CAPSS's size shares, and BC is that PM2.5 times CAPSS's BC/PM2.5.
`handoff_workbook.py` runs at the end of `r/kepco_monthly_analysis.R`.

## Decisions
These are nzk-emissions decisions.

- K1: power uses KEPCO's factors by fuel and technology, with no CAPSS scaling.
- K4: PM10 and PM2.5 from CAPSS's size shares.
- K3: a factor must be a positive measured number (open).
- K8 (withdrawn): gas NOx stays on KEPCO's factor.
- K6: BC from CAPSS's BC/PM2.5 (open).

CAPSS has no BC for biomass, so the plug-in writes no biomass BC row, and nzk-emissions' factor
table and bundle leave biomass power BC blank (NE). Only nzk-emissions' non-CO2 files for
GCAM-KAIST write it, as 3.3% of CAPSS's PM2.5 (EMEP/EEA Guidebook 2023, 1.A.1 Table 3-8, N23
(biomass-bc-oc-shares-of-pm25)).

## Start reading at
`refresh.py`, at `refresh`.
