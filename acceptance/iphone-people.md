# Acceptance: iphone-people (screens 49 to 51: the people list, a person with Merge, the notes list)

Source: the accepted iPhone build plan of 18 Nov 2026 (docs/lanes/iphone-plan.json, todo functionality-people) and docs/IPHONE-JOURNEYS.md P7.3 (the Mac's J8). These are the owner's words and the plan's finish lines, copied, not written by a seat.

## The owner's words (verbatim)

- The build: "Ok now I need you to develop, remember the rules for duo"
- The layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (layout D)
- The look: "S1 is fine" (S1 Paper and Glass)
- The branding: "Same branding please" (the Mac's logos and colours)
- The bar: "the UI work needs to be absolutely amazing please. I want award winning design"
- The rule of 8 Nov: every button and control on a screen is clicked once by a driven check with a visible outcome asserted ("the email sender account selector button isn't working btw, you haven't properly tested every button/feature")

## The plan's finish lines (verbatim)

49 lists contacts; 50 a contact page with Merge, which joins two fixture addresses into one card; 51 Notes and reminders lists each note on its mail and a tap opens that mail

## What the owner sees at each step (the signed visible result)

| step | screen | the owner does | the owner sees |
|---|---|---|---|
| P7.3 (Every note) | 51 | Mailboxes, then Notes | the notes and the reminders that are due, each on its mail; a tap opens that mail, and Back lands on the notes again |
| contacts | 49 | Mailboxes, then People | every person, most mail first, with their first address and the count of their mail; a star on a VIP; "VIPs only" narrows the list; the foot's field finds a person |
| a contact | 50 | taps a person | their circle, name, every address as one card, the mail from all of them newest first; a tap on a mail opens it |
| merge | 50 | taps "Merge into one card" on Linea Supply | one card holding orders@linea-supply-example.com and billing@linea-supply-example.com and every mail of both; no third address joins |

## Driven check

Driven check: `checks/peoplephone-check.py`, listed by `checks/iphone/people.check` (row IP-people-1 of docs/TEST-PLAN.md; risks RI-10 and RI-15). It is run on the hidden test phone by `scripts/iphone-round.sh`, and trusted only after `python3 checks/peoplephone-check.py --selftest` ends with `0 failed` and every mutant of its MUTANTS table named and red. This acceptance is met when that run ends `N checks, 0 failed, 0 not judged` and the lead has read each picture of the three screens against the accepted drawing (docs/design/boards/iphone-screens-s1 screens 49 to 51), on the phone and on the closed iPhone Duo.
