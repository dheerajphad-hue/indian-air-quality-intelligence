"""One-hour forecast gated by validation skill and complete recent observations."""
from __future__ import annotations
import numpy as np
import pandas as pd
from . import __version__
from .features import make_features,make_next_hour_features,chronological_split
from .models import evaluate_models,fit_candidate_model

def forecast_next_hour(series:pd.Series,weather_history:pd.DataFrame|None=None,
                       weather_forecast:pd.DataFrame|None=None)->dict|None:
    """Forecast one hour ahead; validation chooses model and residuals form an empirical band."""
    x,y=make_features(series,weather_history)
    if len(x)<100: return None
    try:
        xt,yt,xv,yv,xs,ys=chronological_split(x,y)
        results=evaluate_models(xt,yt,xv,yv,xs,ys)
        next_x=make_next_hour_features(series,weather_forecast if weather_forecast is not None else weather_history)
    except ValueError:
        return None
    if not results: return None
    selected=min(results,key=lambda r:r.validation_mae)
    # Refit the validation-selected ML model on all available rows; baselines are direct rules.
    if selected.name=="Persistence baseline":
        prediction=float(next_x["lag_1"].iloc[0])
    elif selected.name=="Seasonal-naive (24 h)":
        prediction=float(next_x["lag_24"].iloc[0])
    else:
        model=fit_candidate_model(selected.name,x,y)
        prediction=float(model.predict(next_x)[0])
    residuals=np.abs(np.asarray(selected.validation_residuals,dtype=float))
    residuals=residuals[np.isfinite(residuals)]
    radius=float(np.quantile(residuals,0.90)) if len(residuals)>=10 else None
    return {
        "timestamp":next_x.index[0],"value":max(0.0,prediction),"model":selected.name,
        "validation_mae":float(selected.validation_mae),"test_mae":float(selected.mae),
        "test_rmse":float(selected.rmse),"test_mase":selected.mase,"test_rows":selected.n_test,
        "beats_persistence":bool(selected.validation_mae<results[0].validation_mae),
        "lower":max(0.0,prediction-radius) if radius is not None else None,
        "upper":prediction+radius if radius is not None else None,
        "uncertainty":"Empirical 90% validation residual band; not a calibrated prediction interval" if radius is not None else "Insufficient validation residuals to estimate a band",
        "training_start":x.index.min(),
        "training_end":x.index.max(),
        "training_rows":int(len(x)),
        "feature_columns":x.columns.tolist(),
        "weather_covariates_used":any(column in x.columns for column in [
            "temperature_2m","relative_humidity_2m","dew_point_2m","precipitation",
            "surface_pressure","wind_speed_10m","wind_direction_10m"
        ]),
        "project_version":__version__,
        "horizon_hours":1,
    }
