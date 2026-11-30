#!/usr/bin/env python3
"""Smoke test for the `:substitute` command, in normal and visual mode.

Drives vortex in a real pty: `:s/foo/bar/` on the cursor line, `:%s/foo/bar/g`
over the whole buffer, and `:'<,'>s/foo/bar/g` over a visual selection.  The
selection is what vim passes the command, so the popup must open on the
selection's own range.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ptyui import Pty, starter_config

FAILURES = []


def check(name, condition, detail=""):
    print(("  ok  " if condition else " FAIL ") + name)
    if not condition:
        FAILURES.append(name)
        print("       " + detail.replace("\n", "\n       ")[:900])


def main():
    binary = os.path.abspath(sys.argv[1])
    project = tempfile.mkdtemp(prefix="vortex-substitute-")
    target = os.path.join(project, "notes.txt")
    with open(target, "w") as handle:
        handle.write("alpha foo bravo\ncharlie foo delta\necho foo foxtrot\n")

    app = Pty(binary, project, target, extra_args=starter_config(project, binary))
    body = app.screen.dump()
    check("opens the file", "notes.txt" in body and "alpha foo bravo" in body, body)

    # Normal mode, current line, first match: cursor sits on line 1 (`alpha`).
    app.keys(b":s/foo/bar/\r", 0.7)
    body = app.repaint().dump()
    check(":s replaces the first match on the cursor line", "alpha bar bravo" in body, body)
    check("the other lines are untouched", "charlie foo delta" in body, body)

    # Normal mode, whole buffer with g.
    app.keys(b":%s/foo/qux/g\r", 0.7)
    body = app.repaint().dump()
    check(
        ":%s/foo/qux/g replaces every remaining match",
        "alpha bar bravo" in body
        and "charlie qux delta" in body
        and "echo qux foxtrot" in body,
        body,
    )

    # Live preview: the buffer shows the replacements as the line is typed.
    # Enter is not pressed yet, so nothing is committed.
    app.keys(b"gg", 0.3)
    app.keys(b":", 0.4)
    app.keys(b"s/bar/zap/g", 0.4)
    body = app.repaint().dump()
    check("typing a substitute shows the replacements", "zap bravo" in body, body)
    app.keys(b"\x1b", 0.3)
    body = app.repaint().dump()
    check("Esc restores the original text", "bar bravo" in body, body)

    # Visual mode, linewise: select the first two lines, substitute with g.
    app.keys(b"gg\x56j", 0.3)  # gg, V, j (select lines 1-2)
    app.keys(b":", 0.5)  # open the command line over the selection
    screen = app.screen.dump()
    check(
        ": opens the command line on the visual range",
        "'<,'>" in screen,
        screen,
    )
    # type "s/qux/dog/g" into the prefilled line
    app.keys(b"s/qux/dog/g\r", 0.7)
    body = app.repaint().dump()
    check(
        ":'<,'>s/.../g replaces inside the selection",
        "charlie dog delta" in body,
        body,
    )
    check("the lines outside the selection are untouched", "echo qux foxtrot" in body, body)

    # Visual mode, characterwise: select "alpha", substitute within it.
    app.keys(b"gg0\x76", 0.3)  # gg, 0, v — cursor on line 1, first char
    app.keys(b"5l", 0.3)  # extend the selection over "alpha"
    app.keys(b":", 0.5)  # open the command line over the selection
    app.keys(b"s/alpha/BETA/\r", 0.7)
    body = app.repaint().dump()
    check(":'<,'>s/.../ in a characterwise selection", "BETA" in body, body)

    for _ in range(4):
        app.keys(b":q!\r", 0.25)
    check("quits with :q!", app.exited(), app.screen.dump())

    app.close()
    shutil.rmtree(project, ignore_errors=True)
    print()
    if FAILURES:
        print(f"{len(FAILURES)} substitute smoke failures: {FAILURES}")
        return 1
    print("substitute smoke test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
