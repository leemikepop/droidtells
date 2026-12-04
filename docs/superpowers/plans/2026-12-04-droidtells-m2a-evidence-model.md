# Milestone 2a: evidence model, two axes and build coherence v2 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Score every report on two separate axes (`virtual`, `identity`) with TamperProbe-style family assessments, render them for people, and replace the partition rule with five rules that are silent on 96 genuine firmware builds.

**Architecture:** The host-side scorer (`droidtells_score`) gains a v2 reference policy (axes, strength bands) and an engine that groups evidence per family into SIGNAL / OBSERVATION records and issues, then assesses each family and each axis. Pure renderers turn the score dict into CLI text and Markdown. A `rescore` command regenerates committed `score.json` / `summary.md` and CI checks they are current. The collector only reads more properties; scoring stays off the device.

**Tech Stack:** Python 3.11+ (pytest, PyYAML, jsonschema), C++17 NDK probe, Gradle, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-01-droidtells-design.md`, sections 5.3 and **8** (8 wins on conflict). Rule definitions and data: `docs/notes/partition-rule-firmware-study.md`.

## Global Constraints

- Read `AGENTS.md` first. Work in your own worktree on branch `feat/m2a-evidence-model`; every task adds its line to the branch's `CHANGELOG.md` entry `### Milestone 2a: evidence model, two axes, build coherence v2` (Task 1 creates it).
- In a worktree run Python as `PYTHONPATH="lab/src;scorer/src" <repo>/.venv/Scripts/python.exe -m pytest -q` (the venv's editable install points at the main checkout).
- Commit identity `leemikepop <42738180+leemikepop@users.noreply.github.com>`; conventional messages ending with `Co-Authored-By:` only; no `Claude-Session:` trailer, no session URL.
- All docs English. No local machine paths, serials, IPs or personal details in committed files.
- Axes and families (spec 8.2): `virtual` = `abi_translation` (more families arrive in M2b/M2c); `identity` = `build_coherence`. Verdicts: `virtual` → `likely_virtual` / `review` / `likely_real`; `identity` → `likely_spoofed` / `review` / `consistent`.
- Outcomes `OBSERVED`, `NOT_OBSERVED`, `INCONCLUSIVE`, `FAILED`; strengths `NONE`, `WEAK`, `MODERATE`, `STRONG`; record kinds `SIGNAL`, `OBSERVATION`, `RESEARCH` (spec 8.3). Use these exact strings.
- Policy v2 values: caps `build_coherence` 4.0, `abi_translation` 4.0; both axes `likely` 4.0, `review` 2.0; strength bands `moderate` 2.0, `strong` 3.0 (`WEAK` is > 0); existing v1 finding/absent/malformed weights unchanged; new findings `partition_identity_mismatch` 1.5, `partition_build_mismatch` 2.0, `vendor_build_newer_than_system` 1.5, `partition_props_incoherent` 1.5, `release_sdk_mismatch` 2.5, all `consistency: true`. `partition_fingerprint_mismatch` is removed.
- The firmware fixture is a hard gate: no genuine build may produce any `build_coherence` SIGNAL. If an existing rule fires on a genuine row, stop and report it; do not edit the data or weaken the test.

## Review Focus

1. **Attacker-controlled values in Markdown**: a property value with `|`, backticks, newlines, `<script>` or `<details>` must not break the table or inject HTML into `summary.md` (GitHub renders it). Test in Task 5.
2. **Reports without the new properties** (every committed v1 report, older Android): the new rules stay silent and `build_coherence` is `NOT_OBSERVED`, not `INCONCLUSIVE`; only keys with an absent weight make a family inconclusive. Test in Task 3 and Task 4.
3. **Non-AOSP fingerprints**: codename releases (`Baklava`), Sony software-version ids (`73.0.A.2.53`), Motorola ids, upper/lower-case device names (`XQ-GE` vs `xq-ge`) produce no finding. Tests in Task 4.
4. **Rescore on a broken run directory** (missing `score.json`, invalid report, ADT error): one-line error naming the run, exit 2, other runs still processed, nothing half-written. Test in Task 7.
5. **Old-format inputs to the renderers**: a v1 `score.json` (no `axes`) passed to `render_markdown` fails with a one-line error instead of a traceback or an empty summary. Test in Task 5.

---

### Task 1: Firmware dataset and tooling in the repo

**Files:**
- Create: `data/firmware/genuine_devices.csv`, `data/firmware/genuine_devices.json` (copy from the study's scratch output; ask the coordinator for the path), `data/firmware/README.md`
- Create: `tools/firmware/` (the study scripts `dl.py`, `catalog.py`, `batch.py`, `remanifest.py`, `build_dataset.py`, `characterize.py`, `evaluate.py`, `idformat.py` and the `selection*.txt` lists), `tools/firmware/README.md`
- Create: `scorer/tests/firmware.py`, `scorer/tests/test_firmware_dataset.py`
- Modify: `CHANGELOG.md`

**Interfaces:**
- Produces: `scorer/tests/firmware.py::load_rows() -> list[dict]` (the JSON rows) and `row_to_report(row: dict) -> Report` (see Step 3).

- [ ] **Step 1: Read every script before committing it** (AGENTS.md: nothing is published unread). Replace hard-coded scratch paths with `argparse` options (`--work-dir`, `--repo`); keep downloads out of the repo (`tools/firmware/README.md` says the cache is rebuilt by `dl.py`, and why the firmware files themselves are not committed: OEM-proprietary).
- [ ] **Step 2: Write `data/firmware/README.md`**: source (AndroidDumps, public firmware dumps; per-row `source_url`), terms (no licence stated; only build-property values, no firmware files, no serials), method (init load order re-implemented, `_src` in the JSON tells which partition set each key; Motorola fingerprints reconstructed), counts by OEM and Android version (from the study note), snapshot date 2026-12-03/04.
- [ ] **Step 3: Write the failing tests** in `scorer/tests/test_firmware_dataset.py`:

```python
def test_dataset_shape():
    rows = load_rows()
    assert len(rows) == 96
    for r in rows:
        assert r["source_url"].startswith("https://")
        assert r["ro.build.fingerprint"]

def test_dataset_has_no_identifiers():
    banned = ("serial", "imei", "meid", "iccid", "imsi", "mac", "android_id")
    for r in load_rows():
        assert not [k for k in r if any(b in k.lower() for b in banned)]

def test_row_to_report_maps_identity():
    r = load_rows()[0]
    rep = row_to_report(r)
    assert rep.value("build.fingerprint") == r["ro.build.fingerprint"]
    assert rep.value("build.sdk_int") == int(r["ro.build.version.sdk"])
    vendor = r.get("ro.vendor.build.fingerprint")
    if vendor:
        assert rep.value("prop.ro.vendor.build.fingerprint") == vendor
    else:
        assert not rep.present("prop.ro.vendor.build.fingerprint")
```

`row_to_report` builds a schema-valid report (via `parse_report`): `build.fingerprint` ← `ro.build.fingerprint`; `build.brand/device/model/manufacturer` ← `ro.product.*`; `build.product` ← `ro.product.name`; `build.id` ← `ro.build.id`; `build.incremental` ← `ro.build.version.incremental`; `build.release` ← `ro.build.version.release`; `build.type`/`build.tags` ← the fingerprint's fields; `build.sdk_int` ← int `ro.build.version.sdk`; `prop.<name>` ← every `ro.*` column the collector reads (Task 2's list) that is non-empty; empty values become `absent`.

- [ ] **Step 4: Run** `pytest scorer/tests/test_firmware_dataset.py -q` → FAIL (module missing), then implement `firmware.py` → PASS.
- [ ] **Step 5: Create the CHANGELOG entry** (What/Why/Where/Verified/Follow-ups) and commit: `feat(data): commit the firmware property dataset and its tooling`.

### Task 2: Collector reads the build-coherence v2 properties

**Files:**
- Modify: `app/src/main/cpp/probes/props.cpp` (`kProps`), `scorer/src/droidtells_score/report.py` (`VALUE_TYPES`), `scorer/src/droidtells_score/schema/report-v1.schema.json`, `scorer/tests/test_report.py`, `CHANGELOG.md`

**Interfaces:**
- Produces: report keys `prop.<name>` (type string) for: `ro.system_ext.build.fingerprint`, `ro.vendor_dlkm.build.fingerprint`, `ro.odm_dlkm.build.fingerprint`, `ro.system_dlkm.build.fingerprint`, `ro.product.vendor.device`, `ro.product.odm.device`, `ro.system.build.id`, `ro.system_ext.build.id`, `ro.product.build.id`, `ro.vendor.build.version.release`, `ro.vendor.build.id`, `ro.board.api_level`, `ro.board.first_api_level`, `ro.vendor.api_level`, `ro.build.version.release_or_codename`.

- [ ] **Step 1: Write the failing test** `test_new_build_props_are_typed_strings`: a report with each new key present as an integer value fails `parse_report` with `ReportError`, and as a string passes; every new key is in `VALUE_TYPES` with `"string"`.
- [ ] **Step 2: Run** it → FAIL.
- [ ] **Step 3: Add the 15 names** to `kProps` (same read path; `ro.bootimage.*` and `ro.odm.build.id` are deliberately not read: not app-readable), to `VALUE_TYPES` and to the schema's typed `properties`.
- [ ] **Step 4: Run** `pytest -q` → PASS; `./gradlew testUniversalDebugUnitTest assembleUniversalDebug assembleArmOnlyDebug` → BUILD SUCCESSFUL; all committed reports still validate (`python -m droidtells_score.cli validate results/*/report.json`).
- [ ] **Step 5: Changelog line, commit** `feat(app): read the properties build coherence v2 needs`.

### Task 3: Reference policy v2 and the evidence model

**Files:**
- Create: `scorer/src/droidtells_score/weights/v2.yaml`
- Delete: `scorer/src/droidtells_score/weights/v1.yaml` (history stays in git)
- Modify: `scorer/src/droidtells_score/weights.py`, `scorer/src/droidtells_score/engine.py`, `scorer/tests/test_engine.py`, `scorer/tests/test_malformed.py`, `scorer/tests/test_cli.py`, `CHANGELOG.md`

**Interfaces:**
- Consumes: `rules.MODULES` (each with `FAMILY`, `KEYS`, `evaluate(report) -> list[tuple[str, dict]]`, unchanged).
- Produces (later tasks rely on these exact names):
  - `weights.AxisSpec(families: tuple[str, ...], likely: float, review: float, verdicts: tuple[str, str, str])` — verdicts ordered (likely, review, clear).
  - `weights.Weights` gains `axes: dict[str, AxisSpec]`, `family_axis: dict[str, str]`, `strength_bands: dict[str, float]`; `load_weights(name: str = "v2")`.
  - `engine.SignalRecord(code: str, weight: float, strength: str, consistency: bool, evidence: dict)`
  - `engine.Observation(key: str, status: str, value: object)` — status `present` / `absent` / `error` / `missing`.
  - `engine.Issue(key: str, status: str, weight: float, detail: dict)` — status `absent`, `error`, `missing`, `malformed`, or `failed` (key `rule:<module>` when a rule raised).
  - `engine.FamilyAssessment(family, axis, outcome, strength, score, cap, signals: list[SignalRecord], observations: list[Observation], research: list, issues: list[Issue])`
  - `engine.AxisAssessment(axis, verdict, score, likely, review, corroborated, families: list[str])`
  - `engine.ScoreResult(policy_version: str, axes: dict[str, AxisAssessment], families: dict[str, FamilyAssessment])` with `to_dict()` producing `{"policy_version", "axes": {...}, "families": {...}}` (dataclass field names as keys, lists in order).
  - `engine.score_report(report: Report, weights: Weights | None = None) -> ScoreResult`.

- [ ] **Step 1: Write the failing tests** in `test_engine.py`. Test reports come from `conftest.fixture(name)` (`stock-avd36-universal`, `stock-avd36-armonly`, `spoofed-brand`, `real-pixel-synthetic`) passed through `parse_report`; add pytest fixtures `stock_universal`, `stock_armonly`, `spoofed_brand` (parsed `Report`s) and `*_score` variants (`score_report(...).to_dict()`) to `conftest.py` for this and later tasks. `conftest.codes()` reads `.findings`, which no longer exists: change it to collect SIGNAL codes across `families`.

```python
def test_stock_universal_is_review_on_virtual_and_consistent_on_identity(stock_universal):
    r = score_report(stock_universal).to_dict()
    assert r["policy_version"] == "v2"
    assert r["axes"]["virtual"]["verdict"] == "review" and r["axes"]["virtual"]["score"] == 4.0
    assert r["axes"]["identity"]["verdict"] == "consistent"
    fam = r["families"]["abi_translation"]
    assert (fam["outcome"], fam["strength"]) == ("OBSERVED", "STRONG")
    assert r["families"]["build_coherence"]["outcome"] == "NOT_OBSERVED"

def test_stock_armonly_is_likely_virtual(stock_armonly):
    assert score_report(stock_armonly).to_dict()["axes"]["virtual"]["verdict"] == "likely_virtual"

def test_identity_findings_never_reach_the_virtual_axis(spoofed_brand):
    r = score_report(spoofed_brand).to_dict()
    assert r["families"]["build_coherence"]["outcome"] == "OBSERVED"
    assert "build_coherence" not in r["axes"]["virtual"]["families"]

def test_missing_required_key_is_inconclusive_and_still_charged():
    # stock report with build.fingerprint removed: identity family INCONCLUSIVE, issue weight 1.0 counted
    ...
    assert fam["outcome"] == "INCONCLUSIVE" and fam["issues"][0] == {"key": "build.fingerprint", "status": "missing", "weight": 1.0, "detail": {}}
    assert r["axes"]["identity"]["score"] == 1.0

def test_raising_rule_is_failed(monkeypatch): ...   # outcome FAILED, issue key "rule:build_coherence", malformed weight 2.0
def test_signal_strength_bands():                   # 1.5 -> WEAK, 2.0 -> MODERATE, 3.0 -> STRONG
def test_observations_list_every_key_the_family_reads(stock_universal):  # present values carried, absent ones with status
```

Port the existing `test_malformed.py` cases to the new shape: a malformed value is an `Issue(status="malformed")` charged the family's malformed weight, never a SIGNAL; the CLI still exits 2 on unparseable input.

- [ ] **Step 2: Run** `pytest scorer/tests/test_engine.py -q` → FAIL.
- [ ] **Step 3: Write `v2.yaml`** with the Global Constraints values (`version: v2`, `axes:` with `families`, `thresholds: {likely, review}`, `verdicts: [..]`; `strength_bands: {moderate: 2.0, strong: 3.0}`; `families` caps; `findings` incl. the five new codes; `absent`; `malformed_signal`). Extend `load_weights` to read them and to reject a family that is in no axis (`ValueError`).
- [ ] **Step 4: Rewrite `score_report`.** Per family: SIGNALs from rule findings; Observations for every key in the family's `KEYS` and absent-weighted keys; Issues for absent-weighted keys that are not present (weight = absent weight), for malformed keys (weight = malformed weight, charged once per key), and for a raising rule (`failed`). Family score = `min(cap, Σ signal weights + Σ issue weights)`; outcome: `FAILED` if a rule raised, else `OBSERVED` if any SIGNAL, else `INCONCLUSIVE` if any issue, else `NOT_OBSERVED`; strength from `min(cap, Σ signal weights)` and the bands (`NONE` unless `OBSERVED`). Per axis: score = round(Σ family scores, 2); corroborated = ≥ 2 axis families with score > 0, or (a consistency SIGNAL in the axis and ≥ 2 SIGNALs in the axis); verdict = likely if score ≥ likely and corroborated, review if score ≥ review, else clear.
- [ ] **Step 5: Run** `pytest -q` → PASS (fix the CLI's `_summary` minimally to read `axes`; Task 5 replaces it).
- [ ] **Step 6: Changelog line, commit** `feat(scorer): two-axis reference policy v2 with family assessments`.

### Task 4: Build coherence v2 rules

**Files:**
- Modify: `scorer/src/droidtells_score/fingerprint.py`, `scorer/src/droidtells_score/rules/build_coherence.py`, `scorer/tests/test_fingerprint.py`, `scorer/tests/test_rules.py`, `CHANGELOG.md`
- Create: `scorer/tests/test_build_coherence_v2.py`

**Interfaces:**
- Consumes: Task 1 `load_rows`, `row_to_report`; Task 2 keys; Task 3 `score_report`.
- Produces: `fingerprint.release_api_levels(release: str) -> frozenset[int] | None`; `fingerprint.is_aosp_build_id(build_id: str) -> bool`; finding codes and evidence below.

- [ ] **Step 1: Write the failing helper tests**:

```python
@pytest.mark.parametrize("rel,api", [("12", {31, 32}), ("13", {33}), ("15", {35}), ("16", {36}), ("17", {37}), ("11", {30}), ("10", {29}), ("16.1", {36})])
def test_release_api_levels(rel, api): assert release_api_levels(rel) == frozenset(api)
@pytest.mark.parametrize("rel", ["Baklava", "", "8.1", "abc.1"])
def test_release_api_levels_unknown(rel): assert release_api_levels(rel) is None
@pytest.mark.parametrize("bid,ok", [("CP3A.261005.002.A1", True), ("AQ3A.250226.002", True), ("SKQ1.230401.001", True),
    ("73.0.A.2.53", False), ("FP6.QREL.16.95.0", False), ("V1UGS35H.38-11-5-2", False), ("U1TDS34-94-12-7", False)])
def test_is_aosp_build_id(bid, ok): assert is_aosp_build_id(bid) is ok
```

Mapping: major release `m` (digits before the first `.`): 10 → 29, 11 → 30, 12 → {31, 32}, ≥ 13 → m + 20, below 10 or non-numeric → None. AOSP id: any `-`-separated part matches `^[A-Z][A-Z0-9]{3}\.\d{6}\.\d{3}(\.[A-Z0-9]+)?$`.

- [ ] **Step 2: Write the failing rule tests** in `test_build_coherence_v2.py`:

```python
def test_no_genuine_firmware_build_produces_a_signal():
    hits = {r["id"]: evaluate(row_to_report(r)) for r in load_rows()}
    assert {k: v for k, v in hits.items() if v} == {}

def test_committed_reports_produce_no_build_coherence_signal(committed_reports):  # all six results/*/report.json
def test_xiaomi_identity_over_stock_avd_is_likely_spoofed(stock_universal):
    # S1: build.* and prop.ro.build.fingerprint rewritten to the Xiaomi 12 row, partitions left as the AVD's
    codes = {c for c, _ in evaluate(spoofed)}
    assert {"release_sdk_mismatch", "partition_identity_mismatch", "partition_build_mismatch"} <= codes
    assert score_report(spoofed).to_dict()["axes"]["identity"]["verdict"] == "likely_spoofed"
def test_vendor_newer_than_system_fires(): ...        # vendor fp release 17 under claimed 15
def test_sony_model_code_device_is_not_a_mismatch():  # fp device XQ-GE, vendor fp pdx267, ro.product.vendor.device XQ-GE -> no finding
def test_codename_release_and_non_aosp_ids_are_silent(): ...  # Baklava / 73.0.A.2.53
def test_reports_without_new_props_are_silent_and_not_observed(stock_universal):
```

- [ ] **Step 3: Run** → FAIL.
- [ ] **Step 4: Implement the five rules** in `build_coherence.py` (keep `fingerprint_unparseable`, `fingerprint_incoherent`, `first_api_after_sdk`; delete `partition_fingerprint_mismatch`; extend `KEYS` with every key read). Device comparisons are case-insensitive. Evidence: `{"build.fingerprint": fp, "partitions": {part: value}}` for partition codes; `{"release": r, "sdk_int": n}` for `release_sdk_mismatch`; `{"claimed_release": r, "vendor_releases": {source: release}}` for `vendor_build_newer_than_system`; `{"claimed_id": id, "split_ids": {key: value}}` for `partition_props_incoherent`. Rules (precise logic in `docs/notes/partition-rule-firmware-study.md`, "Proposed rules"):
  - `partition_identity_mismatch`: VF = parsed vendor/odm/vendor_dlkm fingerprints, PROP = `ro.product.vendor.device`, `ro.product.odm.device`; nothing present → silent; ok if any VF device == claimed device, or any PROP == claimed device and every VF brand == claimed brand; else fire.
  - `partition_build_mismatch`: for system/system_ext/product fingerprints, release ≠ claimed release, or (claimed id is AOSP-format and id ≠ claimed id).
  - `vendor_build_newer_than_system`: any release among vendor/odm/vendor_dlkm/odm_dlkm/system_dlkm fingerprints and `ro.vendor.build.version.release` with `min(release_api_levels(x)) > max(release_api_levels(claimed))`.
  - `partition_props_incoherent`: claimed id AOSP-format and any present `ro.{system,system_ext,product}.build.id` ≠ claimed id.
  - `release_sdk_mismatch`: `release_api_levels(claimed release)` known and `build.sdk_int` not in it.
- [ ] **Step 5: Run** `pytest -q` → PASS, and re-run the study's evaluation for comparison: `python -I tools/firmware/evaluate.py --repo .` reports 0 genuine false positives for the proposed set.
- [ ] **Step 6: Update `docs/notes/partition-rule-firmware-study.md`** ("Proposed rules" → "Rules (implemented in M2a)"), changelog line, commit `feat(scorer): replace the partition rule with build coherence v2`.

### Task 5: Renderers and CLI presentation

**Files:**
- Create: `scorer/src/droidtells_score/render.py`, `scorer/tests/test_render.py`
- Modify: `scorer/src/droidtells_score/cli.py`, `scorer/tests/test_cli.py`, `CHANGELOG.md`

**Interfaces:**
- Consumes: the `ScoreResult.to_dict()` shape (Task 3).
- Produces: `render.RenderError(ValueError)`; `render.render_text(score: dict, adt: dict | None = None) -> str`; `render.render_markdown(score: dict, *, run_id: str | None = None, adt: dict | None = None) -> str`. CLI: `droidtells-score <report> [--adt] [--json | --markdown]`.

Layout (both renderers, spec 8.3): a summary block — one line per axis `virtual: likely_virtual  4.0 / 4.0` and `identity: consistent  0.0 / 4.0`, then `Reference policy v2`, then the ADT offline line when given; then per axis, one card per family: `abi_translation  OBSERVED · STRONG  4.0 / 4.0`, its SIGNALs (code, strength, weight, evidence), its issues; OBSERVATIONs only as a count in text (`observations: 12`) and inside `<details><summary>Observations (12)</summary>…</details>` in Markdown. Families ordered as the policy lists them.

- [ ] **Step 1: Write the failing tests**:

```python
def test_markdown_summary_lists_both_axes(stock_armonly_score):
    md = render_markdown(stock_armonly_score, run_id="r1")
    assert "| virtual | `likely_virtual` | 4.0 / 4.0 |" in md
    assert "| identity | `consistent` | 0.0 / 4.0 |" in md
    assert "Reference policy v2" in md and "<details>" in md

def test_markdown_escapes_hostile_values():
    score = score_with_evidence({"fingerprint": "a|b`c\n<script>x</script><details>"})
    md = render_markdown(score)
    assert "<script>" not in md and "<details>x" not in md
    assert "a\\|b" in md and "\n<script" not in md

def test_text_shows_outcome_and_strength(stock_universal_score):
    assert "abi_translation  OBSERVED · STRONG  4.0 / 4.0" in render_text(stock_universal_score)

def test_v1_score_is_rejected():
    with pytest.raises(RenderError, match="policy"):
        render_markdown({"verdict": "review", "score": 4.0})
```

Escaping: HTML-escape `<`, `>`, `&`; escape `|` and backticks; replace newlines with a space; evidence values go into table cells or inline code only through one `_cell()` helper.

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement**; CLI prints `render_text` by default, JSON with `--json` (`{"droidtells": …, "adt": …}` as today), Markdown with `--markdown`; any `RenderError` → one-line `error:` and exit 2.
- [ ] **Step 4: Run** `pytest -q` → PASS. **Step 5: Changelog line, commit** `feat(scorer): render family assessments as text and Markdown`.

### Task 6: Lab writes the new score and summary

**Files:**
- Modify: `lab/src/droidtells_lab/results.py`, `lab/src/droidtells_lab/cli.py`, `lab/tests/test_results.py`, `lab/tests/test_lab_cli.py`, `CHANGELOG.md`

**Interfaces:**
- Consumes: `score_report`, `render_markdown` (Tasks 3, 5).
- Produces: `results.write_results(root, run_id, report, score, manifest, summary: str) -> Path`, which also writes `summary.md` (LF); run line `"<run_id>: virtual <verdict> <score> | identity <verdict> <score> | ADT offline <decision> <score>"` (`ADT error: …` unchanged).

- [ ] **Step 1: Write the failing tests**: a lab run writes `summary.md` whose first heading names the run id; the printed line matches the format above for the stock armOnly fixture (`virtual likely_virtual 4.0 | identity consistent 0.0`); `score.json["droidtells"]["policy_version"] == "v2"`; a write failure still removes the partial run directory.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** (manifest's `weights_version` becomes `v2` from the loaded policy). **Step 4: Run** `pytest -q` → PASS. **Step 5: Changelog line, commit** `feat(lab): write summary.md and two-axis run lines`.

### Task 7: Rescore, refresh committed results, CI and docs

**Files:**
- Create: `scorer/src/droidtells_score/rescore.py`, `scorer/tests/test_rescore.py`
- Modify: `scorer/src/droidtells_score/cli.py` (`rescore` subcommand), `.github/workflows/ci.yml`, every `results/*/score.json`, new `results/*/summary.md`, `README.md`, `AGENTS.md`, `CHANGELOG.md`

**Interfaces:**
- Consumes: `load_report`, `score_report`, `score_with_adt`, `render_markdown`.
- Produces: `rescore.rescore_run(run_dir: Path) -> tuple[dict, str]` (new `score.json` dict `{"droidtells": …, "adt": …}` and `summary.md` text; run id from `manifest.json`); CLI `droidtells-score rescore <results-dir> [--check]` — writes both files per run, or with `--check` writes nothing and exits 1 listing every run whose files differ; exit 2 with `<run_id>: <one-line error>` for an unreadable run while still processing the rest.

- [ ] **Step 1: Write the failing tests**: rescoring a copied committed run reproduces itself after a first rescore (idempotent); `--check` exits 1 and names the run after `score.json` is altered; a run dir with an invalid `report.json` prints one line naming the run and exits 2 while another valid run in the same directory is still rewritten; files are written with LF and `json.dumps(indent=2, sort_keys=True) + "\n"` (same as `results._dump`).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** `pytest -q` → PASS.
- [ ] **Step 5: Refresh the committed results**: `droidtells-score rescore results`, then confirm: both stock AVD runs keep their v1 virtual-axis verdicts (`review` universal, `likely_virtual` armOnly); all four real-phone runs are `likely_real` + `consistent`, `build_coherence` `NOT_OBSERVED`; `report.json` and `manifest.json` unchanged (`git diff --stat` touches only `score.json` and adds `summary.md`).
- [ ] **Step 6: CI**: add `droidtells-score rescore results --check` after the validate step.
- [ ] **Step 7: Docs**: README "Scorer" (two axes, family assessment, policy v2, rescore), results table columns `Target | Method | Flavor | virtual | identity | ADT offline | Results` (each run links its `summary.md`), drop the "1.5 is a false positive" paragraph for a one-line "fixed in M2a" pointer to the firmware note; AGENTS.md "Build and test": add `rescore results --check`, and replace "never edit a report or score by hand" with "never edit by hand; scores and summaries are regenerated with `droidtells-score rescore` when the policy changes (spec 8.4)". Complete the changelog entry (Verified: test count, CI, the six verdict pairs).
- [ ] **Step 8: Run** the full AGENTS.md check list (pytest, validate, redact `--check`, `rescore --check`, Gradle) → all pass. **Commit** `chore(results): rescore committed runs under policy v2` (results) and `docs: describe the two-axis scorer` (README, AGENTS.md, CHANGELOG).
