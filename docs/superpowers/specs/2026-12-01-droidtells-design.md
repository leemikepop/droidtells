# droidtells — design

Date: 2026-12-01 · Status: draft, awaiting maintainer approval

> A "tell" is the small giveaway a poker player can't hide. droidtells looks for the tells of an
> Android device: that it is an emulator, and that its identity has been spoofed.

## 1. Intent

The maintainer is preparing for jobs in **mobile security / anti-fraud** and wants a public portfolio
project. It shows two things:

1. **Defensive engineering**: an open-source Android environment detector that decides whether an app
   runs on an emulator and whether the device identity was spoofed. It uses consistency checks and
   per-family scoring, in the spirit of reveny's "Detecting Android Emulators the Right Way"
   (2026-08), and avoids signature lists.
2. **Adversarial validation**: public spoofing methods, applied reproducibly on the maintainer's own
   x86_64 AVD + KernelSU platform (`avd-kernelsu-x86_64`), produce a "method × detection family" matrix:
   what each method fools, what traces it leaves, and what it cannot fool.

Background: reveny/Android-Device-Trust (ADT), the previous yardstick, is no longer usable. Its
collector `libdevicecheck.so` is a closed, ARM-only prebuilt, and its scoring ran on the now-offline
api.reveny.me. Its backend source (`backend/app/protocol/risk.py`, `fields.py`) is public under
Apache-2.0 and serves here as a reference scorer.

## 2. Goals, non-goals, anti-goals

**Goals**
- G1 Detector app (Kotlin + C++/NDK) collects raw signals and writes a versioned JSON report.
- G2 Host-side scorer (Python): families, per-family caps, tri-state signals, corroboration. Weights
  never ship in the APK.
- G3 The same report is also scored by ADT's `risk.py` as a reference.
- G4 Spoofing-method catalog: each method pinned to a version, with source, license, mechanism, apply
  and revert scripts.
- G5 One command runs "create AVD → apply method → run detector → pull report → score"; results roll
  up into a matrix embedded in the README.
- G6 Real-device ground truth: reports from the maintainer's physical arm64 phone(s), published after
  redaction.
- G7 The README is the portfolio narrative: design rationale, matrix, limitations. All docs in English.

**Non-goals**
- Broad root/hook detection (Magisk/KSU themselves, LSPosed, Frida in general). Duck Detector already
  covers this thoroughly. droidtells only detects **traces left by the methods in its catalog**.
- Server verification of Play Integrity or hardware key attestation (can later plug into the
  maintainer's `android-device-integrity` backend).
- Behaviour/automation detection (touch patterns, click bots).
- Families that need real traffic data: account velocity, IP reputation, device graphs.

**Anti-goals** (technically possible, but doing them means the project failed)
- Turning into a "pass any app" kit. The lab exists to validate the detector, not to optimise bypasses.
- Collecting, using or explaining leaked keyboxes, or any way to forge hardware attestation.
- Name/signature lists (`goldfish`, `ranchu`, `SwiftShader`) as a primary signal.
- A single signal crossing the verdict threshold; flagging legitimate x86/VM environments
  (Chromebook/ARCVM) as fraud.
- Matrix numbers that cannot be reproduced (unpinned versions, no raw reports).

## 3. Constraints

- **AVD rules from `avd-kernelsu-x86_64/AGENTS.md`**: never modify the SDK `ramdisk.img`; always
  `avd-ksu.py patch --out <file>` and boot with `emulator -avd <name> -ramdisk <file> -no-snapshot-load`;
  `-wipe-data` only on throwaway AVDs created for the run and deleted afterwards, never on the
  maintainer's `API<level>-GAPPS` AVDs; Emulator 37.2.13 must not `adb reboot`: run `adb shell sync`,
  kill and restart the emulator; one emulator per port, check for leftover `emulator`/`qemu` first;
  `MSYS_NO_PATHCONV=1` under Git Bash. The lab host is Windows with Git Bash.
- **ABIs**: API 33 images have no native bridge (`x86_64` only); API 34–37.x ship `libndk_translation.so`
  (abilist `x86_64,arm64-v8a`).
- **16 KB page images (API 37.1/37.2)**: native libs link with `-Wl,-z,max-page-size=16384`.
- **Unprivileged app**: no root; SELinux blocks most filesystem paths; permission-gated sensors
  (heart rate, step counter) are legitimately invisible without the permission.
- **Licensing**: droidtells is Apache-2.0. Files reused from ADT live in `third_party/adt/` with the
  original LICENSE and a modification notice. reveny/Android-Emulator-Detection has no license: ideas
  only, no code.
- **Privacy**: real-device reports are redacted before commit (serials, IMEI, Android ID, MAC, account
  names, any per-device identifier); a redaction step is part of the tooling, not a manual chore.
- Commit identity and PR conventions follow the maintainer's global rules (noreply email, no session
  links).

