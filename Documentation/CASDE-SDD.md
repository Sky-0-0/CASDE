# Software Design Description
## CASDE — Local-First Causal Audit & Feature-Decomposition Pipeline for Open-Source Supply-Chain Release Signals

| Field | Detail |
| :--- | :--- |
| **Document ID** | `CASDE-SDD-001` |
| **Version** | `1.1.0` |
| **Baseline Reference** | `CASDE-SRS-001` (`Version 1.2.1`) |
| **Status** | `LOCKED — Phase 1 Closed; Consolidated File Structure` |
| **Faculty** | Prof. Kumar Devadutta |
| **Date** | December 11, 2026 |

---

## 1. Introduction

### 1.1 Purpose
This Software Design Description (SDD) specifies the internal software architecture, phase-ordered module decomposition, component interfaces, data schemas, and algorithmic control flows of **CASDE** (`Audit.py` and `casde audit-release`). It translates the phase-ordered requirements in `CASDE-SRS-001` (`Version 1.2.1`) into concrete implementation blueprints without duplicating project management schedules, financial budgets, or risk registers.

### 1.2 Scope
This design covers the complete offline software system executing locally on a single workstation across a consolidated 6-file, 5-class repository (`Audit.py`, `Extractors.py`, `Inference.py`, `Utilities/__init__.py`, `Utilities/CLI.py`, `Tests.py`) spanning four sequential delivery phases (`Phase 1` $\to$ `Phase 4`):
1. **Phase 1 (Closed) — Environment Bootstrap, Shared Config & Consolidated Audit Engine:** Offline `uv` virtual environment setup (`Initialize.ps1`, `pyproject.toml`), Stage 1–5 corpus curation, shared feature configuration (`Utilities.Configuration["Audit"]`), `Audit.py` (`Auditor.Finalize()` and `Auditor.Falsify()`), and `Tests.py` (`Tests.Phase1`–`Phase4`).
2. **Phase 2 (Open — Phase 2A & Phase 2B) — Transitive Capability-Delta Extractors:** Single-pair JavaScript/npm (`DeltaExtractor._ExtractNpm()`) and Python/PyPI (`DeltaExtractor._ExtractPypi()`) manifest and Tree-sitter AST sink extractors in `Extractors.py`.
3. **Phase 3 (Open — Phase 3A & Phase 3B) — Static Archive Sandbox, Authority Extractor & Inference Runtime:** In-memory archive guard (`ArchiveGuard` in `Extractors.py`), predecessor-relative release-authority extractor (`AuthorityExtractor` in `Extractors.py`), and serialized LightGBM + TreeSHAP scoring runtime (`InferenceRuntime` in `Inference.py`).
4. **Phase 4 (Open) — Single-Pair Command-Line Auditing Interface:** Offline CLI (`uv run casde audit-release` via `Utilities.CLI:Main`) emitting structured JSON/CLI risk and SHAP attribution reports.

### 1.3 Definitions and Acronyms

| Term / Acronym | Definition |
| :--- | :--- |
| **AST** | Abstract Syntax Tree generated deterministically via `tree-sitter` C bindings (`tree-sitter-python`, `tree-sitter-javascript`). |
| **CASDE** | Causal Audit of Supply-chain Delta Evidence — the system name. |
| **GBDT** | Gradient-Boosted Decision Trees (`LightGBM`). |
| **OOF** | Out-of-Fold validation predictions generated under package-grouped cross-validation (`StratifiedGroupKFold`). |
| **RSS** | Resident Set Size (peak process memory footprint). |
| **SHAP** | SHapley Additive exPlanations (`TreeExplainer` / `pred_contrib=True`). |

### 1.4 References

