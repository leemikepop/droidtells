"""Single-run lab driver: `python lab/run.py --image 36.0 --method baseline-stock [--flavor both]`."""

import sys

from droidtells_lab.cli import main

if __name__ == "__main__":
    sys.exit(main())