## 4. Approaches (chosen by the maintainer)

| Approach | What | Trade-off | Outcome |
| :--- | :--- | :--- | :--- |
| **1. New monorepo** | app, scorer, lab and matrix in one repo; lab drives the AVD platform through `avd-ksu.py` | The matrix pins both sides in one place; one self-contained portfolio repo | **chosen** |
| 2. Two repos | detector in one; lab in another or inside `avd-kernelsu-x86_64` | Reproducing needs cross-repo pins; `avd-kernelsu-x86_64` is about LKM builds and would lose focus | rejected |
| 3. Extend `android-device-integrity` | add an emulator module | Not a git repo; focused on root/PI/attestation with a heavy backend; scope balloons | rejected |

Related decisions: a new repo with credits rather than a fork of ADT (the core of the work is the
collector ADT never published; commits in forks don't count on the contribution graph). Scope B:
emulator + spoofing traces.

## 5. Design

### 5.1 Repo layout

```
droidtells/
  app/                 Android app (Kotlin, Compose) + src/main/cpp (C++17, CMake)
                       flavors: universal (arm64-v8a + x86_64), armOnly (arm64-v8a only)
  scorer/              Python package droidtells_score: schema validation, scoring, ADT adapter, CLI
    src/droidtells_score/weights/v3.yaml   reference policy (v2.yaml kept for old reports): weights, family caps, axes (versioned, package data)
  third_party/adt/     risk.py, fields.py, features.py and what they import (pinned commit, LICENSE)
  lab/
    methods/<id>/      method.yaml + apply.sh + revert.sh (+ config files)
    run.py             single-run driver
    matrix.py          matrix roll-up
    redact.py          redaction for real-device reports
  results/<run-id>/    raw report JSON + score JSON + environment manifest (committed)
  devices/             device spec database (JSON, extensible); lives in scorer/src/droidtells_score/devices/ as package data
  docs/                design, per-family rationale, per-method write-ups
```

applicationId: `io.leemikepop.droidtells`, following the maintainer's convention (and `.armonly` suffix for the armOnly flavor so both
can be installed side by side).

### 5.2 Collector (app)

**Running**: a "Scan" button in the UI; for automation, `am start` with an extra (e.g.
`--ez headless true`) writes the report to the app-specific directory, and the lab pulls it with `adb`
(`run-as` on the debuggable build).

**Why armOnly**: on an x86_64 image, `universal` loads x86_64 libs and never sees translation; `armOnly`
forces the whole process through `libndk_translation`, which is the only way to measure "ARM code on an
x86 kernel". On a real phone both flavors must report the same thing.

**Report format**: every signal is tri-state:
`{ "status": "present" | "absent" | "error", "value": ..., "source": "java|native|raw" }`. The report
carries `schema_version`, app version, flavor and collection time. Raw values are kept (e.g. the full
sensor list); no verdicts are computed on the device.

**Signal families** (v1; details of each check are the builder's, but each family gets a rationale
page in `docs/`):

