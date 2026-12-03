# Property area and spoof traces (milestone 2 research)

Desk research, 2026-12-04, from AOSP source and the catalog methods' source code. Nothing here is measured
yet; section "To measure" lists what must be confirmed on an AVD before a rule relies on it.

## Property area format (bionic, Android 15–17, unchanged on disk)

- `prop_area` header (128 bytes): `bytes_used` @0, `serial` @4, magic `0x504f5250` @8, version `0xfc6ed0ab`
  @12, data @128. Areas are 128 KiB. The allocator only appends; AOSP never removes objects.
- Data: root `prop_trie_node` (20 bytes), then the dirty backup area (92 bytes, Android 11+), first object at
  data offset 112. Trie siblings form a binary search tree ordered by name length, then `strncmp`.
- `prop_info`: `serial` @0, `value[92]` @4, `name` @96. Serial bits 24–31 = value length, bit 16 = long flag,
  bit 0 = dirty, low 24 bits = update counter. A new property has counter 0; each update adds 2.
- init refuses to update an existing `ro.*` property, so on an unmodified system every `ro.*` keeps counter
  0 and a zero-filled value tail. Long values (Android 12+) exist only for `ro.*`.
- `properties_serial`'s header serial counts all adds and updates since boot; per-context area serials stay 0.
- `appcompat_override/` mirrors areas when init is built with it (15/16: bind-mounted for selected apps;
  17: looked up through `ro.appcompat_override.<name>`).

Sources: bionic `libc/system_properties/` on `android15-release`, `android16-release`, `android17-release`;
`system/core/init/property_service.cpp`.

## What an unprivileged app can read

- `/dev/__properties__/` is 0711 (no listing); `property_info` (context names) and `properties_serial` are
  readable. Areas whose context appdomain may `get_prop`: `build_prop` (`ro.build.*`, `ro.product.*`,
  `ro.system.build.*`), `build_vendor_prop` (`ro.product.vendor.*`), `fingerprint_prop`, `bootloader_prop`
  (`ro.boot.*`, `ro.hardware`), `soc_prop`, `dalvik_config_prop` and others. `vendor_default_prop`
  (`ro.vendor.*` not otherwise labelled, most `ro.odm.*`) is not readable on Treble devices.
- `/system/build.prop` is readable (`system_file`); vendor build.prop is not.
- `SystemProperties.get` is a hidden API; whether reflection works at targetSdk 37 is unverified, so the
  public Java leg is `Build.*`.

Source: `system/sepolicy` `private/domain.te`, `private/property_contexts` (same rules in 15–17).

## Catalog methods: mechanism and traces

| Method | How it changes properties | What an app can observe |
| :--- | :--- | :--- |
| KernelSU / KernelSU-Next `resetprop` (`ksu_props`) | in-place write, restores the serial, zero-fills the tail, writes the appcompat copy; rebuilds an area only with `-c` | almost nothing in the area; holes after delete or long writes without `-c`; Java/native mismatch if applied after zygote; runtime vs `/system/build.prop` |
| `resetprop-rs` (`--stealth`, `--nuke`, `-d`) | in place; per source the counter becomes 2 and the old tail is not cleared; `-d` leaves holes until `--compact`; `--nuke` substitutes names | `ro.*` counter ≠ 0, non-zero tail (can leak the old value), holes, names libc cannot route |
| device_faker | process-private copies of the areas (Zygisk), JNI writes to `Build` | raw read ≠ libc/Java; libc's `prop_info*` outside the shared mapping. **arm64-only release** |
| PlayIntegrityFork | Zygisk part acts only in GMS/Play Store processes; scripts run `resetprop` on boot-state props, delete and compact | Zygisk part never reaches our app; script part as for KernelSU `resetprop`. **ARM-only build** |
| Frida script (Build/SystemProperties hooks) | Java field writes, native inline hooks on `__system_property_*` | Java vs native vs raw mismatch; libc prologue ≠ `libc.so` on disk; agent mappings |
| SUSFS | does not touch property areas; hides file-backed maps only (not anonymous memory, not inline hooks) | — |
| Zygisk Assistant | system-wide rewrite of `ro.*` with non-zero tail (counter kept, per source) | clears the tail trace |

## Candidate checks for `spoof_traces`

In priority order:

1. **prop_read_paths_agree**: ~20 identity `ro.*` keys read through Java `Build`, native
   `__system_property_find`/`read_callback`, a fresh raw `mmap` of the area (found via `property_info`), and a
   `getprop` subprocess must agree.
2. **prop_pointer_provenance**: the `prop_info*` libc returns lies in a shared read-only mapping of the
   expected `/dev/__properties__` file; no anonymous mapping starts with the area magic.
3. **ro_pristine_serial / ro_pristine_padding**: every `ro.*` has counter 0 and a zero tail (skip appcompat
   overrides).
4. **prop_area_layout**: no gaps or unreachable bytes below `bytes_used`, no empty trie leaves, context-area
   header serial 0, empty dirty backup in `ro.`-only areas.
5. **prop_routing_consistency**: every raw property is found by libc in the same area, BST order holds.
6. **libc_prop_hook_bytes**: the first bytes of the libc property functions match `libc.so` on disk.
7. **system_buildprop_vs_runtime**: `ro.system.build.*` / `ro.product.system.*` equal `/system/build.prop`
   (after measuring init's load order on real devices).
8. Property counts and the global serial as raw data only, no weight.

Not used: allocation-order rules (init adds properties late legitimately), Zygisk-loader or root-artifact
scans (broad root detection is a non-goal), executable anonymous/memfd maps as a scored signal (ART JIT,
ndk_translation and WebView produce them).

Expected outcome: `resetprop` from KernelSU applied before zygote leaves little for this family; that case is
`build_coherence`'s job, and the matrix will say so.

Prior art (ideas only): Duck Detector's system-properties evidence notes (Apache-2.0), Zygisk Assistant's
property reset (MIT), Magisk's `system_properties` fork commits on serial restore and zero padding,
`lucidusdev/android_properties` (MIT).

## To measure on an AVD

- Which `resetprop` the platform's KernelSU-Next ships, and whether its `system.prop` loader compacts.
- App-domain readability of each area and of `/system/build.prop` (both flavors), and whether
  `appcompat_override/` exists on API 36.
- Before/after area snapshots for each method: counters, tails, holes, routing.
- `resetprop-rs` on-device behaviour (counter, tail) and Zygisk Assistant's effect.
- Java vs native timing: methods applied from `post-fs-data`/`system.prop` vs over adb after boot.
- Stock false-positive baseline: the app's own maps (both flavors) and the readable areas on the stock AVD,
  and, with the maintainer's approval, on the stock Xiaomi 12.
