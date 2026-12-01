# Acceptance: iphone-notices (the phone's notices, 18 Nov 2026)

Source: the owner's words of 18 Nov 2026, copied, not written by a seat. The design: docs/design/boards/iphone-screens-s1/ screens 66 to 68 and the badge of 74 (work home); docs/IPHONE-JOURNEYS.md P6.

## The owner's words

- "notification should have the icon of the mailbox (or app general, to be decided in settings btw)" (SPEC A188)
- "No I mean in the corener here ... user can decide if he wants the general app emblem or the account emblem" (docs/DESIGN.md iphone-notice-icon)
- "Ok now I need you to develop, remember the rules for duo" (the accepted build plan)
- "S1 is fine" (the look) · "Same branding please" (the Mac's logos and colours)

## What the owner sees (the signed steps of P6)

| step | screen | the owner does | the owner sees |
|---|---|---|---|
| P6.1 | 66, 67 | nothing: a mail arrives | by its weight: a banner that breaks through, a quiet banner, the badge only, or nothing. The notice carries the mailbox's emblem, or the app icon when Settings says so |
| P6.2 | 66 | long press the notice; Done or Snooze | the notice leaves; the app never opened |
| P6.3 | 68 | long press, Reply; type; Send | a field on the notice; the reply is one entry in the outbox, from the mailbox the mail came to, with the undo window |
| P6.5 | 67 | Copy on a sign-in code notice | the code is on the pasteboard |
| 74 | 74 | looks at the icon | the badge counts what Settings says: mail to answer, or unread |

## Driven check

Driven check: `checks/noticesphone-check.py` (test rows IP-notices-1, IP-notices-2, IP-notices-3 of docs/TEST-PLAN.md), loaded by `checks/iphone/notices.check`. Run on the hidden test phone: `WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/noticesphone-check.py`.

- The check reads the notices the app WOULD post (`rows iphone-notices.recorded`): a simulator's lock screen cannot be read. The lead reads the pictures of the surface one by one before this acceptance is met (CONSTRAINTS, owner 2026-11-18 19:15).
- The emblem picture needs the Communication Notifications capability (SPEC A188). On an unsigned simulator build that one case reads NOT JUDGED and names the capability; it is never a pass. It is met on a signed build on a device.
