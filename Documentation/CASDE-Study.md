# Feasibility Study
**CASDE — Local-First Causal Audit & Feature-Decomposition Pipeline for Open-Source Supply-Chain Release Signals**

--------------------------------------------------------------------------------

| Field                           | Detail                                                                             |
| ------------------------------- | ---------------------------------------------------------------------------------- |
| **Document ID**                 | CASDE-Study                                                                        |
| **Version**                     | 1.2.1                                                                              |
| **Baseline Reference**          | CASDE-SRS-001 (Version 1.2.1) / CASDE-SDD-001 (Version 1.1.0)                      |
| **Consolidated Implementation** | `Audit.py`, `Extractors.py`, `Inference.py`, `CLI.py`, `Utilities.py`, `Verify.py` |
| **Date**                        | December 11, 2026                                                                  |

--------------------------------------------------------------------------------

> **Executive Summary — Final Single-Pipeline Corpus: LOCKED (17,881 version pairs across 6,229 unique packages; SHA-256 `0F9CB299…`).**
> Following live registry tarball extraction, provenance enrichment, and heterogeneity auditing via `Audit.py` `Finalize()`, all 615 legacy Draz pairs were excluded due to cross-extractor semantic mismatch, leaving a unified single-pipeline corpus (1,580 malicious; 16,301 benign) persisted at `Data/Artifacts/Audit - Corpus.parquet`. Because package-level clustering concentrates malicious rows (7.0 rows/pkg in Cell 4), primary evaluation operates at the **package level** across a **2×1 provenance stratification** (Broken vs. Preserved) and **package maturity splits** (Short-History $\le 2$ vs. Established $\ge 5$), with the **2×2 matrix** retained as an exploratory diagnostic.

--------------------------------------------------------------------------------

#### 1. Decision & Quality Gates
| Criterion | Threshold | Observed | Status |
| ------ | ------ | ------ | ------ |
| Single-Pipeline Clean Pairs | $\ge 5,000$ | **17,881** | PASS |
| Cross-Label Package Overlap (`pkg_group`) | $0$ | **0** | PASS |
| Missing Provenance Join Rate | $\le 1.0\%$ | **0.05%** (9 / 18,487) | PASS |
| Stratum 1 Unique Malicious Packages (Broken Prov) | $\ge 150$ | **$\le 247$** (557 rows) | PASS |
| Stratum 2 Unique Malicious Packages (Preserved Prov) | $\ge 150$ | **$\le 163$** (1,023 rows) | PASS |
| OOF Cell 4 Single-Step (`consecutive = 1`) Positive Packages | $\ge 40$ | **67** (7,413 rows) | PASS |

--------------------------------------------------------------------------------

#### 2. Corpus Funnel, Takedown Survival & Source Exclusion
##### 2.1 External Advisory & Manifest Sources (`Data/Sources/`)
| Source | Artifact | Metric | Count |
| ------ | ------ | ------ | ------ |
| **DataDog (npm)** | `Data/Sources/DataDog - NpmManifest.json` | Total / Versioned compromises | 50,346 / 2,077 |
| **DataDog (PyPI)** | `Data/Sources/DataDog - PyPI Manifest.json` | Total / Versioned compromises | 1,835 / 18 |
| **OSV (npm)** | `Data/Sources/OSV - NpmAll.zip` | `MAL-*` advisories (GitHub ref) | 225,968 (33,180) |
| **OSV (PyPI)** | `Data/Sources/OSV - PyPIAll.zip` | `MAL-*` advisories (GitHub ref) | 12,169 (468) |

##### 2.2 Differential Registry Takedown (10.3× Survival Bias)
Across 31,834 non-zero-born candidate packages in OSV + DataDog, initial metadata resolution (`Data/Archives/Stage 1 - ExpandedPairs.csv` & `Stage 1 - BenignPairs.csv`) identified 16,519 candidate malicious pairs (16,449 npm, 70 PyPI) matched 1:1 against 16,519 consecutive clean release pairs (`benign_registry`) drawn outside a 242,407-package blocklist. During subsequent in-memory tarball extraction (Stage 2 via `ArchiveGuard.read_members_unsafe()` in `Extractors.py`), **registries had purged 90.4% of malicious `version_after` tarballs while 98.7% of benign tarballs remained intact**:

| Cohort (`origin`) | Metadata Candidates | Surviving Tarballs | Survival Rate |
| ------ | ------ | ------ | ------ |
| **Benign Controls (`benign_registry`)** | 16,519 | **16,301** | **98.7%** |
| **Malicious Releases (`osv_mal`)** | 16,519 | **1,580** | **9.6%** |
| **Differential Takedown Ratio** | — | — | **10.3×** |

##### 2.3 Exclusion of Legacy Draz Pairs (615 Rows Dropped)
Cross-source heterogeneity checks between `Data/Sources/Draz - PrimaryPairs.csv` (351 malicious, 264 benign) and the unified single-pipeline extractor (`docs/FeatureExtractor-reference.py`, 1,580 malicious, 16,301 benign) revealed severe extractor incompatibility:
* **Semantic Mismatch:** `ih_setup_changed` triggers on 8.8% of Draz malicious pairs (computed across both npm and PyPI) versus 0.4% in the unified extractor (PyPI-only `setup.py` check)—a 22× inverted discrepancy.
* **Systematic Under-Counting:** Draz features under-counted `net_net_http` (13.4% vs. 36.2%, 22.8pp gap), `net_env_cred_access` (8.8% vs. 31.3%), `net_install_hook` (4.3% vs. 29.6%), and `ih_deps_added` (4.6% vs. 31.5%), misclassifying 58 Draz malicious pairs as `delta_present = False`.

