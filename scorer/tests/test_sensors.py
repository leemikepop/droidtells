"""Sensor rules (docs/families/sensors.md). Stock AVD values: docs/notes/avd-gpu-sensors-hardware.md."""

from conftest import fixture

from droidtells_score.report import Report, parse_report
from droidtells_score.rules import sensors

FEATURE_TYPE = {"accelerometer": 1, "compass": 2, "gyroscope": 4, "light": 5, "barometer": 6,
                "proximity": 8, "relative_humidity": 12, "ambient_temperature": 13}


def sensor(type_: int) -> dict:
    return {"type": type_, "string_type": "t", "name": "n", "vendor": "v", "version": 1,
            "max_range": 1.0, "resolution": 0.1, "min_delay_us": 10000}


def stats(samples=200, x=1, y=1, z=1) -> dict:
    return {"samples": samples, "distinct_x": x, "distinct_y": y, "distinct_z": z, "var_x": 0.0, "var_y": 0.0,
            "var_z": 0.0, "dt_mean_ms": 10.0, "dt_sd_ms": 0.0}


def make(features=None, types=None, accel=None) -> dict:
    data = fixture("stock-avd36-universal")
    s = data["signals"]
    if features is not None:
        s["sensors.features"] = {"status": "present", "value": features, "source": "java"}
    if types is not None:
        s["sensors.list"] = {"status": "present", "value": [sensor(t) for t in types], "source": "java"}
    if accel is not None:
        s["sensors.accel.stats"] = {"status": "present", "value": accel, "source": "java"}
    return data


def codes_of(data: dict) -> list[str]:
    return [c for c, _ in sensors.evaluate(parse_report(data))]


def test_stock_avd_shape_fires_only_accel_constant():
    # 8 declared features, one sensor of each type (plus extras), 200 constant samples.
    data = make(list(FEATURE_TYPE), [1, 2, 3, 4, 5, 6, 8, 9, 12, 13], stats())
    assert codes_of(data) == ["accel_constant"]


def test_feature_without_sensor_fires_and_names_it():
    data = make(["gyroscope", "light"], [1, 5], stats(200, 5, 5, 5))
    out = sensors.evaluate(parse_report(data))
    assert [c for c, _ in out] == ["sensor_feature_without_sensor"]
    assert out[0][1]["features"] == ["gyroscope"]


def test_sensor_without_feature_is_silent():
    assert codes_of(make([], [5], stats(200, 5, 5, 5))) == []


def test_unknown_feature_is_ignored():
    assert codes_of(make(["heart_rate"], [1], stats(200, 5, 5, 5))) == []


def test_accel_threshold_and_noise():
    assert codes_of(make([], [1], stats(49))) == []
    assert codes_of(make([], [1], stats(50))) == ["accel_constant"]
    assert codes_of(make([], [1], stats(200, 1, 2, 1))) == []


def test_malformed_or_absent_values_are_skipped():
    data = make(["light"], [5], stats())
    data["signals"]["sensors.list"] = {"status": "present", "value": [{"type": 1}], "source": "java"}
    data["signals"]["sensors.accel.stats"] = {"status": "absent", "source": "java"}
    assert sensors.evaluate(Report(data)) == []


def test_keys():
    assert sensors.FAMILY == "sensors"
    assert set(sensors.KEYS) == {"sensors.features", "sensors.list", "sensors.accel.stats"}
