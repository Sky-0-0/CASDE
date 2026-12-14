# Software Design Description

**CASDE — Local-First Causal Audit & Feature-Decomposition Pipeline for Open-Source Supply-Chain Release Signals**

|Field | Detail|
|---|---|
|**Document ID** | `CASDE-SDD-001`|
|**Version** | `1.3.1`|
|**Baseline Reference**|`CASDE-SRS-001` (`Version 1.4.1`)|
|**Status** | `LOCKED — Phase 1 Closed; Modules/ Layout; Single-File Extractors`|
|**Faculty** | Prof. Kumar Devadutta|
|**Date** | December 15, 2026|

---

## Table of Contents

1. Introduction · 2. System Architecture & Phase Decomposition (2.1 Style · 2.2 Component and Gantt Diagrams · 2.3 Traceability · 2.4 Constraints and Coding Standards) · 3. Detailed Component Design (3.1 Phase 1 · 3.2 Extractors · 3.3 Authority, Persistence and Inference · 3.4 CLI · 3.5 Utilities · 3.6 Tests · 3.7 Audit Workbench) · 4. Data Design · 5. Error Handling, Determinism & Change Control · Appendix A: Class Index · Appendix B: File Tree

---

## 1. Introduction

### 1.1 Purpose

This document specifies the architecture, modules, interfaces, data schemas and control flows of **CASDE** (`Modules/Audit.py` and `casde audit-release`). It translates `CASDE-SRS-001` v1.4.1 into implementation blueprints without repeating schedules or risk registers. The code is the final authority: where this document and the code differ, the code is correct and the document is updated to match.

### 1.2 Scope

An offline system on one workstation, delivered over six phases with one owner each:

```
Modules/
├── Audit.py        Auditor: Finalize(), Falsify()                      (Phase 1; FR-13 persistence in Phase 5)
├── Extractors.py   ArchiveGuard (Phase 2), DeltaExtractor (Phase 3),
│                   AuthorityExtractor (Phase 4)                        (one file, one owner per class)
├── Inference.py    InferenceRuntime                                    (Phase 5)
├── CLI.py          Main                                                (Phase 6)
└── Tests.py        Tests.Phase1 - Phase6
Utilities/          Configuration.py, Utilities.py, __init__.py (re-exports both)
```

1. **Phase 1 (Aryan, implemented):** `uv` environment, Stage 1–5 corpus curation, shared configuration, `Auditor.Finalize()` and `Auditor.Falsify()`, `Dashboard.Run()` (`Modules/Dashboard.py`), `Tests.Phase1`.
2. **Phase 2 (Saumil):** `ArchiveGuard.Read` and its adversarial tests.
3. **Phase 3 (Shivam):** `DeltaExtractor.Extract` for npm and PyPI, fixtures and the 100-pair parity run.
4. **Phase 4 (Aditya):** `AuthorityExtractor.Extract` and the `META` schema.
5. **Phase 5 (Soumaditya):** FR-13 model persistence in `Falsify()`, then `InferenceRuntime`.
6. **Phase 6 (Soumajit):** `casde audit-release` through `Modules.CLI:Main`, benchmark and offline check.

`Extractors`, `Inference` and `CLI` raise `NotImplementedError`; `Tests.Phase2`–`Tests.Phase6` log `"Skipped (pending)"` until they are delivered.

### 1.3 Definitions and Acronyms

|Term|Definition|
|:--|:--|
|**GBDT**|Gradient-boosted decision trees (LightGBM)|
|**OOF**|Out-of-fold predictions under package-grouped CV (`StratifiedGroupKFold`)|
|**RSS**|Resident set size|
|**META**|Normalized registry metadata dict for one release pair|
|**Phase**|One deliverable, one owner and one acceptance gate (SRS Appendix C)|
|**Change rule**|Any modification to `Falsify()` requires re-running the pipeline and updating `Hashes.txt` before further phases rely on it (§5)|

### 1.4 References

|Ref ID|Document|Identifier|
|:--|:--|:--|
|REF-01|`CASDE-SRS-001` (v1.4.1)|Project baseline|
|REF-02|ISO/IEC/IEEE 1016:2009 — Software design descriptions|Standard|
|REF-03|LightGBM, scikit-learn, polars documentation|Library docs|

---

## 2. System Architecture & Phase Decomposition

### 2.1 Architectural Style & Design Principles

CASDE is a **deterministic offline batch-and-CLI pipeline** governed by four invariants:

1. **Zero-execution static isolation:** archive bytes are read only through in-memory buffers (`io.BytesIO` + `tarfile`/`zipfile`); no member is extracted, imported or executed.
2. **Three-tier storage:** inputs in `Data/Sources/`, intermediate stages and the frozen reference in `Data/Archives/`, deterministic outputs in `Data/Artifacts/`, all configured in `Configuration["FS"]`.
3. **Package-disjoint leakage prevention:** every split, CV fold and early-stopping partition groups on `pkg_group`.
4. **Shared feature kernel:** Phase 1 and the CLI read `AuthCols` and `DeltaCols` from `Configuration["Extractors"]` and apply the same $\log(1+x)$ scaling and float16 quantization, to remove training-serving skew.

### 2.2 High-Level Component and Gantt Diagrams

```mermaid
%%{init: {"theme":"neutral"}}%%
flowchart TB
  subgraph P1 ["Phase 1: audit engine"]
    direction LR
    CFG["Utilities/Configuration.py<br/>Extractors · Audit · FS · Tests"] --> F1["Modules/Audit.py<br/>Finalize()"] --> F2["Modules/Audit.py<br/>Falsify()"]
  end
  subgraph P25 ["Phases 2-5"]
    direction LR
    EX["Modules/Extractors.py<br/>ArchiveGuard (2) · DeltaExtractor (3) · AuthorityExtractor (4)"]
    INF["Modules/Inference.py<br/>InferenceRuntime (5)"]
  end
  subgraph P6 ["Phase 6"]
    C1["Modules/CLI.py<br/>casde audit-release"]
  end
  CFG -.->|"shared schema"| P25
  F2 -->|"FR-13 booster + calibrator"| INF
  EX --> C1
  INF --> C1
```

