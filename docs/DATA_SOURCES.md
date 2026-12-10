# Data sources, access and licensing register

| Provider | Role in this release | Access | Terms and limitations |
|---|---|---|---|
| User-supplied CSV | Primary observation input | Streamlit upload | Uploader must verify rights, provenance and units. |
| OpenAQ API v3 | Optional location metadata adapter only | API key via OPENAQ_API_KEY; https://docs.openaq.org/ | Review current terms and attribution. No measurements are ingested by this adapter. |
| CPCB | Official Indian AQI and monitoring reference | https://cpcb.nic.in/ | Follow CPCB terms. This app does not scrape CPCB or claim a live CPCB feed. |

## Before publishing a dataset
Record provider, exact endpoint, retrieval date, query parameters, terms/licence, attribution,
station IDs, pollutant, original units, timezone, sampling frequency and SHA-256 checksum.
Keep raw files unchanged when permitted. Do not commit restricted data or credentials.

## OpenAQ integration boundary
The connector verifies access to the OpenAQ v3 locations endpoint and handles API-key
requirements. It is intentionally not described as measurement ingestion. Implement and
test measurement endpoint pagination and field mapping against the current API schema
before enabling a live measurement dashboard.
