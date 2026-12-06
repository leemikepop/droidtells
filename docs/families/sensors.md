# Family: sensors

Rules in `scorer/src/droidtells_score/rules/sensors.py`, weights in `weights/v3.yaml` (cap 2.0, axis `virtual`).
Inputs: `sensors.features` (declared `android.hardware.sensor.*` features), `sensors.list` (every sensor the
platform lists) and `sensors.accel.stats` (counts, variance and timing of up to 200 accelerometer events).

## Findings

| Code | Weight | Consistency | Fires when | Emulator trait |
| :--- | ---: | :--- | :--- | :--- |
| `sensor_feature_without_sensor` | 1.5 | yes | a declared feature has no sensor of its type | A feature list edited or copied from another device without the matching sensors. |
| `accel_constant` | 1.5 | no | at least 50 samples and `distinct_x`, `distinct_y` and `distinct_z` are all 1 | A phone's accelerometer always has noise; the emulator's default sensor values never change. |

Feature to sensor type: `accelerometer` 1, `compass` 2, `gyroscope` 4, `light` 5, `barometer` 6, `proximity` 8,
`relative_humidity` 12, `ambient_temperature` 13. Permission-gated types are left out, and only "feature but no
sensor" is checked, never the reverse.

## Evidence

- Stock AVD (both flavors): 200 samples with one distinct value per axis, variance 0.0, on a regular 10 ms clock;
  all eight declared features have a sensor, so only `accel_constant` fires. See
  [avd-gpu-sensors-hardware.md](../notes/avd-gpu-sensors-hardware.md), section "What the app sees (M2b collector)".
- Real phones (both flavors, verified clean, 2026-12-06): Pixel 7 5 to 10 distinct values per axis over 200
  samples, `dt_mean_ms` about 8.5; Xiaomi 12 14 to 18 distinct values per axis, `dt_mean_ms` about 9.8. The AVD has 1
  per axis and `dt_mean_ms` 10.0 with `dt_sd_ms` 0.0.
- The threshold of 50 samples is well below the 200 the collector gets; 49 constant samples are silent.

## Known gaps

- No absent weights in M2b: a report without `sensors.*` keys is not charged, so hiding the data is free until M2d.
- Accelerometer timing (`dt_mean_ms`, `dt_sd_ms`, a perfectly regular clock) is an observation only; no rule reads it.
- Sensor names and vendors are not used (no name lists). A device held perfectly still on a table can show a
  constant accelerometer for a short window; the collector's 200 samples at a real sensor's noise floor make that
  unlikely. No single sensors finding reaches `review` (2.0) or `likely_virtual` (4.0) alone: the weight is
  1.5 and the cap 2.0, kept low until the M2d calibration (the Pixel 7 showed only 5 to 10 distinct values per
  axis, so a budget phone with a coarser accelerometer is untested).