_Diagram 0: component dependencies._

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 560" style="width: 100%; max-width: 900px; height: auto; display: block;" font-family="Helvetica, Arial, sans-serif"><rect width="1100" height="560" fill="#ffffff"/><defs><marker id="ar" markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 Z" fill="#c62828"/></marker></defs><text x="20" y="30" font-size="20" font-weight="bold" fill="#212121">Diagram 1: delivery Gantt chart, one owner per phase</text><text x="20" y="50" font-size="12.5" fill="#616161">Each bar is one phase and one person. Weeks run left to right; Week 0 is Phase 1.</text><rect x="20" y="64" width="22" height="13" rx="3" fill="#c5cae9" stroke="#3949ab" stroke-width="1.5"/><text x="48" y="75" font-size="12" fill="#212121">open phase</text><rect x="130" y="64" width="22" height="13" rx="3" fill="#c8e6c9" stroke="#2e7d32" stroke-width="1.5"/><text x="158" y="75" font-size="12" fill="#212121">complete</text><path d="M236,63 L244,70.5 L236,78 L228,70.5 Z" fill="#ffe0b2" stroke="#e65100" stroke-width="1.5"/><text x="252" y="75" font-size="12" fill="#212121">acceptance gate</text><path d="M372,62 L372,78" stroke="#c62828" stroke-width="2.5" marker-end="url(#ar)"/><text x="384" y="75" font-size="12" fill="#212121">interface another owner waits on</text><rect x="290" y="92" width="52" height="20" fill="#e8f5e9" stroke="#bdbdbd"/><text x="316.0" y="106" font-size="11" font-weight="bold" text-anchor="middle" fill="#212121">Phase 1</text><rect x="342" y="92" width="416" height="20" fill="#e8eaf6" stroke="#bdbdbd"/><text x="550" y="106" font-size="11" font-weight="bold" text-anchor="middle" fill="#212121">Phases 2–6 (weeks 1–8)</text><rect x="758" y="92" width="312" height="20" fill="#f5f5f5" stroke="#bdbdbd"/><text x="914" y="106" font-size="11" font-weight="bold" text-anchor="middle" fill="#212121">Buffer + defense (weeks 9–14)</text><text x="316.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W0</text><text x="368.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W1</text><text x="420.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W2</text><text x="472.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W3</text><text x="524.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W4</text><text x="576.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W5</text><text x="628.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W6</text><text x="680.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W7</text><text x="732.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W8</text><text x="784.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W9</text><text x="836.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W10</text><text x="888.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W11</text><text x="940.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W12</text><text x="992.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W13</text><text x="1044.0" y="128" font-size="11" text-anchor="middle" fill="#616161">W14</text><rect x="0" y="140" width="1100" height="50" fill="#fafafa"/><rect x="0" y="240" width="1100" height="50" fill="#fafafa"/><rect x="0" y="340" width="1100" height="50" fill="#fafafa"/><rect x="0" y="440" width="1100" height="50" fill="#fafafa"/><path d="M290,140 L290,490" stroke="#e0e0e0" stroke-width="1"/><path d="M342,140 L342,490" stroke="#e0e0e0" stroke-width="1"/><path d="M394,140 L394,490" stroke="#e0e0e0" stroke-width="1"/><path d="M446,140 L446,490" stroke="#e0e0e0" stroke-width="1"/><path d="M498,140 L498,490" stroke="#e0e0e0" stroke-width="1"/><path d="M550,140 L550,490" stroke="#e0e0e0" stroke-width="1"/><path d="M602,140 L602,490" stroke="#e0e0e0" stroke-width="1"/><path d="M654,140 L654,490" stroke="#e0e0e0" stroke-width="1"/><path d="M706,140 L706,490" stroke="#e0e0e0" stroke-width="1"/><path d="M758,140 L758,490" stroke="#e0e0e0" stroke-width="1"/><path d="M810,140 L810,490" stroke="#e0e0e0" stroke-width="1"/><path d="M862,140 L862,490" stroke="#e0e0e0" stroke-width="1"/><path d="M914,140 L914,490" stroke="#e0e0e0" stroke-width="1"/><path d="M966,140 L966,490" stroke="#e0e0e0" stroke-width="1"/><path d="M1018,140 L1018,490" stroke="#e0e0e0" stroke-width="1"/><path d="M1070,140 L1070,490" stroke="#e0e0e0" stroke-width="1"/><path d="M602,136 L602,490" stroke="#9e9e9e" stroke-width="1.5" stroke-dasharray="5 4"/><text x="20" y="161" font-size="13" font-weight="bold" fill="#212121">Phase 1 · Audit engine</text><text x="20" y="178" font-size="11" fill="#616161">Auditor.Finalize / Falsify, Tests.Phase1</text><rect x="290" y="152.0" width="52" height="26" rx="6" fill="#c8e6c9" stroke="#2e7d32" stroke-width="2"/><text x="316.0" y="169.5" font-size="12.5" font-weight="bold" text-anchor="middle" fill="#212121">Aryan</text><path d="M353,156.0 L362,165.0 L353,174.0 L344,165.0 Z" fill="#ffe0b2" stroke="#e65100" stroke-width="2"/><text x="367" y="169.0" font-size="11.5" font-weight="bold" fill="#212121">AT-01</text><text x="20" y="211" font-size="13" font-weight="bold" fill="#212121">Phase 2 · Archive reader</text><text x="20" y="228" font-size="11" fill="#616161">ArchiveGuard.Read, adversarial tests</text><rect x="342" y="202.0" width="104" height="26" rx="6" fill="#c5cae9" stroke="#3949ab" stroke-width="2"/><text x="394.0" y="219.5" font-size="12.5" font-weight="bold" text-anchor="middle" fill="#212121">Saumil</text><path d="M457,206.0 L466,215.0 L457,224.0 L448,215.0 Z" fill="#ffe0b2" stroke="#e65100" stroke-width="2"/><text x="471" y="219.0" font-size="11.5" font-weight="bold" fill="#212121">AT-03a</text><text x="20" y="261" font-size="13" font-weight="bold" fill="#212121">Phase 3 · Delta extractor</text><text x="20" y="278" font-size="11" fill="#616161">DeltaExtractor (npm, PyPI), fixtures, parity</text><rect x="342" y="252.0" width="260" height="26" rx="6" fill="#c5cae9" stroke="#3949ab" stroke-width="2"/><text x="472.0" y="269.5" font-size="12.5" font-weight="bold" text-anchor="middle" fill="#212121">Shivam</text><path d="M613,256.0 L622,265.0 L613,274.0 L604,265.0 Z" fill="#ffe0b2" stroke="#e65100" stroke-width="2"/><text x="627" y="269.0" font-size="11.5" font-weight="bold" fill="#212121">AT-02</text><text x="20" y="311" font-size="13" font-weight="bold" fill="#212121">Phase 4 · Authority extractor</text><text x="20" y="328" font-size="11" fill="#616161">AuthorityExtractor, META schema</text><rect x="446" y="302.0" width="104" height="26" rx="6" fill="#c5cae9" stroke="#3949ab" stroke-width="2"/><text x="498.0" y="319.5" font-size="12.5" font-weight="bold" text-anchor="middle" fill="#212121">Aditya</text><path d="M561,306.0 L570,315.0 L561,324.0 L552,315.0 Z" fill="#ffe0b2" stroke="#e65100" stroke-width="2"/><text x="575" y="319.0" font-size="11.5" font-weight="bold" fill="#212121">AT-03c</text><text x="20" y="361" font-size="13" font-weight="bold" fill="#212121">Phase 5 · Persistence + inference</text><text x="20" y="378" font-size="11" fill="#616161">FR-13 artifacts, InferenceRuntime</text><rect x="446" y="352.0" width="156" height="26" rx="6" fill="#c5cae9" stroke="#3949ab" stroke-width="2"/><text x="524.0" y="369.5" font-size="12.5" font-weight="bold" text-anchor="middle" fill="#212121">Soumaditya</text><path d="M613,356.0 L622,365.0 L613,374.0 L604,365.0 Z" fill="#ffe0b2" stroke="#e65100" stroke-width="2"/><text x="627" y="369.0" font-size="11.5" font-weight="bold" fill="#212121">AT-03b</text><text x="20" y="411" font-size="13" font-weight="bold" fill="#212121">Phase 6 · CLI + benchmark</text><text x="20" y="428" font-size="11" fill="#616161">casde audit-release, latency, offline check</text><rect x="602" y="402.0" width="156" height="26" rx="6" fill="#c5cae9" stroke="#3949ab" stroke-width="2"/><text x="680.0" y="419.5" font-size="12.5" font-weight="bold" text-anchor="middle" fill="#212121">Soumajit</text><path d="M769,406.0 L778,415.0 L769,424.0 L760,415.0 Z" fill="#ffe0b2" stroke="#e65100" stroke-width="2"/><text x="783" y="419.0" font-size="11.5" font-weight="bold" fill="#212121">AT-04</text><text x="20" y="461" font-size="13" font-weight="bold" fill="#212121">Buffer + defense</text><text x="20" y="478" font-size="11" fill="#616161">integration, viva prep, manuscript tables</text><rect x="758" y="452.0" width="312" height="26" rx="6" fill="#eeeeee" stroke="#9e9e9e" stroke-width="2"/><text x="914.0" y="469.5" font-size="12.5" font-weight="bold" text-anchor="middle" fill="#212121">All</text><path d="M1056,456.0 L1065,465.0 L1056,474.0 L1047,465.0 Z" fill="#ffe0b2" stroke="#e65100" stroke-width="2"/><text x="1042" y="469.0" font-size="11.5" font-weight="bold" text-anchor="end" fill="#212121">Defense</text><path d="M363,228.0 L363,250.0" stroke="#c62828" stroke-width="2.5" marker-end="url(#ar)"/><text x="20" y="516" font-size="12" font-weight="bold" fill="#c62828">Red arrow: Saumil freezes the ArchiveGuard.Read signature on day 2 of Week 1; Phases 3 and 4 test against it.</text><text x="20" y="536" font-size="12" fill="#616161">Dashed line (Week 6): Phases 2–5 are complete; Soumajit wires them together in Phase 6. No phase is shared and no class has two owners.</text></svg>

