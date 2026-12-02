# droidtells

droidtells is an open-source Android detector that decides whether an app is running on an emulator
and whether the device identity has been spoofed. It combines consistency checks scored per signal
family, rather than signature lists, and validates itself against public spoofing methods applied
reproducibly on x86_64 AVDs with KernelSU, producing a method-by-detection-family matrix. The project
is a work in progress.

## Status

Milestone 1 (skeleton). Done: the collector app (Java and native probes, two flavors), the host-side
scorer with an offline port of the ADT reference scoring for comparison, and the lab that runs a method on
a throwaway AVD or a real device and records `results/<run-id>/`. Only the `baseline-stock` (AVD, no root)
and `baseline-real` (real device) methods run so far; the root and spoofing methods, and the
method-by-detection-family matrix, are later milestones.

## Milestone 1 results

Four committed runs, one per app flavor on each target: `baseline-stock` on a stock API 36.0
`google_apis_playstore` x86_64 AVD, and `baseline-real` on a stock Pixel 7 (Android 17, `CP3A.261005.002.A1`):

| Target | Flavor | droidtells | ADT offline | Results |
| :--- | :--- | :--- | :--- | :--- |
| AVD API 36.0 | `universal` | `review`, 4.0 | `review`, 4.0 | [`results/20261201T120143Z-baseline-stock-universal-api36.0`](results/20261201T120143Z-baseline-stock-universal-api36.0) |
| AVD API 36.0 | `armOnly` | `likely_virtual`, 4.0 | `review`, 4.0 | [`results/20261201T120147Z-baseline-stock-armOnly-api36.0`](results/20261201T120147Z-baseline-stock-armOnly-api36.0) |
| Pixel 7 | `universal` | `likely_real`, 1.5 | `low_risk`, 0 | [`results/20261201T155518Z-baseline-real-universal-pixel-7`](results/20261201T155518Z-baseline-real-universal-pixel-7) |
| Pixel 7 | `armOnly` | `likely_real`, 1.5 | `low_risk`, 0 | [`results/20261201T155519Z-baseline-real-armOnly-pixel-7`](results/20261201T155519Z-baseline-real-armOnly-pixel-7) |

What this shows: on `universal` every finding (mixed arm/x86 ABIs, native bridge properties, a mapped
translator library) belongs to one signal family, so droidtells stays at `review`. On `armOnly` the native
library is compiled for arm64-v8a and runs through the native bridge, and the `isa_kernel_mismatch`
consistency check (arm64-v8a against an `x86_64` `uname`) adds a finding, and the
verdict is `likely_virtual`. ADT's offline view, which here only has its hardware-coherence family to work
with, gives `review` for both. `libndk_translation.so` is also mapped in the `universal` process, which
runs no translated code; see [docs/notes/ndk-translation-observations.md](docs/notes/ndk-translation-observations.md).

On the Pixel 7 both flavors report identical signals, as a real arm64 device should. The 1.5 is a false
positive: on Android 17 Google ships its generic system image, so `ro.system.build.fingerprint` reads
`google/generic_system_google/generic` while every other partition reads `google/panther/panther`, and
`partition_fingerprint_mismatch` fires. Weight calibration against real devices is milestone 2; see
[docs/notes/real-device-observations.md](docs/notes/real-device-observations.md).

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
```

Scoring rules, in short (weights in `scorer/src/droidtells_score/weights/v1.yaml`):

- Findings add weight to their signal family, capped per family. A missing, `absent` or `error` signal
  that has an `absent` weight adds that weight, so dropping a field is not free.
- `likely_virtual` needs the score threshold and corroboration: at least two families with a positive
  total, or one family with a consistency-check finding plus at least two non-absent findings. A family
  whose only contribution is an absent weight still counts as one of the two families, so dropping a
  field next to one strong family can complete corroboration (for example the stock `universal` report
  with `build.fingerprint` dropped scores `likely_virtual`, 5.0).
- Malformed input fails closed: a present value that is null or of the wrong type is rejected by the
  schema. If a report reaches the engine anyway, such a value counts as absent and adds a
  `malformed_signal` finding (weight 2.0) to the family that reads it, as does a rule that raises.
  The CLI exits 2 with a one-line message on any input it cannot score, and an ADT failure is reported
  under `adt.error` without losing the droidtells result.

## Lab

```
python lab/run.py --image 36.0 --method baseline-stock --flavor both
python lab/run.py --device <adb-serial> --method baseline-real --flavor both
```

`--image` boots a throwaway AVD (`36.0` or `33`) and deletes it afterwards; it needs the system image
installed. The API 33 image has no arm64 support, so `--image 33` runs only the `universal` flavor (its
default) and rejects `armOnly`. Ports 5600 and 5601 (`--port` and the next one) must be free.
`--device` runs on a connected real device with USB debugging and starts no emulator; it refuses
`emulator-*` serials. Each run writes `report.json`, `score.json` and `manifest.json` to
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
under the given directories (`report.json`, `score.json`, `manifest.json`), checks identifier signals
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
