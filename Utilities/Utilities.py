import os, re, sys, atexit, ctypes, types, traceback, time, datetime, itertools, collections, threading, queue, math, numpy, pandas, polars, lightgbm, io, tarfile
from rich.progress import Progress, ProgressColumn, BarColumn, TextColumn, SpinnerColumn, MofNCompleteColumn, TaskProgressColumn
from rich.text import Text
from rich.table import Column
from rich.console import Console

# ------- Logger ------- #
class Logger:
    type LogValue = int | float | str | bool | numpy.generic | numpy.ndarray | pandas.DataFrame | pandas.Series | polars.DataFrame | polars.LazyFrame | polars.Series | lightgbm.Booster | lightgbm.LGBMClassifier | dict | list | tuple | set
    __slots__ = ("M", "F")
    _Console, _Queue, _FileHandlers, _WorkerThread = Console(force_terminal=True, legacy_windows=False), queue.SimpleQueue(), {}, None
    _FMTPAT, _SKIPTB = re.compile(r"%(?!%)[#0\- +]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[hlL]?[diouxXeEfFgGcrsab]"), ("site-packages", "\\lib\\", "utilities.py")

    def __init__(self, M: str, F: str | None = None) -> None:
        self.M, self.F = M, F or M
        if self.F not in Logger._FileHandlers:
            os.makedirs("Logs", exist_ok=True)
            Logger._FileHandlers[self.F] = open(f"Logs/{self.F}.log", mode="w", encoding="utf-8")  # noqa: SIM115
            if Logger._WorkerThread is None:
                Logger._WorkerThread = threading.Thread(target=Logger._ProcessQueue, daemon=True); Logger._WorkerThread.start(); atexit.register(Logger.Shutdown)

    def Trace(self, M: str, *A) -> None: Logger._Queue.put_nowait((self.M, self.F, "Trace", M, A, None))
    def Step(self, M: str, *A) -> None: Logger._Queue.put_nowait((self.M, self.F, "Step", M, A, None))
    def Metrics(self, M: str, *A) -> None: Logger._Queue.put_nowait((self.M, self.F, "Metrics", M, A, None))
    def Warn(self, M: str, *A) -> None: Logger._Queue.put_nowait((self.M, self.F, "Warn", M, A, sys.exc_info() if sys.exception() else None))
    def Exception(self, M: str, *A) -> None: Logger._Queue.put_nowait((self.M, self.F, "Exception", M, A, sys.exc_info()))

    @staticmethod
    def Shutdown() -> None:
        if Logger._WorkerThread and Logger._WorkerThread.is_alive(): Logger._Queue.put_nowait(None); Logger._WorkerThread.join()
        for FH in Logger._FileHandlers.values(): FH.flush(); FH.close()

    @staticmethod
    def _ProcessQueue() -> None:
        while (Item := Logger._Queue.get()) is not None:
            M, F, L, MSG, Args, EXC = Item
            try:
                FM = MSG if not Args else (MSG % tuple(A if isinstance(A, (int, str, bool)) or (isinstance(A, (float, numpy.floating)) and S[-1] in "eEfFgG") else Logger._Stringify(A) for A, S in itertools.zip_longest(Args, Logger._FMTPAT.findall(MSG), fillvalue="")))
                Logger._Console.out(Line := f"{datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')} - [{L}] [{M}] {FM}", highlight=True)
                if FH := Logger._FileHandlers.get(F): FH.write(Line + "\n"); FH.flush()

                if L in ("Warn", "Exception") and EXC and EXC[2]:
                    S = [FS for FS in traceback.extract_tb(EXC[2]) if not any(X in FS.filename.lower() for X in Logger._SKIPTB)] or traceback.extract_tb(EXC[2])[:1]
                    Logger._Console.out(ELine := f"{''.join(traceback.format_list(S[:2] + S[-2:] if len(S) > 4 else S))}{EXC[0].__name__}: {str(EXC[1]).split(chr(10), 1)[0]}", highlight=True)
                    if FH: FH.write(ELine + "\n"); FH.flush()
            except Exception as E: TB = traceback.extract_tb(E.__traceback__)[-1]; print(f"[Exception] {type(E).__name__}: {E} | {os.path.basename(TB.filename)}:{TB.lineno} | MSG: {MSG!r} | Args: {len(Args) if Args else 0}", flush=True)

    @staticmethod
    def _Stringify(V: LogValue, D: int = 0, M: int = 10, S: set | None = None) -> str:
        if D > M: return "<MaxDepth>"
        match V:
            # --- Primitives --- #
            case float() | numpy.floating(): return "NaN" if math.isnan(V) else ("-Inf" if V < 0 else "Inf") if math.isinf(V) else f"{V:.5f}"
            case int() | str() | bool(): return str(V)
            case numpy.generic() as V: return str(X) if isinstance(X := V.item(), (int, str, bool)) else f"{float(X):.5f}"

            # --- NumPy Arrays --- #
            case numpy.ndarray(): return f"[Shape: {V.shape} | Type: {'T' if V.dtype.kind == 'T' else f'{V.dtype.str} ({V.itemsize}B)'}{f' | Distribution: ({V.min():.5f}, {V.mean():.5f}, {V.max():.5f})' if V.dtype.kind in 'iuf' and V.size > 0 else ''}]" if V.ndim > 2 or V.size > 16 else numpy.array2string(V, max_line_width=sys.maxsize, separator=", ", formatter={"float_kind": lambda X: f"{X:.5f}"})

            # --- Tabular & Models --- #
            case pandas.DataFrame():
                if len(V) <= 16 and len(V.columns) == 2: return "{" + ", ".join(f"{Logger._Stringify(K, D + 1, M, S)}: {Logger._Stringify(V1, D + 1, M, S)}" for K, V1 in V.itertuples(index=False, name=None)) + "}"
                if len(V) <= 16 and len(V.columns) <= 16: return f"\n{V.to_string(max_rows=16, max_cols=16, line_width=1000)}"
                return f"[DataFrame | Shape: {V.shape} | Columns: {', '.join(map(str, itertools.islice(V.columns, 6)))}{'...' if len(V.columns) > 6 else ''}]"
            case pandas.Series(): return f"[{V.name or 'Series'}: {', '.join(Logger._Stringify(X, D + 1, M, S) for X in V)}]" if len(V) <= 16 else f"[Series: {V.name or 'Unnamed'} | Len: {len(V)} | Dtype: {V.dtype}]"
            case polars.DataFrame():
                if V.height <= 16 and V.width == 2: return "{" + ", ".join(f"{Logger._Stringify(K, D + 1, M, S)}: {Logger._Stringify(V1, D + 1, M, S)}" for K, V1 in V.iter_rows()) + "}"
                if V.height <= 16 and V.width <= 16:
                    with polars.Config(tbl_rows=16, tbl_cols=16, tbl_width_chars=1000, tbl_hide_dataframe_shape=True, tbl_hide_column_data_types=True): return f"\n{V}"
                return f"[Polars DataFrame | Shape: {V.shape} | Columns: {', '.join(itertools.islice(V.columns, 6))}{'...' if len(V.columns) > 6 else ''}]"
            case polars.LazyFrame():
                SCH = V.collect_schema()
                return f"[Polars LazyFrame | Schema: {', '.join(f'{K}:{T}' for K, T in itertools.islice(SCH.items(), 6))}{'...' if len(SCH) > 6 else ''}]"
            case polars.Series(): return f"[{V.name or 'Series'}: {', '.join(Logger._Stringify(X, D + 1, M, S) for X in V)}]" if len(V) <= 16 else f"[Polars Series: {V.name} | Len: {len(V)} | Dtype: {V.dtype}]"
            case lightgbm.Booster(): return f"[Booster | Trees: {V.num_trees()} | BestIter: {V.best_iteration or '—'} | Features: {V.num_feature()}]"
            case lightgbm.LGBMClassifier(): return f"[LGBMClassifier | Fitted: {hasattr(V, 'booster_')} | Trees: {V.get_params().get('n_estimators', '—')}]"

            # --- Containers --- #
            case dict() | list() | tuple() | set() if S is not None and id(V) in S: return f"<Cycle:{type(V).__name__}>"
            case list() | tuple():
                if len(V) > 16: return f"[{type(V).__name__.capitalize()} | Elements: {', '.join(Logger._Stringify(X, D + 1, M, S) for X in itertools.islice(V, 5))}, ..., {', '.join(Logger._Stringify(X, D + 1, M, S) for X in collections.deque(V, maxlen=3))} | Size: {len(V)}]"
                C = (S or set()) | {id(V)}; return "[" + ", ".join(Logger._Stringify(X, D + 1, M, C) for X in V) + "]"
            case dict():
                if len(V) > 16: return f"[Dictionary | Keys: {', '.join(str(K) for K in itertools.islice(V.keys(), 5))}, ..., {', '.join(str(K) for K in collections.deque(V.keys(), maxlen=3))} | Size: {len(V)}]"
                C = (S or set()) | {id(V)}; return "{" + ", ".join(f"{Logger._Stringify(K, D + 1, M, C)}: {Logger._Stringify(V1, D + 1, M, C)}" for K, V1 in V.items()) + "}"
            case set():
                if len(V) > 16: return f"[Set | Keys: {', '.join(str(X) for X in itertools.islice(V, 5))}, ..., {', '.join(str(X) for X in collections.deque(V, maxlen=3))} | Size: {len(V)}]"
                C = (S or set()) | {id(V)}; return "[" + ", ".join(Logger._Stringify(X, D + 1, M, C) for X in V) + "]"

            # --- Callables & Fallback --- #
            case types.FunctionType() | types.MethodType(): return f"<Function {V.__name__}>"
            case _: return str(V)

