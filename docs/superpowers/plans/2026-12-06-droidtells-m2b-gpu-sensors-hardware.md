# Milestone 2b: GPU, sensors, hardware specs and the in-app evidence view — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add three `virtual`-axis families (`gpu`, `sensors`, `hardware_specs`) from collector to rule, so that the stock AVD scores `likely_virtual` on two corroborating families while unmodified phones stay `likely_real`, and show the raw evidence grouped by family in the app.

**Architecture:** The app gains a Vulkan probe (C++, `libvulkan.so` loaded with `dlopen`), a GL probe (EGL pbuffer, Kotlin), a sensor collector (feature list, sensor list, 200 accelerometer samples summarised on the device) and a hardware collector (`/proc/meminfo`, display mode, CPU frequencies, camera list). The scorer gains reference policy v3 (the three families on the `virtual` axis), one rule module per family, and a device spec database for `hardware_specs`. The app shows every collected key under its family, with no verdicts: scoring stays on the host.

**Tech Stack:** Kotlin + Jetpack Compose, C++17 NDK (Vulkan via `dlopen`), Python 3.11+ (pytest, PyYAML, jsonschema), Gradle, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-01-droidtells-design.md`, sections 5.2, 5.3 and **8** (8 wins on conflict). Measured AVD facts: `docs/notes/avd-gpu-sensors-hardware.md`.

## Global Constraints

- Read `AGENTS.md` first. Work in the coordinator's worktree on branch `feat/m2b-gpu-sensors-hardware`. Every task adds its line to the branch's `CHANGELOG.md` entry `### Milestone 2b: GPU, sensors, hardware specs and the in-app evidence view` (created with this plan).
- In a worktree run Python as `PYTHONPATH="lab/src;scorer/src" <repo>/.venv/Scripts/python.exe -m pytest -q`. Android: `./gradlew testUniversalDebugUnitTest testArmOnlyDebugUnitTest assembleUniversalDebug assembleArmOnlyDebug`.
- Commit identity `leemikepop <42738180+leemikepop@users.noreply.github.com>`; conventional messages ending with `Co-Authored-By:` only; no `Claude-Session:` trailer, no session URL. Stage paths explicitly.
- All docs English. No local machine paths, serials, IPs, account names or personal details in committed files.
- New signal keys are named by area: `gpu.*`, `sensors.*`, `hw.*`, plus `build.soc_manufacturer` and `build.soc_model`. Every new key gets a type in `report-v1.schema.json` and `report.py` `VALUE_TYPES` in the task that collects it; `schema_version` stays 1 (the change is additive).
- Every collector keeps the tri-state contract: a failure of one probe becomes `error` for its keys only and never aborts the scan; an empty read is `absent`.
- Anti-goals hold: no GPU, sensor or vendor **names** as findings. Rules use types, vendor IDs, counts, statistics and consistency with the claimed device. Names are collected and shown as observations only.
- Policy v3 (`weights/v3.yaml`, default; `v2.yaml` stays for old references): `virtual` families `[abi_translation, gpu, sensors, hardware_specs]`, `identity` unchanged; thresholds and strength bands as v2; caps `gpu` 4.0, `sensors` 3.0, `hardware_specs` 4.0; malformed weight 2.0 for each new family; **no absent weights for new keys** (see Ruling 2 under Decisions); new findings in the tasks below. All v2 values unchanged.
- Hard gates: the firmware fixture stays green; all four committed real-phone runs stay `likely_real` + `consistent`; the stock AVD runs reach `likely_virtual` with the new collector (Task 7).
- Real phones: nothing runs on a phone without the maintainer's approval at that moment (checkpoint R).

## Decisions for the maintainer (approve with the plan)

1. **Policy v3.** Adding three families to the `virtual` axis is a weights-version change. Every committed `score.json`/`summary.md` is regenerated with `rescore` (verdicts expected unchanged, since old reports lack the new keys; only `policy_version` changes).
2. **No absent weights for the new keys in M2b.** An absent weight charges "missing" too, so every old report would gain issues it cannot avoid. The cost: until M2d, hiding the GPU or sensor data costs nothing. M2d sets absent weights together with calibration.
3. **GL strings and accelerometer timing jitter are observations only** (no weight) until real-phone data exists (M2d). GL strings are names; jitter has no measured baseline.
4. **`devices/` lives in the scorer package** (`scorer/src/droidtells_score/devices/*.json`, package data) so the installed CLI finds it; design 5.1 is updated to say so.
5. **Checkpoint R (needs approval when reached):** run the M2b debug app on the Pixel 7 after a clean reboot (`baseline-real`) and on the Xiaomi 12 (label by its state then), to get the `devices/` values from the phones themselves and to check that nothing fires. Results are shown before any commit. Without approval, Task 5 uses public specifications only and its rules are documented as unverified.

