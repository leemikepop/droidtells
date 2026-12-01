# droidtells Milestone 1 (Skeleton) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An end-to-end skeleton: both app flavors write a v1 JSON report with the `build_coherence` and `abi_translation` signals, the host scorer (and the ADT reference scorer) scores it, `lab/run.py` produces `results/<run-id>/` for `baseline-stock` on a throwaway API 36.0 AVD and for a USB-connected real phone (redacted).

**Architecture:** The Android app (Kotlin + C++17 via JNI) only collects raw tri-state signals and writes JSON; it never decides. A Python package `droidtells_score` validates reports against a JSON Schema, applies rules whose weights live in `scorer/weights/v1.yaml`, and optionally runs ADT's vendored `risk.py` through an adapter. A second Python package `droidtells_lab` drives the emulator/adb, writes the manifest, and redacts real-device reports.

**Tech Stack:** AGP 9.5.3 (built-in Kotlin), Gradle 9.9.3 wrapper, Kotlin 2.4.21, Compose BOM 2026.11.01, kotlinx-serialization-json, NDK 30.0.16138531, CMake 4.1.2, compileSdk 37 / minSdk 29; Python ≥ 3.11 (local 3.13.2) with PyYAML, jsonschema, cryptography (ADT needs it), pytest.

**Spec:** `docs/superpowers/specs/2026-12-01-droidtells-design.md`

**Later milestones** (gpu/sensors/hardware_specs/spoof_traces/negative; lab methods and matrix; catalog, Duck column, README narrative) get their own plans after this one lands.

## Global Constraints

