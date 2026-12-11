# KEPCO fuel-technology emission factors: external plausibility check

This is the companion to [`factors.md`](factors.md), carried over from NZK-APHIAM's
`docs/references/thermal/kepco_ef_external_validation.md` on 2026-10-27. The factors were updated
on 2026-11-12, when the combined-cycle steam turbines' output joined the gas denominators
([`factors.md`](factors.md) §2). The screen's reasoning did not change. The literature it cites is
recorded in `src/nzk_emissions_kepco/reference/literature_*.csv`, and `make plausibility` runs the
tabular comparison.

The note records a first-pass external plausibility check of the annual KEPCO fuel x technology
emission factor tables that `r/kepco_monthly_analysis.R` writes.

All values below compare directly as `kg/MWh` and `g/kWh`. Both units mean grams per
kilowatt-hour, so the number is the same.

## Local Outputs Checked

- `results/tables/kepco/annual_handoff/kepco_annual_ef_handoff_by_fuel_technology.csv`
- `results/tables/kepco/annual_handoff/kepco_annual_ef_handoff_by_province_fuel_technology.csv`
- `results/tables/kepco/annual_handoff/kepco_annual_ef_distribution_long_by_fuel_technology.csv`
- `results/tables/kepco/annual_handoff/kepco_annual_ef_distribution_long_by_province_fuel_technology.csv`
- `results/tables/kepco/annual_handoff/kepco_annual_ef_sensitivity_long_by_fuel_technology.csv`
- `results/tables/kepco/annual_handoff/kepco_annual_ef_sensitivity_long_by_province_fuel_technology.csv`
- `results/tables/kepco/annual_handoff/kepco_annual_ef_editable_by_fuel_technology.csv`
- `results/tables/kepco/annual_handoff/kepco_annual_ef_editable_by_province_fuel_technology.csv`
- `results/tables/kepco/annual_handoff/kepco_annual_ef_editable_handoff.xlsx`
- `results/figures/kepco/fuel_technology_year/year=YYYY/`

The downstream pipeline reads the canonical processed copy at
`data/processed/kepco/emission_factors/kepco_annual_ef_distribution_long_by_fuel_technology.csv`,
not the presentation copy under `results/`.

The annual emission factor tables keep only fuel-technology classes with measured data. They hold
these columns.

- generation-weighted annual EF
- annual plant-level EF mean, standard deviation, p10, p25, median, p75, p90,
  min, max and IQR
- plant-month EF mean, standard deviation, p10, p25, median, p75, p90, min,
  max and IQR
- plant count, plant-month count, valid generation, generation coverage and
  date coverage

The main annual emission factor tables use the `operational_primary` monthly eligibility rule. It
excludes structurally invalid pollutant-months, pollutant-specific high-EF or implausible-zero
observations, and positive-generation months below a 1% monthly capacity factor. Recent pollutant
level shifts stay in the primary estimate as review flags, because they may be real control or
operating changes. The long sensitivity tables beside it compare this primary result with the
`low_load_inclusive` and `conservative_quality` screening rules.

## Literature and Benchmark Sources

### South Korea aggregate air pollutant benchmark

The CREA/Solutions for Our Climate report *Bridge to Death* cites South Korean Ministry of Trade,
Industry and Energy data giving aggregate air pollution intensities of `0.171 kg/MWh` for
gas-fired power and `0.561 kg/MWh` for coal-fired power. The report also notes that gas-plant NOx
can run high during startup, shutdown and partial-load operation.

Source:
<https://energyandcleanair.org/wp/wp-content/uploads/2021/12/SFOC-Air-Quality_Health-Impacts_Gas-Power_.pdf>

### East Asian fossil-power unit benchmarks

Lee et al. (2021) report these 2018 values for Taiwan's fossil-fuel power units.

- Coal, C-II/C-III: PM `0.0415`/`0.0162`, SOx `0.3203`/`0.1442` and NOx
  `0.3329`/`0.1810 g/kWh`.
