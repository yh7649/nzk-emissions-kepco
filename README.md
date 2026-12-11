# nzk-emissions-kepco

KEPCO's measured power-plant emission factors, by fuel and technology, for nzk-emissions,
South Korea's emissions package for APHIAM.

Four of the five KEPCO generation companies report each plant's monthly stack emissions (NOx,
SOx and dust, from continuous emission monitoring) and generation. The fifth, Midland, reports
generation only. This package turns those reports into generation-weighted factors in kg per MWh
of electricity generated, per fuel, technology and year, and ships the result as one table.

```
src/nzk_emissions_kepco/data/uncalibrated_power_factors.csv
```

That table is the plug-in's whole interface. nzk-emissions reads it with

```python
importlib.resources.files("nzk_emissions_kepco") / "data" / "uncalibrated_power_factors.csv"
```

(the same file as `nzk_emissions_kepco.factor_table_path()`), and its columns are those of
nzk-emissions's table of factors not calibrated to CAPSS. **By default nzk-emissions uses power
factors calibrated to CAPSS 2021**, with or without the plug-in. With the plug-in and
`--power-factors kepco` (`make all POWER_FACTORS=kepco`), KEPCO's factors replace them for the
fuels and technologies KEPCO covers. PM10 and PM2.5 are KEPCO's dust times CAPSS's PM10/TSP and
PM2.5/TSP, and BC is that PM2.5 times CAPSS's BC/PM2.5 (`docs/factors.md` §2).

CAPSS has no BC for biomass. The plug-in therefore writes no biomass BC row, and nzk-emissions'
factor table and bundle leave biomass power BC blank (NE). Only nzk-emissions' non-CO2 files for
GCAM-KAIST write it, as 3.3% of CAPSS's PM2.5 (EMEP/EEA Guidebook 2023, 1.A.1 Table 3-8, N23
(biomass-bc-oc-shares-of-pm25)).

## Install it next to nzk-emissions

Run this in the environment where nzk-emissions is installed.

```sh
pip install git+https://github.com/yh7649/nzk-emissions-kepco.git@v1.0.1   # or `pip install -e .` from a checkout
python -c "import nzk_emissions_kepco as k; print(k.factor_table_path())"
```

It needs only pandas, numpy, requests, openpyxl, python-dotenv and pypdf (pinned in
`pyproject.toml`). It does not need nzk-emissions to install or to provide the table.

## Rebuild the factor table from raw data

```sh
make install                                        # .venv with the plug-in and its test tools
make inputs                                         # the mirrored raw files, checked by SHA-256 (below)
make panel                                          # clean each company's report, combine, QC-check
make r-install                                      # once: the pinned R packages
make factors                                        # R: generation-weighted factors per cohort
```

The raw files are mirrored on this repository's public `kepco-raw-v1` release (`docs/factors.md`
§3), and `make inputs` downloads them with no login. Without the mirror, `make scrape` downloads
fresh data from the providers. It needs a data.go.kr
key in `.env` (copy `.env.example`). The providers serve today's data, which may differ from the
mirrored files (South-East serves nothing before 2020-07-16), so a fresh panel may not reproduce
the packaged table. The packaged table is the reviewed result. Generated files go under `data/`
and `results/` in this folder, or under `NZK_EMISSIONS_KEPCO_HOME` when it is set. Both are
disposable.

To compare the packaged table with the factors just computed, install nzk-emissions in the same
environment (its CAPSS reader and factor groups give the PM10, PM2.5 and BC shares) and put CAPSS
2021 at `data/raw/capss/capss_2021_sigungu_source_fuel.xlsx`. Then run these.

```sh
pip install -e '.[model]'      # after nzk-emissions (git+https://github.com/yh7649/nzk-emissions.git@v1.1.0)
make factors-check             # fails if the packaged table differs from KEPCO's factors
make factors-refresh           # writes the refreshed table to results/ for review
```

A refreshed table is reviewed and copied into `src/nzk_emissions_kepco/data/` by hand. Code
never writes to the package. `make help` lists every step, and each step folder has a README.

| Folder | What it holds |
|---|---|
| `src/nzk_emissions_kepco/data/` | The factor table nzk-emissions reads |
| `src/nzk_emissions_kepco/reference/` | Reviewed tables the pipeline reads: mappings, plant locations, stacks, the raw-file record, the literature values |
| `src/nzk_emissions_kepco/scrape/`, `clean/`, `combine/`, `qc/` | Raw data to the monthly plant panel |
| `src/nzk_emissions_kepco/factors/` | The check of the factor table, and the editable workbook of the factors |
| `src/nzk_emissions_kepco/plausibility/` | Research: the factors against the literature and against CAPSS, and the panel against CleanSYS |
| `r/` | The R analyses that compute the factors, tables and figures |
| `docs/` | `factors.md` (the method), `dataset.md` (the panel), `plausibility.md`, `decisions.csv` |
| `tests/` | `test_<step>_<name>.py`, one per module or check |

## Data sources and licences

| Source | Terms | How it is kept |
|---|---|---|
| East-West, Western and Southern Power emissions, Southern and Midland generation, KHNP generation (data.go.kr) | data.go.kr open data, 이용허락범위 제한 없음 (no restriction on use) on each dataset page (checked 2026-12-03) | Raw files mirrored on the public `kepco-raw-v1` release |
| Korea South-East Power website exports (data.go.kr datasets 15131510, daily emissions, and 15131512, monthly generation) | Both dataset pages say 이용허락범위 제한 없음 (checked 2026-12-03 and 2026-12-09). The exports are from the provider's site | Mirrored on the public `kepco-raw-v1` release |
| KPX EPSIS generation statistics | Terms on the EPSIS site | Mirrored on the public `kepco-raw-v1` release |
| CREA (2021), coal stack geometry | No licence stated in the report or on CREA's site (checked 2026-12-09). The report is not redistributed | Report recorded by URL and SHA-256. The stack values transcribed from its appendix 2 are in `reference/kepco_stack_properties.csv`, kept only here. nzk-emissions packages only the medians derived from it |
| Archived official plant pages, OpenStreetMap | Each page's own terms. OpenStreetMap data © OpenStreetMap contributors, ODbL | Mirrored on the public `kepco-raw-v1` release. The plant coordinates in `reference/kepco_plant_location_dates.csv` are OpenStreetMap centroids |
| KPX EPSIS generator lists (발전기 세부내역 by year, 발전기별 발전설비 by day), the public plant roster | Terms on the EPSIS site | Yearly lists recorded by URL and SHA-256. Each day's list mirrored on the public `kepco-raw-v1` release (`make roster-fetch`) |
| CleanSYS annual stack emissions (Korea Environment Corporation) | Terms on the CleanSYS site | Recorded by URL, request and SHA-256 only (`make cleansys`) |
| CAPSS 2021 (NAIR) | Korean public statistics | Fetched by nzk-emissions's `make inputs`, not kept here |
| Power-plant literature values (`reference/literature_*.csv`) | Transcribed values with citations | Tables in Git, the publications not |

Every raw file is recorded by path and SHA-256 in `reference/kepco_raw_files.csv`. A file its
source can serve again unchanged is recorded by URL and SHA-256 only. One it cannot (rolling
APIs, replaced portal files, archived pages) is also mirrored on a release. Request-restricted
files and credentials are never committed to Git.

## Licence

The code is MIT (`LICENSE`). It does not cover third-party data. The tables under
`src/nzk_emissions_kepco/reference/` and the test fixtures keep their sources' terms (above), and
the plant coordinates are © OpenStreetMap contributors, available under the ODbL.
