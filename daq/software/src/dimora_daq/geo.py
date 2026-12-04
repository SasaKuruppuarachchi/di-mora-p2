"""Local tangent-plane helpers. Mirrors dimora::LocalFrame / courseToYaw in dimora_signal.h."""
from __future__ import annotations

import math

import numpy as np

R_EARTH = 6378137.0


class LocalFrame:
    """Equirectangular projection about an origin (x east, y north, metres)."""

    def __init__(self, lat0: float, lon0: float):
        self.lat0, self.lon0 = lat0, lon0
        self.coslat0 = math.cos(math.radians(lat0))

    def to_local(self, lat, lon):
        x = np.radians(np.asarray(lon) - self.lon0) * R_EARTH * self.coslat0
        y = np.radians(np.asarray(lat) - self.lat0) * R_EARTH
        return x, y

    def to_latlon(self, x, y):
        lat = self.lat0 + np.degrees(np.asarray(y) / R_EARTH)
        lon = self.lon0 + np.degrees(np.asarray(x) / (R_EARTH * self.coslat0))
        return lat, lon


def course_to_yaw(course_deg):
    """GPS course / compass heading (deg, clockwise from north) -> yaw (rad, CCW from east)."""
    y = math.pi / 2 - np.radians(course_deg)
    if np.ndim(y):
        return np.arctan2(np.sin(y), np.cos(y))
    return _wrap(float(y))


def yaw_to_course(yaw):
    """Inverse of course_to_yaw, result in [0, 360)."""
    return np.mod(90.0 - np.degrees(yaw), 360.0)


def _wrap(a: float) -> float:
    while a > math.pi:
        a -= 2 * math.pi
    while a <= -math.pi:
        a += 2 * math.pi
    return a
