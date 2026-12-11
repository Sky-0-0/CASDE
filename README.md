# CASDE

![Python|86x20](https://img.shields.io/badge/Python-3.14-blue) ![uv|52x20](https://img.shields.io/badge/env-uv-purple) ![LightGBM|114x20](https://img.shields.io/badge/model-LightGBM-green)

**CASDE** (Causal Audit of Supply-chain Delta Evidence) is a local-first audit of consecutive npm and PyPI releases. It measures how much two kinds of evidence, **who published the release** (release authority) and **what the code newly does** (capability delta), detect compromised releases alone and combined.

It is an audit tool, not a registry gatekeeper.

## Status (December 11, 2026)

**This repository delivers Phase 1: the batch audit.** Phases 2–4 are incomplete and are not expected to work.

|Phase|Scope|Owner|Status|
|---|---|---|---|
|1|Environment, corpus finalization, falsification audit|Aryan Pattanaik|**Closed**|
|2A|npm capability-delta extractor|Shivam Kumar Mohanty|Open|
|2B|PyPI capability-delta extractor|Aditya Narayan Parida|Open|
|3A|Archive sandbox, authority extractor|Soumajit Ghosh|Open|
|3B|Inference runtime|Soumaditya Das|Open|
|4|`casde audit-release` CLI, profiling|Saumil Karn|Open|

## Quick Start

Requires [uv](https://docs.astral.sh/uv/), Python 3.14 and `Data/Archives/Stage 5 - CleanCorpus.parquet`.

```powershell
./Initialize.ps1                 # Provision the environment
uv sync --locked                 # Pinned dependencies
uv run python Audit.py           # Finalize() then Falsify()
uv run python Tests.py           # Phase 1 gate; later phases are pending
```

If an input is missing, `Audit.py` logs a warning and skips that stage without an error exit code. Check the log.

Reference host: Ryzen 7 8840HS, 16GB RAM. Budget: under 10 minutes and 1.5GB RSS (322MB peak measured).

## What Phase 1 Does

- **Finalize:** keeps the `osv_mal` and `benign_registry` rows (drops 606 Draz rows) and applies `log1p` to the six `net_*` counts.
- **Falsify:** splits packages into seven stratified folds (five train, one validation, one test), trains Auth-Only, Delta-Only and Joint Fusion LightGBM models, and writes package-level metrics, bootstrap CIs, McNemar tests and SHAP rankings.

Corpus: 17,881 release pairs across 6,053 packages (1,580 malicious, 16,301 benign). Models use 8 authority and 14 delta features, defined in `Configuration["Audit"]`.

## Results

Package-level ROC-AUC with bootstrap 95% CI.

|Cohort|Auth-Only|Delta-Only|Joint Fusion|
|---|---|---|---|
|OOF global|0.730 [0.696, 0.759]|0.702 [0.669, 0.732]|**0.888 [0.861, 0.913]**|
|Held-out test|0.855 [0.792, 0.916]|0.857 [0.792, 0.915]|**0.898 [0.842, 0.944]**|
|OOF Cell 1 (broken authority, delta present)|0.724|0.744|**0.920**|
|OOF Cell 4 (preserved authority, delta absent)|0.673|0.641|**0.770**|
|Fixed iterations, 30 / 30 / 100|0.796|0.823|**0.880**|

**Read with care:**

- Fusion's lead over the best single family is 0.158 OOF with early stopping, 0.057 with fixed iterations and 0.041 on the test fold.
- The test fold is package-disjoint but **not** a temporal split.
- Registries had removed 90.4% of malicious candidate tarballs (benign: 1.3%), so results describe surviving releases.
- The strata are observational and do not by themselves establish causation.

## Artifacts

|File in `Data/Artifacts/`|SHA-256 prefix|
|---|---|
|`Audit - Corpus.parquet`|`0F9CB299`|
|`Audit - OOFPredictions.parquet`|`9479D055`|
|`Audit - FalsificationMetrics.csv`|`D679E95B`|
|`Audit - ShapImportance.csv`|`4A384623`|

## Repository Layout

```
CASDE/
├── Initialize.ps1, pyproject.toml, uv.lock
├── Audit.py              # Phase 1
├── Tests.py              # Phase gates
├── Extractors.py         # Phases 2, 3A (incomplete)
├── Inference.py          # Phase 3B (incomplete)
├── Utilities/            # Configuration; CLI.py is Phase 4
├── Fixtures/
├── docs/                 # FeatureExtractor-reference.py (frozen)
└── Data/                 # Sources/, Archives/, Artifacts/
```

## Documentation

- **CASDE-SRS-001** (v1.3.0): requirements, evaluation protocol, results.
- **CASDE-SDD-001** (v1.2.0): design, schemas, known limitations.
- **CASDE-Study** (v1.2.1): feasibility and corpus funnel. Where it differs from the SRS or SDD, they govern.

## Data Sources

DataDog Malicious Software Packages Dataset (Apache-2.0), OSV.dev (CC-BY-4.0), Draz et al. (MIT; excluded from the final corpus), npm and PyPI registry APIs.

## Team

Aryan Pattanaik, Shivam Kumar Mohanty, Aditya Narayan Parida, Soumajit Ghosh, Soumaditya Das, Saumil Karn. Faculty: Prof. Kumar Devadutta.
