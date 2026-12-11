# data

## What this folder holds
`uncalibrated_power_factors.csv`, the one table nzk-emissions reads from this plug-in. It holds
KEPCO's factors in kg/MWh of electricity generated, one row per factor group, GCAM technology
pattern and pollutant, with the KEPCO cohort (`source_key`), year and basis of each value.

## Reads
Nothing. It is a reviewed table.

## Writes
Nothing. Code never writes here. `make factors-refresh` writes a refreshed copy to `results/`,
which is reviewed and copied in by hand.

## How the files fit together
Its columns are `FACTOR_COLUMNS` in `__init__.py`, the same as nzk-emissions's table of factors
not calibrated to CAPSS. `factor_table_path()` returns its location.

## Decisions
As for `factors/`: K1, K4, K3, K6.

## Start reading at
The file itself, then `factors/refresh.py`.
