"""Reproducible end-to-end offline experiment runner."""
from __future__ import annotations
import hashlib
import json
from datetime import UTC,datetime
from pathlib import Path
import joblib
import pandas as pd
from . import __version__
from .cleaning import quality_report,resample_station
from .evaluation import error_slices
from .features import make_features,chronological_split
from .models import evaluate_models,fit_candidate_model
from .schema import normalize_observations

def run_experiment(input_path:str|Path,station:str,pollutant:str,
                  timezone:str="Asia/Kolkata",output_dir:str|Path="artifacts/run")->dict:
    """Load a licensed CSV, evaluate baselines/models, and persist model metadata."""
    path=Path(input_path)
    raw_bytes=path.read_bytes()
    digest=hashlib.sha256(raw_bytes).hexdigest()
    raw=pd.read_csv(path)
    data=normalize_observations(raw,timezone=timezone)
    selected=data[(data.station.astype(str)==station)&(data.pollutant.astype(str)==pollutant)].copy()
    if selected.empty:
        raise ValueError(f"No rows found for station={station!r}, pollutant={pollutant!r}.")
    series=resample_station(selected,station,pollutant)
    x,y=make_features(series)
    if len(x)<100:
        raise ValueError(f"Only {len(x)} valid feature rows; at least 100 are required.")
    x_train,y_train,x_val,y_val,x_test,y_test=chronological_split(x,y)
    results=evaluate_models(x_train,y_train,x_val,y_val,x_test,y_test)
    if not results:
        raise ValueError("Insufficient train, validation or test rows for model evaluation.")
    chosen=min(results,key=lambda result:result.validation_mae)
    output=Path(output_dir)
    output.mkdir(parents=True,exist_ok=True)
    model_path=None
    if chosen.name not in {"Persistence baseline","Seasonal-naive (24 h)"}:
        model=fit_candidate_model(chosen.name,x,y)
        model_path=output/"model.joblib"
        joblib.dump(model,model_path)
    metrics=[{
        "name":r.name,"validation_mae":r.validation_mae,"test_mae":r.mae,
        "test_rmse":r.rmse,"test_mase":r.mase,"test_rows":r.n_test,
        "beats_persistence_on_validation":r.beats_persistence,
    } for r in results]
    slices=error_slices(x_test.index,y_test,chosen.predictions)
    report={
        "project":"Indian Air Quality Intelligence",
        "generated_at_utc":datetime.now(UTC).isoformat(),
        "code_version":__version__,
        "dataset":{"path":path.name,"sha256":digest,"rows":len(data),
                   "station":station,"pollutant":pollutant,
                   "start":selected.timestamp.min().isoformat(),
                   "end":selected.timestamp.max().isoformat(),
                   "sources":sorted(selected.source.dropna().astype(str).unique().tolist())},
        "data_quality":quality_report(data),
        "model_metadata":{
            "model_version":__version__,
            "code_version":__version__,
            "data_source_version":sorted(selected.source.dropna().astype(str).unique().tolist()),
            "target":"hourly pollutant concentration",
            "horizon_hours":1,
            "selected_model":chosen.name,
            "dataset_sha256":digest,
            "metrics":metrics,
            "feature_schema":x.columns.tolist(),
            "training_window":{
                "evaluation_train_start":x_train.index.min(),
                "evaluation_train_end":x_train.index.max(),
                "evaluation_train_rows":len(x_train),
                "validation_start":x_val.index.min(),
                "validation_end":x_val.index.max(),
                "validation_rows":len(x_val),
                "test_start":x_test.index.min(),
                "test_end":x_test.index.max(),
                "test_rows":len(x_test),
                "final_artifact_fit_start":x.index.min(),
                "final_artifact_fit_end":x.index.max(),
                "final_artifact_fit_rows":len(x),
            },
            "generated_at_utc":datetime.now(UTC).isoformat(),
        },
        "evaluation":{"split":"chronological 70% train / 15% validation / 15% test",
                      "feature_columns":x.columns.tolist(),"target":"hourly pollutant concentration",
                      "horizon_hours":1,"selected_on":"validation MAE",
                      "selected_model":chosen.name,"metrics":metrics,
                      "error_slices":{name:table.to_dict(orient="records") for name,table in slices.items()},
                      "validation_residual_abs_q90":float(pd.Series(chosen.validation_residuals).abs().quantile(0.90))},
        "model_artifact":str(model_path) if model_path else None,
        "limitations":["One station and pollutant per run.","One-hour horizon only.",
                       "Empirical validation residual bands are not calibrated prediction intervals.",
                       "No weather covariates are included in this CLI run.",
                       "Do not treat the result as an official public-health warning."],
    }
    (output/"experiment.json").write_text(json.dumps(report,indent=2,default=str),encoding="utf-8")
    return report
