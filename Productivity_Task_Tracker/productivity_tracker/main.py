"""Entry point: `python main.py` opens the interactive menu; see README for sub-commands."""
import sys

from tracker.cli import run

if __name__ == "__main__":
    sys.exit(run())
