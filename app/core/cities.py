"""Cities for the checkout dropdown, one list per country we ship to.

Lists come from Countries Now and are cached on disk so a missing response
does not empty the dropdown. A country added later is fetched once and stored.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
_CACHE_PATH = os.path.join(_ROOT, "data", "country_cities.json")
_API = "https://countriesnow.space/api/v0.1/countries/cities"
_MAX_LEN = 100


def _read_cache() -> dict[str, list[str]]:
    try:
        with open(_CACHE_PATH, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    out: dict[str, list[str]] = {}
    for key, cities in payload.items():
        if isinstance(key, str) and isinstance(cities, list):
            out[key.strip().lower()] = [str(city) for city in cities if str(city).strip()]
    return out


def _write_cache(cache: dict[str, list[str]]) -> None:
    os.makedirs(os.path.dirname(_CACHE_PATH), exist_ok=True)
    tmp = _CACHE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(cache, handle, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, _CACHE_PATH)


def _clean(raw: list) -> list[str]:
    seen: set[str] = set()
    cities: list[str] = []
    for item in raw:
        text = str(item or "").strip()
        if not text or len(text) > _MAX_LEN:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        cities.append(text)
    cities.sort(key=str.lower)
    return cities


def _fetch(country: str) -> list[str] | None:
    body = json.dumps({"country": country}).encode()
    request = urllib.request.Request(
        _API,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "ndesigns"},
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            payload = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        logger.warning("City list lookup failed for %s (%s)", country, exc.code)
        return None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        logger.warning("City list lookup failed for %s", country, exc_info=True)
        return None
    if not isinstance(payload, dict) or payload.get("error"):
        return []
    data = payload.get("data")
    if not isinstance(data, list):
        return []
    return _clean(data)


def cities_for(country: str) -> list[str]:
    """City names for a shippable country. Empty when the country has no list yet."""
    name = (country or "").strip()
    if not name:
        return []
    cache = _read_cache()
    key = name.lower()
    cached = cache.get(key)
    if cached:
        return cached
    fetched = _fetch(name)
    if not fetched:
        return []
    cache[key] = fetched
    try:
        _write_cache(cache)
    except OSError:
        logger.warning("Could not store the city list for %s", name, exc_info=True)
    return fetched


def canonical_city(country: str, city: str) -> str | None:
    """Return the listed spelling, or the typed city when that country has no list."""
    text = (city or "").strip()
    if not text or len(text) > _MAX_LEN:
        return None
    cities = cities_for(country)
    if not cities:
        return text
    key = text.lower()
    for name in cities:
        if name.lower() == key:
            return name
    return None
