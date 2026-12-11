# r

## What this step does
Computes KEPCO's generation-weighted emission factors per fuel, technology and year from the
monthly plant panel (`make factors`), with tables and figures.

## Reads
`data/processed/kepco/` from `combine/` (`make panel`).

## Writes
`data/processed/kepco/emission_factors/` for `factors/` (`make factors-check`), and tables,
figures, objects and models under `results/`.

## How the files fit together
`kepco_monthly_analysis.R` is the main script. `ef_eligibility.R` holds the rules that pick and
weight plant months, tested by `test_ef_eligibility.R` and `test_ef_cohort_query.R`
(`make test-r`, also run by `make test`). `query_ef_cohort.R` answers one cohort query,
`map_kepco_units.R` maps the units, and `subsidiary_analysis.R` is an interactive workspace for
one company. `paths.R` gives the workspace paths, and `install_r_packages.R` installs the
versions in `r_packages.txt` (`make r-install`).

## Decisions
| ID | Short name | Status | Where in the code |
|---|---|---|---|
| kepco-S1 | delete-stata-scaffolds | decided | none (deleted) |
| kepco-K12 | operational-primary-screening-rule | decided | `ef_eligibility.R`: `build_ef_eligibility`, `apply_ef_specification` |

`docs/dataset.md` ("Emission factor analytical eligibility") describes the eligibility rules.

## Start reading at
`ef_eligibility.R`, then `kepco_monthly_analysis.R`.