_Diagram 1: delivery Gantt chart. One owner per phase; Phases 2–5 overlap in time, Phase 6 starts when they are complete._

Six phases, six owners (SRS Appendix C). Phase 1 is complete. Phase 2 (Saumil, Weeks 1–2) delivers `ArchiveGuard.Read` and freezes its signature on day 2 of Week 1, so Phase 3 (Shivam, Weeks 1–5) and Phase 4 (Aditya, Weeks 3–4) can test against it. Phase 5 (Soumaditya, Weeks 3–5) persists the Fusion model first (FR-13, Week 3) and then builds `InferenceRuntime`. Phase 6 (Soumajit, Weeks 6–8) wires the CLI and runs the benchmark once Phases 2–5 are complete. Phases never share an owner, and the three classes in `Modules/Extractors.py` each have one owner who edits only that class (SRS OI-14).

### 2.3 Phase-to-Module Traceability Matrix

|Module / Component|Owner|Phase / Weeks|File / Entry Point|SRS Requirements|Status|
|:--|:--|:--|:--|:--|:--|
|Shared config and feature contract|Aryan|1 / 0|`Utilities/Configuration.py`, re-exported by `Utilities/__init__.py`|`FR-03`, `FR-07`, `FR-10`, `FR-11`|Closed|
|Auditor (`Finalize`, `Falsify`)|Aryan|1 / 0|`Modules/Audit.py` (`python -m Modules.Audit`)|`FR-02`–`FR-06`, `UI-01`, `IF-01`, `IF-02`, `NFR-01`–`NFR-03`|Closed|
|Dashboard (`Run`, `_LoadPayload`)|Aryan|1 / 0|`Modules/Dashboard.py` (`streamlit run Modules/Dashboard.py`)|`UI-04`, `IF-02`|Closed|
|Test harness|Aryan (structure, Phase 1); each phase owner adds their gate|1–6|`Modules/Tests.py`|`FR-01`–`FR-12`|Phase 1 closed|
|`ArchiveGuard`|Saumil|2 / 1–2|`Modules/Extractors.py` (`Read`)|`FR-09`, `NFR-04`|Open|
|`DeltaExtractor`|Shivam|3 / 1–5|`Modules/Extractors.py` (`Extract`), `Fixtures/`|`FR-07`|Open|
|`AuthorityExtractor`|Aditya|4 / 3–4|`Modules/Extractors.py` (`Extract`)|`FR-10`|Open|
|Model persistence|Soumaditya|5 / 3|`Modules/Audit.py` (`Falsify`, persistence only)|`FR-13`|Open|
|`InferenceRuntime`|Soumaditya|5 / 4–5|`Modules/Inference.py` (`ScoreAndExplain`)|`FR-11`|Open|
|CLI|Soumajit|6 / 6–8|`Modules/CLI.py` (`Main`, `casde audit-release`)|`FR-12`, `UI-02`, `NFR-05`, `NFR-06`|Open|

