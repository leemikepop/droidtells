# Genuine firmware property dataset

Build-property values of 96 genuine `user`/`release-keys` firmware builds (89 devices), used as the
regression fixture and the false-positive check for the build-coherence rules (see
[the study](../../docs/notes/partition-rule-firmware-study.md)).

| File | What |
| :--- | :--- |
| `genuine_devices.json` | One object per build. Besides the property columns: `id`, `oem_group`, `repo`, `branch`, `source_url`, `source`, `prop_files`, `derived_by_init`, `notes`, and `_src` (which partition set each non-empty value: `system`, `vendor+import`, `derived<-...`, ...). |
| `genuine_devices.csv` | The same rows without `_src`. |
| `avd_vendor_props.txt` | Vendor-side property values of the stock `google_apis_playstore` AVD images (API 33 to 37.0), used by `tools/firmware/evaluate.py`. |

## Source and terms

- Source: AndroidDumps (public firmware dumps of OEM images, extracted with dumpyara); each row carries its
  `source_url`.
- The dumps state no licence. Only build-property values are kept: no firmware files, no binaries, no
  serial numbers or other device identifiers (a test checks the column names). The firmware files
  themselves are OEM-proprietary and are not committed; `tools/firmware/` rebuilds the download cache.
- Snapshot: 2026-12-03/04. The dumps are not versioned, so a rebuild may differ.

## Method

- The values are **simulated**, not read from a running device: `tools/firmware/build_dataset.py`
  re-implements init's load order (`PropertyLoadBootDefaults`): partition order, vendor-context
  restrictions, `import` lines (one SKU file picked), derived `ro.product.*`, `ro.build.fingerprint` and
  `ro.vendor.api_level`. `_src` records where each value came from.
- Motorola images remove `ro.build.id` and `ro.build.fingerprint` from their property files (set at run
  time): those fingerprints are **reconstructed** (`brand/name/device:release/vendor id/vendor
  incremental:type/tags`, `_src` = `motorola-reconstructed(unverified)`). In all, 14 builds use non-AOSP build
  ids (Sony software versions, Motorola, Fairphone).
- Properties that an app cannot read (`ro.bootimage.*`, most `ro.odm.build.*`) are in the data but the
  evaluation drops them.

## Counts

- By OEM (builds): Google 18, Samsung 12, Xiaomi/Redmi/POCO 22, OnePlus 6, OPPO/realme 6, vivo 3,
  Motorola 9, Sony 4, Nothing 5, ASUS 3, Nokia 3, Fairphone 2, Lenovo 2, Tecno 1.
- By Android release in `ro.build.fingerprint`: 12: 1, 13: 5, 14: 17, 15: 31, 16: 29, 17: 12, one preview
  (`Baklava`).
- 62 builds run a vendor image older than the system (GRF).
