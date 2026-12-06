# droidtells

droidtells is an open-source Android detector that decides whether an app is running on an emulator
and whether the device identity has been spoofed. It combines consistency checks scored per signal
family, rather than signature lists, and validates itself against public spoofing methods applied
reproducibly on x86_64 AVDs with KernelSU, producing a method-by-detection-family matrix. The project
is a work in progress.

## Status

Milestone 1 (skeleton), milestone 2a (evidence model, two axes, build coherence v2) and milestone 2b (GPU,
sensors and hardware-spec families, policy v3, in-app evidence view). Done: the collector app (Java and native probes, two flavors), the host-side
scorer with an offline port of the ADT reference scoring for comparison, and the lab that runs a method on
a throwaway AVD or a real device and records `results/<run-id>/`. Only the `baseline-stock` (AVD, no root)
and `baseline-real` (unmodified real device) methods run so far, plus `real-rooted`, which only labels a
real device its owner has rooted; the root and spoofing methods, and the method-by-detection-family
matrix, are later milestones.

## Results

Twelve committed runs, one per app flavor on each target: `baseline-stock` on a stock API 36.0
`google_apis_playstore` x86_64 AVD (two runs: the first with the milestone 2a collector, the second with the
milestone 2b collector), `baseline-real` on a stock, bootloader-locked Xiaomi 12 (HyperOS
`OS3.0.3.0.VLCTWXM`, Android 15) and, with the M2b collector, on a verified-clean Pixel 7 and Xiaomi 12 (two runs
each, one per flavor), and `real-rooted` on a Pixel 7 (Android 17, `CP3A.261005.002.A1`; the two older runs) whose
owner runs a custom kernel with KernelSU, SUSFS and hiding/spoofing modules. Scores are under reference
policy v3 (two axes, verdict and score each); each run's `summary.md` has the full family assessment.

| Target | Method | Flavor | virtual | identity | ADT offline | Results |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| AVD API 36.0 (M2b collector) | `baseline-stock` | `universal` | `likely_virtual`, 8.5 | `consistent`, 0.0 | `review`, 4.0 | [`20261206T033930Z-baseline-stock-universal-api36.0/summary.md`](results/20261206T033930Z-baseline-stock-universal-api36.0/summary.md) |
| AVD API 36.0 (M2b collector) | `baseline-stock` | `armOnly` | `likely_virtual`, 8.5 | `consistent`, 0.0 | `review`, 4.0 | [`20261206T033945Z-baseline-stock-armOnly-api36.0/summary.md`](results/20261206T033945Z-baseline-stock-armOnly-api36.0/summary.md) |
| AVD API 36.0 | `baseline-stock` | `universal` | `review`, 4.0 | `consistent`, 0.0 | `review`, 4.0 | [`20261201T120143Z-baseline-stock-universal-api36.0/summary.md`](results/20261201T120143Z-baseline-stock-universal-api36.0/summary.md) |
| AVD API 36.0 | `baseline-stock` | `armOnly` | `likely_virtual`, 4.0 | `consistent`, 0.0 | `review`, 4.0 | [`20261201T120147Z-baseline-stock-armOnly-api36.0/summary.md`](results/20261201T120147Z-baseline-stock-armOnly-api36.0/summary.md) |
| Pixel 7 (M2b collector) | `baseline-real` | `universal` | `likely_real`, 0.0 | `consistent`, 0.0 | `low_risk`, 0 | [`20261206T034921Z-baseline-real-universal-pixel-7/summary.md`](results/20261206T034921Z-baseline-real-universal-pixel-7/summary.md) |
| Pixel 7 (M2b collector) | `baseline-real` | `armOnly` | `likely_real`, 0.0 | `consistent`, 0.0 | `low_risk`, 0 | [`20261206T034925Z-baseline-real-armOnly-pixel-7/summary.md`](results/20261206T034925Z-baseline-real-armOnly-pixel-7/summary.md) |
| Xiaomi 12 (M2b collector) | `baseline-real` | `universal` | `likely_real`, 0.0 | `consistent`, 0.0 | `low_risk`, 0 | [`20261206T040941Z-baseline-real-universal-2201123g/summary.md`](results/20261206T040941Z-baseline-real-universal-2201123g/summary.md) |
| Xiaomi 12 (M2b collector) | `baseline-real` | `armOnly` | `likely_real`, 0.0 | `consistent`, 0.0 | `low_risk`, 0 | [`20261206T040945Z-baseline-real-armOnly-2201123g/summary.md`](results/20261206T040945Z-baseline-real-armOnly-2201123g/summary.md) |
| Xiaomi 12 | `baseline-real` | `universal` | `likely_real`, 0.0 | `consistent`, 0.0 | `low_risk`, 0 | [`20261203T160926Z-baseline-real-universal-2201123g/summary.md`](results/20261203T160926Z-baseline-real-universal-2201123g/summary.md) |
| Xiaomi 12 | `baseline-real` | `armOnly` | `likely_real`, 0.0 | `consistent`, 0.0 | `low_risk`, 0 | [`20261203T160927Z-baseline-real-armOnly-2201123g/summary.md`](results/20261203T160927Z-baseline-real-armOnly-2201123g/summary.md) |
| Pixel 7 | `real-rooted` | `universal` | `likely_real`, 0.0 | `consistent`, 0.0 | `low_risk`, 0 | [`20261201T155518Z-real-rooted-universal-pixel-7/summary.md`](results/20261201T155518Z-real-rooted-universal-pixel-7/summary.md) |
| Pixel 7 | `real-rooted` | `armOnly` | `likely_real`, 0.0 | `consistent`, 0.0 | `low_risk`, 0 | [`20261201T155519Z-real-rooted-armOnly-pixel-7/summary.md`](results/20261201T155519Z-real-rooted-armOnly-pixel-7/summary.md) |

