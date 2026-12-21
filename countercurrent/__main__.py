"""Launch the dashboard or a standalone command with python -m countercurrent."""

import sys

if sys.argv[1:2] == ["doctor"]:
    from .doctor import main

    raise SystemExit(main(sys.argv[2:]))

if sys.argv[1:2] == ["serve"]:
    from .serve import main

    raise SystemExit(main(sys.argv[2:]))

if sys.argv[1:2] in (["iv-check"], ["review-log"], ["sync"]):
    from .cli import main
else:
    from .app import main

raise SystemExit(main())
