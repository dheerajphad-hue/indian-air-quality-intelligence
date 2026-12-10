"""Common protocol for observation data providers."""
from __future__ import annotations
from typing import Any,Protocol,runtime_checkable
import pandas as pd

@runtime_checkable
class ObservationProvider(Protocol):
    """Structural interface implemented by CSV and remote observation providers."""
    provider_name: str
    def fetch(self, **kwargs: Any) -> tuple[pd.DataFrame,dict[str,Any]]:
        """Return normalized observations and provenance metadata."""