| Ref ID | Document / Citation | Identifier / Source |
| :--- | :--- | :--- |
| **REF-01** | `CASDE-SRS-001` (`Version 1.2.1`) — *Software Requirements Specification* | Project Baseline |
| **REF-02** | ISO/IEC/IEEE 1016:2009 — *Systems and software engineering — Software design descriptions* | Standard |
| **REF-03** | Santos-Grueiro, I. (2026). *On Good Authority: Release-Authority Measurement for Registry-Mediated Package Ecosystems* | `arXiv:2606.22593` |

---

## 2. System Architecture & Phase Decomposition

### 2.1 Architectural Style & Design Principles
**CASDE** follows a **Deterministic Offline Batch-and-CLI Pipeline** pattern governed by four architectural invariants:
1. **Zero-Execution Static Isolation:** Archive bytes (`.tar.gz`, `.tgz`, `.whl`) are read exclusively via in-memory stream buffers (`io.BytesIO` + `tarfile`/`zipfile`). No archive member is ever extracted to disk, imported, or executed.
2. **Three-Tier Storage Separation:** Immutable upstream manifests reside in `Data/Sources/`, intermediate ETL stages reside in `Data/Archives/`, and deterministic audit outputs reside in `Data/Artifacts/`, configured centrally in `Utilities.Configuration["FS"]`.
3. **Package-Disjoint Leakage Prevention:** Every split, cross-validation fold, early-stopping partition, and bootstrap resample enforces grouping on `pkg_group` sorted deterministically prior to indexing.
4. **Shared Feature Configuration Kernel (`Utilities.Configuration["Audit"]`):** Both Phase 1 batch evaluation (`Audit.py`) and Phases 2–4 single-pair CLI inference (`uv run casde audit-release`) read the canonical feature tuples (`AuthCols`, `DeltaCols`) and $2\times 2$ stratum definitions directly from `Utilities.Configuration["Audit"]` and apply identical $\log(1 + x)$ scaling to eliminate training-serving skew.

### 2.2 High-Level Component Diagram

```mermaid
%%{init: {"theme":"neutral","themeVariables":{"fontFamily":"Helvetica, Arial, sans-serif","fontSize":"15px"}}}%%
flowchart TB
  classDef A fill:#e8f1fa,stroke:#2b6cb0,stroke-width:1.5px,color:#1a202c
  classDef B fill:#edf7ed,stroke:#2f855a,stroke-width:1.5px,color:#1a202c
  classDef C fill:#fefcbf,stroke:#b7791f,stroke-width:1.5px,color:#1a202c
  classDef D fill:#f7fafc,stroke:#4a5568,stroke-width:1.5px,color:#1a202c

  subgraph Phase1 ["Phase 1: Environment, Shared Config & Consolidated Audit Engine (Closed)"]
    direction LR
    ENV["Initialize.ps1 + pyproject.toml<br/>(uv offline environment)"]:::C
    CFG["Utilities/__init__.py · Configuration['Audit']<br/>(AuthCols, DeltaCols, Strata)"]:::C
    F1["Audit.py · Auditor.Finalize()<br/>(Drop Draz, log1p)"]:::C
    F2["Audit.py · Auditor.Falsify()<br/>(GroupKFold OOF, Held-Out, 2×2 CIs, SHAP)"]:::C
    ENV --> CFG --> F1 --> F2
  end

  subgraph Phase23 ["Phases 2–3: Consolidated Extractors & Inference (Open)"]
    direction LR
    EX["Extractors.py<br/>ArchiveGuard · DeltaExtractor · AuthorityExtractor"]:::B
    INF["Inference.py<br/>InferenceRuntime.ScoreAndExplain()"]:::B
  end

  subgraph Phase4 ["Phase 4: Single-Pair CLI (Open)"]
    C1["Utilities/CLI.py · casde audit-release<br/>(Utilities.CLI:Main --prev --curr --meta)"]:::D
  end

  CFG -.->|"Shared Schema"| EX
  CFG -.->|"Shared Schema"| INF
  F2 -->|"Serialized Booster + TreeExplainer"| INF
  EX --> C1
  INF --> C1
```

