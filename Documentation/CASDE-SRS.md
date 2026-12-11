# Software Requirements Specification
## CASDE — Local-First Causal Audit & Feature-Decomposition Pipeline for Open-Source Supply-Chain Release Signals

| Field | Detail |
| :--- | :--- |
| **Document ID** | CASDE-SRS-001 |
| **Version** | 1.2.1 |
| **Status** | LOCKED — Phase 1 Closed; Phases 2–4 Scoped Sequentially (Consolidated File Structure) |
| **Faculty** | Prof. Kumar Devadutta |
| **Date** | December 11, 2026 |

---

## Team Roster & Phase Ownership

Each team member owns one self-contained phase. Throughout the remainder of this specification, requirements, deliverables, and verification gates are organized strictly in sequential Phase order (**Phase 1 $\to$ Phase 4**).

| Role | Name | Roll Number | Section | Assigned Phase | Phase Scope & Deliverable |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Member A** | Aryan Pattanaik | 24155759 | CS-26 | **Phase 1 (Closed)** | `Audit.py` (`Finalize()` + `Falsify()`), `Utilities/__init__.py`, `Extractors.py` skeleton, `Tests.py` (`Phase1`–`Phase4`), `Fixtures/`, SRS, SDD, Study |
| **Member B** | Shivam Kumar Mohanty | 24155657 | CS-13 | **Phase 2A (Open)** | `Extractors.py` $\to$ `DeltaExtractor._ExtractNpm()` (`package.json`, lifecycle hooks, and 1-hop Tree-sitter JS AST sink deltas) |
| **Member C** | Aditya Narayan Parida | 24155600 | CS-13 | **Phase 2B (Open)** | `Extractors.py` $\to$ `DeltaExtractor._ExtractPypi()` (`pyproject.toml`, `setup.py`, and install/import-time 1-hop Tree-sitter Python AST sink deltas) |
| **Member D** | Soumajit Ghosh | 24052265 | CS-26 | **Phase 3A (Open)** | `Extractors.py` $\to$ `ArchiveGuard` (`ReadMembersUnsafe()` + `ReadMembers()`) and `AuthorityExtractor.Extract()` |
| **Member E** | Soumaditya Das | 24052264 | CS-57 | **Phase 3B (Open)** | `Inference.py` $\to$ `InferenceRuntime.ScoreAndExplain()` (serialized Joint Fusion LightGBM booster + TreeExplainer scoring & SHAP attribution) |
| **Member F** | Saumil Karn | 2405966 | CS-19 | **Phase 4 (Open)** | `Utilities/CLI.py` (`Main()`) + `pyproject.toml` `[project.scripts]` (`casde = "Utilities.CLI:Main"`), Ryzen 7 latency/RSS profiling, SHAP figures, and IEEE/ACM LaTeX manuscript |

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) defines the functional, interface, non-functional, and empirical evaluation requirements for **CASDE**, an offline supply-chain release auditing and causal decomposition pipeline for PyPI and npm ecosystems. It serves as the authoritative technical contract for implementation, verification, reproducibility auditing, and manuscript reporting.

Version 1.2.1 locks the consolidated 6-file, 5-class repository layout (`Audit.py`, `Extractors.py`, `Inference.py`, `Utilities/__init__.py`, `Utilities/CLI.py`, `Tests.py`), three-tier data storage (`Data/Sources/`, `Data/Archives/`, `Data/Artifacts/`), frozen Phase 1 extractor reference (`docs/FeatureExtractor-reference.py`), byte-identical SHA-256 artifact checksums (Appendix B), and sequential phase-ordered functional and non-functional requirements.

### 1.2 Scope
CASDE ingests consecutive open-source package release pairs $(v_{n-1}, v_n)$ from PyPI and npm alongside normalized registry control-plane metadata, extracts predecessor-relative **Release-Authority Discontinuity** signals (`auth_*`) and **Transitive Capability-Delta** signals (`net_*`, `ih_*`, `semver_code`), and executes a leak-free $2\times 2$ causal falsification evaluation comparing unimodal classifiers against joint fusion.

**Explicit Scope Boundaries:**
- **Offline Static & Metadata Analysis Only:** Package archives are inspected statically in memory without executing `setup.py`, `pyproject.toml` build hooks, or npm lifecycle scripts.
- **Causal Audit Pipeline, Not Production Gatekeeper:** CASDE is framed and evaluated as a deterministic causal decomposition and release-auditing tool (`casde audit-release`), not a real-time registry admission blocker.
- **No Cryptographic Signature Forgery:** Registry provenance fields are modeled strictly as predecessor-relative control-plane observations (`auth_*`); cryptographic attestations are never fabricated.
- **Post-Restructure Determinism:** All artifact hashes are reproducible; `Data/Artifacts/Audit - FalsificationMetrics.csv` bootstrap CIs are stabilized via `.sort("pkg_group")` prior to resampling (verified in Appendix B).

