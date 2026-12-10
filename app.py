"""Streamlit application entry point."""
from __future__ import annotations
import io
import logging
import os
import pandas as pd
import plotly.express as px
import streamlit as st
from air_quality.cleaning import quality_report, resample_station
from air_quality.features import make_features, chronological_split
from air_quality.models import evaluate_models
from air_quality.inference import forecast_next_hour
from air_quality.reporting import build_report
from air_quality.schema import DataValidationError, normalize_observations

logging.basicConfig(level=os.getenv("AIR_QUALITY_LOG_LEVEL","INFO"))
st.set_page_config(page_title="Indian Air Quality Intelligence",page_icon="🌫️",layout="wide")
st.markdown("""
<style>
.block-container{padding-top:2rem;max-width:1440px}
.hero{padding:1.4rem 1.6rem;border-radius:16px;color:white;background:linear-gradient(115deg,#102a43,#176b87);margin-bottom:1.2rem}
.hero h1{color:white;margin:0;font-size:clamp(1.7rem,4vw,2.6rem)}
.hero p{color:#d9edf3;margin:.45rem 0 0}
</style>
<div class="hero"><h1>Indian Air Quality Intelligence</h1>
<p>Explore monitoring data. Evaluate forecasts. Understand uncertainty.</p></div>
""",unsafe_allow_html=True)
with st.sidebar:
    st.title("Workspace")
    upload=st.file_uploader("Upload observations CSV",type=["csv"])
    timezone=st.selectbox("Timezone for naive timestamps",["Asia/Kolkata","UTC"])
if upload is None:
    st.info("Upload a monitoring CSV to begin. No fabricated or synthetic city readings are bundled.")
    st.markdown("""
**Required columns:** timestamp, station, pollutant, value

**Optional columns:** unit, city, latitude, longitude, source

Use pollutant labels such as PM2.5, PM10, NO2, SO2, CO, O3, NH3 and Pb.
Use consistent units per pollutant. Supported mass units are µg/m³ and mg/m³.
Convert gas ppm/ppb externally using documented temperature and pressure.
""")
    st.stop()
try:
    if upload.size>25*1024*1024:
        st.error("CSV exceeds the 25 MB upload limit."); st.stop()
    raw=pd.read_csv(io.BytesIO(upload.getvalue()))
    data=normalize_observations(raw,timezone=timezone)
except (UnicodeDecodeError,pd.errors.ParserError,DataValidationError,ValueError) as exc:
    st.error(f"Could not load this file: {exc}"); st.stop()

st.sidebar.success(f"Loaded {len(data):,} normalized observations")
stations=sorted(data.station.dropna().unique().tolist())
pollutants=sorted(data.pollutant.dropna().unique().tolist())
station=st.sidebar.selectbox("Station",stations)
pollutant=st.sidebar.selectbox("Pollutant",pollutants)
selected=data[(data.station==station)&(data.pollutant==pollutant)].copy()
if selected.empty:
    st.warning("No observations for this selection."); st.stop()
quality=quality_report(data)
latest=selected.iloc[-1]
age_hours=(pd.Timestamp.now(tz=latest.timestamp.tz)-latest.timestamp).total_seconds()/3600
freshness="Fresh (≤ 3 h)" if age_hours<=3 else ("Recent (≤ 24 h)" if age_hours<=24 else "Stale (> 24 h)")
page=st.sidebar.radio("Navigate",["Overview","Explore Data","Forecast","Model Performance","Explainability","Data Sources & Methodology","About / Limitations"])
report_metrics=[]

if page=="Overview":
    st.subheader("Overview")
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Latest value",f"{latest.value:g}",str(latest.unit))
    c2.metric("Station",station); c3.metric("Pollutant",pollutant); c4.metric("Data freshness",freshness)
    st.caption(f"Observation timestamp: {latest.timestamp} · Source: {latest.source}")
    st.plotly_chart(px.line(selected,x="timestamp",y="value",title=f"{pollutant} observations",
        labels={"timestamp":"Timestamp","value":f"Concentration ({latest.unit})"}),use_container_width=True)
    st.json(quality)
