Configuration = {
    "FS": {
        "Archives": {
            "ExtractedFeatures": "Data/Archives/Stage 2 - ExtractedFeatures.csv",
            "CleanCorpus": "Data/Archives/Stage 5 - CleanCorpus.parquet",
        },

        "Artifacts": {
            "FinalCorpus": "Data/Artifacts/Audit - Corpus.parquet",
            "OOF_Predictions": "Data/Artifacts/Audit - OOFPredictions.parquet",
            "FalsificationReport": "Data/Artifacts/Audit - FalsificationMetrics.csv",
            "ShapImportance": "Data/Artifacts/Audit - ShapImportance.csv",
            "Hashes": "Data/Artifacts/Hashes.txt",
        },
    },

    "Extractors": {
        "AuthCols": ("has_gh_before", "has_gh_after", "gh_changed_3state", "pub_changed_3state", "attestation_before", "attestation_after", "release_gap_hours", "is_pypi"),
        "DeltaCols": ("net_net_http", "net_subprocess_exec", "net_env_cred_access", "net_filesystem", "net_encoded_blob", "net_install_hook", "ih_manifest_changed", "ih_scripts_added", "ih_install_hook_added", "ih_deps_added", "ih_setup_changed", "ih_hook_has_network", "ih_hook_has_exec", "semver_code"),
        "NpmHooks": ("preinstall", "install", "postinstall", "prepare", "prepublish", "prepublishOnly"),
        "SemverMap": {"same": 0, "patch": 1, "minor": 2, "major": 3},
        "SinkPatterns": {
            "net_net_http": (rb"\b(?:fetch|axios|https?\.request|urllib|requests\.(?:get|post|put|delete|request)|http\.client|socket\.connect|curl|wget)\b", True),
            "net_subprocess_exec": (rb"\b(?:child_process|execSync|spawnSync|execFile|subprocess\.(?:Popen|run|call|check_output)|os\.system|os\.popen)\b", False),
            "net_env_cred_access": (rb"(?:\b(?:process\.env|os\.environ|os\.getenv)\b|\.(?:ssh|npmrc|pypirc|aws|kube|docker)\b)", True),
            "net_filesystem": (rb"\b(?:fs\.(?:writeFile|writeFileSync|appendFile|unlink|rmSync|readFileSync)|shutil\.(?:copy|move|rmtree)|Path\([^)]*\)\.(?:write_text|write_bytes|unlink))\b", False),
            "net_encoded_blob": (rb"(?:Buffer\.from\s*\(\s*['\"][A-Za-z0-9+/=]{40,}|base64\.b64decode\s*\(\s*b?['\"][A-Za-z0-9+/=]{40,}|\b(?:atob|eval|Function|exec|compile)\s*\()", False),
            "net_install_hook": (rb"\b(?:preinstall|postinstall|install|prepare|cmdclass|EggInfo|InstallCommand)\b", False),
        },
    },

    "Audit": {
        "Seed": 42,
        "Strata2x1": {0: "Stratum 1: Broken Provenance (Cells 1+3)", 1: "Stratum 2: Preserved Provenance (Cells 2+4)"},
        "Cells2x2": {(0, 1): "Exploratory Cell 1 (Broken Prov, Delta+)", (1, 1): "Exploratory Cell 2 (Preserved Prov, Delta+)", (0, 0): "Exploratory Cell 3 (Broken Prov, Delta-)", (1, 0): "Exploratory Cell 4 (Preserved Prov, Delta-)"},
    },

    "Tests": {
    },
}
