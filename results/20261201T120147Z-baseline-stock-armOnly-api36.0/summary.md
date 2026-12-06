# droidtells: 20261201T120147Z-baseline-stock-armOnly-api36.0

| axis | verdict | score / likely |
| --- | --- | --- |
| virtual | `likely_virtual` | 4.0 / 4.0 |
| identity | `consistent` | 0.0 / 4.0 |

Reference policy v3

ADT raw: 6.0 review (absent, mixed_arm_x86_abis, native_bridge_properties_present)

ADT offline: 4.0 review (excluded: app_integrity, attestation, cloud_phone_pattern, device_graph, history_velocity, network_request)

## virtual

### abi_translation  OBSERVED · STRONG  4.0 / 4.0

| signal | strength | weight | evidence |
| --- | --- | --- | --- |
| mixed_arm_x86_abis | MODERATE | 2.0 | {"abis": \["arm64-v8a", "x86_64"\]} |
| native_bridge_props | MODERATE | 2.0 | {"prop.ro.dalvik.vm.isa.arm": "x86", "prop.ro.dalvik.vm.isa.arm64": "x86_64", "prop.ro.enable.native.bridge.exec": "1", "prop.ro.dalvik.vm.native.bridge": "libndk_translation.so"} |
| translator_mapped | STRONG | 3.0 | {"translators": \["libndk_translation.so"\]} |
| isa_kernel_mismatch | STRONG | 3.0 | {"compiled_abi": "arm64-v8a", "uname_machine": "x86_64"} |

<details><summary>Observations (9)</summary>

| key | status | value |
| --- | --- | --- |
| build.supported_abis | present | \["x86_64", "arm64-v8a"\] |
| prop.ro.product.cpu.abilist | present | x86_64,arm64-v8a |
| prop.ro.dalvik.vm.isa.arm | present | x86 |
| prop.ro.dalvik.vm.isa.arm64 | present | x86_64 |
| prop.ro.enable.native.bridge.exec | present | 1 |
| prop.ro.dalvik.vm.native.bridge | present | libndk_translation.so |
| native.maps.translators | present | \["libndk_translation.so"\] |
| native.compiled_abi | present | arm64-v8a |
| native.uname.machine | present | x86_64 |

</details>

### gpu  NOT_OBSERVED · NONE  0.0 / 4.0

No signals or issues.

<details><summary>Observations (5)</summary>

| key | status | value |
| --- | --- | --- |
| gpu.vulkan.devices | missing | null |
| gpu.gl.vendor | missing | null |
| gpu.gl.renderer | missing | null |
| gpu.gl.version | missing | null |
| build.soc_manufacturer | missing | null |

</details>

### sensors  NOT_OBSERVED · NONE  0.0 / 3.0

No signals or issues.

<details><summary>Observations (3)</summary>

| key | status | value |
| --- | --- | --- |
| sensors.features | missing | null |
| sensors.list | missing | null |
| sensors.accel.stats | missing | null |

</details>

### hardware_specs  NOT_OBSERVED · NONE  0.0 / 4.0

No signals or issues.

<details><summary>Observations (8)</summary>

| key | status | value |
| --- | --- | --- |
| build.model | present | sdk_gphone64_x86_64 |
| build.soc_manufacturer | missing | null |
| build.soc_model | missing | null |
| hw.mem_total_kb | missing | null |
| hw.display | missing | null |
| hw.cpu.count | missing | null |
| hw.cpu.max_freq_khz | missing | null |
| hw.camera.facing | missing | null |

</details>

## identity

### build_coherence  NOT_OBSERVED · NONE  0.0 / 4.0

No signals or issues.

<details><summary>Observations (26)</summary>

| key | status | value |
| --- | --- | --- |
| build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| build.brand | present | google |
| build.product | present | sdk_gphone64_x86_64 |
| build.device | present | emu64xa |
| build.release | present | 16 |
| build.id | present | BE2A.250530.026.D1 |
| build.incremental | present | 13818094 |
| build.type | present | user |
| build.tags | present | release-keys |
| build.sdk_int | present | 36 |
| prop.ro.product.first_api_level | present | 36 |
| prop.ro.build.version.release_or_codename | missing | null |
| prop.ro.system.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.system_ext.build.fingerprint | missing | null |
| prop.ro.product.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.vendor.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.odm.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.vendor_dlkm.build.fingerprint | missing | null |
| prop.ro.odm_dlkm.build.fingerprint | missing | null |
| prop.ro.system_dlkm.build.fingerprint | missing | null |
| prop.ro.product.vendor.device | missing | null |
| prop.ro.product.odm.device | missing | null |
| prop.ro.system.build.id | missing | null |
| prop.ro.system_ext.build.id | missing | null |
| prop.ro.product.build.id | missing | null |
| prop.ro.vendor.build.version.release | missing | null |

</details>
