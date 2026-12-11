# clean

## What this step does
Turns each company's raw report into one monthly table per company in a shared schema, with
each unit's fuel, technology, location and opening date.

## Reads
`data/raw/kepco/<company>/` from `scrape/`, plus `reference/kepco_plant_location_dates.csv`,
`kepco_plant_geography.csv` and the retirement tables. `plant_roster.py` reads
`data/raw/kepco/epsis_roster/` from `scrape/epsis_roster.py`.

## Writes
`data/interim/kepco/<company>/` for `combine/`. `generation_panel` writes the generation-only
panel to `data/processed/kepco/generation/` (`make generation`). `plant_roster.py` writes the
public plant roster to `data/interim/kepco/plant_roster/` and its check of the plant opening
dates to `results/diagnostics/kepco/` (`make roster`).

## How the files fit together
There is one folder per company, each with a `cleaner.py` you can run with `python -m`. They
share `schema.py` (the output columns), `technology.py` (fuel and technology classes, documented
in `reference/kepco_technology_mapping.csv`), and `location_crosswalk.py` and
`retirement_crosswalk.py` (the reviewed plant tables). Midland has no emissions cleaner. Its only
public stack mass is CleanSYS's annual total per site, which does not fit the monthly panel
(`docs/factors.md` §3), so its generation joins the generation-only panel alone.
`plant_roster.py` is the evidence behind `kepco_plant_location_dates.csv`. It holds EPSIS's
units and checks that each EPSIS-dated plant opens with its earliest unit.

## Decisions
| ID | Short name | Status | Where in the code |
|---|---|---|---|
| kepco-K11 | chp-stays-a-class | decided | `technology.py`: `CHP_PLANTS`, `classify_technology` |

The cleaning choices (withheld rows, partial months) are in `docs/factors.md` §5
and `docs/dataset.md`.

## Start reading at
`schema.py`, then `western_power/cleaner.py`.