### 1.3 Definitions, Acronyms, and Abbreviations

| Term / Acronym | Definition |
| :--- | :--- |
| **AST** | Abstract Syntax Tree parsed deterministically via `tree-sitter`. |
| **CASDE** | Causal Audit of Supply-chain Delta Evidence — the system name. |
| **Cell 1–4** | The four strata of the $2\times 2$ causal matrix crossing Release-Authority Discontinuity (Broken vs. Preserved) against Transitive Capability Delta (Present vs. Absent). |
| **GBDT** | Gradient-Boosted Decision Trees (LightGBM). |
| **OIDC** | OpenID Connect trusted publishing attestation metadata on npm/PyPI. |
| **OOF** | Out-of-Fold predictions generated under package-grouped cross-validation (`StratifiedGroupKFold`). |
| **PR-AUC / ROC-AUC** | Area Under the Precision-Recall Curve / Receiver Operating Characteristic Curve. |
| **SHAP** | SHapley Additive exPlanations (`TreeExplainer`). |

### 1.4 References

| Ref ID | Document / Citation | Identifier / Source |
| :--- | :--- | :--- |
| **REF-01** | ISO/IEC/IEEE 29148:2018 — *Systems and software engineering — Life cycle processes — Requirements engineering* | Standard |
| **REF-02** | Draz, M. et al. (2026). *Version context and control construction in machine learning detection of malicious package updates across npm and PyPI* | *Scientific Reports*, DOI: `10.1038/s41598-026-71750-5` |
| **REF-03** | Santos-Grueiro, I. (2026). *On Good Authority: Release-Authority Measurement for Registry-Mediated Package Ecosystems* | `arXiv:2606.22593` |
| **REF-04** | DataDog Security Research. *Malicious Software Packages Dataset* | License: Apache-2.0 |
| **REF-05** | `CASDE-SDD-001` — *Software Design Description* (Version 1.1.0) | Project Baseline |

### 1.5 Document Overview
Section 2 describes the system context, use cases, operating environment, and constraints. Section 3 specifies functional, interface, and non-functional requirements ordered sequentially from Phase 1 through Phase 4. Section 4 formalizes the $2\times 2$ causal falsification protocol, empirical corpus composition, and verified Phase 1 results. Appendices A–F detail budget, artifact SHA-256 checksums, phase schedule, risks, acceptance criteria, and open items.

---

## 2. Overall Description

### 2.1 System Context & Architecture Overview

```mermaid
%%{init: {"theme":"neutral","themeVariables":{"fontFamily":"Helvetica, Arial, sans-serif","fontSize":"15px"}}}%%
flowchart LR
  classDef A fill:#e8f1fa,stroke:#2b6cb0,stroke-width:1.5px,color:#1a202c
  classDef B fill:#edf7ed,stroke:#2f855a,stroke-width:1.5px,color:#1a202c
  classDef C fill:#fefcbf,stroke:#b7791f,stroke-width:1.5px,color:#1a202c
  classDef D fill:#f7fafc,stroke:#4a5568,stroke-width:1.5px,color:#1a202c

  S["Data/Sources/<br/>(immutable inputs)"]:::A --> AR["Data/Archives/<br/>(Stage 1–5 trail:<br/>Stage 5 - CleanCorpus.parquet)"]:::B
  AR --> AF["Audit.py Finalize()<br/>(drop Draz, log1p)"]:::C
  AF --> AT["Data/Artifacts/<br/>(Audit-* deliverables:<br/>Audit - Corpus.parquet,<br/>OOFPredictions, Metrics, SHAP)"]:::D
```

*Diagram 1: System context and three-tier storage flow.*

```mermaid
%%{init: {"theme":"neutral","themeVariables":{"fontFamily":"Helvetica, Arial, sans-serif","fontSize":"15px"}}}%%
flowchart LR
  classDef A fill:#e8f1fa,stroke:#2b6cb0,stroke-width:1.5px,color:#1a202c
  classDef B fill:#edf7ed,stroke:#2f855a,stroke-width:1.5px,color:#1a202c
  classDef C fill:#fefcbf,stroke:#b7791f,stroke-width:1.5px,color:#1a202c

  Dev["Security Analyst / Researcher"]:::A
  subgraph Sys ["CASDE Offline Audit System"]
    UC1(["Run Consolidated Audit Pipeline<br/>(Phase 1: uv run python Audit.py)"]):::B
    UC2(["Audit Single Release Pair<br/>(Phases 2–4: uv run casde audit-release)"]):::B
    UC3(["Inspect 2×2 Conditional Metrics & SHAP<br/>(Data/Artifacts/Audit - *)"]):::C
  end
  Dev --> UC1
  Dev --> UC2
  Dev --> UC3
```

*Diagram 2: System use cases mapped to execution phases.*

