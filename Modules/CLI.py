import sys
from Utilities import Configuration


# --- Entry Point --- #
def Main(ARGV: list[str] | None = None) -> None:
    _ = (Configuration, sys.argv[1:] if ARGV is None else ARGV)
    raise NotImplementedError("Phase 6 CLI audit-release pending")


if __name__ == "__main__":
    Main()