## Review Focus

1. **A probe that cannot run under `armOnly`** (Vulkan or EGL through the native bridge, a sensor service that refuses the listener): the scan still completes, the affected keys are `error`, the app does not crash. Tests in Task 1 and Task 2.
2. **An accelerometer that never delivers events** (missing sensor, headless run, throttling): sampling ends at its timeout, the report is written, `sensors.accel.stats` is `absent` or carries the real sample count. Test in Task 2.
3. **Old reports without the new keys** (every committed run): the new families are `NOT_OBSERVED`, no issue, axis scores unchanged. Test in Task 4.
4. **Device-supplied names with Markdown/HTML** (a Vulkan device or sensor named `<b>|x`) reaching `summary.md` through observations: escaped as M2a requires. Test in Task 4.
5. **Genuine phone variations** that must not fire `hardware_specs`: a lower display mode in use, the user's display-size setting (density), RAM variants of one model, model-code variants (`2201123G`/`2201123C`), a camera list that exposes extra logical IDs. Tests in Task 5.

---

### Task 1: GPU and SoC collectors

**Files:**
- Create: `app/src/main/cpp/probes/vulkan.cpp`, `app/src/main/cpp/probes/vulkan.h`; `app/src/main/kotlin/io/leemikepop/droidtells/collect/GpuCollector.kt`; `app/src/test/kotlin/io/leemikepop/droidtells/collect/GpuCollectorTest.kt`
- Modify: `app/src/main/cpp/CMakeLists.txt`, `app/src/main/cpp/jni_entry.cpp`, `JavaCollector.kt`, `Collector.kt`, `scorer/src/droidtells_score/schema/report-v1.schema.json`, `scorer/src/droidtells_score/report.py`, `scorer/tests/test_report.py`, `CHANGELOG.md`

**Interfaces:**
- Produces (report keys):
  - `gpu.vulkan.devices` (source `native`): array of objects `{name: string, type: integer, vendor_id: integer, device_id: integer, api_version: string}`; `type` is `VkPhysicalDeviceType` (0 OTHER, 1 INTEGRATED, 2 DISCRETE, 3 VIRTUAL, 4 CPU). `absent` when the loader is missing or reports no device.
  - `gpu.gl.vendor`, `gpu.gl.renderer`, `gpu.gl.version` (source `java`, strings).
  - `build.soc_manufacturer`, `build.soc_model` (source `java`, strings; `absent` below API 31 or when the value is `Build.UNKNOWN`).
  - `report.py` value kind `vulkan_devices` with a checker requiring exactly those fields and types.
- Produces (JNI): `external fun collectVulkanRaw(): Array<String>` on `GpuCollector`, returning `[status, message, (name, type, vendor_id, device_id, api_version) * n]` with integers in decimal; `status` is `present`/`absent`/`error`.

