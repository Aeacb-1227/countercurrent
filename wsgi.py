"""Grok Build / Vercel WSGI entrypoint for the Countercurrent dashboard."""

from countercurrent.hosted import app

application = app
