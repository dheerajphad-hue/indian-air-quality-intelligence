"""Central registry for external data providers and attribution."""
from __future__ import annotations
from datetime import datetime, timezone

DATA_SOURCES = {
    "openaq": {
        "provider": "OpenAQ", "url": "https://docs.openaq.org/",
        "access_method": "OpenAQ API v3; API key in X-API-Key header",
        "licence": "Per-location upstream licence and attribution; inspect location.licenses",
        "attribution": "Air-quality data via OpenAQ and named upstream provider",
        "coverage": "Only locations and sensors indexed by OpenAQ; not exhaustive for India",
        "cadence": "Provider-dependent; hourly aggregation requested",
        "limitations": "Sensor coverage and upstream measurement quality vary by location",
    },
    "open_meteo_historical_forecast": {
        "provider": "Open-Meteo Historical Forecast API",
        "url": "https://open-meteo.com/en/docs/historical-forecast-api",
        "access_method": "Public HTTPS JSON API; no key for non-commercial use",
        "licence": "CC BY 4.0 data licence; attribution required",
        "attribution": "Weather data by Open-Meteo",
        "coverage": "Global model-grid estimates; historical forecast archive begins around 2021/2022",
        "cadence": "Hourly",
        "limitations": "Model-grid forecast values are not station observations; archive varies by model",
    },
    "open_meteo_forecast": {
        "provider": "Open-Meteo Forecast API", "url": "https://open-meteo.com/en/docs",
        "access_method": "Public HTTPS JSON API; no key for non-commercial use",
        "licence": "CC BY 4.0 data licence; attribution required",
        "attribution": "Weather data by Open-Meteo", "coverage": "Global weather model grid",
        "cadence": "Hourly forecast updates",
        "limitations": "Forecast model estimates, not ground weather station observations",
    },
    "cpcb": {
        "provider": "Central Pollution Control Board", "url": "https://app.cpcbccr.com/ccr_docs",
        "access_method": "Official reference documents and monitoring portal",
        "licence": "Review CPCB portal terms for each dataset before reuse",
        "attribution": "Central Pollution Control Board, Government of India",
        "coverage": "Indian national AQI and CAAQMS documentation",
        "cadence": "Portal and dataset dependent",
        "limitations": "No direct live CPCB measurement API integration is claimed",
    },
    "csv": {
        "provider": "User-supplied CSV", "url": "User-provided source URL or file",
        "access_method": "Streamlit upload",
        "licence": "Uploader must verify and record source rights",
        "attribution": "As declared in uploaded file metadata",
        "coverage": "Defined by the uploaded file", "cadence": "As supplied",
        "limitations": "Provenance and measurement quality depend on the uploader",
    },
}

def source_registry_report() -> dict:
    """Return registry with an access timestamp."""
    return {"generated_at_utc": datetime.now(timezone.utc).isoformat(), "sources": DATA_SOURCES}
