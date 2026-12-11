"""Module entrypoint for `python -m brand_voice_checker`."""

import sys

from brand_voice_checker.cli import main

if __name__ == "__main__":
    sys.exit(main())
