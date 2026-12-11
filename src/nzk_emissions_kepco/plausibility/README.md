# plausibility

## What this step does
Research only. It compares KEPCO's factors with published Korean power-plant factors, observed
national generation times KEPCO's factors with CAPSS's power emissions, and the panel's annual
plant totals with CleanSYS's annual stack emissions.

## Reads
The literature check reads the panel (`data/processed/kepco/`) and `reference/literature_*.csv`.
`epsis.py` reads the EPSIS generation page, KEPCO's factors and CAPSS 2021 (through
nzk-emissions). `cleansys.py` reads the panel, `data/raw/kepco/cleansys/` (from
`scrape/cleansys_annual.py`) and `reference/kepco_cleansys_facilities.csv`.

## Writes
- `results/tables/kepco/emission_factor_plausibility/` and
  `results/figures/kepco/emission_factor_plausibility/`
- `data/processed/epsis/`, `results/tables/epsis/` and `results/diagnostics/epsis/`
- `results/tables/kepco/cleansys/`

Nothing here feeds the factor table.

## How the files fit together
`pipeline.py` runs the literature check (`make plausibility`). `references.py` loads the
literature tables, `crosswalk.py` and `annualize.py` put the panel on the literature's plant
boundaries and years, `compare.py` compares them and `figures.py` draws the results. `epsis.py`
is the CAPSS check on its own (`make epsis`), and `cleansys.py` the CleanSYS check
(`make cleansys-check`).

## Decisions
| ID | Short name | Status | Where in the code |
|---|---|---|---|
| kepco-S2 | plausibility-step-name | decided | the folder, `make plausibility`, `pipeline.py`: `run_plausibility` |

The comparison classes and the CleanSYS check's known exceptions are in
`docs/plausibility.md`.

## Start reading at
`pipeline.py`, at `run_plausibility`.