### 2.4 Design Constraints and Coding Standards

|Area|Rule|
|:--|:--|
|Language|Python 3.14 (≥ 3.12 for `type` aliases and `match`)|
|Priorities|Memory allocation, execution speed, source compactness, in that order|
|Constants|All in `Configuration` (`FS`, `Extractors`, `Audit`, `Tests`); modules declare none|
|Naming|PascalCase classes, methods and keys; private members `_PascalCase`; locals 1–6 letter ALL-CAPS (`TRDF`, `XTR`, `FIDX`)|
|Style|`__slots__` on classes; walrus where a value is bound and reused; one-line guards; no throwaway variables; headers `# ------- Name -------`|
|Logging|Modules never `print`; each class owns one `Logger(Module, File)`; classes in `Extractors.py` share the file `Extractors`|
|Determinism|`random_state` = `Configuration["Audit"]["Seed"]` (42) for every split and fit; inner split seed + 1000|
|Network|None, except the Phase 3 parity harness (SRS OI-7)|

---

## 3. Detailed Component Design

### 3.1 Phase 1 — Audit Engine (`Modules/Audit.py`) [Closed]

`Auditor` runs two methods, reading paths and feature tuples from `Configuration`. A missing input logs `Warn` and returns (exit code 0).

#### 3.1.1 `Auditor.Finalize()` (`FR-02`, `FR-03`)

```mermaid
%%{init: {"theme":"neutral"}}%%
flowchart LR
  IN["Stage 5 - CleanCorpus.parquet<br/>18,487 rows"] --> F1["Filter origin in<br/>osv_mal, benign_registry<br/>drop 606 Draz rows"]
  F1 --> F2["Assert net_obfuscation absent<br/>log1p on DeltaCols[:6]"]
  F2 --> OUT["Audit - Corpus.parquet<br/>17,881 rows · 6,053 pkgs"]
```

_Diagram 2: `Finalize()` transformation._

1. **Filter:** read Stage 5, keep `osv_mal` (1,580) and `benign_registry` (16,301); log `[Drop Draz] before -> after rows (dropped n) | Unique Packages`.
2. **Sanitize:** assert `net_obfuscation` is absent; apply $x' = \ln(1+x)$ to `net_net_http`, `net_subprocess_exec`, `net_env_cred_access`, `net_filesystem`, `net_encoded_blob`, `net_install_hook`; log the 2×2 row and package matrix.
3. **Persist:** write `Audit - Corpus.parquet`.

#### 3.1.2 `Auditor.Falsify()` (`FR-04`–`FR-06`)

1. **Split (`FR-04`):** read the corpus columns it needs; add `prov_int` and `delta_int`; assert the two `origin` values. `Transforms.Quantize` downcasts labels and features (features to float16). `StratifiedGroupKFold(7, shuffle, seed 42)` assigns fold ids; folds 0–4 are the train pool (12,773 rows, 4,322 packages), fold 5 the validation set and fold 6 the test set (validation + test: 5,108 rows, 1,731 packages). Assert the three package sets are pairwise disjoint and log the split.
2. **Models and OOF (`FR-05`):** `_Fit` builds a LightGBM classifier (`metric="auc"`, early stopping 50 on the validation set). Three column views: Auth (first 8), Delta (last 14), Fusion (all 22). For each of 5 outer package-grouped folds, one inner package-grouped split (seed 1042) gives an inner train and validation set; each model predicts its outer fold. Fusion uses `pred_contrib` (sigmoid of the row sum gives the probability; the contributions feed SHAP); Auth and Delta use `predict_proba`.
3. **SHAP:** mean absolute contribution per feature, global and by `prov_int`, labelled Authority or Delta, sorted by global value, written to `ShapImportance.csv`.
4. **OOF evaluation (`FR-06`):** write `OOFPredictions.parquet`; `_Evaluate` runs for Global, the 2 strata and the 4 cells. `_Evaluate` aggregates to packages (label = max, probability = mean), computes the three ROC-AUCs, Fusion PR-AUC and ΔAUC (NaN when a stratum has one class), logs one `Metrics` line and appends one report row.
5. **Held-out test:** fit each model on the train pool, early-stopped on the validation fold; calibrate Fusion with isotonic regression on validation predictions and apply it to test predictions; evaluate Global and both strata; log recall and FPR at 0.50 and 0.85 on test rows.
6. **Persist:** `FalsificationMetrics.csv` (7 OOF rows + 3 held-out rows, 12 columns), then `Hashes.txt` (one `DIGEST FILENAME` line for corpus, OOF, metrics and SHAP).

The full models and the calibrator are not persisted today (FR-13, Phase 5).

### 3.2 Phases 2 and 3 — `Modules/Extractors.py` [one class per owner]

The file holds three classes, each with one owner (SRS OI-14): `ArchiveGuard` (Phase 2), `DeltaExtractor` (Phase 3) and `AuthorityExtractor` (Phase 4, §3.3). Each class owns a `Logger("<Class>", "Extractors")` and a `Configuration` reference, and raises `NotImplementedError` until implemented. An owner edits only their own class.

#### 3.2.1 `ArchiveGuard.Read(RAW, ECO="") -> dict[str, bytes]` (`FR-09`, `NFR-04`) [Phase 2, Saumil]

