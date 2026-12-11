# KEPCO monthly generation and emissions panel: codebook

This is the companion to [`factors.md`](factors.md), which says where the panel sits in the
pipeline and how its factors reach nzk-emissions's factor step. It was carried over from
NZK-APHIAM's `docs/datasets/kepco_monthly_generation_emissions.md` on 2026-10-27, with paths and
make targets changed to this repository's (nzk-emissions until 2026-12-03, then
nzk-emissions-kepco).

The document describes the processed monthly KEPCO subsidiary generation and emissions dataset,
the preferred dataset for near-term analysis. Work on the annual plant-level panel is paused
indefinitely. Its plant matching and annual source integration are too messy for the current
research needs, and the project's scope is narrowed to KEPCO thermal subsidiaries. The annual
panel's code stays in NZK-APHIAM's archive (`src/nzk_aphiam/archive/annual_panel/`) and was not
carried over.

The active dataset uses KEPCO-wide naming rather than "thermal" naming. The included monthly
emission sources are mostly thermal subsidiaries, but the research object is the KEPCO monthly
generation-and-emissions panel. The KEPCO nuclear subsidiary is not included because we did not
find compatible monthly pollutant mass emissions for it.

These are the preferred processed datasets.

- `data/processed/kepco/subsidiaries/eastwest_power_monthly_generation_emissions.csv`
- `data/processed/kepco/subsidiaries/western_power_monthly_generation_emissions.csv`
- `data/processed/kepco/subsidiaries/southern_power_monthly_generation_emissions.csv`
- `data/processed/kepco/subsidiaries/southeast_power_monthly_generation_emissions.csv`
- `data/processed/kepco/subsidiaries/subsidiary_coverage.csv`

They keep the common schema and kilogram standardization and make each source's usable fields
and time coverage explicit. The coverage table reports non-missing counts and percentages for
generation, capacity, fuel type and each pollutant. Missing source values are not imputed.

The combined dataset remains available for backward compatibility.

- `data/processed/kepco/kepco_monthly_generation_emissions.csv`

The column metadata is in one file.

- `data/processed/kepco/kepco_monthly_generation_emissions_metadata.csv`

## Current Coverage

The generated outputs define the coverage values once a team member runs the scripts. They are
left out of this document on purpose, because refreshing the source websites can change them.

Current-value variables:

- `{monthly_rows}`: rows in `kepco_monthly_generation_emissions.csv`
- `{monthly_start_date}`: first monthly observation date
- `{monthly_end_date}`: last monthly observation date
- `{plant_count}`: distinct `plant_name` values
- `{unit_reporting_identities}`: distinct source unit labels
- `{numeric_unit_identities}`: distinct clean numeric unit identities
- `{source_dataset_counts}`: row counts by `source_dataset`
- `{subsidiary_company_counts}`: row counts by `subsidiary_company`
- `{fuel_type_counts}`: row counts by cleaned `fuel_type`
- `{nonmissing_value_counts}`: non-missing counts for generation, capacity,
  NOx, SOx, and dust/TSP

`make panel` writes a local current-values file beside the processed data, and `make qc`
refreshes it.

- `data/processed/kepco/README.md`

## Unit Map

`make map-units` draws a map with one mark for each distinct source-reported unit or
generation-block identity. Color shows fuel type and shape shows technology. The figure goes to
`results/figures/kepco/kepco_thermal_reporting_units_map.{png,pdf}`.

Plant coordinates are site geocodes, not separate physical coordinates for each unit. The map
therefore applies a small deterministic radial display offset to co-located units so that each
mark stays visible. The scope is the coordinate-complete four-subsidiary KEPCO thermal panel.
KHNP nuclear and hydro generation are not in this emissions panel.

## Unit of Observation

Each row is a monthly observation for a KEPCO subsidiary plant, unit or source-reported
generating identity. The dataset is closer to unit resolution than the annual plant panel because
it keeps these columns.

