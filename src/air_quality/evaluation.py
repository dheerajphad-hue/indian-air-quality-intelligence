"""Evaluation summaries and temporal error slicing."""
from __future__ import annotations
import pandas as pd

def error_slices(index: pd.DatetimeIndex, actual, predicted) -> dict[str,pd.DataFrame]:
    """Summarize absolute error by hour of day, month and weekday."""
    frame=pd.DataFrame({"timestamp":index,"actual":actual,"predicted":predicted})
    frame["absolute_error"]=(frame["actual"]-frame["predicted"]).abs()
    frame["hour"]=frame["timestamp"].dt.hour
    frame["month"]=frame["timestamp"].dt.month
    frame["weekday"]=frame["timestamp"].dt.day_name()
    return {
        "hour":frame.groupby("hour",as_index=False).absolute_error.mean().rename(columns={"absolute_error":"mae"}),
        "month":frame.groupby("month",as_index=False).absolute_error.mean().rename(columns={"absolute_error":"mae"}),
        "weekday":frame.groupby("weekday",as_index=False).absolute_error.mean().rename(columns={"absolute_error":"mae"}),
    }