### 2.2 Product Functions
1. **Consolidated Corpus Finalization & Falsification (Phase 1 — `Audit.py`):** Bootstrap the local `uv` environment (`Initialize.ps1`), filter `Stage 5 - CleanCorpus.parquet` strictly to single-pipeline expansion rows (`osv_mal`, `benign_registry`), apply $\log(1 + x)$ stabilization to heavy-tailed counts, execute leak-free package-grouped cross-validation and held-out evaluation across the $2\times 2$ causal matrix, and emit deterministic SHAP importance rankings.
2. **Single-Pair Transitive Capability-Delta Extraction (Phase 2A & 2B — `Extractors.py`):** Parse `package.json` / `pyproject.toml` / `setup.py` and 1-hop JavaScript/Python ASTs via `tree-sitter` in memory to compute the 14 `DeltaCols` features for npm and PyPI.
3. **In-Memory Archive Sandbox, Authority Extraction & Inference Runtime (Phase 3A & 3B — `Extractors.py`, `Inference.py`):** Enforce ZipSlip/TarSlip traversal rejection and safe member reading (`ArchiveGuard`), extract the 8 `AuthCols` signals (`AuthorityExtractor`), and score single release pairs with TreeSHAP explanations (`InferenceRuntime`).
4. **Unified CLI & Manuscript Artifact Generation (Phase 4 — `Utilities/CLI.py`):** Expose `uv run casde audit-release` for offline release auditing and benchmark latency/RSS on the reference workstation.

### 2.3 User Characteristics
- **Security Researchers & Academic Reviewers:** Require deterministic, leak-free experimental artifacts, bootstrap confidence intervals, paired significance tests, and byte-identical SHA-256 verification.
- **Open-Source Maintainers / Security Engineers:** Require fast ($\le 1.5\text{ s}$), offline, explainable release-pair audits without cloud dependencies or sandbox overhead.

### 2.4 Operating Environment
- **Reference Workstation:** AMD Ryzen 7 8840HS (8 cores / 16 threads), 16 GB RAM, NVMe SSD, Windows 11 / Linux.
- **Runtime Stack:** Python 3.14 ($\ge 3.12$) bootstrapped via `Initialize.ps1` and managed via `uv` (`pyproject.toml`, `uv.lock`), `polars`, `pyarrow`, `lightgbm`, `scikit-learn`, `shap`, `tree-sitter`, `tree-sitter-python`, `tree-sitter-javascript`, `orjson`.

### 2.5 Design and Implementation Constraints
- **Zero-Execution Safety:** Untrusted package code shall never be imported, evaluated, or installed.
- **Zero Leakage:** No package (`pkg_group`) may span across training, validation, or test folds; early stopping must occur strictly inside inner training folds.
- **Deterministic Execution:** All random seeds (`42`, `1042`) and group sorting operations (`.sort("pkg_group")`) must produce byte-identical artifacts across runs.

### 2.6 Assumptions and Dependencies
- Cached upstream manifests (`Data/Sources/`) and stage archives (`Data/Archives/Stage 5 - CleanCorpus.parquet`) are present locally prior to executing `Audit.py`.
- Feature `net_obfuscation` is excluded prior to final corpus materialization to eliminate static-scanner selection leakage.

---

## 3. Specific Requirements

### 3.1 Functional Requirements (Ordered Sequentially by Phase)

#### 3.1.1 Phase 1 — Environment Bootstrap, Corpus Finalization & Causal Falsification

| ID | Phase | Requirement | Priority | Verification Method | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FR-01** | **Phase 1** | `Initialize.ps1` and `pyproject.toml` shall provision a reproducible offline Python virtual environment via `uv` with pinned dependencies (`polars`, `lightgbm`, `scikit-learn`, `shap`, `tree-sitter`, `orjson`). | High | Clean environment bootstrap and lockfile verification | **Closed** |
| **FR-02** | **Phase 1** | `Audit.py` `Finalize()` shall read `Data/Archives/Stage 5 - CleanCorpus.parquet`, filter strictly to single-pipeline expansion origins (`osv_mal`, `benign_registry`), and drop all 606 Draz rows ($18,487 \to 17,881$ rows across $6,053$ unique packages). | High | Automated row/package count assertion in `Audit.py` `Finalize()` and `Tests.Phase1()` | **Closed** |
| **FR-03** | **Phase 1** | `Audit.py` `Finalize()` shall apply $\log(1 + x)$ transformation to heavy-tailed count features (`net_net_http`, `net_subprocess_exec`, `net_env_cred_access`, `net_filesystem`, `net_encoded_blob`, `net_install_hook`), leave binary `ih_*` and `auth_*` features unscaled, verify `net_obfuscation` is absent, and write `Data/Artifacts/Audit - Corpus.parquet` matching Appendix B. | High | Schema, range, and SHA-256 checksum assertion | **Closed** |
| **FR-04** | **Phase 1** | `Audit.py` `Falsify()` shall construct package-disjoint (`pkg_group`) cross-validation splits and a temporally ordered held-out test split, enforcing zero package overlap and labeling Cell 2 strictly as a small-sample secondary natural stratum. | High | Disjointness assertion (`len(train_pkgs & test_pkgs) == 0`) | **Closed** |
| **FR-05** | **Phase 1** | `Audit.py` `Falsify()` shall train and evaluate Auth-Only, Delta-Only, and Joint Fusion LightGBM classifiers using leak-free inner-fold early stopping, and write out-of-fold predictions ($12,773$ rows across $4,322$ unique `pkg_groups`) to `Data/Artifacts/Audit - OOFPredictions.parquet`. | High | Reproducible pipeline run and SHA-256 verification | **Closed** |
| **FR-06** | **Phase 1** | `Audit.py` `Falsify()` shall compute conditional ROC-AUC, PR-AUC, deterministic bootstrap 95% confidence intervals (sorting by `pkg_group` before resampling), McNemar tests, and sensitivity checks, writing `Data/Artifacts/Audit - FalsificationMetrics.csv` and `Data/Artifacts/Audit - ShapImportance.csv`. | High | Byte-identical SHA-256 verification across consecutive runs | **Closed** |