- `plant_name`
- `plant_number`
- `original_korean_unit_name`
- `source_dataset`

Distinct source unit labels are counted using:

```text
source_dataset + plant_name + plant_number + original_korean_unit_name
```

This is the broadest fine-resolution identity. It keeps source-reported unit labels even when
they are not clean numeric unit numbers.

`numeric unit identities` are counted only when `plant_number` is populated:

```text
source_dataset + plant_name + plant_number
```

Numeric unit identities are the cleaner numbered units. Distinct source unit labels are the
finest identities the source offers, including combined-cycle blocks, paired units, text unit
labels and rows where the source gives no clean numeric unit.

## Fuel Categories

The monthly dataset uses cleaned fuel categories that keep source detail without forcing rows
into broad mentor technology bins.

- `coal`: coal-fired generation rows.
- `natural_gas`: rows reported as gas/LNG only.
- `oil`: petroleum-derived oil fuel rows without gas/LNG.
- `oil_and_natural_gas`: mixed oil plus gas/LNG rows.
- `bio_oil_and_diesel`: rows involving bio-heavy-oil and diesel-type fuels.
- `unknown`: rows where the source fuel/energy type is missing or cannot be
  assigned confidently.

The mixed and specific oil categories are separate because their emissions can behave
differently. `oil_and_natural_gas` should not be treated as pure natural gas, and
`bio_oil_and_diesel` should not be silently collapsed into generic fossil oil.

## Column groups

The schema is wide on purpose (43 base columns, or 45 after the QC checks). Most of it is
provenance and reliability metadata, which merging five incompatible government sources
defensibly needs, not redundant data. If you only need the dataset for fuel-type or emission
factor analysis, the columns below are grouped by how often you need them.

- **Core measures** (almost every analysis needs these): `date`,
  `plant_name`, `plant_number`, `subsidiary_company`, `fuel_type`,
  `energy_generated_mwh`, `energy_capacity_mw`, `nox`, `sox`, `dust_tsp`.
- **Identity columns** (needed when joining or deduplicating at the
  unit/reporting level): `source_dataset`, `reporting_unit_id`,
  `original_korean_unit_name`.
