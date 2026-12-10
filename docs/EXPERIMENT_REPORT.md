# Reproducible experiment report

**Status: Not yet measured.** No dataset was supplied at build time. No model metrics,
dataset counts, coverage values or performance claims are reported here.

## Evaluation protocol
1. Supply a licensed CSV using the documented schema.
2. Select one station and pollutant.
3. Resample to hourly means without filling gaps.
4. Create lagged features using only prior observations.
5. Preserve chronological order in 70% train / 15% validation / 15% test partitions.
6. Compare persistence with Random Forest and Histogram Gradient Boosting.
7. Report MAE and RMSE on the held-out test partition. Record station, pollutant, units,
   date range, source, row counts, software version and run timestamp.

Populate this report only after executing the experiment. Record failed models and cases
where ML does not beat persistence. Do not select models on the held-out test set.
