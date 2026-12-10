# Acceptance checklist — 10 December 2026

This checklist distinguishes code/CI verification from live-data and real-world research verification. A passing CI run does not imply that an external provider has been queried or that a model is scientifically useful on real observations.

## Implemented in the repository

- [x] Streamlit application with Overview, Explore Data, Forecast, Model Performance, Explainability, Data Sources & Methodology, and About / Limitations.
- [x] CSV and OpenAQ observation-provider adapters behind a shared protocol.
- [x] Unchanged uploaded CSV retention, normalized processed data, provenance sidecars and checksums.
- [x] Source registry with access-check date, URLs, access method, licence/terms, attribution, fields, units, geographic coverage, cadence and limitations.
- [x] Timezone validation, duplicate handling, non-finite/negative value checks, coordinate checks, compatible mass-unit standardization and original-unit retention.
- [x] OpenAQ station metadata, sensor hourly observations, upstream flags, station licence metadata, bounded pagination, retries and caching.
- [x] Open-Meteo historical forecast and current forecast adapters, weather covariates, attribution, retrieval timestamps, retries and caching.
- [x] CPCB breakpoint sub-index interpolation, rolling pollutant windows, minimum coverage and composite AQI eligibility checks.
- [x] Temporal coverage, missingness, distributions, seasonality, weekday/weekend, station comparisons, pollutant correlation and geographic views.
- [x] Leakage-aware one-hour features and tests that mutate future values to verify earlier predictors do not change.
- [x] Chronological train/validation/test split; persistence, seasonal-naive, Ridge, Random Forest and Histogram Gradient Boosting comparison.
- [x] Validation-based model selection; held-out MAE, RMSE and MASE; residual analysis and temporal error slices.
- [x] One-hour inference gated on data sufficiency, complete recent hourly history and freshness; empirical residual band is explicitly not calibrated.
- [x] Permutation importance and local feature-ablation sensitivity with non-causal caveats.
- [x] JSON report export, filtered CSV export, reproducible CLI experiment and model metadata/artifact persistence.
- [x] Structured JSON logging, environment-based secrets, offline tests, mocked provider tests, Streamlit startup smoke test and GitHub Actions CI.
- [x] README, data dictionary, methodology, source register, architecture, troubleshooting and responsible-use documentation.

## Verified by automated tests / CI

GitHub Actions installs the project, runs Ruff lint checks and executes the offline pytest suite. The suite includes:
- CSV provider parsing, raw/processed persistence and checksums.
- Timezone and unit handling.
- AQI breakpoint, coverage and composite eligibility checks.
- Mocked OpenAQ and Open-Meteo responses.
- Feature leakage and chronological split checks.
- Baseline/model evaluation and a complete CLI experiment on a deterministic synthetic test fixture.
- Forecast gating, report export, temporal error slices and Streamlit empty-state startup.

The synthetic fixture is only a software test. Its values and metrics are not real Indian monitoring observations and are not used in the dashboard.

## Not verified yet — requires external access or a real dataset

- [ ] Live OpenAQ API fetch from a real Indian station. The connector requires an OPENAQ_API_KEY that was not provided to this build session.
- [ ] Live Open-Meteo HTTP retrieval through the running application. Unit tests use mocked provider responses.
- [ ] A real, licensed Indian station dataset with documented source, coverage, units and attribution.
- [ ] A real-data training/evaluation report with measured station-specific metrics and failure analysis.
- [ ] Screenshots or charts generated from a real included dataset. None are fabricated or generated from synthetic values.
- [ ] Deployment and production monitoring.

## Commands

~~~bash
python -m pip install -e ".[dev]"
streamlit run app.py
ruff check .
pytest
~~~

After configuring OPENAQ_API_KEY in the app's environment, verify a real station and weather connection:

~~~bash
python scripts/verify_live_sources.py --location-id "$OPENAQ_LOCATION_ID" --latitude "$OPENAQ_LATITUDE" --longitude "$OPENAQ_LONGITUDE" --start-date 2025-01-01 --end-date 2025-01-07
~~~

Set the three OPENAQ_LOCATION_ID / OPENAQ_LATITUDE / OPENAQ_LONGITUDE variables from the selected station's OpenAQ metadata before running. The script writes a connectivity report to artifacts/live_source_smoke_test.json and does not publish model-performance claims.

Run a real experiment only after obtaining a licensed CSV or fetching a station with valid access:

~~~bash
python scripts/run_experiment.py --input path/to/licensed_observations.csv --station "Exact station name" --pollutant PM2.5 --timezone Asia/Kolkata --output-dir artifacts/my-run
~~~

Do not mark the unchecked real-data items complete until those steps have actually been performed.