elif page=="Explore Data":
    st.subheader("Explore observations")
    start=st.date_input("Start date",value=selected.timestamp.min().date())
    end=st.date_input("End date",value=selected.timestamp.max().date())
    filtered=selected[(selected.timestamp.dt.date>=start)&(selected.timestamp.dt.date<=end)]
    st.plotly_chart(px.line(filtered,x="timestamp",y="value",labels={"timestamp":"Timestamp","value":f"Concentration ({latest.unit})"}),use_container_width=True)
    left,right=st.columns(2)
    left.plotly_chart(px.histogram(filtered,x="value",nbins=40,title="Value distribution"),use_container_width=True)
    missing=int(selected.set_index("timestamp")["value"].asfreq("1h").isna().sum())
    right.metric("Missing hourly bins",missing)
    st.download_button("Download filtered CSV",filtered.to_csv(index=False).encode(),
        file_name="filtered_observations.csv",mime="text/csv")
elif page in ("Forecast","Model Performance","Explainability"):
    series=resample_station(data,station,pollutant)
    x,y=make_features(series)
    if len(x)<100:
        st.warning(f"Insufficient data: {len(x)} valid feature rows; at least 100 are required.")
    else:
        try:
            xt,yt,xv,yv,xs,ys=chronological_split(x,y)
            results=evaluate_models(pd.concat([xt,xv]),pd.concat([yt,yv]),xs,ys)
            report_metrics=[{"name":r.name,"mae":r.mae,"rmse":r.rmse,"n_test":r.n_test,"beats_persistence":r.beats_persistence} for r in results]
        except ValueError as exc:
            st.warning(str(exc)); results=[]
        if page=="Forecast":
            st.warning("Forecasts are estimates for research and exploration, not official public-health alerts.")
            forecast=forecast_next_hour(series)
            if forecast is None:
                st.warning("Forecast withheld: insufficient training history or a gap in the latest 24 hourly bins.")
            else:
                st.metric("Next-hour estimate","{:.2f}".format(forecast["value"]),str(latest.unit))
                st.write("Forecast timestamp: {}".format(forecast["timestamp"]))
                st.write("Selected model: {}".format(forecast["model"]))
                st.write("Held-out MAE: {:.3f} · Test rows: {}".format(forecast["test_mae"],forecast["test_rows"]))
                if not forecast["ml_improved"]:
                    st.info("Machine-learning candidates did not beat persistence; this estimate uses the persistence baseline.")
                st.caption("Uncertainty: {}. Only a one-hour horizon is implemented.".format(forecast["uncertainty"]))
                st.plotly_chart(px.line(selected.tail(72),x="timestamp",y="value",title="Recent observations",
                    labels={"timestamp":"Timestamp","value":f"Concentration ({latest.unit})"}),use_container_width=True)
        elif page=="Model Performance":
            if results:
                metrics=pd.DataFrame([{"Model":r.name,"MAE":r.mae,"RMSE":r.rmse,"Test rows":r.n_test,
                    "Beats persistence":r.beats_persistence} for r in results])
                st.dataframe(metrics,use_container_width=True)
                best=min(results,key=lambda r:r.mae)
                st.caption(f"Lowest test MAE: {best.name}. Scores apply only to this held-out chronological test set.")
            else: st.warning("Insufficient data for a measured model comparison.")
        else:
            st.info("Permutation/SHAP explanations are not shown because this release does not generate persisted explanation artifacts. Feature importance is not causal proof.")
elif page=="Data Sources & Methodology":
    st.subheader("Data provenance")
    st.markdown("""
- Primary workflow: user-supplied CSV; source field is retained.
- Optional provider adapter: OpenAQ API v3 location metadata. Requires a user-supplied API key; it does not fetch pollutant measurements.
- Naive timestamps use the selected timezone (default Asia/Kolkata); aware timestamps are converted.
- Duplicate station/pollutant/timestamp keys retain the last input row. Gaps are not interpolated.
- Forecast features use lagged values and shifted rolling averages with chronological evaluation.
""")
    st.markdown("References: [CPCB](https://cpcb.nic.in/) · [OpenAQ API documentation](https://docs.openaq.org/)")
elif page=="About / Limitations":
    st.subheader("About and limitations")
    st.write("Educational/research decision-support software. Not an official public-health alert system, regulatory instrument, or medical advice.")
    st.write("Station representativeness, instrument calibration, missingness, unit consistency and changes in monitoring practice can materially affect conclusions.")
    st.write("Forecasting is deliberately gated; unsupported horizons are not invented.")
st.divider()
st.caption("Data shown only from the uploaded file. Verify official guidance with CPCB.")
report=build_report(quality,station,pollutant,report_metrics)
st.download_button("Download analysis report (JSON)",report,file_name="air_quality_analysis_report.json",mime="application/json")
