# ndk_translation observations

Values that droidtells collected on a stock emulator. They back the stock fixtures in
`scorer/tests/fixtures/`.

## API 36.0, `google_apis_playstore` x86_64 (2026-12-01)

Image fingerprint `google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys`,
kernel `6.6.66-android15-8-gb66429556fb8-ab13070261`. The throwaway AVD was booted with `-wipe-data`, both
debug flavors were installed and each was run once in headless mode.

| Signal | `universal` (x86_64 library) | `armOnly` (arm64-v8a library through the native bridge) |
| :--- | :--- | :--- |
| `native.compiled_abi` | `x86_64` | `arm64-v8a` |
| `native.uname.machine` | `x86_64` | `x86_64` |
| `native.hwcap` | `0xf8bfbff` (x86 CPUID bits) | `0x19b` (arm64 `HWCAP_*` bits: FP, ASIMD, AES, PMULL, CRC32, ATOMICS) |
| `native.maps.translators` | `["libndk_translation.so"]` | `["libndk_translation.so"]` |
| `prop.ro.dalvik.vm.native.bridge` | `libndk_translation.so` | same |
| `prop.ro.enable.native.bridge.exec` | `1` | same |
| `prop.ro.dalvik.vm.isa.arm` | `x86` | same |
| `prop.ro.dalvik.vm.isa.arm64` | `x86_64` | same |
| `collection_ms` | 674 | 2188 |

What this shows:

- ndk_translation translates `getauxval(AT_HWCAP)` (the arm64 library sees arm64 HWCAP bits), but it
  does not translate `uname()`: `machine` stays `x86_64`. So `isa_kernel_mismatch` fires for `armOnly`
  (`arm64-v8a` against `x86_64`), as the scorer expects.
- `libndk_translation.so` is mapped in the `universal` process too, although that process runs no
  translated code. The mapping is the 64-bit host-side library, `/system/lib64/libndk_translation.so`
  (checked in `/proc/<pid>/maps` of the universal process), presumably loaded when the runtime sets up
  the native bridge for every app process on this image. So
  `native.maps.translators` being non-empty does not by itself show that the reporting library is
  translated; on this image it shows only that a native bridge is installed, like the bridge
  properties do.
