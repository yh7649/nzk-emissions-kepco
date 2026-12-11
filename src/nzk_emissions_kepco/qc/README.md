# qc

## What this step does
Flags outliers, gaps and integrity problems in each company's processed table and rebuilds the
combined panel from the checked tables.

## Reads
`data/processed/kepco/subsidiaries/` from `combine/`.

## Writes
The checked tables in place, the combined panel, and the QC tables in
`results/diagnostics/kepco_subsidiaries/`, for review and for `r/`.

## How the files fit together
`qc_checks.py` holds the checks. `combine/` calls it on every run, and `make qc` reruns it alone
without cleaning again.

## Decisions
| ID | Short name | Status | Where in the code |
|---|---|---|---|
| kepco-S3 | qc-step-name | decided | the folder, `make qc`, the `qc_*` columns |
| kepco-K14 | biomass-oil-sox-zeros-kept | decided | `qc_checks.py`: `check_subsidiary` |

## Start reading at
`qc_checks.py`, at `check_all`.
