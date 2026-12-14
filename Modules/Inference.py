from Utilities import Configuration, Logger


# ------- InferenceRuntime ------- #
class InferenceRuntime:
    __slots__ = ("_Log", "_C")

    def __init__(self) -> None: self._Log, self._C = Logger("InferenceRuntime"), Configuration

    # --- Public API --- #
    def ScoreAndExplain(self, FEATS: dict[str, float]) -> tuple[float, str, dict[str, float]]: raise NotImplementedError("Phase 5 inference runtime pending")
