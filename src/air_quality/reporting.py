"""Transparent JSON report export."""
from __future__ import annotations
import json
from datetime import datetime, timezone

def build_report(quality: dict, station: str, pollutant: str, metrics: list[dict]) -> bytes:
    """Serialize filters, data quality and measured metrics."""
    payload={"title":"Indian Air Quality Intelligence — analysis report","generated_at_utc":datetime.now(timezone.utc).isoformat(),
    "selection":{"station":station,"pollutant":pollutant},"data_quality":quality,"model_metrics":metrics,
    "limitations":["Results describe the uploaded dataset only.","Forecasts are estimates, not official warnings.","Feature importance is not causal evidence."]}
    return json.dumps(payload,indent=2,default=str).encode("utf-8")
