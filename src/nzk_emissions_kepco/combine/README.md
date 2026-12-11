# combine

## What this step does
Combines four companies' cleaned tables (all but Midland) into the monthly plant panel. Each one
is QC-checked first, so the panel is never written unchecked.

## Reads
`data/interim/kepco/<company>/` from `clean/`, and the retirement tables in `reference/`.

## Writes
`data/processed/kepco/kepco_monthly_generation_emissions.csv` (the panel), its metadata and
README, and `data/processed/kepco/subsidiaries/`, for `r/kepco_monthly_analysis.R`. The QC
tables go to `results/diagnostics/kepco_subsidiaries/`.

## How the files fit together
`combiner.py` standardizes units, attaches retirement dates, calls `qc/qc_checks.py` on each
company and writes the panel. `make panel` runs the cleaners and then this step.

## Decisions
| ID | Short name | Status | Where in the code |
|---|---|---|---|
| kepco-K13 | midland-not-in-panel | decided | `combiner.py`: `DATASET_SPECS` |

## Start reading at
`combiner.py`, at `main`.
