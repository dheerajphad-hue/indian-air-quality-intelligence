"""Quality diagnostics; no silent interpolation."""
from __future__ import annotations
import pandas as pd

def quality_report(data: pd.DataFrame) -> dict[str, object]:
    """Summarize coverage and quality issues without modifying observations."""
    if data.empty:
        return {"rows": 0, "missing": {}, "duplicate_keys": 0, "stations": 0, "pollutants": []}
    return {
        "rows": int(len(data)),
        "missing": {k: int(v) for k, v in data.isna().sum().items()},
        "duplicate_keys": int(data.duplicated(["station", "pollutant", "timestamp"]).sum()),
        "stations": int(data["station"].nunique()),
        "pollutants": sorted(data["pollutant"].dropna().unique().tolist()),
        "start": data["timestamp"].min().isoformat(),
        "end": data["timestamp"].max().isoformat(),
        "negative_values": int((data["value"] < 0).sum()),
    }

def resample_station(data: pd.DataFrame, station: str, pollutant: str, frequency: str = "1h") -> pd.Series:
    """Resample one station/pollutant; gaps remain missing."""
    subset = data[(data.station == station) & (data.pollutant == pollutant)]
    if subset.empty:
        return pd.Series(dtype=float, name="value")
    return subset.set_index("timestamp")["value"].sort_index().resample(frequency).mean().rename("value")
