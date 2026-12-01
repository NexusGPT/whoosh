# Acceptance: iphone-live-activity (screen 69, a Live Activity for a send in its undo window)

Source: the accepted build plan of the iPhone build (docs/lanes/iphone-plan.json: screen 69, todo `functionality-liveactivity`; docs/DESIGN.md iphone picked look). These are the owner's words, copied, not written by a seat.

## The owner's words (verbatim)

- The build: "Ok now I need you to develop, remember the rules for duo" (18 Nov 2026, 14:40; the accepted build plan).
- The look: "S1 is fine" (18 Nov 2026; style S1 Paper and Glass, docs/surfaces/iphone-live-activity.md).
- The layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (18 Nov 2026; layout D).
- The branding: "Same branding please" (the Mac's logos and colours: the brand envelope, the palette tokens).
- The undo window: "Undo window" is a setting of General; its default is UNDO_SEND_DEFAULT_S (docs/CONSTANTS.md), the number the Mac's undo capsule counts from.

## What the owner sees (the accepted design, board iphone-screens-s1 screen 69 "A send in flight")

| step | the owner does | the owner sees |
|---|---|---|
| 1 | sends a reply | one Live Activity starts: the Whoosh mark, "Sending" with the seconds left, "to <the person>", a ring that empties and an Undo pill |
| 2 | looks at the Dynamic Island or the Lock Screen | the same two lines, the ring and Undo, in the island's black or on the Lock Screen's card |
| 3 | taps Undo (in the app or on the activity) | the activity ends at once; the text is back in the reply field |
| 4 | lets the window run out | the activity ends; the reply has gone |
| 5 | has no network when the send is due | the Lock Screen row says "Outbox" and "Sends when the network is back" with a warning dot, no countdown |

## The driven check

`checks/liveactivityphone-check.py` (test row IP-liveactivity-1; risks RI-01, RI-40), run in the round by `checks/iphone/liveactivity.check`. It sends in the fixture and reads the system's own list of activities: one per send, its state holding UNDO_SEND_DEFAULT_S, ended by Undo (both doors) and by the window's end. It draws the activity's views in the app's preview host (`iphone-live-activity`, door `iphone-live-activity.preview.open`) and reads the state the preview draws. The pictures of the preview host are read by the lead, one by one, before this surface is counted as passed.
