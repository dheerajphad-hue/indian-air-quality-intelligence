"""Local storage helpers for normalized observations and provenance metadata."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import pandas as pd

def persist_processed(frame:pd.DataFrame,metadata:dict,root:str|Path="data/processed")->dict:
    """Persist normalized CSV and JSON provenance sidecar outside source control."""
    folder=Path(root)
    folder.mkdir(parents=True,exist_ok=True)
    payload=frame.to_csv(index=False).encode("utf-8")
    digest=hashlib.sha256(payload).hexdigest()
    csv_path=folder/f"{digest[:16]}_observations.csv"
    json_path=folder/f"{digest[:16]}_provenance.json"
    if not csv_path.exists():
        csv_path.write_bytes(payload)
    sidecar={**metadata,"processed_sha256":digest,"processed_path":str(csv_path),"rows":len(frame)}
    json_path.write_text(json.dumps(sidecar,indent=2,default=str),encoding="utf-8")
    return {"processed_sha256":digest,"processed_path":str(csv_path),
            "provenance_path":str(json_path)}
