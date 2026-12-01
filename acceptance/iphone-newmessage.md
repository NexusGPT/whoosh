# Acceptance: iphone-newmessage (screens 40 to 43: new message, the people, the Add sheet, send later and tracking)

Source: the accepted iPhone build plan (docs/lanes/iphone-plan.json, todo `functionality-newmessage`) and docs/IPHONE-JOURNEYS.md "P3. Write and send (the Mac's J3)". These are the owner's words for this surface, copied from where he said them, not written by a seat.

## The owner's words (verbatim)

- The build: "Ok now I need you to develop, remember the rules for duo" (18 Nov 2026, the accepted build plan).
- The layout, for every phone screen: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (18 Nov 2026; docs/DESIGN.md `iphone-picked-layout`, layout D).
- The look: "S1 is fine" (18 Nov 2026; `iphone-picked-style`, S1 Paper and Glass).
- The brand: "Same branding please" (the Mac's logos and colours).
- The bar: "the UI work needs to be absolutely amazing please. I want award winning design".
- The permissions: iPhone camera permission "asked only" at the tap that needs it, "explained in the app before the system prompt" (docs/PRD.md:38, the access-permissions row, owner's default of 2026-11-07, disclosed).
- The controls: "the email sender account selector button isn't working btw, you haven't properly tested every button/feature" (8 Nov 2026): every control on the screen is clicked once by a driven check with a visible outcome asserted.

## What the owner sees (the plan's finish line and the journey's steps 1, 2, 6, 7, 8, 9)

| step | screen | the owner does | the owner sees |
|---|---|---|---|
| P3.1 | 40 | taps New mail on the bar | the head at the top (Cancel, "Draft kept" once saved, "New message"), the cursor in To, the keyboard up, and no foot bar |
| P3.2 | 41 | types two letters in To; taps the person | the people from the mail received and sent ("Li" lists Linea Supply); the tap makes the chip |
| P3.6 | 42 | taps the file mark | the Add sheet: Take a photo, Photo library, Scan a paper, Files |
| P3.6 | 42 | taps Take a photo, or Scan a paper | a card in the app says what the door is for; only "Allow the camera" goes on; "Not now" closes the sheet and asks nothing |
| P3.7 | 37 | taps Send | the undo capsule; the outbox holds one entry |
| P3.8 | 38 | taps Undo | the message is a draft again, words and recipient kept |
| P3.9 | 43 | long presses Send; taps a time | the sheet of times (Send now, Tomorrow morning, Next week, Pick a date…); the pick writes a scheduled entry that holds the time (tracking: drawn, not built: the engine has no field for it) |

## Driven check

Driven check: `checks/composerphone-check.py` (steps `newmessage-1` to `newmessage-4`, printed as `IP-newmessage-1.<case>` to `IP-newmessage-4.<case>`), loaded by `checks/iphone/newmessage.check`, run by `scripts/iphone-round.sh` through `checks/iphone/run.py`; `checks/dictationphone-check.py --live` is test row IP-newmessage-5. This acceptance is met when `WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/composerphone-check.py` ends with `N checks, 0 failed, 0 not judged` and the lead has read each picture of 40 to 43 against the accepted drawing (docs/design/boards/iphone-screens-s1/, screens 40 to 43). The check carries a MUTANTS table: 52 broken copies of these screens and 14 deleted acts on its stand-in (83 and 25 with the reply's J7.4 steps in the same file), each seen red by `--selftest`.