- **Provenance and reliability metadata** (needed when deciding whether to
  trust or exclude a row, but not for typical aggregation): `row_status`,
  `row_status_basis`, `observation_level`, `component_count`,
  `generation_source`, `generation_coverage_status`,
  `generation_days_reported`, `generation_days_expected`,
  `generation_reconciliation_status`, `pollutant_data_pattern`,
  `reporting_start_date`, `reporting_end_date`, `reporting_window_basis`.
  The combined and subsidiary processed files also carry `qc_severity`
  and `qc_issue_codes` from this group, which `make panel` fills in
  (see [QC Step](#qc-step) below).
- **Units and encoding** (constant or near-constant within a column, so
  check once and move on): `pollutant_measurement_basis`, `nox_unit`,
  `sox_unit`, `dust_tsp_unit`, `emissions_mass_unit`, `operator_category`,
  `observation_frequency`.
- **Source-language reference** (useful for tracing a row back to the
  original filing, rarely used in analysis): `original_korean_plant_name`,
  `original_korean_note`.
- **Plant location and dates** (location and opening metadata come from
  `src/nzk_emissions_kepco/reference/kepco_plant_location_dates.csv`, and actual and planned
  unit retirements from `kepco_plant_retirement_dates.csv`, with reviewed
  evidence files beside both): `plant_opening_date`,
  `plant_closing_date`, `plant_closing_date_status`, `plant_latitude`,
  `plant_longitude`.
  The coordinate-derived administrative fields are `plant_province` and
  `plant_district`. Their reviewed plant mapping is stored in
  `src/nzk_emissions_kepco/reference/kepco_plant_geography.csv`.

## Main Columns

- `source_dataset`: source interim dataset identifier.
- `operator_category`: operator category, currently `kepco`.
- `observation_frequency`: observation frequency, currently `monthly`.
- `date`: observation month, stored as the first day of the month.
- `plant_name`: English plant name.
- `plant_number`: source-reported generating unit number where available.
- `plant_opening_date`: plant opening date.
- `plant_closing_date`: plant closing date.
- `plant_closing_date_status`: whether `plant_closing_date` is an observed
  `actual` retirement or an officially published `planned` retirement. Plans that
  give only a calendar year are encoded as December 31 of that year. This is an
  explicit end-of-year convention, not a claimed exact shutdown day.
- `plant_latitude`: plant latitude in WGS84 decimal degrees.
- `plant_longitude`: plant longitude in WGS84 decimal degrees.
- `plant_province`: current English province (si-do, 시도) or metropolitan-city
  name.
- `plant_district`: current English city, county, or autonomous-district name.
- `subsidiary_company`: KEPCO subsidiary company name.
- `fuel_type`: cleaned primary energy or fuel type.
- `technology`: generation technology at the row's reporting boundary. Current
  values are `combined_cycle_gas_turbine` (NGCC),
  `conventional_steam_turbine`, `cogeneration_chp`,
  `internal_combustion_engine` and
  `integrated_gasification_combined_cycle` (IGCC). No current KEPCO row is an
  open-cycle NGCT or CCS unit. The technology evidence is in
  `src/nzk_emissions_kepco/reference/kepco_technology_mapping.csv`, checked against
  EPSIS's unit list (발전기 세부내역, `make roster`) where it has coverage.
- `energy_generated_mwh`: monthly electricity generation in MWh.
- `energy_capacity_mw`: installed generating capacity in MW.
- `reporting_unit_id`: stable source reporting-boundary identifier. Western
  IDs keep the full source `호기` label, so Pyeongtaek steam and combined-cycle
  rows with the same extracted number do not collide. Southern IDs are
  `southern_power:<plant>:<unit or block>`, with `all` for a plant-level row
  (Andong, Hallim, Namjeju Combined, Shinsejong, Yeongwol). South-East's Bundang
  is `southeast_power:분당:all`. Every row carries one. Southern's were blank
  until 2026-11-12.
- `reporting_start_date`: first month with reported generation or pollutant
  activity. This is an observed-data boundary, not a commissioning date.
- `reporting_end_date`: source-documented retirement date where available.
- `reporting_window_basis`: evidence used for the reporting window.
- `observation_level`: physical reporting boundary where checked, including
  `generating_unit`, `generation_block`, `plant` and `unresolved`. A
  combined-cycle row is a whole block or plant, its steam turbines' output
  included (see Source Logic). `gas_turbine`, Southern's level for Busan,
  Shin-Incheon and Yeongwol until 2026-11-12, is no longer produced.
- `component_count`: source generation components aggregated to the row.
- `generation_source`: primary daily source, hourly fallback, or missing.
- `generation_days_reported`: minimum distinct source days across contributing
  components.
- `generation_days_expected`: calendar days in the month.
- `generation_coverage_status`: source-appropriate generation availability.
  Western uses `reported` or `missing`, and daily-derived sources may use
  `complete`, `partial` or `missing`.
- `generation_reconciliation_status`: overlap comparison or fallback status.
- `row_status`: evidence-based row status, one of `active_reported`, `active_partial`,
  `inactive_placeholder` (a pre-activity row), or `unknown_status` where assigned.
- `row_status_basis`: evidence used for `row_status`. South-East adds two values.
  `derived_pollutants_cover_part_of_month` (`active_partial`) means some of the
  unit's stack-days are missing from KOEN's daily export, so its mass covers
  less of the month than its generation. July 2020, when the export starts on
  the 16th, is the largest case. `stack_not_operating_all_month` means every
  stack-day was at ambient oxygen, so the unit stood idle and its mass is zero.
  Southern adds `pollutants_missing_for_part_of_reporting_boundary`, for a block or
  plant whose month lacks one of its stacks and so keeps its pollutants missing.
  East-West adds `published_pollutants_withheld` (`active_partial`). The source
  publishes pollutant mass for the row, but the cleaner leaves it missing as
  unusable and keeps the generation. That is every row of 2024 (see Source
  Logic). `pollutant_data_pattern` still describes the published row.
- `nox`: monthly nitrogen oxides emissions in kilograms.
- `sox`: monthly sulfur oxides emissions in kilograms.
- `dust_tsp`: monthly total suspended particulate emissions in kilograms.
- `pollutant_data_pattern`: pollutant fields present on the source row, such as
  `nox_sox_dust`, `nox_only`, or `none`.
- `pollutant_measurement_basis`: pollutant measurement basis, currently `mass`.
- `nox_unit`, `sox_unit`, `dust_tsp_unit`: pollutant-specific canonical units.
- `emissions_mass_unit`: common pollutant mass unit, currently `kilograms`.
- `original_korean_plant_name`: original Korean plant name.
- `original_korean_unit_name`: original Korean generating unit name.
- `original_korean_note`: original Korean source note.

## Source Logic

The processed monthly dataset combines compatible KEPCO subsidiary generation and
pollutant-mass sources. It keeps generation in MWh and capacity in MW, and converts NOx, SOx and
dust/TSP emissions to kilograms.

The combined sources are the source datasets the current pipeline includes. Read the source list
and row counts from `{source_dataset_counts}` after regeneration.

The current source families are the KEPCO subsidiary data from East-West, Western, Southern and
South-East Power, where compatible monthly mass data exist. Midland Power is not in this panel.
Its only public stack mass is CleanSYS's annual total per site ([`factors.md`](factors.md) §3),
and its generation is in the generation-only panel.

Southern Power is assembled from separate emissions and generation systems. Missing daily
generation may be filled only from Southern's independent hourly API. Annual totals serve as
evidence for checks only and are never spread across months.

**Combined cycle: the steam turbines count.** A combined-cycle steam turbine (`CS`) burns no fuel
and has no stack. It runs on its gas turbines' exhaust heat, so the block's NOx belongs over the
block's whole electricity. Southern reports emissions per gas turbine (units 1--8 are
`CG1`--`CG8`) and generation per gas and steam turbine. Busan and Shin-Incheon are four blocks
each of two gas turbines and one steam turbine (`CG2k-1`, `CG2k` and `CSk`, the source's own
block labels `부산복합CC#k` and `신인천복합2_CC#k`), so each row is a block. Yeongwol (three gas
turbines, one steam turbine) and Andong, Hallim, Namjeju Combined and Shinsejong are one row per
plant. A block or plant whose month lacks one of its stacks keeps its pollutants missing rather
than dividing part of its mass by all of its generation.

Until 2026-11-12 Busan, Shin-Incheon and Yeongwol matched each gas turbine's emissions to its own
output, which left out 34--39% of their electricity. Their monthly sums now equal Southern's own
annual reported generation within 2% (`southern_power_annual_generation_validation.csv`, Busan
2021 7.30 TWh against 4.47 TWh before). The same holds for South-East's Bundang (below).
East-West's source lists Ulsan's combined-cycle units 7--14 and Ilsan's units 1--6 at their gas
turbines' capacities only (Ilsan 600 MW of a 900 MW plant), so its steam turbines' output is
probably missing upstream. The cleaner cannot add what the source does not carry, and no
plant-level generation in hand can verify it (checked 2026-11-12, [`factors.md`](factors.md)
§2). Western reports combined-cycle blocks whole (Seoincheon `복합 1CC`--`8CC`, 225 MW each).

South-East Power's pollutant mass is derived from daily concentration and stack flow, then
aggregated to the matching unit before it joins KOEN's monthly unit-level generation and
capacity. Samcheonpo's A/B stack components join their numbered generator only after
aggregation, and Yeosu's unlabeled second stack maps to generator 2. This avoids repeating one
generator's MWh across several emissions stacks. Bundang's eight gas-turbine stacks share two
steam turbines (CS1 185 MW, CS2 115 MW) whose pairing KOEN does not publish. Bundang is therefore
one plant-level row, all eight stacks over all ten generators. Until 2026-11-12, units 1--8 were
matched to `CG1`--`CG8` and the steam turbines' 0.57 TWh of 2021 was left out.

Two rules keep the derived mass to days the stack ran. First, a day whose mean oxygen is 20% or
more is a non-operating day. The flue gas is near ambient air (a boiler at 6% O2 can have run at
most a fifteenth of it), and an oxygen-corrected concentration times the remaining fan flow is
an artefact, not an emission. Such a day counts as zero for every pollutant the stack measures,
and one it does not measure, such as Bundang's SOx and dust, stays missing. The mass this
removes, per plant-year, goes to
`data/interim/kepco/southeast_power/southeast_power_nonoperating_days_excluded.csv`. In 2021 it
is 0.1-1.4% of NOx at every plant, and 7% of Yeongdong's SOx (0.5 t). Second, a unit-month whose
stacks miss days of the export is `active_partial` (`derived_pollutants_cover_part_of_month`),
which every emission factor screening rule excludes. There are 64 such unit-months to 2026-06,
chiefly July 2020 (the export starts on the 16th) and whole-export gaps such as December 2022 (24
of 31 days at Bundang).

East-West and Western source values are converted from metric tonnes to kilograms by multiplying
by `1,000`. East-West's 2024 pollutant mass is withheld (since 2026-11-12,
[`factors.md`](factors.md) §5). The file as fetched carries it in the wrong columns, and even with
the provider's own correction it comes to 0.51-0.70 (Ulsan 0.18) of Korea Environment
Corporation's CleanSYS annual emissions for the same plants (CleanSYS). In 2015-2023 and 2025 the
file matches CleanSYS to the tonne at Dangjin, Ulsan and Ilsan (and Honam, to 2021), and
East-West's total comes to 0.98-1.00 of it (Donghae's NOx and dust run short). The cleaner keeps
those rows' generation and capacity, leaves `nox`, `sox` and `dust_tsp` missing, and writes the
published values to `data/interim/kepco/eastwest_power/eastwest_power_pollutants_withheld.csv`
(`WITHHELD_POLLUTANT_YEARS` in the cleaner). Southern and South-East values are already reported
in kilograms.

