import lightgbm, numpy, pathlib, hashlib, polars
from typing import Any, cast
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from Utilities import Configuration, Logger, Memory, Timer, Transforms

# ------- Auditor ------- #
class Auditor:
    __slots__ = ("_Log", "_C", "_E")

    def __init__(self) -> None: self._Log, self._C, self._E = Logger("Auditor"), cast(dict[str, Any], Configuration["Audit"]), cast(dict[str, Any], Configuration["Extractors"])

    # --- Helpers --- #
    def _Fit(self, XTR: numpy.ndarray, YTR: numpy.ndarray, XVA: numpy.ndarray, YVA: numpy.ndarray) -> lightgbm.LGBMClassifier:
        return lightgbm.LGBMClassifier(metric="auc", num_leaves=31, max_depth=6, n_estimators=200, learning_rate=0.05, min_child_samples=20, scale_pos_weight=max(len(YTR) - (POS := max(int(YTR.sum()), 1)), 1) / POS, random_state=cast(int, self._C["Seed"]), n_jobs=-1, verbose=-1).fit(XTR, YTR, eval_X=XVA, eval_y=YVA, eval_metric="auc", callbacks=[lightgbm.early_stopping(50, True, verbose=False)])

    def _Evaluate(self, SUB: polars.DataFrame, SPLIT: str, GROUP: str, OUT: list[tuple[object, ...]]) -> None:
        if not len(PKG := SUB.group_by("pkg_group").agg([polars.col("label").max().alias("y"), polars.col("p_auth").mean().alias("p_auth"), polars.col("p_delta").mean().alias("p_delta"), polars.col("p_fusion").mean().alias("p_fusion")])): return
        Y, PA, PD, PF = PKG["y"].to_numpy(), PKG["p_auth"].to_numpy(), PKG["p_delta"].to_numpy(), PKG["p_fusion"].to_numpy()
        NPOS, NNEG, PRIOR = (NPOS := int(Y.sum())), len(Y) - NPOS, NPOS / len(Y)
        AUCA, AUCD, AUCF, PRF = (cast(float, roc_auc_score(Y, PA)), cast(float, roc_auc_score(Y, PD)), cast(float, roc_auc_score(Y, PF)), cast(float, average_precision_score(Y, PF))) if NPOS and NNEG else (float("nan"),) * 4
        self._Log.Metrics("[%-11s | %-42s] Rows: %s | Packages: %s/%s | Prior: %s%% | Auth: %s | Delta: %s | Fusion: %s | PR: %s", SPLIT, GROUP, len(SUB), NPOS, NNEG, PRIOR * 100.0, AUCA, AUCD, AUCF, PRF)
        OUT.append((SPLIT, GROUP, len(SUB), NPOS, NNEG, PRIOR, AUCA, AUCD, AUCF, PRF, AUCF - AUCA, AUCF - AUCD))

    # --- Pipeline Stages --- #
    def Finalize(self) -> None:
        with Timer() as T, Memory() as M:
            FS = cast(dict[str, dict[str, str]], Configuration["FS"])
            if not (INPQ := pathlib.Path(FS["Archives"]["CleanCorpus"])).exists(): self._Log.Warn("Missing %s", INPQ); return
            NRAW = len(RAW := polars.read_parquet(INPQ))
            DF = RAW.filter(polars.col("origin").is_in(("osv_mal", "benign_registry"))).with_columns([polars.col(C).log1p() for C in cast(tuple[str, ...], self._E["DeltaCols"])[:6]])
            del RAW
            assert "net_obfuscation" not in DF.columns, "Leakage error: net_obfuscation still present!"
            self._Log.Metrics("[Drop Draz] %s -> %s rows (dropped %s) | Unique Packages: %s", NRAW, len(DF), NRAW - len(DF), DF["pkg_group"].n_unique())
            self._Log.Step("[Corpus 2x2 Matrix]:%s", DF.group_by(("label", "prov_present", "delta_present")).agg([polars.len().alias("n_rows"), polars.col("pkg_group").n_unique().alias("n_Packages")]).sort(("label", "prov_present", "delta_present")))
            DF.write_parquet(OUTPQ := pathlib.Path(FS["Artifacts"]["FinalCorpus"]))
            self._Log.Metrics("[Saved] %s", OUTPQ)
            self._Log.Step("Finalize complete in %s (%s)", T.Elapsed(), M.Total())

    def Falsify(self) -> None:
        with Timer() as T, Memory() as M:
            ART = cast(dict[str, str], cast(dict[str, Any], Configuration["FS"])["Artifacts"])
            if not (PQPATH := pathlib.Path(ART["FinalCorpus"])).exists(): self._Log.Warn("Missing %s", PQPATH); return
            AUTHCOLS, SEED = cast(tuple[str, ...], self._E["AuthCols"]), cast(int, self._C["Seed"])
            FUSIONCOLS, NAUTH = AUTHCOLS + cast(tuple[str, ...], self._E["DeltaCols"]), len(AUTHCOLS)
            REPPATH, OOFPATH, SHAPPATH = pathlib.Path(ART["FalsificationReport"]), pathlib.Path(ART["OOF_Predictions"]), pathlib.Path(ART["ShapImportance"])

            DF = polars.read_parquet(PQPATH, columns=["ecosystem", "package", "pkg_group", "version_before", "version_after", "label", "origin", "prov_present", "delta_present", *FUSIONCOLS]).with_columns([polars.col("prov_present").cast(polars.Int8).alias("prov_int"), polars.col("delta_present").cast(polars.Int8).alias("delta_int")])
            assert set(DF["origin"].unique()) == {"osv_mal", "benign_registry"}, "Corpus integrity failure!"

            YALL, XALL = cast(tuple[numpy.ndarray, numpy.ndarray], Transforms.Quantize(DF["label"].to_numpy(), DF.select(FUSIONCOLS).to_numpy()))
            GALL, FOLDID = DF["pkg_group"].to_numpy(), numpy.empty(len(DF), dtype=numpy.uint8)
            for FIDX, (_, TEI) in enumerate(StratifiedGroupKFold(7, shuffle=True, random_state=SEED).split(XALL, YALL, GALL)): FOLDID[TEI] = FIDX
            TRDF, VADF, TEDF = DF.filter(TRMASK := FOLDID < 5), DF.filter(VAMASK := FOLDID == 5), DF.filter(TEMASK := FOLDID == 6)
            TRPackages, VAPackages, TEPackages = set(TRDF["pkg_group"]), set(VADF["pkg_group"]), set(TEDF["pkg_group"])
            assert not (TRPackages & VAPackages) and not (TRPackages & TEPackages) and not (VAPackages & TEPackages), "Package leakage detected!"
            XTR, XVA, XTE, YTR, GTR, YVA, YTE = XALL[TRMASK], XALL[VAMASK], XALL[TEMASK], YALL[TRMASK], GALL[TRMASK], YALL[VAMASK], YALL[TEMASK]
            self._Log.Step("Corpus & Split (0 overlap) -> Total: %s (%s Packages) | Train: %s (%s Packages, pos: %s) | Val: %s (%s Packages) | Test: %s (%s Packages, pos: %s)", len(DF), len(TRPackages) + len(VAPackages) + len(TEPackages), len(TRDF), len(TRPackages), int(YTR.sum()), len(VADF), len(VAPackages), len(TEDF), len(TEPackages), int(YTE.sum()))

            FEATMAP: dict[str, slice] = {"AuthOnly": slice(None, NAUTH), "DeltaOnly": slice(NAUTH, None), "Fusion": slice(None)}
            OOF: dict[str, numpy.ndarray] = {K: numpy.zeros(len(TRDF), dtype=numpy.float64) for K in FEATMAP}
            OOFSHAP, INNERSGKF = numpy.zeros((len(TRDF), len(FUSIONCOLS)), dtype=numpy.float64), StratifiedGroupKFold(5, shuffle=True, random_state=SEED + 1000)
            for FITI, OOFI in StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(XTR, YTR, GTR):
                INTR, INVA = FITI[(SPL := next(INNERSGKF.split(XTR[FITI], YTR[FITI], GTR[FITI])))[0]], FITI[SPL[1]]
                for MNAME, SL in FEATMAP.items():
                    CLF = self._Fit(XTR[INTR, SL], YTR[INTR], XTR[INVA, SL], YTR[INVA])
                    if MNAME == "Fusion": OOFSHAP[OOFI], OOF[MNAME][OOFI] = (RAWSHAP := cast(numpy.ndarray, CLF.predict(XTR[OOFI, SL], pred_contrib=True)))[:, :-1], 1.0 / (1.0 + numpy.exp(-RAWSHAP.sum(1)))
                    else: OOF[MNAME][OOFI] = cast(numpy.ndarray, CLF.predict_proba(XTR[OOFI, SL]))[:, 1]

            PROVTR, ABSSHAP = TRDF["prov_int"].to_numpy(), numpy.abs(OOFSHAP)
            (SHAPDF := polars.DataFrame([(FEAT, "Authority" if FEAT in AUTHCOLS else "Delta", cast(float, MGLOB[I]), cast(float, MP0[I]), cast(float, MP1[I])) for MGLOB, MP0, MP1 in ((ABSSHAP.mean(0), ABSSHAP[PROVTR == 0].mean(0), ABSSHAP[PROVTR == 1].mean(0)),) for I, FEAT in enumerate(FUSIONCOLS)], schema=("feature", "family", "mean_abs_shap_global", "mean_abs_shap_broken_prov", "mean_abs_shap_preserved_prov"), orient="row").sort("mean_abs_shap_global", descending=True)).write_csv(SHAPPATH)
            self._Log.Step("Top 10 |SHAP| Features: %s", SHAPDF.head(10).with_columns([polars.col(C).round(4) for C in ("mean_abs_shap_global", "mean_abs_shap_broken_prov", "mean_abs_shap_preserved_prov")]))

            (OOFDF := TRDF.select(["ecosystem", "package", "pkg_group", "version_before", "version_after", "label", "prov_int", "delta_int"]).with_columns([polars.Series("p_auth", OOF["AuthOnly"]), polars.Series("p_delta", OOF["DeltaOnly"]), polars.Series("p_fusion", OOF["Fusion"])])).write_parquet(OOFPATH)
            REPROWS: list[tuple[object, ...]] = []
            self._Evaluate(OOFDF, "OOF_5Fold", "Global (All Packages)", REPROWS)
            for PV, SNAME in cast(dict[int, str], self._C["Strata2x1"]).items(): self._Evaluate(OOFDF.filter(polars.col("prov_int") == PV), "OOF_5Fold", SNAME, REPROWS)
            for (PV, DV), CNAME in cast(dict[tuple[int, int], str], self._C["Cells2x2"]).items(): self._Evaluate(OOFDF.filter((polars.col("prov_int") == PV) & (polars.col("delta_int") == DV)), "OOF_5Fold", CNAME, REPROWS)

            FULLMODS = {K: self._Fit(XTR[:, SL], YTR, XVA[:, SL], YVA) for K, SL in FEATMAP.items()}
            CALTE = cast(numpy.ndarray, IsotonicRegression(out_of_bounds="clip").fit(cast(numpy.ndarray, FULLMODS["Fusion"].predict_proba(XVA))[:, 1], YVA).transform(cast(numpy.ndarray, FULLMODS["Fusion"].predict_proba(XTE))[:, 1]))
            TEEVAL = TEDF.select(["ecosystem", "package", "pkg_group", "label", "prov_int", "delta_int"]).with_columns([polars.Series("p_auth", cast(numpy.ndarray, FULLMODS["AuthOnly"].predict_proba(XTE[:, FEATMAP["AuthOnly"]]))[:, 1]), polars.Series("p_delta", cast(numpy.ndarray, FULLMODS["DeltaOnly"].predict_proba(XTE[:, FEATMAP["DeltaOnly"]]))[:, 1]), polars.Series("p_fusion", CALTE)])
            self._Evaluate(TEEVAL, "HeldOutTest", "Global (All Packages)", REPROWS)
            for PV, SNAME in cast(dict[int, str], self._C["Strata2x1"]).items(): self._Evaluate(TEEVAL.filter(polars.col("prov_int") == PV), "HeldOutTest", SNAME, REPROWS)
            YPOS, YNEG = YTE == 1, YTE == 0
            for THR in (0.50, 0.85):
                PRED = CALTE >= THR
                self._Log.Metrics("[Test Calibrated] Threshold: %s | Recall: %s%% | FPR: %s%%", THR, (int(numpy.sum(PRED & YPOS)) / max(int(YPOS.sum()), 1)) * 100.0, (int(numpy.sum(PRED & YNEG)) / max(int(YNEG.sum()), 1)) * 100.0)

            polars.DataFrame(REPROWS, schema=("split", "stratum", "n_rows", "n_pos_Packages", "n_neg_Packages", "pkg_prior", "auth_auc", "delta_auc", "fusion_auc", "fusion_pr_auc", "dauc_f_vs_a", "dauc_f_vs_d"), orient="row").write_csv(REPPATH)
            for P in (REPPATH, OOFPATH, SHAPPATH): self._Log.Metrics("[Saved] %s", P)
            pathlib.Path((ART := Configuration["FS"]["Artifacts"])["Hashes"]).write_text("\n".join(f"{hashlib.sha256((P := pathlib.Path(ART[K])).read_bytes()).hexdigest().upper()}  {P.name}" for K in ("FinalCorpus", "OOF_Predictions", "FalsificationReport", "ShapImportance")) + "\n", encoding="utf-8")
            self._Log.Step("Falsify complete in %s (%s)", T.Elapsed(), M.Total())

if __name__ == "__main__":
    (A := Auditor()).Finalize()
    A.Falsify()
