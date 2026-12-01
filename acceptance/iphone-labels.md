# Acceptance: iphone-labels (screens 44 to 48 of the accepted iPhone design)

Source: the owner's words on the iPhone build and the SPEC rows that name the labels editor. Surface file: docs/surfaces/iphone-labels.md (layout D, look S1). The part: `labels` of docs/lane-dag.json.

## The owner's words (verbatim)

- The build: "Ok now I need you to develop, remember the rules for duo" (18 Nov 2026, the accepted build plan).
- The layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (18 Nov 2026).
- The look: "S1 is fine" (18 Nov 2026).
- The branding: "Same branding please" (the Mac's logos and colours).
- A158 (12 Nov 2026, the Needs Reply label showing "0 accepted"): "looks like filter not working yet. AI filter seeing 0 messgaes" and "have you found the issue for the AI accepting 0 mails ?"
- A159 (12 Nov 2026, three rule rows, one remove control): "impossible to delete extra rules also"
- A161 (13 Nov 2026, 07:30): "for the rule we shoudl have the actual rule (e.g., "Domain") and condition (is/is not) separately"

## What the owner sees (the observable outcome)

| screen | the owner does | the owner sees |
|---|---|---|
| 44 Labels | opens Labels from Mailboxes; taps Edit | the labels in two sections, Tabs and Yours, with their accents and their depth; a handle on each label they own; a drag moves one label one place up; the tag says which engine sorts |
| 45 A label | opens "Suppliers" | its name, colour and meaning; three steps, each with its count and its switch; what Save would change; Save at the top |
| 46 Entry rules | opens the first step; taps "Add a rule" | a rule line with a FIELD menu and a CONDITION menu beside the value, and a remove control on every line; "These rules pick N mails" follows each key |
| 47 A rule line | sets Domain, is, the supplier's domain | the line reads Domain, is, the domain; the count is the fixture's N |
| 48 AI sorting | opens the second step | what the AI reads; one line with the trust level in force (the ledger's constant); who decides, by the engine's name; each mail with its ruling; when the AI was sure of none, why (judged N, its best, the bar) |
| Preview, Save, Re-run | taps the eye, Save, Re-run | who joins and who leaves; the Re-run question after Save; the label holds exactly the mails the preview named |

The label page says "Rules are edited on the Mac." until the owner says drop (question Q3 of docs/lanes/iphone-plan.json; the answer is the line `labels-edit-on-mac: keep` or `drop` in docs/DESIGN.md; one constant, `LabelsPhoneChoices.editOnMacLine`, flips it).

## Driven check

Driven check: `checks/labelsphone-check.py`, loaded by `checks/iphone/labels.check` (line `labelsphone`), run in the hidden rig by `scripts/iphone-round.sh`:
`WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<the iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/labelsphone-check.py`.
This acceptance is met when that command ends `N checks, 0 failed, 0 not judged` (exit 0) and the lead has read each picture of the surface against screens 44 to 48.
Its MUTANTS table, each seen red before the check reads green: `python3 checks/labelsphone-check.py --selftest`.

A place is judged at rest (labels r3, 24 Nov 2026): each case that measures a place (IP-labels-7 box-home, box-head, box-steps, box-page, box-rule-line, box-rulings, box-chips) waits for the app's own sign that the page stands: the app idle (the part's no-op door `iphone-labels-contacts.test.settle`, then the socket's phases of that event within 5 ms), the page on top drawn in one copy (the `page` row's `top_copies`, counted by each copy's appear and disappear), the Rule sheet standing or gone as the case needs, and two reads in a row that agree. At rest and wrong is FAIL; never at rest within 15 s is "not judged: late".
