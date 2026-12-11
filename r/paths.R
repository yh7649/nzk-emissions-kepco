# Workspace paths for the KEPCO analyses, mirroring src/nzk_emissions_kepco/__init__.py.
#
# Reads: NZK_EMISSIONS_KEPCO_HOME.
# Writes: nothing.
# Decisions: none.
#
# Generated files live under the workspace root. That is NZK_EMISSIONS_KEPCO_HOME when set
# (the Makefile sets it to the repository unless told otherwise), and otherwise the
# repository root found by walking up from the working directory. Run the scripts from the
# repository root, as the Makefile does.

repository_root <- function() {
  current <- normalizePath(getwd(), mustWork = TRUE)
  repeat {
    if (file.exists(file.path(current, "src", "nzk_emissions_kepco"))) {
      return(current)
    }
    parent <- dirname(current)
    if (identical(parent, current)) {
      stop(
        "Could not find the nzk-emissions-kepco repository; run from inside it or set NZK_EMISSIONS_KEPCO_HOME.",
        call. = FALSE
      )
    }
    current <- parent
  }
}

workspace_root <- function() {
  root <- Sys.getenv("NZK_EMISSIONS_KEPCO_HOME", unset = NA_character_)
  if (!is.na(root) && nzchar(root)) {
    return(normalizePath(root, mustWork = TRUE))
  }
  repository_root()
}

project_path <- function(...) {
  file.path(workspace_root(), ...)
}

data_path <- function(...) {
  project_path("data", ...)
}

kepco_processed_path <- function(...) {
  data_path("processed", "kepco", ...)
}

results_path <- function(...) {
  project_path("results", ...)
}
