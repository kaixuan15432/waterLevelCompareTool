# NOAA Water Level Comparison Tool

Compare model predictions with NOAA observed water level data.

## Usage

```bash
python3 compare.py <compare_file> [start_date]
```

### Arguments

- `compare_file` - Input comparison file (e.g., `staout_1`)
- `start_date` - Start date in YYYYMMDD format (optional, defaults to 7 days before today)

### Examples

```bash
# Use default date (7 days before today)
python3 compare.py staout_1

# Specify start date
python3 compare.py staout_1 20260404
```

## Irma Stations Comparison (compare_irma.py)

### Usage

```bash
python3 compare_irma.py <compare_file> [start_date]
```

### Examples

```bash
# Use default date (7 days before today)
python3 compare_irma.py staout_1

# Specify start date (Irma hurricane 2017)
python3 compare_irma.py staout_1 20170910
```

### Input Files

- **Irma_elev.bp** - Station configuration file containing 9 SFWMD API station IDs
  - Lines 3-11: station data (last column = API ID)
- **compare_file** - Model output file:
  - Column 1: timestamp
  - Columns 2-13: original 12 stations
  - Columns 14-22: new 9 Irma stations

### API Data (SFWMD)

- API Base: `https://insightsdata.api.sfwmd.gov/v1/insights-data/cont/data`
- Parameters: `timeseriesIds`, `reportType=timeseries`, `format=plot`, `period=1week`
- Units: converted from feet to meters (* 0.3048)

### Output

- Generated plots saved in `comparison_plots_irma/` directory

### Plot Legend

- **Blue**: Model data
- **Red**: Observed data (from SFWMD API)

## Input Files

- **Florida_1mv1.bp** - Station configuration file containing 12 NOAA station IDs
- **compare_file** - Model output file with timestamp in first column and 12 station values in columns 2-13

### Timestamp Format

- Timestamp is in seconds from midnight
- Column 1 (timestamp 0) = 01:00, column 2 (timestamp 3600) = 02:00, etc.

## Output

- Generated plots saved in `comparison_plots/` directory
- Each station generates one JPG image

## Plot Legend (compare.py)

- **Blue**: Model data
- **Green**: Predictions (theoretical tide)
- **Red**: Preliminary/Observed data

## Plot Legend (compare_irma.py)

- **Blue**: Model data
- **Red**: Observed data (from SFWMD API)

## MAE Calculation

Mean Absolute Error between Model and Preliminary data is calculated and displayed in the plot title.

## Requirements

- Python 3.x
- matplotlib
- numpy

No additional packages required - uses standard library `urllib` for API calls.

## API Data Source

### NOAA CO-OPS (compare.py)

Data fetched from NOAA CO-OPS API:
- Product: water_level (preliminary), predictions
- Datum: NAVD
- Units: metric
- Interval: 6 minutes (converted to hourly averages)
- Timezone: GMT

### SFWMD Insights (compare_irma.py)

Data fetched from SFWMD Insights API:
- Units: feet (converted to meters)
- Period: 1 week