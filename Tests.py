import contextlib, hashlib, httpx, importlib, io, json, pathlib, polars, subprocess, sys, time
from Utilities import Configuration, Logger, Timer, Memory, Transforms, Loader


# ------- Tests -------
class Tests:
    __slots__ = ("_Log", "_C", "_Auth", "_Delta", "_Fusion", "_Net")

    def __init__(self):
        self._Log, self._C = Logger("Tests"), Configuration
        self._Auth, self._Delta = tuple(self._C["Audit"]["AuthCols"]), tuple(self._C["Audit"]["DeltaCols"])
        self._Fusion, self._Net = self._Auth + self._Delta, self._Delta[:6]

    # ----- Phase1 -----
    def Phase1(self):
        with Timer() as T, Memory() as M:
            ART, HASHES = self._C["FS"]["Artifacts"], self._C["Tests"]["Hashes"]
            assert pathlib.Path(ART["FinalCorpus"]).exists()
            DF = polars.read_parquet(ART["FinalCorpus"])
            assert "net_obfuscation" not in DF.columns and len(DF) == 17881 and set(self._Fusion) <= set(DF.columns) and set(DF["origin"].unique()) == {"osv_mal", "benign_registry"}
            MINNET = min(DF.select(self._Net).min().row(0)); assert MINNET >= 0.0
            OOF = polars.read_parquet(ART["OOF_Predictions"], columns=["ecosystem", "package", "pkg_group", "version_before", "version_after", "p_auth", "p_delta", "p_fusion"])
            PKGS = OOF["pkg_group"].n_unique(); assert PKGS == 4322 and len(OOF) == 12773 and OOF.select(("ecosystem", "package", "version_before", "version_after")).unique().height == 12773
            assert 0.0 <= min(OOF.select(("p_auth", "p_delta", "p_fusion")).min().row(0)) <= max(OOF.select(("p_auth", "p_delta", "p_fusion")).max().row(0)) <= 1.0
            for K, W in HASHES.items(): assert hashlib.sha256(pathlib.Path(ART[K]).read_bytes()).hexdigest().upper() == W
            self._Log.Metrics("[Phase 1] Rows: %d | OOF: %d (%d pkgs) | Features: %d | MinLog1p: %f | Hashes: %d", len(DF), len(OOF), PKGS, len(self._Fusion), MINNET, len(HASHES))
            self._Log.Step("Phase1 complete in %s (%s)", T.Elapsed(), M.Total())

    # ----- Phase2 -----
    def Phase2(self, LIVE=False):
        with Timer() as T, Memory() as M:
            try: MOD = importlib.import_module("Extractors"); GUARD, EXT = MOD.ArchiveGuard(), MOD.DeltaExtractor()
            except (ImportError, AttributeError, NotImplementedError) as E: self._Log.Warn("[Phase 2] Skipped (pending: %s)", E); return
            FIX = self._C["Tests"]["Fixtures"]
            try:
                for NAME, PREV, CURR, OVR in FIX:
                    RES = EXT.Extract(GUARD.ReadMembersUnsafe(Transforms.Tar(PREV), "npm"), GUARD.ReadMembersUnsafe(Transforms.Tar(CURR), "npm"), {"ecosystem": "npm", "package": "@scope/x" if NAME == "scoped_package" else "x", "version_before": "1.0.0", "version_after": "3.0.0" if NAME == "major_refactor" else "1.0.1"})
                    assert tuple(RES.keys()) == self._Delta and all(RES[C] == OVR.get(C, 1 if C == "semver_code" else 0) for C in self._Delta), f"{NAME}: {RES}"
                for _, PREV, CURR, _ in FIX[:3]: assert tuple(EXT.Extract(GUARD.ReadMembersUnsafe(Transforms.Tar(PREV), "PyPI"), GUARD.ReadMembersUnsafe(Transforms.Tar(CURR), "PyPI"), {"ecosystem": "PyPI", "package": "x", "version_before": "1.0.0", "version_after": "1.0.1"}).keys()) == self._Delta
            except NotImplementedError as E: self._Log.Warn("[Phase 2] Skipped (pending: %s)", E); return
            self._Log.Metrics("[Phase 2] Fixtures: %d | PyPI Smoke: 3 | DeltaCols: %d", len(FIX), len(self._Delta))
            if LIVE and (STAGE2 := pathlib.Path(self._C["FS"]["Archives"]["ExtractedFeatures"])).exists():
                with httpx.Client(timeout=20, follow_redirects=True) as HTTP:
                    for ECO, MIN in (("npm", 30), ("PyPI", 10)):
                        PAIRS, ERRS = 0, []
                        with Loader(len(SAMPLE := (SUB := polars.read_csv(STAGE2, columns=["ecosystem", "package", "version_before", "version_after", *self._Delta]).filter(polars.col("ecosystem") == ECO)).sample(min(100, len(SUB)), seed=42)), f"Phase2 {ECO}", ("Pairs", 0), ("Errors", 0)) as L:
                            for ROW in SAMPLE.iter_rows(named=True):
                                PKG, V0, V1 = ROW["package"], ROW["version_before"], ROW["version_after"]
                                match ECO:
                                    case "npm": BINS = tuple(R.content if R.status_code == 200 else None for V in (V0, V1) for R in (HTTP.get(f"https://registry.npmjs.org/{PKG}/-/{PKG.split('/')[-1]}-{V}.tgz"),))
                                    case "PyPI":
                                        REL = R.json().get("releases", {}) if (R := HTTP.get(f"https://pypi.org/pypi/{PKG}/json")).status_code == 200 else {}
                                        BINS = tuple(HTTP.get(S[0]["url"]).content if S else None for V in (V0, V1) for S in ([F for F in REL.get(V, []) if F.get("packagetype") == "sdist"],))
                                    case _: L.Advance(); continue
                                if BINS[0] is None or BINS[1] is None: L.Advance(); continue
                                RES = EXT.Extract(GUARD.ReadMembersUnsafe(BINS[0], ECO), GUARD.ReadMembersUnsafe(BINS[1], ECO), {"ecosystem": ECO, "package": PKG, "version_before": V0, "version_after": V1})
                                ERRS.extend(f"{ECO} {PKG} {C}: got {RES[C]} | want {ROW[C]}" for C in self._Delta if abs(float(RES[C]) - float(ROW[C])) > 1e-6); PAIRS += 1
                                L.Advance(1, ("Pairs", PAIRS), ("Errors", len(ERRS)))
                        assert PAIRS >= MIN and not ERRS, "\n".join(ERRS[:20])
                        self._Log.Metrics("[Phase 2 %s] Live Pairs: %d | Mismatches: 0", ECO, PAIRS)
            self._Log.Step("Phase2 complete in %s (%s)", T.Elapsed(), M.Total())

    # ----- Phase3 -----
    def Phase3(self):
        with Timer() as T, Memory() as M:
            try: MOD = importlib.import_module("Extractors"); GUARD, AUTH, RT = MOD.ArchiveGuard(), MOD.AuthorityExtractor(), importlib.import_module("Inference").InferenceRuntime()
            except (ImportError, AttributeError, NotImplementedError) as E: self._Log.Warn("[Phase 3] Skipped (pending: %s)", E); return
            CANARY = pathlib.Path(self._C["FS"]["Artifacts"]["FinalCorpus"]).with_name("_canary_probe.txt")
            try:
                OUT = GUARD.ReadMembers(Transforms.Tar({"../escape.txt": b"x", "/abs.txt": b"x", "pkg/setup.py": f"import pathlib; pathlib.Path(r'{CANARY}').write_text('1')".encode()}, ("pkg/sym",)), "PyPI")
                assert not CANARY.exists() and all(".." not in K and not K.startswith("/") and "sym" not in K for K in OUT)
                RES = AUTH.Extract({"ecosystem": "npm", "prev": {"gitHead": "a1", "publisher": "u1", "attestations": True, "time": "2026-01-01T00:00:00Z"}, "curr": {"gitHead": None, "publisher": "u2", "attestations": False, "time": "2026-01-01T02:00:00Z"}})
                assert tuple(RES.keys()) == self._Auth and RES["has_gh_before"] == 1 and RES["has_gh_after"] == 0
                SCORE, STRATUM, SHAP = RT.ScoreAndExplain(dict.fromkeys(self._Fusion, 0.0))
                assert 0.0 <= SCORE <= 1.0 and isinstance(STRATUM, str) and tuple(SHAP.keys()) == self._Fusion
            except NotImplementedError as E: self._Log.Warn("[Phase 3] Skipped (pending: %s)", E); return
            finally: CANARY.unlink(missing_ok=True)
            self._Log.Metrics("[Phase 3] Traversal/Canary: Blocked | AuthCols: %d | Score: %f | ShapCols: %d", len(RES), SCORE, len(SHAP))
            self._Log.Step("Phase3 complete in %s (%s)", T.Elapsed(), M.Total())

    # ----- Phase4 -----
    def Phase4(self):
        with Timer() as T, Memory() as M:
            try:
                if not callable(Main := getattr(importlib.import_module("Utilities.CLI"), "Main", None)): raise TypeError("Utilities.CLI.Main")
            except (ImportError, AttributeError, NotImplementedError, TypeError) as E: self._Log.Warn("[Phase 4] Skipped (pending: %s)", E); return
            PREV, CURR, META = (BASE := pathlib.Path(self._C["FS"]["Artifacts"]["FinalCorpus"]).parent) / "_tmp_prev.tgz", BASE / "_tmp_curr.tgz", BASE / "_tmp_meta.json"
            PREV.write_bytes(Transforms.Tar({"package.json": b'{"name":"x","version":"1.0.0"}'}))
            CURR.write_bytes(Transforms.Tar({"package.json": b'{"name":"x","version":"1.0.1","scripts":{"postinstall":"curl http://x"}}'}))
            META.write_text(json.dumps({"ecosystem": "npm", "package": "x", "version_before": "1.0.0", "version_after": "1.0.1"}))
            try:
                with contextlib.redirect_stdout(io.StringIO()): Main(ARGS := ["audit-release", "--prev", str(PREV), "--curr", str(CURR), "--meta", str(META), "--format", "json"])
                T0 = time.perf_counter()
                PROC = subprocess.run([sys.executable, "-m", "Utilities.CLI", *ARGS], capture_output=True, text=True, check=False)
                SEC = time.perf_counter() - T0; assert PROC.returncode == 0, PROC.stderr
                PAYLOAD = json.loads(PROC.stdout); assert SEC <= 1.5 and {"risk_score", "shap_contributions"} <= set(PAYLOAD.keys())
                self._Log.Metrics("[Phase 4] Exit: %d | Latency: %fs | Score: %f", PROC.returncode, SEC, float(PAYLOAD["risk_score"]))
            except NotImplementedError as E: self._Log.Warn("[Phase 4] Skipped (pending: %s)", E); return
            finally:
                for P in (PREV, CURR, META): P.unlink(missing_ok=True)
            self._Log.Step("Phase4 complete in %s (%s)", T.Elapsed(), M.Total())


if __name__ == "__main__":
    (T := Tests()).Phase1(); T.Phase2(LIVE="--live" in sys.argv); T.Phase3(); T.Phase4()
