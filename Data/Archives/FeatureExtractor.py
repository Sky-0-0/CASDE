import asyncio, httpx, io, math, orjson, pathlib, polars, re, tarfile, zipfile
from Utilities import Logger, Timer, Memory, Loader, Configuration


# ------- FeatureExtractor -------
class FeatureExtractor:
    __slots__ = ("_Log", "_FS", "_Audit", "_Sinks", "_Hooks", "_Cols")

    RXOBF = re.compile(r"(?:_0x[a-f0-9]{4,}|\beval\s*\(|\bFunction\s*\(|\bexec\s*\(\s*(?:compile|base64|codecs)|String\.fromCharCode\s*\((?:\s*\d+\s*,){5,})")
    CODEEXT = (".js", ".mjs", ".cjs", ".ts", ".py", ".sh", ".bat", ".ps1")

    def __init__(self):
        self._Log, self._FS, self._Audit = Logger("Extractor"), Configuration["FS"], Configuration["Audit"]
        self._Sinks = tuple(self._Audit["SinkPatterns"][K] for K in self._Audit["DeltaCols"][:6])
        self._Hooks = set(self._Audit["NpmHooks"]) | {"setup_install"}
        self._Cols = ("ecosystem", "package", "version_before", "version_after", "label", "origin", "consecutive", *self._Audit["DeltaCols"][:6], "net_obfuscation", *self._Audit["DeltaCols"][6:13])

    def _ScanText(self, RAW, COUNTS):
        for I, RX in enumerate(self._Sinks): COUNTS[I] += len(RX.findall(RAW))
        TXT = RAW.decode("utf-8", "ignore")
        COUNTS[6] += len(self.RXOBF.findall(TXT))
        for LINE in TXT.splitlines():
            if len(LINE) > 300 and -sum((P := C / len(LINE)) * math.log2(P) for C in map(LINE.count, set(LINE))) > 5.2: COUNTS[6] += 1

    def _ParseArchive(self, ECO, RAW):
        COUNTS, MAN, SCR, DEPS, SETUP = [0, 0, 0, 0, 0, 0, 0], b"", {}, {}, 0
        try:
            if zipfile.is_zipfile(BIO := io.BytesIO(RAW)):
                with zipfile.ZipFile(BIO) as ZF: FILES = [(N, ZF.read(N)) for N in ZF.namelist() if not N.endswith("/") and ZF.getinfo(N).file_size < 1_000_000]
            else:
                BIO.seek(0)
                with tarfile.open(fileobj=BIO, mode="r:*") as TF: FILES = [(M.name, F.read()) for M in TF.getmembers() if M.isfile() and M.size < 1_000_000 and (F := TF.extractfile(M))]
        except Exception: return None

        for FNAME, DATA in FILES:
            BASE, DEPTH = FNAME.rsplit("/", 1)[-1].lower(), FNAME.count("/")
            match ECO:
                case "npm" if BASE == "package.json" and DEPTH <= 1:
                    MAN = DATA
                    try:
                        PKG = orjson.loads(DATA)
                        SCR = {K: str(V) for K, V in (PKG.get("scripts") or {}).items()}
                        for DSEC in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                            for K, V in (PKG.get(DSEC) or {}).items(): DEPS[f"{DSEC}:{K}"] = str(V)
                    except Exception: pass
                case "PyPI" if BASE in ("setup.py", "setup.cfg", "pyproject.toml", "metadata") and DEPTH <= 2:
                    MAN += DATA
                    if BASE == "setup.py":
                        SETUP = 1; TXT = DATA.decode("utf-8", "ignore"); DEPS["setup.py"] = TXT
                        if "cmdclass" in TXT or "install" in TXT: SCR["setup_install"] = TXT
            if BASE.endswith(self.CODEEXT) or BASE in ("package.json", "setup.py", "pyproject.toml"): self._ScanText(DATA, COUNTS)

        return {"counts": COUNTS, "manifest": MAN, "scripts": SCR, "deps": DEPS, "setup": SETUP}

    async def _GetSnap(self, CLIENT, SEM, SNAPCACHE, INFLIGHT, PYPIURLS, ECO, PNAME, VER):
        if (KEY := (ECO, PNAME, VER)) in SNAPCACHE: return SNAPCACHE[KEY]
        if (FUT := INFLIGHT.get(KEY)) is None:
            INFLIGHT[KEY] = (FUT := asyncio.get_running_loop().create_future())
            try:
                match ECO:
                    case "npm": URL = f"https://registry.npmjs.org/{PNAME}/-/{PNAME.split('/')[-1]}-{VER}.tgz"
                    case _:
                        if PNAME not in PYPIURLS:
                            async with SEM: MR = await CLIENT.get(f"https://pypi.org/pypi/{PNAME}/json")
                            PYPIURLS[PNAME] = {V: (SDIST[0] if (SDIST := [F["url"] for F in FILES if F.get("packagetype") == "sdist" and F.get("url")]) else FILES[0].get("url", "")) for V, FILES in ((orjson.loads(MR.content).get("releases") or {}).items() if MR.status_code == 200 else ()) if FILES}
                        URL = PYPIURLS[PNAME].get(VER, "")
                if not URL: SNAPCACHE[KEY] = None
                else:
                    async with SEM: RESP = await CLIENT.get(URL)
                    SNAPCACHE[KEY] = self._ParseArchive(ECO, RESP.content) if RESP.status_code == 200 else None
            except Exception: SNAPCACHE[KEY] = None
            finally: INFLIGHT.pop(KEY, None); FUT.set_result(SNAPCACHE[KEY])
        else: await FUT
        return SNAPCACHE[KEY]

    async def _DiffPair(self, CLIENT, SEM, SNAPCACHE, INFLIGHT, PYPIURLS, R):
        ECO, PNAME, VB, VA = R["ecosystem"], R["package"], R["version_before"], R["version_after"]
        SB, SA = await asyncio.gather(self._GetSnap(CLIENT, SEM, SNAPCACHE, INFLIGHT, PYPIURLS, ECO, PNAME, VB), self._GetSnap(CLIENT, SEM, SNAPCACHE, INFLIGHT, PYPIURLS, ECO, PNAME, VA))
        if not SB or not SA: return None
        NEWSCR = {K: V for K, V in SA["scripts"].items() if SB["scripts"].get(K) != V}
        ADDEDHOOKS = [V for K, V in NEWSCR.items() if K in self._Hooks]
        HOOKTXT = "\n".join(ADDEDHOOKS).encode("utf-8", "ignore")
        return (ECO, PNAME, VB, VA, R["label"], R["origin"], R["consecutive"], *(max(0, A - B) for B, A in zip(SB["counts"], SA["counts"])), IHMAN := int(SB["manifest"] != SA["manifest"]), int(bool(NEWSCR)), int(bool(ADDEDHOOKS)), int(any(SB["deps"].get(K) != V for K, V in SA["deps"].items())), int(ECO == "PyPI" and IHMAN and (SA["setup"] or SB["setup"])), int(bool(HOOKTXT and self._Sinks[0].search(HOOKTXT))), int(bool(HOOKTXT and self._Sinks[1].search(HOOKTXT))))

    async def _Process(self, TODO, OUT, PREVDF, CONCURRENCY, BATCHSAVE):
        SEM, SNAPCACHE, INFLIGHT, PYPIURLS, ROWS, FAILS = asyncio.Semaphore(CONCURRENCY), {}, {}, {}, [], 0
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=5.0), limits=httpx.Limits(max_connections=CONCURRENCY * 2, max_keepalive_connections=CONCURRENCY, keepalive_expiry=30.0), follow_redirects=True, headers={"User-Agent": "CASDE-Extractor/1.0"}) as CLIENT:
            OUT.parent.mkdir(parents=True, exist_ok=True)
            with Loader(len(TODO), f"Extract ({len(TODO)} pairs)") as L:
                for CORO in asyncio.as_completed([self._DiffPair(CLIENT, SEM, SNAPCACHE, INFLIGHT, PYPIURLS, R) for R in TODO]):
                    L.Advance()
                    if (ROW := await CORO): ROWS.append(ROW)
                    else: FAILS += 1
                    if len(ROWS) >= BATCHSAVE:
                        BDF = polars.DataFrame(ROWS, schema=self._Cols, orient="row")
                        (PREVDF := polars.concat([PREVDF, BDF]) if PREVDF is not None else BDF).write_csv(OUT)
                        ROWS.clear()
                        if len(SNAPCACHE) > 4000: SNAPCACHE.clear()
        return ROWS, PREVDF, FAILS

    def Run(self, CONCURRENCY=32, BATCHSAVE=1000, LIMIT=0):
        with Timer() as T, Memory() as MEM:
            INP, ARC = self._FS["Sources"], self._FS["Archives"]
            OUT = pathlib.Path(ARC["ExtractedFeatures"])
            if not (PARTS := [polars.read_csv(P) for K in ("ExpandedPairs", "BenignPairs") if (P := pathlib.Path(ARC[K])).exists()]): self._Log.Warn("No input pair CSVs found"); return
            CDF = polars.concat(PARTS).filter(polars.col("origin") != "osv_mal_recovered").unique(subset=["ecosystem", "package", "version_before", "version_after"], keep="first")

            if (DPATH := pathlib.Path(INP["DrazPairs"])).exists():
                DDF = polars.read_csv(DPATH)
                DRAZPKGS = set(zip(DDF["ecosystem"].str.to_lowercase(), DDF["package"].str.to_lowercase()))
                BEFOREN = len(CDF)
                CDF = CDF.filter(~polars.struct([polars.col("ecosystem").str.to_lowercase().alias("e"), polars.col("package").str.to_lowercase().alias("p")]).map_elements(lambda S: (S["e"], S["p"]) in DRAZPKGS, return_dtype=polars.Boolean))
                self._Log.Step("Leakage filter: %d -> %d pairs (dropped %d pairs from %d Draz packages)", BEFOREN, len(CDF), BEFOREN - len(CDF), len(DRAZPKGS))

            DONE = set(zip((PREVDF := polars.read_csv(OUT) if OUT.exists() else None)["ecosystem"], PREVDF["package"], PREVDF["version_before"], PREVDF["version_after"])) if PREVDF is not None else set()
            TODO = [R for R in CDF.iter_rows(named=True) if (R["ecosystem"], R["package"], R["version_before"], R["version_after"]) not in DONE]
            if LIMIT > 0: TODO = TODO[:LIMIT]
            self._Log.Step("Existing: %d | Remaining to extract: %d pairs", len(DONE), len(TODO))
            if not TODO: return

            REMROWS, PREVDF, FAILS = asyncio.run(self._Process(TODO, OUT, PREVDF, CONCURRENCY, BATCHSAVE))
            if REMROWS:
                BDF = polars.DataFrame(REMROWS, schema=self._Cols, orient="row")
                (PREVDF := polars.concat([PREVDF, BDF]) if PREVDF is not None else BDF).write_csv(OUT)
            self._Log.Metrics("[Extract] Total Saved: %d | Failed Tarballs: %d -> %s", len(PREVDF) if PREVDF is not None else 0, FAILS, OUT)
            self._Log.Step("Extract complete in %s (%s)", T.Elapsed(), MEM.Total())


if __name__ == "__main__": FeatureExtractor().Run()
