# Real-device observations

## Pixel 7, Android 17 (2026-12-01)

Runs: `results/20261201T155518Z-baseline-real-universal-pixel-7` and
`results/20261201T155519Z-baseline-real-armOnly-pixel-7` (`baseline-real`, USB, debug APKs at `dd82256`).

- Build: `google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys`, kernel
  `6.1.162-android14-11`, `ro.product.first_api_level` 32, `SDK_INT` 37.
- Both flavors report identical signals: `arm64-v8a` only, `uname` machine `aarch64`, no translator library
  mapped, `ro.dalvik.vm.native.bridge` = `0` and the other native-bridge properties absent. This is the
  real-device counterpart of the AVD runs, where `armOnly` and `universal` differ.
- Verdict: `likely_real`, score 1.5, from a single finding, `partition_fingerprint_mismatch`.

### `partition_fingerprint_mismatch` is a false positive here

| Property | Value |
| :--- | :--- |
| `ro.build.fingerprint` | `google/panther/panther:17/...` |
| `ro.vendor.build.fingerprint` | `google/panther/panther:17/...` |
| `ro.odm.build.fingerprint` | `google/panther/panther:17/...` |
| `ro.product.build.fingerprint` | `google/panther/panther:17/...` |
| `ro.system.build.fingerprint` | `google/generic_system_google/generic:17/...` |

The system partition is Google's generic system image, shared across Pixel devices, so its brand/device
differ from the device's by design. The rest of the fingerprint (release, build id, incremental, type, tags)
matches exactly.

Options for milestone 2 (calibration against real devices):

- compare the system partition on release/id/incremental/type/tags only, and brand/device only for
  vendor/odm/product, which carry the device identity;
- or lower the weight for a system-only mismatch while keeping the full weight when vendor/odm/product
  disagree.

Either way, this run becomes a regression fixture: a stock Pixel must not produce this finding.