Oxygen, flue-gas flow and temperature are not in this processed monthly mass dataset because the
combined mass sources do not fill them consistently. Those variables remain in the
source-specific interim data where available.

Western rows mix unit, combined-cycle block and plant reporting boundaries. The cleaner keeps
those boundaries rather than assuming that a missing unit number means a single-unit plant. It
keeps source blanks as missing and flags pre-activity or explicitly retired placeholders, so
analyses can exclude them without deleting source history. Gas-facility rows often report NOx
but not SOx or dust. Pollutant-specific analyses should use each pollutant's own nonmissing
sample instead of requiring all three.

Each subsidiary cleaner fills `plant_latitude`, `plant_longitude`, `plant_opening_date` and
`plant_closing_date` by joining on (`subsidiary_company`, `plant_name`) against
`src/nzk_emissions_kepco/reference/kepco_plant_location_dates.csv`. That is a hand-built
crosswalk against EPSIS's unit list (발전기 세부내역, whose opening dates `make roster` checks),
official operator plant pages and mapped OpenStreetMap plant footprints. Until 2026-12-03 it
cited a teammate-supplied roster instead of EPSIS (`docs/factors.md` §3). The associated
`kepco_plant_location_dates_official_evidence.csv` records the official address and URL,
coordinate method and map element, and opening-date evidence for every plant added during the
official-source review. The join fails loudly if a cleaner ever produces a plant the crosswalk
has no row for at all.