| Family | Main signals | Notes |
| :--- | :--- | :--- |
| `build_coherence` | fingerprint parsed and compared with each `Build.*` field; `ro.product.first_api_level` ≤ `SDK_INT`; partition fingerprints (`ro.{system,vendor,odm,product}.build.fingerprint`) agree | consistency only, no names |
| `abi_translation` | `SUPPORTED_ABIS` mixing ARM and x86; `ro.dalvik.vm.isa.*`, `ro.dalvik.vm.native.bridge`, `ro.enable.native.bridge.exec`; `libndk_translation`/`libhoudini` in `/proc/self/maps` or `dl_iterate_phdr`; compiled ISA vs `uname().machine`, `getauxval(AT_HWCAP)`, `/proc/cpuinfo` | strongest under armOnly |
| `gpu` | Vulkan `deviceType` of every physical device (all CPU → signal, `OTHER` → no signal); Vulkan `vendorID` vs the claimed SoC (Qualcomm 0x5143, ARM 0x13B5, …); GL strings from a 1×1 pbuffer (low weight) | |
| `sensors` | feature/sensor desync (only for non-permission-gated types, only "feature but no sensor"); 200 accelerometer samples: distinct count and per-axis variance (Welford); event timestamp jitter | |
| `hardware_specs` | lookup by `Build.MODEL` model code in `devices/`: RAM (`/proc/meminfo`), screen resolution and density, CPU core count and frequencies, `ro.soc.model`/`ro.soc.manufacturer`, camera count and characteristics | unknown models report `absent`, not a finding |
| `spoof_traces` | the same property read three ways (Java `Build`/`SystemProperties`, native `__system_property_get`, parsing the `/dev/__properties__` area directly) must agree; property-area serial and count anomalies; injection traces in the app's own maps (anonymous executable regions, memfd) | each check maps to the mechanism of a catalog method (5.4); no broad root detection |
| negative | ChromeOS/ARC traits (e.g. `FEATURE_PC`, ARC properties) | only lowers the score |

### 5.3 Scorer (host side)

- Input: one report JSON. Output: total score, verdict (`likely_real` / `review` / `likely_virtual`),
  per-family scores, and the evidence behind every finding.
- Model: weights in log-odds bits (+1 = doubles the odds of a virtual device); per-family caps (about
  1.2–1.5× the family's largest single weight); `absent` has its own weight, so dropping fields is not
  a free bypass; corroboration: the top verdict needs at least two families, or one family plus one
  consistency check; negative signals can cancel.
- Weights live in `weights/v3.yaml` (the reference policy); reports and scores record the weights
  version, so old reports can be rescored.
- Calibration: weights are tuned so that every real-device report scores `likely_real` and the stock AVD
  scores `likely_virtual`; the real-device reports are regression fixtures.
- `--adt`: an adapter turns the report into the flat dict and `FeatureSnapshot` that ADT's
  `evaluate_risk` expects (empty `identity`, `attestation`, `history`) and prints ADT's
  score/decision/reason codes. The output states that ADT's history/device_graph/network/attestation
  families cannot be evaluated offline.
- CLI: `droidtells-score report.json [--adt] [--json]`.

### 5.4 Lab: spoofing-method catalog

**`method.yaml` fields**: `id`, name, upstream URL, pinned version (tag or commit), license, category,
prerequisites (e.g. a Zygisk implementation), **mechanism** (which layer it changes: property area /
Java hook / native hook / emulator config), families it targets, traces it is expected to leave, apply
steps, revert steps, known risks. Upstream binaries are fetched at run time by pinned version, not
vendored.

**Spoof target**: the identity that methods write is the maintainer's own real phone (its redacted
property set and `devices/` entry), so `hardware_specs` has ground truth to compare against.

**Initial candidates** (upstreams confirmed to exist and be maintained on 2026-12-01; versions pinned
during implementation):

