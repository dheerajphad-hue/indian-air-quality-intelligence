# Indian Air Quality Intelligence

**Air-quality data engineering · Time-series analysis · Machine learning · Research dashboard**

A transparent Streamlit application for exploring Indian air-quality observations supplied as CSV, assessing data quality, comparing leakage-aware hourly forecasting candidates, and exporting a provenance-aware report.

> **Responsible use:** Educational/research decision-support only. This is not an official public-health alert system, regulatory instrument, or medical advice.

## Implemented capabilities
- CSV ingestion with schema validation, timezone handling, duplicate removal, non-negative checks and a 25 MB UI upload cap.
- Station/pollutant selection, coverage diagnostics, hourly resampling without gap interpolation, trend and distribution exploration, and CSV export.
- Indian AQI pollutant sub-index helper. Composite AQI is deliberately not asserted for arbitrary hourly uploads.
- Lagged and shifted rolling features; ordered train/validation/test splits; persistence baseline and deterministic Random Forest / Histogram Gradient Boosting comparison.
- JSON report export, methodology/data-source documentation, offline tests and GitHub Actions CI.

## Quick start
Python 3.11+ is recommended.

~~~bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
streamlit run app.py
~~~

Upload a CSV with required columns: timestamp, station, pollutant, value.

Optional columns: unit, city, latitude, longitude, source. Example pollutant labels:
PM2.5, PM10, NO2, SO2, CO, O3, NH3, Pb. Use consistent units per pollutant.
Supported mass units: µg/m³ and mg/m³. Convert gas ppm/ppb only with documented
temperature/pressure assumptions before upload.

## Tests and lint
~~~bash
pytest
ruff check .
~~~
Tests are designed to run offline. GitHub Actions runs the same checks on pushes and PRs.

## Data access and provenance
CSV upload works without an API key. The optional OpenAQ v3 adapter reads location
metadata only and requires OPENAQ_API_KEY; it is not a live measurement ingestion path.
See docs/DATA_SOURCES.md and docs/METHODOLOGY.md. Do not scrape provider sites or
redistribute data without checking terms and attribution.

## Forecast interpretation
The evaluation is one-step-ahead hourly prediction for a selected station and pollutant.
All pollutant-derived features are shifted to use past observations only. The dashboard provides a gated one-hour-ahead estimate only when recent hourly history is complete
and the selected ML candidate beats the persistence baseline; otherwise it falls back to persistence.
No multi-step horizon, meteorological forecast covariates, or calibrated uncertainty interval is included. Metrics are not portable across
stations or datasets. Feature importance is not causal proof.

## Research reporting
docs/EXPERIMENT_REPORT.md intentionally contains no fabricated metrics. Populate it only
after a reproducible run on a licensed dataset. Record source, retrieval date, coverage,
units, split, baseline comparison, failure cases and timestamp.

## Known limitations
- No live pollutant measurements are fetched; user-provided CSV is the data path.
- OpenAQ connector is metadata-only in this release.
- No meteorological covariates, calibrated prediction intervals, or multi-step forecast.
- AQI sub-index helper is not a substitute for validating averaging periods, units,
  pollutant availability, or the latest CPCB methodology.
- No city examples are bundled because no verified observation dataset was supplied.

## Project structure
~~~text
app.py
src/air_quality/{schema,cleaning,aqi,features,models,reporting}.py
src/air_quality/connectors/openaq.py
docs/{METHODOLOGY,DATA_SOURCES,EXPERIMENT_REPORT}.md
tests/test_core.py
.github/workflows/ci.yml
~~~

## References
- Central Pollution Control Board: https://cpcb.nic.in/
- OpenAQ API documentation: https://docs.openaq.org/