Subsidiary coverage outputs keep total `rows`, add `analysis_rows` and
`inactive_placeholder_rows`, and calculate field-coverage percentages over `analysis_rows`.
Source history stays reproducible, and known pre-operation or retired placeholders do not drag
down analytical coverage.

Official Western annual generation is too coarse to repair monthly gaps. Its daily generation
file covers only Taean units 1–10 for 2019–2023. Of 563 monthly aggregates that overlapped the
monthly file, 98.6% agreed within 1%, and none filled a blank monthly generation value. CleanSYS
and ENV-INFO emissions are annual and facility-level. These sources help with checks, but none
supports defensible monthly unit-level pollutant imputation.

## QC Step

`panel` runs the QC checks on every subsidiary's freshly standardized data *before* merging it
into the final combined file. The file at the canonical output path is therefore never in an
unchecked state, even for a moment.

```bash
make panel
```

The QC checks live in `src/nzk_emissions_kepco/qc/qc_checks.py`. It runs the same checks across
all four subsidiaries in the panel, generalized from a unit-resolution QC check first written for
East-West Power only. They cover duplicate unit-months, negative values, nameplate violations, zero
generation, zero pollutants alongside positive generation, unit-specific outlier
mass/emission-factor thresholds and a recent-vs-baseline level shift. A row whose published
pollutants the cleaner withholds gets `source_pollutants_withheld` instead of
`missing_<pollutant>`.

