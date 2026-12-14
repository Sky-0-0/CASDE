import pathlib, sys
if (ROOT := str(pathlib.Path(__file__).resolve().parents[1])) not in sys.path: sys.path.insert(0, ROOT)
from Utilities import Configuration, Logger


# ------- ArchiveGuard ------- #
class ArchiveGuard:
    __slots__ = ("_Log",)

    def __init__(self) -> None: self._Log = Logger("ArchiveGuard", "Extractors")

    # --- Public API --- #
    def Read(self, RAW: bytes, ECO: str = "") -> dict[str, bytes]: raise NotImplementedError("Phase 2 archive reader pending")


# ------- DeltaExtractor ------- #
class DeltaExtractor:
    __slots__ = ("_Log", "_C")

    def __init__(self) -> None: self._Log, self._C = Logger("DeltaExtractor", "Extractors"), Configuration

    # --- Public API --- #
    def Extract(self, PREV: dict[str, bytes], CURR: dict[str, bytes], META: dict) -> dict[str, int]: raise NotImplementedError("Phase 3 capability-delta extractor pending")


# ------- AuthorityExtractor ------- #
class AuthorityExtractor:
    __slots__ = ("_Log", "_C")

    def __init__(self) -> None: self._Log, self._C = Logger("AuthorityExtractor", "Extractors"), Configuration

    # --- Public API --- #
    def Extract(self, META: dict) -> dict[str, int | float]: raise NotImplementedError("Phase 4 authority extractor pending")