- [ ] **Step 1: Write the failing Kotlin tests** in `GpuCollectorTest`: `decodeVulkan(arrayOf("present", "", "llvmpipe (LLVM 21.1.2, 256 bits)", "4", "65541", "0", "1.3.255"))` gives one object with `type` 4 and `vendor_id` 65541 (the name keeps its comma); `("absent", "")` → `absent`; `("error", "dlopen failed")` → `error` with that message; a ragged array (`size - 2` not a multiple of 5) or a non-numeric `type` → `error`; `collect(vulkanLoader = { throw UnsatisfiedLinkError("x") })` → `gpu.vulkan.devices` is `error`, no exception.
- [ ] **Step 2: Write the failing Python tests** in `test_report.py`: a report with a valid `gpu.vulkan.devices` validates; a device missing `vendor_id`, or with `type` as a string, is rejected by the schema and is `malformed` in a `Report` built directly.
- [ ] **Step 3: Run both** (`./gradlew testUniversalDebugUnitTest`, pytest on `test_report.py`) and confirm they fail.
- [ ] **Step 4: Implement `collect_vulkan()` in `probes/vulkan.cpp`.** `dlopen("libvulkan.so", RTLD_NOW | RTLD_LOCAL)`, `vkGetInstanceProcAddr` → `vkCreateInstance` (API 1.0, no layers or extensions) → `vkEnumeratePhysicalDevices` → `vkGetPhysicalDeviceProperties`; `api_version` as `major.minor.patch`; destroy the instance and `dlclose` on every path. Do not link `-lvulkan` (a missing loader must be a signal, not a load failure of `libdroidtells.so`). The JNI wrapper lives in `jni_entry.cpp`.
- [ ] **Step 5: Implement `GpuCollector.collect(vulkanLoader, glReader): Map<String, Signal>`** with `decodeVulkan` pure and the EGL probe as the default `glReader`: `EGL14` display, an ES2 pbuffer config, a 1×1 pbuffer surface and context, `GLES20.glGetString` for vendor, renderer and version; release display, surface and context in `finally`. Add the SoC keys to `JavaCollector`; call `GpuCollector` from `Collector.run`.
- [ ] **Step 6: Add the schema `$defs`** (`vulkan_devices_signal`) and the new keys, then the `VALUE_TYPES` entries.
- [ ] **Step 7: Run** Android tests + builds and the full pytest; all pass.
- [ ] **Step 8: Commit** `feat(app): collect Vulkan devices, GL strings and the SoC` with the changelog line.

### Task 2: Sensor and hardware collectors

**Files:**
- Create: `collect/SensorCollector.kt`, `collect/HardwareCollector.kt`, `collect/RunningStats.kt`; tests `SensorCollectorTest.kt`, `HardwareCollectorTest.kt`, `RunningStatsTest.kt`
- Modify: `Collector.kt`, schema, `report.py`, `scorer/tests/test_report.py`, `CHANGELOG.md`

