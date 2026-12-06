# Real-device observations

## Xiaomi 12, HyperOS, Android 15 (2026-12-03): `baseline-real`

Runs: `results/20261203T160926Z-baseline-real-universal-2201123g` and
`results/20261203T160927Z-baseline-real-armOnly-2201123g` (`baseline-real`, USB, debug APKs at `db20a8b`).

- Build: `Xiaomi/cupid_global/cupid:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys`, stock GKI
  kernel `5.10.236-android12-9`, `ro.product.first_api_level` 31, `SDK_INT` 35.
- State at run time, checked from `adb shell` just before the runs: no `su`, no root kernel module loaded,
  no root daemon or Zygisk process, SELinux enforcing, `ro.boot.verifiedbootstate` green and
  `ro.boot.vbmeta.device_state` locked (they match `/proc/bootconfig`), `ro.product.first_api_level` and
  `ro.vendor.api_level` both 31.
- Both flavors report identical signals: `arm64-v8a` only, `uname` machine `aarch64`, no translator library
  mapped, native-bridge properties absent or `0`.
- Verdict: `likely_real`, score 1.5, from a single finding, `partition_fingerprint_mismatch`.

## Pixel 7, Android 17 (2026-12-01): `real-rooted`

Runs: `results/20261201T155518Z-real-rooted-universal-pixel-7` and
`results/20261201T155519Z-real-rooted-armOnly-pixel-7` (USB, debug APKs at `dd82256`, same APK hash as the
Xiaomi runs).

These runs were first committed as `baseline-real` on a "stock" Pixel 7. The phone was not stock: it runs a
custom kernel (blu_spark r283) with built-in KernelSU, SUSFS, Zygisk and several hiding and
property-spoofing modules. They were relabelled `real-rooted` on 2026-12-04; the reports and scores are
unchanged. They are not a baseline for calibration.

- Build: `google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys`, `SDK_INT` 37.
- Verdict: `likely_real`, score 1.5, from `partition_fingerprint_mismatch` only. That verdict is right for
  the question droidtells asks (emulator or not): rooting a real phone must not make it look virtual.
- Both flavors report identical signals, as on the Xiaomi 12.

What milestone 1 does not see on this phone (checked with root on the device, 2026-12-03):

- **Kernel release is spoofed.** The report's `uname` release is
  `6.1.162-android14-11-g9dd05ae3a1de-ab16261587`, a stock-looking GKI string set by SUSFS's uname
  spoofing. The kernel itself identifies as `6.1.162-android14-283-blu-spark` in `/proc/version`, but app
  domains cannot read `/proc/version` (SELinux denies it; checked through `run-as`), so an app sees only
  the spoofed value.
- **`ro.product.first_api_level` is lowered.** `/vendor/build.prop` says 33 (the Pixel 7 launched with
  Android 13), but a module resets it to 32 at boot. init derives `ro.vendor.api_level` from the original
  value and it still reads 33, which cannot happen on an unmodified device. The report recorded
  `first_api_level` 32; `ro.vendor.api_level` is not collected yet.
- The same module also rewrites boot-state properties (`ro.boot.flash.locked`, `verifiedbootstate`) to
  locked/green; an app has no independent view of those.

Detecting root hiding on real phones is a non-goal. These only matter if a lab method leaves the same
trace on an AVD: for example, a `resetprop` identity spoof that rewrites `ro.product.first_api_level` but
not the init-derived `ro.vendor.api_level`. Milestone 3 checks that on the AVD before any rule is added.

## M2b collector (2026-12-06): `baseline-real` on both phones

Both phones were verified unmodified at run time (locked bootloader, green verified boot, `release-keys`, no `su`),
and run with the M2b collector in both flavors; the `universal` and `armOnly` flavors returned identical values.
Every new rule was silent on all four runs.

| | Pixel 7 | Xiaomi 12 (`2201123G`) |
| :--- | :--- | :--- |
| Vulkan device | Mali-G710, type 1 (integrated), vendor ID `0x13B5` | Adreno 730, type 1 (integrated), vendor ID `0x5143` |
| `build.soc_manufacturer`, `build.soc_model` | `Google`, `GS201` | `QTI`, `SM8450` |
| `hw.mem_total_kb` | 7 647 536 | 11 427 552 (the 12 GB unit) |
| `hw.display` | 1080 x 2400, 420 dpi | 1080 x 2400, 440 dpi |
| `hw.cpu.count` | 8 | 8 |
| `hw.cpu.max_freq_khz` per core | 1 803 000 x4, 2 348 000 x2, 2 850 000 x2 | 1 785 600 x4, 2 496 000 x3, 2 995 200 x1 |
| `hw.camera.facing` | `["back","front"]` | `["back","front"]` |
| `sensors.list` | 37 sensors | 72 sensors |
| `sensors.accel.stats` | 200 samples, 5 to 18 distinct values per axis, `dt` about 8.5 ms | 200 samples, 5 to 18 distinct values per axis, `dt` about 9.8 ms |

The accelerometer of both phones has noise (several distinct values per axis over 200 samples), unlike the AVD's
constant one, so `accel_constant` stays silent. These values refine the entries in
`scorer/src/droidtells_score/devices/`.

Lab note: with its temporary root active, the Xiaomi 12 refused `run-as` to the shell (`Operation not permitted`,
SELinux enforcing, `su` unlabeled), so the lab could not read the report; after a reboot `run-as` worked. A lab
fallback is an M2d follow-up.

## `partition_fingerprint_mismatch` is wrong on both phones

The rule compares the brand and device of every partition fingerprint with `ro.build.fingerprint`
(`scorer/src/droidtells_score/rules/build_coherence.py`). Both phones fail it without any tampering:

| Property | Xiaomi 12 | Pixel 7 |
| :--- | :--- | :--- |
| `ro.build.fingerprint` | `Xiaomi/cupid_global/cupid:15/AQ3A.250226.002/...` | `google/panther/panther:17/CP3A.261005.002.A1/...` |
| `ro.system.build.fingerprint` | `qti/missi/missi:15/AQ3A.250226.002/...` | `google/generic_system_google/generic:17/...` |
| `ro.system_ext.build.fingerprint` | `qti/missi/missi:15/...` (not collected) | `google/panther/panther:17/...` (not collected) |
| `ro.product.build.fingerprint` | `Xiaomi/cupid/missi:15/AQ3A.250226.002/...` | `google/panther/panther:17/...` |
| `ro.vendor.build.fingerprint` | `Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/...` | `google/panther/panther:17/...` |
| `ro.odm.build.fingerprint` | `Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/...` | `google/panther/panther:17/...` |
| `ro.bootimage.build.fingerprint` | `Android/gsi_arm64/generic_arm64:12/...` (not collected) | `google/panther/panther:17/...` (not collected) |

On the Pixel 7, `/system/build.prop` on the partition contains `generic_system_google` itself, so the value
is not spoofed. What the two phones show:

- The system image is built once for many devices (`generic_system_google`, Xiaomi's `missi`), and its
  brand and device need not match the device. On the Xiaomi the product partition is also built for `missi`.
- Vendor and odm carry the device identity (`cupid`, `panther`), but under the Google Requirements Freeze
  the vendor partition can stay on an older Android release with its own build id (Android 12
  `SKQ1.230401.001` under an Android 15 system); `ro.board.api_level` / `ro.board.first_api_level` say which.
- The boot image can be a generic GKI build.

Direction for milestone 2: compare the device identity only against the partitions that carry it
(vendor, odm), allow an older vendor release when the board API level says so, and treat system, system_ext
and product as shared images. All four real-device runs above become regression fixtures: none of them may
produce this finding.
