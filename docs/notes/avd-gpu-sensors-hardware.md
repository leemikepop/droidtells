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
