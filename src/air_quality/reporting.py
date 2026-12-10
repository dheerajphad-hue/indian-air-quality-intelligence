"""Reproducible JSON analysis report exports."""
from __future__ import annotations
import json
from datetime import UTC,datetime

def build_report(quality:dict,station:str,pollutant:str,metrics:list[dict],
                 provenance:dict|None=None,forecast:dict|None=None,
                 filters:dict|None=None,source_registry:dict|None=None,
                 weather_provenance:dict|None=None)->bytes:
    """Serialize selected data, provenance, measured metrics, forecast and limitations."""
    payload={
        "title":"Indian Air Quality Intelligence — research analysis report",
        "generated_at_utc":datetime.now(UTC).isoformat(),
        "selection":{"station":station,"pollutant":pollutant},
        "filters":filters or {},
        "data_provenance":provenance or {},
        "data_quality":quality,
        "model_metrics":metrics,
        "forecast":forecast,
        "source_registry":source_registry or {},
        "weather_provenance":weather_provenance or {},
        "limitations":[
            "Results describe the selected dataset, station and pollutant only.",
            "Forecasts are estimates, not official public-health warnings.",
            "Empirical validation residual bands are not calibrated prediction intervals.",
            "Feature importance and local perturbations are not causal evidence.",
            "Upstream station coverage, instrument quality, missingness and licensing vary.",
        ],
    }
    return json.dumps(payload,indent=2,default=str).encode("utf-8")
