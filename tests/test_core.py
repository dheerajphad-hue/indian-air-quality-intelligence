"""Offline tests for validation, AQI, features and chronological splits."""
import numpy as np
import pandas as pd
import pytest
from air_quality.aqi import aqi_category, sub_index
from air_quality.features import make_features, make_next_hour_features, chronological_split
from air_quality.schema import DataValidationError, normalize_observations, convert_to_ugm3

def test_normalize_timezone_and_deduplicate():
    frame=pd.DataFrame({"timestamp":["2025-01-01 00:00","2025-01-01 00:00"],
      "station":["S1","S1"],"pollutant":["pm2.5","PM2.5"],"value":[10,12]})
    result=normalize_observations(frame)
    assert len(result)==1
    assert str(result.timestamp.dt.tz)=="Asia/Kolkata"
    assert result.value.iloc[0]==12

def test_reject_negative_and_missing_columns():
    with pytest.raises(DataValidationError):
        normalize_observations(pd.DataFrame({"timestamp":["2025-01-01"]}))
    frame=pd.DataFrame({"timestamp":["2025-01-01"],"station":["x"],"pollutant":["PM2.5"],"value":[-1]})
    with pytest.raises(DataValidationError): normalize_observations(frame)

def test_unit_conversion():
    assert convert_to_ugm3(pd.Series([0.1]),"PM2.5","mg/m³").iloc[0]==100

def test_aqi_breakpoints_and_categories():
    assert sub_index("PM2.5",30)==50
    assert sub_index("PM2.5",60)==100
    assert sub_index("unknown",10) is None
    assert aqi_category(175)=="Moderate"

def test_features_use_only_past_values():
    idx=pd.date_range("2025-01-01",periods=80,freq="h",tz="Asia/Kolkata")
    series=pd.Series(np.arange(80,dtype=float),index=idx)
    x,_=make_features(series)
    first=x.index[0]
    assert x.loc[first,"lag_1"]==series.loc[first-pd.Timedelta(hours=1)]
    assert x.loc[first,"rolling_mean_6"]==series.loc[first-pd.Timedelta(hours=6):first-pd.Timedelta(hours=1)].mean()
    changed=series.copy(); changed.iloc[50]=99999
    x2,_=make_features(changed)
    assert x2.loc[idx[51],"lag_1"]!=x.loc[idx[51],"lag_1"]
    assert x2.loc[idx[50],"lag_1"]==x.loc[idx[50],"lag_1"]

def test_chronological_split_order():
    idx=pd.date_range("2025-01-01",periods=200,freq="h",tz="UTC")
    x=pd.DataFrame({"lag_1":np.arange(200)},index=idx); y=pd.Series(np.arange(200),index=idx)
    xt,yt,xv,yv,xs,ys=chronological_split(x,y)
    assert xt.index.max()<xv.index.min()<xs.index.min()
    assert len(yt)+len(yv)+len(ys)==200


def test_next_hour_feature_vector_uses_latest_history_only():
    idx = pd.date_range("2025-01-01", periods=48, freq="h", tz="Asia/Kolkata")
    series = pd.Series(np.arange(48, dtype=float), index=idx)
    row = make_next_hour_features(series)
    assert row.index[0] == idx[-1] + pd.Timedelta(hours=1)
    assert row.iloc[0]["lag_1"] == 47
    assert row.iloc[0]["lag_24"] == 24
