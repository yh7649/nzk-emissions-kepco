# reference

## What this folder holds
Reviewed tables the pipeline reads. They are the company fuel-code and technology mappings,
plant locations, geography and retirement dates with their official evidence, name aliases, coal
stack properties, the CAPSS size-ratio matches, the CleanSYS facility codes, the raw-file record,
the literature values for the plausibility check, and the power rows nzk-emissions's factor build
gives with the factor table (`kepco_expected_power_rows.csv`, checked by
`tests/test_factors_model.py`).

## Reads
Nothing. These are tracked inputs.

## Writes
Nothing. Code never writes here. Rebuilt tables go to `results/` for review.

## How the files fit together
`kepco_*` tables serve `scrape/`, `clean/`, `combine/` and `factors/`. `literature_*` tables
and `kepco_cleansys_facilities.csv` serve `plausibility/`. `kepco_raw_files.csv` records every
raw file by path and SHA-256, and the `*_official_evidence.csv` tables give the source of each
reviewed value. The `epsis_units` column of `kepco_plant_location_dates.csv` names each plant's
units in EPSIS's unit list, which `make roster` checks the plant's opening date against.

## Decisions
None recorded.

## Start reading at
`kepco_raw_files.csv` and `kepco_plant_location_dates.csv`.