The level-shift check (`recent_shift_high_*`/`recent_shift_low_*`) exists because the
full-history outlier thresholds have a blind spot. If a unit's reporting shifts to a sustained
new level (not a one-off spike), enough months eventually build up at the new level to pull the
unit's own historical Q1/Q3 toward it, and the threshold stops catching the very rows it was
meant to catch. This check instead computes each unit's threshold only from data before its most
recent 12 months, so a sustained shift in that window is judged against unaffected history. It
needs 24 months of pre-window history per unit. It computes quantiles on a log scale so the
low-side fence stays meaningful for strictly positive, right-skewed pollutant data instead of
clipping to zero. Its severity is `warning`, not `critical`, because a detected shift can be a
genuine operational change (an SCR/FGD retrofit cutting an emission factor, say) as easily as a
reporting problem. The check flags "statistically different from this unit's own history," not
"wrong."

The step never drops or imputes a row. It rewrites each subsidiary's processed CSV and the final
combined CSV with two more columns. `qc_severity` is the worst flag raised against the row, or
missing if none. `qc_issue_codes` lists every issue code raised, joined with `;`. Analysts then
choose what to exclude, with full provenance for the choice. Rows already explained by
`row_status == "inactive_placeholder"` are not flagged again for zero generation.

### Emission factor analytical eligibility

The R analysis turns the non-destructive QC flags into one explicit pollutant-month eligibility
table at `results/tables/kepco/qc/kepco_monthly_ef_eligibility.csv`. Every source row is repeated
for NOx, SOx and dust/TSP with raw mass, generation, raw EF, capacity factor, QC fields,
inclusion decisions and semicolon-delimited exclusion reasons.

The primary `operational_primary` screening rule excludes these.

- inactive placeholders
- missing pollutant mass (withheld mass included) or missing/nonpositive
  generation
- duplicate reporting-boundary months
- negative generation, capacity, or the pollutant's mass
- the pollutant's unit-history high-EF outliers
- implausible pollutant zeros with positive generation
- pollutant mass that covers only part of the month while its generation
  covers all of it (`row_status_basis` `derived_pollutants_cover_part_of_month`,
  South-East's export gaps, with exclusion reason `partial_month_pollutant_coverage`,
  excluded from every screening rule)
- positive-generation months below a 1% monthly capacity factor

