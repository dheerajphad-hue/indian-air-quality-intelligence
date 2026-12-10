"""Indian National AQI helpers based on CPCB concentration breakpoints and windows."""
from __future__ import annotations
import math
import pandas as pd

BREAKPOINTS = {
    "PM2.5": [(0,30,0,50),(31,60,51,100),(61,90,101,200),(91,120,201,300),(121,250,301,400),(251,500,401,500)],
    "PM10": [(0,50,0,50),(51,100,51,100),(101,250,101,200),(251,350,201,300),(351,430,301,400),(431,600,401,500)],
    "NO2": [(0,40,0,50),(41,80,51,100),(81,180,101,200),(181,280,201,300),(281,400,301,400),(401,1000,401,500)],
    "SO2": [(0,40,0,50),(41,80,51,100),(81,380,101,200),(381,800,201,300),(801,1600,301,400),(1601,2000,401,500)],
    "NH3": [(0,200,0,50),(201,400,51,100),(401,800,101,200),(801,1200,201,300),(1201,1800,301,400),(1801,2400,401,500)],
    "CO": [(0,1.0,0,50),(1.1,2.0,51,100),(2.1,10,101,200),(10.1,17,201,300),(17.1,34,301,400),(34.1,50,401,500)],
    "O3": [(0,50,0,50),(51,100,51,100),(101,168,101,200),(169,208,201,300),(209,748,301,400),(749,1000,401,500)],
    "PB": [(0,0.5,0,50),(0.51,1.0,51,100),(1.01,2.0,101,200),(2.01,3.0,201,300),(3.01,3.5,301,400),(3.51,5.0,401,500)],
}
POLLUTANT_ALIASES = {"PM25":"PM2.5", "PM2_5":"PM2.5", "LEAD":"PB"}
AVERAGING_HOURS = {"CO": 8, "O3": 8}

def canonical_pollutant(pollutant: str) -> str:
    key = pollutant.strip().upper().replace(" ", "")
    return POLLUTANT_ALIASES.get(key, key)

def sub_index(pollutant: str, concentration: float) -> int | None:
    """Interpolate one pollutant concentration using CPCB breakpoints."""
    key = canonical_pollutant(pollutant)
    try:
        concentration = float(concentration)
    except (TypeError, ValueError):
        return None
    if key not in BREAKPOINTS or not math.isfinite(concentration) or concentration < 0:
        return None
    precision = 1 if key in {"CO","PB"} else 0
    factor = 10 ** precision
    concentration = math.floor(concentration * factor + 0.5) / factor
    bands = BREAKPOINTS[key]
    for low_c, high_c, low_i, high_i in bands:
        if low_c <= concentration <= high_c:
            return int(round((high_i-low_i)/(high_c-low_c)*(concentration-low_c)+low_i))
    # The last severe band is open-ended in CPCB's breakpoint table; cap at AQI 500.
    if concentration > bands[-1][1]:
        return 500
    return None

def aqi_category(value: int | None) -> str:
    """Return CPCB category label."""
    if value is None: return "Unavailable"
    if value <= 50: return "Good"
    if value <= 100: return "Satisfactory"
    if value <= 200: return "Moderate"
    if value <= 300: return "Poor"
    if value <= 400: return "Very Poor"
    return "Severe"

def _to_cpcb_units(pollutant: str, values: pd.Series, unit: str) -> pd.Series:
    """Convert supported units to CPCB table units (CO mg/m3, others µg/m3)."""
    unit_key = unit.strip().lower().replace("μ", "µ").replace(" ", "")
    target_co = canonical_pollutant(pollutant) == "CO"
    if unit_key in {"µg/m³","ug/m3","µg/m3","ug/m³"}:
        return values.astype(float) / 1000.0 if target_co else values.astype(float)
    if unit_key in {"mg/m³","mg/m3"}:
        return values.astype(float) if target_co else values.astype(float) * 1000.0
    raise ValueError(f"Unsupported AQI unit {unit!r} for {pollutant}; gas ppm/ppb cannot be guessed.")

def calculate_station_aqi(
    observations: pd.DataFrame,
    min_hours: int = 16,
) -> pd.DataFrame:
    """Calculate rolling station AQI; requires >=3 pollutants and PM2.5 or PM10.

    Input is hourly long-form data with timestamp, station, pollutant, value, unit.
    PM/NO2/SO2/NH3/Pb use 24-hour means; CO/O3 use rolling 8-hour means. A 24-hour
    sub-index requires min_hours valid hourly bins; an 8-hour gas window requires at
    least six of eight bins and the same minimum 24-hour coverage.
    """
    if not 1 <= min_hours <= 24:
        raise ValueError("min_hours must be between 1 and 24.")
    required = {"timestamp","station","pollutant","value","unit"}
    if not required.issubset(observations.columns):
        raise ValueError(f"AQI input requires columns: {', '.join(sorted(required))}")
    frame = observations.copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    if frame["timestamp"].isna().any():
        raise ValueError("AQI timestamps must be valid.")
    frame["pollutant"] = frame["pollutant"].map(canonical_pollutant)
    frame = frame[frame["pollutant"].isin(BREAKPOINTS)].copy()
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["value"])
    frame = frame[frame["value"] >= 0]
    outputs = []
    for (station, pollutant), group in frame.groupby(["station","pollutant"]):
        units = group["unit"].dropna().astype(str).unique()
        if len(units) != 1:
            continue
        try:
            values = _to_cpcb_units(pollutant, group.set_index("timestamp")["value"], units[0])
        except ValueError:
            continue
        hourly = values.sort_index().resample("1h").mean()
        hours = AVERAGING_HOURS.get(pollutant, 24)
        required_hours = min_hours if hours == 24 else min(6, hours)
        rolling = hourly.rolling(f"{hours}h", min_periods=required_hours).mean()
        counts = hourly.rolling(f"{hours}h", min_periods=1).count()
        coverage_24h = hourly.rolling("24h", min_periods=1).count()
        valid = (counts >= required_hours) & (coverage_24h >= min_hours) & rolling.notna()
        for ts, concentration in rolling[valid].items():
            index = sub_index(pollutant, float(concentration))
            if index is not None:
                outputs.append({"timestamp":ts,"station":station,"pollutant":pollutant,
                                "concentration_cpcb_unit":float(concentration),
                                "sub_index":index,"averaging_hours":hours})
    if not outputs:
        return pd.DataFrame(columns=["timestamp","station","aqi","category","dominant_pollutant","n_pollutants"])
    sub = pd.DataFrame(outputs)
    records = []
    for (ts, station), group in sub.groupby(["timestamp","station"]):
        pollutants = set(group["pollutant"])
        has_pm = bool(pollutants.intersection({"PM2.5","PM10"}))
        sufficient = len(pollutants) >= 3 and has_pm
        worst = group.sort_values("sub_index",ascending=False).iloc[0]
        records.append({
            "timestamp":ts,"station":station,
            "aqi":int(worst["sub_index"]) if sufficient else pd.NA,
            "category":aqi_category(int(worst["sub_index"])) if sufficient else "Insufficient pollutant coverage",
            "dominant_pollutant":worst["pollutant"] if sufficient else pd.NA,
            "n_pollutants":len(pollutants),
            "sub_indices":{r.pollutant:int(r.sub_index) for r in group.itertuples()},
        })
    return pd.DataFrame(records).sort_values(["station","timestamp"]).reset_index(drop=True)