All 615 Draz rows were dropped in `Audit.py` `Finalize()`, eliminating cross-extractor label noise while retaining **17,881 single-pipeline rows** (8.8% positive rate; 10.3:1 benign-to-malicious ratio).

--------------------------------------------------------------------------------

#### 3. Package-Level Cell Matrix & Clustering Audit
##### 3.1 Final `Data/Artifacts/Audit - Corpus.parquet` Row vs. Unique Package Counts
| Label | Provenance (`prov_present`) | Behavioral $\Delta$ (`delta_present`) | Rows (`n_rows`) | Unique Packages (`n_pkgs`) | Rows / Pkg |
| ------ | ------ | ------ | ------ | ------ | ------ |
| 0 (Benign) | False | False | 4,506 | 2,352 | 1.92 |
| 0 (Benign) | False | True | 707 | 637 | 1.11 |
| 0 (Benign) | True | False | 10,108 | 4,374 | 2.31 |
| 0 (Benign) | True | True | 980 | 846 | 1.16 |
| 1 (Malicious) | False | False (Cell 3) | 193 | 85 | 2.27 |
| 1 (Malicious) | False | True (Cell 1) | 364 | 162 | 2.25 |
| 1 (Malicious) | True | False (Cell 4) | 700 | 100 | 7.00 |
| 1 (Malicious) | True | True (Cell 2) | 323 | 63 | 5.13 |

##### 3.2 Package Concentration, Maturity & Consecutive Transition Audit
* **Multi-Version Clustering (Cell 4):** In Cell 4 (700 malicious rows across 100 unique packages), the top 10 packages account for **416 / 700 rows (59.4%)**, led by `@yeaft/webchat-agent` (121 rows in Cell 4; 147 rows total) and multi-platform binary families (`sextant-cli-*`, 126 rows across 4 targets).
* **Transition Continuity & Ecosystem:** Within Cell 4, 271 rows (98 packages) are immediate single-version transitions (`consecutive = 1`), 429 rows (48 packages) span skipped multi-version intervals (`consecutive = 0`), and **100% of Cell 4 rows are npm** (0 PyPI due to missing `gitHead` metadata). In the 5-fold OOF training split, restricting Cell 4 strictly to `consecutive = 1` retains **7,413 rows across 67 positive and 3,131 negative packages** (Fusion AUC = 0.788), confirming robustness without multi-version-skipped intervals.
* **Package Maturity Partition (`obs_versions`):** Observed version counts per `pkg_group` partition the OOF corpus into **Short-History ($\le 2$ observed versions: 4,205 rows; 1,069 positive / 1,303 negative packages)** and **Established ($\ge 5$ observed versions: 5,021 rows; 62 positive / 1,158 negative packages)** cohorts to evaluate base-rate vs. behavioral signal crossover.
* **Statistical Protocol Consequence:** All cross-validation splits (`StratifiedGroupKFold` on `pkg_group`), probability aggregations, deterministic `.sort("pkg_group")` bootstrap CIs, and McNemar tests operate strictly at the **package level** (`n_pkgs`), preventing multi-version incidents from inflating effective sample size.

--------------------------------------------------------------------------------

#### 4. Feature Matrix, Sanitization & Artifact Verification (22 Model Features)
* **Leakage & Negative Clamping:** Dropped `net_obfuscation` prior to training (0 leakage columns retained) and clamped 65 negative count deltas (0.35%) to 0.
* **Heavy-Tail Stabilization (`log1p`):** Applied $\ln(1 + x)$ to all 6 continuous `net_*` count features (compressing `net_net_http` max from 12,919 to 9.47), while leaving binary `ih_*` indicators and `semver_code` untransformed.
* **Diagnostic Predicate vs. Continuous Modeling:** While the binary predicate $\Delta_{\text{present}} \iff (\texttt{ih\_install\_hook\_added} = 1) \lor (\texttt{net\_subprocess\_exec} > 0) \lor (\texttt{net\_net\_http} > 0)$ partitions the exploratory 2×2 diagnostic cells, all 14 continuous/manifest delta features and 8 release-authority features are supplied to the models—capturing residual behavioral signal (`ih_deps_added`, `semver_code`, `net_install_hook`, `net_env_cred_access`) even when $\Delta_{\text{present}} = \text{False}$.
* **Locked Artifact Verification:** `Data/Artifacts/Audit - Corpus.parquet` (1,452,497 bytes; SHA-256 `0F9CB299914496537CE1C44854170AF9D8288FD43B9BC623FA3C09221F0E47C1`), `Audit - OOFPredictions.parquet` (`9479D055…`), `Audit - FalsificationMetrics.csv` (`D679E95B…`), and `Audit - ShapImportance.csv` (`4A384623…`) are verified byte-identical across repeated runs of `uv run python Audit.py` and asserted in `Verify.py` `test_phase1()`.
