# Partition fingerprint rule: firmware study (milestone 2 research)

Study of 2026-12-04 to replace `partition_fingerprint_mismatch`, which fires on both real phones we have
(see [real-device-observations.md](real-device-observations.md)).

## Data

- 96 user/release-keys firmware builds (89 devices) from public firmware dumps (AndroidDumps): Google 18,
  Samsung 12, Xiaomi/Redmi/POCO 22, OnePlus 6, OPPO/realme 6, vivo 3, Motorola 9, Sony 4, Nothing 5, ASUS 3,
  Nokia 3, Fairphone 2, Lenovo 2, Tecno 1. Android 12: 1, 13: 5, 14: 17, 15: 31, 16: 29, 17: 12, plus one
  preview. 62 builds run a vendor image older than the system (GRF).
- Only build properties were taken. Runtime values were **simulated** by re-implementing init's load order
  (`PropertyLoadBootDefaults`: partition order, vendor restrictions, imports, derived `ro.product.*`,
  `ro.build.fingerprint` and `ro.vendor.api_level`). Motorola images set their build id at run time, so their
  fingerprints were reconstructed and are unverified.
- Also checked: the six committed reports, the values read over adb on both phones, and the stock
  API 33–37.0 `google_apis_playstore` AVD images.
- The dataset is not committed yet (the dumps state no licence; see the open decision in the changelog).

## What genuine devices look like

| Partition fingerprint vs `ro.build.fingerprint` | Present | Same device | Same release | Same id |
| :--- | :--- | :--- | :--- | :--- |
| system | 94 | 38 | 94 | 84 |
| system_ext | 92 | 40 | 92 | 82 |
| product | 94 | 41 | 94 | 84 |
| vendor | 92 | 90 | 40 | 40 |
| odm | 86 | 82 | 40 | 40 |

- **System side (system, system_ext, product) carries the build, not the identity.** Its release always
  matches; its id matches whenever the claimed id is in AOSP format. Its device is usually a shared image:
  `missi`, `qssi`/`qssi_64`, `essi`, `ossi`, `msi`, `generic_system_google`, `mainline`, `TSSI`.
- **Vendor side carries the identity, not the build.** The vendor device matches in 90/92 builds (the two
  Sony exceptions use the codename in the fingerprint but the model device in `ro.product.vendor.device`).
  The vendor release is often older than the system (GRF), **never newer, and never below the board API
  level**.
- Secondary images are noisy: `odm_dlkm` and `vendor_dlkm` are sometimes shared (`mivendor`, `oplus/ossi`);
  the boot image is often a generic GKI build and is not app-readable.
- Some OEMs rewrite fingerprint releases cosmetically, so comparing a partition fingerprint with that
  partition's own split properties fires on 27 genuine builds; incrementals differ freely.
- 14 builds use non-AOSP build ids (Sony software versions, Motorola, Fairphone).
- Since SDK 35, `ro.board.api_level` uses `YYYYMM` (202404 = 35, 202504 = 36, 202604 = 37).

## Proposed rules (replace the v1 rule)

| Rule | Logic | Suggested weight |
| :--- | :--- | :--- |
| `partition_identity_mismatch` | the claimed device must match the device of a vendor/odm/vendor_dlkm fingerprint, or `ro.product.{vendor,odm}.device` with the same brand | 1.5 |
| `partition_build_mismatch` | system/system_ext/product fingerprint release must equal the claimed release, and their id must equal it when the id is AOSP-format | 2.0 |
| `vendor_build_newer_than_system` | no vendor-side release may be newer than the claimed release (older is normal) | 1.5 |
| `partition_props_incoherent` | `ro.{system,system_ext,product}.build.id` equal the claimed id when it is AOSP-format (needs new properties) | 1.5 |
| `release_sdk_mismatch` | the fingerprint's release must map to `SDK_INT` (12 → 31/32; codenames → SDK or SDK+1) | 2.5 |

`ro.vendor.api_level` greater than what `ro.product.first_api_level` implies never happens on firmware but
does on the rooted Pixel 7: evidence of tampering, so it belongs to `spoof_traces` if anywhere.

## Evaluation

| | Genuine firmware (96) | Real phones and stock AVDs |
| :--- | :--- | :--- |
| v1 `partition_fingerprint_mismatch` | 58 false positives | fires on all four real-phone reports |
| proposed set | **0** | **0** |

Synthetic spoofs (98 targets over 6 AVD bases, 588 cases): rewriting only `ro.build.*`/`ro.product.*` is
caught in 588/588; also rewriting the partition fingerprints, about 97% with the new properties (v1: 68%).
A fully consistent rewrite onto an AVD of the same Android release is not caught by `build_coherence`
(about 21% missed); that case is left to `spoof_traces` and the hardware families.

## Properties to collect

`ro.system_ext.build.fingerprint`, `ro.vendor_dlkm.build.fingerprint`, `ro.odm_dlkm.build.fingerprint`,
`ro.system_dlkm.build.fingerprint`, `ro.product.vendor.device`, `ro.product.odm.device`,
`ro.system.build.id`, `ro.system_ext.build.id`, `ro.product.build.id`, `ro.vendor.build.version.release`,
`ro.vendor.build.id`, `ro.board.api_level`, `ro.board.first_api_level`, `ro.vendor.api_level`,
`ro.build.version.release_or_codename`. Not app-readable: `ro.bootimage.*`, `ro.odm.build.id` and most other
`ro.odm.build.*`. An empty read is `absent`, never a finding.

## Limitations

Runtime values are simulated; Motorola fingerprints are reconstructed; readability claims come from AOSP
sepolicy and must be confirmed with the collector on real devices; the spoof scenarios are synthetic until
the lab captures what each method actually rewrites.
