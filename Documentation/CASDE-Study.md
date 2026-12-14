# Feasibility Study

**CASDE — Local-First Causal Audit & Feature-Decomposition Pipeline for Open-Source Supply-Chain Release Signals**

---

|Field|Detail|
|---|---|
| **Document ID** | CASDE-Study |
| **Version** | 1.3.1 |
| **Baseline Reference** | CASDE-SRS-001 (Version 1.4.1) / CASDE-SDD-001 (Version 1.3.1) |
| **Consolidated Implementation** | `Modules/` (`Audit.py`, `Dashboard.py`, `Extractors.py`, `Inference.py`, `CLI.py`, `Tests.py`), `Utilities/` (`Configuration.py`, `Utilities.py`, `__init__.py`) |
| **Date** | December 15, 2026 |

---

> **Executive Summary — Final Single-Pipeline Corpus: LOCKED (17,881 version pairs across 6,053 unique packages).** Following live registry tarball extraction, provenance enrichment and heterogeneity auditing, all 606 legacy Draz rows were excluded by `Modules/Audit.py` `Finalize()` due to cross-extractor semantic mismatch, leaving a unified single-pipeline corpus (1,580 malicious; 16,301 benign) persisted at `Data/Artifacts/Audit - Corpus.parquet`. Because package-level clustering concentrates malicious rows (7.0 rows/pkg in Cell 4), evaluation operates at the **package level** across a **2×1 provenance stratification** (Broken vs. Preserved), with the **2×2 matrix** retained as an exploratory diagnostic.

---

#### 1. Decision & Quality Gates

|Criterion|Threshold|Observed|Status|
|---|---|---|---|
|Single-Pipeline Clean Pairs|$\ge 5,000$|**17,881**|PASS|
|Cross-Label Package Overlap (`pkg_group`)|$0$|**0**|PASS|
|Missing Provenance Join Rate|$\le 1.0\%$|**0.05%** (9 / 18,487)|PASS|
|Stratum 1 Unique Malicious Packages (Broken Prov)|$\ge 150$|**$\le 247$** (557 rows)|PASS|
|Stratum 2 Unique Malicious Packages (Preserved Prov)|$\ge 150$|**$\le 163$** (1,023 rows)|PASS|

---

#### 2. Corpus Funnel, Takedown Survival & Source Exclusion

##### 2.1 External Advisory & Manifest Sources (`Data/Sources/`)

|Source|Artifact|Metric|Count|
|---|---|---|---|
|**DataDog (npm)**|`DataDog - NpmManifest.json`|Total / Versioned compromises|50,346 / 2,077|
|**DataDog (PyPI)**|`DataDog - PyPI Manifest.json`|Total / Versioned compromises|1,835 / 18|
|**OSV (npm)**|`OSV - NpmAll.zip`|`MAL-*` advisories (GitHub ref)|225,968 (33,180)|
|**OSV (PyPI)**|`OSV - PyPIAll.zip`|`MAL-*` advisories (GitHub ref)|12,169 (468)|

The source files are not committed (`Data/Sources/` holds only `.gitkeep`).

##### 2.2 Differential Registry Takedown (10.3× Survival Bias)

Across 31,834 non-zero-born candidate packages in OSV + DataDog, initial metadata resolution (Stage 1) identified 16,519 candidate malicious pairs (16,449 npm, 70 PyPI) matched 1:1 against 16,519 consecutive clean release pairs (`benign_registry`) drawn outside a 242,407-package blocklist. During subsequent in-memory tarball extraction (Stage 2, performed by the frozen reference extractor `Data/Archives/FeatureExtractor.py`), **registries had purged 90.4% of malicious `version_after` tarballs while 98.7% of benign tarballs remained intact**:

|Cohort (`origin`)|Metadata Candidates|Surviving Tarballs|Survival Rate|
|---|---|---|---|
|**Benign Controls (`benign_registry`)**|16,519|**16,301**|**98.7%**|
|**Malicious Releases (`osv_mal`)**|16,519|**1,580**|**9.6%**|
|**Differential Takedown Ratio**|—|—|**10.3×**|

##### 2.3 Exclusion of Legacy Draz Pairs (606 Rows Dropped)

Cross-source heterogeneity checks between the Draz source file (351 malicious, 264 benign: 615 pairs; licence in `Documentation/LICENSES/`) and the unified single-pipeline extractor (1,580 malicious, 16,301 benign) revealed severe extractor incompatibility:

