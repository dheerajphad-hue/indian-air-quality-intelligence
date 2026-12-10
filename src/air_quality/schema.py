"""Input normalization and validation."""
from __future__ import annotations
import pandas as pd

REQUIRED_COLUMNS = {"timestamp", "station", "pollutant", "value"}
OPTIONAL_COLUMNS = {"unit", "city", "latitude", "longitude", "source"}

class DataValidationError(ValueError):
    """Raised when uploaded data cannot be safely interpreted."""

def normalize_observations(frame: pd.DataFrame, timezone: str = "Asia/Kolkata") -> pd.DataFrame:
    """Validate a long-form pollutant observations table."""
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise DataValidationError("The uploaded table is empty.")
    data = frame.copy()
    data.columns = [str(c).strip().lower() for c in data.columns]
    missing = REQUIRED_COLUMNS - set(data.columns)
    if missing:
        raise DataValidationError(f"Missing required columns: {', '.join(sorted(missing))}")
    if len(data) > 1_000_000:
        raise DataValidationError("Upload exceeds the 1,000,000-row safety limit.")
    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce")
    if data["timestamp"].isna().any():
        raise DataValidationError("Some timestamps could not be parsed.")
    if data["timestamp"].dt.tz is None:
        data["timestamp"] = data["timestamp"].dt.tz_localize(timezone, ambiguous="NaT", nonexistent="NaT")
    else:
        data["timestamp"] = data["timestamp"].dt.tz_convert(timezone)
    if data["timestamp"].isna().any():
        raise DataValidationError("Ambiguous/nonexistent local timestamps were found.")
    data["station"] = data["station"].astype("string").str.strip()
    data["pollutant"] = data["pollutant"].astype("string").str.strip().str.upper()
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    if data[["station", "pollutant"]].isna().any().any() or (data["station"] == "").any():
        raise DataValidationError("Station and pollutant values must be present.")
    if data["value"].isna().any():
        raise DataValidationError("Pollutant values must be numeric.")
    if (data["value"] < 0).any():
        raise DataValidationError("Negative pollutant concentrations are invalid.")
    for column in OPTIONAL_COLUMNS:
        if column not in data:
            data[column] = pd.NA
    data["unit"] = data["unit"].fillna("µg/m³").astype(str)
    data["source"] = data["source"].fillna("User-uploaded CSV").astype(str)
    data = data.sort_values(["station", "pollutant", "timestamp"])
    return data.drop_duplicates(["station", "pollutant", "timestamp"], keep="last").reset_index(drop=True)

def convert_to_ugm3(values: pd.Series, pollutant: str, unit: str) -> pd.Series:
    """Convert supported mass concentration units; gas ppm conversions need conditions."""
    normalized = unit.strip().lower().replace("μ", "µ")
    if normalized in {"µg/m³", "ug/m3", "µg/m3", "ug/m³"}:
        return values.astype(float)
    if normalized in {"mg/m³", "mg/m3"}:
        return values.astype(float) * 1000.0
    raise DataValidationError(f"Unsupported unit {unit!r} for {pollutant}; document gas conversions first.")