*Diagram 1: Phase-ordered consolidated software architecture and component dependencies.*

### 2.3 Phase-to-Module Traceability Matrix

| Module / Component | Owner | Phase | File / Entry Point | Satisfied SRS Requirements | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Environment Bootstrap | **Member A** | **Phase 1** | `Initialize.ps1`, `pyproject.toml`, `uv.lock` | `FR-01` | **Closed** |
| Shared Config & Feature Contract | **Member A** | **Phase 1–4** | `Utilities/__init__.py` (`Configuration["FS"]`, `Configuration["Audit"]`) | `FR-03`, `FR-07`–`FR-11` | **Closed** |
| Auditor (`Finalize` & `Falsify`) | **Member A** | **Phase 1** | `Audit.py` (`uv run python Audit.py`) | `FR-02`–`FR-06`, `UI-01`, `IF-01`, `IF-02`, `NFR-01`–`NFR-03` | **Closed** |
| Verification Harness (`Tests`) | **Member A** | **Phase 1–4** | `Tests.py` (`Tests.Phase1`–`Phase4`, `pytest`) | `FR-01`–`FR-12` | **Closed** |
| `DeltaExtractor` (`Extract`) | **Members B & C** | **Phase 2A / 2B** | `Extractors.py` (`_ExtractNpm`, `_ExtractPypi`, `_CountSinks`) | `FR-07` | **Open** |
| `ArchiveGuard` & `AuthorityExtractor` | **Member D** | **Phase 3A** | `Extractors.py` (`ReadMembersUnsafe`, `ReadMembers`, `Extract`) | `FR-09`, `FR-10`, `NFR-04` | **Open** |
| `InferenceRuntime` (`ScoreAndExplain`) | **Member E** | **Phase 3B** | `Inference.py` (`ScoreAndExplain`) | `FR-11` | **Open** |
| `AuditCLI` (`casde audit-release`) | **Member F** | **Phase 4** | `Utilities/CLI.py` (`Main`, `uv run casde audit-release`) | `FR-12`, `UI-02`, `NFR-05`, `NFR-06` | **Open** |

---

## 3. Detailed Component Design (Ordered Sequentially by Phase)

### 3.1 Phase 1 — Consolidated Audit Engine (`Audit.py`) [Status: Closed]
`Audit.py` (`Auditor` class) encapsulates the reproducible ML and statistical audit pipeline in two sequential methods executed inside the `uv` environment provisioned by `Initialize.ps1` (`FR-01`), loading paths and feature tuples from `Utilities.Configuration`:

#### 3.1.1 `Auditor.Finalize()` (`FR-02`, `FR-03`)

```mermaid
%%{init: {"theme":"neutral","themeVariables":{"fontFamily":"Helvetica, Arial, sans-serif","fontSize":"15px"}}}%%
flowchart LR
  classDef A fill:#e8f1fa,stroke:#2b6cb0,stroke-width:1.5px,color:#1a202c
  classDef B fill:#edf7ed,stroke:#2f855a,stroke-width:1.5px,color:#1a202c
  classDef C fill:#fefcbf,stroke:#b7791f,stroke-width:1.5px,color:#1a202c

  IN["Data/Archives/<br/>Stage 5 - CleanCorpus.parquet<br/>(18,487 rows)"]:::A --> F1["Filter origin in<br/>{osv_mal, benign_registry}<br/>(Drop 606 Draz rows)"]:::B
  F1 --> F2["Assert net_obfuscation absent<br/>Apply log1p to 6 net_* cols"]:::B
  F2 --> OUT["Data/Artifacts/<br/>Audit - Corpus.parquet<br/>(17,881 rows · 6,053 pkgs)"]:::C
```

*Diagram 2: Phase 1 `Auditor.Finalize()` deterministic transformation pipeline.*

