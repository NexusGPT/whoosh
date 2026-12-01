surface: iphone-inbox
picked-layout: D, the mail frame with the one field — inherited from docs/DESIGN.md (iphone-picked-layout; owner, 18 Nov 2026)
picked-style: S1 Paper and Glass — inherited from docs/DESIGN.md (iphone-picked-style; owner, 18 Nov 2026)
state: picked-on-localhost; locked when the owner has seen it on the running build (wave 1 of the iPhone build)
build part: inbox (docs/lane-dag.json)
drawn on: http://127.0.0.1:8792/design/boards/iphone-screens-s1/
previous-picked-layout: mail-26 — owner (card, 2026-11-07, on the board drawn from the owner's own reference [words not kept]: Apple Mail iOS 26's inbox, moodboard/13-apple-mail-26-inbox.png) ; re-copied 2026-11-08 02:58 after the mac-search screen round, app lock unchanged
previous-picked-style: glass-light — owner (card, 2026-11-07 19:16; board docs/design/boards/iphone-style/glass-light: "Paper and Glass", the Mac's Native Glass light scheme on the phone, flat paper-white mail, glass only on what floats; its dark scheme is the second frame set) ; re-copied 2026-11-08 02:58 after the mac-search screen round, app lock unchanged
layout-alternatives: 7 over three rounds (round 1: list-first, cards, split-rail, rejected "noen of them works"; round 2: search-hero, menu-bar, mail-hybrid, answered with the reference image; round 3: mail-26, confirmed); all blind except round 3, informed by the owner's image
layout-axis:         what the screen fundamentally is; round 3 = the owner's reference skeleton
style-alternatives: 2 (glass-dark: true black ground lit only by mail; glass-light: paper and glass), both informed by the picked layout and the Mac boards
style-axis: which scheme leads on the phone (dark first vs light first); both ship both schemes
motion: restrained; the pill rises and docks over the keyboard; swipe actions follow the finger and commit past the word; the undo capsule slides up above the bar; no parallax, no bounce (board glass-light "motion line")
boards:        http://127.0.0.1:8792/design/boards/iphone-layout-3/ (picked) · http://127.0.0.1:8792/design/boards/iphone-layout-2/ · http://127.0.0.1:8792/design/boards/iphone-layout/
journeys:      J7.2-J7.5, J4.10, J4.11, J2.1-J2.5 (search in place)
links-in:      lock-screen notification · J7.1; Welcome (iPhone) after the QR · J4.10; Thread back · J7.2
links-out:     Thread · tap · J7.2; Composer · reply · J7.4; Mailboxes screen · back button; Search · the pill · J2.1; Settings · the Mailboxes screen's foot
previous-state: picked-on-localhost