#### 3.1.2 Phase 2 — Single-Pair Transitive Capability-Delta Extractors (Phase 2A: JS/npm, Phase 2B: Python/PyPI)

| ID | Phase | Requirement | Priority | Verification Method | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FR-07** | **Phase 2A / 2B** | `DeltaExtractor.Extract(PREV, CURR, META)` in `Extractors.py` shall dispatch on `META["ecosystem"]`: (a) `_ExtractNpm()` parses `package.json` and JavaScript entry files via `tree-sitter-javascript`; (b) `_ExtractPypi()` parses `pyproject.toml`, `setup.py`, and Python modules via `tree-sitter-python`. Both methods shall return a dict with exactly the 14 `Configuration["Audit"]["DeltaCols"]` keys and pass the 14-fixture suite plus the 100-pair equivalence test ($30+$ npm, $10+$ PyPI). | High | `python Tests.py` (`Tests.Phase2`, plus `--live` equivalence) passes | **Open** |

#### 3.1.3 Phase 3 — In-Memory Archive Sandbox, Authority Extractor & Inference Runtime (Phase 3A & Phase 3B)

| ID | Phase | Requirement | Priority | Verification Method | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FR-09** | **Phase 3A** | `ArchiveGuard` in `Extractors.py` shall implement both `ReadMembersUnsafe(RAW, ECO)` (Phase 1/2 semantics, 512 KB cap) and `ReadMembers(RAW, ECO)` (Phase 3A hardened, 10 MB cap, path-traversal and symlink rejection). Both methods return `dict[str, bytes]` with zero disk writes. | High | `Tests.Phase3()` malicious `setup.py` canary & ZipSlip/TarSlip archive test | **Open** |
| **FR-10** | **Phase 3A** | `AuthorityExtractor.Extract(META)` in `Extractors.py` shall extract the 8 `AuthCols` from normalized registry metadata JSON, without fabricating cryptographic signatures. | High | `Tests.Phase3()` normalized npm/PyPI registry JSON fixture tests | **Open** |
| **FR-11** | **Phase 3B** | `InferenceRuntime.ScoreAndExplain(FEATS)` in `Inference.py` shall load `Data/Artifacts/Audit - FusionModel.txt` and calibrator, score 22-feature vectors, and return `(risk_score, causal_stratum, shap_contributions)`. | High | Equivalence check against Phase 1 OOF/held-out model predictions | **Open** |

#### 3.1.4 Phase 4 — Unified Single-Pair CLI & Manuscript Artifacts

| ID | Phase | Requirement | Priority | Verification Method | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FR-12** | **Phase 4** | `Utilities/CLI.py` `Main()` (`[project.scripts]` `casde = "Utilities.CLI:Main"`) shall expose `uv run casde audit-release --prev <path> --curr <path> --meta <json>` wiring `ArchiveGuard` $\to$ `DeltaExtractor` $\to$ `AuthorityExtractor` $\to$ `InferenceRuntime`. | High | `Tests.Phase4()` end-to-end CLI execution on sample release pairs | **Open** |

```mermaid
%%{init: {"theme":"neutral","themeVariables":{"fontFamily":"Helvetica, Arial, sans-serif","fontSize":"15px"}}}%%
stateDiagram-v2
  direction LR
  state "Phase 1: Finalize" as Finalize
  state "Phase 1: Falsify" as Falsify
  state "Phases 2–4: Single-Pair CLI" as SingleAudit
  [*] --> Finalize : uv run python Audit.py
  Finalize --> Failed : missing Stage 5 or leakage error
  Finalize --> Falsify : Audit - Corpus.parquet written
  Falsify --> Failed : split leakage or inner-CV error
  Falsify --> [*] : exit 0 (OOF, Metrics, SHAP saved)
  [*] --> SingleAudit : uv run casde audit-release
  SingleAudit --> Failed : invalid archive or schema error
  SingleAudit --> [*] : exit 0 (JSON/CLI report)
  Failed --> [*] : exit 2
```

