"""Logbooks & Projects application entry point.

Usage:
    python3 main.py           # home screen
    python3 main.py create    # new project / logbook screen
    python3 main.py select    # month + logbook selection screen
"""

import sys

from mcapp.gui import main

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else None
    main(mode)
