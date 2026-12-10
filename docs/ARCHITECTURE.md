# Architecture and data flow

~~~mermaid
flowchart TD
    A[CSV upload] --> B[CSV provider adapter]
    C[OpenAQ API v3] --> D[OpenAQ provider adapter]
    B --> E[Schema, timezone and unit validation]
    D --> E
    E --> F[Raw and processed local storage]
    E --> G[Quality diagnostics and provenance]
    G --> H[Exploratory analysis]
    G --> I[Rolling Indian AQI derivation]
    E --> J[Station and pollutant hourly series]
    K[Open-Meteo archived forecast] --> L[Forecast-time weather features]
    J --> M[Leakage-safe lag and calendar features]
    L --> M
    M --> N[Chronological train / validation / test]
    N --> O[Persistence and seasonal-naive baselines]
    N --> P[Ridge, Random Forest, Gradient Boosting]
    O --> Q[Validation model selection]
    P --> Q
    Q --> R[Held-out test metrics and residual analysis]
    Q --> S[One-hour inference gate]
    T[Open-Meteo current forecast] --> S
    H --> U[Streamlit dashboard]
    I --> U
    R --> U
    S --> U
    G --> V[JSON report and CSV export]
    R --> V
    S --> V
~~~

## Design decisions

- Provider-specific HTTP logic is isolated from normalization and the UI.
- CSV and OpenAQ implement the common observation-provider fetch contract.
- Weather data are separate covariates with their own provider and attribution metadata.
- Raw user CSV bytes are retained unchanged; normalized data and provenance sidecars are stored separately. OpenAQ raw API payloads are not retained because upstream station licences differ.
- The modelling unit is one station and one pollutant per evaluation. This avoids pooling incompatible station regimes by default.
- Model selection uses validation MAE; the test set is reserved for final evaluation.
- Forecasting is restricted to a one-hour horizon and withheld for stale observations, insufficient history or missing required weather features.

## Runtime storage

- data/raw/: unchanged user-uploaded CSV copies.
- data/processed/: normalized observation CSVs and JSON provenance sidecars.
- artifacts/: CLI experiment JSON and selected model artifact.

These runtime folders are ignored by Git. Store them securely and follow the source dataset's licence.
