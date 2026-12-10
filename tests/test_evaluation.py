"""Tests for temporal error diagnostics."""
import pandas as pd
from air_quality.evaluation import error_slices

def test_error_slices_return_hour_month_and_weekday_groups():
    idx=pd.date_range("2025-01-01",periods=48,freq="h",tz="UTC")
    actual=pd.Series(range(48),index=idx,dtype=float)
    predicted=actual+1.0
    result=error_slices(idx,actual,predicted)
    assert set(result)=={"hour","month","weekday"}
    assert result["hour"].mae.eq(1.0).all()
    assert result["month"].mae.eq(1.0).all()
