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
- The dataset (property values only, no firmware files) is committed under `data/firmware/` with its tooling
  in `tools/firmware/`; `scorer/tests/test_build_coherence_v2.py` requires that no row produces a
  `build_coherence` finding.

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

## Rules (implemented in M2a)

These replace the v1 rule in `scorer/src/droidtells_score/rules/build_coherence.py` (weights in
`weights/v2.yaml`); `tools/firmware/evaluate.py` is the reference implementation, and the scorer's rules
give the same findings on all its inputs (genuine rows, observed phones, stock images, synthetic spoofs).
"Claimed" means the parsed `build.fingerprint`; device and brand comparisons ignore case; a partition
fingerprint that does not parse is skipped; an absent property is never a finding.

| Rule | Logic | Weight |
| :--- | :--- | :--- |
| `partition_identity_mismatch` | the claimed device must match the device of a vendor/odm/vendor_dlkm fingerprint, or `ro.product.{vendor,odm}.device` while every such fingerprint has the claimed brand (Sony); silent when none is present | 1.5 |
| `partition_build_mismatch` | system/system_ext/product fingerprint release must equal the claimed release, and their id must equal it when the id is AOSP-format | 2.0 |
| `vendor_build_newer_than_system` | no vendor/odm/vendor_dlkm/odm_dlkm/system_dlkm fingerprint release and no `ro.vendor.build.version.release` may be newer than the claimed release (older is normal) | 1.5 |
| `partition_props_incoherent` | `ro.{system,system_ext,product}.build.id` equal the claimed id when it is AOSP-format | 1.5 |
| `release_sdk_mismatch` | the fingerprint's release must map to `SDK_INT` (10 → 29, 11 → 30, 12 → 31/32, n ≥ 13 → n + 20; codenames → SDK or SDK+1) | 2.5 |

An AOSP-format id is one whose every `-`-separated part matches `^[A-Z][A-Z0-9]{3}\.\d{6}\.\d{3}(\.[A-Z0-9]+)?$`
(Sony vendor ids join two). Release strings below 10 map to no SDK level, so the release rules skip them
(and a claimed release below 10 is an unrecognised release, see below).

**Preview builds.** An Android preview (the OnePlus `Baklava` row in the dataset) puts the platform codename
in the fingerprint's release and the last stable release in `ro.build.version.release` (`15`), and still
reports the previous `SDK_INT` (35) until the SDK is final. So `release_sdk_mismatch` accepts the codename's
level or the one before it, and `fingerprint_incoherent` does not compare `build.release` with a codename
release; instead, when `ro.build.version.release_or_codename` is present (it is optional), it must equal the
fingerprint's release (a mismatch is part of the `fingerprint_incoherent` evidence). Only the known platform
codenames count (exact spelling: `Q` … `Baklava`, `CinnamonBun`); a fingerprint release that is neither one of
them nor a numeric release that maps to an SDK level (`foo`, `baklava`, `9`) is itself `fingerprint_incoherent`
(`reason: unrecognised release`), so arbitrary text there cannot switch the release and SDK checks off.
A preview build sets `ro.build.version.release_or_codename` to its codename (SDK 30 and later), so on a report
whose collector read that property and found it empty, a codename fingerprint is also
`fingerprint_incoherent` (`reason: codename without release_or_codename`). A report without the key at all
(an older collector, or the dataset, which has no column for it) is tolerated.

`ro.vendor.api_level` greater than what `ro.product.first_api_level` implies never happens on firmware but
does on the rooted Pixel 7: evidence of tampering, so it belongs to `spoof_traces` if anywhere.

## Evaluation

| | Genuine firmware (96) | Real phones and stock AVDs |
| :--- | :--- | :--- |
| v1 `partition_fingerprint_mismatch` | 58 false positives | fires on all four real-phone reports |
| M2a rules (above) | **0** | **0** |

