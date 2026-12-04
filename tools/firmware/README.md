# Firmware study tooling

The scripts that produced [`data/firmware/`](../../data/firmware/README.md) and the evaluation in
[the study note](../../docs/notes/partition-rule-firmware-study.md). Plain Python 3, standard library only.
Run them with `python -I` from the repository root.

## Work directory

`--work-dir DIR` (default `./firmware-work`, ignored by Git) holds everything the scripts fetch or write:

- `DIR/downloads/cache/`: the download cache (cgit pages and property files from the dump host, keyed by
  the URL hash). **Untrusted data**: never executed, imported or copied into the repository. The firmware
  files are OEM-proprietary and are not committed; the cache is rebuilt by `dl.py`.
- `DIR/data/`: manifests and the rebuilt `genuine_devices.{json,csv}`.

## Rebuilding the dataset

1. `dl.py search|refs|props`: polite, cached fetcher for the dump host (`--work-dir`).
2. `catalog.py <query> <outfile>`: list the dump repos matching a query.
3. `batch.py [selection.txt] [manifest-name] [rev]`: resolve a branch per line of a `selection*.txt` list
   (newest `user`/`release-keys` build, optionally a wanted Android version) and fetch its property files.
   The five lists are the selections used for the committed dataset.
4. `remanifest.py <batch.log> ...`: merge the `OK <repo> <branch> n` lines of the batch logs into
   `manifest_all.json`.
5. `build_dataset.py`: simulate init's property loading and write `genuine_devices.{json,csv}` into
   `DIR/data/`. Copy them to `data/firmware/` to update the committed dataset (a changelog entry is needed).

## Evaluation

`evaluate.py` is the reference implementation of the partition/build-coherence rules (the scorer's rules
follow it). It runs on the committed dataset, the committed `results/*/report.json`, the stock AVD values
and synthetic spoof scenarios:

```
python -I tools/firmware/evaluate.py --repo .
```

Options: `--repo` (checkout to evaluate, default this one), `--data-dir` (default `<repo>/data/firmware`),
`--out-dir` (default `./firmware-work/data`: `eval_genuine.csv`, `eval_spoof.csv`, `eval_summary.txt`).
`characterize.py` (descriptive statistics, `characterization.txt`) and `idformat.py` (builds with a non-AOSP
build id) take the same options and import `evaluate.py`.
