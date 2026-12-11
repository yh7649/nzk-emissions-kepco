# nzk-emissions-kepco agent instructions

This repository is the KEPCO plug-in for nzk-emissions. It ships KEPCO's measured power-plant
emission factors as one table, `src/nzk_emissions_kepco/data/uncalibrated_power_factors.csv`,
along with the pipeline that rebuilds it from raw data. Before finishing any task, run
`make format`, `make lint` and `make test`.

- **Simpler is better.** Prefer fewer folders, files, options and conventions. Delete what is
  no longer needed rather than keeping it just in case, and say so in the summary.
- **No loose files** except `README.md`, `LICENSE`, `CITATION.cff`, `pyproject.toml`,
  `Makefile`, `AGENTS.md`, `.gitignore`, `.env.example` and `__init__.py`. Code lives in folders
  named for their pipeline step (`scrape/`, `clean/`, `combine/`, `qc/`, `factors/`,
  `plausibility/`, `r/`). Tests are flat, `tests/test_<step>_<name>.py`.
- **Every script explains itself, and every folder explains its scripts.** Each script starts
  with one line on what it does, then `Reads:`, `Writes:` and `Decisions:` (the decisions it
  applies, or `none`). Each step folder has a `README.md` with the headings What this step does,
  Reads, Writes, How the files fit together, Decisions, Start reading at. Agents fill in only
  the mechanical `Reads:` and `Writes:` lines from the code. The summaries, decisions and folder
  explanations are the project owner's.
- **The factor table is the interface.** nzk-emissions reads it through
  `importlib.resources.files("nzk_emissions_kepco") / "data" / "uncalibrated_power_factors.csv"`,
  and its columns (`FACTOR_COLUMNS`) must match nzk-emissions's table of factors not calibrated
  to CAPSS. Changing its name, place or columns breaks nzk-emissions. Change both together and
  tag a release.
- **Packaged tables are inputs.** Code never writes to `data/` or `reference/` inside the
  package. It writes refreshed tables to `results/` for review. `data/`, `results/` and
  `.venv/` at the top are generated, disposable and untracked.
- **A missing factor never becomes zero.** A factor must be a positive measured number with a
  named source and basis. Otherwise leave a gap and say why.
- **Decisions** are the project owner's. Lay out the options, and never decide and log one in
  their voice. The decisions that apply today are nzk-emissions's KEPCO decisions, `K1`–`K10` in
  its `docs/decisions.csv` (K1, K3, K4 and K6 in the factors, K8 withdrawn, K10 makes this
  plug-in), cited here under those IDs. New ones go in this repository's `docs/decisions.csv`,
  with nzk-emissions's columns, as `kepco-`, a topic letter and the next number in that topic
  (`S` scope and layout, `K` KEPCO's factors and the panel behind them). The `K` numbers start
  at 11, so no `kepco-K` ID shares a number with nzk-emissions's `K1`–`K10` (kepco-S4
  (repo-prefixed-decision-ids)). A rule the code already applies gets a row with status `open`
  until the project owner marks it.
- **Data.** Every raw file is recorded by path and SHA-256 in
  `src/nzk_emissions_kepco/reference/kepco_raw_files.csv`. Never commit request-restricted data
  (Midland's data-request workbook, the private roster) or third-party files whose licence does
  not allow redistribution. Record their URL and SHA-256 instead.
- **Credentials** live only in `.env` (template `.env.example`), never in Git, logs or metadata.
- **No personal names of others and no private links** in code, docs or commit messages.
