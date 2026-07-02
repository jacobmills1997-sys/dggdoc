#!/usr/bin/env python3
"""
Back-compat shim: ingestion moved into the dggdoc package.

    python3 ingest.py INPUT.md [--template report|memo|brief|pitch|onepager|slides|wikitext] ...

is the same as `dggdoc ingest ...` (or `python3 -m dggdoc.cli ingest ...`).
See dggdoc/ingest/ for the parsers and dggdoc/cli.py for the arguments.
"""
import sys

from dggdoc.cli import main

if __name__ == "__main__":
    main(["ingest", *sys.argv[1:]])
