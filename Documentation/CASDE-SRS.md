# Software Requirements Specification

**CASDE — Local-First Causal Audit & Feature-Decomposition Pipeline for Open-Source Supply-Chain Release Signals**

---

|Field|Detail|
|---|---|
|Document ID|CASDE-SRS-001|
|Version|1.4.1|
|Status|LOCKED — Phase 1 closed; Phases 2–6 scheduled one owner per phase (Appendix C; Gantt in SDD §2.2)|
|Faculty|Prof. Kumar Devadutta|
|Date|December 15, 2026|

---

## Team Roster & Phase Ownership

Each member owns exactly one phase, and each phase has exactly one owner. Phases are listed in dependency order. `Modules/Extractors.py` holds three classes with three different owners (Phases 2, 3 and 4); each owner edits only their own class (OI-14).

|Phase|Name|Owner|Roll Number|Section|Scope & Deliverable|
|---|---|---|---|---|---|
|1 · Week 0 (complete)|Audit engine & workbench|Aryan Pattanaik|24155759|CS-26|`Modules/Audit.py`, `Modules/Dashboard.py`, `Modules/Tests.py` (`Phase1`), `Utilities/`, SRS, SDD, Study. After Phase 1: reviewer for any change to Phase 1 files (change rule, SDD §5) and for the structure of `Tests.py` (`OI-15`)|
|2 · Weeks 1–2|Archive reader|Saumil Karn|2405966|CS-19|`ArchiveGuard.Read` (class `ArchiveGuard` in `Modules/Extractors.py`), the member-size cap (OI-3), adversarial archive tests (TarSlip, ZipSlip, symlink, oversize member)|
|3 · Weeks 1–5|Delta extractor|Shivam Kumar Mohanty|24155657|CS-13|`DeltaExtractor.Extract` (npm first, then PyPI), the fixture suite, the 100-pair parity set and harness against `Stage 2 - ExtractedFeatures.csv` (AT-02)|
|4 · Weeks 3–4|Authority extractor|Aditya Narayan Parida|24155600|CS-13|`AuthorityExtractor.Extract`, the normalized `META` schema (OI-2), authority test vectors|
|5 · Weeks 3–5|Model persistence & inference|Soumaditya Das|24052264|CS-57|FR-13 persistence in `Audit.py` (Week 3, under the change rule), then `Modules/Inference.py` → `InferenceRuntime.ScoreAndExplain()` (AT-03b)|
|6 · Weeks 6–8|CLI & benchmark|Soumajit Ghosh|24052265|CS-26|`Modules/CLI.py` (`Main()`) + `pyproject.toml` `[project.scripts]` (`casde = "Modules.CLI:Main"`), latency/RSS benchmark, offline check; SHAP figures and manuscript tables in the buffer weeks|

---

## Table of Contents

1. Introduction (1.1 Purpose · 1.2 Scope · 1.3 Definitions · 1.4 References · 1.5 Overview)
2. Overall Description (2.1 System Context · 2.2 Functions · 2.3 Users · 2.4 Environment · 2.5 Constraints · 2.6 Assumptions)
3. Specific Requirements (3.1 Functional · 3.2 Interfaces · 3.3 Non-Functional)
4. Falsification Protocol & Phase 1 Results

Appendix A: Resources · B: Artifacts · C: Phase Schedule · D: Risk Register · E: Acceptance Criteria · F: Open Items and Phase 1 Sign-Off · G: Evaluation Calculations

---

## 1. Introduction

### 1.1 Purpose

This Software Requirements Specification defines the functional, interface and non-functional requirements of **CASDE**, an offline supply-chain release auditing pipeline for PyPI and npm, together with its Phase 1 evaluation protocol and results. It is the technical contract for implementation and verification. The code is the final authority: where this document and the code differ, the code is correct and the document is updated to match.

Version 1.4.0 synchronises the documents with the restructured repository: `Modules/` (`Audit.py`, `Extractors.py`, `Inference.py`, `CLI.py`, `Tests.py`, `Dashboard.py`), `Utilities/` (`Configuration.py`, `Utilities.py`, `__init__.py`), `Fixtures/`, `Documentation/`, `Logs/` and three-tier data storage (`Data/Sources/`, `Data/Archives/`, `Data/Artifacts/`). The frozen Phase 1 extractor is `Data/Archives/FeatureExtractor.py`. Artifact digests are recorded in `Data/Artifacts/Hashes.txt`.

### 1.2 Scope

CASDE ingests consecutive open-source release pairs $(v_{n-1}, v_n)$ from PyPI and npm with normalized registry control-plane metadata, extracts predecessor-relative **Release-Authority Discontinuity** signals (8 `AuthCols`) and **Capability-Delta** signals (14 `DeltaCols`), and runs a package-disjoint $2\times 2$ evaluation comparing authority-only, delta-only and joint-fusion classifiers.

**Explicit scope boundaries:**

- **Offline static and metadata analysis only:** archives are inspected in memory; `setup.py`, build hooks and npm lifecycle scripts are never executed.
- **Audit pipeline, not a gatekeeper:** CASDE decomposes and audits releases (`casde audit-release`); it is not a registry admission blocker.
- **No signature forgery:** authority fields are predecessor-relative control-plane observations; attestations are never fabricated.
- **Determinism:** one seed (42) drives every split and model; artifact digests are recorded in `Hashes.txt`.

