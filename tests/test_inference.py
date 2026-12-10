"""Inference gating tests with deterministic mocked model evaluation."""
import numpy as np
import pandas as pd
from air_quality.inference import forecast_next_hour
from air_quality.models import ModelResult

def _baseline_result():
    return ModelResult(
        "Persistence baseline", 1.0, 1.1, 1.5, 0.8, 20, False,
        [100.0]*20, [1.0]*20, [1.0]*20
    )

def test_next_hour_forecast_uses_persistence_when_it_is_selected(monkeypatch):
    import air_quality.inference as inference
    monkeypatch.setattr(inference,"evaluate_models",lambda *args,**kwargs:[_baseline_result()])
    idx=pd.date_range("2025-01-01",periods=160,freq="h",tz="Asia/Kolkata")
    series=pd.Series(np.arange(160,dtype=float),index=idx)
    result=forecast_next_hour(series)
    assert result is not None
    assert result["model"]=="Persistence baseline"
    assert result["value"]==159
    assert result["timestamp"]==idx[-1]+pd.Timedelta(hours=1)
    assert result["horizon_hours"]==1
    assert "not a calibrated prediction interval" in result["uncertainty"]

def test_next_hour_forecast_withheld_when_recent_history_has_gap(monkeypatch):
    import air_quality.inference as inference
    monkeypatch.setattr(inference,"evaluate_models",lambda *args,**kwargs:[_baseline_result()])
    idx=pd.date_range("2025-01-01",periods=160,freq="h",tz="Asia/Kolkata")
    series=pd.Series(np.arange(160,dtype=float),index=idx)
    series.iloc[-1]=np.nan
    assert forecast_next_hour(series) is None
