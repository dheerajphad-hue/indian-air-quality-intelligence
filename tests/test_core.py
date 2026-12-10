"""Offline unit and integration tests for the core project workflow."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from air_quality.aqi import aqi_category, calculate_station_aqi, sub_index
from air_quality.cleaning import quality_report, resample_station
from air_quality.connectors import open_meteo, openaq
from air_quality.connectors.base import ObservationProvider
from air_quality.connectors.csv import CSVProvider
from air_quality.connectors.openaq import OpenAQProvider
from air_quality.experiment import run_experiment
from air_quality.features import make_features, make_next_hour_features, chronological_split
from air_quality.reporting import build_report
from air_quality.sources import source_registry_report
from air_quality.schema import DataValidationError, normalize_observations, convert_to_ugm3

def test_normalize_timezone_and_deduplicate():
    frame=pd.DataFrame({"timestamp":["2025-01-01 00:00","2025-01-01 00:00"],
      "station":["S1","S1"],"pollutant":["pm25","PM2.5"],"value":[10,12]})
    result=normalize_observations(frame)
    assert len(result)==1
    assert str(result.timestamp.dt.tz)=="Asia/Kolkata"
    assert result.value.iloc[0]==12

def test_timezone_aware_conversion_and_mixed_rejection():
    frame=pd.DataFrame({"timestamp":["2025-01-01T00:00:00Z"],"station":["S1"],"pollutant":["PM2.5"],"value":[10]})
    result=normalize_observations(frame)
    assert str(result.timestamp.dt.tz)=="Asia/Kolkata"
    mixed=frame.copy()
    mixed.loc[1]=["2025-01-01 01:00","S1","PM2.5",11]
    with pytest.raises(DataValidationError):
        normalize_observations(mixed)

def test_reject_negative_missing_and_nonfinite_values():
    with pytest.raises(DataValidationError):
        normalize_observations(pd.DataFrame({"timestamp":["2025-01-01"]}))
    base={"timestamp":["2025-01-01"],"station":["x"],"pollutant":["PM2.5"],"value":[-1]}
    with pytest.raises(DataValidationError):
        normalize_observations(pd.DataFrame(base))
    base["value"]=[np.inf]
    with pytest.raises(DataValidationError):
        normalize_observations(pd.DataFrame(base))

def test_mass_units_are_standardized_but_originals_are_retained():
    frame=pd.DataFrame({"timestamp":["2025-01-01","2025-01-01"],
        "station":["S1","S1"],"pollutant":["PM2.5","CO"],
        "value":[0.1,1000],"unit":["mg/m³","µg/m³"]})
    result=normalize_observations(frame)
    pm=result[result.pollutant=="PM2.5"].iloc[0]
    co=result[result.pollutant=="CO"].iloc[0]
    assert pm.value==100 and pm.unit=="µg/m³"
    assert pm.original_value==0.1 and pm.original_unit=="mg/m³"
    assert co.value==1 and co.unit=="mg/m³"

def test_co_requires_explicit_unit():
    frame=pd.DataFrame({"timestamp":["2025-01-01"],"station":["S1"],"pollutant":["CO"],"value":[1.2]})
    with pytest.raises(DataValidationError):
        normalize_observations(frame)
    frame["unit"]="mg/m³"
    assert normalize_observations(frame).unit.iloc[0]=="mg/m³"

def test_unit_conversion():
    assert convert_to_ugm3(pd.Series([0.1]),"PM2.5","mg/m³").iloc[0]==100

def test_aqi_breakpoints_and_categories():
    assert sub_index("PM2.5",30)==50
    assert sub_index("PM2.5",60)==100
    assert sub_index("PM2.5",30.5)==51
    assert sub_index("CO",1.05)==51
    assert sub_index("PM10",700)==500
    assert sub_index("unknown",10) is None
    assert aqi_category(175)=="Moderate"

def test_composite_aqi_requires_three_pollutants_and_particulate():
    idx=pd.date_range("2025-01-01",periods=24,freq="h",tz="Asia/Kolkata")
    rows=[]
    for pollutant,value in [("PM2.5",35),("PM10",70),("NO2",45)]:
        rows.extend({"timestamp":t,"station":"S1","pollutant":pollutant,
                     "value":value,"unit":"µg/m³"} for t in idx)
    result=calculate_station_aqi(pd.DataFrame(rows))
    assert not result.empty
    last=result.iloc[-1]
    assert pd.notna(last.aqi)
    assert last.n_pollutants==3
    assert last.dominant_pollutant in {"PM2.5","PM10","NO2"}
    insufficient=calculate_station_aqi(pd.DataFrame(rows)[lambda d:d.pollutant!="NO2"])
    assert insufficient.aqi.isna().all()

def test_aqi_rejects_incomplete_24_hour_window():
    idx=pd.date_range("2025-01-01",periods=15,freq="h",tz="Asia/Kolkata")
    frame=pd.DataFrame({"timestamp":idx,"station":"S1","pollutant":"PM2.5",
                        "value":20,"unit":"µg/m³"})
    result=calculate_station_aqi(frame)
    assert result.empty

def test_aqi_8_hour_gas_uses_valid_hourly_coverage():
    idx=pd.date_range("2025-01-01",periods=24,freq="h",tz="Asia/Kolkata")
    frame=pd.DataFrame({"timestamp":idx,"station":"S1","pollutant":"CO",
                        "value":1.0,"unit":"mg/m³"})
    result=calculate_station_aqi(frame)
    assert not result.empty
    assert result.iloc[-1].n_pollutants==1
    incomplete=calculate_station_aqi(frame.iloc[:8])
    assert incomplete.empty

def test_features_use_only_past_values():
    idx=pd.date_range("2025-01-01",periods=80,freq="h",tz="Asia/Kolkata")
    series=pd.Series(np.arange(80,dtype=float),index=idx)
    x,_=make_features(series)
    first=x.index[0]
    assert x.loc[first,"lag_1"]==series.loc[first-pd.Timedelta(hours=1)]
    assert x.loc[first,"rolling_mean_6"]==series.loc[first-pd.Timedelta(hours=6):first-pd.Timedelta(hours=1)].mean()
    changed=series.copy()
    changed.iloc[50]=99999
    x2,_=make_features(changed)
    assert x2.loc[idx[51],"lag_1"]!=x.loc[idx[51],"lag_1"]
    assert x2.loc[idx[50],"lag_1"]==x.loc[idx[50],"lag_1"]

def test_next_hour_weather_feature_is_aligned_to_target_time():
    idx=pd.date_range("2025-01-01",periods=48,freq="h",tz="Asia/Kolkata")
    series=pd.Series(np.arange(48,dtype=float),index=idx)
    weather=pd.DataFrame({"timestamp":list(idx)+[idx[-1]+pd.Timedelta(hours=1)],
                          "temperature_2m":list(np.ones(48)*20)+[31.5]})
    row=make_next_hour_features(series,weather)
    assert row.index[0]==idx[-1]+pd.Timedelta(hours=1)
    assert row.iloc[0]["temperature_2m"]==31.5
    with pytest.raises(ValueError):
        make_next_hour_features(series,weather.iloc[:-1])

def test_chronological_split_order():
    idx=pd.date_range("2025-01-01",periods=200,freq="h",tz="UTC")
    x=pd.DataFrame({"lag_1":np.arange(200)},index=idx)
    y=pd.Series(np.arange(200),index=idx)
    xt,yt,xv,yv,xs,ys=chronological_split(x,y)
    assert xt.index.max()<xv.index.min()<xs.index.min()
    assert len(yt)+len(yv)+len(ys)==200

def test_quality_report_and_resampling_preserve_gaps():
    idx=pd.date_range("2025-01-01",periods=4,freq="h",tz="Asia/Kolkata")
    frame=pd.DataFrame({"timestamp":[idx[0],idx[1],idx[3]],"station":"S1",
                        "pollutant":"PM2.5","value":[10,12,14],"unit":"µg/m³",
                        "latitude":18.5,"longitude":73.8,"source":"fixture"})
    normalized=normalize_observations(frame)
    series=resample_station(normalized,"S1","PM2.5")
    assert pd.isna(series.loc[idx[2]])
    report=quality_report(normalized)
    assert report["rows"]==3
    assert report["coordinate_rows"]==3
    assert report["hourly_coverage"][0]["missing_hourly_bins"]==1

def test_openaq_hourly_adapter_maps_metadata_and_flags(monkeypatch):
    location={"id":7,"name":"Example station","locality":"Pune","timezone":"Asia/Kolkata",
      "coordinates":{"latitude":18.5,"longitude":73.8},"provider":{"name":"Provider"},
      "owner":{"name":"Owner"},"licenses":[{"name":"Example licence"}],
      "sensors":[{"id":99,"parameter":{"name":"pm25","units":"µg/m³"}}]}
    def fake_request(path,params=None):
        if path=="/locations/7":
            return {"results":[location]}
        if path=="/sensors/99/hours":
            return {"results":[{"value":22.0,"parameter":{"units":"µg/m³"},
              "period":{"datetimeFrom":{"utc":"2025-01-01T00:00:00Z"}},
              "flagInfo":{"hasFlags":True}}]}
        raise AssertionError(path)
    monkeypatch.setattr(openaq,"_request",fake_request)
    frame,meta=openaq.fetch_location_hourly(7,date(2025,1,1),date(2025,1,2))
    assert len(frame)==1
    assert frame.iloc[0].pollutant=="PM2.5"
    assert bool(frame.iloc[0].flagged)
    assert meta["location_id"]==7
    assert meta["licenses"][0]["name"]=="Example licence"

def test_open_meteo_response_normalization(monkeypatch):
    payload={"timezone":"Asia/Kolkata","hourly":{"time":["2025-01-01T00:00","2025-01-01T01:00"],
      "temperature_2m":[20,21],"relative_humidity_2m":[60,61]}}
    monkeypatch.setattr(open_meteo,"_get_json",lambda url,params:payload)
    frame=open_meteo.fetch_historical_forecast_weather(
        18.5,73.8,date(2025,1,1),date(2025,1,1)
    )
    assert len(frame)==2
    assert str(frame.timestamp.dt.tz)=="Asia/Kolkata"
    assert frame.weather_source.iloc[0]=="Open-Meteo Historical Forecast API"

def test_report_export_contains_provenance_and_forecast():
    payload=json.loads(build_report({"rows":10},"S1","PM2.5",[],
      provenance={"sha256":"abc"},forecast={"value":12},filters={"station":"S1"}))
    assert payload["data_provenance"]["sha256"]=="abc"
    assert payload["forecast"]["value"]==12
    assert payload["filters"]["station"]=="S1"

def test_end_to_end_csv_experiment_is_reproducible(tmp_path):
    idx=pd.date_range("2025-01-01",periods=240,freq="h")
    values=30+5*np.sin(np.arange(240)*2*np.pi/24)+np.arange(240)*0.01
    frame=pd.DataFrame({"timestamp":idx.astype(str),"station":"Fixture station",
                        "pollutant":"PM2.5","value":values,"unit":"µg/m³",
                        "source":"Synthetic fixture for automated tests only"})
    csv_path=tmp_path/"fixture.csv"
    frame.to_csv(csv_path,index=False)
    result=run_experiment(csv_path,"Fixture station","PM2.5",output_dir=tmp_path/"artifacts")
    saved=json.loads((tmp_path/"artifacts"/"experiment.json").read_text())
    assert saved["dataset"]["sha256"]
    assert saved["evaluation"]["selected_model"]
    assert saved["model_metadata"]["training_window"]["final_artifact_fit_rows"] > 0
    assert saved["model_metadata"]["feature_schema"]
    assert saved["model_metadata"]["horizon_hours"] == 1
    assert len(saved["evaluation"]["metrics"])>=3
    assert result["dataset"]["rows"]==240
    assert (tmp_path/"artifacts"/"model.joblib").exists() or result["model_artifact"] is None


def test_csv_provider_retains_raw_bytes_and_processed_provenance(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    payload = "timestamp,station,pollutant,value,unit\n2025-01-01T00:00:00+05:30,S1,PM2.5,12,µg/m³\n".encode()
    frame, metadata = CSVProvider().fetch(payload=payload, filename="air.csv")
    assert len(frame) == 1
    assert Path(metadata["raw_copy"]).read_bytes() == payload
    assert Path(metadata["processed_path"]).exists()
    assert Path(metadata["provenance_path"]).exists()
    assert metadata["processed_sha256"]


def test_openaq_provider_uses_common_fetch_contract(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    idx = pd.date_range("2025-01-01", periods=1, freq="h", tz="Asia/Kolkata")
    raw = pd.DataFrame({"timestamp":idx,"station":["S1"],"pollutant":["PM2.5"],
                        "value":[12],"unit":["µg/m³"],"source":["OpenAQ API v3"]})
    monkeypatch.setattr(openaq,"fetch_location_hourly",lambda *args,**kwargs:(raw,{"provider":"OpenAQ"}))
    frame, metadata = OpenAQProvider().fetch(
        location_id=1,start_date=date(2025,1,1),end_date=date(2025,1,2)
    )
    assert len(frame) == 1
    assert metadata["processed_sha256"]
    assert "raw_api_payload_retention" in metadata


def test_csv_and_openaq_implement_common_observation_provider():
    assert isinstance(CSVProvider(), ObservationProvider)
    assert isinstance(OpenAQProvider(), ObservationProvider)


def test_source_registry_has_access_and_licensing_metadata():
    registry = source_registry_report()
    assert registry["access_checked_on"] == "2026-12-10"
    assert "fields" in registry["sources"]["openaq"]
    assert "licence_terms" in registry["sources"]["open_meteo_forecast"]


def test_aqi_rejects_invalid_minimum_window_coverage():
    with pytest.raises(ValueError):
        calculate_station_aqi(pd.DataFrame(), min_hours=25)

def test_openaq_provenance_records_unit_conflicts(monkeypatch):
    location={"id":8,"name":"Conflicting station","locality":"Pune","timezone":"Asia/Kolkata",
      "coordinates":{"latitude":18.5,"longitude":73.8},"sensors":[
        {"id":101,"parameter":{"name":"pm25","units":"µg/m³"}},
        {"id":102,"parameter":{"name":"pm25","units":"mg/m³"}}]}
    def fake_request(path,params=None):
        if path=="/locations/8":
            return {"results":[location]}
        sid=int(path.split("/")[2])
        unit="µg/m³" if sid==101 else "mg/m³"
        return {"results":[{"value":10.0,"parameter":{"units":unit},
          "period":{"datetimeFrom":{"utc":"2025-01-01T00:00:00Z"}}}]}
    monkeypatch.setattr(openaq,"_request",fake_request)
    frame,meta=openaq.fetch_location_hourly(8,date(2025,1,1),date(2025,1,2))
    assert frame.empty
    assert len(meta["unit_conflicts"])==1
    assert set(meta["unit_conflicts"][0]["units"])=={"µg/m³","mg/m³"}
