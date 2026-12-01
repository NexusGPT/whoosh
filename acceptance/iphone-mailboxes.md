# Acceptance: iphone-mailboxes (the phone's Mailboxes, screens 16 and 17)

Source: the accepted iPhone design of 18 Nov 2026 (screens 16 and 17 of `docs/design/boards/iphone-screens-s1/`, the Duo column in `docs/design/boards/iphone-duo-s1/`), the build plan's item `ux-mailboxes` and the test rows IP-mailboxes-1 and IP-mailboxes-2 (docs/TEST-PLAN.md).

## The owner's words for this surface (verbatim)

- Layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (18 Nov 2026; layout D, docs/DESIGN.md `iphone-picked-layout`).
- Look: "S1 is fine" (18 Nov 2026; look S1 Paper and Glass, docs/DESIGN.md `iphone-picked-style`).
- Branding: "Same branding please" (the Mac's logos, emblems and colours; docs/DESIGN.md `iphone-branding`).
- The Outbox: "at the top the outbox just like mail" (8 Nov 2026, 09:00, the Mac's Mailboxes; the phone keeps the word).
- The build: "Ok now I need you to develop, remember the rules for duo" (18 Nov 2026, the accepted build plan).
- Standing: "the UI work needs to be absolutely amazing please. I want award winning design"; "on all tests, EVER, i want you to stop the preview opening EVER. NEVER do it again".

## What the owner sees (the plan's finish line, `ux-mailboxes`)

| screen | the owner does | the owner sees |
|---|---|---|
| 16 Mailboxes | opens Mailboxes (the inbox's Back) | the title "Mailboxes", the chips (All, the first three accounts each with the Mac's emblem in its colour, "+27"), then Outbox first (only while a mail waits to leave), All inboxes, VIPs, Pinned, Snoozed, Drafts, Sent, Junk, Trash, Archive (the Mac sidebar's order), then the labels, then the smart folders; a count only where the core serves one |
| 16 | taps a chip | that chip is on; the lines below open the inbox over that account (All clears it) |
| 16 | taps a line | the inbox opens, titled with the line's name |
| 16 | taps Edit, then a mailbox | the mailbox is hidden outside Edit; Edit turns to Done |
| 17 Several accounts at once | taps "+27" | the title "Accounts" with "N of 30 shown", every account with its emblem and address (or "Needs sign-in"), a tick at its right |
| 17 | ticks three accounts | "3 of 30 shown"; "Show selected" appears |
| 17 | taps "Show selected" | the inbox opens over those accounts only, titled "3 of 30 shown" |
| 17 | taps the "+" key at the foot (owner 19 Nov) | the add-account screen opens (`iphone-add-account`, the quick start part's); the key replaces the Settings key on screen 17 only |
| inbox | taps Back | Mailboxes, screen 16 |

## Driven check

Driven check: `checks/mailboxesphone-check.py` (the round's line is in `checks/iphone/mailboxes.check`; test rows IP-mailboxes-1 and IP-mailboxes-2). It carries a MUTANTS table and its own `--selftest` turns each mutant red on its named case before the check is trusted. The check reads the app's own words (`rows iphone-mailboxes.*`, `iphone-inbox.title`, `iphone-frame.state`), never a picture; the pictures are the lead's to read against the drawing (docs/lanes/mailboxes.md lists the words).