# -------- Timer -------- #
class Timer:
    __slots__ = ("_T0", "_TS")
    def __init__(self): self.Start()
    def __enter__(self): self.Start(); return self
    def __exit__(self, *A): pass
    def Start(self): self._T0 = self._TS = time.perf_counter_ns()
    def Split(self) -> str: D = (N := time.perf_counter_ns()) - self._TS; self._TS = N; return Timer._F(D)
    def Elapsed(self) -> str: return Timer._F(time.perf_counter_ns() - self._T0)

    @staticmethod
    def _F(Ns: int) -> str:
        if (D := Ns / 1_000_000_000.0) >= 3600.0: return f"{int(D // 3600)}H {int(D % 3600 // 60)}M"
        if D >= 60.0: return f"{int(D // 60)}M {int(D % 60)}s"
        return f"{D:.2f}s" if D >= 1.0 else (f"{D * 1000.0:.2f}ms" if D >= 0.001 else f"{Ns / 1000.0:.2f}μs")

# -------- Memory -------- #
class Memory:
    __slots__ = ("_RS", "_CS", "_M") if sys.platform == "win32" else ("_RS", "_CS")
    if sys.platform == "win32":
        class _I(ctypes.Structure): _fields_ = [("cb", ctypes.c_uint32), ("_", ctypes.c_uint32), ("PR", ctypes.c_size_t), ("R", ctypes.c_size_t), ("__", ctypes.c_size_t * 4), ("C", ctypes.c_size_t), ("PC", ctypes.c_size_t)]
        (_K32 := ctypes.windll.kernel32).GetCurrentProcess.restype = ctypes.c_void_p
        (_FN := _K32.K32GetProcessMemoryInfo).argtypes = [ctypes.c_void_p, ctypes.POINTER(_I), ctypes.c_uint32]
        _H = _K32.GetCurrentProcess()
        def __init__(self) -> None: self._M = Memory._I(cb=ctypes.sizeof(Memory._I)); self.Start()
        def _Q(self) -> tuple[int, int]: Memory._FN(Memory._H, ctypes.byref(self._M), self._M.cb); return self._M.R, self._M.C
    else:
        _FD, _PG = os.open("/proc/self/statm", os.O_RDONLY), os.sysconf("SC_PAGE_SIZE")
        def __init__(self) -> None: self.Start()
        def _Q(self) -> tuple[int, int]: P = os.pread(Memory._FD, 64, 0).split(); return int(P[1]) * Memory._PG, int(P[5]) * Memory._PG

    def __enter__(self): self.Start(); return self
    def __exit__(self, *A) -> None: pass
    def Start(self) -> None: self._RS, self._CS = self._Q()
    def Split(self) -> str: R, C = self._Q(); O = f"R: {Memory._F(R - self._RS, True)} | C: {Memory._F(C - self._CS, True)}"; self._RS, self._CS = R, C; return O
    def Total(self) -> str: R, C = self._Q(); return f"R: {Memory._F(R)} | C: {Memory._F(C)}"

    @staticmethod
    def _F(B: int, S: bool = False) -> str:
        P = ("+" if B >= 0 else "-") if S else ""
        if (V := abs(B)) >= 1_073_741_824: return f"{P}{V / 1_073_741_824.0:.2f}GB"
        return f"{P}{V / 1_048_576.0:.2f}MB" if V >= 1_048_576 else (f"{P}{V / 1024.0:.2f}KB" if V >= 1024 else f"{P}{V}B")

