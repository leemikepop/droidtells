# Device spec database

One JSON file per device, read by `droidtells_score.devices` and used by the `hardware_specs` rules
(see `docs/families/hardware_specs.md`). Every field except `models` and `sources` is optional; an absent field
is not checked.

| Field | Type | Meaning |
| :--- | :--- | :--- |
| `models` | list of strings | Every `Build.MODEL` the device is sold under (exact, case-sensitive match) |
| `soc_manufacturer`, `soc_model` | string | `Build.SOC_MANUFACTURER`, `Build.SOC_MODEL` (compared case-insensitively) |
| `mem_total_kb_min`, `mem_total_kb_max` | integer | Range of `/proc/meminfo` MemTotal over every RAM variant, with the kernel reserve |
| `displays` | list of `[width_px, height_px]` | Every panel resolution (width <= height) |
| `density_dpi` | list of integers | Stock densities (`ro.sf.lcd_density`) |
| `cpu_count` | integer | Number of CPU cores |
| `cpu_max_freq_khz` | sorted list of integers | Distinct per-core `cpuinfo_max_freq` values |
| `min_back_cameras`, `min_front_cameras` | integer | Minimum public camera ids per facing |
| `sources` | list of strings | Where each value comes from (required, non-empty) |

Add a device by copying an entry, filling only the fields you can cite, and naming each source. When unsure,
widen a range or leave the field out: a missed spoof costs less than a false positive on a genuine phone.
