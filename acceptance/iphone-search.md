# Acceptance: iphone-search (screens 18 to 22: the field searches, asks and runs commands)

Source: docs/DESIGN.md (iphone-picked-layout, iphone-picked-style), docs/lanes/iphone-plan.json todo `ux-search`, docs/TEST-PLAN.md rows IP-search-1 to IP-search-4 and IP-palettephone-keep. Drawn on `docs/design/boards/iphone-screens-s1/` (g1.mjs, screens 18 to 22) and `docs/design/boards/iphone-duo-s1/` (the closed screen's search strip: Cancel, Filter, Save).

## The owner's words

- Layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (18 Nov 2026)
- Look: "S1 is fine" (18 Nov 2026)
- Branding: "Same branding please" (the Mac's logos and colours)
- The build: "Ok now I need you to develop, remember the rules for duo" (the accepted build plan, 18 Nov 2026)
- The bar: "the UI work needs to be absolutely amazing please. I want award winning design" (7 Nov 2026)
- The rule for every control: "the email sender account selector button isn't working btw, you haven't properly tested every button/feature" (8 Nov 2026): every control on the screen is clicked once by the driven check, with its visible outcome read.

## What the owner sees at each screen

| screen | the owner does | the owner sees |
|---|---|---|
| 18 | taps the field with nothing typed | the recent searches, the smart folders and the people, before any letter; the field rises with the keyboard and carries "Cancel" |
| 19 | types "quote" | the count line "N matches · M related"; each match with the typed letters in bold or one line of text around them; above the field the offers (a sender, "From domain <domain>", a label, "Has a file", "This year", "New message to <person>"); a tap on an offer makes a pill in the field and takes the word it stood for out of the text; the typed word "from" never becomes a pill |
| 19 | types "move" | the command "Move to another account" first among the results; a tap opens the account list, a pick moves the focused mail and the search closes |
| 20 | presses the search key (Return) | the keyboard goes down; three parts in order: the matches, the section "Related" with the related mail, the closed line "All other mail" with its count (a tap opens the rest); while the meaning index is being made, the line "Search by meaning: N of M mails ready"; the foot shows Mailboxes, the field with its pills, Compose |
| 21 | types "zxqv" | the count line "0 matches · 0 related"; a large sign, "No match" and a sentence that names the typed words; with one account picked, the button "Search every account" |
| 22 | taps Save beside the count line | the list dims and a sheet "Save as smart folder" rises over the keyboard with the folder's name and Save; Save adds a smart folder that the Mailboxes screen lists |
| closed Duo | the same screens | the frame draws Cancel, Filter and Save in the system's column; the field stands alone across the foot |

## Driven check

Driven check: `python3 checks/searchphone-check.py --live` on the hidden test phone (line `searchphone` in checks/iphone/search.check), which ends with `N checks, 0 failed, 0 not judged`; for the closed Duo launches `--live --column-only`. The palette door stays covered by `python3 checks/palettephone-check.py` (line `palettephone`, IP-palettephone-keep). Each check carries its MUTANTS table and its `--selftest` (a stand-in app, every mutant seen red) before it reads green (docs/TESTING.md:13).
