#!/usr/bin/env Rscript
# Install the pinned CRAN packages in r/r_packages.txt ("package==version").
#
# Reads: r/r_packages.txt.
# Writes: the pinned packages into the R library.
# Decisions: none.
#
# Run from the repository root via `make r-install`.

options(repos = c(CRAN = "https://cloud.r-project.org"))

if (!requireNamespace("remotes", quietly = TRUE)) {
  install.packages("remotes")
}

specs <- readLines(file.path("r", "r_packages.txt"), warn = FALSE)
specs <- specs[nzchar(specs) & !startsWith(specs, "#")]
for (spec in specs) {
  parts <- strsplit(spec, "==", fixed = TRUE)[[1]]
  installed <- requireNamespace(parts[1], quietly = TRUE) &&
    as.character(utils::packageVersion(parts[1])) == parts[2]
  if (!installed) {
    remotes::install_version(parts[1], version = parts[2], upgrade = "never")
  }
}