1. **Source Filtering (`FR-02`):** Loads `Data/Archives/Stage 5 - CleanCorpus.parquet` ($18,487$ rows), drops all $606$ legacy Draz rows (`origin == "draz"`), and retains $17,881$ single-pipeline rows ($1,580$ `osv_mal`, $16,301$ `benign_registry`) across $6,053$ unique `pkg_group` identifiers.
2. **Leakage & Scale Sanitization (`FR-03`):** Asserts `net_obfuscation` is absent, applies $x' = \ln(1 + x)$ (`polars.Expr.log1p`) to the six heavy-tailed `net_*` count columns (`Configuration["Audit"]["DeltaCols"][:6]`: `net_net_http`, `net_subprocess_exec`, `net_env_cred_access`, `net_filesystem`, `net_encoded_blob`, `net_install_hook`), and leaves binary `ih_*`, `auth_*`, and `semver_code` features untransformed.
3. **Persistence (`IF-02`, `NFR-03`):** Writes `Data/Artifacts/Audit - Corpus.parquet` ($1,452,497$ bytes; SHA-256 `0F9CB299…`).

#### 3.1.2 `Auditor.Falsify()` (`FR-04`, `FR-05`, `FR-06`)
1. **Package-Disjoint Splitting (`FR-04`):** Partitions the $6,053$ unique `pkg_group` clusters into a 70% OOF cross-validation pool ($12,773$ rows across $4,322$ unique `pkg_groups`; $252$ malicious / $4,070$ benign packages) and a temporally ordered 30% held-out evaluation split ($5,108$ rows across $1,731$ unique `pkg_groups`), enforcing zero `pkg_group` overlap (`len(train_pkgs & test_pkgs) == 0`).
2. **Unimodal vs. Joint Fusion Training (`FR-05`):** Trains three LightGBM classifiers (Auth-Only on 8 `AuthCols`, Delta-Only on 14 `DeltaCols`, and Joint Fusion on all 22 `FusionCols`) under 5-fold `StratifiedGroupKFold` with nested inner-fold early stopping and isotonic probability calibration, persisting `Data/Artifacts/Audit - OOFPredictions.parquet` ($334,235$ bytes; SHA-256 `9479D055…`).
3. **Conditional $2\times 2$ Metrics & TreeSHAP (`FR-06`):** Computes stratified ROC-AUC, PR-AUC, deterministic 1,000-iteration package-grouped bootstrap 95% confidence intervals (sorting by `pkg_group` before resampling), McNemar paired tests, Cell 4 sensitivity checks (`consecutive=1`, top-10 malicious package exclusion, fixed-iteration `30 / 30 / 100`), and mean absolute `TreeExplainer` SHAP attributions, writing `Data/Artifacts/Audit - FalsificationMetrics.csv` ($5,318$ bytes; SHA-256 `D679E95B…`) and `Data/Artifacts/Audit - ShapImportance.csv` ($1,758$ bytes; SHA-256 `4A384623…`).

### 3.2 Phase 2 — Single-Pair Capability-Delta Extractor (`Extractors.py` $\to$ `DeltaExtractor`) [Status: Open]
`DeltaExtractor.Extract(PREV, CURR, META)` accepts in-memory member byte maps (`PREV: dict[str, bytes]`, `CURR: dict[str, bytes]`) produced by `ArchiveGuard` and dispatches on `META["ecosystem"]` to return the exact 14 `Configuration["Audit"]["DeltaCols"]` features (`FR-07`):
1. **JavaScript / npm (Phase 2A — `DeltaExtractor._ExtractNpm(PREV, CURR, META)`):**
   - Parses `package.json` in $v_{n-1}$ and $v_n$ via `orjson` to detect manifest byte mutations (`ih_manifest_changed`), added script entries (`ih_scripts_added`), new lifecycle hooks (`preinstall`, `install`, `postinstall`, `prepare` $\to$ `ih_install_hook_added`), hook command execution/network indicators (`ih_hook_has_exec`, `ih_hook_has_network`), newly added 1-hop dependencies (`ih_deps_added`), and semantic version jump magnitude (`semver_code`).
   - Parses JS/TS source files (`.js`, `.mjs`, `.cjs`, `.ts`) via `tree-sitter-javascript` (`_CountSinks(SRC, "js")`) to compute clamped non-negative net sink count deltas $\Delta_k = \max(0, c_k(v_n) - c_k(v_{n-1}))$ across `net_net_http`, `net_subprocess_exec`, `net_env_cred_access`, `net_filesystem`, `net_encoded_blob`, and `net_install_hook`.
