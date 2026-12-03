# Changelog

Every committed change has an entry here (see [AGENTS.md](AGENTS.md#record-every-change)). Newest first.

## 2026-12-04

### Milestone 2 research notes

- **What:** three research notes for milestone 2: AVD GPU/sensor/hardware measurements in three GPU modes,
  property-area format and spoof-trace candidate checks, and a firmware study (96 genuine builds) that
  replaces `partition_fingerprint_mismatch` with five rules.
- **Why:** milestone 2 rules and weights must rest on measured or sourced facts; the v1 partition rule fires
  on 58 of 96 genuine firmware builds and on both real phones.
- **Where:** `docs/notes/avd-gpu-sensors-hardware.md`, `docs/notes/property-area-spoof-traces.md`,
  `docs/notes/partition-rule-firmware-study.md`. Branch `docs/m2-research`.
- **Verified:** AVD measurements from three throwaway AVDs (created and deleted by the lab's `ThrowawayAvd`,
  no leftover emulator or AVD); the firmware evaluation re-run reproduces 58 v1 false positives and 0 for
  the proposed set; device_faker's and PlayIntegrityFork's ARM-only builds checked on GitHub.
- **Follow-ups (maintainer decisions pending):** what to do with device_faker and PlayIntegrityFork, which
  cannot run on the x86_64 AVD; whether a real phone with a spoofed identity should still be able to score
  `likely_virtual` (today one family with two consistency findings is enough); whether a minimal
  firmware-derived property fixture may be committed.

### Agent guide and change record

- **What:** added `AGENTS.md` (where the development documents are, the change-record rule, multi-agent
  rules, scope guardrails, git, build/test and AVD rules), `CLAUDE.md` (loads `AGENTS.md`) and this
  changelog, back-filled with the earlier changes.
- **Why:** the maintainer wants every change recorded so that work split across several agents leaves
  nothing out. Committed rather than ignored so that agents in git worktrees see them.
- **Where:** `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`. Branch `docs/agents-guide`.
- **Verified:** documentation only; links checked against the tree.

### Relabel the rooted Pixel 7 runs; add a stock Xiaomi 12 baseline

- **What:** new lab method `real-rooted` (category `observed`) for real devices rooted by their owner,
  supported by `lab/run.py --device`. The two Pixel 7 runs were renamed from `baseline-real` to
  `real-rooted` (run id and manifest `method` only; report and score unchanged). Added two `baseline-real`
  runs on a bootloader-locked, unrooted Xiaomi 12 (HyperOS, Android 15), both `likely_real` 1.5. README
  results table and `docs/notes/real-device-observations.md` rewritten.
- **Why:** the Pixel 7 runs had been labelled as a stock phone, but the phone runs a custom kernel with
  KernelSU, SUSFS and spoofing modules. Its `/system/build.prop` confirmed that `generic_system_google`
  is the factory value, so the 1.5 is a false positive of `partition_fingerprint_mismatch`; the Xiaomi 12
  shows the same false positive (`missi` system and product images, vendor frozen on Android 12).
- **Maintainer decision (2026-12-03):** the project stays on emulator detection and AVD spoofing traces;
  root hiding on real phones is not a target. The rooted Pixel 7 serves as a false-positive guard and as
  the spoof-target identity (from its partition files, not runtime properties).
- **Where:** `lab/methods/real-rooted/`, `lab/src/droidtells_lab/cli.py`, `lab/tests/test_lab_cli.py`,
  `results/`, `README.md`, `docs/notes/real-device-observations.md`. Branch `fix/real-device-labels`,
  merged as `77d1f1d`.
- **Verified:** 175 tests pass; all six reports validate; redaction check passes; re-scoring every report
  reproduces its committed `score.json`; CI green on `main`.
- **Follow-ups:** redesign `partition_fingerprint_mismatch` in milestone 2 with the four real-device runs
  as regression fixtures; collect `ro.vendor.api_level` and the board API levels; re-run the Xiaomi 12
  baseline with the milestone 2 app on a verified clean boot.

## 2026-12-02

### Milestone 1: collector, scorer and lab skeleton

- **What:** the collector app (Java and native probes, `universal` and `armOnly` flavors), the host-side
  scorer with schema validation and the offline ADT reference, the lab driver for throwaway AVDs and real
  devices, redaction, CI, and the first results (stock API 36.0 AVD, Pixel 7).
- **Why:** milestone 1 of the design.
- **Where:** whole repository. Plan: `docs/superpowers/plans/2026-12-01-droidtells-m1-skeleton.md`.
  PR #1 (`m1-skeleton`), merged as `db20a8b`.
- **Verified:** 173 tests; CI green on `main` (Android unit tests and both APKs, Python tests, report
  validation, redaction check).