The Pixel 7 runs were first committed as `baseline-real` on a "stock" Pixel 7. That label was wrong: the
phone was rooted at the time, and the runs were relabelled `real-rooted` on 2026-12-04 (only the run id
and the manifest's `method` changed; the report is as recorded; the score was regenerated under policy v2 in M2a).

The first two stock runs were collected before the GPU, sensor and hardware keys existed, so they have no
evidence for those families and keep their verdicts under policy v3. The two M2b runs add the `gpu` family
(a Vulkan CPU device, `vulkan_cpu_device`, 3.0) and the `sensors` family (a constant accelerometer,
`accel_constant`, 1.5), which corroborate `abi_translation`, so both flavors are `likely_virtual` at 8.5.
`hardware_specs` is not observed on an AVD (no entry in `devices/`). The M2b runs on the Pixel 7 and the Xiaomi 12
were taken on 2026-12-06 with both phones verified clean at run time (bootloader locked, verified boot green,
`release-keys`, no `su`), so they carry the `baseline-real` label: every new rule stays silent, both flavors are
`likely_real` 0.0 and `consistent` 0.0, and the two `devices/` entries were refined from those runs.

What this shows: on `universal` every finding (mixed arm/x86 ABIs, native bridge properties, a mapped
translator library) belongs to one signal family, so the `virtual` axis stays at `review`. On `armOnly`
the native library is compiled for arm64-v8a and runs through the native bridge, and the
`isa_kernel_mismatch` consistency check (arm64-v8a against an `x86_64` `uname`) adds a finding, and the
verdict is `likely_virtual`. ADT's offline view, which here only has its hardware-coherence family to work
with, gives `review` for both. `libndk_translation.so` is also mapped in the `universal` process, which
runs no translated code; see [docs/notes/ndk-translation-observations.md](docs/notes/ndk-translation-observations.md).

On both phones the two flavors report identical signals, as a real arm64 device should, and both are
`likely_real` and `consistent`. Milestone 1 scored these runs 1.5 from a false positive of its partition
rule; milestone 2a replaced that rule (see
[docs/notes/partition-rule-firmware-study.md](docs/notes/partition-rule-firmware-study.md)). The rooted
Pixel 7 also shows what the scorer does not see yet: its kernel release is spoofed and a module lowers
`ro.product.first_api_level` (details in [docs/notes/real-device-observations.md](docs/notes/real-device-observations.md)).

## Build

Requirements: JDK 21, Android SDK with `platforms;android-37.2`, `build-tools;37.0.0`,
`ndk;30.0.16138531` and `cmake;4.1.2`.

```
./gradlew testUniversalDebugUnitTest testArmOnlyDebugUnitTest assembleUniversalDebug assembleArmOnlyDebug
```

The APKs land in `app/build/outputs/apk/<flavor>/debug/`. `universal` ships arm64-v8a and x86_64 native
libraries; `armOnly` ships only arm64-v8a, so on an x86_64 device it runs through the native bridge.

## Scorer

Python 3.11 or newer (CI uses 3.13).

```
pip install -e ".[dev]"
pytest
droidtells-score validate results/*/report.json
droidtells-score --adt path/to/report.json
droidtells-score --adt --markdown path/to/report.json
droidtells-score rescore results --check
```

`rescore <results-dir>` regenerates every run's `score.json` and `summary.md` from its `report.json`
under the current policy (reports and manifests are never touched); with `--check` it writes nothing and
exits 1 listing the runs that are out of date, which CI enforces.

Scoring rules, in short (reference policy v3 in `scorer/src/droidtells_score/weights/v3.yaml`; per-family rationale in `docs/families/`):

- Two axes, each scored from its own families only: `virtual` (`abi_translation`, `gpu`, `sensors`,
  `hardware_specs`; `likely_virtual` / `review` / `likely_real`) and `identity` (`build_coherence`; `likely_spoofed` / `review` /
  `consistent`). There is no single overall verdict.
- Each family gets an assessment: outcome `OBSERVED` / `NOT_OBSERVED` / `INCONCLUSIVE` / `FAILED` and
  strength `NONE` / `WEAK` / `MODERATE` / `STRONG`, with its SIGNALs (findings), observations (the values
  it read) and issues. SIGNALs add their weight to the family, capped per family. A missing, `absent` or
  `error` signal that has an `absent` weight is an issue that adds that weight, so dropping a field is not
  free; any other key that is not present is only an observation.
- An axis is `likely_*` at the threshold with corroboration: at least two of its families with a
  positive score, or a consistency-check SIGNAL plus at least two SIGNALs on the axis.
- Malformed input fails closed: a present value that is null or of the wrong type is rejected by the
  schema. If a report reaches the engine anyway, such a value is a `malformed` issue (weight 2.0) in the
  family that reads it, and a rule that raises is a `failed` issue (weight 2.0, outcome `FAILED`).
  The CLI exits 2 with a one-line message on any input it cannot score, and an ADT failure is reported
  under `adt.error` without losing the droidtells result.

### Adding a `devices/` entry

`hardware_specs` compares the report with a public specification of the claimed model. Entries are JSON
files in `scorer/src/droidtells_score/devices/`, keyed by the exact `Build.MODEL`, and hold measured values
and/or cited public values, each with its source. The format, the rules for adding an entry and how to verify it are in
[scorer/src/droidtells_score/devices/README.md](scorer/src/droidtells_score/devices/README.md).

## Lab

```
python lab/run.py --image 36.0 --method baseline-stock --flavor both
python lab/run.py --device <adb-serial> --method baseline-real --flavor both
```

`--image` boots a throwaway AVD (`36.0` or `33`) and deletes it afterwards; it needs the system image
installed. The API 33 image has no arm64 support, so `--image 33` runs only the `universal` flavor (its
default) and rejects `armOnly`. Ports 5600 and 5601 (`--port` and the next one) must be free.
`--device` runs on a connected real device with USB debugging and starts no emulator; it refuses
`emulator-*` serials. Use `--method baseline-real` only for an unmodified device (no root, nothing
loaded at run time) and `--method real-rooted` for a device its owner has rooted. Each run writes `report.json`, `score.json`, `summary.md` and `manifest.json` to
`results/<run-id>/`; the manifest records the file name and SHA-256 of the APK that ran.

`--device` leaves the debug APKs it installed on the phone. To remove them:

```
adb -s <adb-serial> uninstall io.leemikepop.droidtells
adb -s <adb-serial> uninstall io.leemikepop.droidtells.armonly
```

## Redaction policy

Reports collected on a real device are redacted before anything is written. Any signal whose key looks
like an identifier (serial, IMEI, MEID, Android ID, MAC, BSSID, ICCID, IMSI, phone, account, e-mail)
has its value and its `error` message replaced by `<redacted>`. In every other signal, any part of the
value or of the `error` message that looks like an IMEI, a MAC address or an e-mail address is replaced
too. The touched signal keys are listed in the report's `redactions` field. The adb serial is used only
to talk to the device and appears in no result file or run id. CI runs
`python -m droidtells_lab.redact --check results` on the committed results: it scans every `*.json`
under the given directories (`report.json`, `score.json`, `manifest.json`) and `summary.md`, checks identifier signals
in reports and every string for the patterns above, and exits 1 on a finding and 2 when a directory is
missing or holds no `report.json`.

## Credits

- reveny, "Detecting Android Emulators the Right Way", 2026-08-16; ADT:
  [github.com/reveny/Android-Device-Trust](https://github.com/reveny/Android-Device-Trust) (Apache-2.0),
  commit `32fa5a4e176b15e644285e999efd799cad66ad06`
- eltavine/Duck-Detector-Refactoring (Apache-2.0)
- Vidas & Christin, ASIACCS '14; Jing et al., Morpheus, ACSAC '14; Li et al., ISSRE '24; Proteus, RAID '18
- Method upstreams: Enginex0/resetprop-rs, Seyud/device_faker, osm0sis/PlayIntegrityFork,
  eltavine/Duck-ToolBox, Dr-TSNG/ZygiskNext, PerformanC/ReZygisk, JingMatrix/NeoZygisk,
  snake-4/Zygisk-Assistant

## License

Apache-2.0. See [LICENSE](LICENSE).
