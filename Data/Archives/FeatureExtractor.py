import asyncio, collections, contextlib, httpx, io, math, orjson, pathlib, polars, re, sys, tarfile, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from Utilities import Configuration, Loader, Logger, Memory, Timer


# ------- FeatureExtractor ------- #
class FeatureExtractor:
    __slots__ = ("_Log", "_FS", "_E", "_Sinks", "_Hooks", "_Cols")
    RXOBF = re.compile(r"(?:_0x[a-f0-9]{4,}|\beval\s*\(|\bFunction\s*\(|\bexec\s*\(\s*(?:compile|base64|codecs)|String\.fromCharCode\s*\((?:\s*\d+\s*,){5,})")
    CODEEXT = (".js", ".mjs", ".cjs", ".ts", ".py", ".sh", ".bat", ".ps1")

    def __init__(self) -> None:
        self._Log, self._FS, self._E = Logger("FeatureExtractor"), Configuration["FS"], Configuration["Extractors"]
        self._Sinks = tuple(self._E["SinkPatterns"][K] for K in self._E["DeltaCols"][:6])
        self._Hooks = set(self._E["NpmHooks"]) | {"setup_install"}
        self._Cols = ("ecosystem", "package", "version_before", "version_after", "label", "origin", "consecutive", *self._E["DeltaCols"][:6], "net_obfuscation", *self._E["DeltaCols"][6:13])

    # --- Helpers --- #
    @staticmethod
    def _Flush(OUT: pathlib.Path, ROWS: list[tuple], COLS: tuple) -> None:
        with open(OUT, "ab") as FH: polars.DataFrame(ROWS, schema=COLS, orient="row").write_csv(FH, include_header=FH.tell() == 0)

    async def _Snap(self, CLIENT: httpx.AsyncClient, SEM: asyncio.Semaphore, CACHE: dict, INFLIGHT: dict, URLS: dict, ECO: str, PKG: str, VER: str) -> tuple | None:
        if (KEY := (ECO, PKG, VER)) in CACHE: return CACHE[KEY]
        if (FUT := INFLIGHT.get(KEY)) is not None: await FUT; return CACHE[KEY]
        INFLIGHT[KEY] = (FUT := asyncio.get_running_loop().create_future())
        try:
            if ECO == "npm": URL = f"https://registry.npmjs.org/{PKG}/-/{PKG.split('/')[-1]}-{VER}.tgz"
            else:
                if PKG not in URLS:
                    async with SEM: MR = await CLIENT.get(f"https://pypi.org/pypi/{PKG}/json")
                    RELS = (orjson.loads(MR.content).get("releases") or {}) if MR.status_code == 200 else {}
                    URLS[PKG] = {V: (SD[0] if (SD := [F["url"] for F in FL if F.get("packagetype") == "sdist" and F.get("url")]) else FL[0].get("url", "")) for V, FL in RELS.items() if FL}
                URL = URLS[PKG].get(VER, "")
            if not URL: CACHE[KEY] = None; return None
            async with SEM: RESP = await CLIENT.get(URL)
            if RESP.status_code != 200: CACHE[KEY] = None; return None

            COUNTS, MAN, SCR, DEPS, SETUP = [0] * 7, b"", {}, {}, 0
            with contextlib.ExitStack() as ST:
                if zipfile.is_zipfile(BIO := io.BytesIO(RESP.content)):
                    ZF = ST.enter_context(zipfile.ZipFile(BIO))
                    ITEMS = ((N, ZF.read(N)) for N in ZF.namelist() if not N.endswith("/") and ZF.getinfo(N).file_size < 1_000_000)
                else:
                    BIO.seek(0); TF = ST.enter_context(tarfile.open(fileobj=BIO, mode="r:*"))
                    ITEMS = ((M.name, F.read()) for M in TF if M.isfile() and M.size < 1_000_000 and (F := TF.extractfile(M)))
                for FNAME, DATA in ITEMS:
                    BASE, DEPTH = FNAME.rsplit("/", 1)[-1].lower(), FNAME.count("/")
                    match ECO:
                        case "npm" if BASE == "package.json" and DEPTH <= 1:
                            MAN = DATA
                            try:
                                PJ = orjson.loads(DATA)
                                SCR = {K: str(V) for K, V in (PJ.get("scripts") or {}).items()}
                                for SEC in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                                    for K, V in (PJ.get(SEC) or {}).items(): DEPS[f"{SEC}:{K}"] = str(V)
                            except Exception as E: self._Log.Trace("Malformed package.json | Error: %s", E)
                        case "PyPI" if BASE in ("setup.py", "setup.cfg", "pyproject.toml", "metadata") and DEPTH <= 2:
                            MAN += DATA
                            if BASE == "setup.py":
                                SETUP, DEPS["setup.py"] = 1, (TXT := DATA.decode("utf-8", "ignore"))
                                if "cmdclass" in TXT or "install" in TXT: SCR["setup_install"] = TXT
                    if BASE.endswith(self.CODEEXT) or BASE in ("package.json", "setup.py", "pyproject.toml"):
                        for I, RX in enumerate(self._Sinks): COUNTS[I] += len(RX.findall(DATA))
                        COUNTS[6] += len(self.RXOBF.findall(TXT := DATA.decode("utf-8", "ignore"))) + sum(1 for LN in TXT.splitlines() if (L := len(LN)) > 300 and math.log2(L) - sum(C * math.log2(C) for C in collections.Counter(LN).values()) / L > 5.2)
            CACHE[KEY] = (COUNTS, MAN, SCR, DEPS, SETUP)
        except Exception: CACHE[KEY] = None
        finally: INFLIGHT.pop(KEY, None); FUT.set_result(CACHE[KEY])
        return CACHE[KEY]

    async def _Stream(self, TODO: list[dict], OUT: pathlib.Path, CONC: int, BATCH: int) -> tuple[int, int]:
        SEM, CACHE, INFLIGHT, URLS, ROWS, SAVED, FAILS = asyncio.Semaphore(CONC), {}, {}, {}, [], 0, 0
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with Loader(len(TODO), f"Extract ({len(TODO)} pairs)") as L:
            async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=5.0), limits=httpx.Limits(max_connections=CONC * 2, max_keepalive_connections=CONC, keepalive_expiry=30.0), follow_redirects=True, headers={"User-Agent": "CASDE-Extractor/1.0"}) as CLIENT:
                async def _Pair(R: dict) -> tuple | None:
                    ECO, PKG, VB, VA = R["ecosystem"], R["package"], R["version_before"], R["version_after"]
                    SB, SA = await asyncio.gather(self._Snap(CLIENT, SEM, CACHE, INFLIGHT, URLS, ECO, PKG, VB), self._Snap(CLIENT, SEM, CACHE, INFLIGHT, URLS, ECO, PKG, VA))
                    if not SB or not SA: return None
                    NEWSCR = {K: V for K, V in SA[2].items() if SB[2].get(K) != V}
                    return (ECO, PKG, VB, VA, R["label"], R["origin"], R["consecutive"], *(max(0, A - B) for B, A in zip(SB[0], SA[0])), IHMAN := int(SB[1] != SA[1]), int(bool(NEWSCR)), int(bool(HOOKS := [V for K, V in NEWSCR.items() if K in self._Hooks])), int(any(SB[3].get(K) != V for K, V in SA[3].items())), int(ECO == "PyPI" and IHMAN and (SA[4] or SB[4])), int(bool((HTXT := "\n".join(HOOKS).encode("utf-8", "ignore")) and self._Sinks[0].search(HTXT))), int(bool(HTXT and self._Sinks[1].search(HTXT))))

                for CORO in asyncio.as_completed([_Pair(R) for R in TODO]):
                    L.Advance()
                    if (ROW := await CORO): ROWS.append(ROW)
                    else: FAILS += 1
                    if len(ROWS) >= BATCH:
                        await asyncio.to_thread(self._Flush, OUT, ROWS, self._Cols)
                        SAVED += len(ROWS); ROWS.clear()
                        if len(CACHE) > 4000: CACHE.clear()
            if ROWS: await asyncio.to_thread(self._Flush, OUT, ROWS, self._Cols); SAVED += len(ROWS)
        return SAVED, FAILS

    # --- Pipeline --- #
    def Run(self, CONCURRENCY: int = 32, BATCHSAVE: int = 1000, LIMIT: int = 0) -> None:
        with Timer() as T, Memory() as M:
            INP, ARC, OUT = self._FS.get("Sources", {}), self._FS["Archives"], pathlib.Path(self._FS["Archives"]["ExtractedFeatures"])
            if not (PARTS := [polars.read_csv(P) for K in ("ExpandedPairs", "BenignPairs") if K in ARC and (P := pathlib.Path(ARC[K])).exists()]): self._Log.Warn("Missing input pair CSVs in %s", OUT.parent); return
            CDF = polars.concat(PARTS).filter(polars.col("origin") != "osv_mal_recovered").unique(subset=["ecosystem", "package", "version_before", "version_after"], keep="first")

            if "DrazPairs" in INP and (DPATH := pathlib.Path(INP["DrazPairs"])).exists():
                CDF = CDF.with_columns(polars.col("ecosystem").str.to_lowercase().alias("_e"), polars.col("package").str.to_lowercase().alias("_p")).join(polars.read_csv(DPATH, columns=["ecosystem", "package"]).select(polars.col("ecosystem").str.to_lowercase().alias("_e"), polars.col("package").str.to_lowercase().alias("_p")).unique(), on=["_e", "_p"], how="anti").drop("_e", "_p")
                self._Log.Step("[Leakage Filter] Remaining: %s pairs", len(CDF))

            DONE = set(polars.read_csv(OUT, columns=["ecosystem", "package", "version_before", "version_after"]).iter_rows()) if OUT.exists() else set()
            TODO = [R for R in CDF.iter_rows(named=True) if (R["ecosystem"], R["package"], R["version_before"], R["version_after"]) not in DONE][:LIMIT or None]
            self._Log.Step("[Queue] Existing: %s | Remaining: %s pairs", len(DONE), len(TODO))
            if not TODO: return

            SAVED, FAILS = asyncio.run(self._Stream(TODO, OUT, CONCURRENCY, BATCHSAVE))
            self._Log.Metrics("[Extract] Total Saved: %s | Failed Tarballs: %s | Path: %s", len(DONE) + SAVED, FAILS, OUT)
            self._Log.Step("Extract complete in %s (%s)", T.Elapsed(), M.Total())


if __name__ == "__main__":
    FeatureExtractor().Run()
