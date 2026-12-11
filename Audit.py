import lightgbm, math, numpy, pathlib, polars
from typing import Any, cast
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from Utilities import Logger, Timer, Memory, Configuration


# ------- Auditor -------
class Auditor:
    __slots__ = ("_Log", "_C")

    def __init__(self) -> None: self._Log, self._C = Logger("Auditor"), cast(dict[str, Any], Configuration["Audit"])

    @staticmethod
    def _FitLGB(XTR: numpy.ndarray, YTR: numpy.ndarray, XVA: numpy.ndarray | None = None, YVA: numpy.ndarray | None = None, NEST: int = 200, SEED: int = 42) -> lightgbm.LGBMClassifier:
        POS = max(int(YTR.sum()), 1)
        CLF = lightgbm.LGBMClassifier(metric="auc", num_leaves=31, max_depth=6, n_estimators=NEST, learning_rate=0.05, min_child_samples=20, scale_pos_weight=max(len(YTR) - POS, 1) / POS, random_state=SEED, n_jobs=-1, verbose=-1)
        return CLF.fit(XTR, YTR, eval_X=XVA, eval_y=YVA, eval_metric="auc", callbacks=[lightgbm.early_stopping(stopping_rounds=50, first_metric_only=True, verbose=False)]) if XVA is not None and YVA is not None else CLF.fit(XTR, YTR)

    def _EvalPkg(self, SUB: polars.DataFrame, SPLIT: str, GROUP: str, OUT: list[tuple[object, ...]], RNG: numpy.random.Generator, BUFS: tuple[numpy.ndarray, numpy.ndarray, numpy.ndarray]) -> None:
        PKGDF = SUB.group_by("pkg_group").agg([polars.len().alias("n_rows"), polars.col("label").max().alias("y"), polars.col("p_auth").mean().alias("p_auth"), polars.col("p_delta").mean().alias("p_delta"), polars.col("p_fusion").mean().alias("p_fusion")]).sort("pkg_group")
        Y, PA, PD, PF = PKGDF["y"].to_numpy(), PKGDF["p_auth"].to_numpy(), PKGDF["p_delta"].to_numpy(), PKGDF["p_fusion"].to_numpy()
        NPOS, NNEG, PRIOR = int(Y.sum()), int((Y == 0).sum()), cast(float, Y.mean())
        if len(numpy.unique(Y)) < 2:
            AUCA = LOA = HIA = AUCD = LOD = HID = AUCF = LOF = HIF = DFA = PFA = DFD = PFD = PRF = float("nan")
        else:
            AUCA, AUCD, AUCF = cast(float, roc_auc_score(Y, PA)), cast(float, roc_auc_score(Y, PD)), cast(float, roc_auc_score(Y, PF))
            POSIDX, NEGIDX, (SA, SD, SF) = numpy.where(Y == 1)[0], numpy.where(Y == 0)[0], BUFS
            for I in range(len(SA)):
                IDX = numpy.concatenate((RNG.choice(POSIDX, len(POSIDX), replace=True), RNG.choice(NEGIDX, len(NEGIDX), replace=True)))
                YB = Y[IDX]
                SA[I], SD[I], SF[I] = cast(float, roc_auc_score(YB, PA[IDX])), cast(float, roc_auc_score(YB, PD[IDX])), cast(float, roc_auc_score(YB, PF[IDX]))
            LOA, HIA = cast(float, numpy.percentile(SA, 2.5)), cast(float, numpy.percentile(SA, 97.5))
            LOD, HID = cast(float, numpy.percentile(SD, 2.5)), cast(float, numpy.percentile(SD, 97.5))
            LOF, HIF = cast(float, numpy.percentile(SF, 2.5)), cast(float, numpy.percentile(SF, 97.5))
            DFA, DFD = AUCF - AUCA, AUCF - AUCD
            PFA = max(2.0 * min(cast(float, numpy.mean((SF - SA) <= 0.0)), cast(float, numpy.mean((SF - SA) >= 0.0))), 1.0 / len(SA))
            PFD = max(2.0 * min(cast(float, numpy.mean((SF - SD) <= 0.0)), cast(float, numpy.mean((SF - SD) >= 0.0))), 1.0 / len(SD))
            PRF = cast(float, average_precision_score(Y, PF))
        Q = max(1.0 - PRIOR, 0.01)
        CA, CB, CF = (PA >= cast(float, numpy.quantile(PA, Q))) == (Y == 1), (PD >= cast(float, numpy.quantile(PD, Q))) == (Y == 1), (PF >= cast(float, numpy.quantile(PF, Q))) == (Y == 1)
        match (N01 := int(numpy.sum(~CA & CF))) + (N10 := int(numpy.sum(CA & ~CF))):
            case 0: MCNFA = 1.0
            case TOT if TOT < 25: MCNFA = min(1.0, 2.0 * sum(math.comb(TOT, I) for I in range(min(N01, N10) + 1)) * (0.5 ** TOT))
            case TOT: MCNFA = math.erfc(math.sqrt(((abs(N01 - N10) - 1.0) ** 2) / TOT / 2.0))
        match (N01 := int(numpy.sum(~CB & CF))) + (N10 := int(numpy.sum(CB & ~CF))):
            case 0: MCNFD = 1.0
            case TOT if TOT < 25: MCNFD = min(1.0, 2.0 * sum(math.comb(TOT, I) for I in range(min(N01, N10) + 1)) * (0.5 ** TOT))
            case TOT: MCNFD = math.erfc(math.sqrt(((abs(N01 - N10) - 1.0) ** 2) / TOT / 2.0))
        self._Log.Metrics("[%-11s | %-45s | rows=%d pkgs=%d/%d prior=%.1f pct] Auth=%.3f [%.3f,%.3f] | Delta=%.3f [%.3f,%.3f] | Fusion=%.3f [%.3f,%.3f] PR=%.3f | Boot dAUC(F-A=%+.3f p=%.3g, F-D=%+.3f p=%.3g) | McNemar(p=%.3g, p=%.3g)", SPLIT, GROUP, len(SUB), NPOS, NNEG, PRIOR * 100.0, AUCA, LOA, HIA, AUCD, LOD, HID, AUCF, LOF, HIF, PRF, DFA, PFA, DFD, PFD, MCNFA, MCNFD)
        OUT.append((SPLIT, GROUP, len(SUB), NPOS, NNEG, PRIOR, AUCA, LOA, HIA, AUCD, LOD, HID, AUCF, LOF, HIF, PRF, DFA, PFA, DFD, PFD, MCNFA, MCNFD))

    def Finalize(self) -> None:
        with Timer() as T, Memory() as M:
            FS = Configuration["FS"]
            INPQ = pathlib.Path(FS["Archives"]["CleanCorpus"])
            if not INPQ.exists(): self._Log.Warn("Missing %s", INPQ); return
            OUTPQ, NETCOLS = pathlib.Path(FS["Artifacts"]["FinalCorpus"]), cast(tuple[str, ...], self._C["DeltaCols"])[:6]
            RAW = polars.read_parquet(INPQ)
            DF = RAW.filter(polars.col("origin").is_in(("osv_mal", "benign_registry"))).with_columns([polars.col(C).log1p() for C in NETCOLS])
            assert "net_obfuscation" not in DF.columns, "Leakage error: net_obfuscation still present!"
            self._Log.Metrics("[Drop Draz] %d -> %d rows (dropped %d) | Unique Pkgs: %d", len(RAW), len(DF), len(RAW) - len(DF), DF["pkg_group"].n_unique())
            self._Log.Step("[Corpus 2x2 Matrix]:%s", DF.group_by(("label", "prov_present", "delta_present")).agg([polars.len().alias("n_rows"), polars.col("pkg_group").n_unique().alias("n_pkgs")]).sort(("label", "prov_present", "delta_present")))
            DF.write_parquet(OUTPQ)
            self._Log.Metrics("[Saved] %s", OUTPQ)
            self._Log.Step("Finalize complete in %s (%s)", T.Elapsed(), M.Total())

    def Falsify(self) -> None:
        with Timer() as T, Memory() as M:
            ART = Configuration["FS"]["Artifacts"]
            PQPATH = pathlib.Path(ART["FinalCorpus"])
            if not PQPATH.exists(): self._Log.Warn("Missing %s", PQPATH); return
            AUTHCOLS, DELTACOLS = cast(tuple[str, ...], self._C["AuthCols"]), cast(tuple[str, ...], self._C["DeltaCols"])
            STRATA2X1, CELLS2X2 = cast(dict[int, str], self._C["Strata2x1"]), cast(dict[tuple[int, int], str], self._C["Cells2x2"])
            FUSIONCOLS = AUTHCOLS + DELTACOLS
            AUTHIDX, DELTAIDX, FUSIONIDX = tuple(range(len(AUTHCOLS))), tuple(range(len(AUTHCOLS), len(FUSIONCOLS))), tuple(range(len(FUSIONCOLS)))

            REPPATH, OOFPATH, SHAPPATH = pathlib.Path(ART["FalsificationReport"]), pathlib.Path(ART["OOF_Predictions"]), pathlib.Path(ART["ShapImportance"])
            DF = polars.read_parquet(PQPATH).with_columns([polars.col("prov_present").cast(polars.Int8).alias("prov_int"), polars.col("delta_present").cast(polars.Int8).alias("delta_int")])
            assert "net_obfuscation" not in DF.columns and set(DF["origin"].unique()) == {"osv_mal", "benign_registry"}, "Corpus integrity failure!"
            DF = DF.join(polars.concat([DF.select(["pkg_group", polars.col("version_before").alias("ver")]), DF.select(["pkg_group", polars.col("version_after").alias("ver")])]).group_by("pkg_group").agg(polars.col("ver").n_unique().alias("obs_versions")), on="pkg_group", how="left")

            YALL, GALL, XALL = DF["label"].to_numpy(), DF["pkg_group"].to_numpy(), DF.select(FUSIONCOLS).to_numpy().astype(numpy.float32, copy=False)
            FOLDID = numpy.empty(len(DF), dtype=numpy.int32)
            for FIDX, SPLIT in enumerate(StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=42).split(XALL, YALL, GALL)): FOLDID[SPLIT[1]] = FIDX
            TRMASK, VAMASK, TEMASK = FOLDID < 5, FOLDID == 5, FOLDID == 6
            TRDF, VADF, TEDF = DF.filter(polars.Series(TRMASK)), DF.filter(polars.Series(VAMASK)), DF.filter(polars.Series(TEMASK))
            TRPKGS, VAPKGS, TEPKGS = set(TRDF["pkg_group"]), set(VADF["pkg_group"]), set(TEDF["pkg_group"])
            assert not (TRPKGS & VAPKGS) and not (TRPKGS & TEPKGS) and not (VAPKGS & TEPKGS), "Package leakage detected!"
            self._Log.Step("Corpus & Split (0 overlap) -> Total: %d (%d pkgs) | Train: %d (%d pkgs, pos=%d) | Val: %d (%d pkgs) | Test: %d (%d pkgs, pos=%d)", len(DF), DF["pkg_group"].n_unique(), len(TRDF), len(TRPKGS), int(YALL[TRMASK].sum()), len(VADF), len(VAPKGS), len(TEDF), len(TEPKGS), int(YALL[TEMASK].sum()))

            XTR, XVA, XTE, YTR, GTR, YVA, YTE = XALL[TRMASK], XALL[VAMASK], XALL[TEMASK], YALL[TRMASK], GALL[TRMASK], YALL[VAMASK], YALL[TEMASK]
            FEATMAP = {"AuthOnly": AUTHIDX, "DeltaOnly": DELTAIDX, "Fusion": FUSIONIDX}
            OOF: dict[str, numpy.ndarray] = {K: numpy.zeros(len(TRDF), dtype=numpy.float64) for K in FEATMAP}
            OOFSHAP = numpy.zeros((len(TRDF), len(FUSIONCOLS)), dtype=numpy.float64)
            ITERS: dict[str, list[int]] = {K: [] for K in FEATMAP}
            INNERSGKF = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=1042)
            for FIDX, (FITI, OOFI) in enumerate(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42).split(XTR, YTR, GTR)):
                INTRREL, INVAREL = next(INNERSGKF.split(XTR[FITI], YTR[FITI], GTR[FITI]))
                INTR, INVA = FITI[INTRREL], FITI[INVAREL]
                for MNAME, CIDX in FEATMAP.items():
                    CLF = self._FitLGB(XTR[INTR][:, CIDX], YTR[INTR], XTR[INVA][:, CIDX], YTR[INVA], SEED=42 + FIDX)
                    ITERS[MNAME].append(int(CLF.best_iteration_ or 0))
                    OOF[MNAME][OOFI] = cast(numpy.ndarray, CLF.predict_proba(XTR[OOFI][:, CIDX]))[:, 1]
                    if MNAME == "Fusion": OOFSHAP[OOFI] = cast(numpy.ndarray, CLF.predict(XTR[OOFI][:, CIDX], pred_contrib=True))[:, :-1]
            self._Log.Metrics("[Early-Stopping Iterations] Auth=%s | Delta=%s | Fusion=%s", ITERS["AuthOnly"], ITERS["DeltaOnly"], ITERS["Fusion"])

            PROVTR, ABSSHAP = TRDF["prov_int"].to_numpy(), numpy.abs(OOFSHAP)
            SHAPDF = polars.DataFrame([(FEAT, "Authority" if FEAT in AUTHCOLS else "Delta", cast(float, ABSSHAP[:, I].mean()), cast(float, ABSSHAP[PROVTR == 0, I].mean()), cast(float, ABSSHAP[PROVTR == 1, I].mean())) for I, FEAT in enumerate(FUSIONCOLS)], schema=("feature", "family", "mean_abs_shap_global", "mean_abs_shap_broken_prov", "mean_abs_shap_preserved_prov"), orient="row").sort("mean_abs_shap_global", descending=True)
            SHAPDF.write_csv(SHAPPATH)
            self._Log.Step("Top 10 |SHAP| Features:%s", SHAPDF.head(10).with_columns([polars.col(C).round(4) for C in ("mean_abs_shap_global", "mean_abs_shap_broken_prov", "mean_abs_shap_preserved_prov")]))

            OOFDF = TRDF.select(["ecosystem", "package", "pkg_group", "version_before", "version_after", "label", "consecutive", "obs_versions", "prov_int", "delta_int"]).with_columns([polars.Series("p_auth", OOF["AuthOnly"]), polars.Series("p_delta", OOF["DeltaOnly"]), polars.Series("p_fusion", OOF["Fusion"])])
            OOFDF.write_parquet(OOFPATH)
            REPROWS: list[tuple[object, ...]] = []
            RNG, BUFS = numpy.random.default_rng(42), (numpy.empty(1000), numpy.empty(1000), numpy.empty(1000))
            self._EvalPkg(OOFDF, "OOF_5Fold", "Global (All Packages)", REPROWS, RNG, BUFS)
            for PV, SNAME in STRATA2X1.items(): self._EvalPkg(OOFDF.filter(polars.col("prov_int") == PV), "OOF_5Fold", SNAME, REPROWS, RNG, BUFS)
            self._EvalPkg(OOFDF.filter(polars.col("obs_versions") <= 2), "OOF_5Fold", "Maturity: Short-History (<=2 obs versions)", REPROWS, RNG, BUFS)
            self._EvalPkg(OOFDF.filter(polars.col("obs_versions") >= 5), "OOF_5Fold", "Maturity: Established (>=5 obs versions)", REPROWS, RNG, BUFS)
            self._EvalPkg(OOFDF.filter(polars.col("package") != "@yeaft/webchat-agent"), "OOF_5Fold", "Sensitivity: Excl. @yeaft/webchat-agent", REPROWS, RNG, BUFS)
            self._EvalPkg(OOFDF.filter((polars.col("prov_int") == 1) & (polars.col("delta_int") == 0) & (polars.col("consecutive") == 1)), "OOF_5Fold", "Sensitivity: Cell 4 (consecutive=1)", REPROWS, RNG, BUFS)
            TOP10C4 = OOFDF.filter((polars.col("prov_int") == 1) & (polars.col("delta_int") == 0) & (polars.col("label") == 1)).group_by("package").len().sort("len", descending=True).head(10)["package"].to_list()
            self._EvalPkg(OOFDF.filter((polars.col("prov_int") == 1) & (polars.col("delta_int") == 0) & (~polars.col("package").is_in(TOP10C4))), "OOF_5Fold", "Sensitivity: Cell 4 (excl. top-10)", REPROWS, RNG, BUFS)
            for (PV, DV), CNAME in CELLS2X2.items(): self._EvalPkg(OOFDF.filter((polars.col("prov_int") == PV) & (polars.col("delta_int") == DV)), "OOF_5Fold", CNAME, REPROWS, RNG, BUFS)

            FIXEDOOF: dict[str, numpy.ndarray] = {K: numpy.zeros(len(TRDF), dtype=numpy.float64) for K in FEATMAP}
            for FIDX, (FITI, OOFI) in enumerate(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42).split(XTR, YTR, GTR)):
                for MNAME, NEST in (("AuthOnly", 30), ("DeltaOnly", 30), ("Fusion", 100)):
                    FIXEDOOF[MNAME][OOFI] = cast(numpy.ndarray, self._FitLGB(XTR[FITI][:, FEATMAP[MNAME]], YTR[FITI], NEST=NEST, SEED=42 + FIDX).predict_proba(XTR[OOFI][:, FEATMAP[MNAME]]))[:, 1]
            self._EvalPkg(TRDF.select(["pkg_group", "label"]).with_columns([polars.Series("p_auth", FIXEDOOF["AuthOnly"]), polars.Series("p_delta", FIXEDOOF["DeltaOnly"]), polars.Series("p_fusion", FIXEDOOF["Fusion"])]), "FixedIter", "Global (Auth=30, Delta=30, Fusion=100)", REPROWS, RNG, BUFS)

            FULLMODS = {K: self._FitLGB(XTR[:, CIDX], YTR, XVA[:, CIDX], YVA, SEED=42) for K, CIDX in FEATMAP.items()}
            CALTE = cast(numpy.ndarray, IsotonicRegression(out_of_bounds="clip").fit(cast(numpy.ndarray, FULLMODS["Fusion"].predict_proba(XVA))[:, 1], YVA).transform(cast(numpy.ndarray, FULLMODS["Fusion"].predict_proba(XTE))[:, 1]))
            TEEVAL = TEDF.select(["ecosystem", "package", "pkg_group", "label", "prov_int", "delta_int"]).with_columns([polars.Series("p_auth", cast(numpy.ndarray, FULLMODS["AuthOnly"].predict_proba(XTE[:, AUTHIDX]))[:, 1]), polars.Series("p_delta", cast(numpy.ndarray, FULLMODS["DeltaOnly"].predict_proba(XTE[:, DELTAIDX]))[:, 1]), polars.Series("p_fusion", CALTE)])
            self._EvalPkg(TEEVAL, "HeldOutTest", "Global (All Packages)", REPROWS, RNG, BUFS)
            for PV, SNAME in STRATA2X1.items(): self._EvalPkg(TEEVAL.filter(polars.col("prov_int") == PV), "HeldOutTest", SNAME, REPROWS, RNG, BUFS)
            for THR in (0.50, 0.85):
                PRED = CALTE >= THR
                TPR = float(numpy.sum(PRED & (YTE == 1))) / max(int(numpy.sum(YTE == 1)), 1)
                FPR = float(numpy.sum(PRED & (YTE == 0))) / max(int(numpy.sum(YTE == 0)), 1)
                self._Log.Metrics("[Test Calibrated @ thr=%.2f] Recall=%.1f pct | FPR=%.3f pct | Precision @ 0.1 pct base rate=%.2f pct", THR, TPR * 100.0, FPR * 100.0, ((TPR * 0.001) / max(TPR * 0.001 + FPR * 0.999, 1e-12)) * 100.0)

            polars.DataFrame(REPROWS, schema=("split", "stratum", "n_rows", "n_pos_pkgs", "n_neg_pkgs", "pkg_prior", "auth_auc", "auth_ci_lo", "auth_ci_hi", "delta_auc", "delta_ci_lo", "delta_ci_hi", "fusion_auc", "fusion_ci_lo", "fusion_ci_hi", "fusion_pr_auc", "boot_dauc_f_vs_a", "boot_p_f_vs_a", "boot_dauc_f_vs_d", "boot_p_f_vs_d", "mcnemar_p_fusion_vs_auth", "mcnemar_p_fusion_vs_delta"), orient="row").write_csv(REPPATH)
            for P in (REPPATH, OOFPATH, SHAPPATH): self._Log.Metrics("[Saved] %s", P)
            self._Log.Step("Falsify complete in %s (%s)", T.Elapsed(), M.Total())


if __name__ == "__main__":
    (A := Auditor()).Finalize()
    A.Falsify()