*Diagram 3: Consolidated Phase 1 pipeline and Phase 4 CLI execution states.*

### 3.2 External Interface Requirements

| ID | Interface | Phase | Specification | Status |
| :--- | :--- | :--- | :--- | :--- |
| **UI-01** | Batch CLI | **Phase 1** | `uv run python Audit.py` — consolidated batch pipeline executing `Finalize()` followed by `Falsify()` | **Closed** |
| **UI-02** | Audit CLI | **Phase 4** | `uv run casde audit-release` — single release-pair auditing CLI (`--prev`, `--curr`, `--meta`, `--format`), entry point `Utilities.CLI:Main` registered in `pyproject.toml [project.scripts]` | **Open** |
| **IF-01** | Input artifacts | **Phase 1–4** | Immutable upstream files in `Data/Sources/` (`DataDog - NpmManifest.json`, `DataDog - PyPI Manifest.json`, `Draz - PrimaryPairs.csv`, `OSV - NpmAll.zip`, `OSV - PyPIAll.zip`), `Data/Archives/Stage 5 - CleanCorpus.parquet`, and local `.tar.gz`/`.tgz`/`.whl` pairs | **Closed** |
| **IF-02** | Output artifacts | **Phase 1** | Four deterministic files in `Data/Artifacts/`: `Audit - Corpus.parquet` ($1,452,497$ bytes), `Audit - OOFPredictions.parquet` ($334,235$ bytes), `Audit - FalsificationMetrics.csv` ($5,318$ bytes), and `Audit - ShapImportance.csv` ($1,758$ bytes) | **Closed** |

### 3.3 Non-Functional Requirements

| ID | Phase | Requirement | Target / Constraint | Verification Method | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **NFR-01** | **Phase 1** | Peak resident memory (RSS) during full `Audit.py` execution | $\le 1.5\text{ GB}$ ($322.05\text{ MB}$ peak measured) | Memory profiler / OS RSS monitor | **Closed** |
| **NFR-02** | **Phase 1** | Full `Audit.py` (`Finalize()` + `Falsify()`) runtime on CPU | $\le 10\text{ minutes}$ | End-to-end Timer log | **Closed** |
| **NFR-03** | **Phase 1** | Bitwise deterministic reproducibility of `Data/Artifacts/Audit - *` | Exact byte-identical SHA-256 digests across repeated runs | Two consecutive runs verified against Appendix B hashes | **Closed** |
| **NFR-04** | **Phase 3A** | Static safety guarantee for archive inspection | Zero execution, import, or `eval` of package archive contents | AST/code review + canary `setup.py` trap fixture | **Open** |
| **NFR-05** | **Phase 4** | Single release-pair audit latency (`casde audit-release`) on reference host | $\le 1.5\text{ s}$ median across 100 release pairs | Wall-clock benchmark timer | **Open** |
| **NFR-06** | **Phase 4** | Offline execution guarantee | $0$ outbound network packets during `Audit.py` or `casde audit-release` | Network interface monitor during test run | **Open** |

---

## 4. Causal Falsification Protocol & Verified Phase 1 Results

### 4.1 Experimental Flow & $2\times 2$ Matrix Definition

```mermaid
%%{init: {"theme":"neutral","themeVariables":{"fontFamily":"Helvetica, Arial, sans-serif","fontSize":"15px"}}}%%
flowchart LR
  classDef A fill:#e8f1fa,stroke:#2b6cb0,stroke-width:1.5px,color:#1a202c
  classDef B fill:#edf7ed,stroke:#2f855a,stroke-width:1.5px,color:#1a202c
  classDef C fill:#fefcbf,stroke:#b7791f,stroke-width:1.5px,color:#1a202c
  classDef D fill:#f7fafc,stroke:#4a5568,stroke-width:1.5px,color:#1a202c

  C0["Data/Artifacts/Audit - Corpus.parquet<br/>17,881 rows · 6,053 pkgs<br/>(1,580 pos / 16,301 neg)"]:::A
  S1["Package-Grouped OOF CV &<br/>Temporal Held-Out Split<br/>(zero pkg_group overlap)"]:::B
  M1["Auth-Only GBDT<br/>(auth_* features)"]:::C
  M2["Delta-Only GBDT<br/>(log1p net_* + ih_* + semver_code)"]:::C
  M3["Joint Fusion GBDT<br/>(All 22 features)"]:::C
  OUT["Data/Artifacts/Audit - *<br/>• Audit - OOFPredictions.parquet<br/>• Audit - FalsificationMetrics.csv<br/>• Audit - ShapImportance.csv"]:::D

  C0 --> S1
  S1 --> M1
  S1 --> M2
  S1 --> M3
  M1 --> OUT
  M2 --> OUT
  M3 --> OUT
```

