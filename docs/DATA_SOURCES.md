# Data sources, access and licensing register

Access and documentation checked on 10 December 2026. The machine-readable registry in src/air_quality/sources.py records the provider URL, access method, access-check date, licence/terms, attribution, fields, units, geographic coverage, cadence and limitations. Confirm current terms before redistributing data or deploying a public service.

| Provider | Role | Endpoint / access | Licence and attribution | Coverage and limitations |
|---|---|---|---|---|
| OpenAQ API v3 | Station metadata, sensors and hourly air-quality observations | https://api.openaq.org/v3; API key required in X-API-Key header | Licence and attribution are station/upstream-specific. Inspect location.licenses and provider metadata for every selected station. | Only stations indexed by OpenAQ; not a complete Indian monitoring inventory. Sensor coverage and quality vary. |
| Open-Meteo Historical Forecast API | Archived weather forecast covariates for historical backtesting | https://historical-forecast-api.open-meteo.com/v1/forecast | Data CC BY 4.0; display attribution: Weather data by Open-Meteo. Non-commercial use under the free API terms. | Global model grid; archive begins around 2021/2022 depending model. Values are forecasts, not station observations. |
| Open-Meteo Forecast API | Current hourly weather forecast covariates for inference | https://api.open-meteo.com/v1/forecast | Data CC BY 4.0; display attribution: Weather data by Open-Meteo. Non-commercial use under the free API terms. | Global model grid. Forecasts are model estimates, not observations. |
| CPCB | Official Indian AQI methodology and reference material | https://app.cpcbccr.com/ccr_docs and https://www.airquality.cpcb.gov.in/ccr_docs/How_AQI_Calculated.pdf | Follow CPCB portal/data terms and attribution requirements. | This application references the method but does not claim a live CPCB measurement feed. |
| User-supplied CSV | First-class fallback for observations | Streamlit upload | Uploader must verify rights, retain source citation and provide attribution. | Dataset coverage, units and quality depend on the file. |

## OpenAQ API implementation

The connector calls the documented v3 locations resource, retrieves the selected location's sensor metadata, then requests hourly means for each supported pollutant sensor. It uses bounded pagination and retry/backoff. It retains station provider, owner, license, attribution, sensor/location IDs and upstream flag indicators. API keys are never stored in source control.

OpenAQ API documentation:
- https://docs.openaq.org/
- https://docs.openaq.org/resources/locations
- https://docs.openaq.org/resources/measurements
- https://docs.openaq.org/using-the-api/api-key
- https://docs.openaq.org/using-the-api/rate-limits

## Open-Meteo API implementation

Historical forecast weather is requested for the station coordinates and observed date range. Current forecast weather is requested for the next-hour inference time. The app uses cache TTLs and retry/backoff; no key is required for non-commercial use under the free API terms.

Open-Meteo documentation:
- https://open-meteo.com/en/docs/historical-forecast-api
- https://open-meteo.com/en/docs
- https://open-meteo.com/en/features#terms
- https://creativecommons.org/licenses/by/4.0/

## Before publishing any data

Record the provider, exact endpoint, retrieval date, query parameters, station IDs, pollutant parameters, upstream licence, attribution, original units, timezone, sampling frequency and SHA-256 checksum. Do not commit restricted data, credentials or personal information. Never treat model-grid weather as station measurement data.