2. **Python / PyPI (Phase 2B — `DeltaExtractor._ExtractPypi(PREV, CURR, META)`):**
   - Parses `pyproject.toml`, `setup.py`, and `setup.cfg` across $(v_{n-1}, v_n)$ to detect build-backend/manifest mutations (`ih_manifest_changed`), `setup.py` modifications (`ih_setup_changed`), custom `cmdclass` install hooks (`ih_install_hook_added`), and new dependencies / `install_requires` edges (`ih_deps_added`).
   - Parses Python source files (`.py`) via `tree-sitter-python` (`_CountSinks(SRC, "py")`) to compute net sink count deltas across the identical 6 `net_*` capability categories plus `semver_code`.

### 3.3 Phase 3 — Archive Sandbox, Control-Plane Extractor & Inference Runtime (`Phase 3A` & `3B`) [Status: Open]
1. **`ArchiveGuard` (Phase 3A — `Extractors.py`, `FR-09`, `NFR-04`):**
   - Implements `ReadMembersUnsafe(RAW, ECO)` (Phase 1/2 equivalence reader with 512 KB per-member cap) and `ReadMembers(RAW, ECO)` (hardened Phase 3A reader).
   - `ReadMembers` inspects `.tar.gz`, `.tgz`, and `.whl` archives strictly in memory (`io.BytesIO`), rejecting members whose normalized `PurePosixPath` contains `..` or begins with `/` (TarSlip / ZipSlip prevention), skipping symlinks/devices, and enforcing a 10 MB per-member cap (`10_485_760` bytes) with zero disk writes.
2. **`AuthorityExtractor` (Phase 3A — `Extractors.py`, `FR-10`):**
   - `AuthorityExtractor.Extract(META)` parses normalized registry metadata JSON for $(v_{n-1}, v_n)$ to compute the 8 predecessor-relative `Configuration["Audit"]["AuthCols"]` features (`has_gh_before`, `has_gh_after`, `gh_changed_3state`, `pub_changed_3state`, `attestation_before`, `attestation_after`, `release_gap_hours`, `is_pypi`) without fabricating cryptographic signatures.
3. **`InferenceRuntime` (Phase 3B — `Inference.py`, `FR-11`):**
   - `InferenceRuntime.ScoreAndExplain(FEATS)` loads the serialized Phase 1 Joint Fusion LightGBM booster (`Data/Artifacts/Audit - FusionModel.txt`) and isotonic calibrator, applies $\log(1 + x)$ scaling to `DeltaCols[:6]`, and invokes `shap.TreeExplainer` to return `(risk_score, causal_stratum, shap_contributions)`.

### 3.4 Phase 4 — Single-Pair Inference CLI (`Utilities/CLI.py` $\to$ `Main`) [Status: Open]