### 1.3 Definitions, Acronyms, and Abbreviations

|Term|Definition|
|---|---|
|Cell 1–4|The four strata of the $2\times 2$ matrix: Release-Authority (Broken vs. Preserved) × Capability Delta (Present vs. Absent)|
|GBDT|Gradient-boosted decision trees (LightGBM)|
|OOF|Out-of-fold predictions under package-grouped cross-validation (`StratifiedGroupKFold`)|
|PR-AUC / ROC-AUC|Area under the precision-recall / receiver-operating-characteristic curve|
|SHAP|Per-feature contributions; Phase 1 and Phase 5 use LightGBM's native `pred_contrib` TreeSHAP|
|Phase|One deliverable, one owner and one acceptance gate (Appendix C); Phase 1 is complete|
|META|Normalized registry metadata dict for one release pair (SDD §3.3)|
|FR / NFR / UI / IF / AT / OI|Functional / non-functional requirement, user / external interface, acceptance test, open item|

### 1.4 References

|Ref ID|Document|Identifier|
|---|---|---|
|REF-01|ISO/IEC/IEEE 29148:2018 — Requirements engineering|Standard|
|REF-02|ISO/IEC/IEEE 1016:2009 — Software design descriptions|Standard|
|REF-03|CASDE-SDD-001 — Software Design Description|Version 1.3.1|
|REF-04|CASDE-Study — Feasibility Study|Version 1.3.1|

### 1.5 Document Overview

Section 2 describes context and constraints. Section 3 specifies requirements by phase. Section 4 states the evaluation protocol and Phase 1 results. Appendices hold resources (A), artifacts (B), the phase schedule (C), risks (D), acceptance criteria (E), open items and the Phase 1 sign-off (F) and calculations (G).

---

## 2. Overall Description

### 2.1 System Context & Architecture Overview

```mermaid
%%{init: {"theme":"neutral"}}%%
flowchart LR
  S["Data/Sources/<br/>(inputs, not committed)"] --> AR["Data/Archives/<br/>Stage 2 features · Stage 5 corpus<br/>FeatureExtractor.py (frozen)"]
  AR --> AF["Modules/Audit.py Finalize()<br/>drop Draz · log1p"]
  AF --> AT["Data/Artifacts/<br/>Corpus · OOFPredictions · Metrics · SHAP · Hashes.txt"]
  AT -.->|"FR-13, Phase 5"| INF["Modules/Inference.py<br/>InferenceRuntime"]
  EX["Modules/Extractors.py<br/>ArchiveGuard · DeltaExtractor · AuthorityExtractor"] --> CLI["Modules/CLI.py<br/>casde audit-release"]
  INF --> CLI
```

_Diagram 1: storage flow (Phase 1) and the Phase 2–6 single-pair path._

```mermaid
%%{init: {"theme":"neutral"}}%%
flowchart LR
  Dev["Security Analyst / Researcher"]
  subgraph Sys ["CASDE Offline Audit System"]
    UC1(["Run the audit<br/>python -m Modules.Audit"])
    UC2(["Audit one release pair<br/>casde audit-release"])
    UC3(["Inspect 2x2 metrics and SHAP<br/>Data/Artifacts/Audit - *"])
  end
  Dev --> UC1
  Dev --> UC2
  Dev --> UC3
```

_Diagram 2: use cases._

### 2.2 Product Functions

##### 2.2 Product Functions
1. **Corpus finalization and evaluation (Phase 1, `Modules/Audit.py`):** filter `Stage 5 - CleanCorpus.parquet` to `osv_mal` and `benign_registry`, apply $\log(1+x)$ to heavy-tailed counts, run package-grouped CV and a held-out test across the $2\times 2$ matrix, and emit SHAP rankings and artifact digests.
2. **Interactive offline audit workbench (Phase 1, `Modules/Dashboard.py`):** render the $2\times 2$ falsification matrix, Conditional TreeSHAP regime attributions, and OOF release triage queue from locked Phase 1 artifacts, while exposing live status probes and archive upload hooks for Phases 2–5 (`ArchiveGuard`, `DeltaExtractor`, `AuthorityExtractor`, `InferenceRuntime`).
3. **Archive reading (Phase 2, `ArchiveGuard`):** read `.tar.gz`, `.tgz` and `.whl` members strictly in memory.
4. **Delta extraction (Phase 3, `DeltaExtractor`):** compute the 14 `DeltaCols` from a release pair.
5. **Authority extraction (Phase 4, `AuthorityExtractor`):** compute the 8 `AuthCols` from normalized registry metadata.
6. **Persistence and inference (Phase 5, `Audit.py`, `Modules/Inference.py`):** persist the Fusion model, then score a 22-feature vector and explain it.
7. **CLI (Phase 6, `Modules/CLI.py`):** `casde audit-release` for offline single-pair auditing.

### 2.3 User Characteristics

- **Security researchers and academic reviewers:** need deterministic artifacts, package-level metrics and digest verification.
- **Open-source maintainers and security engineers:** need fast (≤ 1.5 s), offline, explainable pair audits.

### 2.4 Operating Environment