`qc_checks.py` decides per fuel which zeros are implausible. Zero NOx with positive generation
counts for every fuel, and zero SOx or dust only for coal. Gas SOx and dust zeros are unmeasured
(K3) and never reach an uncalibrated factor. Biomass and oil SOx zeros stay in as measurements,
checked on 2026-11-12. Yeongdong unit 2's four zero months (2021-03 to 2021-06, wood pellets) are
a run of 0.00 ppm daily readings at normal oxygen (6.4%) between months averaging 0.003-0.04 ppm,
an analyser at its floor rather than a missing report. Ulsan unit 5's (2021-02) sits among months
of 4-270 kg. Dropping them would raise the 2021 biomass SOx factor by about a third (0.0032 to
0.0043 kg/MWh, oil by 2%) by throwing away the plant's lowest valid readings. K3 rejects an
uncalibrated factor of zero, which these months do not produce.

Exclusion is pollutant-specific where possible, so a bad NOx value does not remove otherwise
usable SOx or dust/TSP. Recent high or low pollutant level shifts stay in the primary screening
rule as review signals, because a sustained change can reflect a real fuel, control or
operating-regime change. Unusually high mass without an unusually high EF also stays review-only.

Two annual sensitivities are written beside the primary annual emission factor tables.

- `low_load_inclusive` keeps positive-generation months below the 1%
  capacity-factor threshold.
- `conservative_quality` also excludes generation above 105% of
  nameplate, partial generation coverage, generation reconciliation mismatches
  and recent pollutant level shifts.

The main monthly tables, figures, point estimates and annual emission factor tables use
`operational_primary`. Any aggregate is still suppressed when retained pollutant-linked
generation covers less than 50% of all positive cohort-period generation. The exclusions are
listed in `kepco_operational_ef_exclusions.csv`, next to the full eligibility table.

### On-demand cohort EF queries

`r/query_ef_cohort.R` offers the same cleaning and aggregation method as a command-line query. A
request can filter a calendar year, year range, single month or monthly range, select one or all
pollutants, filter fuel, technology, province and subsidiary, and group results by year, month,
province, fuel, technology, plant, subsidiary or reporting unit. Compact output puts the
requested pollutant EFs in separate columns. Long output keeps pollutant-specific mass,
generation, coverage and sample-size diagnostics. The `slide` layout returns a rounded, labeled
subset with EFs, plant count, generation and minimum pollutant coverage.

For example, this is the 2017 province-level coal steam-turbine request.

```bash
Rscript r/query_ef_cohort.R \
  --year 2017 \
  --fuel coal \
  --technology conventional_steam_turbine \
  --pollutant all \
  --group-by province \
  --layout slide \
  --output results/tables/kepco/queries/coal_steam_2017_by_province_slide.csv
```

Run the script with `--list-values` to see canonical cohort values or `--help` for the complete
interface. Query outputs under `results/` are generated and stay untracked.

Long-format detail per subsidiary goes to
`results/diagnostics/kepco_subsidiaries/{subsidiary}/qc/`. It holds every flagged row with its
value, threshold and explanation, plus summary tables.

To re-run just the QC step without recombining (after changing a QC threshold but not the
underlying data, for example), use:

```bash
make qc
```

This rebuilds the combined file by re-running the QC checks on whatever the per-subsidiary
processed files hold now. Run `make panel` first if you also need to refresh those from interim
data. Either way, the QC step adds labels for both `qc_*` columns to the combined variable
metadata.

## Analysis Outputs

The current R analysis is:

- `r/kepco_monthly_analysis.R`

Its main fuel-analysis tables are grouped by purpose.

- `results/tables/kepco/annual_handoff/`: fuel x technology annual emission
  factor tables (CSV), editable CSVs, the Excel workbook, and long
  operational/low-load/conservative sensitivity tables.
- `results/tables/kepco/monthly/fuel_type/`: monthly generation, EF, and
  emissions tables by fuel type.
- `results/tables/kepco/monthly/province/`: monthly generation, EF, and
  emissions tables by province.
