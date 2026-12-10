"""Leakage-conscious one-step-ahead hourly features."""
from __future__ import annotations
import pandas as pd
FEATURE_COLUMNS = ["lag_1","lag_2","lag_3","lag_24","rolling_mean_6","hour","dayofweek"]

def make_features(series: pd.Series) -> tuple[pd.DataFrame, pd.Series]:
    """Use observations strictly before target timestamp; missing hours remain missing."""
    y = series.sort_index().astype(float).asfreq("1h")
    x = pd.DataFrame(index=y.index)
    for lag in (1,2,3,24): x[f"lag_{lag}"] = y.shift(lag)
    x["rolling_mean_6"] = y.shift(1).rolling(6, min_periods=6).mean()
    x["hour"] = x.index.hour
    x["dayofweek"] = x.index.dayofweek
    valid = x.notna().all(axis=1) & y.notna()
    return x.loc[valid, FEATURE_COLUMNS], y.loc[valid]

def chronological_split(x: pd.DataFrame, y: pd.Series, train_fraction: float=0.70, validation_fraction: float=0.15):
    """Return ordered train/validation/test partitions without shuffling."""
    if not 0.5 <= train_fraction < 1 or not 0 < validation_fraction < 0.5 or train_fraction+validation_fraction >= 1:
        raise ValueError("Invalid chronological split fractions.")
    n=len(x); a=int(n*train_fraction); b=int(n*(train_fraction+validation_fraction))
    if a<2 or b<=a or b>=n: raise ValueError("Not enough rows for train/validation/test partitions.")
    return x.iloc[:a],y.iloc[:a],x.iloc[a:b],y.iloc[a:b],x.iloc[b:],y.iloc[b:]


def make_next_hour_features(series: pd.Series) -> pd.DataFrame:
    """Build features for the hour immediately after the last observation."""
    y = series.sort_index().astype(float).asfreq("1h")
    if len(y) < 24 or y.iloc[-24:].isna().any():
        raise ValueError("The latest 24 hourly bins must be complete for a one-hour forecast.")
    target_time = y.index[-1] + pd.Timedelta(hours=1)
    row = {
        "lag_1": float(y.iloc[-1]), "lag_2": float(y.iloc[-2]),
        "lag_3": float(y.iloc[-3]), "lag_24": float(y.iloc[-24]),
        "rolling_mean_6": float(y.iloc[-6:].mean()),
        "hour": int(target_time.hour), "dayofweek": int(target_time.dayofweek),
    }
    return pd.DataFrame([row], index=pd.DatetimeIndex([target_time]), columns=FEATURE_COLUMNS)
