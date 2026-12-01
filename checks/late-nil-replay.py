#!/usr/bin/env python3
"""Newmessage, 21 Nov 2026. THE LATE NIL, REPLAYED (a stand-in, red today; not part of --selftest).
The order: the Send sheet is shown; it leaves (the model closes it); the model asks for Add; the system writes the LATE nil of the Send sheet through the
presenter's item binding. The presenter's setter (`ComposerPhoneSheets.swift`: `set: { if $0 == nil, current { state.sheetClosed() } }`) calls `sheetClosed()`, which
closes whichever flag is open: `if fromOpen {..} else if add.open { add.open = false } else if options.open {..}`. The late nil of Send then closes the Add that was just asked for.
This replay ports exactly those lines (it refuses to run when the Swift no longer has them) and says whether Add stays wanted. Exit 1 = red."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "Sources/Features/ComposerPhone/ComposerPhoneSheets.swift"), encoding="utf-8").read()
src = "\n".join(re.sub(r"//.*$", "", l) for l in src.splitlines())
setter = "set: { if $0 == nil, current { state.sheetClosed() } }" in src
closer = "if fromOpen { fromOpen = false } else if add.open { add.open = false } else if options.open { options.closedBySystem() }" in src
by_shown = ".phoneSheet(item:" in src        # the shared piece (root's), once it lands, takes a nil only for the sheet the system showed
if not (setter and closer) and not by_shown:
    print("late-nil-replay: the Swift no longer has the lines this replay ports; rewrite the replay"); sys.exit(2)

st = {"from": False, "add": False, "send": True}      # Send is open and shown
shown = "send"
st["send"] = False                                    # the model closes Send
st["add"] = True                                      # the model asks for Add at once (the camera key)
late_nil_for_send = True                              # the system finishes Send's leaving and writes its nil
if late_nil_for_send:
    if by_shown:
        if shown == "add":
            st["add"] = False                         # a nil is taken only for the sheet the system shows
    else:
        if st["from"]: st["from"] = False
        elif st["add"]: st["add"] = False             # the line of the cause
        elif st["send"]: st["send"] = False
print("late-nil-replay: Add wanted after the late nil of Send = %s (expected True) -> %s" % (st["add"], "green" if st["add"] else "RED"))
sys.exit(0 if st["add"] else 1)
