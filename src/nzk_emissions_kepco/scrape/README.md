# scrape

## What this step does
Downloads the raw monthly reports of the five KEPCO generation companies and KHNP, the CREA coal
stack table, the plant-location evidence, EPSIS's generator lists (the public plant roster) and
CleanSYS's annual stack emissions, and records every raw file by SHA-256.

## Reads
The providers' APIs and websites (keys and endpoints in `.env`, template `.env.example`) and
CleanSYS's annual emissions query (no key). With `make inputs` it reads the mirror of the raw
files (`KEPCO_RAW_URL`) instead, checked against `reference/kepco_raw_files.csv`.

## Writes
`data/raw/kepco/<company>/` for `clean/`, `data/raw/kepco/epsis_roster/` for
`clean/plant_roster.py`, `data/raw/kepco/cleansys/` for `plausibility/cleansys.py`, and
`results/diagnostics/kepco/` for review (the rebuilt raw-file record and stack tables, to copy
into `reference/` by hand).

## How the files fit together
There is one folder per company (`eastwest_power`, `western_power`, `southern_power`,
`southeast_power`, `midland_power`, `khnp`), each runnable with `python -m`. The growing sources
write one immutable snapshot per year through `period_snapshot.py`. The other modules each do
one job.

- `raw_files.py` records and fetches the raw files (`make inputs`, `make raw-files`).
- `stack_properties.py` rebuilds the coal stack tables from CREA 2021 (`make stacks`).
- `plant_location_dates.py` archives the pages behind the plant location crosswalk.
- `epsis_roster.py` downloads EPSIS's year-end unit lists and today's generator list
  (`make roster-fetch`).
- `cleansys_annual.py` downloads CleanSYS's annual emissions for the CleanSYS check
  (`make cleansys`).

## Decisions
None recorded. The raw-data rule (what is mirrored, what stays private) is in `docs/factors.md` §3.

## Start reading at
`raw_files.py`, then one company's scraper, such as `western_power/scraper.py`.
