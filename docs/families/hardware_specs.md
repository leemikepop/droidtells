# Family: hardware_specs

Rules in `scorer/src/droidtells_score/rules/hardware_specs.py`, weights in `weights/v3.yaml` (cap 3.0, axis
`virtual`). Inputs: `build.model` (the claimed device), `build.soc_manufacturer`, `build.soc_model`,
`hw.mem_total_kb`, `hw.display`, `hw.cpu.count`, `hw.cpu.max_freq_khz` and `hw.camera.facing`.

## Why consistency with the claimed model

An emulator that claims to be a Pixel 7 still has the memory, screen, core count, SoC and cameras of its AVD
profile. A phone's model code fixes those values within a narrow range, so a mismatch is evidence of a virtual
device wearing a real device's identity, without any list of emulator names. The rules apply only when the
model code has an entry in the device database; an unknown model (a phone not yet in the database, or an AVD)
produces no finding and no issue.

## Findings

All are `consistency: true`. A finding fires only when the model has an entry, the entry has the field, the
report has the key present and well formed, and the values disagree.

| Code | Weight | Fires when |
| :--- | ---: | :--- |
| `hw_soc_mismatch` | 2.0 | `build.soc_manufacturer` or `build.soc_model` differs (case-insensitive) from the entry |
| `hw_memory_mismatch` | 1.5 | `hw.mem_total_kb` is outside `mem_total_kb_min`..`mem_total_kb_max` |
| `hw_display_mismatch` | 1.5 | the largest mode, normalised to width <= height, is not in `displays`, or the density is not in `density_dpi` |
| `hw_cpu_mismatch` | 1.5 | `hw.cpu.count` differs from `cpu_count`, or a per-core maximum frequency is not in `cpu_max_freq_khz` |
| `hw_camera_mismatch` | 1.0 | fewer `back` or `front` camera ids than `min_back_cameras` or `min_front_cameras` |

The stock AVD claiming `Pixel 7` fires all five (2.5 GB against 8 GB, 320x640 against 1080x2400, 4 CPUs against
8, `AOSP`/`ranchu` against `Google`/`GS201`, no front camera); the sum is capped at 3.0 (about 1.5 times the largest weight, so three consistency findings alone stay below `likely_virtual`).

## Database format

`scorer/src/droidtells_score/devices/*.json` (package data, loaded by `droidtells_score.devices`; the format is
in `devices/README.md`). One file per device. `models` lists every `Build.MODEL` the device is sold under, matched
exactly and case-sensitively. Every field except `models` and `sources` is optional and an absent field is not
checked. An unknown field, a wrong type, a duplicate model code or a missing `sources` is a `ValueError` naming
the file.

## Adding a device

1. Copy an existing entry and fill only the fields you can cite from a public source or a measured run.
2. Name the source of each value in `sources`, and name every field you left out.
3. Memory is a range that covers every RAM variant sold under the model codes, below the marketed size by the
   kernel reserve (5-15 percent and more). Displays list every panel resolution. Cameras use conservative
   minimums, because a phone exposes fewer public camera ids than it has physical cameras.
4. When unsure, widen or leave the field out: a missed spoof costs less than a rule that fires on a genuine phone.
5. Add a test that a genuine report of the device is silent.

## Evidence and known gaps

- The entries are partly measured. 2026-12-06, on both phones verified clean at run time (`baseline-real`, both
  flavors identical): Pixel 7 SoC `Google`/`GS201`, MemTotal 7647536 kB, 1080x2400 at 420 dpi, 8 cores with maxima
  1803000, 2348000 and 2850000 kHz, cameras back and front; Xiaomi 12 `2201123G` SoC `QTI`/`SM8450`, MemTotal
  11427552 kB (12 GB unit), 1080x2400 at 440 dpi, 8 cores with maxima 1785600, 2496000 and 2995200 kHz, cameras back
  and front. Every new rule was silent on all four runs. Per-field sources are in each entry.
- Still unmeasured: the Xiaomi 12 8 GB variant (covered only by the widened memory range) and the model code
  `2201123C`; the Pixel 7 SoC values were also read from the AOSP gs201 `device-common.mk`. The memory floor and
  the camera minimums are deliberate margins, not measurements. Another firmware could report other frequencies or
  another density, which would make `hw_cpu_mismatch` or `hw_display_mismatch` fire on a genuine phone; revisit the
  entries when a second firmware is measured.
- Only two devices are covered; every other model is unchecked.
- A spoofer who also fakes the `hw.*` reads (hooking `/proc/meminfo`, the display metrics and the camera list)
  defeats these rules; the answer is cross-checking against native reads in M2c.
- No absent weights in M2b: a report without `hw.*` keys is not charged.
