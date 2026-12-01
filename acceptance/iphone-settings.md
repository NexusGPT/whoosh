# Acceptance: iphone-settings (Settings in the app, screens 52 to 55 and 63 to 65)

Surface: `iphone-settings` (docs/surfaces/iphone-settings.md), part `settings` of the iPhone build of 18 Nov 2026 (docs/lane-dag.json). Plan item `ux-settings` (docs/lanes/iphone-plan.json).
These are the owner's words for this surface, copied from docs/DESIGN.md, docs/SPEC.md and the build plan, not written by a seat.

## The owner's words

- On the layout and the look: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (layout D) and "S1 is fine" (18 Nov 2026).
- On the branding: "Same branding please" and "THe whole logos and color needs to be exactly the same as mac app / please be consistent".
- On the notice icon: "notification should have the icon of the mailbox (or app general, to be decided in settings btw)" and "user can decide if he wants the general app emblem or the account emblem" (SPEC A188; docs/DESIGN.md `iphone-notice-icon`).
- On the quick start: "we need to have the quickstart of whoosh live (I feel like it's not the case yet ?)" (SPEC A170: Settings, General, "Show again").
- On the phone working alone: "of course you need to add email and password entry on the phone. A phone can be standalone and connected to mac" (19 Nov 2026, SPEC A205).
- On testing on the phone: "Ok I need to start doing test on the actual phone, probably need it on testflight" (19 Nov 2026, SPEC A204).
- On the build: "Ok now I need you to develop, remember the rules for duo".
- On quality: "the UI work needs to be absolutely amazing please. I want award winning design".

## What the owner sees (the plan's finish line for `ux-settings`, and the 19 Nov rows)

| step | screen | the owner does | the owner sees |
|---|---|---|---|
| P9.1 | 52 | opens Settings from Mailboxes | the large title, "Done", three groups of rows with the Mac's icon tiles: Accounts, Notifications · Decisions, AI and agents, Replies, Search, Swipes · Devices, General, About; the foot bar is the frame's: Back and the field "Find a setting" |
| P9.1 | 52 | taps the field, types "swi" | a field under the title; only the Swipes row stays; "zzz" gives "No setting matches that."; Cancel brings every row back |
| P9.2 | 53 | opens Accounts | every account with its mark, name, address and its state in words ("Sign in again" for the one that needs it); under the list "Add account" |
| P9.2 | 53 | taps "Add account" | the add-account screen of the quick start part opens; no second add-account screen exists |
| P9.2 | 54 | opens one account | its mark and state; "Pause syncing", "Banners and sounds"; "Sign in again" when it needs one; "Remove from this iPhone" in red |
| P9.2 | 54 | taps "Remove from this iPhone" | a review that names the account ("Name · address") and says what leaves this iPhone, "Nothing is deleted on the server."; Cancel keeps it, "Remove account" removes it and returns to the list |
| P9.3 | 55 | opens Notifications | the four styles drawn small (Breaks through, Quiet banner, Badge only, Nothing); "Icon on a notice" as two pictures, Account emblem and App icon, one ticked; one line per kind of mail with its style; "The badge counts" |
| P9.3 | 55 | picks a style for VIPs, then App icon | the line shows the pick; the tick moves to App icon |
| P9.3 | 63 | opens Devices | "This iPhone" and, only when a Mac is paired, its name and state; "Sync now"; with no Mac paired the page says "No Mac is paired yet" and asks for no Mac |
| P4.9 | 64 | opens Swipes | a sample row to try; the four slots (Right, short · Right, long · Left, short · Left, long) with their acts; a pick changes the inbox's swipe |
| P9.4 | 65 | opens General | Language (the 14 languages, each under its own name), Appearance, Show account emblems, Undo send, Quick start with "Show again", the door to the iPhone's own Settings |
| P9.4 | 65 | switches the language | every word of the app answers in that language at once; no word of another language, no English fallback |
| P9.4 | 65 | taps Quick start, "Show again" | the quick start opens at step 1 over the inbox; the seen flag keeps its value |

## Driven check

`checks/settingsphone-check.py` (the phone round's lines `settingsphone` and `settingsphone-languages` in `checks/iphone/settings.check`). Its test rows: IP-settings-1 (the functional cases) and IP-settings-2 (`--languages all`, 14 languages in turn) of docs/TEST-PLAN.md.
This acceptance is met when both lines end `N checks, 0 failed, 0 not judged` on the hidden test phone, and the lead has read the pictures of each screen against the accepted drawing (screens 52 to 55 and 63 to 65).
The check's MUTANTS table lists every broken copy and the case it turns red; `python3 checks/settingsphone-check.py --selftest` prints each one red (it needs no app).