- `RAW` is archive bytes; `ECO` is `"npm"` or `"PyPI"` and selects the accepted formats (`.tgz` for npm; sdist `.tar.gz` or `.whl` for PyPI).
- Reads strictly in memory (`io.BytesIO`), rejects names with `..` or a leading `/` after `PurePosixPath` normalization, skips symlinks and devices, and caps each member at the size used by the frozen reference (512 KB at Stage 2). Members over the cap are not scanned; this is a documented evasion limit (SRS R-04).
- Returns an empty-safe dict `member name → bytes`. No disk writes.
- The signature is frozen on day 2 of Week 1; Phases 3 and 4 test against it.

#### 3.2.2 `DeltaExtractor.Extract(PREV, CURR, META) -> dict` (`FR-07`) [Phase 3, Shivam]

Dispatches on `META["ecosystem"]` and returns the 14 `DeltaCols` in order; per-sink deltas are clamped, $\Delta_k = \max(0, c_k(v_n) - c_k(v_{n-1}))$.

- **npm (Weeks 1–2):** parse `package.json` of both versions with `orjson`: manifest byte change (`ih_manifest_changed`), added scripts (`ih_scripts_added`), new lifecycle hooks from `Configuration["Extractors"]["NpmHooks"]` (`preinstall`, `install`, `postinstall`, `prepare`, `prepublish`, `prepublishOnly` → `ih_install_hook_added`), hook network and exec indicators (`ih_hook_has_network`, `ih_hook_has_exec`), added dependencies (`ih_deps_added`), and `semver_code` from `SemverMap` (`same` 0, `patch` 1, `minor` 2, `major` 3). Sinks are counted in `.js`, `.mjs`, `.cjs`, `.ts` members.
- **PyPI (Weeks 3–4):** parse `pyproject.toml`, `setup.py` and `setup.cfg`: manifest change, `ih_setup_changed`, `cmdclass` hooks, added `install_requires` edges; sinks counted in `.py` members.
- **Sink counting:** `SinkPatterns` holds six byte regexes, each with a second element (flag). Regex counting with parity to `Data/Archives/FeatureExtractor.py` is normative (SRS OI-4). A syntax-broken source file produces counts, not an exception.

#### 3.2.3 Fixtures and the Phase 3 test flow

`Tests.Phase3` builds each fixture with `Transforms.Tar`, reads both archives through `ArchiveGuard.Read`, runs `Extract` and asserts the key order and that every feature equals the expected value (override or default 0; `semver_code` default 1).

```mermaid
%%{init: {"theme":"neutral"}}%%
sequenceDiagram
  participant T as Tests.Phase3
  participant F as Fixtures/ (expected.json)
  participant G as ArchiveGuard
  participant E as DeltaExtractor
  T->>F: next fixture (name, prev, curr, expected)
  T->>T: Transforms.Tar(prev), Transforms.Tar(curr)
  T->>G: Read(tar prev, "npm")
  G-->>T: member map
  T->>G: Read(tar curr, "npm")
  G-->>T: member map
  T->>E: Extract(prev map, curr map, META)
  E-->>T: dict of 14 DeltaCols
  T->>T: assert keys and values equal expected
```

_Diagram 3: one fixture through `Tests.Phase3`. The first three fixtures are re-run with `"PyPI"` and only the key tuple is asserted._

The 16 fixtures in `Fixtures/` (expected non-zero features; all others 0, `semver_code` 1 unless stated):
|Fixture|Expected non-zero features|
|---|---|
|`clean_patch`|`ih_manifest_changed`|
|`clean_minor`|`ih_manifest_changed`, `semver_code` 2 (versions `1.0.0` → `1.1.0`)|
|`clean_major`|`ih_manifest_changed`, `semver_code` 3 (versions `1.0.0` → `2.0.0`)|
|`new_dependency`|`ih_manifest_changed`, `ih_deps_added`|
|`manifest_only`|`ih_manifest_changed`|
|`postinstall_hook`|`ih_manifest_changed`, `ih_scripts_added`, `ih_install_hook_added`|
|`hook_has_network`|`ih_manifest_changed`, `ih_scripts_added`, `ih_install_hook_added`, `ih_hook_has_network`, `net_net_http`|
|`hook_has_exec`|`ih_manifest_changed`, `ih_scripts_added`, `ih_install_hook_added`, `ih_hook_has_exec`, `net_subprocess_exec`|
|`subprocess_call`|`ih_manifest_changed`, `net_subprocess_exec`|
|`encoded_blob`|`ih_manifest_changed`, `net_encoded_blob`|
|`env_cred_access`|`ih_manifest_changed`, `net_env_cred_access`|
|`filesystem_write`|`ih_manifest_changed`, `net_filesystem`|
|`syntax_error`|`ih_manifest_changed` (broken `index.js`)|
|`no_manifest`|none|
|`scoped_package`|`ih_manifest_changed` (package `@scope/x`)|
|`large_file`|`ih_manifest_changed` (700 KB `index.js`, above the member cap)|

`Fixtures/` is the single source of truth (16 fixtures with `expected.json` per fixture; SRS OI-13). The `hook_has_exec` expectation conflicts with the `net_encoded_blob` pattern (SRS OI-4).
The 100-pair parity test (SRS AT-02) compares the extractor with `Stage 2 - ExtractedFeatures.csv` for 30+ npm and 10+ PyPI pairs, within 1e-6; Shivam builds it in Week 5 (SRS OI-7).

### 3.3 Phases 4 and 5 — Authority Extractor, Persistence and Inference

