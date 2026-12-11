from Utilities import Configuration, Logger


# ------- InferenceRuntime -------
class InferenceRuntime:
    __slots__ = ("_Log", "_C")

    def __init__(self): self._Log, self._C = Logger("InferenceRuntime"), Configuration

    def ScoreAndExplain(self, FEATS): raise NotImplementedError("Phase 3B InferenceRuntime pending")