- LNG: PM roughly `0.0085` to `0.0202 g/kWh`, SOx roughly `0.00086` to
  `0.00206 g/kWh` and NOx roughly `0.1783` to `0.2231 g/kWh`. The same study
  reports a unit-level LNG NOx range of `0.072` to `0.403 g/kWh`.
- Oil, 2018: SO2 `1.157`, NOx `0.805` and PM `0.056 g/kWh`.

Source:
<https://www.mdpi.com/1996-1073/14/18/5716>

### Coal standards and China comparison

CREA's international standards comparison reports coal-plant concentration limits, not
generation-based EFs. It still gives useful regulatory context.

- Existing coal plants: South Korea `286` SO2, `308` NOx, `36` PM mg/m3. China, all plants,
  `200` SO2, `100` NOx, `30` PM mg/m3. China 2020 ULE `35` SO2, `50` NOx, `10` PM mg/m3.
- New coal plants: South Korea `229` SO2, `164` NOx, `18` PM mg/m3. China `35` SO2, `50` NOx,
  `10` PM mg/m3.

Source:
<https://energyandcleanair.org/comparison-of-coal-power-plant-emissions-standards/>

For China, Liu et al. (2015) report pre-ULE coal power generation-based emission factors. Their
preprint table shows a large decline across 2002-2010, but its 2010 coal factors are still near
SO2 `2.48`, NOx `2.67` and PM2.5 `0.27 g/kWh`, far above post-control Korean and Taiwanese values.
Liu et al. (2019) show that China's later ultra-low-emission retrofits cut NOx, SO2 and PM EFs by
up to one to two orders of magnitude, and stress that EF variability across units and time still
matters.

Sources:
<https://acp.copernicus.org/preprints/15/18787/2015/acpd-15-18787-2015.pdf>
<https://www.pku-atmos-acm.org/static/pdfs/Liu%20X%202019%20EST_1.pdf>

## Plausibility Check

### coal steam turbine

KEPCO coal steam turbine factors:

- 2021: NOx `0.126`, SOx `0.139`, TSP `0.009 kg/MWh`
- 2025: NOx `0.088`, SOx `0.118`, TSP `0.007 kg/MWh`

These are lower than the South Korea aggregate coal air-pollution benchmark (`0.561 kg/MWh`
summed air-pollution intensity) and lower than Taiwan's 2018 coal NOx and PM benchmarks. SOx is
near Taiwan's lower-capacity-class value. That is plausible for heavily controlled large KEPCO
units. The comparison does suggest we should say that the table comes after the QC checks, is
pollutant-specific and covers the KEPCO subsidiaries only, not a national all-coal inventory.

### Coal IGCC

KEPCO coal IGCC factors:

- 2021: NOx `0.106`, SOx `0.005`, TSP `0.003 kg/MWh`
- 2025: NOx `0.110`, SOx `0.011`, TSP `0.001 kg/MWh`

The very low SOx/TSP values point the right way for an advanced, single observed technology
cohort, but the cohort is small. Treat them as plausible with a sample-size caveat.

### Natural gas combined cycle (NGCC)

KEPCO natural-gas CCGT factors:

- 2021: NOx `0.132`, SOx `0.000`, TSP `0.000 kg/MWh`
- 2025: NOx `0.080`, SOx `0.000`, TSP `0.000 kg/MWh`

Until 2026-11-12 these were `0.164` (2021) and `0.095` (2025), because the steam turbines' output
was missing from the denominator. The NOx values sit within the Korean gas aggregate benchmark
(`0.171 kg/MWh`, an all-pollutant intensity and so an upper bound for NOx) and the Taiwan LNG NOx
values (`0.072` to `0.403 g/kWh`). The source reports SOx/TSP as zero for gas plants, which are
not monitored for them. Those zeros are unmeasured (decision K3), not factors.

### Natural gas combined heat and power (CHP)

