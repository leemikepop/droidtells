# droidtells: 20261206T033945Z-baseline-stock-armOnly-api36.0

| axis | verdict | score / likely |
| --- | --- | --- |
| virtual | `likely_virtual` | 9.5 / 4.0 |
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

### gpu  OBSERVED · STRONG  3.0 / 4.0

| signal | strength | weight | evidence |
| --- | --- | --- | --- |
| vulkan_cpu_device | STRONG | 3.0 | {"devices": \[{"name": "llvmpipe (LLVM 21.1.2, 256 bits)", "type": 4, "vendor_id": 65541}\]} |

<details><summary>Observations (5)</summary>

| key | status | value |
| --- | --- | --- |
| gpu.vulkan.devices | present | \[{"api_version": "1.3.0", "device_id": 0, "name": "llvmpipe (LLVM 21.1.2, 256 bits)", "type": 4, "vendor_id": 65541}\] |
| gpu.gl.vendor | present | Google (Google Inc.) |
| gpu.gl.renderer | present | Android Emulator OpenGL ES Translator (Google SwiftShader) |
| gpu.gl.version | present | OpenGL ES 3.0 (OpenGL ES 3.0 SwiftShader 4.0.0.1) |
| build.soc_manufacturer | present | AOSP |

</details>

### sensors  OBSERVED · MODERATE  2.5 / 3.0

| signal | strength | weight | evidence |
| --- | --- | --- | --- |
| accel_constant | MODERATE | 2.5 | {"samples": 200, "distinct": \[1, 1, 1\]} |

<details><summary>Observations (3)</summary>

| key | status | value |
| --- | --- | --- |
| sensors.features | present | \["android.hardware.sensor.accelerometer", "android.hardware.sensor.ambient_temperature", "android.hardware.sensor.barometer", "android.hardware.sensor.compass", "android.hardware.sensor.gyroscope", "android.hardware.sensor.light", "android.hardware.sensor.proximity", "android.hardware.sensor.relative_humidity"\] |
| sensors.list | present | \[{"max_range": 39.30010223388672, "min_delay_us": 10000, "name": "Goldfish 3-axis Accelerometer", "resolution": 0.00024801588733680546, "string_type": "android.sensor.accelerometer", "type": 1, "vendor": "The Android Open Source Project", "version": 1}, {"max_range": 16.459999084472656, "min_delay_us": 10000, "name": "Goldfish 3-axis Gyroscope", "resolution": 0.0010000000474974513, "string_type": "android.sensor.gyroscope", "type": 4, "vendor": "The Android Open Source Project", "version": 1}, {… |
| sensors.accel.stats | present | {"distinct_x": 1, "distinct_y": 1, "distinct_z": 1, "dt_mean_ms": 10.0, "dt_sd_ms": 0.0, "samples": 200, "var_x": 0.0, "var_y": 0.0, "var_z": 0.0} |

</details>

### hardware_specs  NOT_OBSERVED · NONE  0.0 / 4.0

No signals or issues.

<details><summary>Observations (8)</summary>

| key | status | value |
| --- | --- | --- |
| build.model | present | sdk_gphone64_x86_64 |
| build.soc_manufacturer | present | AOSP |
| build.soc_model | present | ranchu |
| hw.mem_total_kb | present | 2531840 |
| hw.display | present | {"density_dpi": 160, "height_px": 640, "width_px": 320} |
| hw.cpu.count | present | 4 |
| hw.cpu.max_freq_khz | present | \[2700000, 2700000, 2700000, 2700000\] |
| hw.camera.facing | present | \["back"\] |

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
| prop.ro.build.version.release_or_codename | present | 16 |
| prop.ro.system.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.system_ext.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.product.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.vendor.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.odm.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.vendor_dlkm.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.odm_dlkm.build.fingerprint | absent | null |
| prop.ro.system_dlkm.build.fingerprint | present | google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys |
| prop.ro.product.vendor.device | present | emu64xa |
| prop.ro.product.odm.device | present | emu64xa |
| prop.ro.system.build.id | present | BE2A.250530.026.D1 |
| prop.ro.system_ext.build.id | present | BE2A.250530.026.D1 |
| prop.ro.product.build.id | present | BE2A.250530.026.D1 |
| prop.ro.vendor.build.version.release | present | 16 |

</details>
