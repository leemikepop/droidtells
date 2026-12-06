# droidtells: 20261201T155518Z-real-rooted-universal-pixel-7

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
| build.model | present | Pixel 7 |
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
| prop.ro.product.first_api_level | present | 32 |
| prop.ro.build.version.release_or_codename | missing | null |
| prop.ro.system.build.fingerprint | present | google/generic_system_google/generic:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.system_ext.build.fingerprint | missing | null |
| prop.ro.product.build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.vendor.build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
| prop.ro.odm.build.fingerprint | present | google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys |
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