# -------- Loader -------- #
class Loader:
    __slots__ = ("_P", "_T", "_F")
    class _Speed(ProgressColumn):
        def render(self, T): return Text(f"{T.speed:.1f}/s" if T.speed is not None else "—/s", style="#b0b0b0") # type: ignore[reportIncompatibleMethodOverride]

    class _Time(ProgressColumn):
        def render(self, T): return Text.from_markup(f"[grey23]│[/] [pale_green3]{f'{V//3600:02d}:{V%3600//60:02d}:{V%60:02d}' if (V := int(T.elapsed or 0)) >= 3600 and T.elapsed else (f'{V//60:02d}:{V%60:02d}' if T.elapsed else '--:--')}[/] [grey30]•[/] [light_coral]{f'{V//3600:02d}:{V%3600//60:02d}:{V%60:02d}' if (V := int(T.time_remaining or 0)) >= 3600 and T.time_remaining else (f'{V//60:02d}:{V%60:02d}' if T.time_remaining else '--:--')}[/]") # type: ignore[reportIncompatibleMethodOverride]

    def __init__(self, Total, Description, *Args):
        self._P = Progress(TextColumn(f"[#b0b0b0]{Description}[/]"), SpinnerColumn("dots", style="#50e3c2"), BarColumn(bar_width=40, style="grey19", complete_style="#4a90e2", finished_style="pale_green3"), MofNCompleteColumn(table_column=Column(style="#b0b0b0")), TaskProgressColumn(style="#b0b0b0"), Loader._Speed(), *(TextColumn(f"[grey23]│[/] [{'#e0a030' if I % 2 == 0 else '#50e3c2'}]{K}: {{task.fields[{K}]}}[/]") for I, (K, _) in enumerate(Args)), Loader._Time(), console=Logger._Console, transient=True, speed_estimate_period=120.0)
        self._T = self._P.add_task("", total=Total)
        self._F = self._P._tasks[self._T].fields
        self.Advance(0, *Args)

    def __enter__(self): self._P.__enter__(); return self
    def __exit__(self, *A): return self._P.__exit__(*A)

    def Advance(self, N = 1, *Args):
        for K, V in Args: self._F[K] = f"{V:.5f}" if isinstance(V, float) else V
        if N: self._P.update(self._T, advance=N)

