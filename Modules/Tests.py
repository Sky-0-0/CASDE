import contextlib, hashlib, importlib, io, orjson, pathlib, polars, sys
if (ROOT := str(pathlib.Path(__file__).resolve().parents[1])) not in sys.path: sys.path.insert(0, ROOT)
from Utilities import Configuration, Logger, Memory, Timer, Transforms


# ------- Tests ------- #
class Tests:
    __slots__ = ("_Log", "_C", "_Auth", "_Delta", "_Fusion", "_Net")

    def __init__(self) -> None:
        self._Log, self._C = Logger("Tests"), Configuration
        self._Auth, self._Delta = tuple(self._C["Extractors"]["AuthCols"]), tuple(self._C["Extractors"]["DeltaCols"])
        self._Fusion, self._Net = self._Auth + self._Delta, self._Delta[:6]

    # --- Phase 1: Corpus & Audit Artifacts --- #
    def Phase1(self) -> None:
        with Timer() as T, Memory() as M:
            ART = self._C["FS"]["Artifacts"]
            CORPUS, HPATH = pathlib.Path(ART["FinalCorpus"]), pathlib.Path(ART["Hashes"])
            assert CORPUS.exists() and HPATH.exists()
            SCHEMA = polars.read_parquet_schema(CORPUS)
            assert "net_obfuscation" not in SCHEMA and set(self._Fusion) <= set(SCHEMA)
            DF = polars.read_parquet(CORPUS, columns=["pkg_group", "origin", *self._Net])
            CORPUSPKGS, MINNET = DF["pkg_group"].n_unique(), min(DF.select(self._Net).min().row(0))
            assert len(DF) == 17881 and CORPUSPKGS == 6053 and set(DF["origin"].unique()) == {"osv_mal", "benign_registry"} and MINNET >= 0.0
            OOF = polars.read_parquet(ART["OOF_Predictions"], columns=["ecosystem", "package", "pkg_group", "version_before", "version_after", "p_auth", "p_delta", "p_fusion"])
            OOFPKGS, PROBS = OOF["pkg_group"].n_unique(), OOF.select(("p_auth", "p_delta", "p_fusion"))
            assert OOFPKGS == 4322 and len(OOF) == 12773 and OOF.select(("ecosystem", "package", "version_before", "version_after")).unique().height == 12773
            assert 0.0 <= min(PROBS.min().row(0)) <= max(PROBS.max().row(0)) <= 1.0
            ENTRIES = [LINE.strip().split(None, 1) for LINE in HPATH.read_text(encoding="utf-8").splitlines() if LINE.strip()]
            assert len(ENTRIES) == 4
            for DIGEST, FNAME in ENTRIES: assert hashlib.sha256((CORPUS.parent / FNAME.strip()).read_bytes()).hexdigest().upper() == DIGEST.upper()
            self._Log.Metrics("[Phase 1] Rows: %s | Packages: %s | OOF: %s (%s pkgs) | Features: %s | Hashes: %s", len(DF), CORPUSPKGS, len(OOF), OOFPKGS, len(self._Fusion), len(ENTRIES))
            self._Log.Step("Phase1 complete in %s (%s)", T.Elapsed(), M.Total())

    # --- Phase 2: In-Memory Archive Guard --- #
    def Phase2(self) -> None:
        with Timer() as T, Memory() as M:
            CANARY = pathlib.Path(self._C["FS"]["Artifacts"]["FinalCorpus"]).with_name("_canary_probe.txt")
            try:
                GUARD = importlib.import_module("Modules.Extractors").ArchiveGuard()
                OUT = GUARD.Read(Transforms.Tar({"../escape.txt": b"x", "/abs.txt": b"x", "pkg/setup.py": f"import pathlib; pathlib.Path(r'{CANARY}').write_text('1')".encode()}, ("pkg/sym",)), "PyPI")
                assert not CANARY.exists() and any(K.endswith("setup.py") for K in OUT) and all(".." not in K and not K.startswith("/") and "sym" not in K for K in OUT)
            except NotImplementedError as E: self._Log.Step("[Phase 2] Skipped (PENDING: %s)", E); return
            except (ImportError, AttributeError) as E: self._Log.Exception("[Phase 2] Broken interface: %s", E); return
            finally: CANARY.unlink(missing_ok=True)
            self._Log.Metrics("[Phase 2] Guard: Blocked | Members: %s", len(OUT))
            self._Log.Step("Phase2 complete in %s (%s)", T.Elapsed(), M.Total())

    # --- Phase 3: Capability-Delta Extractors --- #
    def Phase3(self) -> None:
        with Timer() as T, Memory() as M:
            try:
                MOD = importlib.import_module("Modules.Extractors")
                GUARD, EXT, FIXDIR, TARS = MOD.ArchiveGuard(), MOD.DeltaExtractor(), pathlib.Path(__file__).resolve().parents[1] / "Fixtures", []
                FIXS = sorted(P for P in FIXDIR.iterdir() if P.is_dir()) if FIXDIR.exists() else []
                for I, FDIR in enumerate(FIXS):
                    NAME = FDIR.name
                    PREV = {P.relative_to(FDIR / "prev").as_posix(): P.read_bytes() for P in (FDIR / "prev").rglob("*") if P.is_file()}
                    CURR = {P.relative_to(FDIR / "curr").as_posix(): P.read_bytes() for P in (FDIR / "curr").rglob("*") if P.is_file()}
                    OVR = orjson.loads((FDIR / "expected.json").read_bytes()) if (FDIR / "expected.json").exists() else {}
                    TP, TC = Transforms.Tar(PREV), Transforms.Tar(CURR)
                    if I < 3: TARS.append((TP, TC))
                    RES = EXT.Extract(GUARD.Read(TP, "npm"), GUARD.Read(TC, "npm"), {"ecosystem": "npm", "package": "@scope/x" if NAME == "scoped_package" else "x", "version_before": "1.0.0", "version_after": "2.0.0" if NAME == "clean_major" else ("1.1.0" if NAME == "clean_minor" else "1.0.1")})
                    assert tuple(RES.keys()) == self._Delta and all(RES[C] == OVR.get(C, 1 if C == "semver_code" else 0) for C in self._Delta), f"{NAME}: {RES}"
                for TP, TC in TARS:
                    PYRES = EXT.Extract(GUARD.Read(TP, "PyPI"), GUARD.Read(TC, "PyPI"), {"ecosystem": "PyPI", "package": "x", "version_before": "1.0.0", "version_after": "1.0.1"})
                    assert tuple(PYRES.keys()) == self._Delta
            except NotImplementedError as E: self._Log.Step("[Phase 3] Skipped (PENDING: %s)", E); return
            except (ImportError, AttributeError) as E: self._Log.Exception("[Phase 3] Broken interface: %s", E); return
            self._Log.Metrics("[Phase 3] Fixtures: %s | PyPI Smoke: %s | DeltaCols: %s", len(FIXS), len(TARS), len(self._Delta))
            self._Log.Step("Phase3 complete in %s (%s)", T.Elapsed(), M.Total())

    # --- Phase 4: Release-Authority Extractor --- #
    def Phase4(self) -> None:
        with Timer() as T, Memory() as M:
            try:
                AUTH = importlib.import_module("Modules.Extractors").AuthorityExtractor()
                RES = AUTH.Extract({"ecosystem": "npm", "prev": {"gitHead": "a1", "publisher": "u1", "attestations": True, "time": "2026-01-01T00:00:00Z"}, "curr": {"gitHead": None, "publisher": "u2", "attestations": False, "time": "2026-01-01T02:00:00Z"}})
                assert tuple(RES.keys()) == self._Auth and RES["has_gh_before"] == 1 and RES["has_gh_after"] == 0 and RES["gh_changed_3state"] == 1 and RES["pub_changed_3state"] == 1
            except NotImplementedError as E: self._Log.Step("[Phase 4] Skipped (PENDING: %s)", E); return
            except (ImportError, AttributeError) as E: self._Log.Exception("[Phase 4] Broken interface: %s", E); return
            self._Log.Metrics("[Phase 4] AuthCols: %s | Gap: %s", len(RES), RES["release_gap_hours"])
            self._Log.Step("Phase4 complete in %s (%s)", T.Elapsed(), M.Total())

    # --- Phase 5: Inference & TreeSHAP Runtime --- #
    def Phase5(self) -> None:
        with Timer() as T, Memory() as M:
            try:
                RT = importlib.import_module("Modules.Inference").InferenceRuntime()
                SCORE, STRATUM, SHAP = RT.ScoreAndExplain(dict.fromkeys(self._Fusion, 0.0))
                assert 0.0 <= SCORE <= 1.0 and isinstance(STRATUM, str) and tuple(SHAP.keys()) == self._Fusion
            except NotImplementedError as E: self._Log.Step("[Phase 5] Skipped (PENDING: %s)", E); return
            except (ImportError, AttributeError) as E: self._Log.Exception("[Phase 5] Broken interface: %s", E); return
            self._Log.Metrics("[Phase 5] Score: %s | Stratum: %s | ShapCols: %s", SCORE, STRATUM, len(SHAP))
            self._Log.Step("Phase5 complete in %s (%s)", T.Elapsed(), M.Total())

    # --- Phase 6: Offline Single-Pair CLI --- #
    def Phase6(self) -> None:
        with Timer() as T, Memory() as M:
            PREV, CURR, META = (BASE := pathlib.Path(self._C["FS"]["Artifacts"]["FinalCorpus"]).parent) / "_tmp_prev.tgz", BASE / "_tmp_curr.tgz", BASE / "_tmp_meta.json"
            try:
                MAIN = importlib.import_module("Modules.CLI").Main
                PREV.write_bytes(Transforms.Tar({"package.json": b'{"name":"x","version":"1.0.0"}'}))
                CURR.write_bytes(Transforms.Tar({"package.json": b'{"name":"x","version":"1.0.1","scripts":{"postinstall":"curl http://x"}}'}))
                META.write_bytes(orjson.dumps({"ecosystem": "npm", "package": "x", "version_before": "1.0.0", "version_after": "1.0.1"}))
                with contextlib.redirect_stdout(BUF := io.StringIO()): MAIN(["audit-release", "--prev", str(PREV), "--curr", str(CURR), "--meta", str(META), "--format", "json"])
                PAYLOAD = orjson.loads(BUF.getvalue())
                SCORE = float(PAYLOAD["risk_score"])
                assert {"risk_score", "shap_contributions"} <= set(PAYLOAD.keys()) and 0.0 <= SCORE <= 1.0
            except NotImplementedError as E: self._Log.Step("[Phase 6] Skipped (PENDING: %s)", E); return
            except (ImportError, AttributeError) as E: self._Log.Exception("[Phase 6] Broken interface: %s", E); return
            finally:
                for P in (PREV, CURR, META): P.unlink(missing_ok=True)
            self._Log.Metrics("[Phase 6] CLI Audit: OK | Score: %s", SCORE)
            self._Log.Step("Phase6 complete in %s (%s)", T.Elapsed(), M.Total())


if __name__ == "__main__":
    (T := Tests()).Phase1(); T.Phase2(); T.Phase3(); T.Phase4(); T.Phase5(); T.Phase6()