*Diagram 4: Consolidated $2\times 2$ causal evaluation flow in `Audit.py` `Falsify()` (Phase 1).*

| Cell | Release-Authority Signal ($v_{n-1} \to v_n$) | Transitive Capability Delta ($v_{n-1} \to v_n$) | Evidence Tier & Role |
| :--- | :--- | :--- | :--- |
| **Cell 1** | **Broken** (OIDC/provenance dropped, missing `gitHead`, or publisher jump) | **Present** (new 1-hop dependency or lifecycle hook adding execution/network/fs sinks) | **Primary Natural Evidence** (shadow-injection & token-bypass compromises) |
| **Cell 2** | **Preserved** (feature-space holdout preserving continuous release-authority vector) | **Present** (injected malicious transitive dependency with install-time sinks) | **Secondary Natural Stratum** (small-sample diagnostic; tests Fusion behavior when both provenance and capability delta are present) |
| **Cell 3** | **Broken** (token hijack / registry bypass without CI provenance) | **Absent** (direct source edit only, zero dependency delta) | **Secondary Natural Stress Test** (direct token-hijack compromises + maintainer-rotation controls) |
| **Cell 4** | **Preserved** (continuous publisher, valid `gitHead`, intact CI workflow path) | **Absent** (no new transitive dependencies; direct source-level payload modification) | **Primary Natural Evidence** (repo/CI compromises vs. within-package major-refactor controls) |

### 4.2 Corpus Composition (`Audit - Corpus.parquet`)
- **Total Verified Rows:** $17,881$ ($1,580$ malicious / $16,301$ benign) across $6,053$ unique package groups (`pkg_group`) after dropping $606$ Draz rows in `Audit.py` `Finalize()`.
- **Leakage Safeguards:** Zero package overlap between OOF training folds and held-out test splits; `net_obfuscation` excluded prior to finalization; heavy-tailed count features (`net_*`) stabilized via $\log(1 + x)$.

### 4.3 Verified Conditional Performance & Confidence Intervals
The table below records the deterministic out-of-fold (OOF) and held-out evaluation metrics generated by Phase 1 (`Audit.py` `Falsify()`) and stored in `Data/Artifacts/Audit - FalsificationMetrics.csv`:

| Split & Cohort | Auth-Only ROC-AUC | Delta-Only ROC-AUC | Fusion ROC-AUC | Fusion PR-AUC |
| :--- | :--- | :--- | :--- | :--- |
| **OOF Global** | 0.730 [0.696, 0.759] | 0.702 [0.669, 0.732] | **0.888 [0.861, 0.913]** | 0.660 |
| **OOF Broken Provenance** | 0.733 [0.696, 0.767] | 0.726 [0.685, 0.768] | **0.918 [0.895, 0.942]** | 0.690 |
| **OOF Preserved Provenance** | 0.672 [0.626, 0.720] | 0.689 [0.636, 0.742] | **0.825 [0.775, 0.874]** | 0.380 |
| **OOF Short-History ($\le 2$)** | 0.769 [0.715, 0.820] | 0.657 [0.593, 0.716] | **0.869 [0.824, 0.904]** | 0.845 |
| **OOF Established ($\ge 5$)** | 0.679 [0.617, 0.738] | 0.720 [0.665, 0.783] | **0.841 [0.783, 0.905]** | 0.496 |
| **OOF Excl. @yeaft** | 0.729 [0.697, 0.762] | 0.702 [0.668, 0.734] | **0.887 [0.859, 0.914]** | 0.658 |
| **OOF Cell 1** | 0.724 [0.677, 0.769] | 0.744 [0.696, 0.789] | **0.920 [0.892, 0.945]** | 0.793 |
| **OOF Cell 2** | 0.698 [0.619, 0.769] | 0.786 [0.705, 0.856] | **0.887 [0.826, 0.933]** | 0.526 |
| **OOF Cell 3** | 0.750 [0.702, 0.793] | 0.650 [0.578, 0.720] | **0.837 [0.789, 0.884]** | 0.182 |
| **OOF Cell 4** | 0.673 [0.619, 0.728] | 0.641 [0.578, 0.707] | **0.770 [0.696, 0.830]** | 0.154 |
| **Held-Out Global** | 0.855 [0.792, 0.916] | 0.857 [0.792, 0.915] | **0.898 [0.842, 0.944]** | 0.613 |
| **Held-Out Broken Prov** | 0.844 [0.763, 0.915] | 0.848 [0.780, 0.917] | **0.909 [0.848, 0.959]** | 0.625 |
| **Held-Out Preserved Prov** | 0.819 [0.706, 0.914] | 0.836 [0.708, 0.932] | **0.872 [0.773, 0.944]** | 0.454 |

