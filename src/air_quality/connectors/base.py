"""Common protocol for observation data providers."""
from __future__ import annotations
from typing import Any,Protocol
import pandas as pd

class ObservationProvider(Protocol):
    """Structural interface implemented by CSV and remote observation providers."""
    provider_name: str
    def fetch(self, **kwargs: Any) -> tuple[pd.DataFrame,dict[str,Any]]:
        """Return normalized observations and provenance metadata."""
