"""Interactive Streamlit application for traceable Indian air-quality analysis."""
from __future__ import annotations
import hashlib
import logging
import os
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from air_quality.aqi import calculate_station_aqi
from air_quality.cleaning import quality_report, resample_station
from air_quality.connectors.csv import CSVProvider
from air_quality.connectors.openaq import OpenAQError, OpenAQProvider
from air_quality.connectors.open_meteo import (
    WeatherAPIError, fetch_current_forecast_weather, fetch_historical_forecast_weather,
)
from air_quality.features import make_features, chronological_split
from air_quality.evaluation import error_slices
from air_quality.explainability import permutation_importance_table, feature_ablation_sensitivity
from air_quality.inference import forecast_next_hour
from air_quality.logging_config import configure_logging
from air_quality.models import evaluate_models
from air_quality.reporting import build_report
from air_quality.schema import DataValidationError
from air_quality.sources import source_registry_report

configure_logging(os.getenv("AIR_QUALITY_LOG_LEVEL", "INFO"))
LOGGER = logging.getLogger("air_quality")
st.set_page_config(page_title="Indian Air Quality Intelligence", page_icon="🌫️", layout="wide")

@st.cache_data(ttl=1800, show_spinner=False)
def cached_historical_weather(lat: float, lon: float, start: date, end: date, timezone: str):
    return fetch_historical_forecast_weather(lat, lon, start, end, timezone)

@st.cache_data(ttl=900, show_spinner=False)
def cached_current_weather(lat: float, lon: float, timezone: str):
    return fetch_current_forecast_weather(lat, lon, timezone, 48)

@st.cache_data(ttl=900, show_spinner=False)
def cached_openaq_search(query: str, key_fingerprint: str):
    return OpenAQProvider().search(query)

@st.cache_data(ttl=300, show_spinner=False)
def cached_openaq_fetch(location_id: int, start_date: date, end_date: date, key_fingerprint: str):
    return OpenAQProvider().fetch(
        location_id=location_id, start_date=start_date, end_date=end_date
    )

def _openaq_key_fingerprint() -> str:
    return hashlib.sha256(os.getenv("OPENAQ_API_KEY", "").encode()).hexdigest()

def _location_label(loc: dict) -> str:
    coords = loc.get("coordinates") or {}
    return "{} · {} · ID {} · ({}, {})".format(
        loc.get("name") or "Unnamed station", loc.get("locality") or "India",
        loc.get("id"), coords.get("latitude"), coords.get("longitude")
    )

