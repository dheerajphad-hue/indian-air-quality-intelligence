"""CPCB National AQI pollutant sub-index breakpoint interpolation."""
from __future__ import annotations
import math

BREAKPOINTS = {
"PM2.5": [(0,30,0,50),(31,60,51,100),(61,90,101,200),(91,120,201,300),(121,250,301,400),(251,500,401,500)],
"PM10": [(0,50,0,50),(51,100,51,100),(101,250,101,200),(251,350,201,300),(351,430,301,400),(431,600,401,500)],
"NO2": [(0,40,0,50),(41,80,51,100),(81,180,101,200),(181,280,201,300),(281,400,301,400),(401,1000,401,500)],
"SO2": [(0,40,0,50),(41,80,51,100),(81,380,101,200),(381,800,201,300),(801,1600,301,400),(1601,2000,401,500)],
"NH3": [(0,200,0,50),(201,400,51,100),(401,800,101,200),(801,1200,201,300),(1201,1800,301,400),(1801,2400,401,500)],
"CO": [(0,1.0,0,50),(1.1,2.0,51,100),(2.1,10,101,200),(10.1,17,201,300),(17.1,34,301,400),(34.1,50,401,500)],
"O3": [(0,50,0,50),(51,100,51,100),(101,168,101,200),(169,208,201,300),(209,748,301,400),(749,1000,401,500)],
"PB": [(0,0.5,0,50),(0.51,1.0,51,100),(1.01,2.0,101,200),(2.01,3.0,201,300),(3.01,3.5,301,400),(3.51,5.0,401,500)],
}

def sub_index(pollutant: str, concentration: float) -> int | None:
    """Interpolate a supported pollutant concentration to its sub-index."""
    key = pollutant.strip().upper()
    key = "PM2.5" if key == "PM25" else key
    if key not in BREAKPOINTS or not math.isfinite(concentration) or concentration < 0:
        return None
    for low_c, high_c, low_i, high_i in BREAKPOINTS[key]:
        if low_c <= concentration <= high_c:
            return int(round((high_i-low_i)/(high_c-low_c)*(concentration-low_c)+low_i))
    return None

def aqi_category(value: int | None) -> str:
    """Return Indian AQI category label."""
    if value is None: return "Unavailable"
    if value <= 50: return "Good"
    if value <= 100: return "Satisfactory"
    if value <= 200: return "Moderate"
    if value <= 300: return "Poor"
    if value <= 400: return "Very Poor"
    return "Severe"
