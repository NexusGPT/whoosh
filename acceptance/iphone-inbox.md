# Acceptance: iphone-inbox (the phone's inbox, screens 9, 11 to 15 and 8c)

Source: the accepted iPhone design of 18 Nov 2026 (screens 9 to 15 of `docs/design/boards/iphone-screens-s1/g1.mjs`, screen 8c of `g0.mjs`, the Duo column in `docs/design/boards/iphone-duo-s1/`), the build plan's item `visual-inbox` and the test rows IP-inbox-1 to IP-inbox-4 (docs/TEST-PLAN.md; IP-inbox-5's swipe picks moved to the settings part's screen 64).

## The owner's words for this surface (verbatim)

- Layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (18 Nov 2026; layout D).
- Look: "S1 is fine" (18 Nov 2026; look S1 Paper and Glass).
- Branding: "Same branding please" (the Mac's logos, emblems and colours).
- The build: "Ok now I need you to develop, remember the rules for duo" (18 Nov 2026).
- The phone alone: "Ok I need to start doing test on the actual phone, probably need it on testflight"; "of course you need to add email and password entry on the phone. A phone can be standalone and connected to mac" (19 Nov 2026).
- Speed: "The objective is <50ms for any operation".
- Standing: "the UI work needs to be absolutely amazing please. I want award winning design"; "on all tests, EVER, i want you to stop the preview opening EVER. NEVER do it again".

## What the owner sees

| screen | what is on it | how it is reached |
|---|---|---|
| 9 | the account emblems top left, Select and the filter key top right, the title "All Inboxes" with "23 unread" under it, the tabs under the title, the rows | launch |
| 11 | a long press on a row: the list dims, the mail's peek (subject, sender · time · tab, its opening lines) and its menu: Reply, Done, Snooze, Label, Pin, Mark read, Junk, Block sender (Block sender asks first, naming the address) | long press a row |
| 12 | Select: Cancel top left, "3 selected" and Select all top right, ticks on the rows, the bar Done, Snooze, Label (a sheet of the labels), Unread, More | Select, tick 3 rows |
| 13 | the filter: the menu Unread, Needs Reply, With files, From VIPs, "Only <the account of the mail in view>" (absent on an empty list); the chip "Unread ×" under the tabs; only unread rows; the line "Show only unread" | the filter key, Unread |
| 14 | "No network. Showing stored mail." above the stored rows, which stay; Done still commits | no network |
| 15 | the capsule "Marked done" with Undo | Done on a row or on a selection |
| 8c | "No account yet", "Add one to fill this inbox.", the key "Add account", which opens the one add-account screen | no account on the phone |

## The check

`checks/inboxphone-check.py` (IP-inbox-1 to IP-inbox-4) and `checks/parity/par-inboxphone.py` (pull to refresh), loaded by `checks/iphone/inbox.check`. Each carries a MUTANTS table; `--selftest` turns every mutant red on its stand-in. The lead runs them on the hidden test phone:

`WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<the iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/inboxphone-check.py`
