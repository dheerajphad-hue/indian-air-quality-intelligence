# Methodology and scientific safeguards

## 1. Data inputs and provenance

The first-class input is a long-form CSV with timestamp, station, pollutant and value. Optional fields include unit, city, coordinates and source. The original CSV is copied unchanged to data/raw when the app runs in a writable local environment; its SHA-256 checksum, filename and saved path are included in report metadata. No uploaded file is committed to Git.

OpenAQ API v3 provides station metadata, sensors and hourly aggregated observations. The connector uses the location and sensor resources and requests the hourly mean endpoint. The API requires an API key in the X-API-Key header. Location-level upstream licences, provider and owner metadata are retained. OpenAQ coverage is not the complete Indian monitoring network. CSV and OpenAQ providers implement a shared observation-provider protocol. The connector limits station search pages and sensors, caches bounded queries, retries transient failures with backoff, and retains retrieval timestamps. Raw OpenAQ payloads are not persisted because upstream station licences differ; normalized observations and a provenance sidecar are stored separately.

Open-Meteo provides archived forecast weather for historical backtesting and current forecast weather for future inference. Archived forecast covariates are preferred to reanalysis for forecast backtests because they represent forecast-model output rather than a hindsight reanalysis product. Temperature, relative humidity, dew point, precipitation, surface pressure, wind speed and direction are included when the archive is available and coordinates exist. Weather grid values are not ground station observations. The Open-Meteo data licence is CC BY 4.0 and visible attribution is included. Weather request coordinates, date range, provider, attribution and retrieval timestamps are retained in the JSON analysis report.

CPCB is the authoritative reference for the Indian National AQI methodology. This project does not claim a direct live CPCB pollutant measurement integration.

## 2. Cleaning and validation

- Naive timestamps are localized to the selected timezone; aware timestamps are converted. Mixed naive and aware timestamps in one CSV are rejected.
- Duplicate station/pollutant/timestamp keys retain the last row after sorting.
- Negative, non-finite and non-numeric concentrations are rejected.
- Latitude and longitude are range-checked.
- Missing hourly bins remain missing. No interpolation is performed.
- Extreme IQR candidates are reported for review but are not automatically removed.
- OpenAQ-flagged observations remain visible in the original data and are excluded from default analysis.
- Compatible mass concentration units are standardized: most pollutants to µg/m³ and CO to mg/m³. Original values and units are retained in original_value and original_unit. Gas ppm/ppb conversions are not guessed. AQI concentrations are rounded to the precision used by the corresponding pollutant breakpoint table before interpolation.
- Uploaded CSV bytes are copied unchanged to data/raw; normalized data and JSON provenance sidecars are stored separately in data/processed.
- The source registry records provider, URL, access verification date, access method, licence/terms, fields, units, geographic coverage, cadence, attribution and limitations.

## 3. Indian AQI derivation

The CPCB National AQI uses pollutant-specific concentration breakpoints and linear sub-index interpolation. Most pollutants use 24-hour concentrations; CO and O3 use 8-hour averages. The overall index is the maximum valid pollutant sub-index, but only when at least three pollutant sub-indices are available and at least one is PM2.5 or PM10. CPCB's public AQI calculation guidance specifies a minimum of 16 hours of data for a sub-index.

The application uses rolling hourly windows. For 24-hour pollutants it requires at least 16 valid hourly observations in the preceding 24-hour window. For CO/O3 it uses an 8-hour rolling mean with at least 6 valid hourly bins in that 8-hour window, while also requiring at least 16 valid observations in the trailing 24-hour window. The six-of-eight rule is an explicit operational data-coverage rule for the shorter averaging window. Values outside the published top concentration band are capped at AQI 500. CO must be provided in mg/m³ or µg/m³; ppm/ppb values are not converted.

The resulting AQI is labelled as derived by this application, not as the official CPCB bulletin value. CPCB's own instrument validation, station flags, processing, and operational data corrections cannot be reproduced completely from an arbitrary uploaded dataset.

## 4. Exploratory analysis

The dashboard provides:
- Time coverage and data freshness.
- Missingness and hourly gap counts.
- Value distributions and time-series trends.
- Monthly and weekday/weekend patterns.
- Station comparisons for the selected pollutant.
- Geographic coverage when valid coordinates are supplied.
- Pollutant-wise AQI sub-indices and composite eligibility where supported.

Charts are labelled with pollutant, unit, timestamp and station context. The dashboard includes a city/locality filter, station comparison in a consistent unit, pollutant correlation for aligned timestamps, and geographic coverage. No missing data are silently filled.

## 5. Forecast target and features

The target is the next hourly mean concentration for one selected station and pollutant. This release implements a one-hour horizon only. Pollutant-derived predictors at time t use observations strictly before t: lags 1, 2, 3 and 24 and the preceding six-hour mean. Calendar features refer to the target timestamp.

When meteorology is enabled, training rows are joined to archived forecast weather values for the target timestamp. Future inference uses the live forecast API for the next-hour timestamp. If either archive or future forecast covariates are unavailable, the application falls back to a pollutant-only feature set rather than mixing feature schemas.

## 6. Evaluation and model selection

The split is chronological: 70% train, 15% validation and 15% test. Rows are never randomly shuffled. Candidate models:
- Persistence: previous hourly value.
- Seasonal-naive: value 24 hours earlier.
- Ridge regression: simple statistical/linear baseline.
- Random Forest.
- Histogram Gradient Boosting.

Model selection is based on validation MAE. The test set is held out for final MAE, RMSE and MASE reporting. MASE is scaled by the mean absolute first difference in the training target. The selected model is not chosen by looking at test scores. Fixed random seeds are used for ML estimators.

A one-hour estimate is withheld when data volume or recent contiguous history is insufficient. If ML does not beat persistence on validation, the model selector can choose a baseline. Validation residuals are summarized into an empirical 90th-percentile absolute-error band when enough residuals exist. This is not presented as a calibrated prediction interval and does not guarantee coverage.

## 7. Explainability and failure analysis

Permutation importance measures the increase in held-out MAE when a feature is shuffled. A local feature-ablation view replaces one feature at a time with its training median and reports the prediction change. These are model-reliance/sensitivity diagnostics, not causal explanations or SHAP values. Residual scatter, residual distributions and error slices by hour, month and weekday are provided.

## 8. Reproducibility

Run the CLI experiment command in the README on a licensed CSV. The runner writes:
- experiment.json: dataset checksum, date range, source, split design, model metrics, error slices and metadata.
- model.joblib: selected fitted estimator when the selected method is a fitted model; baseline rules need no binary model.

The saved model is fitted on all rows after held-out evaluation has been completed. The test metrics remain from the untouched chronological test slice. The integration test executes this full workflow on a deterministic synthetic fixture solely to verify the software path; those synthetic metrics are not a research result. Never describe an experiment as measured on real air-quality data until this command has been run on a named, licensed dataset.

## 9. Responsible use and limitations

The app uses structured JSON logs and query-keyed caches for external provider calls. This is an educational/research decision-support tool, not an official public-health alert system, regulatory instrument or medical advice. OpenAQ coverage is incomplete and upstream quality varies. Weather covariates are gridded model outputs. Forecast skill may not transfer across cities, stations, seasons, instruments or pollution regimes. The one-hour horizon is the only supported horizon in this release.
