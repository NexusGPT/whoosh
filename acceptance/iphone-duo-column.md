# Acceptance: the closed iPhone Duo's side column (surface duo-closed)

## The owner's words
- 18 Nov 2026, on the Duo board: "ok good for design" (boards/iphone-duo-s1, C1 to C5, A1 to A3, M2, M8).
- 18 Nov 2026, layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?"; look: "S1 is fine".
- 18 Nov 2026: "Ok now I need you to develop, remember the rules for duo".

## What passes (RIG_SPACE=466x678, RIG_BAR_EDGE=trailing)
- C1 inbox, C2 open mail, C3 reply, C4 search, C5 Mailboxes are reached; on each, every key stands in one column beyond the app's box, on one axis.
- Rule 3: a key on two screens keeps its place when C1 opens C2, and the inbox's keys are back in place after Back.
- A1: the column's words change in place; the frame's sign swap runs within MOTION_MAX_MS.
- M2, A3: after Send on C3 the act key reads Undo, in Send's place, with a ring over UNDO_SEND_DEFAULT_S; a press in the first 300 ms is ignored; a press after it takes the send back.
- M8: on the open mail the column carries Previous message and Next message; a tap opens the next mail; a slide of two key heights shows a card naming the mail two down while the open mail stays; lifting opens that mail.
- On the phone's foot nothing of this part changes.

## The check
- `checks/duocolumn-check.py` (IP-duocolumn-1, IP-duocolumn-src), line `duocolumn` of `checks/iphone/duocolumn.check`; `--selftest` runs the stand-in and every broken copy.
