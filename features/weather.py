"""v2: weather mood. Sweating when it's hot out, shivering when it's cold.

Uses Open-Meteo (free, no key). Nothing is sent until you tell him your city:
the city name goes to its geocoding service once, then only the rounded
coordinates go to its forecast service, every 30 minutes.
"""
from __future__ import annotations

import json
import threading
import urllib.parse
import urllib.request
from typing import Callable

from PySide6.QtCore import QObject, Signal

GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
HOT_C = 30.0
COLD_C = 12.0
TIMEOUT = 8

# WMO weather codes -> a few words
CODES = {0: "clear skies", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy",
         51: "drizzly", 53: "drizzly", 55: "drizzly", 61: "rainy", 63: "rainy", 65: "pouring",
         71: "snowy", 73: "snowy", 75: "very snowy", 80: "showery", 81: "showery", 82: "stormy showers",
         95: "thundery", 96: "thundery", 99: "thundery"}


def feel(temp_c: float | None) -> str:
    """'hot', 'cold' or 'nice'."""
    if temp_c is None:
        return "nice"
    if temp_c >= HOT_C:
        return "hot"
    if temp_c <= COLD_C:
        return "cold"
    return "nice"


def describe(code: int | None) -> str:
    return CODES.get(code or 0, "")


def _get(url: str, params: dict) -> dict:
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"User-Agent": "Bofrot desktop pet"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8"))


def geocode(city: str) -> dict | None:
    """{"name", "country", "lat", "lon"} for a city name, or None."""
    data = _get(GEOCODE, {"name": city, "count": 1, "language": "en", "format": "json"})
    hits = data.get("results") or []
    if not hits:
        return None
    h = hits[0]
    return {"name": h.get("name", city), "country": h.get("country", ""),
            "lat": round(float(h["latitude"]), 2), "lon": round(float(h["longitude"]), 2)}


def current(lat: float, lon: float) -> dict:
    """{"temp": °C, "code": WMO code}."""
    data = _get(FORECAST, {"latitude": lat, "longitude": lon, "current": "temperature_2m,weather_code"})
    cur = data.get("current") or {}
    return {"temp": cur.get("temperature_2m"), "code": cur.get("weather_code")}


class WeatherWorker(QObject):
    """Does the network calls on a background thread."""
    located = Signal(object)          # dict from geocode, or None if not found / failed
    updated = Signal(object)          # dict from current, or None on failure

    def locate(self, city: str) -> None:
        def run() -> None:
            try:
                self.located.emit(geocode(city))
            except Exception:
                self.located.emit(None)
        threading.Thread(target=run, daemon=True).start()

    def fetch(self, lat: float, lon: float) -> None:
        def run() -> None:
            try:
                self.updated.emit(current(lat, lon))
            except Exception:
                self.updated.emit(None)
        threading.Thread(target=run, daemon=True).start()


class WeatherMood:
    """Decides when the weather is worth a reaction: when it turns hot or cold (not every check)."""

    def __init__(self) -> None:
        self.temp: float | None = None
        self.code: int | None = None
        self.state = "nice"

    def update(self, reading: dict | None) -> str | None:
        if not reading or reading.get("temp") is None:
            return None
        self.temp, self.code = float(reading["temp"]), reading.get("code")
        new, old = feel(self.temp), self.state
        self.state = new
        return new if new != old and new in ("hot", "cold") else None