1. **`AuthorityExtractor.Extract(META) -> dict` (`Modules/Extractors.py`, `FR-10`) [Phase 4, Aditya]:** `META` has `ecosystem` and, per version, `prev` and `curr` dicts with `gitHead` (string or `None`), `publisher`, `attestations` (bool) and `time` (ISO 8601 UTC). It returns the 8 `AuthCols` in order: `has_gh_before`, `has_gh_after` (1 if `gitHead` is present), `gh_changed_3state`, `pub_changed_3state` (three-state encodings from the frozen reference), `attestation_before`, `attestation_after`, `release_gap_hours` (hours between the two `time` values; 2.0 in the Phase 4 test) and `is_pypi`. A `META` without `prev`/`curr` returns defined defaults. Signatures are never fabricated.
2. **FR-13 persistence (`Modules/Audit.py`) [Phase 5, Soumaditya, Week 3]:** after the held-out fit, `Falsify()` additionally saves the Fusion booster (`Audit - FusionModel.txt`, LightGBM text), the isotonic thresholds (`Audit - Calibrator.csv`, columns `x`, `y`) and the test predictions (`Audit - TestPredictions.parquet`). Only added write calls; no change to loop order, seeds or the four existing outputs (§5).
3. **`InferenceRuntime.ScoreAndExplain(FEATS) -> (float, str, dict)` (`Modules/Inference.py`, `FR-11`) [Phase 5, Soumaditya, Weeks 4–5]:** loads the FR-13 artifacts once; takes a dict of the 22 raw features; applies $\log(1+x)$ to `DeltaCols[:6]` and the Phase 1 float16 cast; scores the Fusion booster; maps the margin through the sigmoid and `numpy.interp` on the calibrator thresholds (clipped) for `risk_score`; returns `pred_contrib` columns (without the bias) as `shap_contributions` in feature order; and derives `causal_stratum` from the provenance and delta rules (SRS OI-10). LightGBM's native `pred_contrib` is used, so the `shap` package and its start-up cost are avoided and the contributions match `Audit - ShapImportance.csv`.

### 3.4 Phase 6 — Single-Pair CLI (`Modules/CLI.py`) [Soumajit]

```mermaid
%%{init: {"theme":"neutral"}}%%
sequenceDiagram
  actor User as Analyst / CI Runner
  participant CLI as Modules/CLI.py Main
  participant Guard as ArchiveGuard
  participant Ext as DeltaExtractor / AuthorityExtractor
  participant Inf as InferenceRuntime
  User->>CLI: audit-release --prev v1.tgz --curr v2.tgz --meta meta.json
  CLI->>Guard: Read(v1.tgz), Read(v2.tgz)
  Guard-->>CLI: member byte maps (zero disk write)
  CLI->>Ext: Extract(prev, curr, meta), Extract(meta)
  Ext-->>CLI: 22-feature vector (raw net_* counts)
  CLI->>Inf: ScoreAndExplain(X)
  Inf-->>CLI: risk_score, causal_stratum, shap_contributions
  CLI-->>User: one JSON object on stdout (exit 0)
```

_Diagram 4: offline single-pair audit._

- **Signature (`FR-12`, `UI-02`):** `casde audit-release --prev <path> --curr <path> --meta <json> [--format json|text] [--model-dir Data/Artifacts]`, registered as `casde = "Modules.CLI:Main"`. `Main(ARGV=None)` reads `sys.argv[1:]` when `ARGV` is `None`.
- **Output:** one JSON object on stdout with `risk_score`, `shap_contributions` and `causal_stratum`; nothing else may reach stdout, because `Tests.Phase6` parses the captured output (SRS OI-5).
- **Latency (`NFR-05`):** ≤ 1.5 s median by reading only the needed members and loading the artifacts once; the import cost of `Utilities` (pandas, polars, lightgbm) is measured first (SRS R-09).

### 3.5 Utilities (`Utilities/`)

`Utilities/__init__.py` re-exports `Configuration`, `Logger`, `Timer`, `Memory`, `Loader` and `Transforms`, so every module imports `from Utilities import …`.

|Class|Design|
|:--|:--|
|`Logger(M, F)`|Queue-based. `Trace`, `Step`, `Metrics`, `Warn`, `Exception` put a tuple on a `SimpleQueue`; one daemon thread formats `%` messages (non-primitive arguments pass through `_Stringify`), prints through a Rich console and writes `Logs/<F>.log` (mode `w`, flushed per line). `Warn` and `Exception` add a filtered traceback. `atexit` drains the queue|
|`Logger._Stringify`|Bounded summaries: depth 10; containers over 16 items show first 5 and last 3; arrays, DataFrames, Series, LazyFrames, Boosters and classifiers shown as shape, dtype and distribution; cycle guard|
|`Timer`|`perf_counter_ns`; `Start`, `Split`, `Elapsed`; scaled text (`H M`, `M s`, `s`, `ms`, `μs`); context manager|
|`Memory`|Windows: `K32GetProcessMemoryInfo` (R = working set, C = private commit); Linux: `/proc/self/statm`; `Split` (signed deltas) and `Total`|
|`Loader`|Rich progress bar with spinner, rate, elapsed/remaining and custom fields; transient|
|`Transforms.Quantize`|Smallest safe integer type; floats to float16 below 65504 else float32; object arrays raise `TypeError`; Polars series and frames, dicts, lists and tuples recursed|
|`Transforms.Tar`|Builds an in-memory `.tgz` from a dict of members, with optional symlink members pointing at `/etc/passwd` for traversal tests|

### 3.6 Verification Harness (`Modules/Tests.py`)

`Tests` runs `Phase1` to `Phase6` in order, one method per phase owner. Phases 2–6 catch `NotImplementedError` (log `Step` "Skipped (pending: …)") and `ImportError`/`AttributeError` (log `Exception` "Broken interface").

|Method|Phase / Owner|Checks|
|:--|:--|:--|
|`Phase1`|1 · Aryan|Corpus and `Hashes.txt` exist; no `net_obfuscation`; the 22 features are in the schema; 17,881 rows, 6,053 packages, both origins, `net_*` minimum ≥ 0; OOF has 12,773 unique pair rows over 4,322 packages with probabilities in [0, 1]; `Hashes.txt` has 4 entries and each digest equals the recomputed SHA-256|
|`Phase2`|2 · Saumil|Imports `Modules.Extractors`; runs `ArchiveGuard.Read` on a tarball with `../escape.txt`, `/abs.txt`, a `setup.py` canary and a symlink: canary absent, no unsafe keys|
|`Phase3`|3 · Shivam|Runs the 16 fixtures (§3.2.3) through `ArchiveGuard.Read` and `DeltaExtractor.Extract`; PyPI key smoke on the first 3|
|`Phase4`|4 · Aditya|Runs `AuthorityExtractor.Extract` on the registry fixture (`has_gh_before` 1, `has_gh_after` 0, `AuthCols` order)|
|`Phase5`|5 · Soumaditya|Runs `InferenceRuntime.ScoreAndExplain` on zeros; returns a score in [0, 1], a stratum string and SHAP keys equal to the 22 columns|
|`Phase6`|6 · Soumajit|Runs `Main(["audit-release", …])` in process with stdout captured; the output must be JSON with `risk_score` in [0, 1] and `shap_contributions`|