- **Reference workstation:** AMD Ryzen 7 8840HS (8 cores / 16 threads), 16 GB RAM, NVMe SSD, Windows 11 / Linux.
- **Runtime stack:** Python 3.14 (≥ 3.12 for `type` aliases) via `uv` (`pyproject.toml`, `uv.lock`); `polars`, `pandas`, `numpy`, `lightgbm`, `scikit-learn`, `orjson`, `rich`. No `shap` package is required (FR-11).

### 2.5 Design and Implementation Constraints

- **Zero execution:** untrusted package code is never imported, evaluated or installed.
- **Zero leakage:** no `pkg_group` spans training, validation or test folds; early stopping happens strictly inside inner training folds.
- **Determinism:** `random_state` is the seed (42) for the 7-fold split, the outer 5-fold CV and every LightGBM fit; the inner split uses seed 1042.
- **Single configuration kernel:** every path, feature tuple and stratum definition lives in `Configuration`; no module declares its own.
- **Memory first:** `Transforms.Quantize` downcasts arrays; Phase 1 trains on float16-quantized features (SDD §3.1, OI-9).
- **No pickle:** persisted models use text or CSV formats only (FR-13).
- **Implementation scope:** Phase 1 is implemented. `Extractors.py`, `Inference.py` and `CLI.py` raise `NotImplementedError` and are delivered in Phases 2–6.

### 2.6 Assumptions and Dependencies

- `Data/Archives/Stage 5 - CleanCorpus.parquet` is present locally before `Audit.py` runs; a missing input logs a warning and skips the stage.
- `net_obfuscation` is excluded upstream to remove static-scanner selection leakage; `Finalize()` asserts it is absent.
- `prov_present`, `delta_present` and `origin` are produced upstream (Stage 4/5) and consumed as given.
- Negative count deltas are clamped to 0 upstream (`Tests.Phase1` asserts the six `net_*` minimum is ≥ 0).

---

## 3. Specific Requirements

### 3.1 Functional Requirements (Ordered by Phase)

Requirement IDs are stable for traceability; FR-08 is not assigned.

#### 3.1.1 Phase 1 — Corpus Finalization & Evaluation (Aryan, complete)

|ID|Requirement|Priority|Verification|Status|
|---|---|---|---|---|
|FR-01|`pyproject.toml` and `uv.lock` shall provision a reproducible `uv` environment with pinned dependencies.|High|Clean bootstrap and lockfile check|Closed|
|FR-02|`Auditor.Finalize()` shall read `Stage 5 - CleanCorpus.parquet`, keep `origin` in (`osv_mal`, `benign_registry`) and drop all 606 Draz rows (18,487 → 17,881 rows, 6,053 packages).|High|`Tests.Phase1()` row and package asserts; `[Drop Draz]` log line|Closed|
|FR-03|`Finalize()` shall apply $\log(1+x)$ to `DeltaCols[:6]`, leave `ih_*`, `auth_*` and `semver_code` unscaled, assert `net_obfuscation` is absent, and write `Audit - Corpus.parquet`.|High|Schema and range asserts in `Tests.Phase1()`|Closed|
|FR-04|`Auditor.Falsify()` shall build a package-disjoint split with `StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=42)` on `pkg_group`: folds 0–4 form the train pool, fold 5 the validation set and fold 6 the test set. The split is not temporal.|High|Disjointness assertion on the three package sets|Closed|
|FR-05|`Falsify()` shall train Auth-Only (8), Delta-Only (14) and Joint Fusion (22) LightGBM classifiers. OOF predictions on the train pool (12,773 rows, 4,322 packages) come from a 5-fold package-grouped CV whose inner early-stopping split is also package-grouped; they are raw (uncalibrated) probabilities, written to `Audit - OOFPredictions.parquet`.|High|`Tests.Phase1()` OOF row, package and probability-range asserts|Closed|
|FR-06|`Falsify()` shall compute package-level ROC-AUC (Auth, Delta, Fusion), Fusion PR-AUC and ΔAUC (Fusion − Auth, Fusion − Delta) for Global, the two provenance strata and the four exploratory cells on OOF predictions, and for Global and the two strata on the held-out test fold (Fusion isotonic-calibrated on the validation fold); log recall and FPR at thresholds 0.50 and 0.85; write `Audit - FalsificationMetrics.csv` (10 rows × 12 columns) and `Audit - ShapImportance.csv` (mean absolute LightGBM `pred_contrib` SHAP over the OOF Fusion folds, globally and by provenance stratum); and write `Hashes.txt` with the SHA-256 of the four artifacts.|High|`Tests.Phase1()` recomputes each digest and compares with `Hashes.txt`|Closed|

#### 3.1.2 Phase 2 — Archive Reader (Saumil, Weeks 1–2)

|ID|Requirement|Priority|Verification|Status|
|---|---|---|---|---|
|FR-09|`ArchiveGuard.Read(RAW, ECO)` shall be the single archive reader: it reads `.tar.gz`/`.tgz` (npm, PyPI sdist) and `.whl` strictly in memory, rejects member names containing `..` or starting with `/`, skips symlinks and devices, applies a per-member size cap equal to the frozen reference, and returns `dict[str, bytes]` with zero disk writes. Its signature is frozen on day 2 of Week 1 so that Phases 3 and 4 can test against it.|High|`Tests.Phase2()` canary and traversal/symlink archive; adversarial suite|Open|

