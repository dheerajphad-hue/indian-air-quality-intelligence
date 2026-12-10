"""One-hour forecast gated by chronological holdout skill and recent data quality."""
from __future__ import annotations
import pandas as pd
from .features import make_features, make_next_hour_features, chronological_split
from .models import evaluate_models, fit_candidate_model

def forecast_next_hour(series: pd.Series) -> dict | None:
    """Forecast one hour ahead only when history is sufficient and recent bins are complete."""
    x, y = make_features(series)
    if len(x) < 100:
        return None
    try:
        x_train, y_train, x_val, y_val, x_test, y_test = chronological_split(x, y)
        results = evaluate_models(
            pd.concat([x_train, x_val]), pd.concat([y_train, y_val]), x_test, y_test
        )
        next_x = make_next_hour_features(series)
    except ValueError:
        return None
    if not results:
        return None
    baseline = results[0]
    best_ml = min(results[1:], key=lambda result: result.mae)
    if best_ml.mae < baseline.mae:
        model = fit_candidate_model(best_ml.name, x, y)
        prediction = float(model.predict(next_x)[0])
        model_name = best_ml.name
        test_mae = best_ml.mae
    else:
        prediction = float(next_x["lag_1"].iloc[0])
        model_name = "Persistence baseline"
        test_mae = baseline.mae
    return {
        "timestamp": next_x.index[0], "value": max(0.0, prediction),
        "model": model_name, "test_mae": float(test_mae),
        "test_rows": int(baseline.n_test), "baseline_mae": float(baseline.mae),
        "ml_improved": bool(best_ml.mae < baseline.mae),
        "uncertainty": "Not estimated in this release",
    }
