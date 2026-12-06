# droidtells: 20261206T034921Z-baseline-real-universal-pixel-7

| axis | verdict | score / likely |
| --- | --- | --- |
| virtual | `likely_real` | 0.0 / 4.0 |
| identity | `consistent` | 0.0 / 4.0 |

Reference policy v3

ADT raw: 2.0 low_risk (absent)

ADT offline: 0 low_risk (excluded: app_integrity, attestation, cloud_phone_pattern, device_graph, history_velocity, network_request)

## virtual

### abi_translation  NOT_OBSERVED · NONE  0.0 / 4.0

No signals or issues.

<details><summary>Observations (9)</summary>

| key | status | value |
| --- | --- | --- |
| build.supported_abis | present | \["arm64-v8a"\] |
| prop.ro.product.cpu.abilist | present | arm64-v8a |
| prop.ro.dalvik.vm.isa.arm | absent | null |
| prop.ro.dalvik.vm.isa.arm64 | absent | null |
| prop.ro.enable.native.bridge.exec | absent | null |
| prop.ro.dalvik.vm.native.bridge | present | 0 |
| native.maps.translators | present | \[\] |
| native.compiled_abi | present | arm64-v8a |
| native.uname.machine | present | aarch64 |

</details>

### gpu  NOT_OBSERVED · NONE  0.0 / 4.0

No signals or issues.

<details><summary>Observations (5)</summary>

| key | status | value |
| --- | --- | --- |
| gpu.vulkan.devices | present | \[{"api_version": "1.4.343", "device_id": 2824994816, "name": "Mali-G710", "type": 1, "vendor_id": 5045}\] |
| gpu.gl.vendor | present | ARM |
| gpu.gl.renderer | present | Mali-G710 |
| gpu.gl.version | present | OpenGL ES 3.2 v1.r54p3-00eac0.1848e3b066182d5bb5a345ab256f13ee |
| build.soc_manufacturer | present | Google |

</details>

### sensors  NOT_OBSERVED · NONE  0.0 / 2.0

No signals or issues.

<details><summary>Observations (3)</summary>

| key | status | value |
| --- | --- | --- |
| sensors.features | present | \["android.hardware.sensor.accelerometer", "android.hardware.sensor.barometer", "android.hardware.sensor.compass", "android.hardware.sensor.dynamic.head_tracker", "android.hardware.sensor.gyroscope", "android.hardware.sensor.hifi_sensors", "android.hardware.sensor.light", "android.hardware.sensor.proximity", "android.hardware.sensor.stepcounter", "android.hardware.sensor.stepdetector"\] |
| sensors.list | present | \[{"max_range": 1.0, "min_delay_us": 1000, "name": "Dynamic Sensor Manager", "resolution": 1.0, "string_type": "android.sensor.dynamic_sensor_meta", "type": 32, "vendor": "Google", "version": 1}, {"max_range": 156.90640258789062, "min_delay_us": 5000, "name": "LSM6DSV Accelerometer", "resolution": 0.004785645287483931, "string_type": "android.sensor.accelerometer", "type": 1, "vendor": "STMicro", "version": 1}, {"max_range": 3198.15673828125, "min_delay_us": 10000, "name": "MMC56X3X Magnetometer"… |
| sensors.accel.stats | present | {"distinct_x": 5, "distinct_y": 5, "distinct_z": 10, "dt_mean_ms": 8.488710381909547, "dt_sd_ms": 0.016781635479347235, "samples": 200, "var_x": 1.2467375753440792e-05, "var_y": 1.3988281914754223e-05, "var_z": 2.2922774645756783e-05} |

</details>

### hardware_specs  NOT_OBSERVED · NONE  0.0 / 3.0

No signals or issues.

<details><summary>Observations (8)</summary>

| key | status | value |
| --- | --- | --- |
| build.model | present | Pixel 7 |
| build.soc_manufacturer | present | Google |
| build.soc_model | present | GS201 |
| hw.mem_total_kb | present | 7647536 |
| hw.display | present | {"density_dpi": 420, "height_px": 2400, "width_px": 1080} |
| hw.cpu.count | present | 8 |
| hw.cpu.max_freq_khz | present | \[1803000, 1803000, 1803000, 1803000, 2348000, 2348000, 2850000, 2850000\] |
| hw.camera.facing | present | \["back", "front"\] |

</details>

## identity

### build_coherence  NOT_OBSERVED · NONE  0.0 / 4.0

No signals or issues.

<details><summary>Observations (26)</summary>

| key | status | value |
| --- | --- | --- |
| build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
| build.brand | present | google |
| build.product | present | panther |
| build.device | present | panther |
| build.release | present | 17 |
| build.id | present | CP3A.261005.002.A1 |
| build.incremental | present | 16269273 |
| build.type | present | user |
| build.tags | present | release-keys |
| build.sdk_int | present | 37 |
| prop.ro.product.first_api_level | present | 33 |
| prop.ro.build.version.release_or_codename | present | 17 |
| prop.ro.system.build.fingerprint | present | google/generic_system_google/generic:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.system_ext.build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.product.build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.vendor.build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.odm.build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.vendor_dlkm.build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.odm_dlkm.build.fingerprint | absent | null |
| prop.ro.system_dlkm.build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.product.vendor.device | present | panther |
| prop.ro.product.odm.device | present | panther |
| prop.ro.system.build.id | present | CP3A.261005.002.A1 |
| prop.ro.system_ext.build.id | present | CP3A.261005.002.A1 |
| prop.ro.product.build.id | present | CP3A.261005.002.A1 |
| prop.ro.vendor.build.version.release | present | 17 |

</details>