| id | Method | Mechanism | Target families |
| :--- | :--- | :--- | :--- |
| `baseline-stock` | stock AVD, no root | — | control |
| `baseline-ksu` | KernelSU-Next LKM AVD (`avd-ksu.py patch --out`), nothing applied | — | control: what root itself leaves |
| `resetprop-ksu` | KernelSU built-in resetprop writes the real phone's property set | property area | build_coherence, abi_translation |
| `resetprop-rs-stealth` | Enginex0/resetprop-rs `--stealth` / `--nuke`, same property set | property area, hidden serials | same + spoof_traces |
| `device-faker` | Seyud/device_faker (Zygisk, per-app profile) | Zygisk, Java-side Build | build_coherence |
| `pif-custom-props` | osm0sis/PlayIntegrityFork custom fields | Zygisk, Build/props | build_coherence |
| `frida-build-sensor` | public Frida script (pinned source): hooks `Build`, `SystemProperties`, sensor events | Java + native hooks | build_coherence, sensors |
| `emu-sensor-noise` | host streams noisy acceleration through the emulator console (`sensor set acceleration`) | emulator config (host side) | sensors |
| `emu-gpu-host` | `-gpu host` vs the default GPU mode | emulator config | gpu |
| `nb-prop-removal` | delete native-bridge properties (expected to break ARM translation; record what actually happens) | property area | abi_translation |
| `api33-no-bridge` | API 33 image without native bridge, universal only | image choice | abi_translation |
| combos | the above plus hiding layers: SUSFS (this platform's preview), Zygisk Assistant, Shamiko | hiding layer | does spoof_traces go quiet? |

A Zygisk implementation (ZygiskNext / ReZygisk / NeoZygisk) is a prerequisite; pick one and pin it.
Duck-ToolBox's Device Faker shares device_faker's engine and is only a variant if needed. TrickyStore
and anything keybox-related is excluded.

### 5.5 Driver and matrix

**Image and root variant**: the matrix runs on one canonical image: API 36.0 `google_apis_playstore`
x86_64 (native bridge present, 4 KB pages, full SUSFS hooks with `kernelsu-next-susfs`). Every rooted
row uses the **same** `kernelsu-next-susfs` preview build; with SUSFS hiding not configured it behaves
as plain KernelSU-Next, so `baseline-ksu` is a valid control for every rooted row. The only exception
is `api33-no-bridge` (API 33, universal only, no root). Other images (16 KB API 37.x, A13/A14) are out
of the v1 matrix; the README says why.

- `lab/run.py --image <api> --method <id> [--flavor universal|armOnly]`: create a throwaway AVD → if
  needed, `avd-ksu.py patch --out` and boot with that ramdisk → `apply.sh` → if needed, sync and restart
  the emulator → install and run the app headless → pull the report → score (own + ADT) → write
  `results/<run-id>/` → stop and delete the AVD.
- `manifest.json` records: system image revision and `ro.build.id`, kernel release, emulator version,
  `avd-ksu.py` version, pinned method versions, app and scorer commits, weights version.
- Real-device runs: `lab/run.py --device <serial> --method baseline-real` collects both flavors from a
  USB-connected phone and runs `redact.py` before anything is written to `results/`.
- `lab/matrix.py`: rows = methods (incl. combos) × flavor, plus the real-device rows; columns = each
  family + own verdict + ADT verdict + Duck Detector (virtualization and related cards). Cell values:
  `caught` (spoof failed), `evaded`, `trace` (target family fooled, but spoof_traces caught it), `n/a`.
  Every cell links its raw report. Output is Markdown embedded in the README.
- Duck Detector column: v1 records results by hand into `results/<run-id>/duck.json` (pinned Duck
  version); automating it via UI dump is the builder's call.

### 5.6 Testing

- Scorer: pytest with fixture reports (stock AVD, the real-device reports, single-family scenarios)
  covering verdicts, caps, corroboration, absent weights and the ADT adapter mapping.
- Collector: JVM unit tests for extractable pure logic (fingerprint parsing, Welford); native code runs
  on an AVD in both flavors and on the real phone.
- CI (GitHub Actions): build both APK flavors, run pytest, validate every committed report against the
  schema, check that committed real-device reports pass the redaction check.

### 5.7 Milestones

No deadline; the full scope is built in order.

1. **Skeleton**: both flavors write reports (build_coherence and abi_translation first); schema;
   scorer and ADT adapter; `baseline-stock` on API 36.0 end to end; first real-device report with
   redaction.
2. **All families**: gpu, sensors, hardware_specs (with the first `devices/` entries, including the
   maintainer's phone), spoof_traces, negative signals; weight calibration against real vs stock.
3. **Lab**: `run.py`, `matrix.py`; baselines, both resetprop methods, device-faker.
4. **Full catalog and portfolio**: remaining methods and combos, Duck column, README narrative, CI.

## 6. Decided vs left to the builder

**Decided by the maintainer**
- New monorepo (approach 1), no fork of ADT, credits instead.
- Scope B: emulator + spoofing traces; no broad root/hook detection, no attestation.
- The lab uses the `avd-kernelsu-x86_64` platform.
- Purpose: portfolio for mobile security / anti-fraud jobs.
- Name `droidtells`.
- Real arm64 phone(s) available; their reports may be published after redaction.
- No deadline; build all four milestones.
- All docs in English only.

**My calls (the maintainer can override)**
- Apache-2.0; Kotlin + C++17; Python scorer; scoring on the host.
- universal / armOnly flavors.
- Duck Detector as an external reference column, not reimplemented.
- One canonical image (API 36.0) and one root variant (`kernelsu-next-susfs` preview) for all rooted rows.
- The spoof target is the maintainer's own phone.
- minSdk 29.

**Left to the builder**
- Exact checks and weight values (each with a rationale).
- Further `devices/` entries and their sources.
- Concrete `spoof_traces` checks, derived from each method's mechanism.
- UI details.
- Whether to automate the Duck column.
- Which Zygisk implementation.

## 7. References

- reveny, "Detecting Android Emulators the Right Way", 2026-08-16; ADT:
  github.com/reveny/Android-Device-Trust (Apache-2.0)
- eltavine/Duck-Detector-Refactoring (Apache-2.0)
- Vidas & Christin, ASIACCS '14; Jing et al., Morpheus, ACSAC '14; Li et al., ISSRE '24; Proteus, RAID '18
- Method upstreams: Enginex0/resetprop-rs, Seyud/device_faker, osm0sis/PlayIntegrityFork,
  eltavine/Duck-ToolBox, Dr-TSNG/ZygiskNext, PerformanC/ReZygisk, JingMatrix/NeoZygisk,
  snake-4/Zygisk-Assistant

## 8. Milestone 2 amendments (2026-12-04)

Decided by the maintainer after the milestone 2 research (`docs/notes/avd-gpu-sensors-hardware.md`,
`docs/notes/property-area-spoof-traces.md`, `docs/notes/partition-rule-firmware-study.md`). Where this
section and sections 1–6 disagree, this section wins.

### 8.1 Catalog

- `device-faker` is removed from the v1 matrix: its releases are arm64-only and cannot load into an x86_64
  AVD's zygote. The README says why. droidtells does not build x86_64 ports of spoofing tools (anti-goal).
- `pif-custom-props` becomes `pif-scripts`: only PlayIntegrityFork's boot scripts (resetprop of boot-state
  properties, delete and compact) run on the AVD; its Zygisk part acts only in GMS/Play Store processes and
  is ARM-only.

### 8.2 Two questions, two assessments

The scorer answers the two questions of section 1 separately; there is no single overall verdict.

| Axis | Question | Families | Verdicts |
| :--- | :--- | :--- | :--- |
| `virtual` | Does the app run on an emulator? | `abi_translation`, `gpu`, `sensors`, `hardware_specs`, `negative` | `likely_virtual` / `review` / `likely_real` |
| `identity` | Was the device identity spoofed? | `build_coherence`, `spoof_traces` | `likely_spoofed` / `review` / `consistent` |

Each axis keeps the v1 scoring model (per-family caps, absent weights, corroboration, thresholds), counting
only its own families. A real phone with a spoofed identity is therefore `likely_real` + `likely_spoofed`,
and a spoofed AVD is `likely_virtual` (or `review`) + `likely_spoofed`.

### 8.3 Evidence model (after the maintainer's TamperProbe)

- **Family** (a TamperProbe "Detector"): the unit that gets one **Family Assessment** = outcome + strength.
  - outcome `OBSERVED` (at least one SIGNAL), `NOT_OBSERVED` (the family's checks ran and found nothing,
    and it has no issue), `INCONCLUSIVE` (no SIGNAL, and the family has an issue), `FAILED` (a rule of the
    family raised).
  - strength `NONE` / `WEAK` / `MODERATE` / `STRONG` from the family's capped SIGNAL weight (issues do not
    count) and the bands in the weights file; `NONE` unless `OBSERVED`. The family's score, which the axis
    sums, is its SIGNAL and issue weights together, capped.
