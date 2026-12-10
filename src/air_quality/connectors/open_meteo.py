"""Open-Meteo historical-forecast and live-forecast adapters."""
from __future__ import annotations
from datetime import date
import time
import pandas as pd
import requests

HISTORICAL_FORECAST_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_VARIABLES = [
    "temperature_2m", "relative_humidity_2m", "dew_point_2m",
    "precipitation", "surface_pressure", "wind_speed_10m", "wind_direction_10m",
]
ATTRIBUTION = "Weather data by Open-Meteo (CC BY 4.0)."

class WeatherAPIError(RuntimeError):
    """Weather API or response-schema error."""

def _get_json(url: str, params: dict) -> dict:
    last_error = None
    for attempt in range(4):
        try:
            response = requests.get(url, params=params, timeout=(5, 30))
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < 3:
                    time.sleep(min(2 ** attempt, 8))
                    continue
            response.raise_for_status()
            payload = response.json()
            if "hourly" not in payload:
                raise WeatherAPIError("Open-Meteo response did not include hourly values.")
            return payload
        except WeatherAPIError:
            raise
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(min(2 ** attempt, 8))
    raise WeatherAPIError(f"Open-Meteo request failed after retries: {last_error}") from last_error

def _to_frame(payload: dict, source: str) -> pd.DataFrame:
    hourly = payload["hourly"]
    if "time" not in hourly:
        raise WeatherAPIError("Open-Meteo hourly response is missing its time axis.")
    frame = pd.DataFrame(hourly)
    frame["timestamp"] = pd.to_datetime(frame.pop("time"), errors="coerce")
    if frame["timestamp"].isna().any():
        raise WeatherAPIError("Open-Meteo returned invalid timestamps.")
    timezone = payload.get("timezone") or "UTC"
    if frame["timestamp"].dt.tz is None:
        frame["timestamp"] = frame["timestamp"].dt.tz_localize(timezone)
    frame["weather_source"] = source
    frame["weather_attribution"] = ATTRIBUTION
    frame["retrieved_at_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
    return frame.sort_values("timestamp").reset_index(drop=True)

def fetch_historical_forecast_weather(
    latitude: float, longitude: float, start_date: date, end_date: date,
    timezone: str = "Asia/Kolkata",
) -> pd.DataFrame:
    """Fetch archived operational forecast weather for historical backtesting."""
    if end_date < start_date:
        raise ValueError("End date must not be earlier than start date.")
    params = {
        "latitude": latitude, "longitude": longitude,
        "start_date": start_date.isoformat(), "end_date": end_date.isoformat(),
        "hourly": ",".join(HOURLY_VARIABLES), "timezone": timezone, "wind_speed_unit": "ms",
    }
    frame = _to_frame(_get_json(HISTORICAL_FORECAST_URL, params), "Open-Meteo Historical Forecast API")
    frame["latitude"], frame["longitude"] = latitude, longitude
    return frame

def fetch_current_forecast_weather(
    latitude: float, longitude: float, timezone: str = "Asia/Kolkata", forecast_hours: int = 48,
) -> pd.DataFrame:
    """Fetch live forecast covariates; no historical observations are fabricated."""
    params = {
        "latitude": latitude, "longitude": longitude,
        "hourly": ",".join(HOURLY_VARIABLES), "timezone": timezone,
        "forecast_hours": max(1, min(int(forecast_hours), 168)), "wind_speed_unit": "ms",
    }
    frame = _to_frame(_get_json(FORECAST_URL, params), "Open-Meteo Forecast API")
    frame["latitude"], frame["longitude"] = latitude, longitude
    return frame
