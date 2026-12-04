# Notes for agents working on droidtells

Every agent (Claude Code, its subagents, Codex, others) reads this file before changing anything. It says
where the development documents are, how changes are recorded, and the rules that a new session gets wrong
without being told.

## Read first

| What | Where | Use it for |
| :--- | :--- | :--- |
| Change record | [CHANGELOG.md](CHANGELOG.md) | What changed recently and why. Read the newest entries before starting. |
| Design (source of truth for scope) | [docs/superpowers/specs/2026-12-01-droidtells-design.md](docs/superpowers/specs/2026-12-01-droidtells-design.md) | Goals, non-goals, anti-goals, signal families, scorer model, lab, milestones |
| Implementation plans | [docs/superpowers/plans/](docs/superpowers/plans/) | One plan per milestone; M1 is done (`2026-12-01-droidtells-m1-skeleton.md`) |
| Observations | [docs/notes/](docs/notes/) | Measured facts from AVDs and real devices that rules and weights rely on |
| Overview and usage | [README.md](README.md) | Results table, build, scorer and lab commands, redaction policy |
| Weights and schema | `scorer/src/droidtells_score/weights/`, `scorer/src/droidtells_score/schema/` | Scoring values (versioned) and the report contract |
| Lab methods | `lab/methods/<id>/method.yaml` | What each method is and which label a run gets |

Also run `git log --oneline -15` to see what landed since the newest changelog entry.

If a document and the code disagree, the code is the current state; fix the document in the same change
and say so in the changelog.

## Record every change

- Every change that is committed gets an entry in [CHANGELOG.md](CHANGELOG.md) **in the same branch**,
  before it is merged: code, results, weights, docs, CI, method definitions. A change without an entry is
  not done.
- Format: newest date first; under the date, one `###` entry per change with **What**, **Why**,
  **Where** (paths or areas), **Verified** (the commands run and their outcome), and **Follow-ups** if any.
  Name the branch; the commit hash is in git and need not be copied.
- Decisions by the maintainer that change scope or workflow also go into the entry (and into the design
  or this file if they are standing rules).
- Measured facts that a rule depends on go into `docs/notes/`, not only into the changelog.

## Working with several agents

- **One branch and one worktree per agent.** Never edit the main checkout from an agent, and never let two
  agents edit the same files at the same time. The coordinator assigns file areas before dispatching.
- **Subagents** either add their own changelog entry in their branch, or return the entry text (and the
  list of files they touched) to the coordinator, who adds it. The coordinator checks before merging that
  every change in the branch has an entry.
- **Changelog conflicts** between branches are resolved by keeping both entries.
- **Hand-back reports** state: files touched, commits, commands run with their results, anything skipped
  or unverified. A report is not evidence by itself: the coordinator re-runs the checks that matter.
- Before finishing, an agent leaves no stray processes (emulators, `qemu`, adb servers it started) and no
  uncommitted files in its worktree.

## Scope guardrails (from the design)

- droidtells answers two questions: does the app run on an emulator, and was the device identity spoofed.
  Spoofing means the public methods in the lab catalog, applied to AVDs.
- Real phones are ground truth only: an unmodified phone must score `likely_real`, and a rooted real phone
  must still not look virtual. Detecting root or hiding on real phones is a non-goal.
- Anti-goals: no "pass any app" kit or bypass tooling (the lab applies public, pinned methods to measure
  them; it does not build or improve evasion), nothing involving keyboxes or forged attestation, no
  name/signature lists as a primary signal, no single signal crossing the verdict threshold, no
  unreproducible matrix numbers.
- A new rule maps to an emulator trait or to the trace of a catalog method, with a rationale in `docs/`.

## Ask the maintainer first

Approval for one of these does not carry over to the next.

- Running anything on a real phone (installs, scans, root reads), and committing real-device results.
  Show the results before committing them. Use `--method baseline-real` only on a device verified
  unmodified at run time; a rooted phone is `real-rooted`.
- Rewriting pushed history, force-pushing, deleting remote branches or tags.
- Changing the scope, the anti-goals, or the weights version.

## Git

- Identity: `leemikepop <42738180+leemikepop@users.noreply.github.com>`. Check `git log --format='%an <%ae>'`
  before pushing.
- Commit messages: conventional style (`fix(scorer): …`, `docs(notes): …`), ending with a `Co-Authored-By:`
  line only. **No `Claude-Session:` trailer and no session URL** in commits, PR bodies or docs.
- Workflow (maintainer, 2026-12-04): work on a branch, merge locally with
  `git merge --no-ff <branch>`, push `main`. A PR is not required. Do not use GitHub's merge button or
  `gh pr merge` (they author the merge with another address).
- Stage paths explicitly (`git add <paths>`). Watch for renames staged earlier with `git mv`: a later
  `git commit` takes the whole index.
- Public repo: no local machine paths, device serials, IP addresses, account names or other personal
  details in committed files.

## Build and test

- Python: the repo `.venv` has an editable install that points at the **main checkout**. In a worktree, run
  with `PYTHONPATH="lab/src;scorer/src"` (Windows separator) so the worktree's code is tested.
- Before merging, run and report:
  - `python -m pytest -q`
  - `python -m droidtells_score.cli validate results/*/report.json`
  - `python -m droidtells_lab.redact --check results`
  - `python -m droidtells_score.cli rescore results --check` (every committed `score.json` and
    `summary.md` is current; CI runs it too)
  - when scorer code or weights change: run `rescore results --check`; if it reports stale runs, the
    policy or weights version must be settled first (the maintainer decides), then regenerate with
    `rescore results` and explain it in the changelog.
  - Android: `./gradlew testUniversalDebugUnitTest testArmOnlyDebugUnitTest assembleUniversalDebug assembleArmOnlyDebug`
- CI (`.github/workflows/ci.yml`) runs the same on every push; check it on `main` after merging.
- Committed `results/` are records: never edit by hand. Scores and summaries are regenerated with
  `droidtells-score rescore` when the policy changes (design 8.4); reports and manifests are never
  edited. Relabelling a run (run id and
  manifest `method`) is allowed only with a changelog entry that says why.

## AVDs and the lab

- The lab uses the `avd-kernelsu-x86_64` platform. Its rules apply: never modify the SDK `ramdisk.img`
  (always `avd-ksu.py patch --out <file>` and `emulator -ramdisk <file> -no-snapshot-load`); `-wipe-data`
  only on throwaway AVDs that the run creates and deletes; never touch the maintainer's own
  `API<level>-GAPPS` AVDs; no in-guest `adb reboot` on Emulator 37.2.13 (sync, kill, restart); one emulator
  per port, and check for leftover `emulator`/`qemu` processes first.
- Git Bash: set `MSYS_NO_PATHCONV=1` for device paths and `git show <ref>:<path>`.