#### 3.1.3 Phase 3 — Delta Extractor (Shivam, Weeks 1–5)

|ID|Requirement|Priority|Verification|Status|
|---|---|---|---|---|
|FR-07|`DeltaExtractor.Extract(PREV, CURR, META)` (`Modules/Extractors.py`) shall take the member maps returned by `ArchiveGuard.Read`, dispatch on `META["ecosystem"]` (`npm`, `PyPI`) and return a dict whose keys are exactly the 14 `DeltaCols`, in order. Sink counts apply `Configuration["Extractors"]["SinkPatterns"]`; `semver_code` comes from `SemverMap`. It shall pass the 16-fixture suite (`clean_patch`, `clean_minor`, `clean_major`, `new_dependency`, `manifest_only`, `postinstall_hook`, `hook_has_network`, `hook_has_exec`, `subprocess_call`, `encoded_blob`, `env_cred_access`, `filesystem_write`, `syntax_error`, `no_manifest`, `scoped_package`, `large_file`) and the 100-pair parity test against `Stage 2 - ExtractedFeatures.csv` (30+ npm, 10+ PyPI).|High|`Tests.Phase3()` (fixtures, PyPI key smoke); parity harness (OI-7)|Open|

#### 3.1.4 Phase 4 — Authority Extractor (Aditya, Weeks 3–4)

|ID|Requirement|Priority|Verification|Status|
|---|---|---|---|---|
|FR-10|`AuthorityExtractor.Extract(META)` shall return a dict whose keys are exactly the 8 `AuthCols`, in order, from the normalized `META` (`ecosystem`, `prev`, `curr` with `gitHead`, `publisher`, `attestations`, `time`), without fabricating signatures. A `META` without `prev`/`curr` (as in the Phase 6 smoke test) shall yield defined defaults.|High|`Tests.Phase4()` registry fixture (`has_gh_before` 1, `has_gh_after` 0); test vectors|Open|

#### 3.1.5 Phase 5 — Model Persistence & Inference (Soumaditya, Weeks 3–5)

|ID|Requirement|Priority|Verification|Status|
|---|---|---|---|---|
|FR-13|A persisted held-out Fusion model: `Audit - FusionModel.txt` (LightGBM text model), `Audit - Calibrator.csv` (isotonic `X_thresholds_` and `y_thresholds_`, applied by clipped linear interpolation; no pickle) and `Audit - TestPredictions.parquet` (test-fold `pkg_group`, `label`, calibrated `p_fusion`). The change touches `Falsify()`: it is persistence-only, subject to the change rule (SDD §5), and the four existing digests shall stay unchanged.|High|Two runs: four original digests unchanged, three new digests stable and added to `Hashes.txt`|Open (Phase 5, Week 3)|
|FR-11|`InferenceRuntime.ScoreAndExplain(FEATS)` shall load the FR-13 artifacts, apply $\log(1+x)$ to `DeltaCols[:6]` and the Phase 1 float16 quantization, score the 22 features and return `(risk_score, causal_stratum, shap_contributions)` with `shap_contributions` keyed by the 22 feature names in order. Contributions use LightGBM `pred_contrib`.|High|`Tests.Phase5()` zero-vector call; reproduces `Audit - TestPredictions.parquet` to 1e-6 (AT-03b)|Open|

#### 3.1.6 Phase 6 — CLI & Benchmark (Soumajit, Weeks 6–8)

|ID|Requirement|Priority|Verification|Status|
|---|---|---|---|---|
|FR-12|`Modules/CLI.py::Main(ARGV=None)` (`casde = "Modules.CLI:Main"`) shall accept `audit-release --prev <path> --curr <path> --meta <json> [--format json\|text]`, wire `ArchiveGuard` → `DeltaExtractor` → `AuthorityExtractor` → `InferenceRuntime`, and print a single JSON object with at least `risk_score` and `shap_contributions` to stdout.|High|`Tests.Phase6()` end-to-end run|Open|

```mermaid
%%{init: {"theme":"neutral"}}%%
stateDiagram-v2
  direction LR
  [*] --> Finalize : python -m Modules.Audit
  Finalize --> Failed : leakage or integrity assertion
  Finalize --> Skipped : Stage 5 missing (Warn, exit 0)
  Finalize --> Falsify : Audit - Corpus.parquet written
  Falsify --> Failed : split leakage assertion
  Falsify --> [*] : OOF, Metrics, SHAP, Hashes.txt written
  [*] --> SingleAudit : casde audit-release
  SingleAudit --> Failed : invalid archive or schema
  SingleAudit --> [*] : JSON / text report, exit 0
  Failed --> [*] : exit 2 (CLI) / traceback (Audit)
```

_Diagram 3: Phase 1 pipeline and Phase 6 CLI execution states. A missing input in `Audit.py` logs a warning and returns with exit code 0._

### 3.2 External Interface Requirements

|ID|Interface|Phase|Specification|Status|
|---|---|---|---|---|
|UI-01|Batch CLI|1|`python -m Modules.Audit` runs `Finalize()` then `Falsify()`|Closed|
|UI-02|Audit CLI|6|`casde audit-release` (`--prev`, `--curr`, `--meta`, `--format`); entry `Modules.CLI:Main`|Open|
|UI-03| Console and logs|1–6|Rich console plus `Logs/<File>.log` (`Auditor`, `Tests`, `Extractors`, `InferenceRuntime`), overwritten each run|Closed|
|UI-04|Audit Dashboard|1|`streamlit run Modules/Dashboard.py` — local offline HTML/JS + Streamlit inspection workbench reading `Data/Artifacts/Audit - *` and probing Phase 2–5 runtime stubs|Closed|

