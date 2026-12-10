"""Baseline-first model evaluation; validation selects, test estimates generalization."""
from __future__ import annotations
from dataclasses import asdict, dataclass
import math
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline

@dataclass
class ModelResult:
    name: str
    validation_mae: float
    mae: float
    rmse: float
    mase: float | None
    n_test: int
    beats_persistence: bool
    predictions: list[float]
    residuals: list[float]
    validation_residuals: list[float]
    def as_dict(self): return asdict(self)

def _metrics(y_true, pred, scale: float) -> tuple[float,float,float|None]:
    mae=float(mean_absolute_error(y_true,pred))
    rmse=float(math.sqrt(mean_squared_error(y_true,pred)))
    mase=mae/scale if scale>0 else None
    return mae,rmse,mase

def _estimators():
    return {
        "Ridge regression": Ridge(alpha=1.0),
        "Random Forest": RandomForestRegressor(n_estimators=250,max_depth=12,min_samples_leaf=2,random_state=42,n_jobs=-1),
        "Histogram Gradient Boosting": HistGradientBoostingRegressor(max_iter=150,learning_rate=0.06,l2_regularization=1.0,random_state=42),
    }

def evaluate_models(x_train,y_train,x_validation,y_validation,x_test,y_test) -> list[ModelResult]:
    """Compare persistence, seasonal-naive, statistical and ML models.

    Candidate selection is based on validation MAE. The test set is held out for
    final reporting only; it is never used to select the model.
    """
    if len(x_train)<72 or len(x_validation)<12 or len(x_test)<12:
        return []
    scale=float(pd.Series(y_train).diff().abs().mean())
    baseline_val=x_validation["lag_1"].to_numpy(dtype=float)
    baseline_test=x_test["lag_1"].to_numpy(dtype=float)
    val_mae=float(mean_absolute_error(y_validation,baseline_val))
    test_mae,test_rmse,test_mase=_metrics(y_test,baseline_test,scale)
    results=[ModelResult("Persistence baseline",val_mae,test_mae,test_rmse,test_mase,len(y_test),False,
                         baseline_test.tolist(),(np.asarray(y_test)-baseline_test).tolist(),
                         (np.asarray(y_validation)-baseline_val).tolist())]
    if "lag_24" in x_train and "lag_24" in x_validation and "lag_24" in x_test:
        seasonal_val=x_validation["lag_24"].to_numpy(dtype=float)
        seasonal_test=x_test["lag_24"].to_numpy(dtype=float)
        vmae=float(mean_absolute_error(y_validation,seasonal_val))
        mae,rmse,mase=_metrics(y_test,seasonal_test,scale)
        results.append(ModelResult("Seasonal-naive (24 h)",vmae,mae,rmse,mase,len(y_test),vmae<val_mae,
                                   seasonal_test.tolist(),(np.asarray(y_test)-seasonal_test).tolist(),
                                   (np.asarray(y_validation)-seasonal_val).tolist()))
    for name,estimator in _estimators().items():
        model=make_pipeline(SimpleImputer(strategy="median"),estimator)
        model.fit(x_train,y_train)
        val_pred=model.predict(x_validation)
        validation_residuals=(np.asarray(y_validation)-val_pred).astype(float)
        validation_mae=float(mean_absolute_error(y_validation,val_pred))
        final_model=make_pipeline(SimpleImputer(strategy="median"),estimator)
        final_model.fit(pd.concat([x_train,x_validation]),pd.concat([y_train,y_validation]))
        pred=final_model.predict(x_test)
        mae,rmse,mase=_metrics(y_test,pred,scale)
        results.append(ModelResult(name,validation_mae,mae,rmse,mase,len(y_test),
            validation_mae<val_mae,pred.astype(float).tolist(),
            (np.asarray(y_test)-pred).astype(float).tolist(),
            validation_residuals.tolist()))
    return results

def fit_candidate_model(name:str,x:pd.DataFrame,y:pd.Series):
    """Fit a deterministic named candidate."""
    estimator=_estimators().get(name)
    if estimator is None: raise ValueError(f"Unknown candidate model: {name}")
    model=make_pipeline(SimpleImputer(strategy="median"),estimator)
    model.fit(x,y)
    return model