- `results/tables/kepco/monthly/province_by_plant/`: province-faceted monthly
  tables by plant.
- `results/tables/kepco/monthly/province_by_fuel_type/`: province-faceted
  monthly tables by fuel type.
- `results/tables/kepco/diagnostics/`: fuel summary and EF coverage checks.
- `results/tables/kepco/qc/`: explicit monthly pollutant eligibility and
  operational-primary exclusion records.
- `results/tables/kepco/point_estimates/`: recent generation-weighted EF point
  estimates.
- `results/tables/kepco/projections/`: projection tables and projection
  summaries.

Raw generation and raw emissions plots are drawn by fuel type with a 6-month moving average, and
so are the emission factor plots.

Readable annual PNG tables and distribution plots for the fuel x technology annual emission
factor tables go under `results/figures/kepco/fuel_technology_year/year=YYYY/`. The editable
annual emission factor tables mirror the readable PNG table layout for all years. The Excel
workbook also has 2021 and 2025-only sheets for MACRO coupling.

[`plausibility.md`](plausibility.md) screens the annual fuel x technology handoff tables against
outside sources.

## Regeneration

From the repository root, this re-cleans every subsidiary from raw data, then standardizes,
location-enriches, QC-checks and merges the monthly KEPCO dataset.

```bash
make panel
```

The merge step alone is `python -m nzk_emissions_kepco.combine`.

See [QC Step](#qc-step) to re-run only the QC step.

Then rerun the R analysis, which writes the emission factors.

```bash
make factors      # runs make panel first, then the R script
```

For a quick local summary, read the current-values file that `panel`/`qc` regenerate.

```bash
cat data/processed/kepco/README.md
```

## External plausibility check of the emission factors

Once `data/processed/kepco/kepco_monthly_generation_emissions.csv` exists, run the offline
plant-boundary check.

```bash
make plausibility
```

This downstream workflow does not modify subsidiary scrapers, cleaners, processed monthly outputs
or QC results. It reads the processed KEPCO monthly file, applies the reviewed crosswalk in
`src/nzk_emissions_kepco/reference/literature_plant_crosswalk.csv`, and writes deterministic
tables under `results/tables/kepco/emission_factor_plausibility/` plus SVG figures under
`results/figures/kepco/emission_factor_plausibility/`.

The primary direct numeric benchmark is Lee et al. (2025),
`https://doi.org/10.5572/KOSAE.2025.41.6.976`, Table 1. The comparison works as an external
data-pipeline check, but it is not fully independent measurement evidence, because the paper
relies on CleanSYS annual emissions and EPSIS annual generation. KEEI Table 3-17 is kept only as
a historical company-origin combined `NOx+SOx+TSP` benchmark.

## Notes

For the foreseeable future, analysis should use this monthly KEPCO dataset first, ahead of the
annual plant-level panel. The monthly panel ties more directly to KEPCO subsidiary source data,
keeps finer source unit labels and avoids the heavier matching assumptions the annual plant-level
panel needs.

## Southern Power: open questions to the provider

Carried over from NZK-APHIAM's
`docs/references/thermal/southern_power_unresolved_data_request.md`. Request these from Korea
Southern Power's public-data team before trying any finer emissions allocation.

1. A definition of emissions unit codes, especially Namjeju Combined `1`,
   `11`, `2`, and `21`.
2. A dated crosswalk from each emissions unit/stack to physical gas turbines,
   heat-recovery steam generators, steam turbines, and combined-cycle blocks.
3. Confirmation of whether monthly pollutant mass is stack-, boiler-, block-,
   or plant-total mass.
4. Restored generation records for April 2017, September 2020, Namjeju Combined
   (June 2020 and October 2020–September 2023), and Shinsejong
   (August 2024–December 2025).
5. Confirmation that a missing daily generation row represents zero generation
   rather than missing reporting.

Until these questions are answered, plant/block emissions must not be allocated to component
turbines by generation shares.