|IF-01|Input artifacts|1–6|`Data/Sources/` (not committed), `Data/Archives/Stage 5 - CleanCorpus.parquet`, `Data/Archives/Stage 2 - ExtractedFeatures.csv`, local `.tar.gz`/`.tgz`/`.whl` pairs|Closed|
|IF-02|Output artifacts|1|`Data/Artifacts/`: `Audit - Corpus.parquet`, `Audit - OOFPredictions.parquet`, `Audit - FalsificationMetrics.csv`, `Audit - ShapImportance.csv`, `Hashes.txt`; plus three from FR-13|Closed (+ FR-13)|
|IF-03|Registry access|3|Only the parity harness (OI-7) fetches tarballs from `registry.npmjs.org` and `pypi.org`; no other network use|Open|

### 3.3 Non-Functional Requirements

|ID|Phase|Requirement|Target / Constraint|Verification|Status|
|---|---|---|---|---|---|
|NFR-01|1|Peak RSS during `Audit.py`|≤ 1.5 GB (322.05 MB recorded)|`Memory` log|Closed|
|NFR-02|1|`Audit.py` runtime on CPU|≤ 10 min|`Timer` log|Closed|
|NFR-03|1|Reproducible artifacts|Identical SHA-256 across runs|Two runs; `Hashes.txt` unchanged|Closed|
|NFR-04|2|Static archive safety|Zero execution, import or `eval` of archive contents|Code review + canary fixture|Open|
|NFR-05|6|Pair-audit latency|≤ 1.5 s median over 100 pairs|Benchmark harness (OI-7)|Open|
|NFR-06|6|Offline execution|0 outbound packets in `Audit.py` and `casde audit-release`|Network monitor; import check on `Audit.py`, `Inference.py`, `CLI.py`|Open|

---

## 4. Falsification Protocol & Phase 1 Results

### 4.1 Experimental Flow & $2\times 2$ Matrix

```mermaid
%%{init: {"theme":"neutral"}}%%
flowchart LR
  C0["Audit - Corpus.parquet<br/>17,881 rows · 6,053 pkgs<br/>1,580 pos / 16,301 neg"] --> S1["7 package-grouped folds<br/>5 train pool · 1 validation · 1 test"]
  S1 --> M1["Auth-Only GBDT<br/>8 features"]
  S1 --> M2["Delta-Only GBDT<br/>14 features"]
  S1 --> M3["Joint Fusion GBDT<br/>22 features"]
  M1 --> OUT["OOF · Metrics · SHAP · Hashes"]
  M2 --> OUT
  M3 --> OUT
```

_Diagram 4: evaluation flow in `Falsify()`._

|Cell|`(prov, delta)`|Release authority|Capability delta|
|---|---|---|---|
|Cell 1|(0, 1)|Broken|Present|
|Cell 2|(1, 1)|Preserved|Present (small sample)|
|Cell 3|(0, 0)|Broken|Absent|
|Cell 4|(1, 0)|Preserved|Absent|

`prov_present` and `delta_present` are produced upstream and are defined from the same signals the models consume; the strata are therefore exploratory.

### 4.2 Corpus Composition

- **Rows:** 17,881 (1,580 malicious / 16,301 benign) across 6,053 `pkg_group`s after dropping 606 Draz rows.
- **Safeguards:** zero package overlap between train pool, validation and test; `net_obfuscation` excluded; `net_*` counts $\log(1+x)$ scaled.

### 4.3 Phase 1 Results

Package-level ROC-AUC from `Audit - FalsificationMetrics.csv`; point estimates only (the code computes no confidence intervals). Values are rounded to three decimal places.

|Split & cohort|Auth-Only|Delta-Only|Fusion|Fusion PR-AUC|
|---|---|---|---|---|
|OOF Global|0.730|0.702|**0.888**|0.660|
|OOF Broken Provenance|0.733|0.726|**0.918**|0.690|
|OOF Preserved Provenance|0.672|0.689|**0.825**|0.380|
|OOF Cell 1|0.724|0.744|**0.920**|0.793|
|OOF Cell 2|0.698|0.786|**0.887**|0.526|
|OOF Cell 3|0.750|0.650|**0.837**|0.182|
|OOF Cell 4|0.673|0.641|**0.770**|0.154|
|Held-Out Global|0.855|0.857|**0.898**|0.613|
|Held-Out Broken Prov|0.844|0.848|**0.909**|0.625|
|Held-Out Preserved Prov|0.819|0.836|**0.872**|0.454|

Values re-verified against `Audit - FalsificationMetrics.csv` on 2026-12-13; the CSV carries six-decimal precision (0.887773, 0.770305) that rounds to the three-decimal values shown. The four artifact digests after this verification are recorded in `Hashes.txt` and Appendix B.

### 4.4 Verdict