# -------- Transforms -------- #
class Transforms:

    # --- Quantization --- #
    @staticmethod
    def Quantize(*Args):
        match Args:
            case (D,): Data = D
            case _: return tuple(Transforms.Quantize(A) for A in Args)
        match Data:
            case numpy.ndarray() as A:
                if not A.size or A.dtype.kind in ("S", "U", "b"): return A
                if A.dtype.kind == "O": raise TypeError(f"[OBJECT LEAK]: {A}")
                if A.dtype.kind in ("i", "u"):
                    MN, MX = (None, A.max()) if A.dtype.kind == "u" else (A.min(), A.max())
                    DT = (numpy.uint8 if MX < 256 else numpy.uint16 if MX < 65536 else numpy.uint32 if MX < 4294967296 else numpy.uint64) if MN is None or MN >= 0 else (numpy.int8 if MN >= -128 and MX <= 127 else numpy.int16 if MN >= -32768 and MX <= 32767 else numpy.int32 if MN >= -2147483648 and MX <= 2147483647 else A.dtype)
                    return A if A.dtype == DT else A.astype(DT, copy=False)
                if A.dtype.kind in ("f", "c"):
                    if A.dtype == numpy.float16: return A
                    return A if A.dtype == (DT := numpy.float16 if (AMX := abs(A).max()) < 65504.0 else numpy.float32 if AMX < 3.4e38 else A.dtype) else A.astype(DT, copy=False)
                return A
            case polars.Series() as S: return Transforms.Quantize(S.to_numpy())
            case polars.DataFrame() as D: return {C: Transforms.Quantize(D[C].to_numpy()) for C in D.columns}
            case V if type(V) in (int, float, bool, str, bytes, type(None)): return V
            case dict() as D: return {K: Transforms.Quantize(V) for K, V in D.items()}
            case (Data, tuple() as Shape) if Shape and isinstance(Shape[0], (int, numpy.integer)): return Transforms.Quantize(Data).reshape(Shape)
            case tuple() | list() as G:
                if not G: return ()
                if (T := type(G[0])) is tuple or T is list:
                    try: return Transforms.Quantize(numpy.asarray(G))
                    except ValueError: return Transforms.Quantize(numpy.asarray(tuple(itertools.chain.from_iterable(G))))
                return Transforms.Quantize(numpy.asarray(G))
            case _: raise TypeError(f"[UNSUPPORTED QUANTIZABLE TYPE] Type: {type(Data)} | Value: {Data}")

    # --- Tarball Extraction --- #
    @staticmethod
    def Tar(*Args) -> bytes:
        match Args:
            case (dict() as F,): L = ()
            case (dict() as F, tuple() | list() as L): pass
            case _: raise TypeError(f"[UNSUPPORTED TAR ARGS]: {Args}")
        R, I = io.BytesIO(b"".join(F.values())) if F else None, tarfile.TarInfo()
        with tarfile.open(fileobj=(B := io.BytesIO()), mode="w:gz", compresslevel=1) as T:
            for K, V in F.items(): I.name, I.size = K, len(V); T.addfile(I, R if I.size else None)
            if L:
                I.type, I.size, I.linkname = tarfile.SYMTYPE, 0, "/etc/passwd"
                for K in L: I.name = K; T.addfile(I)
        return B.getvalue()
