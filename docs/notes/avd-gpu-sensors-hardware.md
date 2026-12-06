# AVD GPU, sensor and hardware observations (milestone 2 input)

Measured 2026-12-04 on throwaway API 36.0 `google_apis_playstore` x86_64 AVDs created by the lab's
`ThrowawayAvd` (`-no-window -no-audio -no-boot-anim -no-snapshot -wipe-data`, Emulator on a Windows host),
one boot per GPU mode, read over `adb shell` (`cmd gpu vkjson`, `dumpsys SurfaceFlinger`, `getprop`,
`dumpsys sensorservice`, `pm list features`, `/proc/meminfo`, `/proc/cpuinfo`, `wm`, `dumpsys media.camera`).
These are shell-side views; the milestone 2 collector must confirm what an app sees.

## GPU

| | default (what the lab uses) | `-gpu host` | `-gpu swiftshader_indirect` |
| :--- | :--- | :--- | :--- |
| Vulkan device | `llvmpipe (LLVM 21.1.2, 256 bits)`, Mesa 25.2.4 | the host's NVIDIA laptop GPU, Windows driver | `SwiftShader Device (LLVM 10.0.0)` |
| `deviceType` | 4 `CPU` | 2 `DISCRETE_GPU` | 4 `CPU` |
| `vendorID` | `0x10005` (Mesa) | `0x10DE` (NVIDIA) | `0x1AE0` (Google) |
| GLES | 3.0, SwiftShader translator | 3.1, host GL through the emulator translator | 3.0, SwiftShader translator |
| `ro.opengles.version` | 196608 | 196609 | 196608 |

All three modes are caught by consistency alone, without name lists: a phone's Vulkan device is an
integrated GPU whose vendor matches its SoC (Qualcomm `0x5143`, ARM `0x13B5`, Imagination `0x1010`,
Samsung Xclipse `0x144D`), never a CPU device and never a desktop discrete GPU. `-gpu host` (the catalog's
`emu-gpu-host`) trades the CPU device for a discrete desktop GPU, which is a stronger tell.
`ro.hardware.vulkan`, `ro.hardware.egl` and `ro.soc.model` read `ranchu`/`emulation`/`ranchu`; those are names
and stay out of the primary signals.

## Sensors

20 sensors in every mode: Goldfish accelerometer, gyroscope, magnetometer (plus uncalibrated variants),
orientation, ambient temperature, proximity, light, pressure, relative humidity, and the AOSP fusion sensors.
The declared `android.hardware.sensor.*` features (accelerometer, ambient_temperature, barometer, compass,
gyroscope, light, proximity, relative_humidity) all have a matching sensor: no feature-without-sensor desync
on the stock AVD. Accelerometer sample statistics need the app (milestone 2 collector).

## Hardware

- `MemTotal` 2 531 840 kB; 4 CPUs; `/proc/cpuinfo` shows the host's Intel CPU and x86 flags (including
  `hypervisor`); `cpuinfo_max_freq` 2 700 000 (the host's base clock).
- Display 320×640 at 160 dpi (the lab's default hardware profile, no device skin).
- Camera service lists 1 device (back), while the features declare `camera.front` and `camera.flash`.
  To confirm through `CameraManager` before any rule uses it.

## What the app sees (M2b collector)

Measured 2026-12-06 with the milestone 2b collector (debug build of both flavors) on the stock AVD of the lab's
`baseline-stock` method: API 36.0 x86_64 image, default hardware profile, software GPU, one throwaway AVD,
`lab/run.py --image 36.0 --method baseline-stock --flavor both`. The `universal` and `armOnly` flavors returned
identical values for every new key, and none of them has a status other than `present`: the Vulkan and EGL calls
through the native bridge did not fail under `armOnly`.

| Key | Value (both flavors) |
| :--- | :--- |
| `gpu.vulkan.devices` | one device: type 4 (CPU), vendor ID 65541 (`0x10005`, the Mesa vendor ID, not a PCI one), name `llvmpipe (LLVM 21.1.2, 256 bits)`, API 1.3.0 |
| `gpu.gl.vendor` | `Google (Google Inc.)` |
| `gpu.gl.renderer` | `Android Emulator OpenGL ES Translator (Google SwiftShader)` |
| `gpu.gl.version` | `OpenGL ES 3.0 (OpenGL ES 3.0 SwiftShader 4.0.0.1)` |
| `build.soc_manufacturer`, `build.soc_model` | `AOSP`, `ranchu` |
| `sensors.features` | the 8 declared `android.hardware.sensor.*` features (accelerometer, ambient_temperature, barometer, compass, gyroscope, light, proximity, relative_humidity) |
| `sensors.list` | 18 sensors: 12 with vendor "The Android Open Source Project" (Goldfish: accelerometer (1), gyroscope (4), magnetic field (2), orientation (3), ambient temperature (13), proximity (8), light (5), pressure (6), humidity (12), the uncalibrated variants (14, 16, 35)) and 6 with vendor "AOSP" (fusion: game rotation vector (15), geomagnetic rotation vector (20), gravity (9), linear acceleration (10), rotation vector (11), orientation (3)); type 3 therefore appears twice, once Goldfish and once fusion |
| `sensors.accel.stats` | 200 samples; `distinct_x`, `distinct_y`, `distinct_z` all 1; variance 0.0 on each axis; `dt` mean 10.0 ms, standard deviation 0.0 ms |
| `hw.mem_total_kb` | 2 531 840 |
| `hw.display` | 320 x 640 px, 160 dpi |
| `hw.cpu.count`, `hw.cpu.max_freq_khz` | 4; 2 700 000 on each core |
| `hw.camera.facing` | `["back"]` |

What this says for the rules in milestone 2b:

- **`vulkan_cpu_device` (every device type 4)**: confirmed. The only Vulkan device is a CPU one.
- **`accel_constant` (at least 50 samples and `distinct_x/y/z` all 1)**: confirmed. The AVD accelerometer is
  constant: 200 samples, one distinct value per axis. The emulator's default sensor values never change unless
  the extended controls or the console move the virtual device, and the samples arrive on a perfectly regular
  10 ms clock (`dt` standard deviation 0.0), which a real sensor does not produce. The threshold of 50 samples is
  well below the 200 that the collector gets.
- **`sensor_feature_without_sensor`**: not fired. Every declared feature has a sensor of its type (accelerometer 1,
  compass 2, gyroscope 4, light 5, barometer 6, proximity 8, relative_humidity 12, ambient_temperature 13). The
  rule is for a spoofed or edited feature list, not for the stock AVD.
- **`gpu_vendor_soc_mismatch`**: silent. `build.soc_manufacturer` is `AOSP`, which is not in the table, so there
  is no check. The stock AVD is caught by the CPU device, not by a vendor mismatch.
- **Camera**: `CameraManager` lists one camera (back), confirming the shell reading above: the features declare
  `camera.front` and `camera.flash` but the front camera is missing. No rule uses this yet.
- **Hardware values** (4 CPUs, 2.5 GB, 320 x 640 at 160 dpi) are lab profile settings, not emulator traits;
  they depend on the AVD configuration and stay out of the rules.
