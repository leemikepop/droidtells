"""Rules reading the declared sensor features, the sensor list and accelerometer samples
(docs/families/sensors.md)."""

from __future__ import annotations

from ..report import Report

FAMILY = "sensors"
KEYS = ("sensors.features", "sensors.list", "sensors.accel.stats")

# android.hardware.sensor.<feature> -> Sensor.TYPE_* (permission-gated types are left out).
_FEATURE_TYPE = {"accelerometer": 1, "compass": 2, "gyroscope": 4, "light": 5, "barometer": 6,
                 "proximity": 8, "relative_humidity": 12, "ambient_temperature": 13}
_MIN_SAMPLES = 50


def evaluate(report: Report) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []

    features = report.value("sensors.features")
    sensor_list = report.value("sensors.list")
    if (not report.malformed("sensors.features") and isinstance(features, list)
            and not report.malformed("sensors.list") and isinstance(sensor_list, list)):
        types = {int(s["type"]) for s in sensor_list if isinstance(s, dict) and "type" in s}
        missing = sorted(f for f in set(features)
                         if isinstance(f, str) and f in _FEATURE_TYPE and _FEATURE_TYPE[f] not in types)
        if missing:
            out.append(("sensor_feature_without_sensor", {"features": missing}))

    stats = report.value("sensors.accel.stats")
    if not report.malformed("sensors.accel.stats") and isinstance(stats, dict):
        distinct = [int(stats[k]) for k in ("distinct_x", "distinct_y", "distinct_z")]
        if int(stats["samples"]) >= _MIN_SAMPLES and all(n == 1 for n in distinct):
            out.append(("accel_constant", {"samples": int(stats["samples"]), "distinct": distinct}))
    return out
