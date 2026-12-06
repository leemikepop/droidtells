# droidtells: 20261206T040941Z-baseline-real-universal-2201123g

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
| build.supported_abis | present | \["arm64-v8a", "armeabi-v7a", "armeabi"\] |
| prop.ro.product.cpu.abilist | present | arm64-v8a,armeabi-v7a,armeabi |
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
| gpu.vulkan.devices | present | \[{"api_version": "1.1.128", "device_id": 117637121, "name": "Adreno (TM) 730", "type": 1, "vendor_id": 20803}\] |
| gpu.gl.vendor | present | Qualcomm |
| gpu.gl.renderer | present | Adreno (TM) 730 |
| gpu.gl.version | present | OpenGL ES 3.2 V@0615.95 (GIT@c1fe339905, Id5fe42143e, 1737637074) (Date:01/23/25) |
| build.soc_manufacturer | present | QTI |

</details>

### sensors  NOT_OBSERVED · NONE  0.0 / 3.0

No signals or issues.

<details><summary>Observations (3)</summary>

| key | status | value |
| --- | --- | --- |
| sensors.features | present | \["android.hardware.sensor.accelerometer", "android.hardware.sensor.compass", "android.hardware.sensor.gyroscope", "android.hardware.sensor.light", "android.hardware.sensor.proximity", "android.hardware.sensor.stepcounter", "android.hardware.sensor.stepdetector"\] |
| sensors.list | present | \[{"max_range": 5.0, "min_delay_us": 200000, "name": "Proximity Sensor", "resolution": 1.0, "string_type": "android.sensor.proximity", "type": 8, "vendor": "xiaomi Inc.", "version": 1}, {"max_range": 78.45320129394531, "min_delay_us": 5000, "name": "lsm6dso Accelerometer Non-wakeup", "resolution": 0.0023928226437419653, "string_type": "android.sensor.accelerometer", "type": 1, "vendor": "STMicro", "version": 142920}, {"max_range": 4912.05029296875, "min_delay_us": 10000, "name": "ak0991x Magnetom… |
| sensors.accel.stats | present | {"distinct_x": 14, "distinct_y": 15, "distinct_z": 17, "dt_mean_ms": 9.772630603015068, "dt_sd_ms": 0.0008023655404445154, "samples": 200, "var_x": 4.224906754287958e-05, "var_y": 5.4849948665930143e-05, "var_z": 6.262330871104024e-05} |

</details>

### hardware_specs  NOT_OBSERVED · NONE  0.0 / 4.0

No signals or issues.

<details><summary>Observations (8)</summary>

| key | status | value |
| --- | --- | --- |
| build.model | present | 2201123G |
| build.soc_manufacturer | present | QTI |
| build.soc_model | present | SM8450 |
| hw.mem_total_kb | present | 11427552 |
| hw.display | present | {"density_dpi": 440, "height_px": 2400, "width_px": 1080} |
| hw.cpu.count | present | 8 |
| hw.cpu.max_freq_khz | present | \[1785600, 1785600, 1785600, 1785600, 2496000, 2496000, 2496000, 2995200\] |
| hw.camera.facing | present | \["back", "front"\] |

</details>

## identity

### build_coherence  NOT_OBSERVED · NONE  0.0 / 4.0

No signals or issues.

<details><summary>Observations (26)</summary>

| key | status | value |
| --- | --- | --- |
| build.fingerprint | present | Xiaomi/cupid_global/cupid:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys |
| build.brand | present | Xiaomi |
| build.product | present | cupid_global |
| build.device | present | cupid |
| build.release | present | 15 |
| build.id | present | AQ3A.250226.002 |
| build.incremental | present | OS3.0.3.0.VLCTWXM |
| build.type | present | user |
| build.tags | present | release-keys |
| build.sdk_int | present | 35 |
| prop.ro.product.first_api_level | present | 31 |
| prop.ro.build.version.release_or_codename | present | 15 |
| prop.ro.system.build.fingerprint | present | qti/missi/missi:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys |
| prop.ro.system_ext.build.fingerprint | present | qti/missi/missi:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys |
| prop.ro.product.build.fingerprint | present | Xiaomi/cupid/missi:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys |
| prop.ro.vendor.build.fingerprint | present | Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/OS3.0.3.0.VLCTWXM:user/release-keys |
| prop.ro.odm.build.fingerprint | present | Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/OS3.0.3.0.VLCTWXM:user/release-keys |
| prop.ro.vendor_dlkm.build.fingerprint | present | Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/OS3.0.3.0.VLCTWXM:user/release-keys |
| prop.ro.odm_dlkm.build.fingerprint | absent | null |
| prop.ro.system_dlkm.build.fingerprint | absent | null |
| prop.ro.product.vendor.device | present | cupid |
| prop.ro.product.odm.device | present | cupid |
| prop.ro.system.build.id | present | AQ3A.250226.002 |
| prop.ro.system_ext.build.id | present | AQ3A.250226.002 |
| prop.ro.product.build.id | present | AQ3A.250226.002 |
| prop.ro.vendor.build.version.release | present | 12 |

</details>
