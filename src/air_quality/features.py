"""Leakage-conscious one-step-ahead hourly features with optional forecast weather."""
from __future__ import annotations
import pandas as pd

BASE_FEATURE_COLUMNS = ["lag_1","lag_2","lag_3","lag_24","rolling_mean_6","hour","dayofweek"]
WEATHER_COLUMNS = [
    "temperature_2m","relative_humidity_2m","dew_point_2m","precipitation",
    "surface_pressure","wind_speed_10m","wind_direction_10m",
]

def _weather_at_target(weather: pd.DataFrame | None, index: pd.DatetimeIndex) -> pd.DataFrame:
    if weather is None or weather.empty:
        return pd.DataFrame(index=index)
    if "timestamp" not in weather.columns:
        raise ValueError("Weather frame requires a timestamp column.")
    frame = weather.copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    frame = frame.dropna(subset=["timestamp"]).set_index("timestamp").sort_index()
    if frame.index.tz is None and index.tz is not None:
        frame.index = frame.index.tz_localize(index.tz)
    elif frame.index.tz is not None and index.tz is None:
        frame.index = frame.index.tz_localize(None)
    elif frame.index.tz is not None and index.tz is not None:
        frame.index = frame.index.tz_convert(index.tz)
    cols = [c for c in WEATHER_COLUMNS if c in frame.columns]
    return frame[cols].reindex(index)

def make_features(series: pd.Series, weather: pd.DataFrame | None = None) -> tuple[pd.DataFrame,pd.Series]:
    """Predict y(t) from pollutant observations before t and weather forecast for t."""
    y=series.sort_index().astype(float).asfreq("1h")
    x=pd.DataFrame(index=y.index)
    for lag in (1,2,3,24): x[f"lag_{lag}"]=y.shift(lag)
    x["rolling_mean_6"]=y.shift(1).rolling(6,min_periods=6).mean()
    x["hour"]=x.index.hour
    x["dayofweek"]=x.index.dayofweek
    weather_x=_weather_at_target(weather,x.index)
    if not weather_x.empty:
        x=x.join(weather_x)
    valid=x.notna().all(axis=1)&y.notna()
    return x.loc[valid],y.loc[valid]

def make_next_hour_features(series: pd.Series, weather: pd.DataFrame | None = None) -> pd.DataFrame:
    """Build features for the hour immediately after the last observation."""
    y=series.sort_index().astype(float).asfreq("1h")
    if len(y)<24 or y.iloc[-24:].isna().any():
        raise ValueError("The latest 24 hourly bins must be complete for a one-hour forecast.")
    target=y.index[-1]+pd.Timedelta(hours=1)
    row={"lag_1":float(y.iloc[-1]),"lag_2":float(y.iloc[-2]),"lag_3":float(y.iloc[-3]),
         "lag_24":float(y.iloc[-24]),"rolling_mean_6":float(y.iloc[-6:].mean()),
         "hour":int(target.hour),"dayofweek":int(target.dayofweek)}
    result=pd.DataFrame([row],index=pd.DatetimeIndex([target]))
    weather_x=_weather_at_target(weather,result.index)
    if not weather_x.empty:
        result=result.join(weather_x)
        if result.isna().any().any():
            raise ValueError("Weather forecast is unavailable for the target timestamp.")
    return result

def chronological_split(x:pd.DataFrame,y:pd.Series,train_fraction:float=0.70,validation_fraction:float=0.15):
    """Return ordered train/validation/test partitions without shuffling."""
    if not 0.5<=train_fraction<1 or not 0<validation_fraction<0.5 or train_fraction+validation_fraction>=1:
        raise ValueError("Invalid chronological split fractions.")
    n=len(x); a=int(n*train_fraction); b=int(n*(train_fraction+validation_fraction))
    if a<2 or b<=a or b>=n: raise ValueError("Not enough rows for train/validation/test partitions.")
    return x.iloc[:a],y.iloc[:a],x.iloc[a:b],y.iloc[a:b],x.iloc[b:],y.iloc[b:]
