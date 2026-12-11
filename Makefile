# The interpreter: PYTHON when given, else this checkout's .venv.
PYTHON ?= $(firstword $(wildcard $(CURDIR)/.venv/bin/python) python)
# Generated files go under the workspace root (data/, results/), this folder unless set.
export NZK_EMISSIONS_KEPCO_HOME ?= $(CURDIR)
# Optional: KEPCO_RAW_URL=<release URL or folder>  where `make inputs` fetches the mirrored raw
# files, if not the public kepco-raw-v1 release (docs/factors.md §3).

.PHONY: help install inputs raw-files scrape panel qc generation factors factors-check \
	factors-refresh stacks roster-fetch roster r-install test-r plausibility epsis cleansys cleansys-check map-units \
	handoff format lint test check clean

help:
	@awk 'BEGIN {FS = ":.*?## "} /^##@/ {printf "\n\033[1m%s\033[0m\n", substr($$0, 5)} \
		/^[a-zA-Z-]+:.*?## / {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install:  ## Create .venv and install the plug-in with its test tools
	test -d .venv || python3 -m venv .venv
	.venv/bin/python -m pip install -e '.[dev]'

##@ Rebuild the factor table from raw data (docs/factors.md)

inputs:  ## Fetch the mirrored raw files recorded in kepco_raw_files.csv into data/raw/kepco/
	$(PYTHON) -m nzk_emissions_kepco.scrape.raw_files --fetch $(if $(KEPCO_RAW_URL),--from $(KEPCO_RAW_URL),)

raw-files:  ## Fail if kepco_raw_files.csv differs from the raw files in the workspace
	$(PYTHON) -m nzk_emissions_kepco.scrape.raw_files --check

scrape:  ## Download fresh raw data from the five generation companies and KHNP (needs .env keys)
	$(PYTHON) -m nzk_emissions_kepco.scrape.eastwest_power
	$(PYTHON) -m nzk_emissions_kepco.scrape.western_power
	$(PYTHON) -m nzk_emissions_kepco.scrape.southern_power emissions
	$(PYTHON) -m nzk_emissions_kepco.scrape.southern_power generation
	$(PYTHON) -m nzk_emissions_kepco.scrape.southern_power hourly-generation
	$(PYTHON) -m nzk_emissions_kepco.scrape.southern_power annual-generation
	$(PYTHON) -m nzk_emissions_kepco.scrape.southeast_power
	$(PYTHON) -m nzk_emissions_kepco.scrape.southeast_power.generation_scraper
	$(PYTHON) -m nzk_emissions_kepco.scrape.midland_power --overwrite
	$(PYTHON) -m nzk_emissions_kepco.scrape.khnp --overwrite

panel:  ## Clean each company's raw data, then standardize, QC-check and combine the monthly plant panel
	$(PYTHON) -m nzk_emissions_kepco.clean.western_power
	$(PYTHON) -m nzk_emissions_kepco.clean.eastwest_power
	$(PYTHON) -m nzk_emissions_kepco.clean.southern_power
	$(PYTHON) -m nzk_emissions_kepco.clean.southeast_power
	$(PYTHON) -m nzk_emissions_kepco.combine

qc:  ## Re-run the QC checks on the per-company processed files and rebuild the combined panel without re-cleaning
	$(PYTHON) -m nzk_emissions_kepco.qc

generation:  ## The generation-only monthly panel of the five companies and KHNP (no emissions)
	$(PYTHON) -m nzk_emissions_kepco.clean.generation_panel

factors: panel  ## Compute KEPCO's generation-weighted factors (R), plus its tables and figures
	Rscript r/kepco_monthly_analysis.R

factors-check:  ## Fail if the packaged factor table differs from KEPCO's factors (needs nzk-emissions)
	$(PYTHON) -m nzk_emissions_kepco.factors.refresh --check

factors-refresh:  ## Write the factor table refreshed from KEPCO's factors to results/ for review
	$(PYTHON) -m nzk_emissions_kepco.factors.refresh

stacks:  ## Rebuild the coal stack tables from the CREA 2021 report, and fail if they differ from the packaged ones
	$(PYTHON) -m nzk_emissions_kepco.scrape.stack_properties --check

roster-fetch:  ## Download EPSIS's generator lists, the public plant roster (no key)
	$(PYTHON) -m nzk_emissions_kepco.scrape.epsis_roster

roster:  ## Build the public plant roster, and fail if a plant's opening date differs from EPSIS's
	$(PYTHON) -m nzk_emissions_kepco.clean.plant_roster

r-install:  ## Install the pinned R packages the analyses use
	Rscript r/install_r_packages.R

test-r:  ## Run the R tests of the factor eligibility rules and cohort queries (make test runs them too)
	Rscript r/test_ef_eligibility.R
	Rscript r/test_ef_cohort_query.R

##@ Research: checks of the factors

plausibility:  ## Compare KEPCO's factors with the literature benchmarks
	$(PYTHON) -m nzk_emissions_kepco.plausibility

epsis:  ## Observed 2021 generation (EPSIS) x KEPCO factors against CAPSS 2021 power (needs nzk-emissions)
	$(PYTHON) -m nzk_emissions_kepco.plausibility.epsis

cleansys:  ## Download CleanSYS's annual stack emissions of the five companies' plants (no key)
	$(PYTHON) -m nzk_emissions_kepco.scrape.cleansys_annual

cleansys-check:  ## The panel's annual plant totals against CleanSYS (after make panel and make cleansys)
	$(PYTHON) -m nzk_emissions_kepco.plausibility.cleansys

map-units:  ## Map every KEPCO thermal reporting unit by fuel and technology
	Rscript r/map_kepco_units.R

handoff:  ## The editable workbook of KEPCO's annual factors (after make factors)
	$(PYTHON) -m nzk_emissions_kepco.factors.handoff_workbook

##@ Development

format:  ## Apply the formatter
	$(PYTHON) -m ruff format src tests

lint:  ## Lint and check import ordering
	$(PYTHON) -m ruff check src tests

test:  ## Run the tests, listing each skip (tests that need the workspace's data skip without it)
	$(PYTHON) -m pytest -q

check:  ## Formatting (checked, not applied), lint and tests
	$(PYTHON) -m ruff format --check src tests
	$(MAKE) --no-print-directory lint test

clean:  ## Remove caches and build artifacts
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache build dist