Re-run with `python -I tools/firmware/evaluate.py --repo . --out-dir <dir>` (its `PROPOSED SET` line); the
scorer's own gate is `scorer/tests/test_build_coherence_v2.py`, which also covers `fingerprint_incoherent`.

Synthetic spoofs (98 targets over 6 AVD bases, 588 cases): rewriting only `ro.build.*`/`ro.product.*` is
caught in 588/588; also rewriting the partition fingerprints, about 97% with the new properties (v1: 68%).
A fully consistent rewrite onto an AVD of the same Android release is not caught by `build_coherence`
(about 21% missed); that case is left to `spoof_traces` and the hardware families.

## Properties collected for these rules (M2a)

`ro.system_ext.build.fingerprint`, `ro.vendor_dlkm.build.fingerprint`, `ro.odm_dlkm.build.fingerprint`,
`ro.system_dlkm.build.fingerprint`, `ro.product.vendor.device`, `ro.product.odm.device`,
`ro.system.build.id`, `ro.system_ext.build.id`, `ro.product.build.id`, `ro.vendor.build.version.release`,
`ro.vendor.build.id`, `ro.board.api_level`, `ro.board.first_api_level`, `ro.vendor.api_level`,
`ro.build.version.release_or_codename`. Not app-readable: `ro.bootimage.*`, `ro.odm.build.id` and most other
`ro.odm.build.*`. An empty read is `absent`, never a finding. The rules do not read `ro.vendor.build.id`
or the board and vendor API levels yet; reports carry them for later rules.

## Limitations

Runtime values are simulated; Motorola fingerprints are reconstructed; readability claims come from AOSP
sepolicy and must be confirmed with the collector on real devices; the spoof scenarios are synthetic until
the lab captures what each method actually rewrites.

Known gaps in the rules:
- `CODENAMES` in `fingerprint.py` must be extended when a new Android preview ships: a genuine beta phone on
  a codename that is not yet listed gets `fingerprint_incoherent` 2.5 (identity `review`).
- A consistent codename rewrite (the fingerprint release and `ro.build.version.release_or_codename` both set
  to a known codename, `build.release` left at the old release) silences `fingerprint_incoherent`,
  `release_sdk_mismatch` (the preview convention accepts SDK or SDK+1) and `vendor_build_newer_than_system`.
  It is then caught only by the partition rules: on the Xiaomi 12 over API 36 probe that is
  `partition_build_mismatch` and `partition_identity_mismatch`, identity `review` 3.5, not `likely_spoofed`.
- `partition_identity_mismatch` accepts any one of vendor, odm or vendor_dlkm carrying the claimed device,
  because genuine devices ship shared odm images; so adding a `vendor_dlkm` fingerprint with the claimed
  device satisfies it.
- The device-prop path of `partition_identity_mismatch` (ruling K) passes only when both
  `ro.product.vendor.device` and `ro.product.odm.device` are present and equal the claimed device, and every
  vendor-side fingerprint has the claimed brand. The genuine rows that need it (2 Sony builds whose
  fingerprints carry the codename and whose props carry the model code, 3 Motorola/Lenovo builds with no
  vendor-side fingerprint) have both props. A spoof that rewrites only one prop, or none, is caught. A spoof
  that rewrites both props to the claimed device and keeps the brand (a Pixel identity over a Google AVD)
  still passes this rule while the vendor fingerprints name the AVD; other rules must catch it. The same holds
  when every vendor-side fingerprint is deleted or unparseable and both props name the claimed device (the
  Motorola/Lenovo case, which genuine devices need, so it cannot be closed without false positives). The scorer
  rule is therefore stricter than `tools/firmware/evaluate.py` (check A3), which accepts either prop; the
  script is left as the study's record.
- `release_or_codename` (ruling J): for a codename fingerprint on SDK 30 and later, a report that has the key
  but no usable string for it (status `absent` or `error`) is `fingerprint_incoherent`. Only a report without
  the key at all (an older collector) is tolerated.
