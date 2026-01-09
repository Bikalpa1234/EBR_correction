# Water Resources Data Visualization Script
# Dual-axis plot for Precipitation and Soil Water Content Analysis

# Load required libraries
library(ggplot2)
library(dplyr)
library(lubridate)
library(reshape2)
library(scales)

# Define variables (easily changeable)
# ===================================
# File path for CSV data
csv_file_path <- "Ashland_weather.csv"  # Change this to your actual file path

# Field capacity and available water content thresholds
field_capacity <- 0.33
available_water_content <- 0.197

# UAS flight times (format: "M/D/YY H:MM")
uas_flight_times <- c("4/28/25 12:55", "5/6/25 10:35", "5/14/25 13:25", "5/15/25 12:55", "5/22/25 11:55", "5/28/25 11:20")

# Flight duration for vertical line thickness (in minutes)
flight_duration_minutes <- 30

# Color scheme (easily changeable)
precipitation_color <- "steelblue"
soil_15cm_color <- "#FF6B6B"
soil_30cm_color <- "#4ECDC4"
soil_45cm_color <- "#45B7D1"
soil_60cm_color <- "#96CEB4"
field_capacity_color <- "red"
available_water_color <- "orange"
uas_flight_color <- "gray30"

# ===================================

# Read and process data
# ===================================
# Import CSV file
data <- read.csv(csv_file_path, stringsAsFactors = FALSE)

# Convert Date column to POSIXct format
data$Date <- as.POSIXct(data$Date, format = "%m/%d/%y %H:%M")

# Convert UAS flight times to POSIXct
uas_flight_times_dt <- as.POSIXct(uas_flight_times, format = "%m/%d/%y %H:%M")

# Calculate end times for flight duration
uas_flight_end_times <- uas_flight_times_dt + minutes(flight_duration_minutes)

# Prepare data for plotting
# Melt soil water content data for line plots
soil_data <- data %>%
  select(Date, starts_with("Soil.water.content")) %>%
  melt(id.vars = "Date", variable.name = "Depth", value.name = "Soil_Water_Content")

# Clean up depth labels
soil_data$Depth <- gsub("Soil.water.content.", "", soil_data$Depth)
soil_data$Depth <- gsub("cm.", "cm", soil_data$Depth)

# Create scaling factor for dual y-axis
# This ensures proper scaling between precipitation and soil water content
max_precip <- max(data$Precipitation, na.rm = TRUE)
max_soil <- max(soil_data$Soil_Water_Content, na.rm = TRUE)
scale_factor <- max_precip / max_soil

# Create the main plot
# ===================================
p <- ggplot(data, aes(x = Date)) +
  
  # Add precipitation as bar chart
  geom_col(aes(y = Precipitation), 
           fill = precipitation_color, 
           alpha = 0.7, 
           width = 300) +  # Adjust width as needed
  
  # Add soil water content lines (scaled to precipitation axis)
  geom_line(data = soil_data, 
            aes(y = Soil_Water_Content * scale_factor, 
                color = Depth, 
                linetype = Depth), 
            size = 1.2) +
  
  # Add horizontal reference lines (scaled to precipitation axis)
  geom_hline(yintercept = field_capacity * scale_factor, 
             color = field_capacity_color, 
             linetype = "dashed", 
             size = 1) +
  geom_hline(yintercept = available_water_content * scale_factor, 
             color = available_water_color, 
             linetype = "dashed", 
             size = 1) +
  
  # Add vertical lines for UAS flight times
  geom_rect(data = data.frame(xmin = uas_flight_times_dt, 
                              xmax = uas_flight_end_times),
            aes(xmin = xmin, xmax = xmax, ymin = -Inf, ymax = Inf),
            fill = uas_flight_color, 
            alpha = 0.3, 
            inherit.aes = FALSE) +
  
  # Customize colors for soil water content lines
  scale_color_manual(values = c("X15cm" = soil_15cm_color,
                                "X30cm" = soil_30cm_color,
                                "X45cm" = soil_45cm_color,
                                "X60cm" = soil_60cm_color)) +
  
  scale_linetype_manual(values = c("X15cm" = "solid",
                                   "X30cm" = "solid",
                                   "X45cm" = "solid",
                                   "X60cm" = "solid")) +
  
  # Primary y-axis (Precipitation)
  scale_y_continuous(
    name = "Precipitation (mm)",
    sec.axis = sec_axis(~ . / scale_factor, 
                        name = "Soil Water Content (m³/m³)")
  ) +
  
  # X-axis formatting (no labels as requested)
  scale_x_datetime(labels = NULL) +
  xlab("Date") +
  
  # Theme and formatting
  theme_minimal() +
  theme(
    legend.position = "bottom",
    legend.box = "horizontal",
    panel.grid.minor = element_blank(),
    axis.text.x = element_blank(),
    axis.ticks.x = element_blank()
  ) +
  
  # Legend configuration
  guides(
    color = guide_legend(title = "Soil Water Content Depth", 
                         override.aes = list(size = 1.5)),
    linetype = guide_legend(title = "Soil Water Content Depth")
  )

# Add custom legend entries for reference lines
# ===================================
# Create a separate plot for the legend of reference lines
legend_data <- data.frame(
  x = rep(1, 4),
  y = c(1, 2, 3, 4),
  type = c("Precipitation", "Field Capacity", "Available Water Content", "UAS Flight Time")
)

# Display the plot
print(p)

# Add annotation for reference lines (optional)
# ===================================
cat("\nPlot Legend:\n")
cat("- Precipitation: Blue bars\n")
cat("- Soil Water Content (15cm): Red line\n")
cat("- Soil Water Content (30cm): Teal line\n")
cat("- Soil Water Content (45cm): Blue line\n")
cat("- Soil Water Content (60cm): Green line\n")
cat("- Field Capacity (0.33): Red dashed horizontal line\n")
cat("- Available Water Content (0.197): Orange dashed horizontal line\n")
cat("- UAS Flight Times: Gray vertical bands (10-minute duration)\n")

# Export plot (optional)
# ===================================
# Uncomment the following lines to save the plot
# ggsave("water_resources_plot.png", plot = p, width = 12, height = 8, dpi = 300)
# ggsave("water_resources_plot.pdf", plot = p, width = 12, height = 8)

# Summary statistics (optional)
# ===================================
cat("\nData Summary:\n")
cat("Date range:", as.character(range(data$Date, na.rm = TRUE)), "\n")
cat("Precipitation range:", range(data$Precipitation, na.rm = TRUE), "mm\n")
cat("Soil water content range:", range(soil_data$Soil_Water_Content, na.rm = TRUE), "m³/m³\n")
cat("Number of observations:", nrow(data), "\n")