KEPCO natural-gas CHP has NOx `0.187 kg/MWh` in 2021 and `0.073 kg/MWh` in 2025 (`0.226` and
`0.084` before Bundang's steam turbines were counted). Ilsan's steam turbines are probably missing
from East-West's source, so the factor may still be high. SOx/TSP are not in the annual emission
factor table for this class. The NOx values are within the Taiwan LNG range, but the pollutant
coverage gap should stay visible.

### Biomass and bio-oil/diesel

Biomass and bio-oil/diesel values are plausible in size, but the sources reviewed here give no
strong Korea-specific benchmark for them. Treat them as internal-data estimates until a
fuel-specific literature review.

### Oil

KEPCO conventional oil factors:

- 2021: NOx `0.301`, SOx `0.011`, TSP `0.002 kg/MWh`
- 2025: NOx `0.215`, SOx `0.002`, TSP `0.012 kg/MWh`

These are lower than Taiwan's oil NOx/SO2 benchmarks, and far lower for SOx. Lower-sulfur fuel,
controls or reporting boundaries may explain it.

The 2025 oil internal-combustion cohort is the strongest follow-up flag, at NOx `1.889`, SOx
`0.074` and TSP `0.060 kg/MWh`. NOx is above the Taiwan oil benchmark (`0.805 g/kWh`), TSP is
similar and SOx is much lower. The cohort has one observed plant. Keep it in the annual emission
factor table but mark it as a small-n, high-NOx cohort for review.

## Recommended wording

Use the generation-weighted EF as the primary scalar for model input, and show the plant-level and
plant-month distribution columns beside it. For MACRO, these columns help most.

- `{pollutant}_ef_kg_per_mwh`
- `{pollutant}_plant_ef_median_kg_per_mwh`
- `{pollutant}_plant_ef_p10_kg_per_mwh`
- `{pollutant}_plant_ef_p90_kg_per_mwh`
- `{pollutant}_monthly_ef_median_kg_per_mwh`
- `{pollutant}_monthly_ef_p10_kg_per_mwh`
- `{pollutant}_monthly_ef_p90_kg_per_mwh`
- `{pollutant}_plant_count`
- `{pollutant}_plant_month_count`
- `{pollutant}_generation_coverage_pct`

The weighted average stays available for modeling, and the spread, coverage and small-sample
caveats are in plain view.

## The panel against CleanSYS's annual emissions

CleanSYS (cleansys.or.kr, Korea Environment Corporation) publishes each facility's annual
stack-monitoring (TMS) mass, 2015 onward, in kg per year. `make cleansys` downloads it for the five
companies, one response per company, recorded by URL, request and SHA-256 in
`kepco_raw_files.csv`. `make cleansys-check` compares it with the panel's annual plant totals by
plant, year and pollutant (TSP, SOx, NOx) and writes
`results/tables/kepco/cleansys/cleansys_annual_comparison.csv`. Facility codes are mapped to the
panel's plants in `reference/kepco_cleansys_facilities.csv`. `ratio` is the panel over CleanSYS,
and each row carries one flag (`FLAGS` in `plausibility/cleansys.py`). A match is within 1% or 1
tonne. CleanSYS covers the five companies only through facilities with stack monitoring, and it
has no monthly or by-stack detail. Midland is not in the panel (since 2026-12-03, `factors.md`
§3), so the comparison has no Midland rows.

The table marks known exceptions in `known_exception`.

- **East-West 2024.** East-West's own 2024 mass is wrong in both of its data.go.kr datasets.
  15099768 is 0.18-0.70 of CleanSYS (Ulsan NOx 75 t against 418 t), and 15083317 has its columns
  shifted (Dangjin NOx 75 t). The panel withholds it (`clean/eastwest_power/cleaner.py`).
  CleanSYS's own 2024 is in line with its 2023 and 2025.
- **Donghae.** East-West's NOx and dust run short of CleanSYS every year (0.76-0.95 in the current
  data.go.kr file). Its SOx matches.

Gas plants report no SOx or TSP to CleanSYS. Where the panel has zero, the flag is `not_measured`.