1. **Complementary signal:** Fusion leads the best single family in every row of 4.3. The lead is 0.158 OOF (0.888 vs 0.730) and 0.041 on the test fold (0.898 vs 0.857). The test fold is one package-disjoint fold with no uncertainty estimate, so the 0.041 lead is indicative only.
2. **Preserved-provenance attenuation:** from Cell 1 to Cell 4 Fusion ROC-AUC falls from 0.920 to 0.770 and PR-AUC from 0.793 to 0.154, while Delta-Only keeps standalone signal (0.641). This is consistent with broken authority carrying much of the peak precision, but the strata are observational and defined from the models' own inputs, so it does not establish causation.
3. **Scope:** results describe releases that survived registry takedown (90.4% of malicious candidates were removed), and Cell 4 is 100% npm; check `Audit - ShapImportance.csv` for ecosystem proxies (`is_pypi`, `release_gap_hours`).

---

## Appendices

### Appendix A: Resource Summary

|Resource|Specification|
|---|---|
|Compute|AMD Ryzen 7 8840HS, 16 GB RAM, NVMe SSD; 322.05 MB peak RSS recorded for `Audit.py`|
|Software|Python 3.14, `uv`, `polars`, `pandas`, `numpy`, `lightgbm`, `scikit-learn`, `orjson`, `rich`|
|Upstream datasets|DataDog (Apache-2.0), OSV.dev (CC-BY-4.0), Draz (MIT; excluded from the final corpus; licence in `Documentation/LICENSES/`), npm and PyPI registry APIs|

### Appendix B: Phase 1 Artifacts

|Artifact (in `Data/Artifacts/`)|Writer|
|---|---|
|`Audit - Corpus.parquet`|`Finalize()`|
|`Audit - OOFPredictions.parquet` (12,773 rows × 11 columns)|`Falsify()`|
|`Audit - FalsificationMetrics.csv` (10 rows × 12 columns)|`Falsify()`|
|`Audit - ShapImportance.csv` (22 rows × 5 columns)|`Falsify()`|
|`Hashes.txt`|`Falsify()`, one `DIGEST FILENAME` line per artifact above|

Digests are not repeated in this document: `Hashes.txt` is the single record, and `Tests.Phase1()` checks every artifact against it. `Hashes.txt` is rewritten on each `Falsify()` run, so commit it to version control to make it a lock (OI-6). FR-13 adds `Audit - FusionModel.txt`, `Audit - Calibrator.csv` and `Audit - TestPredictions.parquet`; their digests join `Hashes.txt` and `Tests.Phase1()` is updated to expect seven entries.

### Appendix C: Phase Schedule (Week 0 + 14 Weeks)

Every phase has one owner and one gate. No phase is shared between people.

|Phase|Weeks|Owner|Deliverables|Gate|
|---|---|---|---|---|
|1 · Audit engine & workbench|0|Aryan|`Audit.py`, `Dashboard.py`, `Tests.Phase1`, `Utilities/`, SRS, SDD, Study|AT-01 (FR-01–FR-06, UI-01, UI-04, NFR-01–NFR-03): complete|
|2 · Archive reader|1–2|Saumil|`ArchiveGuard.Read`, adversarial archive tests; signature frozen on day 2 of Week 1|AT-03a: FR-09, NFR-04|
|3 · Delta extractor|1–5|Shivam|`DeltaExtractor.Extract`: npm (Weeks 1–2), PyPI (Weeks 3–4); fixtures and 100-pair parity run (Week 5)|AT-02: FR-07|
|4 · Authority extractor|3–4|Aditya|`AuthorityExtractor.Extract`, `META` schema, test vectors|AT-03c: FR-10|
|5 · Persistence and inference|3–5|Soumaditya|FR-13 artifacts (Week 3), `InferenceRuntime.ScoreAndExplain` (Weeks 4–5)|AT-03b: FR-11, FR-13|
|6 · CLI and benchmark|6–8|Soumajit|`CLI.py`, `pyproject.toml [project.scripts]`, latency/RSS benchmark, offline check|AT-04: FR-12, UI-02, NFR-05, NFR-06|
|Buffer + defense|9–14|All; Soumajit (SHAP figures, manuscript tables, Weeks 9–12)|Integration tests, viva prep, documentation finalization, manuscript tables|Reproducibility from a fresh clone; defense presentation|

Phases 2–5 overlap in time but have different owners and touch different classes; Phase 6 starts in Week 6, when Phases 2–5 are complete (Gantt chart: SDD §2.2, Diagram 1). Phases 3 and 4 test against `ArchiveGuard.Read`, so Saumil freezes its signature on day 2 of Week 1 and lands a usable reader by the end of Week 1; until then the tests run against a stub. Phase 3 is the largest phase; if it slips, Phase 6 slips with it (R-12).

### Appendix D: Risk Register & Mitigations