st.markdown("""
<style>
.block-container{padding-top:1.7rem;max-width:1480px}
.hero{padding:1.45rem 1.65rem;border-radius:18px;color:white;
background:linear-gradient(115deg,#102a43,#176b87);margin-bottom:1rem}
.hero h1{color:white;margin:0;font-size:clamp(1.7rem,4vw,2.55rem)}
.hero p{color:#d9edf3;margin:.45rem 0 0}
[data-testid="stMetric"]{background:#f4f8fb;padding:12px 14px;border-radius:12px}
</style>
<div class="hero"><h1>Indian Air Quality Intelligence</h1>
<p>Research-grade exploration · Traceable data · Baseline-first forecasting</p></div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.title("Data workspace")
    source_mode = st.radio("Data source", ["CSV upload", "OpenAQ live data"], horizontal=False)
    timezone = st.selectbox("Timezone for uploaded naive timestamps", ["Asia/Kolkata", "UTC"])
    if st.session_state.get("_source_mode") != source_mode:
        st.session_state["_source_mode"] = source_mode
        st.session_state.pop("observations", None)
        st.session_state.pop("provenance", None)
        st.session_state.pop("loaded_digest", None)

if source_mode == "CSV upload":
    upload = st.sidebar.file_uploader("Upload observations CSV", type=["csv"])
    if upload is not None:
        try:
            if upload.size > 25 * 1024 * 1024:
                raise DataValidationError("CSV exceeds the 25 MB upload limit.")
            raw_bytes = upload.getvalue()
            digest = hashlib.sha256(raw_bytes).hexdigest()
            if st.session_state.get("loaded_digest") != digest:
                normalized, metadata = CSVProvider().fetch(
                    payload=raw_bytes, filename=upload.name, timezone=timezone
                )
                st.session_state["observations"] = normalized
                st.session_state["loaded_digest"] = metadata["sha256"]
                st.session_state["provenance"] = metadata
        except (UnicodeDecodeError, pd.errors.ParserError, DataValidationError, ValueError) as exc:
            st.session_state.pop("observations", None)
            st.session_state.pop("provenance", None)
            st.session_state.pop("loaded_digest", None)
            st.sidebar.error(f"Could not load CSV: {exc}")
    else:
        st.session_state.pop("observations", None)
        st.session_state.pop("provenance", None)
        st.session_state.pop("loaded_digest", None)
        st.sidebar.caption("Required: timestamp, station, pollutant, value. Optional: unit, city, latitude, longitude, source.")
else:
    st.sidebar.caption("OpenAQ API v3 requires an API key in OPENAQ_API_KEY.")
    query = st.sidebar.text_input("Search Indian city or station")
    today = date.today()
    start_date = st.sidebar.date_input("Start date", today - timedelta(days=30), key="openaq_start")
    end_date = st.sidebar.date_input("End date", today, key="openaq_end")
    if st.sidebar.button("Find monitoring stations", use_container_width=True):
        try:
            matches = cached_openaq_search(query, _openaq_key_fingerprint())
            st.session_state["openaq_matches"] = matches
            if not matches:
                st.sidebar.warning("No match in the bounded station search. Try another locality or enter a location ID.")
        except (OpenAQError, ValueError) as exc:
            st.sidebar.error(str(exc))
    matches = st.session_state.get("openaq_matches", [])
    if matches:
        selected_idx = st.sidebar.selectbox(
            "Monitoring station", range(len(matches)),
            format_func=lambda i: _location_label(matches[i]),
        )
        chosen_location = matches[selected_idx]
        if st.sidebar.button("Fetch selected station", type="primary", use_container_width=True):
            try:
                with st.spinner("Fetching hourly measurements and station provenance..."):
                    live_data, live_provenance = cached_openaq_fetch(
                        int(chosen_location["id"]), start_date, end_date,
                        _openaq_key_fingerprint()
                    )
                if live_data.empty:
                    st.sidebar.warning("No hourly observations returned for this station/date range.")
                else:
                    st.session_state["observations"] = live_data
                    st.session_state["provenance"] = live_provenance
                    st.session_state["loaded_digest"] = None
            except (OpenAQError, ValueError) as exc:
                st.sidebar.error(str(exc))
    st.sidebar.divider()
    manual_location_id = st.sidebar.number_input("Or enter OpenAQ location ID", min_value=1, value=1, step=1)
    if st.sidebar.button("Fetch location ID", use_container_width=True):
        try:
            with st.spinner("Fetching hourly measurements for location ID..."):
                live_data, live_provenance = cached_openaq_fetch(
                    int(manual_location_id), start_date, end_date, _openaq_key_fingerprint()
                )
            if live_data.empty:
                st.sidebar.warning("No hourly observations returned for this station/date range.")
            else:
                st.session_state["observations"] = live_data
                st.session_state["provenance"] = live_provenance
                st.session_state["loaded_digest"] = None
        except (OpenAQError, ValueError) as exc:
            st.sidebar.error(str(exc))

data = st.session_state.get("observations")
provenance = st.session_state.get("provenance", {})
if data is None or data.empty:
    st.info("Choose CSV upload or connect OpenAQ to load real observations. No synthetic city readings are presented as real data.")
    st.markdown("""
    **CSV schema**

    | Column | Meaning |
    |---|---|
    | timestamp | Observation timestamp; include timezone when known |
    | station | Monitoring station identifier/name |
    | pollutant | PM2.5, PM10, NO2, SO2, CO, O3, NH3 or Pb |
    | value | Numeric concentration |
    | unit | Concentration unit; required for correct AQI interpretation |
    | city, latitude, longitude, source | Optional station and provenance metadata |

    OpenAQ coverage is not exhaustive for India. Its station-level upstream licence and attribution
    are retained in the data-source details. Weather covariates are model-grid forecasts, not station observations.
    """)
    st.stop()

# Keep original rows for provenance/export. Flagged OpenAQ observations are visible but excluded from default analysis.
data = data.copy()
flagged_count = int(data["flagged"].fillna(False).astype(bool).sum()) if "flagged" in data else 0
analysis_data = data[~data["flagged"].fillna(False).astype(bool)].copy() if "flagged" in data else data.copy()
if analysis_data.empty:
    st.error("All returned observations are flagged by the upstream provider; no analysis is performed.")
    st.stop()

st.sidebar.success(f"{len(data):,} observations loaded")
if flagged_count:
    st.sidebar.warning(f"{flagged_count:,} upstream-flagged rows excluded from default analysis")
cities = sorted(analysis_data.city.dropna().astype(str).unique().tolist()) if "city" in analysis_data else []
selected_city = st.sidebar.selectbox("City / locality", ["All"] + cities) if cities else "All"
location_data = analysis_data if selected_city == "All" else analysis_data[analysis_data.city.astype(str) == selected_city]
stations = sorted(location_data.station.dropna().astype(str).unique().tolist())
pollutants = sorted(location_data.pollutant.dropna().astype(str).unique().tolist())
station = st.sidebar.selectbox("Station", stations)
pollutant = st.sidebar.selectbox("Pollutant", pollutants)
selected = location_data[(location_data.station.astype(str) == station) &
                         (location_data.pollutant.astype(str) == pollutant)].copy()
if selected.empty:
    st.warning("No observations for this selection.")
    st.stop()

quality = quality_report(data)
latest = selected.sort_values("timestamp").iloc[-1]
age_hours = max(0.0, (pd.Timestamp.now(tz=latest.timestamp.tz) - latest.timestamp).total_seconds() / 3600)
freshness = "Fresh (≤ 3 h)" if age_hours <= 3 else ("Recent (≤ 24 h)" if age_hours <= 24 else "Stale (> 24 h)")
page = st.sidebar.radio("Navigate", [
    "Overview", "Explore Data", "Forecast", "Model Performance",
    "Explainability", "Data Sources & Methodology", "About / Limitations",
])
report_metrics = []
forecast_report = None
weather_history = None
weather_future = None
weather_used = False
weather_provenance = None

if page in {"Forecast", "Model Performance", "Explainability"}:
    st.sidebar.divider()
    use_weather = st.sidebar.checkbox("Use meteorological forecast covariates", value=False)
    coord_rows = selected.dropna(subset=["latitude", "longitude"]) if {"latitude","longitude"}.issubset(selected.columns) else pd.DataFrame()
    if use_weather and not coord_rows.empty:
        lat, lon = float(coord_rows.iloc[0].latitude), float(coord_rows.iloc[0].longitude)
        start_weather = selected.timestamp.min().date()
        end_weather = selected.timestamp.max().date()
        try:
            if (end_weather - start_weather).days > 365:
                start_weather = end_weather - timedelta(days=365)
                st.info("Weather archive request capped to the most recent 365 days.")
            with st.spinner("Retrieving archived and current weather forecast covariates..."):
                weather_history = cached_historical_weather(lat, lon, start_weather, end_weather, str(latest.timestamp.tz))
                weather_future = cached_current_weather(lat, lon, str(latest.timestamp.tz))
            weather_used = not weather_history.empty and not weather_future.empty
            if weather_used:
                weather_provenance = {
                    "historical_forecast": {
                        "provider": str(weather_history.weather_source.iloc[0]),
                        "retrieved_at_utc": str(weather_history.retrieved_at_utc.iloc[0]),
                        "latitude": lat, "longitude": lon,
                        "start_date": start_weather.isoformat(), "end_date": end_weather.isoformat(),
                        "attribution": str(weather_history.weather_attribution.iloc[0]),
                    },
                    "current_forecast": {
                        "provider": str(weather_future.weather_source.iloc[0]),
                        "retrieved_at_utc": str(weather_future.retrieved_at_utc.iloc[0]),
                        "latitude": lat, "longitude": lon,
                        "attribution": str(weather_future.weather_attribution.iloc[0]),
                    },
                }
                st.sidebar.caption("Open-Meteo archived forecast + live forecast covariates enabled.")
        except (WeatherAPIError, ValueError) as exc:
            weather_history = weather_future = None
            st.sidebar.warning(f"Weather covariates unavailable; pollutant-only model used. {exc}")
    elif use_weather:
        st.sidebar.warning("Station coordinates are missing. Add latitude and longitude to use weather covariates.")

if page == "Overview":
    st.subheader("Station overview")
    hourly_coverage = selected.set_index("timestamp")["value"].resample("1h").mean()
    coverage_pct = 100.0 * hourly_coverage.notna().sum() / max(1, len(hourly_coverage))
    c1,c2,c3,c4,c5,c6 = st.columns(6)
    c1.metric("Latest observation", f"{latest.value:g}", str(latest.unit))
    c2.metric("City / locality", selected_city if selected_city != "All" else (str(latest.city) if pd.notna(latest.city) else "Not supplied"))
    c3.metric("Station", station)
    c4.metric("Pollutant", pollutant)
    c5.metric("Data freshness", freshness)
    c6.metric("Hourly coverage", f"{coverage_pct:.1f}%")
    st.caption(f"Observation timestamp: {latest.timestamp} · Source: {latest.source}")
    st.plotly_chart(px.line(selected.sort_values("timestamp"), x="timestamp", y="value",
        title=f"{pollutant} observations", labels={"timestamp":"Timestamp","value":f"Concentration ({latest.unit})"}),
        use_container_width=True)
    station_aqi = calculate_station_aqi(location_data)
    station_aqi = station_aqi[station_aqi.station.astype(str) == station]
    if not station_aqi.empty:
        latest_aqi = station_aqi.iloc[-1]
        if pd.notna(latest_aqi.aqi):
            st.metric("Derived Indian AQI", int(latest_aqi.aqi), str(latest_aqi.category))
            st.caption(f"Derived from {latest_aqi.n_pollutants} valid pollutant sub-indices at {latest_aqi.timestamp}. This is not an official CPCB bulletin value.")
        else:
            st.info("Composite AQI unavailable: CPCB minimum pollutant coverage is not met for the latest valid window.")
    else:
        st.info("No valid rolling AQI window is available for this station.")
    st.subheader("Data quality")
    st.json(quality)
elif page == "Explore Data":
    st.subheader("Explore observations")
    start = st.date_input("Start date", value=selected.timestamp.min().date())
    end = st.date_input("End date", value=selected.timestamp.max().date())
    if end < start:
        st.error("End date must not be earlier than start date.")
        st.stop()
    filtered = selected[(selected.timestamp.dt.date >= start) & (selected.timestamp.dt.date <= end)]
    if filtered.empty:
        st.info("No observations in this date range.")
    else:
        tab1,tab2,tab3,tab4,tab5 = st.tabs(["Trend & distribution","Seasonality","Station comparison","Geographic coverage","Pollutant relationships"])
        with tab1:
            st.plotly_chart(px.line(filtered,x="timestamp",y="value",
                labels={"timestamp":"Timestamp","value":f"Concentration ({latest.unit})"}),use_container_width=True)
            st.plotly_chart(px.histogram(filtered,x="value",nbins=40,title="Observed value distribution"),use_container_width=True)
            hourly = filtered.set_index("timestamp")["value"].resample("1h").mean()
            st.metric("Missing hourly bins",int(hourly.isna().sum()))
            st.download_button("Download filtered CSV",filtered.to_csv(index=False).encode(),
                file_name="filtered_observations.csv",mime="text/csv")
        with tab2:
            seasonal = filtered.assign(month=filtered.timestamp.dt.month, weekday=filtered.timestamp.dt.day_name())
            monthly = seasonal.groupby("month",as_index=False).value.mean()
            daily = seasonal.assign(day_type=seasonal.timestamp.dt.dayofweek.map(
                lambda d:"Weekend" if d>=5 else "Weekday")).groupby("day_type",as_index=False).value.mean()
            left,right = st.columns(2)
            left.plotly_chart(px.bar(monthly,x="month",y="value",title="Monthly mean",
                labels={"month":"Month","value":f"Mean ({latest.unit})"}),use_container_width=True)
            right.plotly_chart(px.bar(daily,x="day_type",y="value",title="Weekday vs weekend",
                labels={"day_type":"Day type","value":f"Mean ({latest.unit})"}),use_container_width=True)
        with tab3:
            all_station = location_data[(location_data.pollutant.astype(str)==pollutant) &
                (analysis_data.unit.astype(str)==str(latest.unit)) &
                (analysis_data.timestamp.dt.date>=start) & (analysis_data.timestamp.dt.date<=end)]
            station_summary = all_station.groupby("station",as_index=False).agg(
                mean_value=("value","mean"),observations=("value","count"))
            st.plotly_chart(px.bar(station_summary.sort_values("mean_value",ascending=False).head(30),
                x="station",y="mean_value",hover_data=["observations"],title=f"Station comparison · {pollutant}",
                labels={"mean_value":f"Mean concentration ({latest.unit})"}),use_container_width=True)
        with tab4:
            geo = location_data[(location_data.pollutant.astype(str)==pollutant) &
                (analysis_data.unit.astype(str)==str(latest.unit))].dropna(subset=["latitude","longitude"])
            if geo.empty:
                st.info("No station coordinates are present in this dataset.")
            else:
                geo = geo.groupby(["station","latitude","longitude"],as_index=False).value.mean()
                st.plotly_chart(px.scatter_mapbox(geo,lat="latitude",lon="longitude",color="value",
                    hover_name="station",zoom=3,mapbox_style="open-street-map",
                    title=f"Station geography · {pollutant}"),use_container_width=True)
        with tab5:
            same_station = location_data[location_data.station.astype(str)==station]
            pivot = same_station.pivot_table(index="timestamp",columns="pollutant",values="value",aggfunc="mean")
            correlation = pivot.corr(min_periods=10)
            if correlation.shape[0] < 2:
                st.info("At least two pollutants with ten aligned observations each are required for a correlation view.")
            else:
                st.plotly_chart(px.imshow(correlation,text_auto=".2f",zmin=-1,zmax=1,
                    color_continuous_scale="RdBu_r",aspect="auto",
                    title=f"Pollutant correlation · {station}"),use_container_width=True)
                st.caption("Pearson correlation across aligned timestamps; correlation does not establish causation.")
elif page in {"Forecast","Model Performance","Explainability"}:
    st.subheader(page)
    series = resample_station(location_data,station,pollutant)
    model_weather = weather_history if weather_used else None
    x,y = make_features(series,model_weather)
    if len(x) < 100:
        st.warning(f"Insufficient data: {len(x)} valid feature rows; at least 100 are required for this evaluation.")
    else:
        try:
            xt,yt,xv,yv,xs,ys = chronological_split(x,y)
            results = evaluate_models(xt,yt,xv,yv,xs,ys)
            report_metrics = [{
                "name":r.name,"validation_mae":r.validation_mae,"test_mae":r.mae,
                "test_rmse":r.rmse,"test_mase":r.mase,"test_rows":r.n_test,
                "beats_persistence_on_validation":r.beats_persistence,
            } for r in results]
        except ValueError as exc:
            st.warning(str(exc))
            results = []
        if page == "Forecast":
            st.warning("Forecasts are research estimates, not official public-health alerts.")
            if age_hours > 6:
                st.warning("Forecast withheld: the latest observation is more than six hours old. Use Model Performance for historical evaluation.")
            elif not results:
                st.warning("Forecast withheld: insufficient train, validation or test history.")
            else:
                try:
                    forecast_report = forecast_next_hour(
                        series, model_weather,
                        weather_future if weather_used else None,
                    )
                except Exception as exc:
                    LOGGER.exception("Forecast inference failed")
                    forecast_report = None
                    st.warning(f"Forecast withheld after an inference error: {exc}")
                if forecast_report is None:
                    st.info("No defensible next-hour estimate could be produced from the available data.")
                else:
                    st.metric("Next-hour estimate",f"{forecast_report['value']:.2f}",str(latest.unit))
                    st.write(f"Forecast valid for: {forecast_report['timestamp']} · Horizon: 1 hour")
                    st.write(f"Model: {forecast_report['model']} · Validation MAE: {forecast_report['validation_mae']:.3f}")
                    st.caption(f"Training window: {forecast_report['training_start']} to {forecast_report['training_end']} · {forecast_report['training_rows']} rows · Project version {forecast_report['project_version']}")
                    if forecast_report["lower"] is not None:
                        st.caption(f"Empirical residual band: {forecast_report['lower']:.2f}–{forecast_report['upper']:.2f} {latest.unit}. {forecast_report['uncertainty']}.")
                    else:
                        st.caption(f"Uncertainty: {forecast_report['uncertainty']}.")
                    if not forecast_report["beats_persistence"]:
                        st.info("No ML model beat persistence on validation; a simple baseline was selected.")
                    context = selected.sort_values("timestamp").tail(72)
                    forecast_point = pd.DataFrame([{"timestamp":forecast_report["timestamp"],"value":forecast_report["value"],"kind":"Forecast"}])
                    history_points = context[["timestamp","value"]].assign(kind="Observed")
                    chart = pd.concat([history_points,forecast_point],ignore_index=True)
                    st.plotly_chart(px.line(chart,x="timestamp",y="value",color="kind",
                        labels={"timestamp":"Timestamp","value":f"Concentration ({latest.unit})","kind":"Series"},
                        title="Recent observations and next-hour estimate"),use_container_width=True)
        elif page == "Model Performance":
            if not results:
                st.info("Insufficient data for measured model comparisons.")
            else:
                metrics = pd.DataFrame([{
                    "Model":r.name,"Validation MAE":r.validation_mae,"Test MAE":r.mae,
                    "Test RMSE":r.rmse,"Test MASE":r.mase,"Test rows":r.n_test,
                    "Validation beats persistence":r.beats_persistence,
                } for r in results])
                st.dataframe(metrics,use_container_width=True)
                selected_model = min(results,key=lambda r:r.validation_mae)
                st.caption(f"Selected on validation only: {selected_model.name}. Test metrics are held out and are not used for selection.")
                residuals = pd.DataFrame({"residual":selected_model.residuals,"prediction":selected_model.predictions})
                left,right = st.columns(2)
                left.plotly_chart(px.scatter(residuals,x="prediction",y="residual",title="Held-out residuals",
                    labels={"prediction":"Predicted concentration","residual":"Observed − predicted"}),use_container_width=True)
                right.plotly_chart(px.histogram(residuals,x="residual",title="Residual distribution"),use_container_width=True)
                slices = error_slices(xs.index,ys,selected_model.predictions)
                st.subheader("Temporal error slices")
                slice_tabs = st.tabs(["Hour of day","Month","Weekday"])
                for slice_tab, key, label in zip(slice_tabs,["hour","month","weekday"],["Hour","Month","Weekday"]):
                    with slice_tab:
                        st.plotly_chart(px.bar(slices[key],x=key,y="mae",title=f"Mean absolute error by {label.lower()}"),
                            use_container_width=True)
                st.write("Split design: chronological 70% train, 15% validation, 15% test. Model choice is based on validation MAE; test data is reserved for final reporting.")
        else:
            if not results:
                st.info("No explainability result is available because the data volume is insufficient.")
            else:
                selected_model = min(results, key=lambda r:r.validation_mae)
                st.write(f"Model selected using validation MAE: **{selected_model.name}**")
                st.caption("Permutation importance is calculated on the held-out test slice for interpretation only. It does not change model selection.")
                if selected_model.name in {"Persistence baseline","Seasonal-naive (24 h)"}:
                    st.info("The selected model is a transparent baseline rule and has no fitted feature-importance artifact.")
                else:
                    x_fit = pd.concat([xt,xv])
                    y_fit = pd.concat([yt,yv])
                    importance = permutation_importance_table(
                        selected_model.name,x_fit,y_fit,xs,ys,repeats=8
                    )
                    if not importance.empty:
                        st.plotly_chart(px.bar(importance.head(12).sort_values("mae_increase"),
                            x="mae_increase",y="feature",orientation="h",
                            error_x="std",title="Permutation importance (increase in test MAE)",
                            labels={"mae_increase":"MAE increase","feature":"Feature"}),
                            use_container_width=True)
                    local = feature_ablation_sensitivity(
                        selected_model.name,x_fit,y_fit,xs.iloc[[-1]]
                    )
                    st.subheader("Local feature-ablation sensitivity")
                    st.dataframe(local,use_container_width=True)
                    st.caption("Each feature is replaced by its training median, one at a time. The prediction change is a local model sensitivity diagnostic, not SHAP and not a causal effect.")
elif page == "Data Sources & Methodology":
    st.subheader("Data sources and provenance")
    st.json(provenance)
    if weather_provenance:
        st.subheader("Weather covariate provenance")
        st.json(weather_provenance)
    st.dataframe(pd.DataFrame(source_registry_report()["sources"]).T,use_container_width=True)
    st.markdown("""
**OpenAQ:** station and hourly sensor data via API v3. Each station's upstream provider,
licence and attribution are included in the retrieved metadata. OpenAQ coverage is not
the complete Indian monitoring network.

**Open-Meteo:** archived forecast weather is used as a historical forecast covariate;
live forecast weather is used for next-hour inference. Weather values are model-grid
estimates, not co-located instrument observations. Attribution: Weather data by Open-Meteo.

**CPCB:** the National AQI method uses pollutant-specific averaging windows, pollutant
sub-indices, and a composite only when at least three pollutant sub-indices are valid,
including PM2.5 or PM10. At least 16 hourly readings are required for the 24-hour
sub-index window. This app derives a research value; it is not the CPCB official bulletin.
""")
    st.markdown("References: [CPCB AQI methodology](https://www.airquality.cpcb.gov.in/ccr_docs/How_AQI_Calculated.pdf) · [OpenAQ API](https://docs.openaq.org/) · [Open-Meteo](https://open-meteo.com/en/docs)")
elif page == "About / Limitations":
    st.subheader("About and limitations")
    st.write("Educational/research decision-support software. Not an official public-health alert system, regulatory instrument, or medical advice.")
    st.write("OpenAQ coverage and upstream quality vary by station. Open-Meteo weather values are model-grid estimates. Neither is a substitute for calibrated local instruments.")
    st.write("AQI is derived only from valid averaging windows and pollutant coverage. It may differ from CPCB's official value because the app does not reproduce all station-level validation and operational processing.")
    st.write("Forecasting uses a one-hour horizon only. Residual bands are empirical validation residual ranges, not calibrated prediction intervals.")
    st.write("Feature importance describes model reliance, not causal relationships. Performance may not generalize across cities, seasons, stations or instruments.")

st.divider()
st.caption("Data provenance and timestamps are retained in exports. Verify official guidance with CPCB.")
report = build_report(
    quality, station, pollutant, report_metrics,
    provenance=provenance,
    forecast=forecast_report,
    filters={"page":page,"station":station,"pollutant":pollutant,
             "start":selected.timestamp.min(),"end":selected.timestamp.max(),
             "city":selected_city,"weather_covariates_used":weather_used},
    source_registry=source_registry_report()["sources"],
    weather_provenance=weather_provenance,
)
st.download_button("Download analysis report (JSON)",report,file_name="air_quality_analysis_report.json",mime="application/json")
