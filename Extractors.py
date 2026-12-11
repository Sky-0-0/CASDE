from Utilities import Configuration, Logger


# ------- ArchiveGuard -------
class ArchiveGuard:
    __slots__ = ("_Log", "_C")

    def __init__(self): self._Log, self._C = Logger("ArchiveGuard"), Configuration

    def ReadMembersUnsafe(self, RAW, ECO="npm"): raise NotImplementedError("Phase 1/2 unsafe archive reader pending")
    def ReadMembers(self, RAW, ECO="npm"): raise NotImplementedError("Phase 3A hardened ArchiveGuard pending")


# ------- DeltaExtractor -------
class DeltaExtractor:
    __slots__ = ("_Log", "_C")

    def __init__(self): self._Log, self._C = Logger("DeltaExtractor"), Configuration

    def Extract(self, PREV, CURR, META):
        match META.get("ecosystem"):
            case "npm": return self._ExtractNpm(PREV, CURR, META)
            case "PyPI": return self._ExtractPypi(PREV, CURR, META)
            case _: raise ValueError(f"Unsupported ecosystem: {META.get('ecosystem')}")

    def _ExtractNpm(self, PREV, CURR, META): raise NotImplementedError("Phase 2A npm extractor pending")
    def _ExtractPypi(self, PREV, CURR, META): raise NotImplementedError("Phase 2B PyPI extractor pending")
    def _CountSinks(self, SRC, LANG): raise NotImplementedError("Shared AST sink counter pending")


# ------- AuthorityExtractor -------
class AuthorityExtractor:
    __slots__ = ("_Log", "_C")

    def __init__(self): self._Log, self._C = Logger("AuthorityExtractor"), Configuration

    def Extract(self, META): raise NotImplementedError("Phase 3A AuthorityExtractor pending")
