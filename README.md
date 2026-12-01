# droidtells

droidtells is an open-source Android detector that decides whether an app is running on an emulator
and whether the device identity has been spoofed. It combines consistency checks scored per signal
family, rather than signature lists, and validates itself against public spoofing methods applied
reproducibly on x86_64 AVDs with KernelSU, producing a method-by-detection-family matrix. The project
is a work in progress.

## Credits

- reveny, "Detecting Android Emulators the Right Way", 2026-08-16; ADT: github.com/reveny/Android-Device-Trust (Apache-2.0)
- eltavine/Duck-Detector-Refactoring (Apache-2.0)
- Vidas & Christin, ASIACCS '14; Jing et al., Morpheus, ACSAC '14; Li et al., ISSRE '24; Proteus, RAID '18
- Method upstreams: Enginex0/resetprop-rs, Seyud/device_faker, osm0sis/PlayIntegrityFork,
  eltavine/Duck-ToolBox, Dr-TSNG/ZygiskNext, PerformanC/ReZygisk, JingMatrix/NeoZygisk,
  snake-4/Zygisk-Assistant
