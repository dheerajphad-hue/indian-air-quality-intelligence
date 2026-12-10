"""Transparent quality diagnostics; missing observations are never silently filled."""
from __future__ import annotations
import pandas as pd

def quality_report(data: pd.DataFrame) -> dict[str, object]:
    """Summarize coverage, gaps, duplicate keys, flags and robust outlier candidates."""
    if data.empty:
        return {"rows":0,"missing":{},"duplicate_keys":0,"stations":0,"pollutants":[]}
    report = {
        "rows":int(len(data)),
        "missing":{k:int(v) for k,v in data.isna().sum().items()},
        "duplicate_keys":int(data.duplicated(["station","pollutant","timestamp"]).sum()),
        "stations":int(data["station"].nunique()),
        "pollutants":sorted(data["pollutant"].dropna().astype(str).unique().tolist()),
        "start":data["timestamp"].min().isoformat(),
        "end":data["timestamp"].max().isoformat(),
        "negative_values":int((data["value"]<0).sum()),
        "coordinate_rows":int(data[["latitude","longitude"]].notna().all(axis=1).sum())
            if {"latitude","longitude"}.issubset(data.columns) else 0,
        "flagged_rows":int(data["flagged"].fillna(False).astype(bool).sum())
            if "flagged" in data else 0,
        "sources":sorted(data["source"].dropna().astype(str).unique().tolist())
            if "source" in data else [],
    }
    gaps = []
    for (station,pollutant), group in data.groupby(["station","pollutant"]):
        times = pd.DatetimeIndex(group["timestamp"].dropna().sort_values().unique())
        if len(times)>1:
            expected = pd.date_range(times.min().floor("h"),times.max().ceil("h"),freq="1h",tz=times.tz)
            gaps.append({"station":str(station),"pollutant":str(pollutant),
                         "observed":len(times),"expected_hourly_bins":len(expected),
                         "missing_hourly_bins":max(0,len(expected)-len(times))})
    report["hourly_coverage"] = gaps
    outliers = []
    for (station,pollutant), group in data.groupby(["station","pollutant"]):
        values = pd.to_numeric(group["value"],errors="coerce").dropna()
        if len(values)>=8:
            q1,q3=values.quantile([0.25,0.75])
            iqr=q3-q1
            count=int(((values<q1-3*iqr)|(values>q3+3*iqr)).sum()) if iqr>0 else 0
            outliers.append({"station":str(station),"pollutant":str(pollutant),
                             "extreme_iqr_candidates":count})
    report["extreme_outlier_candidates"] = outliers
    report["outlier_policy"] = "Candidates are flagged for review, never automatically removed."
    return report

def resample_station(data: pd.DataFrame, station: str, pollutant: str, frequency: str="1h") -> pd.Series:
    """Resample one station/pollutant; gaps remain missing."""
    subset=data[(data.station==station)&(data.pollutant==pollutant)]
    if subset.empty:
        return pd.Series(dtype=float,name="value")
    return subset.set_index("timestamp")["value"].sort_index().resample(frequency).mean().rename("value")
