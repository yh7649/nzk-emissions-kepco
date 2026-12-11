# KEPCO emission factors and stacks

Status as of 2026-10-27. §2 and §5 were updated on 2026-11-12 (combined-cycle steam turbines
counted, South-East's non-operating days dropped, East-West's 2024 pollutants withheld), and the
document moved into the nzk-emissions-kepco plug-in on 2026-12-03. It is the companion to
nzk-emissions's `docs/factors.md` (§4, power). This one covers where the KEPCO emission factors
and the coal stack parameters come from, and that one covers how the factors enter the
inventory. [`dataset.md`](dataset.md) describes the panel's columns, and
[`plausibility.md`](plausibility.md) the factors' external plausibility check.

**Plain-English sections** are marked 🟢.

---

## 0. Summary 🟢

- **What it is.** The five thermal power generation subsidiaries of the Korea Electric Power
  Corporation (KEPCO: East-West, Western, Southern, South-East, Midland) publish monthly or daily
  generation and CEMS-based NOx, SOx and TSP (their 'dust', 먼지) for their plants. Midland
  publishes its generation only. Its stack mass is public only as CleanSYS's annual total per
  site (§3), so the panel and the factors pool the other four. The pipeline scrapes those
  reports, cleans each company's into one schema, runs QC checks on them and combines them into a
  monthly panel by reporting unit. An R script then computes **output-based emission factors per
  fuel, technology and year** (kg per MWh of generation as reported, generation-weighted). KHNP's
  generation joins a generation-only panel. It has no emissions.
- **Where it is used.** The factors are the rows of this plug-in's
  `data/uncalibrated_power_factors.csv` (until 2026-12-03 the KEPCO rows of nzk-emissions's
  `gcam_kaist_ef_uncalibrated_factors.csv`). With `--power-factors kepco`, nzk-emissions's factor
  step (`factors/`) uses them for coal, oil and biomass power and for gas NOx (nzk-emissions's
  `docs/factors.md` §4, gas combined cycle from 2021, gas steam/CT from 2022). From 2026-11-11 to
  2026-11-12 gas NOx kept CAPSS's calibrated factor instead (decision K8, withdrawn, §5). The coal
  stack geometry (CREA 2021, appendix 2) sets the stack parameters of the KEPCO coal plants in
  nzk-emissions's spatial step (`spatial/`).
- **Where it came from.** The pipeline was built in NZK-APHIAM and moved here on 2026-10-27. Run
  on the same raw data, it reproduces NZK-APHIAM's panel, factor table and stack tables byte for
  byte.
- **How it relates to APHIAM.** None of this runs inside `nzk-emissions build`. It rebuilds the
  factor table that nzk-emissions reads in runs with `--power-factors kepco`, so rerunning it
  changes only those runs' results. By default nzk-emissions uses power factors calibrated to
  CAPSS 2021, whether or not the plug-in is installed. The plausibility checks against the
  literature and against CAPSS are research only.

## 1. Pipeline 🟢

| Step | Make | Code | Writes (workspace) |
|---|---|---|---|
| Fetch the kept raw snapshots | `inputs` | `scrape/raw_files.py --fetch` | `data/raw/kepco/` |
| Download fresh raw data (needs `.env`) | `scrape` | `scrape/<company>/` | `data/raw/kepco/<company>/` |
| Clean, standardize, QC-check, combine | `panel` | `clean/`, `combine/`, `qc/` | `data/interim/kepco/`, `data/processed/kepco/` |
| Re-run the QC checks only | `qc` | `qc/` | `data/processed/kepco/` |
| Generation-only panel with KHNP | `generation` | `clean/generation_panel/` | `data/processed/kepco/generation/` |
| Emission factors, tables, figures | `factors` | `r/kepco_monthly_analysis.R` | `data/processed/kepco/emission_factors/`, `results/tables/kepco/`, `results/figures/` |
| Coal stack tables from CREA 2021 | `stacks` | `scrape/stack_properties.py` | `results/diagnostics/kepco/stack_properties/` |
| Factor table matches the KEPCO table | `factors-check`, `factors-refresh` | `factors/refresh.py` | `results/diagnostics/factors/` |
| Record the raw files | `raw-files` | `scrape/raw_files.py` | `results/diagnostics/kepco/` |
| R packages, R tests | `r-install`, `test-r` | `r/` | none |
| *Research:* literature plausibility check | `plausibility` | `plausibility/` | `results/tables/kepco/emission_factor_plausibility/` |
| *Research:* EPSIS × KEPCO vs CAPSS | `epsis` | `plausibility/epsis.py` | `results/tables/epsis/` |
| *Research:* unit map | `map-units` | `r/map_kepco_units.R` | `results/figures/kepco/` |
| *Research:* editable factor workbook | `handoff` | `factors/handoff_workbook.py` | `results/tables/kepco/annual_handoff/` |

Code never writes the packaged tables. `stacks` and `raw_files` write their rebuilt tables to
`results/` and fail on `--check` if the package differs. Copy them in only after reviewing the
difference. The R analyses (`r/`, the subsidiary workspace and cohort queries) are research only
and not part of the package. Code paths are under `src/nzk_emissions_kepco/`.

## 2. What the factors are

`kepco_monthly_analysis.R` keeps a reporting unit's pollutant-month when it passes the
`operational_primary` eligibility rule ([`dataset.md`](dataset.md), "Emission factor analytical
eligibility"). It then divides a class's total retained mass by its total retained generation. A
class-year is suppressed when retained generation covers less than half of the class's positive
generation. The result, `kepco_annual_ef_distribution_long_by_fuel_technology.csv`, carries the
weighted factor beside the plant and plant-month distributions.

KEPCO measures **NOx, SOx and total dust (TSP)** only. It reports no PM10, PM2.5, VOC, NH3 or CO.
For gas combined cycle the companies report SOx and dust as zero. Gas plants are not monitored
for them, so those zeros are not measurements (§5). Zero SOx months at a monitored biomass or oil
unit are kept as measurements. Yeongdong's wood-pellet unit 2, for example, reads 0.00 ppm for
four months of 2021, between months of 0.003-0.04 ppm. [`dataset.md`](dataset.md), "Emission
factor analytical eligibility", gives the reasoning.

**Combined cycle is counted whole** (since 2026-11-12). A combined-cycle steam turbine has no
stack and burns nothing. It runs on its gas turbines' exhaust. Southern (Busan, Shin-Incheon,
Yeongwol) and South-East (Bundang) report emissions per gas turbine, and the cleaners used to
divide them by the gas turbines' own output, which left out 25-39% of each plant's electricity.
They now divide a block's or plant's stacks by all of its generators ([`dataset.md`](dataset.md),
"Source Logic"). Southern's monthly sums now match its own annual reported generation within 2%.
KEPCO's combined-cycle NOx factor falls by a fifth.