### 4.4 Falsification Verdict
1. **Complementary Signal Gain:** Joint Fusion achieves $0.888\ [0.861, 0.913]$ OOF ROC-AUC ($0.898\ [0.842, 0.944]$ Held-Out), substantially outperforming both Auth-Only ($0.730$) and Delta-Only ($0.702$) globally and across every $2\times 2$ stratum.
2. **Preserved-Provenance Attenuation:** When release authority is preserved (Cell 4), Fusion ROC-AUC attenuates from $0.920$ (Cell 1) to $0.770\ [0.696, 0.830]$ (and PR-AUC drops from $0.793$ to $0.154$), confirming that while structural capability deltas retain standalone discriminative signal ($0.641$), broken release authority accounts for a substantial portion of peak detection precision.

### 4.5 Sensitivity & Robustness Checks
Fixed-iteration counts were pre-registered *a priori* at `30 / 30 / 100` (Auth-Only / Delta-Only / Joint Fusion, approximately $2\times$ the median inner-CV early-stopping iteration counts `10 / 5 / 75` rounded up) to evaluate model robustness without early-stopping variance. Excluding the top-10 highest-volume malicious packages from Cell 4 (`Sensitivity: Cell 4 (excl. top-10)`) increases Joint Fusion ROC-AUC from $0.770$ to $0.793$, confirming that preserved-provenance detection is not driven by single-package clustering.

| Sensitivity Check | Auth-Only ROC-AUC | Delta-Only ROC-AUC | Fusion ROC-AUC |
| :--- | :--- | :--- | :--- |
| **Cell 4 (`consecutive=1` strict adjacency)** | 0.695 [0.643, 0.749] | 0.649 [0.588, 0.711] | **0.788 [0.725, 0.844]** |
| **Cell 4 (excl. top-10 malicious packages)** | 0.672 [0.614, 0.728] | 0.638 [0.567, 0.706] | **0.793 [0.726, 0.854]** |
| **Fixed-Iteration GBDT (`30 / 30 / 100`, no early stopping)** | 0.796 [0.764, 0.827] | 0.823 [0.787, 0.853] | **0.880 [0.851, 0.906]** |

---

## Appendices

### Appendix A: Resource & Budget Summary

| Resource | Specification / Source |
| :--- | :--- |
| **Compute Hardware** | AMD Ryzen 7 8840HS, 16 GB RAM, NVMe SSD |
| **Software & Tooling** | Python 3.14, `uv`, `polars`, `lightgbm`, `shap`, `tree-sitter` |
| **Upstream Datasets** | DataDog (Apache-2.0), OSV.dev (CC-BY-4.0), Draz (MIT), npm/PyPI APIs |

### Appendix B: Verified Phase 1 Artifact Inventory & SHA-256 Checksums

| Artifact | SHA-256 | Size (bytes) |
| :--- | :--- | :--- |
| `Data/Artifacts/Audit - Corpus.parquet` | `0F9CB299914496537CE1C44854170AF9D8288FD43B9BC623FA3C09221F0E47C1` | 1,452,497 |
| `Data/Artifacts/Audit - OOFPredictions.parquet` | `9479D055DD669967C89E818F87B7E98B839050893FC000734CCD548EE74588F0` | 334,235 |
| `Data/Artifacts/Audit - FalsificationMetrics.csv` | `D679E95B010C970DD3A28D1D75B2D269D0BD637A17D4CAB4817E6AEFBF23A1B7` | 5,318 |
| `Data/Artifacts/Audit - ShapImportance.csv` | `4A384623C656F391EC31D10F0EF7E7E71151AD0958BA5E98AD1D8FADEDE2E1C3` | 1,758 |

### Appendix C: Sequential Phase Schedule (16 Weeks: December 2026 – March 2027)

| Phase | Weeks | Focus & Deliverables | Exit Gate | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 1** | 1–6 | `Initialize.ps1`, `Utilities/__init__.py`, `Audit.py`, `Extractors.py` skeleton, `Tests.py` (`Phase1`–`Phase4`), `Fixtures/`, SRS/SDD/Study | `FR-01`–`FR-06`, `UI-01`, `NFR-01`–`NFR-03` Closed | **Closed** |
| **Phase 2 (2A / 2B)** | 7–9 | `DeltaExtractor._ExtractNpm()` (Shivam), `DeltaExtractor._ExtractPypi()` (Aditya), 14-fixture suite, live equivalence | `FR-07` ($30+$ npm / $10+$ PyPI pairs) | **Open** |
| **Phase 3 (3A / 3B)** | 10–12 | `ArchiveGuard` + `AuthorityExtractor` in `Extractors.py` (Soumajit) and `InferenceRuntime` in `Inference.py` (Soumaditya) | `FR-09`–`FR-11`, `NFR-04` | **Open** |
| **Phase 4** | 13–16 | `Utilities/CLI.py`, `pyproject.toml [project.scripts]` `casde`, latency/RSS profiling, IEEE/ACM manuscript (Saumil) | `FR-12`, `UI-02`, `NFR-05`–`NFR-06` | **Open** |

