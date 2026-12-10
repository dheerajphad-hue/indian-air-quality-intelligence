"""Structured registry for external data providers, fields, units and attribution."""
from __future__ import annotations
from datetime import UTC,datetime

ACCESS_CHECKED_ON="2026-12-10"
DATA_SOURCES={
 "openaq":{
  "provider":"OpenAQ API v3","url":"https://docs.openaq.org/",
  "access_method":"API key in X-API-Key header; locations, sensors and hourly sensor hours resources",
  "access_checked_on":ACCESS_CHECKED_ON,
  "licence_terms":"Inspect each location's upstream licences and attribution metadata before reuse.",
  "attribution":"Air-quality data via OpenAQ and the named upstream provider.",
  "fields":["timestamp","station","pollutant","value","unit","latitude","longitude","provider","owner","sensor_id","location_id","flagged","license"],
  "units":"Per-sensor upstream units; supported mass units standardized to µg/m³ (CO to mg/m³); gas ppm/ppb preserved.",
  "geographic_coverage":"Only locations indexed by OpenAQ; not exhaustive for India.",
  "update_cadence":"Provider-dependent; hourly aggregation requested.",
  "known_limitations":"Sensor coverage and upstream measurement quality vary by station; search is bounded; upstream licences vary.",
 },
 "open_meteo_historical_forecast":{
  "provider":"Open-Meteo Historical Forecast API",
  "url":"https://open-meteo.com/en/docs/historical-forecast-api",
  "access_method":"Public HTTPS JSON API; no key for non-commercial use.",
  "access_checked_on":ACCESS_CHECKED_ON,
  "licence_terms":"CC BY 4.0; attribution required; review current provider terms.",
  "attribution":"Weather data by Open-Meteo.",
  "fields":["timestamp","temperature_2m","relative_humidity_2m","dew_point_2m","precipitation","surface_pressure","wind_speed_10m","wind_direction_10m"],
  "units":"°C, %, °C, mm, hPa, m/s, degrees.",
  "geographic_coverage":"Global numerical weather model grid.",
  "update_cadence":"Hourly archived forecast model values.",
  "known_limitations":"Model-grid forecasts are not station observations; archive/model coverage varies by date and location.",
 },
 "open_meteo_forecast":{
  "provider":"Open-Meteo Forecast API","url":"https://open-meteo.com/en/docs",
  "access_method":"Public HTTPS JSON API; no key for non-commercial use.",
  "access_checked_on":ACCESS_CHECKED_ON,
  "licence_terms":"CC BY 4.0; attribution required; review current provider terms.",
  "attribution":"Weather data by Open-Meteo.",
  "fields":["timestamp","temperature_2m","relative_humidity_2m","dew_point_2m","precipitation","surface_pressure","wind_speed_10m","wind_direction_10m"],
  "units":"°C, %, °C, mm, hPa, m/s, degrees.",
  "geographic_coverage":"Global numerical weather model grid.",
  "update_cadence":"Hourly forecast updates.",
  "known_limitations":"Forecast estimates, not ground weather-station observations.",
 },
 "cpcb":{
  "provider":"Central Pollution Control Board","url":"https://app.cpcbccr.com/ccr_docs",
  "access_method":"Official reference documents and monitoring portal.",
  "access_checked_on":ACCESS_CHECKED_ON,
  "licence_terms":"Review CPCB portal/data terms for each dataset before reuse.",
  "attribution":"Central Pollution Control Board, Government of India.",
  "fields":["Indian National AQI categories","pollutant breakpoints","averaging windows","methodology"],
  "units":"µg/m³ for most pollutants; mg/m³ for CO in the AQI breakpoint table.",
  "geographic_coverage":"Indian national AQI methodology and CAAQMS reference.",
  "update_cadence":"Portal and dataset dependent.",
  "known_limitations":"This project references CPCB methodology but does not claim a direct live CPCB measurement feed.",
 },
 "csv":{
  "provider":"User-supplied CSV","url":"User-provided source URL or file",
  "access_method":"Streamlit upload; no credentials required.",
  "access_checked_on":ACCESS_CHECKED_ON,
  "licence_terms":"Uploader must verify rights and provide source attribution.",
  "attribution":"As declared by uploader.",
  "fields":["timestamp","station","pollutant","value","unit","city","latitude","longitude","source"],
  "units":"As supplied; compatible mass units standardized with original value/unit retained.",
  "geographic_coverage":"Defined by uploaded file.",
  "update_cadence":"As supplied.",
  "known_limitations":"Coverage, provenance and measurement quality depend on the uploader.",
 },
}

def source_registry_report()->dict:
    """Return provider registry with the report generation timestamp."""
    return {"generated_at_utc":datetime.now(UTC).isoformat(),
            "access_checked_on":ACCESS_CHECKED_ON,"sources":DATA_SOURCES}
