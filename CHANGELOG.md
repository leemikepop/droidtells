# Changelog

Every committed change has an entry here (see [AGENTS.md](AGENTS.md#record-every-change)). Newest first.

## 2026-12-06

### Milestone 2b: GPU, sensors, hardware specs and the in-app evidence view

Branch `feat/m2b-gpu-sensors-hardware`.

- **What:** milestone 2b of the design, per the plan
  `docs/superpowers/plans/2026-12-06-droidtells-m2b-gpu-sensors-hardware.md`:
  - Task 1: `GpuCollector` (Vulkan devices through a run-time `dlopen` of `libvulkan.so`, GL vendor, renderer
    and version from an EGL pbuffer), `build.soc_manufacturer` and `build.soc_model`, schema
    `vulkan_devices_signal` and the `vulkan_devices` value kind in `report.py`.
  - Task 2: `SensorCollector` (`sensors.features`, `sensors.list`, `sensors.accel.stats` from 200 events or 5 s
    on a dedicated `HandlerThread`, always unregistered), `HardwareCollector` (`hw.mem_total_kb`, `hw.display`,
    `hw.cpu.count`, `hw.cpu.max_freq_khz`, `hw.camera.facing`), `RunningStats`; schema defs and the
    `sensor_list`, `accel_stats`, `display`, `integer_array` value kinds (`number` accepts int or float but not
    bool or non-finite). Sensor names and vendors are collected raw; no new permissions.
  - Task 3: measured the stock AVD (API 36.0 x86_64) with the new collector and recorded it in the section
    "What the app sees (M2b collector)" of `docs/notes/avd-gpu-sensors-hardware.md`: one Vulkan CPU device
    (type 4), SwiftShader GL strings, 200 constant accelerometer samples at a 10 ms `dt`, no feature without a
    sensor, no `error` key under `armOnly`; 12 Goldfish sensors from "The Android Open Source Project", 6 fusion
    sensors from "AOSP" (type 3 appears twice).
  - Task 4: policy v3 (`weights/v3.yaml`, now the default; `v2.yaml` stays loadable): `virtual` families are
    `abi_translation`, `gpu`, `sensors`, `hardware_specs` (caps 4.0, 4.0, 3.0, 4.0 at first; final caps 4.0, 4.0, 2.0, 3.0, see the fix wave below), malformed weight 2.0 per new
    family, no absent weights for the new keys, all v2 values unchanged. Rules `gpu` (`vulkan_cpu_device` 3.0,
    `vulkan_desktop_gpu` 3.0, `gpu_vendor_soc_mismatch` 2.0; Samsung also accepts vendor ID `0x1002`, Xclipse)
    and `sensors` (`sensor_feature_without_sensor` 1.5, `accel_constant` 2.5, later 1.5); `docs/families/gpu.md` and
    `sensors.md`; design 5.1/5.3 and README name `weights/v3.yaml`.
  - Task 5 (superseded by the refinement bullet below for the entries' contents): device spec database `scorer/src/droidtells_score/devices.py` (loader and `lookup(model)`, exact
    case-sensitive `Build.MODEL` match, validated, `ValueError` names the file) with package data
    `devices/*.json` built from public specifications only: `pixel-7.json` (`Pixel 7`; `Google`/`GS201`, 8 cores,
    1080x2400, MemTotal 6600000..8388608 kB) and `xiaomi-12.json` (`2201123G`, `2201123C`; 8 cores, 1080x2400,
    MemTotal 6600000..12582912 kB; no SoC fields); `density_dpi` and `cpu_max_freq_khz` are in neither. Rules
    `hw_soc_mismatch` 2.0, `hw_memory_mismatch` 1.5, `hw_display_mismatch` 1.5, `hw_cpu_mismatch` 1.5,
    `hw_camera_mismatch` 1.0 (consistency checks, no weights version change); an unknown model or an absent key
    gives no finding and no issue. `docs/families/hardware_specs.md`, `devices/README.md`.
  - Task 5 refinement (checkpoint R, approved by the maintainer; both phones verified clean at run time): the
    entries now carry measured values. Pixel 7: `density_dpi` 420, `cpu_max_freq_khz` 1803000/2348000/2850000, SoC
    `Google`/`GS201` confirmed. Xiaomi 12 (`2201123G`): `soc_manufacturer` `QTI`, `soc_model` `SM8450`, `density_dpi`
    440, `cpu_max_freq_khz` 1785600/2496000/2995200. Memory ranges, displays and camera minimums unchanged (measured
    values fall inside). Tests use the measured values as genuine reports; `docs/notes/real-device-observations.md`
    gains "M2b collector (2026-12-06)". Verified: `pytest -q` and with `-W error::SyntaxWarning`.
  - Task 6: in-app evidence view: `app/src/main/assets/families.json` (axes and families in policy v3 order, each
    family's title and the keys the scorer reads for it), `ui/Evidence.kt`, `ui/EvidenceScreen.kt` (header "Raw
    evidence - scored on the host by droidtells-score", one expandable card per family, coloured by row status
    only), `MainActivity` shows it in place of the prefix-grouped list; no scoring code in the app.
    `scorer/tests/test_app_families.py` keeps the asset equal to the scorer's families and keys. Fix round 1: a
    missing or corrupt `families.json` shows a note and one sorted group instead of crashing; the 300-character
    cut no longer splits a surrogate pair; `rules/gpu.py` KEYS lists `gpu.gl.vendor`, `gpu.gl.renderer`,
    `gpu.gl.version` as observations only.
  - Task 7: two new `baseline-stock` runs (API 36.0, both flavors) with the final APKs, every committed run
    rescored under policy v3, README (results, families, `devices/`), this entry. New runs
    `20261206T033930Z-baseline-stock-universal-api36.0` and `20261206T033945Z-baseline-stock-armOnly-api36.0`:
    both `virtual` `likely_virtual` 9.5 at the time, 8.5 after the fix wave (`abi_translation` 4.0 + `gpu` 3.0 +
    `sensors` 1.5; `hardware_specs`
    not observed on an AVD), `identity` `consistent` 0.0, ADT offline `review` 4.0. The six older runs keep their
    verdicts and scores (stock `universal` `review` 4.0, stock `armOnly` `likely_virtual` 4.0, the four real-phone
    runs `likely_real` and `consistent`); only `policy_version` and the new family entries changed.
    The redaction check (`droidtells_lab.redact`) matched 15 fractional digits of sensor floats in the new
    `summary.md` files as an IMEI; its 15-digit pattern now skips only the fractional digits of a decimal number
    (a run preceded by a digit and a dot; `lab/src/droidtells_lab/redact.py`, tests in
    `lab/tests/test_redact.py`); a bare 15-digit number, one after a label dot (`imei.356...`) and one at the
    end of a sentence are still flagged. The new runs' `app.commit` is the Task 6 head (`4a7f94e`) because the
    app code did not change after it.
- **Why:** design 8.6 (milestone 2 split): an AVD that is clean on ABI properties but runs on SwiftShader with
  constant sensors should be recognised from corroborating, independently measured families, and the checks
  against public device specs (`hardware_specs`, on the `virtual` axis) add an independent hardware family; the
  identity axis stays with `build_coherence`.
- **Where:** `app/` (collectors, evidence UI, `families.json`), `scorer/src/droidtells_score/`
  (`rules/gpu.py`, `rules/sensors.py`, `rules/hardware_specs.py`, `devices.py`, `devices/`, `weights/v3.yaml`,
  schema), `docs/families/`, `docs/notes/avd-gpu-sensors-hardware.md`, `docs/superpowers/plans/`,
  `lab/src/droidtells_lab/redact.py`, `results/` (two new runs; every `score.json` and `summary.md`),
  `README.md`.
- **Verified:** on the branch, with `PYTHONPATH="lab/src;scorer/src"`: `python -m pytest -q` 384 passed;
  `python -m droidtells_score.cli validate results/*/report.json` ok for all eight reports;
  `python -m droidtells_lab.redact --check results` clean; `python -m droidtells_score.cli rescore results` then
  `rescore results --check` exit 0 (eight runs current), old-run axis verdicts and scores identical to the
  committed v2 ones; `./gradlew testUniversalDebugUnitTest testArmOnlyDebugUnitTest assembleUniversalDebug
  assembleArmOnlyDebug` BUILD SUCCESSFUL. Lab run: `python lab/run.py --image 36.0 --method baseline-stock
  --flavor both` (throwaway AVD, deleted afterwards).
- **Real-phone runs (checkpoint R, 2026-12-06):** four `baseline-real` runs committed unchanged under `results/`
  (Pixel 7 and Xiaomi 12 `2201123G`, both flavors): `likely_real` 0.0 / `consistent` 0.0, ADT `low_risk` 0, every
  new rule silent. Verified: `rescore results` then `rescore results --check` exit 0 (twelve runs current, no
  other run's verdict changed); `droidtells_score.cli validate results/*/report.json` ok; `redact --check results`
  exit 0; `python -m pytest -q` passed (also with `-W error::SyntaxWarning`).
- **Final review fix wave (same branch):** (1) coordinator ruling F1: `hardware_specs` cap 4.0 to 3.0 (design 5.3
  asks for caps of about 1.2 to 1.5 times the family's largest weight; at 4.0 three consistency findings of one
  family reached `likely_virtual` alone). (2) Ruling F2: `accel_constant` 2.5 to 1.5 and `sensors` cap 3.0 to 2.0
  until the M2d calibration, so no single sensors finding reaches `review` (2.0) or `likely_virtual`; tests,
  `docs/families/sensors.md`, README updated. (3) `rescore results`: only the two `20261206T*-baseline-stock-*`
  runs change verdict-relevant numbers (`sensors` 2.5 to 1.5, `virtual` 9.5 to 8.5, still `likely_virtual`); every
  other run's score.json and summary.md change only in the recorded family caps (`sensors` 3.0 to 2.0,
  `hardware_specs` 4.0 to 3.0). (4) New hard gate `scorer/tests/test_committed_results_gate.py`: every committed
  run is scored with the default policy by its manifest method (`baseline-real` and `real-rooted` are
  `likely_real` and `consistent`; `baseline-stock` runs with `gpu.vulkan.devices` are `likely_virtual`; older
  stock runs keep their committed verdicts). (5) `docs/families/gpu.md` and `sensors.md` carry the measured real
  values; a known gap notes that a driver crash in the in-process Vulkan probe cannot be caught. (6)
  `rules/gpu.py`: `_PCI_ARM_ALT` renamed `_IMG` (0x1010 is Imagination Technologies). (7) `rules/hardware_specs.py`:
  memory and core count are checked when the report holds whole floats such as `2531840.0` (the schema accepts
  them); test added. (8) The real-phone silence test in `test_hardware_specs.py` is renamed
  `test_committed_real_phone_reports_raise_no_hardware_finding` and covers every committed real run. (9) README
  run count (twelve), the verified-clean `baseline-real` Pixel 7 and Xiaomi 12 runs, `devices/` entries may hold
  measured and/or cited values with sources. (10) Design 8.6: the Xiaomi 12 verified-clean re-run was done in M2b
  (2026-12-06); M2d keeps the rooted-phone check and the calibration.
  Verified: `pytest -q` 402 passed (also with `-W error::SyntaxWarning`); `rescore results --check` exit 0 after
  `rescore results`; `validate`, `redact --check` and the Gradle build as listed in the fix report.
- **Follow-ups:**
  - Checkpoint R is done (2026-12-06, maintainer approved): both phones were verified clean at run time
    (bootloader locked, verified boot green, `release-keys`, no `su`), so the four runs are `baseline-real`; all
    new rules were silent and the device entries were refined from them. Rooted-phone M2b check: M2d, with a lab
    fallback for `run-as` (the Xiaomi 12's temporary root blocked it for the shell, so the lab could not read the
    report until a reboot).
  - Re-measure both device entries on the next firmware (exact cpu frequencies and density).
  - M2d calibration also needs a budget phone with a coarse accelerometer (the Pixel 7 showed only 5 to 10
    distinct values per axis), before `accel_constant` and the `sensors` cap are raised.
  - Absent weights for the new keys and calibration of the new weights move to M2d; GL strings and timing
    jitter stay observations only.
  - M2c: `spoof_traces` and the negative controls.
  - Known gaps are listed in `docs/families/gpu.md`, `sensors.md` and `hardware_specs.md`.

## 2026-12-04

### M2a follow-up: platform-independent nesting bound and two rule fixes

Branch `fix/m2a-hardening`.

- **What:** (1) The renderers refuse a value nested deeper than 64 levels with a `RenderError`
  ("malformed policy v2 score: nesting deeper than 64"), checked by an iterative walk before serialising;
  the `RecursionError` catch stays as a second line of defence. (2) `build_coherence`: a codename
  fingerprint (SDK 30 and later) whose `release_or_codename` key is in the report but is `absent` or
  `error` now fires `fingerprint_incoherent`; only a report without the key is tolerated. (3)
  `partition_identity_mismatch`: the device-prop exemption now needs both `ro.product.vendor.device` and
  `ro.product.odm.device` present and equal to the claimed device (and the brand check as before).
- **Why:** CI on `main` failed after the M2a merge: `test_deeply_nested_evidence_is_a_render_error` and
  `test_cli_deeply_nested_evidence_is_one_line_exit_2` relied on `json.dumps` raising `RecursionError` for
  5000-deep input, which Python 3.13 on Linux does not (it passed on Windows). Rulings I, J and K close
  two detection bypasses: an `error` read of `release_or_codename` was tolerated like a missing key, and
  rewriting only `ro.product.vendor.device` silenced the partition identity rule.
- **Where:** `scorer/src/droidtells_score/render.py`, `scorer/src/droidtells_score/rules/build_coherence.py`,
  `scorer/tests/test_render.py`, `scorer/tests/test_build_coherence_v2.py`,
  `docs/notes/partition-rule-firmware-study.md` (known gaps; the scorer rule is now stricter than
  `tools/firmware/evaluate.py` A3, which is unchanged).
- **Verified:** `python -m pytest -q`: 319 passed, including the genuine-firmware gate
  (`test_no_genuine_firmware_build_produces_a_signal`); `droidtells_score.cli validate results/*/report.json`
  all ok; `droidtells_score.cli rescore results --check` exit 0 (the six committed scores unchanged);
  `droidtells_lab.redact --check results` exit 0. The new tests fail on the previous code (nesting bound, `error`
  read, single-prop rewrite) and pass now. The CI run on Linux is to be checked after merging.
- **Follow-ups:** a spoof that rewrites both device props to the claimed device and keeps the brand still
  passes `partition_identity_mismatch` while the vendor fingerprints name the AVD, and so does a spoof that
  deletes every vendor-side fingerprint and rewrites both props (genuine Motorola/Lenovo builds need that
  path); both are known gaps in the study note. Review of this branch: ready to merge, no Critical or
  Important findings.

### Milestone 2a: evidence model, two axes, build coherence v2

Branch `feat/m2a-evidence-model`. One entry for the milestone; the bullets are grouped by implementation
task (1 to 7, in order). Overall: **What** is the evidence model, the two axes (`virtual`, `identity`),
build coherence v2 and the rescore command; **Why** is that the v1 partition rule gave every real phone a
false 1.5 and one verdict mixed two questions; **Where** and **Verified** are per task below; **Follow-ups**
are at the end of the entry (task 7).

- **What (task 1):** the genuine-firmware property dataset (96 builds, 89 devices) and the study tooling are
  committed. `scorer/tests/firmware.py` loads the rows and turns each into a schema-valid report
  (`row_to_report`: `build.*`, plus `prop.*` for the 11 properties the collector reads and the 15 that
  build coherence v2 adds; empty or missing values are `absent`); `test_firmware_dataset.py` checks the
  dataset shape and that it has no identifier columns.
- **Why:** the maintainer decided that the whole dataset is a regression fixture (property values only, no
  firmware files); the new rules must fire on none of its rows.
- **Where:** `data/firmware/` (`genuine_devices.{json,csv}`, `avd_vendor_props.txt`, README),
  `tools/firmware/` (`dl.py`, `catalog.py`, `batch.py`, `remanifest.py`, `build_dataset.py`,
  `characterize.py`, `evaluate.py`, `idformat.py`, `selection*.txt`, README),
  `scorer/tests/firmware.py`, `scorer/tests/test_firmware_dataset.py`, `.gitignore` (`firmware-work/`).
  The scripts keep their logic; hard-coded paths became `--work-dir`, `--repo`, `--data-dir`, `--out-dir`.
- **Verified:** `python -I tools/firmware/evaluate.py --repo .` reproduces the study's `eval_summary.txt` and
  `eval_genuine.csv` byte for byte (the proposed rules fire on 0 of 96 genuine builds, the v1 rule on 58);
  `pytest` passed including the 4 dataset tests; `droidtells_score.cli validate results/*/report.json` all
  ok; `droidtells_lab.redact --check results` clean.
- **Follow-ups:** later tasks type the new properties in the schema and collector, port `evaluate.py`'s rules
  into the scorer, and add their lines here.
- **What (task 2):** the collector reads the 15 properties build coherence v2 needs (system_ext, vendor_dlkm,
  odm_dlkm, system_dlkm fingerprints; vendor/odm device; system, system_ext, product, vendor build ids;
  vendor release; board and vendor API levels; `release_or_codename`). They are typed strings in the report
  type and schema. `ro.bootimage.*` and `ro.odm.build.*` ids are not read: apps cannot read them.
- **Why (task 2):** the five build coherence v2 rules compare partition fingerprints, build ids and API levels
  that the v1 collector did not read; without them the rules have nothing to evaluate on a real device.
- **Where (task 2):** `app/src/main/cpp/probes/props.cpp`, `NativeCollector.kt` (`KEYS`),
  `scorer/src/droidtells_score/report.py`, `schema/report-v1.schema.json`, `scorer/tests/test_report.py`.
- **Verified (task 2):** `pytest` passed, `droidtells_score.cli validate results/*/report.json` all ok,
  `droidtells_lab.redact --check results` clean, and `./gradlew testUniversalDebugUnitTest
  testArmOnlyDebugUnitTest assembleUniversalDebug assembleArmOnlyDebug` BUILD SUCCESSFUL.
- **What (task 3):** reference policy v2 and the evidence model. `weights/v2.yaml` replaces `v1.yaml`
  (default `load_weights("v2")`): axes `virtual` (`abi_translation`) and `identity` (`build_coherence`),
  each with thresholds likely 4.0 / review 2.0 and its three verdicts; strength bands moderate 2.0 /
  strong 3.0; the v1 caps, finding, absent and malformed weights unchanged; the five build coherence v2
  findings added (`partition_identity_mismatch` 1.5, `partition_build_mismatch` 2.0,
  `vendor_build_newer_than_system` 1.5, `partition_props_incoherent` 1.5, `release_sdk_mismatch` 2.5, all
  consistency checks; no rule produces them yet). `partition_fingerprint_mismatch` stays until task 4.
  A policy with a family in no axis, in two axes, or an axis family without a cap is rejected, and the
  engine refuses a policy that lacks the family of a rule.
  `score_report` now returns a `ScoreResult` with `policy_version`, one `AxisAssessment` per axis and one
  `FamilyAssessment` per family (outcome, strength, score, cap, SIGNAL records, observations of every key
  the family reads, an empty RESEARCH list, issues); `to_dict()` is JSON-ready and ordered by the policy.
  Issues arise only from an absent-weighted key that is not present, a malformed key (once per key, the
  family's malformed weight), or a raising rule (`failed`, outcome `FAILED`); any other absent or errored
  key is an observation. Changed behaviour: a malformed value of an absent-weighted key is charged the
  malformed weight only (v1 also added the absent weight, 3.0 instead of 2.0); it still costs more than
  dropping the key. The CLI summary shows both axes (a stopgap until the renderer), `--json` prints the
  new shape, and the lab run line shows `virtual <verdict> <score> | identity <verdict> <score> | ADT ...`
  and records `policy_version` as the manifest's `weights_version`.
- **Why (task 3):** design section 8.2 and 8.3: two questions, two assessments, and an evidence model in
  which only SIGNALs move a family's assessment.
- **Where (task 3):** `scorer/src/droidtells_score/weights/v2.yaml` (new), `weights/v1.yaml` (deleted),
  `weights.py`, `engine.py`, `cli.py`, `scorer/tests/conftest.py` (report and score fixtures; `codes()`
  reads SIGNALs), `test_engine.py`, `test_malformed.py`, `test_cli.py`, `lab/src/droidtells_lab/cli.py`,
  `lab/tests/test_lab_cli.py`, `test_results.py`, `test_redact.py`; README scoring rules; design section
  8.3 reworded to say exactly which keys raise issues (the code is the current state), and that strength
  counts SIGNAL weight only. Committed `results/*/score.json` are untouched (task 7 re-scores them).
- **Verified (task 3):** `pytest -q` 220 passed; `droidtells_score.cli validate results/*/report.json` all
  six ok; `droidtells_lab.redact --check results` clean. Under v2 the stock `universal` AVD is
  virtual `review` 4.0 / identity `consistent` 0.0, the stock `armOnly` AVD `likely_virtual` 4.0 /
  `consistent` 0.0, and the four real-phone runs `likely_real` 0.0 / `consistent` 1.5
  (`partition_fingerprint_mismatch`, `OBSERVED · WEAK`).
- **What (task 4):** build coherence v2. `partition_fingerprint_mismatch` is removed (rule, `v2.yaml`,
  tests) and replaced by the five rules of the firmware study: `partition_identity_mismatch`,
  `partition_build_mismatch`, `vendor_build_newer_than_system`, `partition_props_incoherent`,
  `release_sdk_mismatch`, ported from `tools/firmware/evaluate.py` (where the plan's wording differed, the
  script was followed: an id is AOSP-format only when every `-`-separated part is, and a codename release
  maps to its platform level, with SDK or SDK+1 accepted for `release_sdk_mismatch`). New helpers
  `fingerprint.release_api_levels` and `fingerprint.is_aosp_build_id`. `KEYS` lists every property the
  rules read (the new fingerprints, device props, split ids, vendor release, `release_or_codename`).
  `fingerprint_incoherent` changed (coordinator rulings D and D2): it no longer compares `build.release`
  when the fingerprint's release is a known platform codename (an exact key of `fingerprint.CODENAMES`,
  e.g. `Baklava`; a preview build such as the OnePlus `Baklava` row reports `15` there); a fingerprint
  release that is neither a known codename nor a numeric release that maps to an SDK level (`foo`,
  `baklava`) is itself a finding (`reason: unrecognised release`), so arbitrary text cannot silence the
  release and SDK checks; a present `ro.build.version.release_or_codename` must equal the fingerprint's
  release, and (ruling D3) a codename fingerprint on SDK 30 or later whose report read
  `release_or_codename` empty (`absent`) is a finding too (`reason: codename without
  release_or_codename`); a report without that key (older collector) is tolerated. The test helper
  `row_to_report` now leaves out `prop.*` keys the dataset has no column for (not collected) and keeps
  `absent` for empty values of existing columns, so the genuine preview row stays silent. Known gaps (a
  consistent codename rewrite reaches only `review`; `vendor_dlkm` alone can satisfy
  `partition_identity_mismatch`) are in the study note's Limitations.
  Cleanups from the task 3 review: the design names `weights/v2.yaml` instead of `v1.yaml`, the KEYS
  comments describe the v2 `malformed` issue, and an unused test fixture parameter is gone.
- **Why (task 4):** the v1 rule fired on 58 of 96 genuine builds and on every real-phone report; the new
  set fires on none (design section 8.5).
- **Where (task 4):** `scorer/src/droidtells_score/fingerprint.py`, `rules/build_coherence.py`,
  `rules/abi_translation.py` (comment), `weights/v2.yaml`, `scorer/tests/test_build_coherence_v2.py` (new),
  `test_fingerprint.py`, `test_rules.py`, `test_engine.py`, `test_firmware_dataset.py`,
  `scorer/tests/firmware.py`; `docs/notes/partition-rule-firmware-study.md` ("Rules (implemented in M2a)",
  the preview case, the dataset now committed, known gaps under Limitations); design sections 5.1 and 5.3
  (`weights/v2.yaml`). README's results paragraph and the committed `score.json` files described the
  v1 rule until task 7 re-scored them.
- **Verified (task 4):** `pytest -q` 268 passed, including the gate that no genuine firmware row and no
  committed stock-AVD or real-phone report produces a `build_coherence` finding; `droidtells_score.cli validate
  results/*/report.json` all six ok; `droidtells_lab.redact --check results` clean;
  `python -I tools/firmware/evaluate.py --repo . --out-dir <tmp>` reports the proposed set on 0 genuine
  rows; the scorer's rules and `evaluate.py`'s `PROPOSED` rules give identical findings on all 5592 inputs
  of that script (genuine rows, observed phones, stock images, every spoof scenario over every base).
  Re-scored (not committed): all six reports are identity `consistent` 0.0 with `build_coherence`
  `NOT_OBSERVED` (the four real-phone runs were `consistent` 1.5); virtual unchanged (stock `universal`
  `review` 4.0, stock `armOnly` `likely_virtual` 4.0, phones `likely_real` 0.0).
- **What (task 5):** presentation. `render.py` adds `render_text` and `render_markdown` (design section 8.3):
  a summary (one line or table row per axis, `score / likely`, the policy version, the ADT lines), then one
  card per family grouped by axis with `OUTCOME · STRENGTH`, its SIGNALs and issues in full, and the
  OBSERVATIONs as a count in text and a `<details>` table in Markdown. Every evidence value, observation
  value and key goes through one escaping helper (Markdown: HTML-escaped `& < >`, escaped `|`, backtick,
  backslash and brackets, newlines to spaces, nested values as compact JSON text; text: control characters
  and newlines collapsed so a value cannot forge a line). A score that is not v2 raises `RenderError`.
  The CLI prints the text by default, `--markdown` the Markdown, `--json` as before (the two are exclusive);
  a render error is one `error:` line and exit 2. The stopgap `_summary` is gone. Engine change (from the
  task 3 review): an observation of a malformed value now has status `malformed` (value kept) instead of
  `present`, matching its issue.
- **Why (task 5):** a verdict alone hides which family and signal produced it; the reader needs the evidence
  and the absent or malformed observations next to each outcome.
- **Where (task 5):** `scorer/src/droidtells_score/render.py` (new), `cli.py`, `engine.py` (`_observation`),
  `scorer/tests/test_render.py` (new), `test_cli.py`, `test_engine.py`.
- **Verified (task 5):** `pytest -q` 280 passed; `droidtells_score.cli validate results/*/report.json` all six
  ok; `droidtells_lab.redact --check results` clean; the CLI's text and Markdown output for the stock
  `armOnly` run were read by eye (see the task report).
  Hardening after review: Markdown shows RESEARCH records in a collapsed `Research (N)` table; every
  rendered value is capped at 500 characters, Unicode format characters (bidi overrides, zero-width) are
  dropped, score and weight cells are escaped, and a value that cannot be rendered (for example nested
  too deeply) is a `RenderError`, one `error:` line and exit 2. Verified: `pytest -q` 287 passed.
- **What (task 6):** the lab writes the new score and a summary. `write_results(..., summary)` also writes
  `summary.md` (UTF-8, LF) next to `report.json`, `score.json` and `manifest.json`; it is the Markdown
  rendering of the run (`render_markdown`, first heading names the run id), and a failed write still removes
  the partial run directory. `score.json["droidtells"]` is the v2 result; the manifest field stays named
  `weights_version` and holds the policy version (`v2`). The run line is
  `<run_id>: virtual <verdict> <score> | identity <verdict> <score> | ADT offline <decision> <score>`
  (`ADT error: ...` unchanged). A `ValueError` from the engine (policy/rule mismatch) or the renderer is now
  one `error:` line and exit 1 on both lab paths, not a traceback. `redact --check` now also scans every
  `summary.md` line for IMEI-like numbers, MAC addresses and e-mail addresses.
- **Why (task 6):** every committed run should carry its own readable summary, written by the same renderer
  that `rescore` uses, so a fresh run and a rescored run look the same.
- **Where (task 6):** `lab/src/droidtells_lab/{results,cli,redact}.py`, `lab/tests/test_{results,lab_cli,redact}.py`.
  Committed `results/` are untouched (task 7 re-scores them).
- **Verified (task 6):** `pytest -q` 294 passed; `droidtells_score.cli validate results/*/report.json` all
  six ok; `droidtells_lab.redact --check results` clean.
- **What (task 7):** `droidtells-score rescore <results-dir> [--check]` (new `rescore.py`) regenerates each
  run's `score.json` (`{"droidtells": <v2 result>, "adt": <ADT>}`) and `summary.md` (Markdown rendering,
  heading names the run id from `manifest.json`) from its `report.json`, with the same serialisation as the
  lab (the lab's `_dump` and summary writer now call the shared `dump_json_text` / `write_text`, so the two
  cannot drift). `--check` writes nothing and exits 1 naming every run whose files differ or are missing;
  an unreadable run is one `<run_id>: <error>` line and exit 2 while the other runs are still processed.
  The six committed runs were re-scored with it: `score.json` rewritten, `summary.md` added; `report.json`
  and `manifest.json` byte-unchanged (the manifests keep `weights_version: v1`, which records what scored
  them at the time). Verdict pairs now: stock AVD `universal` virtual `review` 4.0 / identity `consistent`
  0.0; stock AVD `armOnly` `likely_virtual` 4.0 / `consistent` 0.0; all four real-phone runs `likely_real`
  0.0 / `consistent` 0.0 with `build_coherence` `NOT_OBSERVED` (they were 1.5 under v1). CI runs
  `droidtells-score rescore results --check` after the report validation. README: two-axis scorer, family
  assessment, policy v2, rescore, results table with `virtual` and `identity` columns linking each
  `summary.md`, and the "1.5 is a false positive" paragraph replaced by a pointer to the firmware note.
  AGENTS.md "Build and test": adds the `rescore --check` step; the results rule changes from "never edit a
  report or score by hand" to "scores and summaries are regenerated only with `droidtells-score rescore` when
  the policy changes (design 8.4); reports and manifests are never edited" (maintainer decision, 2026-12-04).
  Hardening: `rescore` refuses (one `<run>: refusing symlink ...` line, exit 2, other runs still processed,
  also under `--check`) a run directory that is a symlink or resolves outside the results directory, and a
  `report.json`, `manifest.json`, `score.json` or `summary.md` that is a symlink, so a contributed
  `results/` cannot redirect a write. `.gitattributes` sets `results/** text eol=lf` so `rescore --check`
  compares equal on Windows checkouts with autocrlf.
- **Why (task 7):** the results policy of design section 8.4: committed scores must be reproducible from the
  reports and current under the policy, and CI must fail when they are not.
- **Where (task 7):** `scorer/src/droidtells_score/{rescore,cli}.py`, `scorer/tests/test_rescore.py`,
  `lab/src/droidtells_lab/results.py`, `.github/workflows/ci.yml`, `results/*/score.json` and new
  `results/*/summary.md`, `README.md`, `AGENTS.md`, `CHANGELOG.md`.
- **Verified (task 7, whole branch):** `python -m pytest -q` 311 passed (the new tests for rescore:
  idempotent, `--check` names a stale run and writes nothing, missing `summary.md` is stale, a bad run exits 2
  and the others are still written, LF and the lab's JSON serialisation); `droidtells_score.cli validate
  results/*/report.json` all six ok; `droidtells_lab.redact --check results` clean (now includes the six
  `summary.md`); `droidtells_score.cli rescore results --check` exit 0 after the refresh; `git diff --stat`
  of the results commit touches only `results/*/score.json` and adds `results/*/summary.md`; `./gradlew
  testUniversalDebugUnitTest testArmOnlyDebugUnitTest assembleUniversalDebug assembleArmOnlyDebug` BUILD
  SUCCESSFUL.
- **Why (cross-axis corroboration):** with one family per axis, an absent-only identity family no longer
  completes corroboration of the virtual axis. Example: stock `universal` with `build.fingerprint` dropped
  was v1 `likely_virtual` 5.0 and is now virtual `review` 4.0 plus identity `INCONCLUSIVE` 1.0.
- **Note (CRLF checkouts):** a working tree checked out with CRLF before `.gitattributes` landed reports
  stale under `rescore --check` until it is re-checked out.
- **What (final review fixes):** `rescore` refuses an ADT error (`score_with_adt` returns `{"error": ...}`):
  the run gets one line naming it, exit 2, nothing written for it, the other runs continue, and the error text
  (which can carry a local path) is not echoed. The compare and writes now sit inside the per-run `try`
  (a directory named `summary.md` is one line, exit 2, `score.json` untouched), both texts are computed
  first, and `write_text` writes through a temp file plus `os.replace` (the lab uses it too). A missing
  results directory is `error: ... is not a directory`, exit 2. `render_text` passes the axis name through
  `_flat`. README no longer says the report and score are both as recorded after the v2 rescore. `CODENAMES`
  and `docs/notes/partition-rule-firmware-study.md` say the table must be extended when a new Android
  preview ships (a genuine beta phone on an unlisted codename scores `fingerprint_incoherent` 2.5).
  Where: `scorer/src/droidtells_score/{rescore,render,fingerprint}.py`, `scorer/tests/test_rescore.py`,
  `README.md`, `docs/notes/partition-rule-firmware-study.md`. Verified: `pytest -q` 311 passed.
- **Follow-ups:** M2b (GPU, sensors, hardware), M2c (spoof traces, negative signals) and M2d (calibration)
  per design section 8.6. Re-running the Xiaomi 12 baseline after milestone 2 needs the maintainer's
  approval first (AGENTS.md: nothing on a real phone without it).

### Milestone 2 decisions and the M2a plan

- **What:** design section 8 "Milestone 2 amendments" records the maintainer's decisions on the research
  follow-ups, and the implementation plan for milestone 2a.
  - Catalog: `device-faker` leaves the v1 matrix (arm64-only release); `pif-custom-props` becomes
    `pif-scripts` (boot scripts only).
  - Two questions, two assessments: a `virtual` axis (`likely_virtual`/`review`/`likely_real`) and an
    `identity` axis (`likely_spoofed`/`review`/`consistent`), no single overall verdict.
  - Evidence model and presentation after the maintainer's TamperProbe: a family assessment of outcome
    (`OBSERVED`/`NOT_OBSERVED`/`INCONCLUSIVE`/`FAILED`) plus strength (`NONE`/`WEAK`/`MODERATE`/`STRONG`);
    SIGNAL/OBSERVATION/RESEARCH records and issues; raw report kept apart from the reference policy (v2);
    SIGNALs and issues shown, OBSERVATION and RESEARCH collapsed.
  - Results policy: committed scores are re-generated by a rescore command when the policy changes, and CI
    checks they are current.
  - The whole firmware dataset is committed as a regression fixture (property values only, no firmware
    files).
  - Milestone 2 is split into M2a (evidence model, build coherence v2), M2b (gpu, sensors, hardware), M2c
    (spoof traces, negative signals) and M2d (calibration).
- **Why:** answers the three pending follow-ups of "Milestone 2 research notes". Splitting the axes keeps a
  real phone with a spoofed identity from scoring `likely_virtual` on identity evidence alone.
- **Where:** `docs/superpowers/specs/2026-12-01-droidtells-design.md` (section 8),
  `docs/superpowers/plans/2026-12-04-droidtells-m2a-evidence-model.md`. Branch `docs/m2a-plan`.
- **Verified:** documentation only. The plan's expected verdicts were checked against the committed
  `score.json` files (stock AVD `review`/`likely_virtual` at 4.0 from `abi_translation`; all four real-phone
  runs at 1.5 from the replaced partition rule only).
- **Decisions (maintainer, 2026-12-04):** plan approved; the `AGENTS.md` results rule changes from "never edit
  a report or score by hand" to "scores and summaries are regenerated only with `droidtells-score rescore`"
  (applied in the M2a branch); M2a runs subagent-driven (one implementer and one reviewer per task). Branch
  `m1-skeleton` deleted locally and on GitHub (fully merged into `main`).
- **Follow-ups:** M2a implementation on branch `feat/m2a-evidence-model`.

### Milestone 2 research notes

- **What:** three research notes for milestone 2: AVD GPU/sensor/hardware measurements in three GPU modes,
  property-area format and spoof-trace candidate checks, and a firmware study (96 genuine builds) that
  replaces `partition_fingerprint_mismatch` with five rules.
- **Why:** milestone 2 rules and weights must rest on measured or sourced facts; the v1 partition rule fires
  on 58 of 96 genuine firmware builds and on both real phones.
- **Where:** `docs/notes/avd-gpu-sensors-hardware.md`, `docs/notes/property-area-spoof-traces.md`,
  `docs/notes/partition-rule-firmware-study.md`. Branch `docs/m2-research`.
- **Verified:** AVD measurements from three throwaway AVDs (created and deleted by the lab's `ThrowawayAvd`,
  no leftover emulator or AVD); the firmware evaluation re-run reproduces 58 v1 false positives and 0 for
  the proposed set; device_faker's and PlayIntegrityFork's ARM-only builds checked on GitHub.
- **Follow-ups (maintainer decisions pending):** what to do with device_faker and PlayIntegrityFork, which
  cannot run on the x86_64 AVD; whether a real phone with a spoofed identity should still be able to score
  `likely_virtual` (today one family with two consistency findings is enough); whether a minimal
  firmware-derived property fixture may be committed.

### Agent guide and change record

- **What:** added `AGENTS.md` (where the development documents are, the change-record rule, multi-agent
  rules, scope guardrails, git, build/test and AVD rules), `CLAUDE.md` (loads `AGENTS.md`) and this
  changelog, back-filled with the earlier changes.
- **Why:** the maintainer wants every change recorded so that work split across several agents leaves
  nothing out. Committed rather than ignored so that agents in git worktrees see them.
- **Where:** `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`. Branch `docs/agents-guide`.
- **Verified:** documentation only; links checked against the tree.

### Relabel the rooted Pixel 7 runs; add a stock Xiaomi 12 baseline

- **What:** new lab method `real-rooted` (category `observed`) for real devices rooted by their owner,
  supported by `lab/run.py --device`. The two Pixel 7 runs were renamed from `baseline-real` to
  `real-rooted` (run id and manifest `method` only; report and score unchanged). Added two `baseline-real`
  runs on a bootloader-locked, unrooted Xiaomi 12 (HyperOS, Android 15), both `likely_real` 1.5. README
  results table and `docs/notes/real-device-observations.md` rewritten.
- **Why:** the Pixel 7 runs had been labelled as a stock phone, but the phone runs a custom kernel with
  KernelSU, SUSFS and spoofing modules. Its `/system/build.prop` confirmed that `generic_system_google`
  is the factory value, so the 1.5 is a false positive of `partition_fingerprint_mismatch`; the Xiaomi 12
  shows the same false positive (`missi` system and product images, vendor frozen on Android 12).
- **Maintainer decision (2026-12-03):** the project stays on emulator detection and AVD spoofing traces;
  root hiding on real phones is not a target. The rooted Pixel 7 serves as a false-positive guard and as
  the spoof-target identity (from its partition files, not runtime properties).
- **Where:** `lab/methods/real-rooted/`, `lab/src/droidtells_lab/cli.py`, `lab/tests/test_lab_cli.py`,
  `results/`, `README.md`, `docs/notes/real-device-observations.md`. Branch `fix/real-device-labels`,
  merged as `77d1f1d`.
- **Verified:** 175 tests pass; all six reports validate; redaction check passes; re-scoring every report
  reproduces its committed `score.json`; CI green on `main`.
- **Follow-ups:** redesign `partition_fingerprint_mismatch` in milestone 2 with the four real-device runs
  as regression fixtures; collect `ro.vendor.api_level` and the board API levels; re-run the Xiaomi 12
  baseline with the milestone 2 app on a verified clean boot.

## 2026-12-02

### Milestone 1: collector, scorer and lab skeleton

- **What:** the collector app (Java and native probes, `universal` and `armOnly` flavors), the host-side
  scorer with schema validation and the offline ADT reference, the lab driver for throwaway AVDs and real
  devices, redaction, CI, and the first results (stock API 36.0 AVD, Pixel 7).
- **Why:** milestone 1 of the design.
- **Where:** whole repository. Plan: `docs/superpowers/plans/2026-12-01-droidtells-m1-skeleton.md`.
  PR #1 (`m1-skeleton`), merged as `db20a8b`.
- **Verified:** 173 tests; CI green on `main` (Android unit tests and both APKs, Python tests, report
  validation, redaction check).