- **Records** inside a family: `SIGNAL` (a finding; carries its weight and strength; the only kind that
  moves the assessment), `OBSERVATION` (the values the family's checks read; context), `RESEARCH` (data-only
  checks with no weight). **Issues** arise only from (a) a key that has an absent weight in the reference
  policy and is not present (absent, errored or missing from the report; charged its absent weight, so
  dropping a field stays costly), (b) a key the family reads whose value is present but null or of the
  wrong type (malformed; charged the family's malformed weight once per key), and (c) a rule of the family
  that raised (failed; charged the malformed weight). Any other key the family reads that is absent or
  errored is an OBSERVATION with that status, not an issue: genuine phones lack optional properties, and an
  empty read is `absent`, never a finding (`docs/notes/partition-rule-firmware-study.md`).
- The **Raw Report** (what the app collects) and the **Reference Policy** (weights, caps, thresholds,
  `weights/v3.yaml`) stay separate; every output names the policy version.
- **Presentation**: a summary with both axes (verdict, score against threshold, policy version), then one
  card per family grouped by axis, showing `OUTCOME · STRENGTH`; SIGNALs and issues are shown in full,
  OBSERVATION and RESEARCH records collapsed (`<details>` in Markdown). The same structure is printed by the
  CLI, written to `results/<run-id>/summary.md`, and summarised in the README results table. The app keeps
  scoring off the device; an in-app view of the raw evidence grouped by family is milestone 2b.

### 8.4 Results policy

`score.json` holds the score under the current default reference policy. When the policy version changes,
every committed report is re-scored by `droidtells-score rescore` in the same change (reports are the
record; scores are derived and reproducible; old scores stay in git history). CI checks that every committed
`score.json` and `summary.md` match a fresh re-score.

### 8.5 Build coherence v2

`partition_fingerprint_mismatch` is replaced by the five rules of
`docs/notes/partition-rule-firmware-study.md` (`partition_identity_mismatch`, `partition_build_mismatch`,
`vendor_build_newer_than_system`, `partition_props_incoherent`, `release_sdk_mismatch`), and the collector
reads the properties that note lists. The 96-build firmware dataset is committed under `data/firmware/` with
its tooling (not the downloaded firmware files) and is a regression fixture: no genuine build may produce a
`build_coherence` finding.

### 8.6 Milestone 2 split

- **M2a**: evidence model, two axes, reference policy v2, presentation, rescore tool; build coherence v2
  with the new properties and the firmware fixture.
- **M2b**: collectors and rules for `gpu`, `sensors`, `hardware_specs` (with `devices/` entries for the
  Pixel 7 and Xiaomi 12), and the in-app evidence view.
- **M2c**: `spoof_traces` (property-area reader and the checks ranked in the research note) and `negative`.
- **M2d**: calibration against the stock AVD and the real phones (including the accelerometer weight, with a
  budget phone), and the M2b check on a rooted phone. The Xiaomi 12 verified-clean re-run was done in M2b
  (2026-12-06).