**Interfaces:**
- Produces (report keys, source `java` unless noted):
  - `sensors.features`: string array, every system feature starting with `android.hardware.sensor.`, sorted.
  - `sensors.list`: array of objects `{type: integer, string_type: string, name: string, vendor: string, version: integer, max_range: number, resolution: number, min_delay_us: integer}`, in `getSensorList(TYPE_ALL)` order.
  - `sensors.accel.stats`: object `{samples: integer, distinct_x: integer, distinct_y: integer, distinct_z: integer, var_x: number, var_y: number, var_z: number, dt_mean_ms: number, dt_sd_ms: number}`; `absent` when there is no accelerometer or no event arrived.
  - `hw.mem_total_kb` (integer, `/proc/meminfo` `MemTotal`), `hw.display` (object `{width_px, height_px, density_dpi}`: the default display's largest supported mode, width ≤ height, density `DisplayMetrics.DENSITY_DEVICE_STABLE`), `hw.cpu.count` (integer, from `/sys/devices/system/cpu/possible`), `hw.cpu.max_freq_khz` (integer array, per CPU in order, `cpuinfo_max_freq`; `absent` if none is readable), `hw.camera.facing` (string array, `back`/`front`/`external` per `CameraManager.cameraIdList` entry).
  - `report.py` value kinds `sensor_list`, `accel_stats`, `display`, `integer_array`, each with a field-and-type checker.
- Produces (Kotlin): `class RunningStats { fun add(x: Double); val count: Long; val mean: Double; val variance: Double }` (Welford, population variance); `fun accelStats(samples: List<FloatArray>, timestampsNs: List<Long>): JsonObject`.

- [ ] **Step 1: Write the failing tests.** `RunningStats`: [2, 4, 4, 4, 5, 5, 7, 9] → mean 5.0, variance 4.0; one value → variance 0.0. `accelStats` on 200 identical samples → `distinct_*` 1, `var_*` 0.0; on samples with noise → `distinct_x` > 1. Timestamps 10 ms apart ± 0 → `dt_mean_ms` 10.0, `dt_sd_ms` 0.0. Parsers: `parseMemTotalKb("MemTotal:        2531840 kB\n...")` = 2531840; `parsePossibleCpus("0-7\n")` = 8, `"0-3,6-7"` = 6; `normalizeDisplay(2400, 1080, 420)` → width 1080, height 2400. Sampling: `sampleAccelerometer(source = <fake that never emits>, timeoutMs = 50)` returns within 1 s with zero samples, and the collector maps that to `absent`. A collector whose `SensorManager` access throws gives `error` for the three `sensors.*` keys only.
- [ ] **Step 2: Write the failing Python schema/type tests** for each new key (valid object accepted; missing field or wrong type rejected and `malformed`).
- [ ] **Step 3: Run them** and confirm they fail.
- [ ] **Step 4: Implement.** Accelerometer: register on a dedicated `HandlerThread` at a 10 000 µs period, stop at 200 events or 5 s, always unregister and quit the thread. Hardware and sensor reads each in their own `guarded` block (the `JavaCollector` pattern). No new permissions in the manifest.
- [ ] **Step 5: Wire** both collectors into `Collector.run`, add schema and `VALUE_TYPES`.
- [ ] **Step 6: Run** Android tests + builds and the full pytest; all pass.
- [ ] **Step 7: Commit** `feat(app): collect sensors and hardware specs` with the changelog line.

### Task 3: Measure the stock AVD with the new collector

**Files:**
- Modify: `docs/notes/avd-gpu-sensors-hardware.md` (new section "What the app sees (M2b collector)"), `CHANGELOG.md`

- [ ] **Step 1: Build both debug APKs** and run `python lab/run.py --image 36.0 --method baseline-stock --flavor both --results-dir <scratch dir outside the repo>` (throwaway AVD; AVD rules in `AGENTS.md`).
- [ ] **Step 2: Record per flavor** the values of every new key: Vulkan devices (type, vendor ID), GL strings, sensor features vs list, accelerometer stats (are the samples constant? the sample count and `dt` statistics), memory, display, CPU, cameras. Note any key that is `error` under `armOnly` and its message.
- [ ] **Step 3: Write the note section** with those values, and say which rule thresholds in Task 4 they confirm or contradict. If the AVD accelerometer is not constant, stop and report (Task 4's `accel_constant` depends on it).
- [ ] **Step 4: Commit** `docs(notes): record what the M2b collector reads on the stock AVD`. The scratch results are not committed (Task 7 commits the final runs).

### Task 4: Policy v3, `gpu` and `sensors` rules

**Files:**
- Create: `scorer/src/droidtells_score/weights/v3.yaml`, `rules/gpu.py`, `rules/sensors.py`, `scorer/tests/test_gpu.py`, `scorer/tests/test_sensors.py`, `docs/families/gpu.md`, `docs/families/sensors.md`
- Modify: `weights.py` (default `v3`), `rules/__init__.py`, `scorer/tests/test_engine.py` and any test pinned to `v2` as the default, design 5.3 (`weights/v3.yaml`), `CHANGELOG.md`

**Interfaces:**
- Consumes: the Task 1 and Task 2 keys.
- Produces: `rules.gpu` (`FAMILY = "gpu"`, `KEYS` = the `gpu.*` keys and `build.soc_manufacturer`), `rules.sensors` (`FAMILY = "sensors"`, `KEYS` = the three `sensors.*` keys); `load_weights()` returns v3.
- Findings (v3):

| Code | Family | Weight | Consistency | Fires when |
| :--- | :--- | ---: | :--- | :--- |
| `vulkan_cpu_device` | gpu | 3.0 | false | at least one Vulkan device and every device has type 4 (CPU) |
| `vulkan_desktop_gpu` | gpu | 3.0 | false | any device has type 2 (discrete) or 3 (virtual) |
| `gpu_vendor_soc_mismatch` | gpu | 2.0 | true | `build.soc_manufacturer` is in the table below and no type-1 (integrated) device has one of its vendor IDs |
| `sensor_feature_without_sensor` | sensors | 1.5 | true | a declared feature in the table below has no sensor of its type |
| `accel_constant` | sensors | 2.5 | false | `samples` ≥ 50 and `distinct_x`, `distinct_y`, `distinct_z` are all 1 |

  SoC manufacturer → expected Vulkan vendor IDs (case-insensitive): `QTI`, `Qualcomm` → `0x5143`; `Google` → `0x13B5`, `0x1010`; `Mediatek` → `0x13B5`, `0x1010`; `Samsung` → `0x13B5`, `0x144D`; `Spreadtrum`, `Unisoc` → `0x13B5`, `0x1010`. Another manufacturer: no check. Type 0 (OTHER) never fires.
  Feature → sensor type: `accelerometer` 1, `compass` 2, `gyroscope` 4, `light` 5, `barometer` 6, `proximity` 8, `relative_humidity` 12, `ambient_temperature` 13 (permission-gated types excluded; only "feature but no sensor", never the reverse).

- [ ] **Step 1: Write the failing tests.** For each finding: the firing case and the closest non-firing case (one integrated Qualcomm device with `QTI` → silent; a Mali device with `QTI` → `gpu_vendor_soc_mismatch`; OTHER-only → silent; 49 constant samples → silent; one noisy axis → silent; a `light` sensor without the feature → silent). The stock AVD shape measured in Task 3 → `vulkan_cpu_device` and (if constant) `accel_constant`. Engine: a committed real-phone report under v3 → the three new families `NOT_OBSERVED` with no issues and `virtual` still `likely_real` 0.0; the stock universal fixture with the Task 3 GPU values added → `virtual` `likely_virtual` and corroborated. Render: a device named `<b>|x` appears escaped in `render_markdown`.
- [ ] **Step 2: Run** and confirm they fail.
- [ ] **Step 3: Write `v3.yaml`** (v2 plus the Global Constraints values and the table above) and the two rule modules; register them in `rules.MODULES`.
- [ ] **Step 4: Write `docs/families/gpu.md` and `docs/families/sensors.md`:** each finding, the emulator trait it maps to, the evidence (Task 3 note, research note) and the known gaps (decisions 2 and 3).
- [ ] **Step 5: Run** the full pytest (firmware gate included) and `rescore results --check`; the check now reports every run stale (policy version), which Task 7 regenerates. Confirm with `--json` that no committed verdict changes.
- [ ] **Step 6: Commit** `feat(scorer): policy v3 with gpu and sensors rules`.

### Checkpoint R (coordinator, maintainer approval required)

Ask the maintainer whether to run the M2b debug APKs on the Pixel 7 (rebooted clean, verified locked with no root at run time → `baseline-real`) and the Xiaomi 12 (labelled by its state at run time), using `lab/run.py --device`. Show the scores and the `hw.*`, `gpu.*` and `sensors.*` values. They feed Task 5; committing those runs is a separate approval (Task 7).

### Task 5: Device spec database and `hardware_specs` rules

**Files:**
- Create: `scorer/src/droidtells_score/devices/pixel-7.json`, `devices/xiaomi-12.json`, `devices/README.md`, `scorer/src/droidtells_score/devices.py`, `rules/hardware_specs.py`, `scorer/tests/test_hardware_specs.py`, `docs/families/hardware_specs.md`
- Modify: `pyproject.toml` (package data `devices/*.json`), `weights/v3.yaml`, `rules/__init__.py`, design 5.1 (`devices/` location), `CHANGELOG.md`

**Interfaces:**
- Consumes: `build.model`, `build.soc_manufacturer`, `build.soc_model`, the `hw.*` keys.
- Produces: `devices.lookup(model: str) -> DeviceSpec | None` (exact `Build.MODEL` match against each entry's `models` list, case-sensitive); `DeviceSpec` fields `models`, `soc_manufacturer`, `soc_model`, `mem_total_kb_min`, `mem_total_kb_max`, `displays` (list of `[width_px, height_px]`), `density_dpi` (list), `cpu_count`, `cpu_max_freq_khz` (sorted distinct list), `min_back_cameras`, `min_front_cameras`, `sources` (list of strings saying where each value comes from). Every field except `models` and `sources` is optional; an absent field is not checked.
- Findings (v3, family `hardware_specs`, all `consistency: true`): `hw_soc_mismatch` 2.0, `hw_memory_mismatch` 1.5, `hw_display_mismatch` 1.5, `hw_cpu_mismatch` 1.5, `hw_camera_mismatch` 1.0. Each fires only when the model has an entry, the entry has the field and the report has the key present, and the values disagree; an unknown model produces no finding and no issue.

- [ ] **Step 1: Write the entries.** Values from checkpoint R's runs where approved, otherwise public specifications; every value names its source in `sources`. Memory as a range covering every RAM variant of the model (the kernel reserves memory, so `MemTotal` is below the marketed size). Displays: every supported panel resolution. Density: the stock default. `models`: every model code of the device sold under that entry.
- [ ] **Step 2: Write the failing tests**: each finding's firing case (a report claiming `Pixel 7` with the stock AVD's `hw.*` values fires the soc, memory, display and cpu findings); the Review Focus 5 variations stay silent (lower mode in use but the largest mode matches; `2201123C`; the 12 GB variant; five camera IDs including logical ones); `Pixel 7a` and the AVD model → no lookup, no finding; an entry without `soc_model` → no soc check; the four committed real-phone reports → silent.
- [ ] **Step 3: Run**, confirm they fail; implement `devices.py` (loaded from package data, validated: unknown field or wrong type → `ValueError` naming the file) and the rule module.
- [ ] **Step 4: Write `docs/families/hardware_specs.md`** (why consistency with the claimed model, the database format, how to add a device, the sources rule, the known gap: a spoofer who also fakes `hw.*` reads, M2c).
- [ ] **Step 5: Run** the full pytest; commit `feat(scorer): hardware_specs rules and the first device entries`.

### Task 6: In-app evidence view

**Files:**
- Create: `app/src/main/assets/families.json`; `app/src/main/kotlin/io/leemikepop/droidtells/ui/Evidence.kt` (model), `ui/EvidenceScreen.kt` (Compose); `app/src/test/kotlin/io/leemikepop/droidtells/ui/EvidenceTest.kt`; `scorer/tests/test_app_families.py`
- Modify: `MainActivity.kt` (use the new screen; headless path unchanged), `CHANGELOG.md`

**Interfaces:**
- `families.json`: `{"axes": {"virtual": [<family>...], "identity": [<family>...]}, "families": {"<family>": {"title": "<English title>", "keys": [<key>...]}}}`.
- `fun groupEvidence(report: Report, families: FamilyIndex): List<AxisEvidence>`; `AxisEvidence(axis: String, families: List<FamilyEvidence>)`; `FamilyEvidence(id, title, rows: List<EvidenceRow>, present: Int, absent: Int, error: Int, missing: Int)`; `EvidenceRow(key, status, value: String?)` where `status` is `present`/`absent`/`error`/`missing`; keys in the report but in no family go to a final `other` group.

- [ ] **Step 1: Write `test_app_families.py`** (failing until the asset exists): the asset's axes equal policy v3's axes, and each family's keys equal its rule modules' `KEYS` plus its absent-weighted keys, in any order.
- [ ] **Step 2: Write the failing `EvidenceTest`**: a report with one key per status and one unknown key groups into the right families with the right counts; a family key the report lacks is a `missing` row; values longer than 300 characters are cut with `…`; the real asset (read from `src/main/assets/families.json`) parses.
- [ ] **Step 3: Implement** the asset, the model and the screen, in TamperProbe's structure: a header ("Raw evidence — scored on the host by droidtells-score"), then per axis one card per family with its title and counts (`12 present · 2 absent · 1 error`), tapping a card expands its rows (key, status, value in monospace; error rows show the message). Colour by status only (no verdict colours). No scoring code in the app.
- [ ] **Step 4: Run** Android tests + builds and the full pytest; install on a throwaway AVD (`baseline-stock` style, no lab run needed), take one screenshot of the expanded `gpu` card, and attach it to the task report (not committed).
- [ ] **Step 5: Commit** `feat(app): show the collected evidence grouped by family`.

### Task 7: Final runs, rescore and documentation

**Files:**
- Create: `results/<run-id>/` for two new `baseline-stock` runs (API 36.0, both flavors); real-phone runs only with the maintainer's approval of those results
- Modify: every committed `results/*/score.json` and `summary.md` (rescore), `README.md` (results table, families, `devices/`), `docs/notes/avd-gpu-sensors-hardware.md` (if values changed since Task 3), `CHANGELOG.md`

- [ ] **Step 1: Run** `python lab/run.py --image 36.0 --method baseline-stock --flavor both` with the final APKs. Expected: both flavors `virtual` `likely_virtual` (corroborated by `abi_translation` plus `gpu` and/or `sensors`), `identity` `consistent`. If not, stop and report the scores.
- [ ] **Step 2: Rescore** with `droidtells-score rescore results`; confirm every old run's verdicts are unchanged (only `policy_version` and the new family cards change).
- [ ] **Step 3: Update README** (results table with the new runs, the families list, how to add a `devices/` entry) and finish the changelog entry (What/Why/Where/Verified/Follow-ups: decisions 2 and 3, M2c, M2d).
- [ ] **Step 4: Run every `AGENTS.md` check** (pytest, validate, redact, `rescore --check`, Gradle) and record the outputs.
- [ ] **Step 5: Commit** `feat(results): stock AVD runs with the M2b collector, rescore under policy v3`.