**Gate ownership.** Each phase owner edits only their own gate:

|Phase owner|Gate in `Tests.py`|
|:--|:--|
|Phase 1, Aryan|`Phase1` (Soumaditya adds the seven-entry `Hashes.txt` check in Phase 5, reviewed by Aryan)|
|Phase 2, Saumil|`Phase2`|
|Phase 3, Shivam|`Phase3`|
|Phase 4, Aditya|`Phase4`|
|Phase 5, Soumaditya|`Phase5`|
|Phase 6, Soumajit|`Phase6`|

`Tests.py` inserts the repository root into `sys.path`; run it as `python -m Modules.Tests`.

##### 3.7 Audit Workbench — `Modules/Dashboard.py` (`UI-04`) [Phase 1, Aryan]
* **Architecture:** Hybrid two-layer local UI. Streamlit serves strictly as a local process host and memory-buffered archive uploader (`file_uploader` for `.tgz`, `.gz`, `.whl`, `.zip`), while Sections `01`–`03` render inside an auto-sized `streamlit.iframe` using self-contained, zero-CDN CSS/JS (Obsidian `#090A0D` + Stone `#E7E2D8` palette) for offline air-gapped execution.
* **Data Projection (`_LoadPayload`, `@streamlit.cache_data`):** Projects `Audit - FalsificationMetrics.csv`, `Audit - ShapImportance.csv`, `Audit - OOFPredictions.parquet`, and `Audit - Corpus.parquet` via `polars`, slicing the top 150 Quarantine (`p_fusion >= 0.85`) and top 150 Triage (`0.50 <= p_fusion < 0.85`) transitions with non-zero feature annotations serialized via `orjson`.
* **Phase 2–5 Integration (`Section 04`):** Instantiates frozen singletons (`_GetRuntime()`, `@streamlit.cache_resource`), probes `ArchiveGuard.Read`, `DeltaExtractor.Extract`, `AuthorityExtractor.Extract`, and `InferenceRuntime.ScoreAndExplain` for `NotImplementedError` to render live `Ready / Stub` status badges, applies `math.log1p` to `DeltaCols[:6]`, and displays calibrated risk scores, causal strata, and per-feature SHAP log-odds once Phases 2–5 are implemented.

---

## 4. Data Design & Artifact Schemas

### 4.1 Directory & Storage Architecture (`IF-01`, `IF-02`)

| Tier | Path              | Mutability           | Contents                                                                                                                                                                                                                                        |
| :--- | :---------------- | :------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1    | `Data/Sources/`   | Read-only            | Upstream inputs (DataDog, OSV, Draz); not committed (`.gitkeep`). pruned post-curation after Stage 5 - CleanCorpus.parquet was built                                                                                                            |
| 2    | `Data/Archives/`  | Intermediate         | `Stage 2 - ExtractedFeatures.csv`, `Stage 5 - CleanCorpus.parquet`, `FeatureExtractor.py` (frozen reference)                                                                                                                                    |
| 3    | `Data/Artifacts/` | Deterministic output | `Audit - Corpus.parquet`, `Audit - OOFPredictions.parquet`, `Audit - FalsificationMetrics.csv`, `Audit - ShapImportance.csv`, `Hashes.txt`; after FR-13: `Audit - FusionModel.txt`, `Audit - Calibrator.csv`, `Audit - TestPredictions.parquet` |

Also: `Fixtures/` (test pairs), `Documentation/` (SRS, SDD, Study, `LICENSES/`), `Logs/` (runtime logs).

### 4.2 Shared Configuration Contract (`Utilities/Configuration.py`)

|Key|Type|Definition|
|:--|:--|:--|
|`FS["Archives"]`|dict|`ExtractedFeatures`, `CleanCorpus` paths|
|`FS["Artifacts"]`|dict|`FinalCorpus`, `OOF_Predictions`, `FalsificationReport`, `ShapImportance`, `Hashes` paths|
|`Extractors["AuthCols"]`|tuple (8)|`has_gh_before`, `has_gh_after`, `gh_changed_3state`, `pub_changed_3state`, `attestation_before`, `attestation_after`, `release_gap_hours`, `is_pypi`|
|`Extractors["DeltaCols"]`|tuple (14)|`net_net_http`, `net_subprocess_exec`, `net_env_cred_access`, `net_filesystem`, `net_encoded_blob`, `net_install_hook`, `ih_manifest_changed`, `ih_scripts_added`, `ih_install_hook_added`, `ih_deps_added`, `ih_setup_changed`, `ih_hook_has_network`, `ih_hook_has_exec`, `semver_code`|
|`Extractors["NpmHooks"]`|tuple (6)|`preinstall`, `install`, `postinstall`, `prepare`, `prepublish`, `prepublishOnly`|
|`Extractors["SemverMap"]`|dict|`same` 0, `patch` 1, `minor` 2, `major` 3|
|`Extractors["SinkPatterns"]`|dict|Per `net_*` category, `(byte regex, flag)`|
|`Audit["Seed"]`|int|42|
|`Audit["Strata2x1"]`|dict|`0` Broken Provenance (Cells 1+3); `1` Preserved Provenance (Cells 2+4)|
|`Audit["Cells2x2"]`|dict|`(prov, delta)`: `(0,1)` Cell 1, `(1,1)` Cell 2, `(0,0)` Cell 3, `(1,0)` Cell 4|

### 4.3 Phase 1 Artifact Schemas

