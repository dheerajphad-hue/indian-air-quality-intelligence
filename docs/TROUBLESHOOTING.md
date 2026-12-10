# Troubleshooting

## Dashboard will not start

~~~bash
python -m pip install -e ".[dev]"
streamlit run app.py
~~~

Use Python 3.11 or a compatible newer stable version. If dependencies conflict, create a fresh virtual environment and install the project again.

## CSV validation errors

- Required columns are timestamp, station, pollutant and value.
- Use finite numeric values and non-negative concentrations.
- Do not mix timezone-aware and timezone-naive timestamps in one file.
- CO requires an explicit unit.
- Latitude and longitude must be numeric WGS84 values.
- The UI upload limit is 25 MB.

## Units and AQI

Compatible mass units are standardized: PM and most pollutant concentrations use µg/m³; CO uses mg/m³ in the AQI breakpoint table. Original value/unit are retained. Gas ppm/ppb are not converted because the conversion requires molecular weight, temperature and pressure. AQI sub-indices are unavailable when the supplied unit cannot be safely interpreted.

## OpenAQ access

- Set OPENAQ_API_KEY in the environment before launching Streamlit.
- A 401/403 response means the API key is missing, invalid or not authorized.
- The station search is bounded to a limited number of result pages. If the desired station is not found, use its OpenAQ location ID in the direct-ID field.
- A location may have no supported sensors or no hourly observations for the selected date range.
- Upstream flags are retained and excluded from default analysis.
- Location-level licences and provider metadata vary; inspect the Data Sources page before reuse.

## Open-Meteo weather data

- Weather covariates require station latitude and longitude.
- The historical forecast archive may not cover the full date range or every model.
- If weather retrieval fails, disable weather covariates and use pollutant-only models.
- Archived forecast values are model outputs, not reanalysis or station observations.
- The free API terms are for non-commercial use and require attribution.

## Forecast is withheld

A forecast is intentionally withheld if:
- Fewer than 100 valid feature rows are available.
- Train/validation/test partitions are too small.
- The latest observation is more than six hours old.
- The latest 24 hourly pollutant bins are not complete.
- A weather feature is enabled but the next-hour forecast value is unavailable.

Use Model Performance for historical evaluation even when a current forecast is not appropriate.

## Tests and lint

~~~bash
ruff check .
pytest
~~~

Tests use deterministic local fixtures and mocked HTTP responses. They do not need API credentials or live network access.
