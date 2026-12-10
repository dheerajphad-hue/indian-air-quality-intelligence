# Data dictionary

The application uses a long-form observation table: one row per station, pollutant and timestamp.

| Field | Type | Required | Description |
|---|---|---:|---|
| timestamp | ISO-8601 datetime | Yes | Observation/aggregation time. Naive CSV times use the selected timezone; timezone-aware values are converted. |
| station | string | Yes | Station name or stable station identifier. |
| pollutant | string | Yes | Canonical pollutant label: PM2.5, PM10, NO2, SO2, CO, O3, NH3 or PB. |
| value | finite number | Yes | Concentration in the stated unit; negative values are rejected. |
| unit | string | No* | Original concentration unit. Compatible mass units are standardized to µg/m³ (CO to mg/m³); the original unit/value are retained in separate columns. |
| city | string | No | City/locality label. |
| latitude | decimal degrees | No | WGS84 latitude in [-90, 90]. |
| longitude | decimal degrees | No | WGS84 longitude in [-180, 180]. |
| source | string | No | Provider/source label. |
| flagged | boolean | No | Upstream flag indicator; flagged rows remain visible in the raw dataset but are excluded from default analysis. |
| provider | string | No | Upstream data provider (OpenAQ metadata). |
| owner | string | No | Station owner when supplied by OpenAQ. |
| sensor_id | integer | No | OpenAQ sensor identifier. |
| location_id | integer | No | OpenAQ location identifier. |
| license | string | No | Station-specific upstream licence label where available. |
| attribution | string | No | Provider attribution text. |
| original_value | number | Added | Value before compatible mass-unit standardization. |
| original_unit | string | Added | Original unit before standardization. |

*For AQI, use µg/m³ for particulate matter and most gases, and mg/m³ for CO. CO values in ppm/ppb are not converted because a documented temperature/pressure conversion is required.

## Weather covariates

The Open-Meteo adapter returns hourly model-grid values:

| Field | Unit |
|---|---|
| temperature_2m | °C |
| relative_humidity_2m | % |
| dew_point_2m | °C |
| precipitation | mm |
| surface_pressure | hPa |
| wind_speed_10m | m/s |
| wind_direction_10m | degrees |

Weather rows include timestamp, weather_source, weather_attribution, latitude and longitude. These are model-grid forecasts, not co-located station observations.

## Model features

- lag_1, lag_2, lag_3, lag_24: previous pollutant hourly means.
- rolling_mean_6: mean of the six complete preceding hourly bins.
- hour, dayofweek: target timestamp calendar features.
- Weather covariates, when enabled: forecast-issued weather values aligned to the target timestamp.

## Quality and provenance fields

The quality report includes row count, missingness by column, duplicate keys, station/pollutant coverage, date range, hourly missing-bin estimates, coordinate coverage, upstream-flagged rows, source list and extreme IQR candidates. IQR candidates are not automatically deleted.
