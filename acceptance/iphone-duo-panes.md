# Acceptance: iphone-duo-panes (the opened iPhone Duo: the list and the mail side by side)

Source: the accepted Duo design of 18 Nov 2026 (`docs/design/boards/iphone-duo-s1/`, frames O1 to O3, movement A4, mechanics M1, M3, M4, M5,
M10), the build plan's todo `mobile-duo-panes` (docs/lanes/iphone-plan.json) and the unit `duo-panes` (docs/lane-dag.json).

## The owner's words for this surface (verbatim)

- Layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (18 Nov 2026; layout D).
- Look: "S1 is fine" (18 Nov 2026; look S1 Paper and Glass).
- The Duo drawings: "ok good for design" (18 Nov 2026).
- The build: "Ok now I need you to develop, remember the rules for duo" (18 Nov 2026).
- Speed: "The objective is <50ms for any operation".

## What the owner sees

| frame | what is on it | how it is reached | built |
|---|---|---|---|
| O1 | the list on the left, the mail on the right, a hairline between; the mail selected in the list is open on the right; a tap on another row opens that mail on the right | the app in a space where PANE_LIST_MIN_PT + PANE_MAIL_MIN_PT fit across (RIG_SPACE=951x669) | yes; the selected row on the solid selection is root/frame 06f22af06 (`PhoneRow.current`) with the inbox part's line |
| O2 | the reply on the right while the mail it answers stays whole on the left | the field of the open mail | yes |
| M1 | closing the space shows the stack on the same mail; opening it shows the panes again, that mail selected, the reply started keeps its words | `layout space 466x678`, then `951x669` | the socket's `layout space <w>x<h>` and `layout space launch` are root/frame 87ce4daa8 (PhoneLayoutVerb, PhoneFrameState.liveSpace); the reading line is not kept (the open mail's scroll is the openmail part's) |
| (risk) | an inbox sheet opened beside the mail is drawn once | Select, a row, Label in the list | case duopanes-sheet; its count is the inbox part's `label_sheet_drawn` |
| O3 | results on the left, the first result's mail on the right with its found passage unfolded; a tap on another result opens it there | the search | yes; the found words' marks are the open mail's own (the search's open path) |
| M5 | a file dragged from the mail on the left into the reply on the right | a socket drop | not built: the phone's reply has no attach act to drop on |
| M10 | the send wave from the Send key, in the mail pane, across both panes to the far edge in SENDWAVE_MS (a tint ring; the Mac's shader stays the Mac's) | Send in the reply | yes; Reduce Motion turns it off |

## The check

`checks/duopanes-check.py`, loaded by `checks/iphone/duopanes.check`. It carries a MUTANTS table; `--selftest` turns every mutant and every
deleted act red on its stand-in. Its row `rows iphone-duo.panes` is served once the lead places the line of `_captures/duopanes/feature-list-line.txt`
(DuoPanesFeature in FeatureRegistry.all); until then every case reads NOT JUDGED. The lead runs it on the hidden test phone:
`WHOOSH_RIG_HIDDEN=1 RIG_SPACE=951x669 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/duopanes-check.py`.
In a narrower space every case is NOT JUDGED with the space it read.
