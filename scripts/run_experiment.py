"""CLI for a reproducible air-quality experiment."""
from __future__ import annotations
import argparse
import json
from air_quality.experiment import run_experiment

def main() -> None:
    parser=argparse.ArgumentParser(description="Run chronological air-quality model evaluation.")
    parser.add_argument("--input",required=True,help="Path to a licensed long-form CSV file.")
    parser.add_argument("--station",required=True,help="Exact station value in the CSV.")
    parser.add_argument("--pollutant",required=True,help="Exact pollutant label, e.g. PM2.5.")
    parser.add_argument("--timezone",default="Asia/Kolkata",help="Timezone for naive timestamps.")
    parser.add_argument("--output-dir",default="artifacts/run",help="Directory for JSON and model artifacts.")
    args=parser.parse_args()
    result=run_experiment(args.input,args.station,args.pollutant,args.timezone,args.output_dir)
    print(json.dumps({
        "selected_model":result["evaluation"]["selected_model"],
        "experiment_report":args.output_dir+"/experiment.json",
        "model_artifact":result["model_artifact"],
        "metrics":result["evaluation"]["metrics"],
    },indent=2))

if __name__=="__main__":
    main()
