# Methodology and scientific safeguards

## Input contract and provenance
The first-class ingestion route is a user-provided CSV with timestamp, station, pollutant,
and value. Optional metadata: unit, city, latitude, longitude, and source. The file is not
silently represented as an official feed. Record provider, access date, licence, query,
station identifiers, units and checksum in the study log.

## Cleaning
Naive timestamps are localized to the selected timezone; aware timestamps are converted.
Ambiguous/nonexistent local times are rejected. Negative and non-numeric values are rejected.
Duplicate station/pollutant/timestamp keys retain the last input row. Missing hours remain
missing; no interpolation is performed. Supported unit conversion is µg/m³ and mg/m³.
Gas ppm/ppb conversion requires molecular weight, temperature, pressure and a documented
convention, so it is not guessed.

## AQI
The aqi.py module implements pollutant sub-index breakpoint interpolation. CPCB National
AQI methodology uses pollutant-specific averaging periods (generally 24-hour averages;
CO and O3 use 8-hour averages) and an overall AQI based on the maximum valid sub-index,
subject to pollutant availability. Do not apply the helper to arbitrary instantaneous
observations and label it official AQI. Verify breakpoint tables and averaging rules
against current CPCB technical guidance before formal publication.

## Forecasting
Hourly resampling is performed for one station and pollutant. Features at target time t
use values strictly before t: lags 1, 2, 3, 24 and preceding six-hour mean. Missing
feature history is dropped; gaps are not filled. Split is chronological: 70% train,
15% validation, 15% test. Persistence is the baseline. Random Forest and Histogram
Gradient Boosting candidates use fixed seeds. Scores apply only to this uploaded dataset.

## Limits
No causal claims follow from feature importance. Forecast skill may not transfer across
stations, seasons, cities, instruments or pollutant regimes. No meteorological forecast
covariate feed, calibrated prediction interval or multi-step inference path is included.
The UI exposes only a one-hour-ahead estimate after a chronological holdout comparison and
requires complete recent hourly history; it falls back to persistence when ML does not improve it. Measurements are not medical advice.
