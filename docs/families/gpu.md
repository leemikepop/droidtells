# Family: gpu

Rules in `scorer/src/droidtells_score/rules/gpu.py`, weights in `weights/v3.yaml` (cap 4.0, axis `virtual`).
Inputs: `gpu.vulkan.devices` (device name, type, vendor ID, device ID, API version of every physical Vulkan device)
and `build.soc_manufacturer`. The GL strings (`gpu.gl.vendor`, `gpu.gl.renderer`, `gpu.gl.version`) are collected
but no rule reads them.

## Findings

| Code | Weight | Consistency | Fires when | Emulator trait |
| :--- | ---: | :--- | :--- | :--- |
| `vulkan_cpu_device` | 3.0 | no | at least one device and every device has type 4 (CPU) | An AVD with a software GPU exposes a Mesa `llvmpipe` device; a phone exposes its hardware GPU. |
| `vulkan_desktop_gpu` | 3.0 | no | any device has type 2 (discrete) or 3 (virtual) | Phones have integrated GPUs (type 1); a discrete or virtual GPU is a host GPU passed through by an emulator. |
| `gpu_vendor_soc_mismatch` | 2.0 | yes | `build.soc_manufacturer` is in the SoC table, at least one type-1 (integrated) device exists, and none has one of its vendor IDs; a CPU-only list is left to `vulkan_cpu_device` | A spoofed SoC identity on top of a different GPU (for example `QTI` with a Mali device). |

SoC table (case-insensitive manufacturer to Vulkan vendor IDs): `QTI`, `Qualcomm` `0x5143`; `Google`, `Mediatek`,
`Spreadtrum`, `Unisoc` `0x13B5`, `0x1010`; `Samsung` `0x13B5`, `0x144D`, `0x1002`. Samsung accepts the AMD ID because Exynos Xclipse GPUs are AMD RDNA and
whether they report `0x144D` or `0x1002` is unverified; a genuine Samsung phone must not fire. The cost: an AVD on
an AMD integrated host GPU that claims Samsung evades this one check. Any other manufacturer: no check. Type 0
(OTHER) never fires a rule, and an unlisted manufacturer is not evidence of anything.

## Evidence

- Stock AVD (API 36.0 x86_64, both flavors): one Vulkan device, type 4, vendor ID 65541 (`0x10005`, the Mesa
  vendor ID), `llvmpipe`. `build.soc_manufacturer` is `AOSP`, so the vendor check is silent and the AVD is caught
  by `vulkan_cpu_device`. See [avd-gpu-sensors-hardware.md](../notes/avd-gpu-sensors-hardware.md), section "What the
  app sees (M2b collector)".
- The stock universal fixture plus this device scores `likely_virtual` and corroborated: `gpu` 3.0 and
  `abi_translation` 4.0 are two families (`scorer/tests/test_gpu.py`).
- Real phones (verified clean, 2026-12-06, both flavors identical): Pixel 7 `Mali-G710`, type 1, vendor ID
  `0x13B5` with `build.soc_manufacturer` `Google`; Xiaomi 12 `Adreno (TM) 730`, type 1, vendor ID `0x5143` with
  soc `QTI`. Neither fires a rule.

## Known gaps

- The Vulkan probe runs in the app process: a driver crash during it cannot be caught.
- No absent weights in M2b: a report without `gpu.*` keys is not charged, so hiding the data is free until M2d.
  Only a present value of the wrong shape is charged (`malformed`, 2.0).
- The GL strings (SwiftShader, "Android Emulator OpenGL ES Translator") are observations only. Name lists are not
  used as a signal; only the device type and the vendor ID are.
- A host GPU passed through to an emulator reports type 1 or 2 and is caught only when its vendor does not match
  the SoC. A device whose SoC manufacturer is not in the table is never checked.