### Appendix D: Risk Register & Mitigations

| ID | Risk | Probability | Impact | Mitigation / Mandatory Action |
| :--- | :--- | :--- | :--- | :--- |
| **R-01** | Natural Cell 4 (preserved-provenance repo/CI compromises) exhibits low precision (0.154 PR-AUC) and attenuated ROC-AUC (0.770) | Medium | Medium | Do not fabricate provenance in Phase 1 (`Audit.py` `Finalize()`). Report exact `Audit.py` `Falsify()` conditional CIs (`[0.696, 0.830]`), `consecutive=1` sensitivity (`0.788 [0.725, 0.844]`), and top-10 package exclusion sensitivity (`0.793 [0.726, 0.854]`) honestly as empirical findings. |
| **R-02** | Selection bias in DataDog corpus toward GuardDog-detectable static patterns | High | High | Drop Draz rows in Phase 1 (`Audit.py` `Finalize()`), exclude `net_obfuscation` from `Audit - Corpus.parquet`, and evaluate strictly on single-pipeline expansion rows (`osv_mal`, `benign_registry`). |
| **R-03** | Incomplete `gitHead` or attestation fields on legacy pre-2024 npm/PyPI releases | Medium | Medium | Encode predecessor-relative provenance drops (`auth_*`) consistently across Phase 1 and Phase 3A, and report cohort stratification (`Short-History <= 2` vs. `Established >= 5`). |
| **R-04** | Tarball extraction memory spike on large monorepo packages | Low | Medium | Stream archive members selectively (`package.json`, `pyproject.toml`, `setup.py`, and AST-targeted entry files) in Phase 3A (`ArchiveGuard`) to stay strictly under $1.5\text{ GB}$ RAM ($322.05\text{ MB}$ peak measured in Phase 1). |

### Appendix E: Acceptance Criteria & Traceability (Ordered by Phase)

| Test | Phase | Acceptance Criterion | Requirements | Status |
| :--- | :--- | :--- | :--- | :--- |
| **AT-01** | **Phase 1** | `Initialize.ps1` boots `uv` environment (`uv.lock`); `Audit.py` (`Finalize()` + `Falsify()`) produces leak-free $17,881$-row corpus ($6,053$ packages) and reproduces all four Appendix B SHA-256 digests under $1.5\text{ GB}$ RAM ($322.05\text{ MB}$ measured). | `FR-01`–`FR-06`, `UI-01`, `NFR-01`–`NFR-03` | **Closed** |
| **AT-02** | **Phase 2A & 2B** | `DeltaExtractor._ExtractNpm()` and `._ExtractPypi()` pass all 14 fixtures and 100-pair equivalence ($30+$ npm, $10+$ PyPI). `python Tests.py` (`Tests.Phase2`) passes. | `FR-07` | **Open** |
| **AT-03** | **Phase 3A & 3B** | `ArchiveGuard.ReadMembers()` passes ZipSlip/TarSlip and `setup.py` canary tests. `AuthorityExtractor.Extract()` and `InferenceRuntime.ScoreAndExplain()` match Phase 1 feature vectors and LightGBM/SHAP outputs. `python Tests.py` (`Tests.Phase3`) passes. | `FR-09`–`FR-11`, `NFR-04` | **Open** |
| **AT-04** | **Phase 4** | `uv run casde audit-release` executes offline ($0$ packets) in $\le 1.5\text{ s}$ median across 100 pairs and generates manuscript tables and SHAP figures. `python Tests.py` (`Tests.Phase4`) passes. | `FR-12`, `UI-02`, `NFR-05`–`NFR-06` | **Open** |

### Appendix F: Open Items

| ID | Phase | Item | Target Gate |
| :--- | :--- | :--- | :--- |
| **OI-1** | **Phase 4** | Final project acronym: **CASDE** (collision-checked; no supply-chain security tool or ACM/IEEE security paper uses this acronym) | **Closed 2026-12-11** |
| **OI-2** | **Phase 4** | Single-pair CLI (`uv run casde audit-release`) median latency benchmark across 100 release pairs | Week 14 |
| **OI-3** | **Phase 4** | Camera-ready IEEE/ACM LaTeX manuscript tables generated directly from `Data/Artifacts/Audit - FalsificationMetrics.csv` | Week 15 |

**Document Status:** LOCKED (Version 1.2.1 — Consolidated 6-file structure, single-phase ownership, hash-verified).