# Acceptance: iphone-widgets (the Home widgets, screen 70)

## The owner's words

- Look: "S1 is fine" (18 Nov 2026), the picked style Paper and Glass (docs/surfaces/iphone-widgets.md `picked-style`).
- Layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (18 Nov 2026), the picked layout D.
- Branding: "Same branding please": the Mac's logo and colours, so the widgets draw the app's own icon file and WhooshPalette tokens.
- Build: "Ok now I need you to develop, remember the rules for duo" (18 Nov 2026).

## What the owner sees (screen 70, docs/design/boards/iphone-screens-s1)

| widget | sees | taps |
|---|---|---|
| count (small, and the lock-screen circle) | the Whoosh mark, the words "Needs Reply", the count of mail to answer, the senders | the app opens |
| search (medium) | the field "Search" with its microphone, then the newest mail to answer (sender, subject, time) | the field: the app opens on the search with the field focused; a row: that mail opens |

## Driven check

`checks/widgetsphone-check.py`, loaded by `checks/iphone/widgets.check` (test row IP-widgets-1):
the app's count of mail to answer equals the sample's (6); the count the app wrote for the widget equals it; `whoosh://search` from the inbox lands on surface `iphone-search`;
the sources hold the two widgets, no hand-typed colour, the app's own icon, catalogue words only. It carries a MUTANTS table (13) and its `--selftest` prints each red.
Screen 70 pictured from the widget preview: read by the lead (the report docs/lanes/widgets.md names the preview and the words).
