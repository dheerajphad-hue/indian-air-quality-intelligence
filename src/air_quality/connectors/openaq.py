"""OpenAQ v3 adapter for Indian station metadata and hourly sensor observations."""
from __future__ import annotations
import os
import time
from datetime import date
from typing import Any
import pandas as pd
import requests

BASE_URL = "https://api.openaq.org/v3"
SOURCE_NAME = "OpenAQ API v3"
ATTRIBUTION = "Air-quality data via OpenAQ; upstream provider and licence vary by station."

class OpenAQError(RuntimeError):
    """OpenAQ connectivity, authorization, or schema error."""

def _request(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    key = os.getenv("OPENAQ_API_KEY")
    if not key:
        raise OpenAQError("Set OPENAQ_API_KEY in the environment to use OpenAQ.")
    headers = {"X-API-Key": key, "Accept": "application/json"}
    last_error = None
    for attempt in range(4):
        try:
            response = requests.get(f"{BASE_URL}{path}", params=params, headers=headers, timeout=(5, 30))
            if response.status_code in (401, 403):
                raise OpenAQError("OpenAQ rejected the API key or access is unauthorized.")
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < 3:
                    time.sleep(min(2 ** attempt, 8))
                    continue
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
                raise OpenAQError("OpenAQ returned an unexpected response schema.")
            return payload
        except OpenAQError:
            raise
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(min(2 ** attempt, 8))
    raise OpenAQError(f"OpenAQ request failed after retries: {last_error}") from last_error

def list_locations(country: str = "IN", limit: int = 100, max_pages: int = 10) -> list[dict]:
    """Return a bounded set of locations; search locality/name client-side."""
    rows = []
    page_size = min(max(int(limit), 1), 100)
    for page in range(1, max(1, min(max_pages, 20)) + 1):
        payload = _request("/locations", {"iso": country.upper(), "limit": page_size, "page": page})
        batch = payload["results"]
        rows.extend(batch)
        if len(batch) < page_size:
            break
    return rows

def search_locations(query: str, limit: int = 100) -> list[dict]:
    """Search India locations by locality or station name."""
    term = query.strip().casefold()
    if len(term) < 2:
        raise ValueError("Enter at least two characters for a location search.")
    locations = list_locations(limit=min(limit, 100), max_pages=10)
    matches = [
        loc for loc in locations
        if term in str(loc.get("locality") or "").casefold()
        or term in str(loc.get("name") or "").casefold()
    ]
    return matches[:min(limit, 100)]

def get_location(location_id: int) -> dict:
    """Fetch a single location and its sensor/license metadata."""
    results = _request(f"/locations/{int(location_id)}")["results"]
    if not results:
        raise OpenAQError(f"OpenAQ location ID {location_id} was not found.")
    return results[0]

def fetch_location_hourly(
    location_id: int, start_date: date, end_date: date,
    max_sensors: int = 12, max_pages_per_sensor: int = 10,
) -> tuple[pd.DataFrame, dict]:
    """Fetch hourly means; preserve upstream units, flags, provider, and license."""
    if end_date < start_date:
        raise ValueError("End date must not be earlier than start date.")
    location = get_location(location_id)
    sensors = location.get("sensors") or []
    supported = {
        "pm25": "PM2.5", "pm2.5": "PM2.5", "pm10": "PM10",
        "no2": "NO2", "so2": "SO2", "co": "CO", "o3": "O3",
        "nh3": "NH3", "pb": "Pb",
    }
    rows = []
    sensor_errors = []
    unit_conflicts = []
    for sensor in sensors[:max(1, min(max_sensors, 30))]:
        parameter = sensor.get("parameter") or {}
        pollutant = supported.get(str(parameter.get("name", "")).casefold())
        sid = sensor.get("id")
        if not pollutant or sid is None:
            continue
        for page in range(1, max(1, min(max_pages_per_sensor, 20)) + 1):
            try:
                payload = _request(
                    f"/sensors/{int(sid)}/hours",
                    {"datetime_from": start_date.isoformat(), "datetime_to": end_date.isoformat(),
                     "limit": 1000, "page": page},
                )
            except OpenAQError as exc:
                sensor_errors.append(f"sensor {sid}: {exc}")
                break
            batch = payload["results"]
            for item in batch:
                period = item.get("period") or {}
                start = period.get("datetimeFrom") or {}
                timestamp = start.get("utc") or start.get("local")
                if timestamp is None or item.get("value") is None:
                    continue
                rows.append({
                    "timestamp": timestamp,
                    "station": f"{location.get('name') or 'OpenAQ location'} [OpenAQ:{location_id}]",
                    "pollutant": pollutant,
                    "value": item.get("value"),
                    "unit": (item.get("parameter") or parameter).get("units") or parameter.get("units"),
                    "city": location.get("locality"),
                    "latitude": (location.get("coordinates") or {}).get("latitude"),
                    "longitude": (location.get("coordinates") or {}).get("longitude"),
                    "source": SOURCE_NAME,
                    "provider": (location.get("provider") or {}).get("name"),
                    "owner": (location.get("owner") or {}).get("name"),
                    "sensor_id": sid,
                    "location_id": location_id,
                    "flagged": bool((item.get("flagInfo") or {}).get("hasFlags", False)),
                    "license": "; ".join(x.get("name", "") for x in (location.get("licenses") or [])),
                    "attribution": ATTRIBUTION,
                })
            if len(batch) < 1000:
                break
    frame = pd.DataFrame(rows)
    if not frame.empty:
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True).dt.tz_convert(
            location.get("timezone") or "Asia/Kolkata"
        )
        frame = frame.sort_values(["station", "pollutant", "timestamp", "sensor_id"])
        frame = frame.drop_duplicates(["station", "pollutant", "timestamp", "sensor_id"], keep="last")
        grouped = []
        for _, group in frame.groupby(["station", "pollutant", "timestamp"], sort=False):
            units = group["unit"].dropna().astype(str).unique()
            if len(units) != 1:
                unit_conflicts.append({
                    "station": str(group["station"].iloc[0]),
                    "pollutant": str(group["pollutant"].iloc[0]),
                    "timestamp": str(group["timestamp"].iloc[0]),
                    "units": units.tolist(),
                    "sensor_ids": group["sensor_id"].dropna().astype(str).unique().tolist(),
                })
                continue
            row = group.iloc[0].to_dict()
            row["value"] = float(group["value"].mean())
            row["flagged"] = bool(group["flagged"].any())
            row["sensor_ids"] = ",".join(str(value) for value in group["sensor_id"].dropna().unique())
            grouped.append(row)
        frame = pd.DataFrame(grouped)
    provenance = {
        "provider": SOURCE_NAME, "location_id": location_id,
        "location_name": location.get("name"), "locality": location.get("locality"),
        "timezone": location.get("timezone"), "provider_name": (location.get("provider") or {}).get("name"),
        "owner": (location.get("owner") or {}).get("name"), "licenses": location.get("licenses") or [],
        "sensor_count": len(sensors),
        "sensor_parameters": [
            {"sensor_id": sensor.get("id"), "parameter": (sensor.get("parameter") or {}).get("name"),
             "units": (sensor.get("parameter") or {}).get("units")}
            for sensor in sensors
        ],
        "attribution": ATTRIBUTION, "requested_start": start_date.isoformat(),
        "requested_end": end_date.isoformat(), "retrieved_at_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "sensor_errors": sensor_errors, "unit_conflicts": unit_conflicts, "rows": len(frame),
    }
    return frame, provenance


class OpenAQProvider:
    """Observation-provider adapter for OpenAQ v3."""
    provider_name = SOURCE_NAME

    def search(self, query: str, limit: int = 100) -> list[dict]:
        return search_locations(query, limit)

    def fetch(self, *, location_id: int, start_date: date, end_date: date):
        from ..schema import normalize_observations
        from .storage import persist_processed
        frame, metadata = fetch_location_hourly(location_id, start_date, end_date)
        normalized = normalize_observations(frame, timezone="Asia/Kolkata")
        metadata["raw_api_payload_retention"] = (
            "Raw API response is not persisted because upstream location licences vary; "
            "normalized data and provenance metadata are retained locally."
        )
        metadata.update(persist_processed(normalized, metadata))
        return normalized, metadata