- Repo root: `C:\Users\leemi\Workspaces\droidtells`. License Apache-2.0. All docs, comments and commit messages in English.
- applicationId `io.leemikepop.droidtells`; armOnly flavor adds suffix `.armonly`. Kotlin package `io.leemikepop.droidtells`.
- Flavors: `universal` (abiFilters `arm64-v8a`, `x86_64`), `armOnly` (abiFilters `arm64-v8a`).
- Native libs link with `-Wl,-z,max-page-size=16384`.
- Every signal is `{"status": "present"|"absent"|"error", "value"?, "source": "java"|"native"|"raw", "error"?}`. An empty-string or missing property is `absent`, never `present` with `""`.
- No verdicts on the device; weights never in the APK.
- AVD rules (from `avd-kernelsu-x86_64/AGENTS.md`): never touch the SDK `ramdisk.img` or the maintainer's `API<level>-GAPPS` AVDs; `-wipe-data` only on AVDs this run created, deleted afterwards; no `adb reboot`; one emulator per port, refuse to start if the port is taken. Lab emulator port: `5600`.
- ADT files are vendored unmodified from `reveny/Android-Device-Trust@32fa5a4e176b15e644285e999efd799cad66ad06` under `third_party/adt/` with its LICENSE.
- Commits: identity `leemikepop <42738180+leemikepop@users.noreply.github.com>`; conventional messages; trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` only (no `Claude-Session:`). Stage paths explicitly.
- `*.sh` and `*.patch` are LF (`.gitattributes`).
- Creating the GitHub repository or pushing anything needs the maintainer's explicit OK (Task 9).

## Review Focus

1. A property that exists but is empty (`""`) must come out `absent` in the app and be scored as absent, not as "present and mismatching" (tests in Task 2 and Task 6).
2. A report with an unknown `schema_version` or a malformed signal must fail validation with a clear message, not a stack trace (test in Task 2).
3. Under `armOnly` the native library may fail to load or a probe may fail; the report must still be written with those signals as `error` (test in Task 6).
4. A lab run interrupted mid-way (boot timeout, exception, Ctrl-C) must still kill its emulator and delete its AVD, and must refuse to start when port 5600 is already in use (tests in Task 8).
5. Identifier-looking values in unexpected keys of a real-device report (IMEI-like digits, MAC, e-mail) must be caught; `--check` must exit non-zero (test in Task 9).

---

### Task 1: Repository bootstrap

**Files:**
- Create: `LICENSE` (Apache-2.0 full text), `README.md` (one paragraph + credits list from spec §7), `.gitignore` (Gradle/Android/Python/`.venv`/`local.properties`), `.gitattributes` (`* text=auto`, `*.sh text eol=lf`, `*.patch text eol=lf`)
- Existing: `docs/superpowers/specs/2026-12-01-droidtells-design.md`, this plan

- [ ] **Step 1:** `git init -b main` in the repo root; confirm `git config user.email` resolves to the noreply address (global). If a repo-local Gmail override appears, stop and tell the maintainer.
- [ ] **Step 2:** Write the four files above.
- [ ] **Step 3:** Commit to `main` (the only direct commit to `main`; later tasks go on branch `m1-skeleton`):

```bash
git add LICENSE README.md .gitignore .gitattributes docs/superpowers
git commit -m "chore: bootstrap droidtells repository with design spec and M1 plan"
git switch -c m1-skeleton
```

### Task 2: Report schema and loader

**Files:**
- Create: `pyproject.toml` (one project `droidtells`, `package-dir` maps `droidtells_score` → `scorer/src/droidtells_score`, `droidtells_lab` → `lab/src/droidtells_lab`; deps `pyyaml`, `jsonschema`, `cryptography`; extra `dev = ["pytest"]`; package data includes `schema/*.json`; `[tool.pytest.ini_options] testpaths = ["scorer/tests", "lab/tests"]`; console script `droidtells-score = droidtells_score.cli:main`)
- Create: `scorer/src/droidtells_score/__init__.py`, `scorer/src/droidtells_score/schema/report-v1.schema.json`, `scorer/src/droidtells_score/report.py`
- Create: `scorer/tests/fixtures/stock-avd36-universal.json`, `scorer/tests/fixtures/stock-avd36-armonly.json`, `scorer/tests/fixtures/real-pixel-synthetic.json`, `scorer/tests/fixtures/spoofed-brand.json`
- Test: `scorer/tests/test_report.py`

**Interfaces:**
- Produces:
  - Report JSON v1: `{"schema_version": 1, "app": {"package": str, "version_name": str, "version_code": int, "flavor": "universal"|"armOnly", "build_type": str}, "collected_at": str (ISO-8601 UTC), "collection_ms": int, "signals": {key: Signal}, "redactions"?: [str]}`. Signal: `status` required; `value` required iff `present`; `error` (str) required iff `error`; `source` required. `additionalProperties: false` at top level and in Signal.
  - Signal keys used in M1 (exact): `build.fingerprint`, `build.brand`, `build.product`, `build.device`, `build.model`, `build.manufacturer`, `build.board`, `build.id`, `build.incremental`, `build.release`, `build.sdk_int` (int), `build.type`, `build.tags`, `build.supported_abis` (list[str]); `native.compiled_abi`, `native.uname.sysname`, `native.uname.release`, `native.uname.machine`, `native.hwcap` (hex str), `native.maps.translators` (list[str]), `native.device_api_level` (int); `prop.ro.product.first_api_level`, `prop.ro.product.cpu.abilist`, `prop.ro.dalvik.vm.isa.arm`, `prop.ro.dalvik.vm.isa.arm64`, `prop.ro.enable.native.bridge.exec`, `prop.ro.dalvik.vm.native.bridge`, `prop.ro.build.fingerprint`, `prop.ro.system.build.fingerprint`, `prop.ro.vendor.build.fingerprint`, `prop.ro.odm.build.fingerprint`, `prop.ro.product.build.fingerprint`.
  - `class ReportError(ValueError)`
  - `@dataclass(frozen=True) class Signal: status: str; value: Any; source: str; error: str | None`
  - `class Report: raw: dict; flavor: str; signals: dict[str, Signal]; def signal(key) -> Signal | None; def present(key) -> bool; def value(key, default=None) -> Any`
  - `def load_report(path: Path) -> Report` and `def parse_report(data: dict) -> Report` (validate with the schema, raise `ReportError` whose message names the JSON path of the first error)

Fixture contents: `stock-avd36-universal` uses the real API 36.0 AVD shape: `build.fingerprint = "google/sdk_gphone64_x86_64/emu64xa:16/BP22.250325.006/13344233:user/release-keys"` with matching `build.*` fields, `build.supported_abis = ["x86_64","arm64-v8a"]`, `prop.ro.product.cpu.abilist = "x86_64,arm64-v8a"`, `prop.ro.dalvik.vm.isa.arm64 = "x86_64"`, `prop.ro.dalvik.vm.native.bridge = "libndk_translation.so"`, `prop.ro.enable.native.bridge.exec = "1"`, `native.compiled_abi = "x86_64"`, `native.uname.machine = "x86_64"`, `native.maps.translators = []`, `prop.ro.product.first_api_level = "36"`, `build.sdk_int = 36`. `stock-avd36-armonly` = same but `app.flavor = "armOnly"`, `native.compiled_abi = "arm64-v8a"`, `native.maps.translators = ["libndk_translation.so"]`, `native.uname.machine = "x86_64"`. `real-pixel-synthetic` = a coherent Pixel 9 (`google/tokay/tokay:16/...:user/release-keys`), ABIs `["arm64-v8a"]`, bridge props absent, `native.compiled_abi = native.uname.machine`-consistent (`arm64-v8a` / `aarch64`). `spoofed-brand` = stock universal with `build.brand = "samsung"` (fingerprint unchanged). (When Task 7 produces real reports, the stock fixtures are replaced by the real ones and the expected scores re-checked.)

- [ ] **Step 1: Write the failing tests**

```python
def test_loads_valid_fixture():
    r = load_report(FIX / "stock-avd36-universal.json")
    assert r.flavor == "universal"
    assert r.value("build.supported_abis") == ["x86_64", "arm64-v8a"]
    assert r.present("prop.ro.dalvik.vm.native.bridge")

def test_absent_signal_has_no_value():
    data = fixture("stock-avd36-universal"); data["signals"]["prop.ro.odm.build.fingerprint"] = {"status": "absent", "source": "native"}
    assert not parse_report(data).present("prop.ro.odm.build.fingerprint")

def test_present_signal_without_value_is_rejected():
    data = fixture("stock-avd36-universal"); data["signals"]["build.brand"] = {"status": "present", "source": "java"}
    with pytest.raises(ReportError, match="signals.build.brand"): parse_report(data)

def test_unknown_schema_version_is_rejected():
    data = fixture("stock-avd36-universal"); data["schema_version"] = 2
    with pytest.raises(ReportError, match="schema_version"): parse_report(data)

def test_missing_signal_key_is_none():
    assert load_report(FIX / "real-pixel-synthetic.json").signal("build.nonexistent") is None
```

- [ ] **Step 2:** `python -m venv .venv && .venv/Scripts/python -m pip install -e .[dev]`, then `.venv/Scripts/python -m pytest scorer/tests/test_report.py -v` → FAIL (import errors).
- [ ] **Step 3:** Write the schema and `report.py` (use `jsonschema.Draft202012Validator`, `best_match` for the message; build the path with `".".join(map(str, err.absolute_path))`).
- [ ] **Step 4:** Run the tests → PASS.
- [ ] **Step 5:** Commit `feat(scorer): add v1 report schema and loader`.

### Task 3: Scoring engine with build_coherence and abi_translation rules

**Files:**
- Create: `scorer/src/droidtells_score/weights/v1.yaml` (package data, so the installed CLI finds it), `scorer/src/droidtells_score/weights.py`, `scorer/src/droidtells_score/engine.py`, `scorer/src/droidtells_score/rules/__init__.py`, `scorer/src/droidtells_score/rules/build_coherence.py`, `scorer/src/droidtells_score/rules/abi_translation.py`, `scorer/src/droidtells_score/fingerprint.py`
- Test: `scorer/tests/test_fingerprint.py`, `scorer/tests/test_engine.py`, `scorer/tests/test_rules.py`

**Interfaces:**
- Consumes: `Report`, `parse_report`, `load_report` (Task 2).
- Produces:
  - `def parse_fingerprint(fp: str) -> dict[str, str] | None` with keys `brand, product, device, release, id, incremental, type, tags` using exactly `^([^/]+)/([^/]+)/([^:]+):([^/]+)/([^/]+)/([^:]+):([^/]+)/(.+)$`.
  - `@dataclass(frozen=True) class Finding: family: str; code: str; weight: float; consistency: bool; evidence: dict`
  - `@dataclass(frozen=True) class Weights: version: str; thresholds: dict[str, float]; families: dict[str, float]  # cap per family; findings: dict[str, FindingSpec]; absent: dict[str, AbsentSpec]` with `def load_weights(name: str = "v1") -> Weights`.
  - Rule signature: `def evaluate(report: Report) -> list[tuple[str, dict]]` returning `(code, evidence)`; the engine looks up family/weight/consistency from `Weights.findings[code]`. `rules.ALL = [build_coherence.evaluate, abi_translation.evaluate]`.
  - `@dataclass class ScoreResult: weights_version: str; score: float; verdict: str; corroborated: bool; families: dict[str, float]; findings: list[Finding]; absent: list[str]; def to_dict() -> dict`
  - `def score_report(report: Report, weights: Weights | None = None) -> ScoreResult`

`v1.yaml` (exact values):

```yaml
version: v1
thresholds: {likely_virtual: 4.0, review: 2.0}
families: {build_coherence: 4.0, abi_translation: 4.0}   # caps
findings:
  fingerprint_unparseable:        {family: build_coherence, weight: 1.5, consistency: true}
  fingerprint_incoherent:         {family: build_coherence, weight: 2.5, consistency: true}
  first_api_after_sdk:            {family: build_coherence, weight: 3.0, consistency: true}
  partition_fingerprint_mismatch: {family: build_coherence, weight: 1.5, consistency: true}
  mixed_arm_x86_abis:             {family: abi_translation, weight: 2.0, consistency: false}
  native_bridge_props:            {family: abi_translation, weight: 2.0, consistency: false}
  translator_mapped:              {family: abi_translation, weight: 3.0, consistency: false}
  isa_kernel_mismatch:            {family: abi_translation, weight: 3.0, consistency: true}
absent:
  build.fingerprint:              {family: build_coherence, weight: 1.0}
  build.supported_abis:           {family: abi_translation, weight: 1.0}
  native.compiled_abi:            {family: abi_translation, weight: 0.5}
  native.uname.machine:           {family: abi_translation, weight: 0.5}
```

Rule semantics:
- `fingerprint_unparseable`: `build.fingerprint` present but `parse_fingerprint` is None.
- `fingerprint_incoherent`: parsed field differs from the matching `build.*` (`brand, product, device, release, id, incremental, type, tags`; `release` ↔ `build.release`); compare only fields whose `build.*` is present; evidence lists `{field: {fingerprint, build}}`.
- `first_api_after_sdk`: `int(prop.ro.product.first_api_level) > build.sdk_int` (non-integer value → no finding).
- `partition_fingerprint_mismatch`: for each present `prop.ro.{system,vendor,odm,product}.build.fingerprint`, its parsed `brand` or `device` differs from `build.fingerprint`'s; one finding listing all mismatching partitions.
- `mixed_arm_x86_abis`: union of `build.supported_abis` and comma-split `prop.ro.product.cpu.abilist` contains an `arm*` entry and an `x86*` entry.
- `native_bridge_props`: any of `prop.ro.dalvik.vm.isa.arm`, `prop.ro.dalvik.vm.isa.arm64`, `prop.ro.enable.native.bridge.exec`, `prop.ro.dalvik.vm.native.bridge` present with value not in `{"0", "false"}`.
- `translator_mapped`: `native.maps.translators` non-empty.
- `isa_kernel_mismatch`: `native.compiled_abi` family (`arm64-v8a`/`armeabi-v7a` → arm, `x86_64`/`x86` → x86) differs from `native.uname.machine` family (`aarch64`/`armv8l`/`armv7l` → arm, `x86_64`/`i686` → x86). Unknown strings → no finding.

Engine algorithm (exact): absent findings: for each key in `weights.absent` whose signal is missing or not `present`, add `Finding(family, "absent:" + key, weight, False, {"status": ...})` and list the key in `absent`. Family score = `min(cap, sum of weights)`. `score = round(sum(families.values()), 2)`. `corroborated = (number of families with score > 0) >= 2 or (any finding.consistency and number of non-absent findings >= 2)`. Verdict: `likely_virtual` if `score >= thresholds.likely_virtual and corroborated`; else `review` if `score >= thresholds.review`; else `likely_real`.

- [ ] **Step 1: Write the failing tests**

```python
# test_fingerprint.py
def test_parse_full():
    assert parse_fingerprint("google/tokay/tokay:16/BP2A.250605.031/13578943:user/release-keys")["tags"] == "release-keys"
def test_parse_rejects_missing_tags():
    assert parse_fingerprint("google/tokay/tokay:16/BP2A/1357:user") is None
def test_parse_tags_with_comma():
    assert parse_fingerprint("a/b/c:16/X/1:userdebug/dev-keys,test-keys")["tags"] == "dev-keys,test-keys"

# test_engine.py
def test_stock_universal_is_review_single_family():
    r = score_report(load_report(FIX / "stock-avd36-universal.json"))
    assert r.families == {"abi_translation": 4.0}
    assert {f.code for f in r.findings} == {"mixed_arm_x86_abis", "native_bridge_props"}
    assert r.corroborated is False and r.verdict == "review"

def test_stock_armonly_is_likely_virtual():
    r = score_report(load_report(FIX / "stock-avd36-armonly.json"))
    assert {"translator_mapped", "isa_kernel_mismatch"} <= {f.code for f in r.findings}
    assert r.families["abi_translation"] == 4.0  # capped
    assert r.verdict == "likely_virtual"

def test_real_pixel_is_likely_real():
    r = score_report(load_report(FIX / "real-pixel-synthetic.json"))
    assert r.score == 0 and r.verdict == "likely_real"

def test_spoofed_brand_two_families():
    r = score_report(load_report(FIX / "spoofed-brand.json"))
    assert r.families["build_coherence"] == 2.5 and r.score == 6.5 and r.verdict == "likely_virtual"

def test_dropping_fingerprint_costs_absent_weight():
    data = fixture("real-pixel-synthetic"); data["signals"]["build.fingerprint"] = {"status": "absent", "source": "java"}
    r = score_report(parse_report(data))
    assert "build.fingerprint" in r.absent and r.families["build_coherence"] == 1.0

def test_error_counts_as_absent():
    data = fixture("real-pixel-synthetic"); data["signals"]["native.compiled_abi"] = {"status": "error", "source": "native", "error": "UnsatisfiedLinkError"}
    assert "native.compiled_abi" in score_report(parse_report(data)).absent

# test_rules.py
def test_empty_bridge_value_zero_is_not_a_finding():
    data = fixture("real-pixel-synthetic"); data["signals"]["prop.ro.dalvik.vm.native.bridge"] = {"status": "present", "value": "0", "source": "native"}
    assert "native_bridge_props" not in codes(data)

def test_first_api_after_sdk():
    data = fixture("real-pixel-synthetic"); data["signals"]["prop.ro.product.first_api_level"]["value"] = "37"
    assert "first_api_after_sdk" in codes(data)

def test_partition_fingerprint_device_mismatch():
    data = fixture("real-pixel-synthetic"); data["signals"]["prop.ro.vendor.build.fingerprint"] = {"status": "present", "value": "google/sdk_gphone64_x86_64/emu64xa:16/X/1:user/release-keys", "source": "native"}
    assert "partition_fingerprint_mismatch" in codes(data)
```

- [ ] **Step 2:** Run `pytest scorer/tests -v` → the new tests FAIL.
- [ ] **Step 3:** Implement `fingerprint.py`, `weights.py`, the two rule modules and `engine.py`.
- [ ] **Step 4:** Run `pytest scorer/tests -v` → PASS.
- [ ] **Step 5:** Commit `feat(scorer): add scoring engine with build_coherence and abi_translation`.

### Task 4: ADT reference scorer and CLI

**Files:**
- Create: `third_party/adt/LICENSE` (copy of upstream), `third_party/adt/README.md` (source repo, commit `32fa5a4e176b15e644285e999efd799cad66ad06`, list of files, "unmodified"), and the unmodified upstream files at their original relative paths: `third_party/adt/app/__init__.py`, `app/core/__init__.py`, `app/core/config.py`, `app/protocol/__init__.py`, `attestation.py`, `codec.py`, `device_identity.py`, `errors.py`, `features.py`, `fields.py`, `keys.py`, `risk.py` (all under `backend/` upstream)
- Create: `scorer/src/droidtells_score/adt_adapter.py`, `scorer/src/droidtells_score/cli.py`
- Test: `scorer/tests/test_adt_adapter.py`, `scorer/tests/test_cli.py`

**Interfaces:**
- Consumes: `Report`, `score_report`, `ScoreResult.to_dict()`.
- Produces:
  - `ADT_COMMIT = "32fa5a4e176b15e644285e999efd799cad66ad06"`
  - `NOT_EVALUABLE_OFFLINE = {"attestation", "app_integrity", "history_velocity", "device_graph", "network_request", "cloud_phone_pattern"}`
  - `def to_adt_records(report: Report) -> list` (ADT `Record` objects, `key=b""`, `type=0`, `flags=0`, `payload=b""`)
  - `def score_with_adt(report: Report) -> dict` returning `{"commit", "raw": {"score", "decision", "family_scores", "reason_codes", "missing_signals"}, "offline": {"score", "decision", "family_scores", "excluded_families"}}`. `offline` drops `NOT_EVALUABLE_OFFLINE` families and recomputes the decision with ADT's own thresholds (≥ 7 `high_risk`, ≥ 3 `review`, else `low_risk`).
  - CLI `droidtells-score REPORT [--adt] [--json]` and `droidtells-score validate REPORT...`; exit 0 on success, 2 on `ReportError` (message to stderr, no traceback).

Adapter details: put `third_party/adt` on `sys.path` (resolved relative to the repo root via `Path(__file__).parents[3]`) inside the adapter only, then `from app.protocol.risk import evaluate_risk` etc. Mapping (ours → ADT name): `build.fingerprint→BUILD_FINGERPRINT`, `build.brand→BUILD_BRAND`, `build.product→BUILD_PRODUCT`, `build.device→BUILD_DEVICE`, `build.model→BUILD_MODEL`, `build.manufacturer→BUILD_MANUFACTURER`, `build.board→BUILD_BOARD`, `build.id→BUILD_ID`, `build.incremental→BUILD_INCREMENTAL`, `build.release→BUILD_RELEASE`, `build.sdk_int→BUILD_SDK`, `build.type→BUILD_TYPE`, `build.tags→BUILD_TAGS`, `build.supported_abis→BUILD_SUPPORTED_ABIS` (a Record whose value is a list of `ARRAY_ITEM_<i>` Records), `prop.ro.product.first_api_level→PROP_FIRST_API_LEVEL`, `prop.ro.product.cpu.abilist→PROP_CPU_ABILIST`, `prop.ro.dalvik.vm.isa.arm→PROP_ISA_ARM`, `prop.ro.dalvik.vm.isa.arm64→PROP_ISA_ARM64`, `prop.ro.enable.native.bridge.exec→PROP_NATIVE_BRIDGE_EXEC`, `prop.ro.dalvik.vm.native.bridge→PROP_NATIVE_BRIDGE`, `native.uname.sysname/release/machine→UNAME_SYSNAME/RELEASE/MACHINE`, `native.device_api_level→PROCESS_API_LEVEL`. Only `present` signals are mapped. Call `evaluate_risk(records, DeviceIdentity(device_instance_id=None, status="absent"), extract_feature_snapshot(records), AttestationDetails(status="absent"))`.

- [ ] **Step 1: Write the failing tests**

```python
def test_adt_flags_stock_avd_abi():
    out = score_with_adt(load_report(FIX / "stock-avd36-universal.json"))
    assert {"mixed_arm_x86_abis", "native_bridge_properties_present"} <= set(out["raw"]["reason_codes"])
    assert out["offline"]["score"] == 4.0 and out["offline"]["decision"] == "review"
    assert "attestation" in out["offline"]["excluded_families"]

def test_adt_real_pixel_low_risk_offline():
    assert score_with_adt(load_report(FIX / "real-pixel-synthetic.json"))["offline"]["decision"] == "low_risk"

def test_adt_sees_fingerprint_incoherence():
    assert "fingerprint_incoherent" in score_with_adt(load_report(FIX / "spoofed-brand.json"))["raw"]["reason_codes"]

def test_cli_invalid_report_exit_2(tmp_path, capsys):
    p = tmp_path / "bad.json"; p.write_text('{"schema_version": 2}')
    assert main([str(p)]) == 2 and "Traceback" not in capsys.readouterr().err

def test_cli_json_has_adt(capsys):
    assert main([str(FIX / "stock-avd36-universal.json"), "--adt", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["adt"]["commit"] == ADT_COMMIT
```

- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Fetch the upstream files at the pinned commit (`gh api repos/reveny/Android-Device-Trust/contents/backend/<path>?ref=<commit>`), write them byte-for-byte, then implement adapter and CLI.
- [ ] **Step 4:** Run `pytest scorer/tests -v` → PASS.
- [ ] **Step 5:** Commit `feat(scorer): add ADT reference scorer adapter and CLI`.

### Task 5: Android project skeleton, report model, Java collector

**Files:**
- Create: `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `gradle/libs.versions.toml`, Gradle wrapper 9.9.3 (`gradle wrapper --gradle-version 9.9.3`, or copy from a generated project), `app/build.gradle.kts`, `app/src/main/AndroidManifest.xml`
- Create: `app/src/main/kotlin/io/leemikepop/droidtells/report/Signal.kt`, `report/Report.kt`, `collect/JavaCollector.kt`
- Test: `app/src/test/kotlin/io/leemikepop/droidtells/report/SignalTest.kt`, `report/ReportJsonTest.kt`

**Interfaces:**
- Produces:
  - `@Serializable data class Signal(val status: String, val value: JsonElement? = null, val source: String, val error: String? = null)` with companions `present(value: JsonElement, source: String)`, `absent(source: String)`, `error(message: String, source: String)`, `ofProperty(raw: String?, source: String): Signal` (null or `""` → absent).
  - `data class AppInfo(val packageName: String, val versionName: String, val versionCode: Long, val flavor: String, val buildType: String)` serialized as `package`, `version_name`, `version_code`, `flavor`, `build_type`.
  - `data class Report(val app: AppInfo, val collectedAt: String, val collectionMs: Long, val signals: Map<String, Signal>)` with `fun toJson(): String` producing schema v1 (`schema_version: 1`; `value` omitted unless present; `error` omitted unless error; signals sorted by key).
  - `object JavaCollector { fun collect(): Map<String, Signal> }` producing every `build.*` key from Task 2 (`build.sdk_int` as number, `build.supported_abis` as array) with source `java`.

Build config: plugins `com.android.application` 9.5.3, `org.jetbrains.kotlin.plugin.compose` 2.4.21, `org.jetbrains.kotlin.plugin.serialization` 2.4.21 (AGP 9 provides Kotlin itself; do not apply `kotlin-android`). `namespace`/`applicationId` per Global Constraints; `compileSdk = 37`, `minSdk = 29`, `targetSdk = 37`; `ndkVersion = "30.0.16138531"`; `buildFeatures { compose = true; buildConfig = true }`; `flavorDimensions += "abi"` with `universal` and `armOnly` (suffix `.armonly`), abiFilters per Global Constraints; `externalNativeBuild.cmake { path = file("src/main/cpp/CMakeLists.txt"); version = "4.1.2" }` (the CMake file arrives in Task 6; add a placeholder that builds an empty `droidtells` library so this task builds).

- [ ] **Step 1: Write the failing tests**

```kotlin
@Test fun emptyPropertyIsAbsent() { assertEquals("absent", Signal.ofProperty("", "native").status) }
@Test fun nullPropertyIsAbsent() { assertEquals("absent", Signal.ofProperty(null, "native").status) }
@Test fun zeroIsPresent() { assertEquals(JsonPrimitive("0"), Signal.ofProperty("0", "native").value) }

@Test fun jsonShapeMatchesSchemaV1() {
    val json = Json.parseToJsonElement(sampleReport().toJson()).jsonObject
    assertEquals(1, json["schema_version"]!!.jsonPrimitive.int)
    assertEquals("armOnly", json["app"]!!.jsonObject["flavor"]!!.jsonPrimitive.content)
    val absent = json["signals"]!!.jsonObject["prop.ro.odm.build.fingerprint"]!!.jsonObject
    assertFalse("value" in absent); assertFalse("error" in absent)
}
```

- [ ] **Step 2:** `./gradlew :app:testUniversalDebugUnitTest` → FAIL (classes missing). (Run Gradle with the Android Studio JBR or any JDK ≥ 17.)
- [ ] **Step 3:** Implement the model and `JavaCollector`.
- [ ] **Step 4:** `./gradlew :app:testUniversalDebugUnitTest :app:assembleUniversalDebug :app:assembleArmOnlyDebug` → tests PASS, both APKs build. Check with `apkanalyzer files list` that the armOnly APK contains only `lib/arm64-v8a/`.
- [ ] **Step 5:** Commit `feat(app): add Android skeleton, report model and Java collector`.

### Task 6: Native collector, headless run, UI

**Files:**
- Create: `app/src/main/cpp/CMakeLists.txt`, `app/src/main/cpp/jni_entry.cpp`, `app/src/main/cpp/probes/props.{h,cpp}`, `app/src/main/cpp/probes/abi.{h,cpp}`
- Create: `app/src/main/kotlin/io/leemikepop/droidtells/collect/NativeCollector.kt`, `collect/Collector.kt`, `MainActivity.kt`
- Test: `app/src/test/kotlin/io/leemikepop/droidtells/collect/NativeCollectorTest.kt`

**Interfaces:**
- Consumes: `Signal`, `Report`, `AppInfo`, `JavaCollector` (Task 5).
- Produces:
  - JNI: `external fun collectRaw(): Array<String>` in `NativeCollector`, returning flat triples `[key, status, value, key, status, value, ...]` (status `present|absent|error`; for `error` the third item is the message). List-valued keys (`native.maps.translators`) are comma-joined; `native.device_api_level` is decimal.
  - `object NativeCollector { val KEYS: List<String>; val LIST_KEYS = setOf("native.maps.translators"); val INT_KEYS = setOf("native.device_api_level"); fun collect(loader: () -> Array<String> = ::loadAndCollect): Map<String, Signal> }`. If `loader` throws (`UnsatisfiedLinkError` or anything else), every key in `KEYS` becomes `Signal.error(<exception class>: <message>, "native")`.
  - `object Collector { fun run(context: Context): Report }` merges Java + native signals and times the collection.
  - Headless contract: `adb shell am start -W -n <appId>/io.leemikepop.droidtells.MainActivity --ez headless true` collects, writes `filesDir/reports/latest.json` atomically (write `latest.json.tmp`, then rename), logs `DROIDTELLS_REPORT_DONE <absolute path>` with tag `droidtells`, and calls `finish()`. The lab reads it with `adb exec-out run-as <appId> cat files/reports/latest.json`.

Native probes: `props` reads each `prop.*` key from Task 2 with `__system_property_get` (empty → absent). `abi`: `native.compiled_abi` from `__aarch64__`/`__arm__`/`__x86_64__`/`__i386__` → `arm64-v8a`/`armeabi-v7a`/`x86_64`/`x86`; `uname()` → three keys; `getauxval(AT_HWCAP)` → `0x%lx`; `native.maps.translators` = basenames among `libndk_translation.so`, `libhoudini.so`, `libnb.so` found in `/proc/self/maps` (deduplicated; empty list is `present` with `""`, which Kotlin turns into `[]`); `native.device_api_level` from `android_get_device_api_level()`. CMake: C++17, `-Wall -Wextra`, link `log`, `target_link_options(droidtells PRIVATE "-Wl,-z,max-page-size=16384")`.

UI: one screen with a "Scan" button and the signals grouped by key prefix (`build.`, `prop.`, `native.`), each with status and value. No verdicts.

- [ ] **Step 1: Write the failing tests**

```kotlin
@Test fun loaderFailureMarksAllNativeKeysError() {
    val s = NativeCollector.collect { throw UnsatisfiedLinkError("dlopen failed") }
    assertEquals(NativeCollector.KEYS.toSet(), s.keys)
    assertTrue(s.values.all { it.status == "error" && it.error!!.contains("UnsatisfiedLinkError") })
}
@Test fun triplesAreDecoded() {
    val s = NativeCollector.collect { arrayOf("native.maps.translators", "present", "libndk_translation.so",
        "native.device_api_level", "present", "36", "prop.ro.odm.build.fingerprint", "absent", "") }
    assertEquals(JsonArray(listOf(JsonPrimitive("libndk_translation.so"))), s["native.maps.translators"]!!.value)
    assertEquals(JsonPrimitive(36), s["native.device_api_level"]!!.value)
    assertEquals("absent", s["prop.ro.odm.build.fingerprint"]!!.status)
}
@Test fun emptyTranslatorListIsEmptyArray() {
    val s = NativeCollector.collect { arrayOf("native.maps.translators", "present", "") }
    assertEquals(JsonArray(emptyList()), s["native.maps.translators"]!!.value)
}
```

- [ ] **Step 2:** `./gradlew :app:testUniversalDebugUnitTest` → FAIL.
- [ ] **Step 3:** Implement the native probes, JNI entry, `NativeCollector`, `Collector`, `MainActivity`.
- [ ] **Step 4:** Unit tests PASS; both flavors assemble.
- [ ] **Step 5:** Smoke test on a throwaway AVD (create it as in Task 8, or by hand with `avdmanager` from `system-images;android-36;google_apis_playstore;x86_64`, port 5600, `-wipe-data`, delete afterwards). Install each flavor, run headless, pull the report, run `droidtells-score validate` on both, and save them over `scorer/tests/fixtures/stock-avd36-{universal,armonly}.json`. Record what `native.uname.machine` and `native.hwcap` report under `armOnly` (ndk_translation may report `aarch64`). Re-run `pytest scorer/tests`; if `test_stock_armonly_is_likely_virtual` now fails because `isa_kernel_mismatch` no longer fires, keep the real fixture, change that test's expectation to what the real data supports, and note the observation in `docs/notes/ndk-translation-observations.md`.
- [ ] **Step 6:** Commit `feat(app): add native ABI/property probes and headless report export` (include the updated fixtures and note).

### Task 7: Lab package — SDK paths, AVD lifecycle, manifest

**Files:**
- Create: `lab/src/droidtells_lab/__init__.py`, `lab/src/droidtells_lab/proc.py`, `lab/src/droidtells_lab/sdk.py`, `lab/src/droidtells_lab/avd.py`, `lab/src/droidtells_lab/device.py`, `lab/src/droidtells_lab/manifest.py`
- Create: `lab/methods/baseline-stock/method.yaml`
- Test: `lab/tests/test_avd.py`, `lab/tests/test_manifest.py`

**Interfaces:**
- Produces:
  - `class Runner(Protocol): def __call__(self, args: list[str], *, timeout: float | None = None, check: bool = True) -> subprocess.CompletedProcess` and `def real_runner(...)` (text mode, captured output).
  - `@dataclass class Sdk: root: Path; adb: Path; emulator: Path; avdmanager: Path; @classmethod def locate(cls) -> Sdk` (`ANDROID_HOME`, then `ANDROID_SDK_ROOT`, then `%LOCALAPPDATA%/Android/Sdk`; `.exe`/`.bat` suffix on Windows).
  - `class PortBusyError(RuntimeError)`, `class BootTimeoutError(RuntimeError)`
  - `class ThrowawayAvd` context manager: `__init__(sdk, runner, image_package: str, name: str, port: int = 5600, boot_timeout: float = 300, popen=subprocess.Popen)`. `__enter__`: if `adb devices` lists `emulator-<port>` → `PortBusyError` (create nothing); `echo no | avdmanager create avd -n <name> -k <image_package>`; start `emulator -avd <name> -port <port> -no-window -no-audio -no-boot-anim -no-snapshot -wipe-data`; wait for `sys.boot_completed == 1` or raise `BootTimeoutError`. `__exit__` (always, including on exceptions): `adb -s emulator-<port> emu kill`, wait for the process (terminate after 30 s), `avdmanager delete avd -n <name>`. Names must start with `droidtells-`; refuse others (protects `API<level>-GAPPS`).
  - `class Device: serial: str; def install(apk: Path); def run_headless(app_id: str, timeout: float = 120) -> dict` (start, poll `run-as ... cat files/reports/latest.json` until valid JSON or timeout) `; def getprop(name) -> str; def shell(*args) -> str`
  - `def build_manifest(*, run_id, method: dict, flavor, target: dict, app_commit: str, app_dirty: bool, weights_version: str, emulator_version: str | None) -> dict` where `target` is `{"kind": "avd", "image_package", "image_revision", "build_id", "kernel_release"}` or `{"kind": "device", "model", "manufacturer", "build_id", "kernel_release"}` (no serial).
  - `method.yaml` for `baseline-stock`: `{id: baseline-stock, name: "Stock AVD, no root", upstream: null, version: null, license: null, category: control, prerequisites: [], mechanism: none, targets: [], expected_traces: [], apply: [], revert: [], risks: []}`.

- [ ] **Step 1: Write the failing tests** (a `FakeRunner` records calls and returns scripted output; a fake `popen`)

```python
def test_refuses_busy_port():
    runner = FakeRunner({"devices": "List of devices attached\nemulator-5600\tdevice\n"})
    with pytest.raises(PortBusyError):
        with ThrowawayAvd(sdk, runner, PKG, "droidtells-t1"): pass
    assert not runner.called_with("create")

def test_cleans_up_on_boot_timeout():
    runner = FakeRunner({"devices": "List of devices attached\n", "getprop sys.boot_completed": ""})
    with pytest.raises(BootTimeoutError):
        with ThrowawayAvd(sdk, runner, PKG, "droidtells-t2", boot_timeout=0.01, popen=FakePopen): pass
    assert runner.called_with("emu", "kill") and runner.called_with("delete", "avd", "-n", "droidtells-t2")

def test_cleans_up_on_exception_inside_block(): ...  # raise RuntimeError inside the with; same assertions

def test_refuses_non_droidtells_name():
    with pytest.raises(ValueError): ThrowawayAvd(sdk, FakeRunner({}), PKG, "API36.0-GAPPS")

def test_device_manifest_has_no_serial():
    m = build_manifest(run_id="r", method={"id": "baseline-real"}, flavor="universal",
        target={"kind": "device", "model": "Pixel 9", "manufacturer": "Google", "build_id": "X", "kernel_release": "6.1"},
        app_commit="abc", app_dirty=False, weights_version="v1", emulator_version=None)
    assert "serial" not in json.dumps(m)
```

- [ ] **Step 2:** `pytest lab/tests -v` → FAIL.
- [ ] **Step 3:** Implement `proc.py`, `sdk.py`, `avd.py`, `device.py`, `manifest.py`, and the method file.
- [ ] **Step 4:** `pytest lab/tests -v` → PASS.
- [ ] **Step 5:** Commit `feat(lab): add throwaway AVD lifecycle, device helpers and run manifest`.

### Task 8: `lab/run.py` for baseline-stock

**Files:**
- Create: `lab/run.py` (thin entry: `from droidtells_lab.cli import main`), `lab/src/droidtells_lab/cli.py`, `lab/src/droidtells_lab/results.py`
- Test: `lab/tests/test_results.py`, `lab/tests/test_cli.py`

**Interfaces:**
- Consumes: Task 7 (`Sdk`, `ThrowawayAvd`, `Device`, `build_manifest`), Task 3/4 (`parse_report`, `score_report`, `score_with_adt`).
- Produces:
  - `IMAGES = {"36.0": "system-images;android-36;google_apis_playstore;x86_64", "33": "system-images;android-33;google_apis_playstore;x86_64"}`
  - `def make_run_id(now: datetime, method: str, flavor: str, target: str) -> str` → `"%Y%m%dT%H%M%SZ-<method>-<flavor>-<target>"` with the target sanitised to `[a-z0-9.-]` (e.g. `api36.0`, `pixel-9`).
  - `def write_results(root: Path, run_id: str, report: dict, score: dict, manifest: dict) -> Path` writes `report.json`, `score.json` (`{"droidtells": ScoreResult.to_dict(), "adt": score_with_adt(...)}`), `manifest.json` (2-space indent, sorted keys, trailing newline); refuses to overwrite an existing run directory.
  - CLI: `python lab/run.py --image 36.0 --method baseline-stock [--flavor universal|armOnly|both] [--apk-dir app/build/outputs/apk]`. `both` runs the two flavors in one boot. Unknown method ids or a method needing root fail with a clear message (root methods arrive in milestone 3).

- [ ] **Step 1: Write the failing tests**

```python
def test_run_id_format():
    assert make_run_id(datetime(2026,12,1,8,0,0,tzinfo=UTC), "baseline-stock", "armOnly", "API 36.0") == "20261201T080000Z-baseline-stock-armOnly-api36.0"

def test_write_results_refuses_overwrite(tmp_path):
    write_results(tmp_path, "r1", REPORT, SCORE, MANIFEST)
    with pytest.raises(FileExistsError): write_results(tmp_path, "r1", REPORT, SCORE, MANIFEST)

def test_cli_rejects_unknown_method(capsys):
    assert main(["--image", "36.0", "--method", "nope"]) == 2
```

- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement `results.py` and `cli.py`.
- [ ] **Step 4:** Unit tests PASS.
- [ ] **Step 5: End-to-end run.** Before starting, check that no `emulator`/`qemu-system-x86_64` from an earlier run is alive and port 5600 is free. Build both debug APKs, then `python lab/run.py --image 36.0 --method baseline-stock --flavor both`. Expected: two `results/<run-id>/` directories; `droidtells-score validate` passes on both reports; universal verdict `review`, armOnly verdict as established in Task 6; afterwards `avdmanager list avd` shows no `droidtells-*` AVD and no emulator process remains.
- [ ] **Step 6:** Commit `feat(lab): run baseline-stock end to end and record results` (include the two results directories).

### Task 9: Real-device collection with redaction, CI, README, publish

**Files:**
- Create: `lab/src/droidtells_lab/redact.py`, `lab/methods/baseline-real/method.yaml`, `.github/workflows/ci.yml`
- Modify: `lab/src/droidtells_lab/cli.py` (add `--device SERIAL`), `README.md`
- Test: `lab/tests/test_redact.py`

**Interfaces:**
- Consumes: Task 7/8.
- Produces:
  - `ID_KEY = re.compile(r"(serial|imei|meid|android_id|mac|bssid|iccid|imsi|phone|account|email)", re.I)`; value patterns: IMEI-like `\b\d{15}\b`, MAC `\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b` (case-insensitive), e-mail `[^@\s]+@[^@\s]+\.[a-z]{2,}`.
  - `def redact(report: dict) -> tuple[dict, list[str]]`: returns a copy where every signal whose key matches `ID_KEY` has `value = "<redacted>"` and every string (also inside lists) matching a value pattern is replaced by `<redacted>`; the touched keys are appended to `report["redactions"]` (sorted, unique).
  - `def check(report: dict) -> list[str]`: the keys that still contain an unredacted match.
  - `python -m droidtells_lab.redact --check DIR...` scans every `report.json` under the directories; exit 1 and list violations if any.
  - CLI `python lab/run.py --device <serial> --method baseline-real --flavor both`: no AVD; install, run headless, `redact()` **before** anything is written, manifest target `kind: device`.

- [ ] **Step 1: Write the failing tests**

```python
def test_redacts_identifier_keys():
    out, keys = redact(report_with({"prop.ro.serialno": "R5CT1234ABC"}))
    assert out["signals"]["prop.ro.serialno"]["value"] == "<redacted>" and keys == ["prop.ro.serialno"]

def test_redacts_imei_like_value_in_unexpected_key():
    out, keys = redact(report_with({"native.uname.version": "build 356938035643809 smp"}))
    assert "356938035643809" not in json.dumps(out) and "native.uname.version" in keys

def test_redacts_mac_and_email_in_lists():
    out, _ = redact(report_with({"native.maps.translators": ["aa:bb:cc:dd:ee:ff", "x@example.com"]}))
    assert out["signals"]["native.maps.translators"]["value"] == ["<redacted>", "<redacted>"]

def test_fingerprint_is_not_redacted():
    fp = "google/tokay/tokay:16/BP2A.250605.031/13578943:user/release-keys"
    out, keys = redact(report_with({"build.fingerprint": fp}))
    assert out["signals"]["build.fingerprint"]["value"] == fp and keys == []

def test_check_cli_exit_1_on_violation(tmp_path):
    (tmp_path / "r").mkdir(); (tmp_path / "r" / "report.json").write_text(json.dumps(report_with({"x.imei": "356938035643809"})))
    assert redact_main(["--check", str(tmp_path)]) == 1
```

- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement `redact.py` and the `--device` path. **Step 4:** `pytest` → PASS.
- [ ] **Step 5:** CI workflow `ci.yml` on `push`/`pull_request`: job `python` (setup-python 3.13, `pip install -e .[dev]`, `pytest`, `droidtells-score validate results/*/report.json`, `python -m droidtells_lab.redact --check results`); job `android` (temurin 21, `sdkmanager "ndk;30.0.16138531" "cmake;4.1.2" "platforms;android-37"`, `./gradlew testUniversalDebugUnitTest testArmOnlyDebugUnitTest assembleUniversalDebug assembleArmOnlyDebug`).
- [ ] **Step 6:** README (English): what droidtells is, status (milestone 1), how to build, how to run the scorer and the lab, the redaction policy, credits (reveny blog + ADT with commit, Duck Detector, papers from spec §7), license.
- [ ] **Step 7: Real-device run (maintainer).** Ask the maintainer for the phone model and to connect it with USB debugging. Run `python lab/run.py --device <serial> --method baseline-real --flavor both`. Expected: both reports `likely_real`, both flavors report the same `native.compiled_abi`/`native.uname.machine` family, `redact --check results` exits 0. Show the maintainer the two `report.json` files and get their OK before committing them. If either flavor is not `likely_real`, stop and report the findings instead of changing weights silently.
- [ ] **Step 8:** Commit `feat(lab): add real-device collection with redaction, CI and README`.
- [ ] **Step 9: Publish (maintainer OK required).** Ask whether to create the public GitHub repo `leemikepop/droidtells`. On yes: `gh repo create leemikepop/droidtells --public --source . --push` for `main`, push `m1-skeleton`, open a PR against `main` (body ends with the "Generated with Claude Code" line, no session URL). Merge locally later per the maintainer's convention (`git merge --no-ff`), never with `gh pr merge`.
