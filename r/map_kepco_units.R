#!/usr/bin/env Rscript
# Map one mark per distinct KEPCO thermal reporting identity.
#
# Reads: data/processed/kepco/kepco_monthly_generation_emissions.csv.
# Writes: a PNG and a PDF map in results/figures/kepco/.
# Decisions: none.

source(file.path("r", "paths.R"))

packages <- c("dplyr", "ggplot2", "readr", "rnaturalearthdata", "sf")
missing <- packages[!vapply(packages, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) {
  stop("Missing R packages: ", paste(missing, collapse = ", "), call. = FALSE)
}

input_path <- kepco_processed_path("kepco_monthly_generation_emissions.csv")
if (!file.exists(input_path)) {
  stop("Missing processed KEPCO data: ", input_path, call. = FALSE)
}

fuel_labels <- c(
  biomass = "Biomass", bio_oil_and_diesel = "Bio-oil + diesel", coal = "Coal",
  natural_gas = "Natural gas", oil = "Oil", oil_and_natural_gas = "Oil + natural gas"
)
technology_labels <- c(
  combined_cycle_gas_turbine = "Combined-cycle gas turbine",
  cogeneration_chp = "Cogeneration (CHP)",
  conventional_steam_turbine = "Conventional steam turbine",
  integrated_gasification_combined_cycle = "IGCC",
  internal_combustion_engine = "Internal-combustion engine"
)
fuel_colours <- c(
  "Biomass" = "#009E73", "Bio-oil + diesel" = "#56B4E9", "Coal" = "#4D4D4D",
  "Natural gas" = "#0072B2", "Oil" = "#CC79A7", "Oil + natural gas" = "#E69F00"
)
technology_shapes <- c(
  "Combined-cycle gas turbine" = 17, "Cogeneration (CHP)" = 15,
  "Conventional steam turbine" = 16, "IGCC" = 18,
  "Internal-combustion engine" = 25
)

units <- readr::read_csv(input_path, show_col_types = FALSE) |>
  dplyr::mutate(
    display_unit_id = dplyr::if_else(
      !is.na(reporting_unit_id) & nzchar(reporting_unit_id), reporting_unit_id,
      paste(source_dataset, plant_name, observation_level, original_korean_unit_name, sep = ":")
    )
  ) |>
  dplyr::arrange(display_unit_id, date) |>
  dplyr::group_by(display_unit_id) |>
  dplyr::slice(1L) |>
  dplyr::ungroup() |>
  dplyr::filter(!is.na(plant_latitude), !is.na(plant_longitude)) |>
  dplyr::mutate(
    fuel = dplyr::recode(fuel_type, !!!fuel_labels, .default = "Other / unknown"),
    technology = dplyr::recode(technology, !!!technology_labels, .default = "Other / unknown")
  )

if (any(!units$fuel %in% names(fuel_colours))) {
  stop("Map has an unmapped fuel type.", call. = FALSE)
}
if (any(!units$technology %in% names(technology_shapes))) {
  stop("Map has an unmapped technology.", call. = FALSE)
}

# The source coordinate is a plant-site geocode, so separate co-located units
# radially by up to 2.5 km. The original coordinates remain in the input table.
units <- units |>
  dplyr::group_by(plant_latitude, plant_longitude) |>
  dplyr::arrange(display_unit_id, .by_group = TRUE) |>
  dplyr::mutate(
    site_unit_count = dplyr::n(),
    site_unit_rank = dplyr::row_number(),
    display_angle = 2 * pi * (site_unit_rank - 1) / site_unit_count,
    display_offset_km = dplyr::if_else(site_unit_count == 1L, 0, 2.5),
    display_latitude = plant_latitude + display_offset_km * sin(display_angle) / 111,
    display_longitude = plant_longitude + display_offset_km * cos(display_angle) /
      (111 * cos(plant_latitude * pi / 180))
  ) |>
  dplyr::ungroup()

land <- sf::st_as_sf(rnaturalearthdata::countries50) |>
  dplyr::filter(admin %in% c("China", "Japan", "North Korea", "South Korea"))

map <- ggplot2::ggplot() +
  ggplot2::geom_sf(data = land, fill = "#F2F0E9", colour = "#A9A69E", linewidth = 0.25) +
  ggplot2::geom_point(
    data = units,
    ggplot2::aes(display_longitude, display_latitude, colour = fuel, shape = technology),
    size = 3.5, alpha = 0.96
  ) +
  ggplot2::scale_colour_manual(values = fuel_colours, name = "Fuel type") +
  ggplot2::scale_shape_manual(values = technology_shapes, name = "Technology") +
  ggplot2::guides(
    colour = ggplot2::guide_legend(ncol = 1, override.aes = list(shape = 16, size = 4)),
    shape = ggplot2::guide_legend(
      ncol = 1, override.aes = list(colour = "#1F2933", size = 4)
    )
  ) +
  ggplot2::coord_sf(xlim = c(124.0, 131.8), ylim = c(32.5, 39.9), expand = FALSE) +
  ggplot2::labs(
    title = "KEPCO thermal reporting units in South Korea",
    subtitle = paste0("One mark per source-reported unit or generation block (n = ", nrow(units), ")."),
    x = "Longitude", y = "Latitude",
    caption = paste(
      "Color = fuel type; shape = technology.",
      "\nCo-located units are displaced radially by up to 2.5 km for visibility; input coordinates are plant-site geocodes."
    )
  ) +
  ggplot2::theme_minimal(base_size = 19) +
  ggplot2::theme(
    panel.grid.major = ggplot2::element_line(colour = "#D8D5CF", linewidth = 0.25),
    panel.grid.minor = ggplot2::element_blank(),
    plot.title = ggplot2::element_text(face = "bold", size = 30),
    plot.subtitle = ggplot2::element_text(colour = "#555555", size = 24),
    axis.title = ggplot2::element_text(size = 26),
    axis.text = ggplot2::element_text(size = 18),
    legend.position = "right",
    legend.box = "vertical",
    legend.key.width = grid::unit(1.1, "cm"),
    legend.title = ggplot2::element_text(size = 30, face = "bold"),
    legend.text = ggplot2::element_text(size = 26),
    plot.caption = ggplot2::element_text(hjust = 0, size = 14)
  )

figure_dir <- results_path("figures", "kepco")
dir.create(figure_dir, recursive = TRUE, showWarnings = FALSE)
png_path <- file.path(figure_dir, "kepco_thermal_reporting_units_map.png")
pdf_path <- file.path(figure_dir, "kepco_thermal_reporting_units_map.pdf")
ggplot2::ggsave(png_path, map, width = 16, height = 12, dpi = 300, bg = "white")
ggplot2::ggsave(pdf_path, map, width = 16, height = 12, device = grDevices::pdf, bg = "white")
message("Wrote unit-level KEPCO thermal map to ", figure_dir)