```mermaid
%%{init: {"theme":"neutral","themeVariables":{"fontFamily":"Helvetica, Arial, sans-serif","fontSize":"15px"}}}%%
sequenceDiagram
  actor User as Analyst / CI Runner
  participant CLI as Phase 4: casde audit-release (Utilities/CLI.py:Main)
  participant Guard as Phase 3A: ArchiveGuard
  participant Ext as Phase 2 & 3A: Extractors
  participant Inf as Phase 3B: InferenceRuntime

  User->>CLI: uv run casde audit-release --prev v1.tgz --curr v2.tgz --meta meta.json
  CLI->>Guard: ReadMembers(v1.tgz), ReadMembers(v2.tgz)
  Guard-->>CLI: sanitized member byte maps (zero disk write)
  CLI->>Ext: DeltaExtractor.Extract(prev, curr, meta) + AuthorityExtractor.Extract(meta)
  Ext-->>CLI: 22-feature vector (log1p applied to net_*)
  CLI->>Inf: InferenceRuntime.ScoreAndExplain(X)
  Inf-->>CLI: risk_score, causal_stratum, shap_contributions
  CLI-->>User: Structured JSON / CLI report (exit 0)
```

*Diagram 3: Phase 4 sequence diagram for offline single-pair CLI auditing (`uv run casde audit-release`).*

- **CLI Signature (`FR-12`, `UI-02`):** `uv run casde audit-release --prev <path> --curr <path> --meta <json> [--format json|text] [--model-dir Data/Artifacts]` registered via `casde = "Utilities.CLI:Main"` in `pyproject.toml`.
- **Latency Budget (`NFR-05`):** Targets $\le 1.5\text{ s}$ median wall-clock time on the Ryzen 7 8840HS host by streaming only manifest and entry-point members via `ArchiveGuard.ReadMembers` and loading pre-serialized booster artifacts.

---

## 4. Data Design & Artifact Schemas

### 4.1 Directory & Storage Architecture (`IF-01`, `IF-02`)

| Tier | Path | Mutability | Contents |
| :--- | :--- | :--- | :--- |
| **Tier 1** | `Data/Sources/` | Read-Only | `DataDog - NpmManifest.json`, `DataDog - PyPI Manifest.json`, `Draz - PrimaryPairs.csv`, `OSV - NpmAll.zip`, `OSV - PyPIAll.zip` |
| **Tier 2** | `Data/Archives/` | Intermediate | `Stage 1`–`Stage 4` ETL checkpoints and `Stage 5 - CleanCorpus.parquet` ($18,487$ rows) |
| **Tier 3** | `Data/Artifacts/` | Deterministic Output | `Audit - Corpus.parquet`, `Audit - OOFPredictions.parquet`, `Audit - FalsificationMetrics.csv`, `Audit - ShapImportance.csv` (Phase 1 Closed); `Audit - FusionModel.txt` (Phase 3B Open) |

### 4.2 Shared Feature Configuration Contract (`Utilities/__init__.py` $\to$ `Configuration["Audit"]`)

| Config Key | Type | Columns / Definition |
| :--- | :--- | :--- |
| `AuthCols` | `tuple[str, …]` (8) | `has_gh_before`, `has_gh_after`, `gh_changed_3state`, `pub_changed_3state`, `attestation_before`, `attestation_after`, `release_gap_hours`, `is_pypi` |
| `DeltaCols` | `tuple[str, …]` (14) | `net_net_http`, `net_subprocess_exec`, `net_env_cred_access`, `net_filesystem`, `net_encoded_blob`, `net_install_hook`, `ih_manifest_changed`, `ih_scripts_added`, `ih_install_hook_added`, `ih_deps_added`, `ih_setup_changed`, `ih_hook_has_network`, `ih_hook_has_exec`, `semver_code` |
| `Strata2x1` | `dict[int, str]` | `0: "Stratum 1: Broken Provenance (Cells 1+3)"`, `1: "Stratum 2: Preserved Provenance (Cells 2+4)"` |
| `Cells2x2` | `dict[tuple[int, int], str]` | `(0, 1): Cell 1`, `(1, 1): Cell 2`, `(0, 0): Cell 3`, `(1, 0): Cell 4` |

### 4.3 Verified Phase 1 Artifact Schemas (`IF-02`)

