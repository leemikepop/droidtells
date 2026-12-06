# droidtells: 20261203T160926Z-baseline-real-universal-2201123g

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
| build.model | present | 2201123G |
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
| prop.ro.build.version.release_or_codename | missing | null |
| prop.ro.system.build.fingerprint | present | qti/missi/missi:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys |
| prop.ro.system_ext.build.fingerprint | missing | null |
| prop.ro.product.build.fingerprint | present | Xiaomi/cupid/missi:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys |
| prop.ro.vendor.build.fingerprint | present | Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/OS3.0.3.0.VLCTWXM:user/release-keys |
| prop.ro.odm.build.fingerprint | present | Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/OS3.0.3.0.VLCTWXM:user/release-keys |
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
