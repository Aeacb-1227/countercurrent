"""Launch the dashboard or a standalone command with python -m countercurrent."""

import sys

if sys.argv[1:2] == ["iv-check"]:
    from .cli import main
else:
    from .app import main

raise SystemExit(main())
