# Acceptance: iphone-swipe-row (the four swipes of an inbox row)

Surface: `iphone-swipe-row` (docs/surfaces/iphone-swipe-row.md), part `swipes` of the iPhone build of 18 Nov 2026 (docs/lane-dag.json). Plan item `ix-swipes` (docs/lanes/iphone-plan.json).
These are the owner's words for this surface, copied from docs/DESIGN.md and the build plan, not written by a seat.

## The owner's words

- On the quick start's step 3: "look here done is unclear" (docs/DESIGN.md, `iphone-swipe, clear`): on a swiped line the act's word is white on the solid selection blue and the line is shifted off it. The same on the inbox's swiped line (screen 10).
- On the phone's mechanisms: "on mac you have a lot of mechanism specific to the iphoen we need to tackle like long press, swipes, etc. You need your journey" (docs/IPHONE-JOURNEYS.md, line 3).
- On the layout and the look: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (layout D) and "S1 is fine" (18 Nov 2026).
- On the branding: "Same branding please" and "THe whole logos and color needs to be exactly the same as mac app / please be consistent".
- On the build: "Ok now I need you to develop, remember the rules for duo".
- On speed: "The objective is <50ms for any operation" (docs/CONSTANTS.md INTERACTION_COMMIT_MS).

## What the owner sees (the plan's finish line for `ix-swipes`)

| step | screen | the owner does | the owner sees |
|---|---|---|---|
| P1.2 | 10, 15 | swipes row 0 to the right, short | the row follows the finger; the word "Done", white on the solid selection blue, shows under the shifted row; one tick in the hand past the word; the row leaves; the undo capsule reads "Marked done" |
| P1.3 | 10, 30 | swipes row 0 to the left, short | the word "Snooze" under the row; the Snooze sheet rises with its times; a time runs the act, the row leaves, the capsule reads "Snoozed" |
| P1.4 | 10 | swipes row 0 to the right, long (Pin is one pick away in Settings, Swipes) | the word changes to the second act ("Mark unread", or "Mark read" on an unread row, screen 64) as the finger goes on, with a second tick; the row's read state changes |
| P1.5 | 10, 29 | swipes row 0 to the left, long | the word changes to the fourth act ("Label"); the label sheet opens over the mail |
| P1.12 | 3, 64 | makes the first three swipes | each shows one coach line under the word ("Pull further for Mark read" on an unread row); the fourth shows none |
| rule 2 | the row | uses the accessibility actions | each of the four acts is a named action on the row (Done, Mark unread, Snooze, Label) and does what its swipe does |
| rule 3 | 9 | starts a swipe at the very edge, or swipes sideways on a list | the edge is the system's (back); a sideways swipe on a row never changes the tab |

## Driven check

`checks/swipesphone-check.py` (the phone round's lines `swipes` and `swipes-timing` in `checks/iphone/swipes.check`). Its test rows: IP-swipes-1 to IP-swipes-5 (docs/TEST-PLAN.md) and IP-swipes-6 (the coach line).
This acceptance is met when the check ends `N checks, 0 failed, 0 not judged` on the hidden test phone, and the lead has read the pictures of each pose against the accepted drawing (screens 10, 15, 30, 64).
The check's MUTANTS table lists every broken copy and the case it turns red; `python3 checks/swipesphone-check.py --selftest` prints each one red.
