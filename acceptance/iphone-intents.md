# Acceptance: iphone-intents (screen 72: Siri, Shortcuts, Spotlight, Focus)

Source: the owner's words for the iPhone build and for this surface, copied, not written by a seat.

## The owner's words (verbatim)

- Build order, 18 Nov 2026: "Ok now I need you to develop, remember the rules for duo" (the accepted build plan; the Duo rules bind every phone screen).
- Look, 18 Nov 2026: "S1 is fine" (picked-style S1 Paper and Glass, docs/surfaces/iphone-intents.md).
- Layout, 18 Nov 2026: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (picked-layout D).
- Branding, 18 Nov 2026: "Same branding please" (the Mac's logos and colours).
- Outside the app, 18 Nov 2026, SPEC A179: "also a settings in ios settings for mail obviously" (the group "Outside the app" of the plan, screen 72 is its Siri, Shortcuts and Focus card).

## What the owner sees (screen 72, drawn in docs/design/boards/iphone-screens-s1, g5.mjs)

| act | the owner does | the owner sees |
|---|---|---|
| Search my mail | says or runs "Search my mail for quote" | Whoosh opens on its search: "quote" in the field, the conversations that carry it listed |
| New message to | says or runs "New message to <person>" | Whoosh opens the composer as a new message, the person in To |
| Focus filter | turns a Focus on with one account chosen | only that account's notices arrive; the other accounts' notices are held back; the filter ends with the Focus |

## The driven check

`checks/intentsphone-check.py` (test rows IP-intents-1 and IP-intents-2, risks RI-41 and RI-42), listed in `checks/iphone/intents.check`. It runs the real intents in the phone app through the socket's served verb `fixture intent`, reads the screen words and the recorded notices, and carries a MUTANTS table. It ends with `N checks, 0 failed, 0 not judged`.
It is seen red on each mutant by `python3 checks/intentsphone-check.py --selftest` (the stand-in) and, on the real app, on each broken copy of `BROKEN_COPIES` in the check file.

Not judged by this check, and not claimed: the system's own surfaces (Siri's voice, the Shortcuts editor, the Focus settings card); only a built phone with a signed identity shows them.

## The preview page (drawing 72, picture state `iphone-outside-siri / preview`)

Under "Siri and Shortcuts": "Whoosh", "2 acts", and one tile per act, the act's summary words with its parameter as a token on the accent's tint ("Search my mail for [Words]", "New message to [Person]"). Under "Focus": the filter's own description and its "Accounts" line with the accounts' names (the chosen ones; every account when none is chosen). Everything is read from the declarations (`IntentsPhoneSummary`, `WhooshFocusFilter`, `FocusAccountQuery`'s directory, `IntentsFocusStore`); a line the filter holds no value for ("May notify") is not drawn. "The iPhone's own search" (drawing 72's middle card) is not built: the app has no system search index.
