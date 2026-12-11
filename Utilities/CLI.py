import sys
from Utilities import Configuration, Logger


def Main(ARGV=None):
    _ = (Logger("CLI"), Configuration, sys.argv[1:] if ARGV is None else ARGV)
    raise NotImplementedError("Phase 4 CLI audit-release pending")


if __name__ == "__main__": Main()
