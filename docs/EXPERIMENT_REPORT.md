# Reproducible experiment report

**Status: Not measured on a real external dataset in this repository handoff.**

No air-quality dataset was supplied for a real-world experiment. Therefore this document intentionally contains no city metrics, station coverage claims, forecast accuracy claims or model-performance figures.

## Reproduce an experiment

Install the project and run:

~~~bash
python scripts/run_experiment.py --input path/to/licensed_observations.csv --station "Exact station name" --pollutant PM2.5 --timezone Asia/Kolkata --output-dir artifacts/my-run
~~~

The runner validates and normalizes the input, creates one-station/one-pollutant hourly features, uses chronological train/validation/test partitions, selects a model by validation MAE, reports held-out MAE/RMSE/MASE, computes temporal error slices and stores model metadata.

## Generated artifacts

- artifacts/my-run/experiment.json — dataset checksum, source, date range, quality summary, split, feature schema, metrics, error slices and limitations.
- artifacts/my-run/model.joblib — fitted selected estimator when a fitted model is selected. Persistence/seasonal-naive rules do not require a binary estimator.

## Reporting checklist

Before adding results to this document, record:
1. Dataset name, source URL/provider, access date, licence and attribution.
2. SHA-256 checksum, row count, station, pollutant, units and date coverage.
3. Missingness, duplicates, flagged rows and hourly coverage.
4. Train/validation/test date boundaries and feature schema.
5. Validation model selection and held-out test MAE/RMSE/MASE.
6. Comparison against persistence and seasonal-naive baselines.
7. Residual slices, failure cases and model limitations.
8. Software version, command, run timestamp and artifact path.

The CI integration test creates a deterministic 240-hour synthetic series, writes it to a temporary CSV, runs the complete CLI experiment, and asserts that evaluation metrics and a model/report artifact (or a baseline-only report) are produced. This is a software-pipeline smoke test only: no synthetic metric is published as air-quality evidence. A real external dataset and credentials are not currently supplied, so no real-world performance report or chart is included.
