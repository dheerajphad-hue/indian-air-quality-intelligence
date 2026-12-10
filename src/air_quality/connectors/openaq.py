"""Optional OpenAQ v3 location metadata adapter."""
from __future__ import annotations
import os
import requests
BASE_URL="https://api.openaq.org/v3"
class OpenAQError(RuntimeError):
    """OpenAQ connectivity or API error."""
def list_locations(country: str="IN", limit: int=100) -> dict:
    """Fetch location metadata; requires an OpenAQ API key."""
    key=os.getenv("OPENAQ_API_KEY")
    if not key: raise OpenAQError("Set OPENAQ_API_KEY, or use CSV upload.")
    response=requests.get(f"{BASE_URL}/locations",params={"iso":country,"limit":min(max(limit,1),1000)},headers={"X-API-Key":key},timeout=20)
    if response.status_code in (401,403): raise OpenAQError("OpenAQ rejected the API key or access is unauthorized.")
    response.raise_for_status(); payload=response.json()
    if not isinstance(payload,dict) or "results" not in payload: raise OpenAQError("Unexpected OpenAQ response schema.")
    return payload
