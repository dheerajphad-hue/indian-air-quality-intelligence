"""Optional live-source smoke test; requires an OpenAQ API key and station ID."""
from __future__ import annotations
import argparse
import json
from datetime import UTC,date,datetime
from pathlib import Path
from air_quality.connectors.openaq import fetch_location_hourly
from air_quality.schema import normalize_observations
from air_quality.connectors.open_meteo import (
    fetch_current_forecast_weather,fetch_historical_forecast_weather,
)

def main()->None:
    parser=argparse.ArgumentParser(description="Verify live OpenAQ and Open-Meteo connectivity.")
    parser.add_argument("--location-id",type=int,required=True,help="OpenAQ location ID.")
    parser.add_argument("--latitude",type=float,required=True)
    parser.add_argument("--longitude",type=float,required=True)
    parser.add_argument("--start-date",type=date.fromisoformat,required=True)
    parser.add_argument("--end-date",type=date.fromisoformat,required=True)
    parser.add_argument("--timezone",default="Asia/Kolkata")
    parser.add_argument("--output",default="artifacts/live_source_smoke_test.json")
    args=parser.parse_args()
    raw_observations,openaq_metadata=fetch_location_hourly(
        location_id=args.location_id,start_date=args.start_date,end_date=args.end_date
    )
    # An empty but successful OpenAQ response is a data-availability result,
    # not a parser crash. Continue checking weather and write a diagnostic report.
    observations = (
        normalize_observations(raw_observations, timezone=args.timezone)
        if not raw_observations.empty
        else raw_observations
    )
    openaq_status = "available" if not observations.empty else "no_data_for_requested_period"
    if raw_observations.empty:
        openaq_metadata["diagnostic"] = (
            "OpenAQ location and hourly endpoints responded, but no hourly observations "
            "were returned for the selected sensors and requested date range."
        )
    historical=fetch_historical_forecast_weather(
        args.latitude,args.longitude,args.start_date,args.end_date,args.timezone
    )
    current=fetch_current_forecast_weather(args.latitude,args.longitude,args.timezone,24)
    report={
        "generated_at_utc":datetime.now(UTC).isoformat(),
        "openaq":{
            "status":openaq_status,
            "metadata":openaq_metadata,
            "normalized_rows":len(observations),
        },
        "open_meteo_historical":{
            "rows":len(historical),
            "retrieved_at_utc":str(historical.retrieved_at_utc.iloc[0]) if not historical.empty else None,
            "source":str(historical.weather_source.iloc[0]) if not historical.empty else None,
        },
        "open_meteo_current":{
            "rows":len(current),
            "retrieved_at_utc":str(current.retrieved_at_utc.iloc[0]) if not current.empty else None,
            "source":str(current.weather_source.iloc[0]) if not current.empty else None,
        },
        "note":"Connectivity smoke test only; this report contains no model-performance claim.",
    }
    output=Path(args.output)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2,default=str),encoding="utf-8")
    print(json.dumps({
        "report":str(output),
        "openaq_status":openaq_status,
        "openaq_rows":len(observations),
        "openaq_sensor_count":openaq_metadata.get("sensor_count", 0),
        "openaq_sensor_errors":openaq_metadata.get("sensor_errors", []),
        "historical_weather_rows":len(historical),
        "current_weather_rows":len(current),
    },indent=2))

if __name__=="__main__":
    main()
