"""Spherical test geometries. All horizontal distances are ground km."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

R = 6371.0088
C = 299_792_458.0


@dataclass(frozen=True)
class Site:
    lat: float
    lon: float

    def __post_init__(self):
        if (
            type(self.lat) not in (int, float)
            or type(self.lon) not in (int, float)
            or not -90 <= self.lat <= 90
            or not -180 <= self.lon <= 180
        ):
            raise ValueError("invalid latitude or longitude")

    @property
    def unit(self):
        lat, lon = np.deg2rad([self.lat, self.lon])
        return np.array([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])

    @classmethod
    def from_unit(cls, v):
        x, y, z = v
        if np.linalg.norm(v) < 1e-10:
            raise ValueError("ambiguous spherical mean")
        return cls(math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x)))

    @classmethod
    def grid(cls, s):
        """Centre of a 4 or 6 character Maidenhead locator."""
        import re

        if not isinstance(s, str) or not re.fullmatch("[A-R]{2}[0-9]{2}([A-X]{2})?", s.upper()):
            raise ValueError("expected Maidenhead square or subsquare")
        s = s.upper()
        x, y = (
            2 * (ord(s[0]) - 65) * 10 + 2 * int(s[2]) - 180,
            (ord(s[1]) - 65) * 10 + int(s[3]) - 90,
        )
        if len(s) == 4:
            return cls(y + 0.5, x + 1.0)
        return cls(y + (ord(s[5]) - 64.5) / 24, x + (ord(s[4]) - 64.5) / 12)

    def direction(self, other):
        """Central angle in radians and initial bearing in radians clockwise from north."""
        p, q = self.unit, other.unit
        lon = math.radians(self.lon)
        east = np.array([-np.sin(lon), np.cos(lon), 0])
        n = np.cross(p, east)
        return math.atan2(np.linalg.norm(np.cross(p, q)), p @ q), math.atan2(q @ east, q @ n)

    def distance(self, other):
        return R * self.direction(other)[0]

    def at(self, other, f=0.5):
        a = self.direction(other)[0]
        if not 0 <= f <= 1 or a > math.pi - 1e-8:
            raise ValueError("ambiguous great-circle path")
        if a < 1e-10:
            return self
        return self.from_unit(math.sin((1 - f) * a) * self.unit + math.sin(f * a) * other.unit)

    def xy(self, other):
        """Azimuthal equidistant projection about self."""
        a, bearing = self.direction(other)
        return R * a * np.array([math.sin(bearing), math.cos(bearing)])


# Rounded transmitter coordinates, never used to identify a received mode.
BEACONS = {"WWV": Site(40.679, -105.042), "CHU": Site(45.295, -75.755)}
CARRIERS = {
    "WWV": (2_500_000, 5_000_000, 10_000_000, 15_000_000, 20_000_000, 25_000_000),
    "CHU": (3_330_000, 7_850_000, 14_670_000),
}


def slowness(azimuth_deg, speed_m_s):
    """Seconds per km east and north. Bearing is the direction of travel."""
    if not math.isfinite(azimuth_deg) or not 0 < speed_m_s < math.inf:
        raise ValueError("invalid velocity")
    az = math.radians(azimuth_deg)
    return 1000 * np.array([math.sin(az), math.cos(az)]) / speed_m_s


def bounces(tx, rx, hops, height_km):
    """Ground points and d(geometric path length)/d(radial shell height), per bounce."""
    if type(hops) is not int or not 1 <= hops <= 8 or not 0 < height_km < 2000:
        raise ValueError("invalid shell geometry")
    a = tx.direction(rx)[0] / (2 * hops)
    if (R + height_km) * math.cos(a) < R:
        raise ValueError("straight segment below horizon in this shell model")
    z = height_km + R * (1 - math.cos(a))
    derivative = 2 * z / math.hypot(z, R * math.sin(a))
    return [(tx.at(rx, (j + 0.5) / hops), derivative) for j in range(hops)]
