# Indian Air Quality Intelligence

**Data engineering · Indian AQI · Time-series forecasting · Explainable ML · Interactive research dashboard**

A Streamlit research application for inspecting Indian air-quality observations, deriving CPCB-methodology-inspired AQI values when the required pollutant coverage is present, joining archived/current weather forecasts, comparing baselines and ML models, and exporting reproducible reports.

> **Responsible use:** Educational/research decision-support only. Not an official public-health alert system, regulatory instrument or medical advice.

## Features

- **Data ingestion:** user CSV upload and OpenAQ API v3 station/hourly sensor observations.
- **Provenance:** source/provider, station owner, licence, attribution, retrieval timestamp, sensor IDs, raw/processed file locations and SHA-256 checksums.
- **Quality controls:** timezone validation, numeric/unit validation, mass-unit standardization with original values retained, duplicates, gaps, upstream flags, coordinates and outlier candidates. No automatic outlier deletion or gap interpolation.
- **Indian AQI:** pollutant sub-index and composite eligibility checks based on rolling concentration windows, minimum coverage and minimum three pollutants including PM2.5 or PM10.
- **Weather:** Open-Meteo archived forecast covariates for historical backtests and current forecast covariates for one-hour inference.
- **Analysis:** city/locality, station, pollutant and date filters; time-series trends, distributions, seasonality, weekday/weekend comparison, station comparisons, pollutant correlations, geographic coverage and missingness.
- **Forecasting:** persistence, seasonal-naive, Ridge, Random Forest and Histogram Gradient Boosting. Validation selects the model; the test set is held out for final metrics. A live next-hour forecast is withheld when observations are more than six hours old.
- **Explainability:** permutation importance, local feature-ablation sensitivity, residual plots and temporal error slices.
- **Exports:** filtered CSV and provenance-aware JSON report including weather retrieval metadata; CLI experiment JSON and model artifact.

## Quick start

Python 3.11+.

~~~bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
streamlit run app.py
~~~

The app opens in your browser. Select CSV upload or OpenAQ live data in the sidebar. Compatible
mass units are standardized (most pollutants to µg/m³; CO to mg/m³); the original_value and
original_unit columns retain the input values for traceability.

## CSV schema

Required columns: timestamp, station, pollutant, value.

Optional columns: unit, city, latitude, longitude, source. CO requires an explicit unit.
Supported AQI units are µg/m³ for particulate matter and most pollutants, and mg/m³ or
µg/m³ for CO. Gas ppm/ppb conversions are not guessed. See docs/DATA_DICTIONARY.md.

## OpenAQ setup

1. Create an OpenAQ account and obtain an API key from https://explore.openaq.org/register.
2. Set the key as an environment variable; never commit it.

macOS/Linux:
~~~bash
export OPENAQ_API_KEY="your-key"
streamlit run app.py
~~~

Windows PowerShell:
~~~powershell
$env:OPENAQ_API_KEY="your-key"
streamlit run app.py
~~~

In the sidebar choose **OpenAQ live data**, search an Indian city/station, select a location,
choose a date range and fetch hourly observations. If a station is not in the bounded search
results, enter its OpenAQ location ID directly. OpenAQ coverage is not exhaustive. The API
enforces rate limits; the adapter uses bounded pagination, retry/backoff and short-lived
query-keyed caching.

## Meteorological covariates

On Forecast, Model Performance or Explainability, enable **Use meteorological forecast
covariates** when station coordinates are present. The app retrieves archived forecast
weather for the pollutant dataset's time range and current forecast weather for inference.
The archived data are forecast-model outputs, not reanalysis observations; current weather
values are forecast estimates, not station measurements. Open-Meteo attribution is shown
in the data-source details. Free API use is for non-commercial purposes and requires
CC BY 4.0 attribution. Review provider terms before public/commercial deployment.

## Verify live provider access

After setting OPENAQ_API_KEY, use the optional smoke test with a verified OpenAQ location ID
and its coordinates:

~~~bash
python scripts/verify_live_sources.py --location-id "$OPENAQ_LOCATION_ID" --latitude "$OPENAQ_LATITUDE" --longitude "$OPENAQ_LONGITUDE" --start-date 2025-01-01 --end-date 2025-01-07
~~~

Set OPENAQ_LOCATION_ID, OPENAQ_LATITUDE and OPENAQ_LONGITUDE to the verified values
for the selected station before running. The script writes artifacts/live_source_smoke_test.json. It verifies
connectivity and provenance, not model performance.

For a manual GitHub Actions check, add OPENAQ_API_KEY as a repository Actions secret
(Settings → Secrets and variables → Actions), then open Actions → quality → Run workflow.
Supply the verified location ID, coordinates and date range. The optional live-source job
runs only on manual dispatch and uploads its report as an artifact. Never place the key in
source code, workflow inputs, or a chat message.

## Reproducible experiment CLI

Use a licensed CSV and the exact station/pollutant labels from that file:

~~~bash
python scripts/run_experiment.py --input path/to/observations.csv --station "Station name" --pollutant PM2.5 --timezone Asia/Kolkata --output-dir artifacts/my-run
~~~

The command writes artifacts/my-run/experiment.json and, when a fitted estimator is
selected, artifacts/my-run/model.joblib. Model selection uses validation MAE. The final
test metrics are reported from a chronological held-out test partition. The model artifact
is subsequently fitted on all available history for future inference. Artifacts are ignored
by Git and should be stored securely with the dataset licence in mind.

## Tests and lint

~~~bash
pytest
ruff check .
~~~

Tests use deterministic local fixtures and mocked API responses; they do not require live
network access or real user credentials. The Streamlit empty-state startup is smoke-tested.
GitHub Actions runs install, lint and tests on pushes and pull requests.

## Methodology

See:
- docs/METHODOLOGY.md — cleaning, AQI, feature engineering, model selection, uncertainty and limitations.
- docs/DATA_SOURCES.md — provider endpoints, terms, attribution and limitations.
- docs/DATA_DICTIONARY.md — CSV and model feature schema.
- docs/EXPERIMENT_REPORT.md — reproducible evaluation protocol.
- docs/ARCHITECTURE.md — provider, modelling and reporting data flow.
- docs/TROUBLESHOOTING.md — common setup, API, unit and forecast-gating issues.
- data/sample/README.md — sample-data policy.
- docs/ACCEPTANCE_CHECKLIST.md — verified versus externally blocked acceptance criteria.

## Runtime storage

Unchanged user CSV uploads are copied to data/raw/. Normalized observations and provenance
sidecars are written to data/processed/. CLI experiment reports and fitted estimators are
written to artifacts/. These folders are ignored by Git and are not uploaded automatically.

## Known limitations

- No direct live CPCB measurement feed is claimed. CPCB is used as the authoritative AQI methodology reference.
- OpenAQ does not cover every Indian station; upstream licences and sensor quality vary.
- The AQI shown is an application-derived value and may differ from CPCB's official bulletin due to upstream validation and operational processing.
- CO/O3 8-hour windows require at least six valid bins in the 8-hour window and 16 valid bins in the trailing 24-hour coverage window; the app documents this operational rule.
- Only a one-hour pollutant forecast is implemented. Longer horizons are withheld.
- The empirical validation residual band is not a calibrated prediction interval.
- Weather variables are model-grid forecasts and can differ from local station conditions.
- Feature importance and local ablation sensitivity are not causal explanations.
- Real-data screenshots/charts are not bundled because no licensed Indian observation dataset was supplied for this build. The synthetic test fixture is used only by automated tests and is never shown as a city observation.

## References

- CPCB AQI methodology: https://www.airquality.cpcb.gov.in/ccr_docs/How_AQI_Calculated.pdf
- OpenAQ API: https://docs.openaq.org/
- Open-Meteo Historical Forecast: https://open-meteo.com/en/docs/historical-forecast-api
- Open-Meteo licence: https://creativecommons.org/licenses/by/4.0/
