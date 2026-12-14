# CASDE

![Python](https://img.shields.io/badge/Python-3.14-blue) ![uv](https://img.shields.io/badge/env-uv-purple) ![LightGBM](https://img.shields.io/badge/model-LightGBM-green)

### CASDE
**CASDE** (Causal Audit of Supply-chain Delta Evidence) is a local-first audit of consecutive npm and PyPI releases. It measures how much two kinds of evidence, **who published the release** (release authority) and **what the code newly does** (capability delta), detect compromised releases alone and combined.
It is an audit tool, not a registry gatekeeper.

![CASDE Supply-Chain Release Signal Audit Dashboard](Documentation/Assets/Dashboard.png)

#### Implementation Scope (December 15, 2026)
This repository implements **Phase 1, the batch audit and offline inspection workbench** (`Modules/Audit.py` and `Modules/Dashboard.py`, with the Phase 1 gate in `Modules/Tests.py`). Phases 2–6 are specified in the SRS, one owner per phase; their classes exist as interface stubs and are not implemented here. `Modules/Extractors.py` is a single file holding three classes, each owned by one person who edits only their own class.

|Phase|Scope|Owner|Weeks|
|---|---|---|---|
|1| Environment, corpus finalization, evaluation, `Dashboard` | Aryan Pattanaik | 0 (done) |
|2|`ArchiveGuard`: safe in-memory archive reader|Saumil Karn|1-2|
|3|`DeltaExtractor`, fixtures, 100-pair parity set|Shivam Kumar Mohanty|1-5|
|4|`AuthorityExtractor`, `META` schema|Aditya Narayan Parida|3-4|
|5|Model persistence (FR-13), `Modules/Inference.py`|Soumaditya Das|3-5|
|6|`Modules/CLI.py` (`casde audit-release`), benchmark|Soumajit Ghosh|6-8|

Weeks 9-14 are buffer and defense. The Gantt chart is in the SDD (§2.2).

## Quick Start

Requires [uv](https://docs.astral.sh/uv/), Python 3.14 and `Data/Archives/Stage 5 - CleanCorpus.parquet`.

```powershell
./Initialize.ps1                     # Provision the environment
python -m Modules.Audit       # Finalize() then Falsify()
python -m Modules.Tests       # Phase 1 gate; Phases 2-6 log "Skipped (pending)"
streamlit run Modules/Dashboard.py   # Launch local Audit workbench
```

If an input is missing, `Audit` logs a warning and skips that stage with exit code 0. Check `Logs/Auditor.log`.

Reference host: Ryzen 7 8840HS, 16 GB RAM. Budget: under 10 minutes and 1.5 GB RSS (322 MB peak recorded).

## What Phase 1 Does

```mermaid
flowchart LR
    S5[("Stage 5 - CleanCorpus.parquet<br/>18,487 rows")] --> F["Finalize<br/>drop Draz · log1p"]
    F --> C[("Audit - Corpus.parquet<br/>17,881 rows")]
    C --> A["Falsify<br/>7 package-grouped folds · 3 LightGBM models"]
    A --> O[("OOF predictions · metrics CSV · SHAP CSV · Hashes.txt")]
```

- **Finalize:** keeps the `osv_mal` and `benign_registry` rows (drops 606 Draz rows) and applies `log1p` to the six `net_*` counts.
- **Falsify:** splits packages into seven stratified folds (five train pool, one validation, one test), trains Auth-Only, Delta-Only and Joint Fusion LightGBM models with nested package-grouped early stopping, and writes package-level ROC-AUC, PR-AUC and ΔAUC for the provenance strata and the four cells, SHAP rankings, and artifact digests. The Fusion model on the test fold is isotonic-calibrated on the validation fold.

Corpus: 17,881 release pairs across 6,053 packages (1,580 malicious, 16,301 benign). Models use 8 authority and 14 delta features, defined in `Configuration["Extractors"]`.

## Results

Package-level ROC-AUC (point estimates; no confidence intervals are computed). Re-read `Audit - FalsificationMetrics.csv` for the current values.

|Cohort|Auth-Only|Delta-Only|Joint Fusion|
|---|---|---|---|
|OOF global|0.730|0.702|**0.888**|
|Held-out test|0.855|0.857|**0.898**|
|OOF Cell 1 (broken authority, delta present)|0.724|0.744|**0.920**|
|OOF Cell 4 (preserved authority, delta absent)|0.673|0.641|**0.770**|

**Read with care:**

- Fusion's lead over the best single family is 0.158 OOF and 0.041 on the test fold, which is one package-disjoint fold with no uncertainty estimate.
- The test fold is **not** a temporal split.
- Registries had removed 90.4% of malicious candidate tarballs (benign: 1.3%), so results describe surviving releases.
- The strata are observational and do not by themselves establish causation. The `prov_present` and `delta_present` flags that define them come from the same signals the models use.
- Check `Audit - ShapImportance.csv` for ecosystem proxies (`is_pypi`): Cell 4 is 100% npm.

## Artifacts

|File in `Data/Artifacts/`|Content|
|---|---|
|`Audit - Corpus.parquet`|17,881 rows, 6,053 packages|
|`Audit - OOFPredictions.parquet`|12,773 rows × 11 columns|
|`Audit - FalsificationMetrics.csv`|10 rows × 12 columns|
|`Audit - ShapImportance.csv`|22 features × 5 columns|
|`Hashes.txt`|SHA-256 of the four files above|

`Tests` Phase 1 checks every artifact against `Hashes.txt`. Commit `Hashes.txt` to lock the baseline.

## Repository Layout

```
CASDE/
├── Data/                 # Sources/ (not committed), Archives/ (Stage 2, Stage 5, FeatureExtractor.py frozen), Artifacts/
├── Documentation/        # CASDE-SRS.md, CASDE-SDD.md, CASDE-Study.md, LICENSES/ (Draz), Assets/
├── Fixtures/             # Phase 3 test pairs
├── Logs/                 # Runtime logs
├── Modules/
│   ├── Audit.py          # Phase 1: Auditor.Finalize(), Auditor.Falsify() (FR-13 persistence in Phase 5)
│   ├── Dashboard.py      # Phase 1: Dashboard (local HTML/JS + Streamlit audit workbench)
│   ├── Extractors.py     # ArchiveGuard (Phase 2), DeltaExtractor (Phase 3), AuthorityExtractor (Phase 4)
│   ├── Inference.py      # InferenceRuntime (Phase 5)
│   ├── CLI.py            # Main (Phase 6)
│   └── Tests.py          # Phase gates (Phase 3 fixtures live in Fixtures/)
└── Utilities/            # Configuration.py, Utilities.py (Logger, Timer, Memory, Loader, Transforms), __init__.py
```

## Documentation
* **CASDE-SRS-001** (v1.4.1): requirements, phase schedule, evaluation protocol, risks, open items.
* **CASDE-SDD-001** (v1.3.1): design, Gantt chart, schemas, error handling.
* **CASDE-Study** (v1.3.1): feasibility and corpus funnel.

Where the documents and the code differ, the code is correct and the documents are updated to match.

## Data Sources

DataDog Malicious Software Packages Dataset (Apache-2.0), OSV.dev (CC-BY-4.0), Draz et al. (MIT; excluded from the final corpus), npm and PyPI registry APIs.

## Team

Aryan Pattanaik, Shivam Kumar Mohanty, Aditya Narayan Parida, Soumajit Ghosh, Soumaditya Das, Saumil Karn. Faculty: Prof. Kumar Devadutta.