| Artifact | Shape | Key Columns & Types |
| :--- | :--- | :--- |
| `Data/Artifacts/Audit - Corpus.parquet` | $17,881 \times 31$ ($6,053$ `pkg_groups`) | Identifiers (`ecosystem`, `package`, `pkg_group`, `version_before`, `version_after`), `origin`, `label`, `consecutive`, `obs_versions`, `prov_int`, `delta_int`, 8 `AuthCols`, 14 `DeltaCols` (`DeltaCols[:6]` $\log(1+x)$ scaled) |
| `Data/Artifacts/Audit - OOFPredictions.parquet` | $12,773 \times 13$ ($4,322$ `pkg_groups`) | `ecosystem`, `package`, `pkg_group`, `version_before`, `version_after`, `label`, `consecutive`, `obs_versions`, `prov_int`, `delta_int`, `p_auth`, `p_delta`, `p_fusion` (all calibrated probabilities $\in [0, 1]$) |
| `Data/Artifacts/Audit - FalsificationMetrics.csv` | $16 \times 22$ | `split`, `stratum`, `n_rows`, `n_pos_pkgs`, `n_neg_pkgs`, `pkg_prior`, `auth_auc`, `auth_ci_lo`, `auth_ci_hi`, `delta_auc`, `delta_ci_lo`, `delta_ci_hi`, `fusion_auc`, `fusion_ci_lo`, `fusion_ci_hi`, `fusion_pr_auc`, `boot_dauc_f_vs_a`, `boot_p_f_vs_a`, `boot_dauc_f_vs_d`, `boot_p_f_vs_d`, `mcnemar_p_fusion_vs_auth`, `mcnemar_p_fusion_vs_delta` |
| `Data/Artifacts/Audit - ShapImportance.csv` | $22 \times 5$ | `feature`, `family`, `mean_abs_shap_global`, `mean_abs_shap_broken_prov`, `mean_abs_shap_preserved_prov` |

---

## 5. Error Handling, Determinism & Verification Controls

| Control Area | Phase | Mechanism | Failure Mode Prevented | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Split Leakage** | **Phase 1** | Hard assertion `assert not (TRPKGS & VAPKGS) and not (TRPKGS & TEPKGS) and not (VAPKGS & TEPKGS)` | Multi-version package memorization across folds (`FR-04`) | **Closed** |
| **Bootstrap Nondeterminism** | **Phase 1** | Explicit `.sort("pkg_group")` after every Polars `group_by` aggregation prior to `numpy.random.default_rng(42)` | Hash drift in `Audit - FalsificationMetrics.csv` (`NFR-03`) | **Closed** |
| **Schema Drift Across Phases** | **Phase 1–4** | Single source of truth in `Utilities.Configuration["Audit"]` (`AuthCols`, `DeltaCols`, `Strata2x1`, `Cells2x2`) | Feature ordering or column name mismatch between training and CLI inference (`FR-03`, `FR-11`) | **Closed** |
| **Malformed Source Files** | **Phase 2A / 2B** | `tree-sitter` error-tolerant C parser recovers gracefully on syntax errors without raising AST exceptions | Parser crash on minified or truncated JS/Python files (`FR-07`) | **Open** |
| **Path Traversal & Zip Bombs** | **Phase 3A** | `ArchiveGuard.ReadMembers` rejects `..`/absolute paths, skips symlinks, and caps member reads at 10 MB | Arbitrary file overwrite or OOM crash on crafted tarballs (`FR-09`, `NFR-04`) | **Open** |
| **Offline Isolation** | **Phase 4** | Zero HTTP client imports (`httpx`/`urllib`) permitted inside `Audit.py` or `Utilities/CLI.py` | Accidental network calls during offline audit runs (`NFR-06`) | **Open** |

> *"Any modification to `Audit.py` `Falsify()` after Phase 1 closure requires re-running the pipeline, re-computing all four Appendix B hashes, and updating SRS Appendix B before any further phase begins."*

**Document Status:** LOCKED (Version 1.1.0, aligned with `CASDE-SRS-001` Version 1.2.1).