|ID|Risk|Prob.|Impact|Mitigation / Mandatory action|
|---|---|---|---|---|
|R-01|Cell 4 (preserved provenance) shows low precision (PR-AUC 0.154) and attenuated ROC-AUC (0.770)|Medium|Medium|Do not fabricate provenance; report Cell 4 as an empirical finding|
|R-02|Selection bias: the malicious corpus favours statically detectable patterns; registry takedown removed 90.4% of malicious tarballs|High|High|Drop Draz rows, exclude `net_obfuscation`, evaluate only `osv_mal` and `benign_registry`; state in every results table that results describe surviving releases|
|R-03|Missing `gitHead` or attestations on legacy pre-2024 releases|Medium|Medium|Encode predecessor-relative drops consistently in the authority extractor|
|R-04|Tarball extraction memory spike or evasion through members above the cap|Low|Medium|Per-member cap equal to the reference (parity with Stage 2 features); document that larger members are not scanned|
|R-05|Ecosystem confounding: `is_pypi` is an Auth feature and Cell 4 is 100% npm; strata flags derive from model inputs|Medium|Medium|Inspect `Audit - ShapImportance.csv`; keep the strata labelled exploratory|
|R-06|Phase 5 needs a persisted booster and calibrator that `Falsify()` does not write today|High|High|FR-13 is the first task of Phase 5 (Week 3) under the change rule; the four existing digests must stay unchanged|
|R-07|Phases 3 and 4 tests depend on `ArchiveGuard.Read` from Phase 2|Medium|Low|Saumil freezes the signature on day 2 of Week 1 and lands the reader by the end of Week 1; otherwise Phases 3 and 4 stub it|
|R-08|`Logger` prints to stdout and `Tests.Phase6` parses captured stdout as JSON; asynchronous log lines can corrupt it (OI-5)|Medium|Medium|Route the logger console to stderr, or emit no logs in `CLI.Main`|
|R-09|`Utilities.py` imports `pandas`, `polars` and `lightgbm` at import time, which CLI start-up inherits and which may exceed the 1.5 s budget|Medium|Medium|Soumajit measures at the start of Phase 6 (Week 6); lazy-import the heavy modules if the budget is missed|
|R-10|Float16-quantized training features: inference without the same cast gives slightly different scores|Medium|Low|Apply the cast in `InferenceRuntime`; AT-03b verifies to 1e-6|
|R-11|Three owners edit `Modules/Extractors.py` at the same time|Medium|Medium|One owner per class region; each owner edits only their own class; branches merge in dependency order (Phase 2 first); Aryan splits `Tests.Phase3` per owner (OI-15) and reviews merges|
|R-12|Phase 3 is the longest phase (5 weeks, one owner) and Phase 6 cannot start before Phases 2–5 finish|Medium|High|npm is delivered first (Weeks 1–2); Phase 3 progress is checked at the end of Week 3; the buffer weeks absorb up to two weeks of slip|

### Appendix E: Acceptance Criteria & Traceability

|Test|Phase|Acceptance criterion|Requirements|Status|
|---|---|---|---|---|
|AT-01|1|`Audit.py` produces the 17,881-row corpus (6,053 packages) and the four artifacts; `Dashboard.py` renders the offline inspection workbench from those artifacts; `Tests.Phase1` passes under 1.5 GB RAM|FR-01–FR-06, UI-01, UI-04, NFR-01–NFR-03|Closed|
|AT-03a|2|`ArchiveGuard.Read` blocks traversal, symlink and the `setup.py` canary; oversize members are skipped; zero disk writes|FR-09, NFR-04|Open|
|AT-02|3|`DeltaExtractor` passes all 16 fixtures, the PyPI key smoke and the 100-pair parity (30+ npm, 10+ PyPI) against `Stage 2 - ExtractedFeatures.csv`|FR-07|Open|
|AT-03c|4|`AuthorityExtractor.Extract` returns the 8 `AuthCols` in order on the registry fixture and the `META` test vectors, and yields defined defaults without `prev`/`curr`|FR-10|Open|
|AT-03b|5|`ScoreAndExplain` reproduces `Audit - TestPredictions.parquet` to 1e-6 and returns SHAP keys equal to the 22 feature columns; the four original digests are unchanged and three new digests are in `Hashes.txt`|FR-11, FR-13|Open|
|AT-04|6|`casde audit-release` runs offline (0 packets) in $\le 1.5\text{ s}$ median over 100 pairs; `Tests.Phase6` passes|FR-12, UI-02, NFR-05, NFR-06|Open|

### Appendix F: Open Items and Phase 1 Sign-Off

#### F.1 Open Items and Decisions

