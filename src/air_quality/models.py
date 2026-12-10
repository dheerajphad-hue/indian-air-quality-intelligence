"""Baseline-first forecasting and chronological evaluation."""
from __future__ import annotations
from dataclasses import asdict, dataclass
import math
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline

@dataclass
class ModelResult:
    name: str
    mae: float
    rmse: float
    n_test: int
    beats_persistence: bool
    predictions: list[float]
    def as_dict(self): return asdict(self)

def evaluate_models(x_train, y_train, x_test, y_test) -> list[ModelResult]:
    """Fit deterministic candidates and compare against last-observation persistence."""
    if len(x_train)<72 or len(x_test)<12: return []
    baseline=x_test["lag_1"].to_numpy(dtype=float)
    base_mae=float(mean_absolute_error(y_test,baseline))
    candidates={
      "Random Forest":RandomForestRegressor(n_estimators=250,max_depth=12,min_samples_leaf=2,random_state=42,n_jobs=-1),
      "Histogram Gradient Boosting":HistGradientBoostingRegressor(max_iter=150,learning_rate=0.06,l2_regularization=1.0,random_state=42),
    }
    results=[ModelResult("Persistence baseline",base_mae,float(math.sqrt(mean_squared_error(y_test,baseline))),len(y_test),False,baseline.tolist())]
    for name,estimator in candidates.items():
        model=make_pipeline(SimpleImputer(strategy="median"),estimator)
        model.fit(x_train,y_train); pred=model.predict(x_test)
        mae=float(mean_absolute_error(y_test,pred))
        results.append(ModelResult(name,mae,float(math.sqrt(mean_squared_error(y_test,pred))),len(y_test),mae<base_mae,pred.astype(float).tolist()))
    return results


def fit_candidate_model(name: str, x: pd.DataFrame, y: pd.Series):
    """Fit a named deterministic candidate on available history."""
    if name == "Random Forest":
        estimator = RandomForestRegressor(
            n_estimators=250, max_depth=12, min_samples_leaf=2,
            random_state=42, n_jobs=-1
        )
    elif name == "Histogram Gradient Boosting":
        estimator = HistGradientBoostingRegressor(
            max_iter=150, learning_rate=0.06, l2_regularization=1.0,
            random_state=42
        )
    else:
        raise ValueError(f"Unknown candidate model: {name}")
    model = make_pipeline(SimpleImputer(strategy="median"), estimator)
    model.fit(x, y)
    return model