| Year | Before (kg NOx/MWh) | After |
|---|---:|---:|
| 2021 | 0.1645 | 0.1319 |
| 2022 | 0.1373 | 0.1106 |
| 2023 | 0.1149 | 0.0960 |

The combined-cycle CHP factor (Bundang and Ilsan) goes from 0.226 to 0.187 in 2021.

**East-West's Ulsan and Ilsan are probably still short of their steam turbines (open).**
East-West's source lists Ulsan's combined-cycle units 7-14 and Ilsan's units 1-6 at their gas
turbines' capacity only. Their steam turbines' output is probably missing upstream, where the
cleaner cannot add it. A check on 2026-11-12 with the data in hand could not settle it either
way.

- No independent plant generation for either plant is in the workspace or the repository.
  EPSIS's generation table here is national, by fuel. The generation-only panel takes East-West's
  generation from the same file. GPPD has capacity only (Ilsan 900 MW).
- The capacities confirm the configuration. EPSIS's unit capacities (발전기 세부내역, `make
  roster`) give Ulsan combined cycle 1-4 gas turbines of 200, 300, 300 and 573 MW and steam
  turbines of 100, 150, 150 and 299 MW. The source's units 7-14 add up to the gas turbines alone
  (1,374 MW). Ilsan's six 100 MW units are its gas turbines, and its two steam turbines (300 MW)
  are not listed.
- The generation points the same way but gives no number to correct with. Against the listed
  (gas-turbine) capacity, no month goes far above 1. Ilsan reaches at most 0.96 and Ulsan's two
  287 MW units at most 1.06 (November 2014, within a gas turbine's cold-weather margin over its
  rating), though they run at about 0.9 in their busiest months. Block output at that load would
  read about 1.4 against the gas turbines' capacity.

So the cleaners stay as they are, and no estimate enters a factor. Suppose Ulsan's steam turbines
produced 0.5-0.6 of its gas turbines' output (their capacity ratio, and what Busan's and
Shin-Incheon's do). KEPCO's 2021 combined-cycle factor would then be 0.119-0.121 kg/MWh instead
of 0.132. Ulsan is 4.6 of the class's 26.4 TWh. Ilsan is in the combined-cycle CHP class, which
no pure factor uses (0.187 would be about 0.16). Settling it needs plant-level generation for
Ulsan and Ilsan, from EPSIS's plant statistics or East-West's own reports. Since K8 was withdrawn
(2026-11-12) the combined-cycle factor is in use for gas NOx (§5), so this also moves the tags.

**What "98% of cohort generation" covers.** The coverage in an uncalibrated factor's basis is
measured against the panel's own fuel-technology class, so it cannot see a company the panel
lacks. Midland is not in the panel. The 2021 coal factor is four companies' (139.8 TWh), and
Midland's 31.9 TWh, 19% of KEPCO's coal generation, is not in it. With Midland's 2021 filled from
CAPSS (§5), the five companies' coal would be NOx 0.115 (0.91x the 0.126 in use), SOx 0.133
(0.95x) and TSP 0.0089 (0.98x) kg/MWh. The factor in use stands under K1. Whether to fold in
Midland's CAPSS-derived values is a question for the PIs.

**Namjeju's bio-heavy oil is measured but unused.** Southern's Namjeju steam plant (fuel
`bio_oil_and_diesel`, bio-heavy oil and diesel) reported 765 GWh in 2021 at NOx 0.121, SOx 0.109
and dust 0.0125 kg/MWh (dust in 11 months of 12). No uncalibrated factor reads it. The oil factor
is Ulsan's B-C oil units alone (1,494 GWh, SOx 0.011), and the biomass factor is Yeongdong's wood
pellets alone. Pooled with Ulsan, oil SOx would be 0.044 kg/MWh, four times the factor in use.
Which GCAM-KAIST technology carries Namjeju's generation (refined liquids or biomass) is not known
here, so the plant stays out of both classes until that is settled. It is a question for the
PIs, not decided.

**How they are used** (nzk-emissions's `docs/factors.md` §4). Since 2026-10-27 the factors apply
as measured to each power technology's electricity output, with no CAPSS scaling. `make
factors-check` keeps the rows of `data/uncalibrated_power_factors.csv` equal to the factor table.
PM10 and PM2.5 are KEPCO's TSP factor times CAPSS 2021's PM10/TSP or PM2.5/TSP ratio for the
power-plant fuel and equipment that `kepco_capss_pm_size_ratios.csv` matches to each class.

**What the CAPSS share is.** CAPSS Handbook VII (§1.1, public power plants, with district heat
following the same method) takes TSP, SOx, NOx and CO from continuous emissions monitoring
systems (CEMS, Korea's CleanSYS network, also called TMS) wherever a stack reports them. Otherwise
it computes emissions as fuel use × an uncontrolled factor × (1 − control efficiency). CEMS do
not measure PM10 or PM2.5, so those always come from the formula, with uncontrolled factors from
AP-42, WebFire and SPECIATE (Table 1-3, bituminous coal TSP 50, PM10 29.1, PM2.5 10.14 kg/t). The
PM2.5/TSP share is therefore a computed fine fraction over a mostly measured total, not a
measured size split. The handbook never mentions condensable PM, and its factors are filterable
ones. KEPCO's CEMS are assumed to measure filterable TSP too (no Korean CEMS method source is
cited).

**AP-42, the comparison.** The table gives AP-42's filterable PM size shares (PM10 / PM2.5 of
total PM) by control device, against CAPSS's shares.

| Fuel-technology class | CAPSS | AP-42 | AP-42 source |
|---|---|---|---|
| Coal steam turbine (AP-42: pulverized coal) | 0.967 / 0.770 | electrostatic precipitator (ESP) 0.67 / 0.29, scrubber 0.71 / 0.51, baghouse 0.92 / 0.53 | Table 1.1-6 |
| Oil, residual, utility boiler | 0.799 / 0.506 | uncontrolled 0.71 / 0.52, ESP 0.63 / 0.41, scrubber 1.00 / 0.97 | Table 1.3-4 |
| Biomass (wood) | 0.928 / 0.866 | ESP 0.74 / 0.65 | Table 1.6-1 |
| Gas | 1.00 / 1.00 | all PM under 1 µm | sections 1.4 and 3.1 |

Coal's gap is decision K5, and the missing condensables are C16. The AP-42 chapters are not
redistributed here. They were downloaded on 2026-10-27.

| File | URL | SHA-256 |
|---|---|---|
| AP-42 1.1, bituminous and subbituminous coal (9/98) | <https://www.epa.gov/sites/default/files/2020-09/documents/1.1_bituminous_and_subbituminous_coal_combustion.pdf> | `a2a5aab01fe89ffb2d04a85a523dc4886f84194c833073680c772ff97ae3ec2e` |
| AP-42 1.3, fuel oil (5/10) | <https://www.epa.gov/sites/default/files/2020-09/documents/1.3_fuel_oil_combustion.pdf> | `902a386eaa84f6e0126a1f4f07611f1e025e4bf35ef431f1e71753d783332ead` |
| AP-42 1.4, natural gas | <https://www.epa.gov/sites/default/files/2020-09/documents/1.4_natural_gas_combustion.pdf> | `518f09eefe6b8b9ccacb764715efe0b30d9e2f0ac2ee4049077a0b6af1d5fed4` |
| AP-42 1.6, wood residue in boilers | <https://www.epa.gov/sites/default/files/2020-09/documents/1.6_wood_residue_combustion_in_boilers.pdf> | `5a59ea735410479f50aad3f1706db817841e6bcbd67fba650690fd862771187a` |
| AP-42 3.1, stationary gas turbines (4/00) | <https://www.epa.gov/sites/default/files/2020-10/documents/c03s01.pdf> | `f637c092a04944834b98fd5680d1229b7381b13bb673ce6d748b2c2bc30c148b` |

The CAPSS Handbook VII PDF is recorded in the private audit repository's (nzk-emissions-audit) `docs/factor_evidence/power_literature/korea_ef_references/sources.csv` (SHA-256
`fd84b21d…7ed37`).

## 3. Raw data: what is kept where 🟢

The project owner set the rule on 2026-10-27 and changed it on 2026-12-02.

- **`data/raw/kepco/` (gitignored) holds only files that can be fetched again**, so it may be
  cleared like any output. `make inputs` fetches them back.
- **A file its source can serve again unchanged** is recorded by URL and SHA-256 only.
- **A file it cannot** is also mirrored on GitHub, as an asset of the `kepco-raw-v1` release.
- **Midland's data-request workbook is no longer an input** (since 2026-12-03, before the
  plug-in was made public). It stays on the private audit repository's release only, unused and
  no longer recorded in `kepco_raw_files.csv` (below).
- **A file only the project owner should hold is private.** It is kept off every release,
  recorded by checksum only, and available from the project owner on request. None is recorded
  today. The only one, the teammate's plant roster, was replaced by EPSIS's public lists on
  2026-12-03 (below).

`kepco_raw_files.csv` records every file, its checksum, its source and its `availability`
(`release`, `source` or `private`). `nzk_emissions_kepco.scrape.raw_files` sorts the files by the
rules in its `SOURCES` table, and `make inputs` fetches the mirrored ones. Plain Git cannot hold
them (Southern Power's daily generation XML is 145 MB, over GitHub's 100 MB file limit), and
release assets are easier to remove later than Git history.

| Folder | Files | MB | Kept on GitHub? | Why |
|---|---:|---:|---|---|
| `eastwest_power/`, `western_power/`, `southern_power/…emissions` | 9 | 7.2 | yes | data-portal file datasets: the provider replaces the file and the API serves only the current one |
| `southern_power/…annual_generation` | 2 | <0.1 | yes | data-portal file download by attachment id, replaced on update |
| `southern_power/…daily_generation` | 3 | 188 | yes (borderline) | the open API takes a date range and could serve these dates again, but revisions cannot be ruled out and a fresh response never matches byte for byte |
| `southeast_power/` | 28 | 7.6 | yes | website exports. Nothing before 2020-07-16 is served although 2015 onward is advertised |
| `midland_power/generation/` | 3 | 1.6 | yes (borderline) | open API by month range, as for Southern's daily generation |
| `khnp/` | 4 | 1.0 | yes | rolling API: the last few days only, date parameters ignored |
| `plant_location_dates/` | 38 | 3.3 | yes | snapshot (2026-06-30) of the official pages behind the location crosswalk |
| `plant_location_dates/source.2026-12-03/` | 54 | 3.5 | yes | the same, with the OpenStreetMap footprints and the EPSIS page that replaced the roster |
| `epsis_roster/…details_<year>` | 14 | 7.2 | no | EPSIS's year-end generator lists, 2012-2025. A published year is served again byte for byte |
| `epsis_roster/epsis_generators_<date>/` | 13 | 148 | yes | EPSIS's generator list as registered on that day. It serves today only |
| `epsis/` | 1 | 0.7 | yes | EPSIS generation page. EPSIS revises past years (research input) |
| `crea/` | 1 | 3.2 | no | the CREA 2021 report, a fixed published PDF, downloaded again from its URL |

The release is public, on this plug-in's repository (`kepco-raw-v1`, 2026-12-10), and holds the
155 files of the rows marked "yes" above, each checked against its recorded SHA-256 before upload.
Midland's former data-request workbook (three files) is not on it. A copy stays on the private
audit repository's release (nzk-emissions-audit), where the first upload was made on 2026-10-27.
`make inputs` downloads every missing `release` file from the public release with no login. To
use another copy, pass a URL or folder as `KEPCO_RAW_URL`. Without the mirror, `make scrape` gets
today's data from the providers and may not reproduce the packaged table (South-East serves
nothing before 2020-07-16, and the data-portal files are replaced over time). The packaged table
is the reviewed result.

`make inputs` names the files it cannot fetch, without failing. Those are the files recorded by
URL only, such as the CREA report. On 2026-10-27 an empty workspace rebuilt the panel and the
factor table from the release alone (`make inputs`, `make panel`, `make factors`), byte for byte
the same as the project owner's.

**Midland's emissions come from CleanSYS, not the workbook (2026-12-03).** Until 2026-12-03
Midland's data-request workbook gave the panel its only Midland rows (240), monthly mass per stack
outlet from 2024-01 to 2025-12, summed to ten generation subtotals. Before the plug-in goes
public, CleanSYS's public annual totals are to replace it. They cannot do so inside the monthly
panel, so the cleaner and the workbook's rows are gone and Midland has no emissions rows.

- **No months.** CleanSYS gives one total per facility and year. The factors screen each
  pollutant-month (`operational_primary`, covering low load, outliers, implausible zeros and
  partial months, §2) before dividing mass by generation, and an annual total cannot pass the
  same screen.
- **No split within a site.** Boryeong (170030) is one CleanSYS facility for its coal steam units
  (보령기력) and its combined-cycle block (보령복합), and Jeju (114001) is one for its oil steam,
  oil internal-combustion and gas combined-cycle units. CleanSYS cannot give either a factor by
  fuel and technology. The single-technology sites are Shin-Boryeong and Shin-Seocheon (coal
  steam), Incheon and Seoul (gas combined cycle) and Sejong (gas CHP).

No packaged factor changes. They are 2021 (gas steam/CT 2022), and Midland's workbook rows started
in 2024. Rebuilt from the same company tables with and without Midland, the factor table is byte
for byte the same. KEPCO's own 2024 and 2025 class factors (not packaged) lose Midland. Coal NOx
goes from 0.094 to 0.110 (2024) and from 0.088 to 0.109 kg/MWh (2025), combined-cycle NOx from
0.084 to 0.092 and from 0.080 to 0.078, and the oil steam and internal-combustion classes, Jeju's
alone, are gone. Earlier, CleanSYS matched the workbook's annual sums within 0.01% at every
Midland site except Shin-Seocheon, where CleanSYS is about 4.6% higher. Midland's CleanSYS totals
do not enter the factors, not even as plant-year rows for the single-technology sites outside the
monthly screen (kepco-K13 (midland-not-in-panel), the project owner's, 2026-12-10).

**KOEN's methodology evidence is not recorded yet.** South-East's mass is derived from its public
daily export (concentration and flow). Every constant of the derivation rests on a KOEN
data-request workbook and a June 2026 clarification that no table records.

- Each daily value is the mean of 288 five-minute readings, so a day's mass is the formula × 288.
- Concentrations are already corrected to 6% O2.
- NOx is converted at 46 g/mol (as NO2) and SOx at 64, at 22.4 L/mol.
- A/B stack labels sum to the numbered unit.
- KOEN's reported annual dust mass is what the 30 mg/Sm3 dust cut reproduces. Without the cut,
  derived dust is about three times KOEN's figure.

The workbook is in neither the workspace nor `kepco_raw_files.csv`. It should be registered as
`private` (or project-only on the release, if the project owner agrees) with its SHA-256, and a
test should recompute one of KOEN's reported annual figures. It may not settle two points. The 6%
basis is a boiler standard, and Bundang's gas turbines run at 15-19% O2 (median 17% in 2021) with
a flow per MWh that fits actual-oxygen flue gas. Whether their concentrations are corrected to
6%, 15% or not at all is therefore unconfirmed, and it changes Bundang's mass by up to 3.3x.

**Metadata paths and certificates.** Raw-file metadata written since 2026-11-12 records paths
relative to the workspace (`data/raw/kepco/…`). The eight `.metadata.json` files on the release
were written earlier and still carry the project owner's absolute paths, which goes away at the
next raw refresh. The South-East scrapers now verify www.koenergy.kr's certificate by default.
The site has served an incomplete chain, so a download may need `--ca-bundle` (or
`KOEN_CA_BUNDLE`) pointing at a PEM with the missing intermediate certificate. `--no-verify-tls`
remains as a last resort, and the metadata records which was used (`tls_verification` is
`verified`, `verified_with_ca_bundle` or `disabled`, and the release's files say `false`,
downloaded unverified).

**The roster, replaced by public sources (2026-12-03).** A plant roster compiled by a teammate
(received 2026-06-30, kept private) was the evidence for 14 plants' coordinates and for most
opening dates in the plant location crosswalk (`kepco_plant_location_dates.csv`). No code read it.
Its thermal, CHP and nuclear unit tables copy EPSIS's 발전기 세부내역 for 2021 (the 2020-2023
lists are identical for those units), with some hand edits, and its hydro, biomass, wind and
solar tables are EPSIS's 발전기별 발전설비. Both are public, and `make roster-fetch` and `make
roster` now rebuild them (`scrape/epsis_roster.py`, `clean/plant_roster.py`). Its coordinates and
a few hand-added rows have no public source. The crosswalk's 14 roster coordinates were therefore
replaced by OpenStreetMap plant-footprint centroids, the method of its other rows (all within
0.5 km of the roster's except Boryeong, 2.2 km), and its opening dates now cite EPSIS. Ten dates
changed. Seven roster values were the year alone (Honam, Sejong, Seocheon, Samcheonpo, Yeosu,
Gimpo, Taean, with Samcheonpo's 1984 at 1983.8 in EPSIS). Two were October stored as a decimal
number, 1979.1 and 2010.1 (Ulsan, Yeongwol). Ilsan's 1996 was its second block's. `make roster`
fails if an EPSIS-dated plant's opening month differs from its earliest unit's. The roster's
SHA-256 was `86591641ba639bb552cc0f8ed955fa41c02d450c29c528672c8a5bad771f749a`.

## 4. Reference tables

All are under `src/nzk_emissions_kepco/reference/`, and its `README.md` lists them.

- **Read by the cleaners.** `kepco_plant_location_dates.csv`, `kepco_plant_geography.csv` and
  `kepco_plant_retirement_dates.csv`, each with its `_official_evidence.csv`.
- **The coal stacks.** `kepco_stack_properties.csv`, `kepco_stack_unit_map.csv` and
  `kepco_stack_properties_official_evidence.csv`. nzk-emissions's `spatial/facilities.py` reads
  them when passed with `--kepco-stacks` and takes only the height, diameter, exit temperature and
  velocity. nzk-emissions packages only the medians, since CREA states no licence. The stack
  coordinates are CREA's as printed and are not used. At Taean (100 km), Shin-Seocheon (101 km),
  Honam (47 km), Donghae (22 km) and Dangjin (18 km) they lie that far from the plant in
  `kepco_plant_location_dates.csv`, which the evidence table now says. Hadong's and Samcheok's
  stacks map to Southern's reporting units since 2026-11-12, when those got identifiers.
- **Provenance the scrapers record.** `kepco_eastwest_power_fuel_type_mapping.csv`,
  `kepco_western_power_fuel_type_mapping.csv`, `kepco_southern_power_fuel_type_mapping.csv`,
  `kepco_southern_power_generation_unit_codes.csv`, `kepco_technology_mapping.csv`,
  `kepco_name_aliases.csv` and `kepco_plant_location_dates_archive.metadata.json`. The cleaners
  classify fuel and technology with their own rules and do not read these tables (their date
  windows included). `tests/test_clean_mapping_tables.py` and `tests/test_clean_southern_power.py`
  check that each table says what the code does, so an edit to one side fails until the other
  follows.
- **The raw-file record.** `kepco_raw_files.csv`.
- **The literature values for the plausibility check.** `literature_*.csv`, copied on 2026-12-03
  from the private audit repository's (nzk-emissions-audit)
  `docs/factor_evidence/power_literature/`.

## 5. Checks

- **Reproduction.** On 2026-10-27 the moved pipeline rebuilt NZK-APHIAM's panel, its metadata,
  the per-company tables, the factor table and the three stack tables byte for byte from the same
  raw files. The generation-only panel matched row for row. Its header now says `fuel_type` where
  NZK-APHIAM's older copy said `energy_type`.
- **`make factors-check`** compares every KEPCO row of the uncalibrated factor table with the
  factor table. A panel rebuilt with the 2026-11-12 cleaners fails it until the uncalibrated
  factors are refreshed. Dropping South-East's non-operating days moves the 2021 biomass factors
  (NOx 0.1796 to 0.1780, SOx 0.00346 to 0.00322, TSP -0.2%) and the coal ones by under 0.1%. Oil
  and IGCC do not move.
- **`make stacks`** here and nzk-emissions's **`make facilities-check`** rebuild the stack and
  facility tables and fail if they differ from the packaged ones.
- **EPSIS (research).** This check multiplies observed 2021 generation by fuel and form (the Korea
  Power Exchange's Electric Power Statistics Information System, EPSIS) by KEPCO's factor and sets
  the result against CAPSS 2021 power of the matching fuel and equipment (public and private power
  plants, with CAPSS from the same file nzk-emissions's factor step calibrates on). It was rerun
  on 2026-11-12 with the steam turbines counted.

  | CAPSS fuel, equipment | Pollutant | KEPCO × EPSIS / CAPSS |
  |---|---|---:|
  | bituminous coal, boilers | NOx / SOx / TSP | 0.94 / 1.03 / 0.91 |
  | anthracite, boilers (pooled coal factor) | NOx / SOx / TSP | 0.54 / 0.20 / 0.90 |
  | LNG, gas turbines (combined-cycle factor) | NOx | 1.41 (1.76 before 2026-11-12) |
  | LNG, gas turbines | SOx / TSP | 0 (KEPCO reports zero) |

  Coal agrees within 10%. Gas NOx sits 41% above CAPSS, against 76% before. Counting the steam
  turbines (§2) cut the factor by a fifth, and East-West's missing steam turbines may still hold
  part of the rest. Gas SOx and dust come out as zero because the companies report zero for gas
  plants, not because they were measured as zero. CAPSS has 238 t SOx and 836 t TSP.
- **CAPSS at KEPCO's own plants** (research, the private audit repository's
  (nzk-emissions-audit) `make kepco-capss-plants`, 2026-11-11, with numbers rerun on
  2026-11-12 with the steam turbines counted). Each KEPCO plant is placed in its 2021 district
  (point in polygon), and KEPCO's measured 2021 mass is set against CAPSS's public-power mass there
  (`analysis/kepco_capss_plants.py` there).
  - **They are the same measurements.** In 14 of the 20 districts NOx agrees within 5%, most to
    the tonne (Hadong 3,314 t, Dangjin 2,151 t, Samcheok 617 t, Busan 831 t), and SOx and dust
    agree too wherever KEPCO reports them. CAPSS takes power-plant NOx, SOx and dust from the same
    CEMS. The other six have explanations. Midland's plants, missing from KEPCO's 2021 data, share
    Incheon 서구 and Jeju-si. GS Donghae shares Donghae-si (KEPCO's Donghae units match CAPSS's
    anthracite rows, 427 t). KEPCO reports NOx for 6% of Pyeongtaek's generation and 92% of
    Taean's. Bundang's district also holds a district-heat plant.
  - **So CAPSS can supply what KEPCO does not measure, plant by plant.** CAPSS's mass at the
    agreeing plants over KEPCO's generation is a factor per MWh on KEPCO's boundary. For coal
    steam-turbine units (boiler type not recorded, six plants, 69% of the class's generation) it
    agrees within 11% with what nzk-emissions's factor step uses today for CO, VOC, NH3, BC, PM10
    and PM2.5 (the calibrated group factor at GCAM-KAIST's 2021 heat rate). The fallback is sound
    for coal. The plants' PM2.5/TSP is 0.79, against the 0.770 of CAPSS's category shares. For gas
    combined cycle (four plants) NOx is 1.25x the group factor (1.7x while the steam turbines were
    left out) and SOx 0.93x. Ilsan's combined-cycle CHP factor (0.315 kg NOx/MWh, 3.9x) is over
    its gas turbines' output only (§2).
  - **Why gas NOx sat above CAPSS.** KEPCO's gas plants with complete 2021 NOx (25.6 TWh with the
    steam turbines, 19.8 TWh before) emit 0.133 kg/MWh (0.172 before). CAPSS's LNG NOx for public
    and private power over EPSIS's steam and combined-cycle LNG generation (131.4 TWh) is 0.102
    kg/MWh. With district heat, over all of EPSIS's LNG generation including community energy
    (집단에너지, 168.2 TWh), it is 0.095. The rest of the gas fleet emits 0.088-0.095, so KEPCO's
    plants run 1.4-1.5x the rest per MWh (1.7x before). CAPSS's own categories
    (`gas_nox_by_category.csv`, `gas_nox_by_operator.csv`) split the 16.5 kt of LNG NOx in
    energy-industry combustion into public power (the five companies) 6.1 kt, private power
    (independent producers) 7.4 kt, district heat 2.5 kt and refineries 0.6 kt. Over their
    generation (the panel's gas plants plus Midland's, 51.8 TWh, the rest of EPSIS's steam and
    combined-cycle LNG, 79.6 TWh, and community energy, 36.8 TWh) that is 0.118 kg/MWh for the
    five companies, 0.093 for the independent producers and 0.067 for district heat (0.132 and
    0.086 before). KEPCO's completely reporting plants (0.133) now sit at the companies' average.
    In 2021 Busan ran at 0.114, Shin-Incheon 0.141, Yeongwol 0.121, Seoincheon 0.168 and Ulsan
    0.164 (the last over its gas turbines' output only), and Midland's at 0.080.
  - **KEPCO's gas NOx against CAPSS's, every edition** (`gas_nox_totals_by_year.csv`). KEPCO's four
    companies measure 3.0-5.9 kt of gas NOx a year in 2015-2023. That is 55-68% of CAPSS's
    public-power LNG NOx (the rest is Midland, whose stack mass the panel does not hold, and
    unreported months) and 16-26% of all of CAPSS's gas power NOx (public, private and district
    heat, 24-31 kt in 2015-2018 and 14-19 kt in 2019-2023). Private power fell from 18.6 kt to
    8.8 kt between the 2018 and 2019 editions while EPSIS's gas generation fell 6%. KEPCO's own
    plants fell by as much that year (below), so it looks real rather than a method change, but
    it is not checked. The national average per MWh is 0.235 (2018), 0.141 (2019), 0.114, 0.102
    (2021), 0.108 and 0.101 (2023) for power plants, and 0.206 to 0.091 with district heat
    (EPSIS's generation table starts in 2018).
  - **KEPCO's gas factor falls, 2015-2025** (`gas_nox_factor_trend.csv`,
    `gas_nox_by_plant_year.csv`, combined-cycle plants measured for at least 95% of their
    generation, zero-NOx months dropped under K3). Pooled over every measured plant it is 0.168
    (2015), 0.215 (2018), 0.119 (2019), 0.124 (2021), 0.109, 0.088 (2023) and 0.078-0.079 kg/MWh
    (2024 and 2025). East-West's 2024 gas NOx is withheld (below) and the file in hand has no
    East-West 2025, so the last two years mix plants. With Midland's former workbook rows
    (2024-2025, no longer in the panel since 2026-12-03) the last two were 0.075 and 0.082. At the
    same six plants (Andong, Busan, Gunsan, Shin-Incheon, Ulsan, Yeongwol) it falls from 0.169
    (2015) and 0.215 (2018) to 0.097 (2023). At the same five plants it falls from 0.114 (2021) to
    0.081 (2023), then holds at 0.083 and 0.080 in 2024 and 2025. The drops are plant by plant.
    Yeongwol went from 0.42 to 0.13 (2019-2020), Gunsan from 0.28 to 0.07 (2018-2020) and
    Shin-Incheon from 0.14 to 0.09 (2021-2023). Against the national power average the pooled
    KEPCO factor was 0.92x in 2018, 1.21x in 2021, 1.01x in 2022 and 0.86x in 2023 (1.15x, 1.60x,
    1.35x and 1.06x before the steam turbines were counted). Whether it stays below after 2023
    cannot be checked until CAPSS publishes its 2024 and 2025 editions.
  - **Decision: gas NOx on KEPCO's factor (K1, K8 withdrawn 2026-11-12).** On 2026-11-11 the
    project owner decided (K8, tentative, waiting for the PIs because it replaced their final K1)
    that gas NOx keep the CAPSS-calibrated group factor, the whole gas fleet's stack measurement
    over each scenario's 2021 gas fuel, and the two KEPCO gas NOx rows left the uncalibrated
    factors. On 2026-11-12, after the steam-turbine fix (§2), the project owner withdrew K8, and
    the rows are back. Combined cycle takes KEPCO's 2021 factor (0.131902 kg/MWh, 8 plants, 83% of
    the class's generation), and gas steam/CT its 2022 factor (0.125636, Pyeongtaek alone, as
    there is no 2021 gas steam factor). The reasons were these.
    - K1, which the PIs approved as final, covers gas NOx, so one rule holds for every fuel KEPCO
      measures.
    - With the steam turbines counted, KEPCO's 2021 combined-cycle factor (0.132) is close to
      CAPSS's for the same kind of plants, the five companies' gas power (0.118), and 1.3x the
      national power average.
    - The project owner prefers the measured, higher factor as an upper bound, with the PIs free
      to tune the pace of GCAM's GDP control (the PIs' "control speed").

    The caveats were recorded too. The first is coverage. KEPCO measures about 25.6 of 168 TWh of Korea's
    2021 gas generation, and CAPSS gives the independent producers 0.093 kg/MWh and district heat
    0.067, so on all of GCAM-KAIST's gas generation the factor puts 2021 gas NOx at 24.3 kt, 1.51x
    CAPSS's 16.1 kt (`modeled_over_capss` in nzk-emissions's
    `factors/uncalibrated_factor_check.csv`). A higher reference-case gas factor also raises the
    estimated benefit of moving off gas. East-West's Ulsan may still be counted without its steam
    turbines (§2). K9, which asked whether K8's coverage rule should also send oil and biomass back
    to CAPSS, was withdrawn with it.
  - **Midland's missing 2021, filled.** Midland's monthly generation is public back to 2012, and
    its plants are in the location crosswalk. CAPSS's public-power mass at its districts (less
    KEPCO's measured plants where a district is shared) over that generation therefore gives its
    2021 factors, coal 0.067 kg NOx/MWh (Boryeong and Shin-Boryeong 0.071, the new Shin-Seocheon
    0.032) and combined cycle 0.080 (`midland_2021_from_capss.csv`). CleanSYS's 2024 totals over
    Midland's public generation are of the same order (coal sites 0.04-0.07, Incheon and Seoul
    combined cycle 0.06-0.07 kg NOx/MWh). Over the same period South-East's, Southern's and
    Western's coal NOx factor fell by 13% (0.128 to 0.110, 2021 to 2024, with East-West's 2024
    unusable, below). With Midland the 2021 coal NOx factor moves from 0.127 to 0.115 kg/MWh (five
    companies, 169 TWh) and combined cycle from 0.134 to 0.117 (`five_companies_2021.csv`). Every
    plant of the four companies counts, each pollutant over the generation that reports it. Until
    2026-11-12 the table kept only plants reporting NOx for 95% of their generation. That left out
    Taean (92%, 31.6 TWh, the largest coal plant), so its "five companies" were five less Taean.
  - **Every edition, 2015-2023** (`five_companies_by_year.csv`). The median NOx gap at
    single-company districts is 0-4% in every year. The districts that disagree are shared with
    another operator (Donghae, Jeju-si, Bundang), half-covered by KEPCO (South-East's panel starts
    in July 2020), or South-East's NOx at Yeongheung, Yeosu and Bundang in 2022 and 2023, below.
    Midland's filled coal NOx follows the other companies at 0.56 kg/MWh (2015), 0.24 (2017),
    0.14 (2019), 0.067 (2021) and 0.052 (2023), against 0.53, 0.30, 0.17, 0.127 and 0.104.
  - **South-East's NOx gap points at CAPSS 2022-2023, not at the cleaner** (rewritten
    2026-11-12). At Yeongheung, Yeosu and Bundang, KOEN's derived NOx is 0.55-0.65 of CAPSS's
    public-power NOx in 2022 and 2023, while SOx and dust agree within 5% and 2021 agrees
    (Yeongheung 0.98). The earlier reading, that the export's own concentrations fall, was an
    artefact of averaging. The all-row mean at Yeongheung (13.4, 10.7, 8.1 ppm in 2021-2023)
    includes units 1 and 2, which KOEN's generation export shows idle through 2025 (unit 1 from
    January 2022, unit 2 from February 2022 after 523 GWh in January), their stacks reading
    near-ambient air. At the running units 3-6 the flow-weighted NOx is steady (11.6, 11.5,
    10.9 ppm), and so is each unit's kg/MWh. CAPSS's NOx at 옹진군 rises (2,823 t to 2,865 t,
    2021 to 2022) while KOEN's falls with the idle units (2,764 t to 1,842 t). KOEN's NOx times
    46/30 matches CAPSS in five of the six plant-years (Yeongheung 0.99 in 2022 and 0.94 in 2023,
    Yeosu 0.98 and 1.00, Bundang 0.84 and 0.98). The cleaner applies the same 46 g/mol to all five
    South-East plants, and Samcheonpo and Yeongdong agree with CAPSS without any factor
    (0.96-1.02) in the same years. That rules out a conversion error in the cleaner or a
    company-wide change. The 46/30 signature points at a conversion on CAPSS's side, or in the TMS
    feed to it, for these stacks in 2022-2023. Treat CAPSS 2022-2023 NOx at 옹진군, 여수시 and
    성남시분당구 as suspect in trend or rebase work until the environment ministry's annual TMS
    figure per stack settles it. No shipped number uses it, since the factors calibrate on 2021,
    which agrees. Whether to exclude those district-years is a question for the PIs.
  - **Every operator.** CAPSS's public and private power over EPSIS's generation gives a factor
    per MWh for every pollutant. Coal is NOx 0.136, SOx 0.141, PM2.5 0.0077, CO 0.112 and VOC
    0.014, and gas is NOx 0.102, CO 0.294, VOC 0.040, NH3 0.0097 and PM2.5 0.0066 kg/MWh
    (`national_per_mwh_2021.csv`).
  - **Two quirks.** CAPSS books Yeongdong's wood-pellet plant under kerosene, so nzk-emissions's
    factor step maps its 346 t NOx to oil power, and CAPSS's CO, VOC and NH3 for it are computed
    on kerosene (decision K7). Gas SOx and dust, which KEPCO reports as zero, are CAPSS's
    fuel-based values at these plants (0.0018 and 0.0065 kg/MWh for combined cycle, over the
    plants' whole generation).

  The two sources fill each other's gaps. CAPSS adds the pollutants KEPCO does not measure, gas
  SOx and dust, every operator's plants (Midland, independent producers, district heat) and a
  size split per plant. KEPCO adds generation as the denominator, units and technologies, months,
  and the years after CAPSS's latest edition (KEPCO's panel runs to 2025-2026). Where both cover a
  stack they agree, so a combined plant table (KEPCO's NOx, SOx, dust and generation, CAPSS's
  other pollutants at the same plant, and CAPSS alone for the plants KEPCO does not report) counts
  nothing twice. The pieces are computed above (2021). None is in use. From 2026-11-11 to
  2026-11-12 gas NOx took the whole fleet's measurement from CAPSS (K8, withdrawn). A combined
  plant table feeding the uncalibrated factors is a proposal, not done. It changes the factors the
  PIs approved (K1), so it waits on them.
- **East-West's 2024 pollutants are withheld (found and settled 2026-11-12).** The 2024 rows of
  East-West's published file are unusable, and the cleaner keeps their generation only.
  - **What the file says.** In the file as fetched (data.go.kr 15099768, 2026-06-29), East-West's
    2024 coal rows read NOx 0.003 kg/MWh (0.087 in 2023), SOx 0.059 (0.131) and dust 0.083
    (0.0065), and its gas rows read NOx zero beside positive SOx. The whole year reads this way.
    111 of the 112 coal unit-months with generation do (the 112th, Dangjin 6 in December, is all
    zero), and 101 of the 160 gas unit-months read NOx and dust zero beside positive SOx. The
    other 59 (Ulsan 54, Ilsan 5) read zero in all three. 2010-2023 read as before, and only 2024
    is rounded to two decimals.
  - **The columns are rotated, as the provider confirmed.** East-West replaced the file on
    2026-08-10 (`…_20251201`, 5,605 rows, adding 2025). Its 2010-2023 rows equal the fetched
    file's, and in every 2024 row it moves the three values exactly as the rotation reading said.
    Its NOx is the fetched SOx, its SOx the fetched dust, and its dust the fetched NOx. That fits
    2024's values having been entered as SOx, NOx, TSP under a header that lists TSP, SOx, NOx.
  - **The mass is still not usable, checked against CleanSYS.** Korea Environment Corporation
    publishes each CEMS-monitored facility's annual mass (CleanSYS, 연간 배출량). East-West's file
    matches it to the tonne at Dangjin, Ulsan and Ilsan in every year from 2015 to 2023 and in
    2025, and at Honam, which the file carries only to 2021. Donghae (Donghae and Donghae Bio
    together in the file) does not. Its SOx matches to within half a tonne in 2015-2023 and is
    0.997 in 2025, but its NOx is 0.76-0.95 and its dust 0.83-0.89 of CleanSYS's over 2015-2023
    and 2025 (CleanSYS's facility may hold more stacks, not checked). East-West's total, all its
    facilities together, is 0.98-1.00 in those years. In 2024 the file is short, even in the
    corrected columns.

    | 2024, file over CleanSYS | NOx | SOx | Dust |
    |---|---:|---:|---:|
    | Dangjin | 0.68 | 0.70 | 0.69 |
    | Donghae | 0.51 | 0.60 | 0.56 |
    | Ilsan (gas) | 0.68 | – | – |
    | Ulsan (gas, 54 unit-months with generation read zero) | 0.18 | – | – |
    | East-West, its four facilities | 0.59 | 0.67 | 0.66 |

    In 2023 and 2025 the same totals are 0.98-1.00. The shortfall is not a few missing months.
    Dangjin's NOx per MWh in the corrected column is 0.57-0.79 of the same month's in 2023, every
    month. Why is not known. Rotating the columns would put a 2024 factor 30-40% too low into the
    panel, so the cleaner does not correct them. It withholds them instead.
  - **What the pipeline does.** The cleaner leaves `nox`, `sox` and `dust_tsp` missing on all 312
    East-West rows of 2024 and keeps their generation and capacity. The rows become
    `active_partial`, with `row_status_basis` `published_pollutants_withheld`. The published
    values go to `data/interim/kepco/eastwest_power/eastwest_power_pollutants_withheld.csv`. The
    QC check raises `source_pollutants_withheld` (warning) in place of `missing_<pollutant>`.
    Missing mass is excluded from every factor screening rule.
  - **2024 factors, before and after** (`operational_primary`, kg/MWh).

    | Coal steam, 2024 | NOx | SOx | TSP |
    |---|---:|---:|---:|
    | Before (East-West's published columns) | 0.0758 | 0.1075 | 0.00858 |
    | After (East-West withheld) | 0.0944 | 0.1199 | 0.00811 |
    | Coverage of the class's generation, after | 0.78 | 0.78 | 0.76 |

    Nine plants count, against 10-11 before. East-West's generation stays in the class's total,
    so coverage falls (from 0.98 for NOx and SOx). No other 2024 class moves. East-West's gas NOx
    read zero and was already out (K3), and its oil units stopped in 2022.
  - **A side effect on earlier dust.** The misplaced 2024 "dust" (in fact SOx) had raised
    East-West's own dust outlier thresholds. Without it, 16 earlier unit-months become high-EF
    outliers, 12 of them Dangjin 10 in 2022. Coal TSP moves by 0.2% in 2022 (0.009370 to
    0.009391) and by under 0.1% in 2011, 2013, 2020 and 2023. 2021 does not move, and `make
    factors-check` passes.
  - **For scale only (an estimate, not used).** CleanSYS's 2024 mass at Dangjin, over the file's
    generation, is NOx 0.079, SOx 0.094 and TSP 0.0041 kg/MWh, below the pooled factor. Counted at
    that mass, Dangjin would bring the 2024 coal factor to 0.091, 0.115 and 0.0073.
  - **Who reads 2024.** No shipped number uses 2024. The uncalibrated factors are 2021's, and gas
    steam 2022's. The private audit repository's (nzk-emissions-audit)
    `analysis/kepco_control_curves.py` takes East-West's 2024 as the pipeline does (until
    2026-11-12 it left it out itself), and none of its 2024 or 2025 ratios moves (its
    `docs/3_gcam_tags.md` §5.1).
  - **Open.** The replacement file is not the panel's input. Taking it would add East-West's 2025,
    which matches CleanSYS as 2015-2023 do, and leave 2024 withheld. That means a raw refresh
    (`make scrape`), a new `kepco_raw_files.csv` and a new release asset, which needs the project
    owner. East-West's 2025 sustainability report, with its own 2024 totals, was not read. Its
    54 MB PDF came at about 4 kB/s.

  The two sources are recorded by URL and SHA-256 and kept in the workspace under
  `data/raw/references/eastwest_power_2024/`, not in Git.

  | Source | URL | Fetched | SHA-256 |
  |---|---|---|---|
  | CleanSYS annual emissions, East-West's five facilities, 2015-2025 (kg/yr, by POST with `s_year=2015`, `e_year=2025`, `selectComp=동서발전`) | <https://cleansys.or.kr/selectAnnualResult.do> (page <https://cleansys.or.kr/statAnnual.do>) | 2026-11-12 | `d08cf58a3801af755d0742e4a17d54ff5dbd50b70a8cd80fd235702ec3991a39` |
  | data.go.kr 15099768, the replacement file (`…_20251201`, modified 2026-08-10, `atchFileId` `FILE_000000003702594`, CP949 CSV) | <https://www.data.go.kr/data/15099768/fileData.do> | 2026-11-12 | `c48c51f650be9ef4a8cd1f3bd6b83bd1052ddcd9e79f52f65c4bba840af98492` |
- **Literature (research).** `make plausibility` compares the factors with the Korean and East
  Asian benchmarks in `src/nzk_emissions_kepco/reference/literature_*.csv`.
  [`plausibility.md`](plausibility.md) is the written external plausibility check.

## 6. Credentials

`make scrape` reads `DATA_GO_KR_API_KEY` and the endpoint URLs from `.env` (template
`.env.example`). The data-portal file datasets change URL when the provider uploads a new
version. The scrapers redact the key from every metadata file they write, and `.env` is
gitignored. A failed request never shows the key either. `requests` names the full URL, key
included, in its own errors, so the scrapers raise their own error with the redacted URL and the
exception's class only, never chained (`from None`). They also redact the key, raw or
URL-encoded, from any response preview they print. `tests/test_scrape_credentials.py` checks
every data.go.kr scraper against a reply that echoes the key back and against a connection
error. The South-East scrapers take an optional `KOEN_CA_BUNDLE` (§3), a file path and not a
secret.

## 7. What stayed in NZK-APHIAM

NZK-APHIAM is now an archive. Some work was left there on purpose. That includes the MACRO
validation and `docs/references/macro/` (the EPSIS check above makes the same comparison with
observed generation), the proof-of-concept fleet scenarios, the earlier minimum viable product,
the GWR and synthetic-control studies, the paused annual non-KEPCO plant panel (with
`manual_facility_links.csv`), the archived Midland concentration scrapers, and NZK-APHIAM's own
CAPSS statistics scraper (the EPSIS check reads this repository's CAPSS file instead). The
third-party PDFs behind the literature benchmarks are not copied. Their URLs and checksums are in
the private audit repository's (nzk-emissions-audit)
`docs/factor_evidence/power_literature/korea_ef_references/sources.csv`.
