"""First-class CSV observation provider with raw-file retention and checksums."""
from __future__ import annotations
from datetime import UTC,datetime
import hashlib
import io
from pathlib import Path
import re
import pandas as pd
from ..schema import normalize_observations
from .storage import persist_processed

class CSVProvider:
    """Load a user-provided CSV and retain its unchanged bytes locally."""
    provider_name="User-supplied CSV"
    def fetch(self, *, payload:bytes, filename:str, timezone:str="Asia/Kolkata"):
        if len(payload)>25*1024*1024:
            raise ValueError("CSV exceeds the 25 MB upload limit.")
        digest=hashlib.sha256(payload).hexdigest()
        safe_name=re.sub(r"[^A-Za-z0-9._-]+","_",Path(filename).name)[:80] or "upload.csv"
        raw_folder=Path("data/raw")
        raw_folder.mkdir(parents=True,exist_ok=True)
        raw_path=raw_folder/f"{digest[:12]}_{safe_name}"
        if not raw_path.exists():
            raw_path.write_bytes(payload)
        raw_frame=pd.read_csv(io.BytesIO(payload))
        normalized=normalize_observations(raw_frame,timezone=timezone)
        metadata={
            "provider":self.provider_name,"filename":Path(filename).name,"sha256":digest,
            "raw_copy":str(raw_path),"retrieved_at_utc":datetime.now(UTC).isoformat(),
            "timezone_for_naive_timestamps":timezone,
            "attribution":"As declared by uploader; rights and source must be verified by uploader.",
        }
        metadata.update(persist_processed(normalized,metadata))
        return normalized,metadata