|Artifact|Shape|Columns|
|:--|:--|:--|
|`Audit - Corpus.parquet`|17,881 rows (6,053 `pkg_group`s)|All Stage 5 columns after the origin filter; `Falsify()` reads `ecosystem`, `package`, `pkg_group`, `version_before`, `version_after`, `label`, `origin`, `prov_present`, `delta_present` and the 22 features (`DeltaCols[:6]` log1p-scaled)|
|`Audit - OOFPredictions.parquet`|12,773 × 11 (4,322 `pkg_group`s)|`ecosystem`, `package`, `pkg_group`, `version_before`, `version_after`, `label`, `prov_int`, `delta_int`, `p_auth`, `p_delta`, `p_fusion` (raw probabilities in [0, 1])|
|`Audit - FalsificationMetrics.csv`|10 × 12|`split`, `stratum`, `n_rows`, `n_pos_Packages`, `n_neg_Packages`, `pkg_prior`, `auth_auc`, `delta_auc`, `fusion_auc`, `fusion_pr_auc`, `dauc_f_vs_a`, `dauc_f_vs_d`; rows: 7 `OOF_5Fold` (Global, 2 strata, 4 cells) + 3 `HeldOutTest` (Global, 2 strata)|
|`Audit - ShapImportance.csv`|22 × 5|`feature`, `family`, `mean_abs_shap_global`, `mean_abs_shap_broken_prov`, `mean_abs_shap_preserved_prov`|
|`Hashes.txt`|4 lines|`<SHA-256 hex, upper case> <file name>` for corpus, OOF, metrics, SHAP|

### 4.4 Log Format

Each log file `Logs/<File>.log` (`Auditor`, `Tests`, `Extractors`, `InferenceRuntime`) is truncated at each run. Line layout: `dd/mm/yyyy HH:MM:SS - [Level] [Module] message`, with `Level` in `Trace`, `Step`, `Metrics`, `Warn`, `Exception`.

|Module|Example|
|:--|:--|
|`Auditor`|`… - [Metrics] [Auditor] [Drop Draz] 18487 -> 17881 rows (dropped 606) \| Unique Packages: 6053`|
|`Tests`|`… - [Metrics] [Tests] [Phase 1] Rows: 17881 \| Packages: 6053 \| OOF: 12773 (4322 pkgs) \| Features: 22 \| Hashes: 4`|
|`Tests`|`… - [Step] [Tests] [Phase 2] Skipped (pending: Phase 2/3A archive reader pending)`|

---

## 5. Error Handling, Determinism & Change Control

|Control area|Phase|Mechanism|Failure prevented|Status|
|:--|:--|:--|:--|:--|
|Split leakage|1|`assert not (TRPackages & VAPackages) and not (TRPackages & TEPackages) and not (VAPackages & TEPackages)`|Package memorization across folds (`FR-04`)|Closed|
|Corpus integrity|1|Asserts `net_obfuscation` absent and `origin` equals `{osv_mal, benign_registry}`|Scanner-selection leakage; stale corpus|Closed|
|Missing input|1|`Warn` and return, exit code 0|Crash on an absent Stage 5 or corpus; check the log|Closed|
|Determinism|1|`random_state` 42 for the 7-fold split, outer CV and every fit; inner seed 1042|Fold or model drift between runs (`NFR-03`)|Closed|
|Artifact integrity|1|`Tests.Phase1` recomputes each SHA-256 and compares with `Hashes.txt`|Silent artifact edits|Closed|
|Quantization guard|1|`Transforms.Quantize` raises `TypeError` for object arrays and unsupported types|Object leaks into numeric arrays|Closed|
|Logging failure|1–6|The worker catches formatting errors and prints one diagnostic line|Lost log thread|Closed|
|Pending phases|1–6|`Tests.Phase2`–`6` catch `NotImplementedError` (Step log) and `ImportError`/`AttributeError` (Exception log)|Failing the gate on unimplemented modules|Closed|
|Malformed source files|3|Regex sink counting does not parse; fixture `syntax_error`|Parser crash (`FR-07`)|Open|
|Path traversal and oversize members|2|`ArchiveGuard.Read` rejects `..` and absolute paths, skips symlinks, caps members|File overwrite or OOM (`FR-09`, `NFR-04`)|Open|
|Offline isolation|6|No HTTP client imports in `Audit.py`, `Inference.py`, `CLI.py` (import check, SRS OI-7)|Network calls during audits (`NFR-06`)|Open|

**Change rule.** Any modification to `Audit.py` `Falsify()` after Phase 1 closure requires re-running the pipeline, confirming that the four existing digests in `Hashes.txt` are unchanged (or re-recording them once), and recording any new artifact digests before further phases rely on it. FR-13 is a persistence-only change under this rule; Aryan reviews it.

---

## Appendix A: Class Index

|Class|File|Phase|
|:--|:--|:--|
|`Auditor`|`Modules/Audit.py`|1 (FR-13 in 5)|
|`Dashboard`|`Modules/Dashboard.py`|1(`UI-04`)|
|`ArchiveGuard`|`Modules/Extractors.py`|2|
|`DeltaExtractor`|`Modules/Extractors.py`|3|
|`AuthorityExtractor`|`Modules/Extractors.py`|4|
|`InferenceRuntime`|`Modules/Inference.py`|5|
|`Main`|`Modules/CLI.py`|6|
|`Tests`|`Modules/Tests.py`|1–6|
|`Logger`, `Timer`, `Memory`, `Loader`, `Transforms`|`Utilities/Utilities.py`|1–6|
|`Configuration` (dict)|`Utilities/Configuration.py`|1–6|

## Appendix B: File Tree

```
CASDE/
├── Data/
│   ├── Sources/                  # inputs, not committed
│   ├── Archives/                 # Stage 2 features, Stage 5 corpus, FeatureExtractor.py (frozen)
│   └── Artifacts/                # Audit - *, Hashes.txt
├── Documentation/                # CASDE-SRS.md, CASDE-SDD.md, CASDE-Study.md, LICENSES/, Assets/
│   ├── LICENSES/  
│   └── Assets/     
├── Fixtures/
├── Logs/
├── Modules/                      # __init__.py, Audit.py, Extractors.py, Inference.py, CLI.py, Tests.py, Dashboard.py
└── Utilities/                    # __init__.py, Configuration.py, Utilities.py
```

---

**Document Status:** LOCKED (Version 1.3.1, aligned with `CASDE-SRS-001` Version 1.4.1).