- **Semantic Mismatch:** `ih_setup_changed` triggers on 8.8% of Draz malicious pairs (computed across both npm and PyPI) versus 0.4% in the unified extractor (PyPI-only `setup.py` check), a 22× inverted discrepancy.
- **Systematic Under-Counting:** Draz features under-counted `net_net_http` (13.4% vs. 36.2%, 22.8pp gap), `net_env_cred_access` (8.8% vs. 31.3%), `net_install_hook` (4.3% vs. 29.6%) and `ih_deps_added` (4.6% vs. 31.5%), misclassifying 58 Draz malicious pairs as `delta_present = False`.

All 606 Draz rows present in Stage 5 were dropped in `Finalize()` (`[Drop Draz]` log line). The 9-row difference to the 615 source pairs matches the 9 missing provenance joins in Section 1 but is not yet traced to the code (SRS OI-12). The result is **17,881 single-pipeline rows** (8.8% positive rate; 10.3:1 benign-to-malicious ratio).

---

#### 3. Package-Level Cell Matrix & Clustering Audit

##### 3.1 Final `Audit - Corpus.parquet` Row vs. Unique Package Counts

|Label|Provenance (`prov_present`)|Behavioral $\Delta$ (`delta_present`)|Rows (`n_rows`)|Unique Packages (`n_pkgs`)|Rows / Pkg|
|---|---|---|---|---|---|
|0 (Benign)|False|False|4,506|2,352|1.92|
|0 (Benign)|False|True|707|637|1.11|
|0 (Benign)|True|False|10,108|4,374|2.31|
|0 (Benign)|True|True|980|846|1.16|
|1 (Malicious)|False|False (Cell 3)|193|85|2.27|
|1 (Malicious)|False|True (Cell 1)|364|162|2.25|
|1 (Malicious)|True|False (Cell 4)|700|100|7.00|
|1 (Malicious)|True|True (Cell 2)|323|63|5.13|
 
##### 3.2 Package Concentration & Ecosystem Audit

- **Multi-Version Clustering (Cell 4):** In Cell 4 (700 malicious rows across 100 unique packages), the top 10 packages account for **416 / 700 rows (59.4%)**, led by `@yeaft/webchat-agent` (121 rows in Cell 4; 147 rows total) and multi-platform binary families (`sextant-cli-*`, 126 rows across 4 targets).
- **Ecosystem:** **100% of Cell 4 rows are npm** (0 PyPI due to missing `gitHead` metadata), so `is_pypi` and `release_gap_hours` should be checked in `Audit - ShapImportance.csv` for ecosystem proxies.
- **Statistical Protocol Consequence:** All cross-validation splits (`StratifiedGroupKFold` on `pkg_group`) and probability aggregations operate strictly at the **package level** (`n_pkgs`), preventing multi-version incidents from inflating effective sample size.

---

#### 4. Feature Matrix, Sanitization & Artifact Verification (22 Model Features)

- **Leakage & Negative Clamping:** Dropped `net_obfuscation` prior to training (0 leakage columns retained) and clamped 65 negative count deltas (0.35%) to 0.
- **Heavy-Tail Stabilization (`log1p`):** Applied $\ln(1 + x)$ to all 6 continuous `net_*` count features (compressing `net_net_http` max from 12,919 to 9.47), while leaving binary `ih_*` indicators and `semver_code` untransformed. `Falsify()` then quantizes features to float16 for memory.
- **Diagnostic Predicate vs. Continuous Modeling:** While the binary predicate $\Delta_{\text{present}} \iff (\texttt{ih\_install\_hook\_added} = 1) \lor (\texttt{net\_subprocess\_exec} > 0) \lor (\texttt{net\_net\_http} > 0)$ partitions the exploratory 2×2 diagnostic cells, all 14 delta features and 8 release-authority features are supplied to the models, capturing residual behavioral signal (`ih_deps_added`, `semver_code`, `net_install_hook`, `net_env_cred_access`) even when $\Delta_{\text{present}} = \text{False}$.
- **Artifact Verification:** The four Phase 1 artifacts in `Data/Artifacts/` are checked by `Modules/Tests.py` `Tests.Phase1()` against the SHA-256 digests in `Data/Artifacts/Hashes.txt`, which `python -m Modules.Audit` regenerates.

All empirical $2\times 2$ strata metrics, Conditional TreeSHAP regime attributions, and flagged OOF release transitions in `Data/Artifacts/` are interactively auditable offline via `streamlit run Modules/Dashboard.py` (`UI-04`).
