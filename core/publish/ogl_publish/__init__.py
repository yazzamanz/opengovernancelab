"""From pinned inputs to a published build that the API reads (ADR 0002, issue #125).

A build is a folder of tables with a manifest. It is made by steps, checked, and never changed afterwards.
The store loads one build into one read-only database file. The API answers from that file and from nothing
else, so every answer can name the build it came from.

    python -m ogl_publish build --corpus-graph GRAPH.json --out builds/
    python -m ogl_publish load builds/<id> --out served/
    python -m ogl_publish serve served/<id>.sqlite
"""

VERSION = "0.1.0"
