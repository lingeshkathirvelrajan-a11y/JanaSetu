"""Geospatial helpers for JanaSetu (ADR-005 Haversine fallback + privacy rounding).

When PostGIS is enabled on Supabase, spatial queries can use `ST_DWithin`.
Until then (and for portable local tests), these pure-Python helpers provide
accurate Haversine distance calculations and privacy-safe public coordinate rounding.
"""

from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_UP

EARTH_RADIUS_METERS = 6_371_000.0


def haversine_distance_meters(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
) -> float:
    """Compute great-circle distance in meters between two WGS-84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_METERS * c


def round_public_coordinate(value: float, decimals: int = 3) -> float:
    """Round a coordinate to ~110 m grid precision (3 decimals) for public map privacy."""
    quantizer = Decimal("1").scaleb(-decimals)
    return float(Decimal(str(value)).quantize(quantizer, rounding=ROUND_HALF_UP))


def bounding_box(lat: float, lng: float, radius_meters: float) -> tuple[float, float, float, float]:
    """Return `(min_lat, max_lat, min_lng, max_lng)` pre-filter around a point."""
    lat_delta = radius_meters / 111_320.0
    cos_lat = max(0.01, math.cos(math.radians(lat)))
    lng_delta = radius_meters / (111_320.0 * cos_lat)
    return (
        max(-90.0, lat - lat_delta),
        min(90.0, lat + lat_delta),
        max(-180.0, lng - lng_delta),
        min(180.0, lng + lng_delta),
    )
