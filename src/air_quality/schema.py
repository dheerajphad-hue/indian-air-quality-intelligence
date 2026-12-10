"""Input normalization and validation for long-form air-quality observations."""
from __future__ import annotations
import math
import pandas as pd

REQUIRED_COLUMNS = {"timestamp", "station", "pollutant", "value"}
OPTIONAL_COLUMNS = {"unit", "city", "latitude", "longitude", "source"}

class DataValidationError(ValueError):
    """Raised when uploaded data cannot be safely interpreted."""

def _parse_timestamps(values: pd.Series, timezone: str) -> pd.Series:
    parsed = []
    for value in values:
        try:
            parsed.append(pd.Timestamp(value) if pd.notna(value) else pd.NaT)
        except (TypeError, ValueError, OverflowError):
            parsed.append(pd.NaT)
    if any(pd.isna(value) for value in parsed):
        raise DataValidationError("Some timestamps could not be parsed.")
    awareness = [value.tzinfo is not None for value in parsed]
    if any(awareness) and not all(awareness):
        raise DataValidationError("Do not mix timezone-aware and timezone-naive timestamps in one file.")
    try:
        if all(awareness):
            result = pd.to_datetime(parsed, utc=True).tz_convert(timezone)
        else:
            result = pd.DatetimeIndex(parsed).tz_localize(
                timezone, ambiguous="NaT", nonexistent="NaT"
            )
    except (TypeError, ValueError) as exc:
        raise DataValidationError(f"Timezone conversion failed: {exc}") from exc
    if pd.isna(result).any():
        raise DataValidationError("Ambiguous/nonexistent local timestamps were found.")
    return pd.Series(result, index=values.index, name="timestamp")

def normalize_observations(frame: pd.DataFrame, timezone: str = "Asia/Kolkata") -> pd.DataFrame:
    """Validate, normalize timestamps/labels, and deduplicate long-form observations."""
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise DataValidationError("The uploaded table is empty.")
    data = frame.copy()
    data.columns = [str(c).strip().lower() for c in data.columns]
    if len(set(data.columns)) != len(data.columns):
        raise DataValidationError("Column names must be unique after normalization.")
    missing = REQUIRED_COLUMNS - set(data.columns)
    if missing:
        raise DataValidationError(f"Missing required columns: {', '.join(sorted(missing))}")
    if len(data) > 1_000_000:
        raise DataValidationError("Upload exceeds the 1,000,000-row safety limit.")
    data["timestamp"] = _parse_timestamps(data["timestamp"], timezone)
    if data["timestamp"].max() > pd.Timestamp.now(tz=timezone) + pd.Timedelta(hours=1):
        raise DataValidationError("Observation timestamps cannot be more than one hour in the future.")
    data["station"] = data["station"].astype("string").str.strip()
    data["pollutant"] = data["pollutant"].astype("string").str.strip().str.upper()
    data["pollutant"] = data["pollutant"].replace({"PM25":"PM2.5","PM2_5":"PM2.5","LEAD":"PB"})
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    if data[["station","pollutant"]].isna().any().any() or (data["station"] == "").any():
        raise DataValidationError("Station and pollutant values must be present.")
    if data["value"].isna().any() or not data["value"].map(math.isfinite).all():
        raise DataValidationError("Pollutant values must be finite numeric values.")
    if (data["value"] < 0).any():
        raise DataValidationError("Negative pollutant concentrations are invalid.")
    for column in OPTIONAL_COLUMNS:
        if column not in data:
            data[column] = pd.NA
    data["unit"] = data["unit"].replace(r"^\s*$", pd.NA, regex=True)
    co_missing = data["pollutant"].eq("CO") & data["unit"].isna()
    if co_missing.any():
        raise DataValidationError("CO observations require an explicit unit (normally mg/m³ or µg/m³).")
    data["unit"] = data["unit"].fillna("µg/m³").astype(str).str.strip()
    data["source"] = data["source"].fillna("User-uploaded CSV").astype(str)
    data["original_value"] = data["value"].astype(float)
    data["original_unit"] = data["unit"].astype(str)
    for pollutant in data["pollutant"].unique():
        mask = data["pollutant"] == pollutant
        units = data.loc[mask, "unit"].str.lower().str.replace("μ", "µ").str.replace(" ", "")
        if pollutant == "CO":
            mg = units.isin({"mg/m³","mg/m3"})
            ug = units.isin({"µg/m³","ug/m3","µg/m3","ug/m³"})
            data.loc[mask & mg, "unit"] = "mg/m³"
            data.loc[mask & ug, "value"] = data.loc[mask & ug, "value"] / 1000.0
            data.loc[mask & ug, "unit"] = "mg/m³"
        else:
            mg = units.isin({"mg/m³","mg/m3"})
            ug = units.isin({"µg/m³","ug/m3","µg/m3","ug/m³"})
            data.loc[mask & mg, "value"] = data.loc[mask & mg, "value"] * 1000.0
            data.loc[mask & mg, "unit"] = "µg/m³"
            data.loc[mask & ug, "unit"] = "µg/m³"
    for column, lower, upper in (("latitude",-90,90),("longitude",-180,180)):
        if data[column].notna().any():
            original_present = data[column].notna()
            data[column] = pd.to_numeric(data[column], errors="coerce")
            if (original_present & data[column].isna()).any():
                raise DataValidationError(f"{column} values must be numeric.")
            invalid = data[column].notna() & ~data[column].between(lower,upper)
            if invalid.any():
                raise DataValidationError(f"{column} must be between {lower} and {upper}.")
    data = data.sort_values(["station","pollutant","timestamp"])
    return data.drop_duplicates(["station","pollutant","timestamp"],keep="last").reset_index(drop=True)

def convert_to_ugm3(values: pd.Series, pollutant: str, unit: str) -> pd.Series:
    """Convert supported mass concentration units; gas ppm conversions need conditions."""
    normalized = unit.strip().lower().replace("μ","µ").replace(" ","")
    if normalized in {"µg/m³","ug/m3","µg/m3","ug/m³"}:
        return values.astype(float)
    if normalized in {"mg/m³","mg/m3"}:
        return values.astype(float)*1000.0
    raise DataValidationError(f"Unsupported unit {unit!r} for {pollutant}; document gas conversions first.")