|ID|Item|Decision|Owner|Gate|
|---|---|---|---|---|
|OI-1|Persist the Fusion model (FR-13)|Add three persistence writes to `Falsify()` and extend `Hashes.txt` and `Tests.Phase1` to seven entries; Aryan reviews under the change rule|Soumaditya|Phase 5, Week 3|
|OI-2|`META` contract|Formalize `ecosystem`, `prev`, `curr` (`gitHead`, `publisher`, `attestations`, `time`) for npm and PyPI, with defaults for missing `prev`/`curr`; the three-state encodings of `gh_changed_3state` and `pub_changed_3state` come from the frozen reference|Aditya|Phase 4|
|OI-3|Archive member cap|One cap, equal to the frozen reference (512 KB at Stage 2), so counts match `Stage 2 - ExtractedFeatures.csv`|Saumil|Phase 2|
|OI-4|Sink counting|`SinkPatterns` are byte regexes with a second element (flag) whose meaning is read from `Data/Archives/FeatureExtractor.py`; regex counting with reference parity is normative; fixture `hook_has_exec` contains `exec(` which also matches the `net_encoded_blob` pattern while the fixture expects 0 and must be reconciled|Shivam|Phase 3|
|OI-5|`Logger` console on stdout vs JSON output of the CLI|Move the console to stderr (`Utilities.py`, Aryan approves) or keep `CLI.Main` log-free|Soumajit|Phase 6|
|OI-6|`Hashes.txt` is regenerated by every `Falsify()` run|Commit it; then `Tests.Phase1` checks artifacts against a locked baseline|Aryan|Phase 1 sign-off|
|OI-7|Parity harness, benchmark and offline import check do not exist in `Tests.py`|Parity harness (needs an HTTP client) by Shivam in Phase 3; latency benchmark and import check by Soumajit in Phase 6|Shivam, Soumajit|Phases 3, 6|
|OI-8|Results table carried from SRS v1.3.1|Closed 2026-12-13: §4.3 re-verified against the current CSV; values round to the reported three decimals.|Aryan|Closed|
|OI-9|Models train on float16-quantized features (`Transforms.Quantize`)|Accepted under the memory-first priority; `InferenceRuntime` applies the same cast|Soumaditya|Phase 5|
|OI-10|`causal_stratum` needs a rule for `prov_present` from the 8 `AuthCols`|Take the rule from the Stage 4/5 definition; `delta_present` = `ih_install_hook_added` = 1 or `net_subprocess_exec` > 0 or `net_net_http` > 0|Soumaditya|Phase 5|
|OI-11|`Audit.py` lacks the root path insertion that `Tests.py` has|Run both as modules (`python -m Modules.Audit`, `python -m Modules.Tests`)|Aryan|Phase 1 sign-off|
|OI-12|Study counts: Draz 615 source pairs vs 606 rows in Stage 5|Confirm that the 9-row difference is the 9 missing provenance joins|Aryan|Phase 1 sign-off|
|OI-13|Phase 3 fixture storage|Closed 2026-12-13: `Fixtures/` is the single source; 16 fixtures with `expected.json` per fixture; `Tests.Phase3` reads from `Fixtures/`, not `Configuration['Tests']`.|Shivam|Closed|
|OI-14|`Modules/Extractors.py` has three class owners in one file|Keep one file; each owner edits only their own class (`ArchiveGuard` Saumil, `DeltaExtractor` Shivam, `AuthorityExtractor` Aditya). If merges conflict, split into one module per class and update the imports in `Tests.py` and `CLI.py` (Aryan approves)|Aryan|Before Phase 2|
|OI-15|`Tests.Phase3` covers three phases (archive canary, authority fixture, `ScoreAndExplain` zero-vector)|Closed — split into `Tests.Phase1` through `Tests.Phase6` (one gate per phase owner) and mapped in SDD §3.6|Aryan|Before Phase 2|

#### F.2 Phase 1 Sign-Off (documentation only, owner: Aryan)

|Step|Action|
|---|---|
|S-1|Run `Audit.py` twice; confirm `Hashes.txt` is identical; commit it (OI-6)|
|S-2|Compare 4.3 and the README table with `Audit - FalsificationMetrics.csv` (OI-8)|
|S-3|Confirm the Draz 615 / 606 reconciliation (OI-12)|
|S-4|Confirm the run commands (OI-11)|

### Appendix G: Evaluation Calculations

|Item|Definition (as implemented in `Audit.py`)|
|---|---|
|Split|7 `StratifiedGroupKFold` folds (shuffle, seed 42) on `pkg_group` with `label`; train pool 12,773 rows / 4,322 packages (252 malicious, 4,070 benign); validation + test together 5,108 rows / 1,731 packages|
|Quantization|Labels and features pass through `Transforms.Quantize` before splitting (labels to `uint8`, features to float16 when the maximum is below 65504)|
|LightGBM|`num_leaves=31`, `max_depth=6`, `n_estimators=200`, `learning_rate=0.05`, `min_child_samples=20`, `scale_pos_weight = neg/pos`, `random_state=42`, `n_jobs=-1`; early stopping patience 50 on AUC|
|Nested OOF|Outer 5-fold `StratifiedGroupKFold` on the train pool (seed 42); inner split = first split of a 5-fold `StratifiedGroupKFold` (seed 1042) on the fit part (≈ 20% inner validation)|
|Fusion OOF|`predict(pred_contrib=True)`; probability = sigmoid of the row sum (equal to `predict_proba`); the contribution columns (without the bias) feed SHAP|
|Package aggregation|Per `pkg_group`: label = max, probability = mean over its rows|
|Metrics|ROC-AUC for Auth, Delta, Fusion; PR-AUC for Fusion; ΔAUC = Fusion − Auth and Fusion − Delta; NaN when a stratum has one class|
|Calibration|`IsotonicRegression(out_of_bounds="clip")` fit on validation-fold Fusion probabilities (model trained on the train pool, early-stopped on the validation fold), applied to test Fusion probabilities only; OOF probabilities and the Auth/Delta test probabilities are raw|
|Operating points|Thresholds 0.50 and 0.85 on test rows: recall = TP / positives, FPR = FP / negatives, logged only|
|SHAP|Mean absolute `pred_contrib` over the OOF Fusion folds; global, Broken (`prov_int` 0) and Preserved (`prov_int` 1); `family` is Authority or Delta|

---

Document Status: LOCKED (Version 1.4.1 — synchronised with the `Modules/` and `Utilities/` code layout).
