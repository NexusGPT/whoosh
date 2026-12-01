# Design lock — Whoosh

state: picked-on-localhost (rung 1 layout three-pane; rung 2 style native-glass, with four owner-asked changes to draw into v2 and build; `locked-on-build` after the live build confirms) — history: layout-picked (rung 1 done; rung 2 round 1 REJECTED 2026-11-07 15:17 ("they are ALL really bad"); Cue's own direction Comet REJECTED 15:33 ("still not working"); round 2 = ten unique directions in progress, the owner picks on return; `picked-on-localhost` when both lines exist, `locked-on-build` after the live build confirms)
picked-layout: three-pane — owner, 2026-11-07
picked-style:  native-glass — owner, 2026-11-07
picked-reader: conversation — owner, 2026-11-07 (the reading pane of mac-main, from five alternatives in docs/design/boards/reader/)
quality-bar: award-winning design (owner, 2026-11-07; binding on every surface: each unit is scored against it before any completion word)

## Taste (extracted from the owner before boards rendered, 2026-11-07)
references: GotMail, Superhuman and other mail apps with a beautiful interface (owner, first message); GotMail's notch, sign-in code pills and three-pane Mac layout; Superhuman's speed, split inbox and command palette. Reference material: the public pages and reviews in research/ (owner card).
anti_references: "Apple Mail: plain and slow" · "Hey: oversized spacing, playful chrome" · "Shortwave: busy and cluttered" · "Outlook: corporate density" (owner card, all four picked)
moodboard: seven images the owner sent 2026-11-07, kept at docs/design/moodboard/01.png to 07.png with the lead's reading in docs/design/moodboard/README.md: panels (white cards on grey, or frosted glass over a wallpaper, light and dark), one blue accent, SF-style sans, coloured status chips, inline key hints beside actions, rounded 10 to 14 px.
liked-most: "i like the ASCII pixelated type layout" (owner, 2026-11-07, on the moodboard): the coarse pixel-dither texture of images 04 and 05; the aurora board carries it as its signature, the other two show one dithered frame. Three more images at 15:03 (08 a dot streak, 09 a black hole in ASCII characters, 10 a crescent Earth in blue dots, all on pure black) plus a link to an image-to-ASCII generator: the owner likes artwork rendered as dots or characters on black; the dither is the ART, the UI text stays crisp.
register: "Calm precision, like Superhuman" (owner card) — quiet surfaces, one accent, typography does the work, motion only on state changes; plus the owner's first words: [words not kept].

## Brand (owner, 2026-11-07 18:35)
Owner: [words not kept]. The app icon: a deep blue rounded square (a top-to-bottom blue gradient, lighter at the top) holding a tilted, slightly open envelope rendered as pale frosted glass with a light rim. Files: docs/design/brand/app-icon-reference.png (the owner's image) and docs/design/brand/envelope.svg (the owner's vector mark). Uses: the Mac and iPhone app icon sets (rendered from the reference at every size), the envelope mark alone as the in-app logo (Welcome, About, the notch's idle state), and the icon's blue family as the accent source for Native Glass (the accent stays the single blue already locked; the icon's gradient blues are for the icon and the welcome art only).

## Screen roster
surfaces: mac-main, mac-composer, mac-search, mac-palette, mac-trainer, mac-notch, mac-welcome-accounts, mac-settings-accounts, mac-settings-ai, mac-settings-general, mac-labels-contacts, mac-mcp-notes, iphone-welcome-accounts, iphone-inbox, iphone-thread, iphone-composer, iphone-search, iphone-palette, iphone-ask, iphone-settings, iphone-labels-contacts, iphone-notes, mac-add-account, mac-quickreply, iphone-frame, iphone-swipe-row, iphone-mailboxes, iphone-openmail, iphone-reply, iphone-newmessage, iphone-quickstart, iphone-people, iphone-settings-ai, iphone-notices, iphone-live-activity, iphone-widgets, iphone-share, iphone-intents, iphone-system-settings, duo-closed, duo-opened-sideways, duo-opened-upright, duo-half-folded, duo-beside-app, duo-system-adapter, duo-poses
inherits: mac-composer, mac-quickreply, mac-search, mac-palette, mac-trainer, mac-notch, mac-welcome-accounts, mac-settings-accounts, mac-settings-ai, mac-settings-general, mac-labels-contacts, mac-mcp-notes (the app-level pair: three-pane spine where a pane exists, Native Glass look; named by the P1 plan 2026-11-07). iPhone surfaces: no inheritance; iphone-inbox is core screen 2 and runs its own two picks with the owner on return (plan gap G2)., iphone-welcome-accounts, iphone-thread, iphone-composer, iphone-search, iphone-palette, iphone-ask, iphone-settings, iphone-labels-contacts, iphone-notes, iphone-frame, iphone-swipe-row, iphone-inbox, iphone-mailboxes, iphone-openmail, iphone-reply, iphone-newmessage, iphone-quickstart, iphone-people, iphone-settings-ai, iphone-notices, iphone-live-activity, iphone-widgets, iphone-share, iphone-intents, iphone-system-settings, duo-closed, duo-opened-sideways, duo-opened-upright, duo-half-folded, duo-beside-app, duo-system-adapter, duo-poses
iphone-roster-note: iPhone build of 18 Nov 2026. Every phone and Duo screen inherits the phone's pair (iphone-picked-layout D, iphone-picked-style S1), written in its own docs/surfaces file. Earlier phone files and what carries them now: iphone-thread → iphone-openmail · iphone-composer → iphone-reply and iphone-newmessage · iphone-welcome-accounts → iphone-quickstart · iphone-labels-contacts → iphone-labels and iphone-people · iphone-notes → iphone-openmail (the note sheet) and iphone-people · iphone-palette and iphone-ask: kept as they are until the owner's word (build plan, points 1 and 2).

mac-main = the Mac main window: sidebar, unified inbox list with split tabs, and the reading pane (Thread) in one window; core screen 1, whose boards are the app-level boards. Core screen 2 = iphone-inbox.

## Screen roster change (owner, 2026-11-08 01:52 to 02:05)
mac-ask retires into mac-search. mac-palette stays. mac-search keeps its field and key; on a click or ⌘K it shows a dropdown of suggestions (People, Labels, filter words, recent) as the user types, Enter launches the search behind skeleton rows, the results are the matching messages and nothing else. Inherits the Native Glass lock; the owner answers fix-inside-the-design or full redesign on the card of 02:10.

## Geometry
docs/design/geometry/mac-main.json · docs/design/geometry/mac-notch.json · docs/design/geometry/iphone-inbox.json (the owner's display measured; iPhone 17 Pro per the owner).

## Machine-readable axes
colorScheme: both (follows the system; Native Glass draws both at full size)
density:     regular (44 px two-line rows, sender + subject, no preview)
motion:      restrained (the glass tab indicator morphs 220 ms with the system spring; focus and hover acknowledge; nothing decorative) — owner 2026-11-07 20:50: the canon docs/MOTION.md binds every screen; the value stays restrained (purposeful, weightless)

## Pick provenance
### Rung 1, layout (app level = core screen 1, mac-main)
layout_alternatives: 3
layout_axis: what the window fundamentally is: classic three-pane (reader dominates) · two panes and a rail (list dominates, folders behind a drawer) · one stream (thread expands in place, context rail)
layout_blind: n/a (inception: all three lanes ran from the objective, the data rows and the taste alone; none saw a screen or a sibling board)
boards: http://127.0.0.1:8792/design/boards/layout/ (served from docs/ on this Mac; files docs/design/boards/layout/<three-pane|two-pane-rail|stream>/)
owner_reasoning: picked "Classic three-pane" on the served page; my recommendation (rail, list, reader) and the stream were rejected without comment
picked_board: docs/design/boards/layout/three-pane/index.html (shot: docs/design/boards/layout/three-pane/shot-1280.png)
### Rung 2, style, round 1 (rejected)
style_alternatives: 3 rendered + 1 by Cue (Comet); owner: [words not kept]
round_1_boards: http://127.0.0.1:8792/design/boards/style/ and http://127.0.0.1:8792/design/boards/direction/comet/index.html
### iphone-inbox layout (core screen 2), picked 2026-11-07
layout_alternatives: 7 over three rounds; picked mail-26 (the owner's Apple Mail 26 reference), owner; file docs/surfaces/iphone-inbox.md
### iphone-inbox style (core screen 2), picked 2026-11-07 19:16
style_alternatives: 2 (glass-dark, glass-light); picked glass-light "Paper and Glass", owner; the nine other iPhone screens inherit the app pair with the inbox as their frame (inherits: line)
### Rung 2, style, round 2: ten directions, served 2026-11-07 15:50
boards_round_2: http://127.0.0.1:8792/design/boards/directions/ (root + ten boards HTTP 200; files docs/design/boards/directions/<slug>/index.html, shots/<slug>-1280.png, alternatives.json)
judge: Cue read every board's shot twice (first render, then after corrections); nine of ten took one correction round, terminal accepted as drawn
owner_reasoning (rung 2): picked Native Glass with four changes: editable split tabs (i); a configurable decision model, local Laya or Jev with an API key (ii); a better accounts section at the sidebar foot (iii); a clear per-account mark on every row: a simple icon per account from a preloaded library or an uploaded image, plus the colour (iv). Cue's recommendation (Observatory) was not taken.
style_blind: n/a (inception; ten objective-driven lanes, none saw a sibling)
picked_board: docs/design/boards/directions/native-glass/index.html (shot: shots/native-glass-1280.png); v2 with the four changes: docs/design/boards/directions/native-glass/v2/ (confirming board, owner confirms on return)
style_alternatives: 10 planned (Observatory, Broadsheet, Instrument, Terminal, Atelier, Native Glass, Ledger, Blueprint, Nocturne, Transit), axis: the whole direction (concept, material, type, art, motion), each dark and light at full size; contract docs/design/boards/directions/ROUND.md; boards docs/design/boards/directions/<slug>/
old_round_1_plan: 3 planned, axis: the surface MATERIAL, each drawn from the owner's moodboard: silk (light frosted panels over a blue silk wallpaper, images 3 and 6) · aurora (dark glass panels over an aurora artwork, images 4 and 5) · cards (opaque white cards on a pale grey canvas, images 1, 2 and 7); all three on the three-pane layout, on the shared fixture docs/design/fixtures/mac-main-sample.json, one blue accent, inline key hints

### mac-search style (screen round, 2026-11-08 02:40)
mac-search look (screen round, not the app lock): S1 Quiet rows — owner (card 2026-11-08 08:15, three looks S1 Quiet rows · S2 Rich rows · S3 Media tiles on http://127.0.0.1:8792/design/boards/search/, 0 blind, settled paradigm from the owner's Apple Mail reference; the night default S2 of 02:40 is overridden by this pick).

### Labels, pinned labels and the sidebar (sub-surfaces of mac-main, 2026-11-08 09:45)
Direction D1 "Labels are the tabs" — owner card 09:45 with the D1 tab-row image (3 directions on http://127.0.0.1:8792/design/boards/labels/, D1 blind, D2 and D3 informed; the sidebar top, menu and add-label sheet are shared by all three). Label scope added by the owner in the same answer: shared by all mailboxes or specific to one.

## Account badge: emblem (owner pick, 2026-11-07)

Owner: [words not kept]. The board: docs/design/boards/badges/emblem (work home). Rules that follow from the pick:
- Every account is a lit glass disc in its own colour with a bold two-tone pictogram; the 56 pt drawing has five layers (base, inner shadow, specular, pictogram, rim); the 16 pt mark is the simplified drawing by rule (larger glyph box, no specular, no inner shadow, flatter gradient), never a shrunk copy.
- The library holds at least ICON_LIBRARY_MIN glyphs in named families; each glyph exists in the 56 pt and the 16 pt drawing.
- Subtle on the UI: on a list row the 16 pt mark uses the account colour at EMBLEM_LIST_SATURATION of its saturation and sits at ACCOUNT_MARK_ROW_PX; a row's text has more contrast against the row than the mark does; the owner judges a 16-row list side by side with the tile board's rows.
- The list can hide them: Settings > General "Show account emblems in the message list" (default on); off removes the mark and gives the text its width back (owner).
- The sidebar's accounts section at the bottom is a pull-up / pull-down menu (owner): collapsed it is one bar with the account marks and the sync line; pulled up it lists every account with unread, health and the All-accounts tick; the pull follows docs/MOTION.md rule 11 and ACCOUNTS_MENU_MS.

**Direction 2026-11-08 00:55 (owner, verbatim)** The treatment pick is open on the emblem board (http://127.0.0.1:8792/design/boards/emblems/): the current lit disc at 0.85 as reference against three calmer treatments (a faint fill with the glyph in the hue's dark shade; a thin hue ring with the surface inside; a neutral disc with the glyph alone in the hue). The owner's pick becomes the recipe; EMBLEM_LIST_SATURATION follows it. Until then the rules above stand.
**Direction 2026-11-08 01:35 (owner, verbatim); the status dot: [words not kept].** The disc becomes the design's own glass material, one shade for every account; the glyph carries the colour, muted; the sign-in dot stays full orange. Three glass variants go on the board for the pick.

## Keys: simple by rule (owner, 2026-11-07)

Owner, quoted: [words not kept]. A Whoosh key is one letter (J, E, A) or ⌘ plus one key (⌘K, ⌘N). Never two modifiers, never ⌃ or ⌥ chords. The one exception is a preset that copies another app's keys for people who switch from it (the Mail preset keeps Apple Mail's own ⌃⌘A for archive because that is what their hands know); a Whoosh-native key never takes that shape.

## Locked on build (2026-11-08, bundle main21 at 67efaec): NOT LOCKED

The running window was measured against this lock (docs/lanes/design-build.md "## Round 1", checks/parity/par-design.py, last line `45 checks, 8 failed, 3 not judged`). The state stays `picked-on-localhost`. What blocks the lock:
- 960x600: sidebar 220 (lock 200), list 338 (lock 320), reader 400 (rest 440), window height 632 (min 600). Lane macshell.
- Differences from the v2 drawing still open: top chrome and command field, list header, row hairlines, tab strip clipping, sidebar material not confirmed, reader empty state, reader header actions, summary and attachment card, quick reply send button, reader title wrap at 960. Lanes inboxlist, reader, quickreply, macshell.
- Not judged: type sizes (not exposed), motion durations (no frame verb), perf/interaction.py (frame measure not served).
Green at 1280x820 in both themes: sidebar 220, list 400, foot 76, row 44, key strip 36, contrast (body 16.8/14.9, secondary 5.1/6.5, selection 5.5/6.1), emblem quiet saturation, rule 11 and rule 3 at state level.

### mac-labels-contacts layout (screen round, not the app lock), 2026-11-08 11:07
L-C Inspector beside the mail — owner (card 11:07). Alternatives 3 (axis: where the definition is edited; L-A sheet and L-B dedicated screen blind, L-C informed by D1), boards http://127.0.0.1:8792/design/boards/labels-r1/. Lock amendment accepted with the pick: the reader pane gains an inspector mode (⌘I, Esc back; pane widths unchanged). Rung 2 (look) open.

### Account emblems, 2026-11-08 11:07
Owner's pick on the emblem board (http://127.0.0.1:8792/design/boards/emblems/, three glass treatments): the G3 glass chip with the grey glyph, the 2 pt colour dot removed; the account's colour stays in its sidebar row and the reader meta. Applied by the lead from lane/emblem-board-r3 (EmblemTreatment.swift), values to docs/CONSTANTS.md.

### mac-main sidebar structure (screen round, not the app lock), 2026-11-08 11:14
S-B Apple behaviour on Whoosh grouping — owner (card 11:14). Alternatives 2 (settled paradigm: Apple Mail, the owner's screenshots; no blind lane), boards http://127.0.0.1:8792/design/boards/sidebar-apple/. Lock amendment accepted: the list header's "All accounts ▾ · N unread" row folds into the title band. The look stays the Native Glass lock (no look rung for a structure change inside an already-styled screen).

### mac-add-account layout (screen round, redesign), 2026-11-08 11:50
A-A One calm card — owner (card 11:50). Alternatives 3 (axis: what dominates while the app works; A-C blind), boards http://127.0.0.1:8792/design/boards/addaccount-r1/. Frame fixed by the owner 10:57: a sheet over the main window, inline in Welcome's quick start. Rung 2 (look) open. Roster: mac-add-account added to the surfaces line.

### mac-labels-contacts look (screen round), 2026-11-08 11:37
LC-S1 Quiet inspector — owner (card 11:37). Alternatives 2 (axis: how loud the live proof is; LC-S2 blind to the layout pictures), boards http://127.0.0.1:8792/design/boards/labels-r2/. No lock amendment (LC-S2's two diff hues not taken). Both rungs picked: the labels build may start against this pair.

### mac-add-account look (screen round), 2026-11-08 11:45
AA-S1 Quiet glass — owner (card 11:45). Alternatives 2 (axis: how much the sheet speaks; AA-S2 blind to the layout pictures), boards http://127.0.0.1:8792/design/boards/addaccount-r2/. Lock amendment accepted with the pick: the sheet in the dropdown's glass over a 0.30 scrim. Both rungs picked: the add-account rebuild may start against this pair.



lock-amendment (2026-11-08 15:39, Settings window): pane icons sit in coloured rounded squares (ten system hues, white SF Symbols) inside the Settings window only; everywhere else the single blue accent stands. Accepted with the owner's look pick "S3: System Settings materials (Recommended)". Cost: a second colour family in one window.


rule (2026-11-08 15:46, every surface): NO coloured strip, bar or stroke on a card's or row's edge (left accent bars, coloured borders to mark a state). State is told by a small dot, a word or a control, never by colouring an edge. Owner on the S3 Settings board's "Needs you" card: [words not kept].

### mac-quickreply look (screen round), 2026-11-09 00:35
Lifted until it lands — owner (card 00:35). Alternatives 3 (axis: how the thread's foot tells what is yours and what is in flight; cards-s3 blind, cards-s1 and cards-s2 informed), boards http://127.0.0.1:8792/design/boards/thread-cards-r2/. The first build (quickreply round 4) was rejected 23:31 ("This is not it"). Lock amendment accepted with the pick: in the reader, in-flight things (the reply box, a waiting reply, a draft, a failed send) float as lifted glass over the thread, a second elevation level; a sent reply lies flat. The owner's addition: the Aurora send effect and the card's landing are one animation, rendered on the board and confirmed before the build.

### mac-quickreply landing animation default (2026-11-09 02:05)
Confirmed as the night default by Cue under the owner's rule of 01:25 (Default pick, re-opened tomorrow): the Aurora landing of the cards-s3 board (timings in docs/surfaces/mac-quickreply.md); re-opened with the owner in the morning.

### mac-notch look default (2026-11-09 02:50)
Night default by Cue (owner rule 01:25 Default pick, re-opened tomorrow): a Continuum from http://127.0.0.1:8792/design/boards/notch/ (3 alternatives); the owner re-opens it in the morning.

### mac-notch redesign of five states, layout (2026-11-14)
Owner, 14 Nov 2026: [words not kept].
layout-alternatives: 3 (0 blind: Cue draws the rounds itself, by the owner's rule) · layout-axis: what the notch is (L1 one card that grows · L2 list and message side by side · L3 a search bar whose rows grow)
redesign-picked-layout: L1 one card that grows — owner (14 Nov 2026, about 09:40)
boards: http://127.0.0.1:8792/design/boards/notch-r2-layout/
state: picked-on-localhost for the layout; the style round follows on L1; not locked on a build

### mac-notch redesign of five states, content, alerts, style and search (2026-11-14)
content-alternatives: 3 · content-axis: what the notch shows of a mail (A its words · B its gist · C its page)
redesign-picked-content: A its words by default, with a button on the open mail that shows the full mail — owner (14 Nov 2026)
alerts-alternatives: 3 · alerts-axis: how much of the screen a new mail may take (1A Quiet · 1B By weight · 1C Full)
redesign-picked-alerts: 1B By weight — owner (14 Nov 2026, about 12:12)
style-alternatives: 3 (0 blind: Cue draws the rounds itself, by the owner's rule) · style-axis: what dresses the card (2A type alone on black · 2B the account's colour · 2C a raised reading sheet)
redesign-picked-style: 2A Quiet black (S1) — owner (14 Nov 2026, about 12:12)
search-alternatives: 2 · search-axis: where the keyboard is when the notch opens (3A in the search field · 3B on the newest mail)
redesign-picked-search: 3A in the search field — owner (14 Nov 2026, about 12:12)
boards: http://127.0.0.1:8792/design/boards/notch-r3-style/ · http://127.0.0.1:8794/ (the round on the owner's mail; the owner's mail removed after the pick)
state: picked-on-localhost; the build plan goes to the owner in plan mode; locked-on-build when the first build is measured

### iPhone app layout, round 4 (2026-11-18): the whole app's frame
Owner, 18 Nov 2026: [words not kept].
layout-alternatives: 3, then the owner's mix (0 blind: Cue draws the rounds itself, by the owner's rule) · layout-axis: what sits under the thumb (A Mail frame with Superhuman acts · B One field · C Triage deck)
iphone-picked-layout: D, the mail frame with the one field — owner (18 Nov 2026). The Apple Mail 26 frame picked on 7 Nov stays (title, tabs, list, one floating bar at the foot); the bar is Mailboxes, the field, New mail; the field searches, asks and runs commands in a list and is the reply in an open mail (Done, the field, More).
default inside the pick (Cue, the owner may switch): the tabs under the title; the other place (just above the bar) is drawn on the board.
boards: http://127.0.0.1:8792/design/boards/iphone-layout-r4/ · research: the iPhone flows of Hey, Spark and Outlook in the org's Pageflows data (lead-tools/audit/iphone-design/pageflows)
state: picked-on-localhost for the layout; the look round follows on D; not locked on a build
every screen in D (2026-11-18, owner): 74 screens in 11 groups as boxes, http://127.0.0.1:8792/design/boards/iphone-layout-r5/ ; rules of the frame across screens: one bar at the foot (a button, the field, a button), the field does the screen's main thing (search in a list, reply in a mail, find in Settings and Labels), sheets rise from the foot, no bar on the first start, on a new mail and on the system's own surfaces. The owner's read is open.

### iPhone app look, round 1 (2026-11-18), on layout D
Owner, 18 Nov 2026: [words not kept].
style-alternatives: 3 (0 blind: Cue draws the rounds itself, by the owner's rule) · style-axis: what carries the look (S1 paper: Paper and Glass, the pick of 7 Nov · S2 type: Ink · S3 light: Aurora)
boards: http://127.0.0.1:8792/design/boards/iphone-style-r1/ (21 phone frames: five screens in light and two in dark per look; invented mail)
iphone-picked-style: S1 Paper and Glass — owner (18 Nov 2026). Paper-white mail, hairlines, the system's own type, glass only on what floats (the bar, a sheet), one blue; dark as the second scheme. It is the pick of 7 Nov ("Paper and Glass", "Light first") on layout D.
state: picked-on-localhost for the iPhone app (layout D, look S1); every screen in that look and the live build on the simulator follow; not locked on a build
every screen in S1 (2026-11-18, after the owner's words): all 74 screens of layout D drawn in look S1 at 402 by 874 on invented mail, 11 groups, http://127.0.0.1:8792/design/boards/iphone-screens-s1/ (source: the work home's docs/design/boards/iphone-screens-s1: k.mjs the kit, g0.mjs to g5.mjs the groups, kit.css on top of the look round's looks.css, build.mjs). Each of the 74 was read as a picture by Cue (Quick Look, no browser); two were read at the real size. Not drawn: dark (it follows the look round's rules), motion, the providers' real logos (names stand in). The nine screens outside the app are the system's own surfaces: Apple sets their frame and sizes. The owner's look is open; a drawing, not a build.

### iPhone app, the Mac's branding (2026-11-18)
Owner, 18 Nov 2026: [words not kept].
iphone-branding: the Mac app's own. On the phone no logo and no colour is drawn or typed by hand: the app icon is the Mac's two icon layers (apps/mac/App/AppIcon.icon), the account emblems are the Mac's emblem library drawn by its own rules (Sources/Design/Emblem), the AI providers' logos are the Mac's mark files (Sources/Features/SettingsWindow/Marks), every colour, the glass and the aurora dots are the Mac's tokens (WhooshPalette, WhooshGlass, WhooshSystemHue, SendWaveScheme, FirstStartLook), the sample data is the Mac's (docs/design/fixtures/mac-main-sample.json), and menus, mailboxes and buttons use the Mac's words (Localizable.xcstrings). One accent, neutral icon tiles, switches in the accent, filled buttons in the selection blue: the Mac's rules.
how the drawings get them: lead-tools/audit/iphone-design/mac-brand.py writes brand.json from those files; the drawing kit reads only that file. Layout D and look S1 stand; this is a fix inside them, not a redesign.
finding: apps/ios/App/Assets.xcassets/AppIcon.appiconset/icon_1024.png holds the tile already rounded on a pale ground (corner pixel 236,240,245, opaque); iOS rounds an icon itself, so a pale rim would show on the Home Screen. Fixed the same day: the file is now the Mac's field layer under its glyph layer, full-bleed, 1024 by 1024, no transparency (corner pixel 42,98,191). Not yet seen on a phone.
iphone-quick-start: the Mac's first start, ten steps in the Mac's order with the Mac's words (owner). Phone changes, each with its reason, are a table on the page: step 3 Keys becomes Swipes; step 6 adds "Scan the code from your Mac"; step 9 Import becomes Notifications; "this Mac" becomes the device that holds the thing. 13 screens (1 to 8, 6a, 6b, 8a, 8b, 8c).
iphone-reply: a full screen, not a drawer (owner). The mail answered stays as one folded line that opens. Screens 33 to 36; the cards of 37 to 39 sit in the conversation as before.
page: http://127.0.0.1:8792/design/boards/iphone-screens-s1/ (79 screens: the 74 of the page of boxes, the quick start as 13). The owner's look is open; a drawing, not a build.
iphone-clean rule (owner, 18 Nov 2026, on quick start screens 2 and 3): no text on a pattern, no faded text, nothing showing through a card. On the quick start the stage is clear paper, the sample cards are opaque (the Mac's tint over paper), the aurora dots are a glow that rises behind the coach card, and the veil blurs the inbox under it.
iphone-veil-lift (owner on screen 8b): one movement, drawn as a loop with four stills: the card leaves (200 ms, MOTION_MAX_MS), the stage opens from the tap as a soft growing circle (480 ms, LAND_AURORA_MS), the aurora wave crosses (720 ms, SENDWAVE_MS; 4 rings, band 11 % of the diagonal, tint 0.55, bright edge 0.75, a ring of dots ahead), each line of mail lifts 6 pt as the wave passes (SENDWAVE_LENS_PT), the bar rises last. In the app it is the Mac's own wave shader, which also bends the content; the page tints and lifts. Not yet built or timed on a device.
iphone-notice-icon (owner): a notice carries the account's emblem (the lit disc in the account colour), the app icon small at its corner; Settings, Notifications, "Icon on a notice": Account emblem or App icon. Apple allows a custom picture on a message notice: "The image of the sender becomes the avatar for the notification" (Apple, "Implementing communication notifications"; it needs the Communication Notifications capability). Where the small app icon sits is the lead's reading, not on that page.
iphone-notice-icon, the choice (owner): the icon's place on a notice shows ONE of the two, by the setting. Drawn: screen 66 with the emblem, a still beside it with the app icon, and the choice in Settings, Notifications as two pictures with one ticked.
iphone-swipe, clear (owner on step 3): on a swiped line the act's word is white on the solid selection blue and the line is shifted off it; on the quick start each swipe is named under its sign ("Done · swipe right", "Remind · swipe left"). The same on the inbox's swiped line (screen 10).
iphone-privacy-drawing (owner on step 5): two real devices with named contents (This iPhone: Your mail, Search index; Your Mac: Sorting model), a dotted link with a lock, and the two optional parts as switched-off labels (Jev key off, Push relay off). The Mac's drawing shows one device with unnamed rings; the phone's names each thing.

### iPhone Duo: the closed screen, the opened screen, the side controls (iphone-duo, 2026-11-18)

State: ACCEPTED by the owner on 18 Nov 2026, his words (page `docs/design/boards/iphone-duo-s1/`, work home). Layout D, look S1 and the Mac's branding stay as picked.
Owner's words, 18 Nov 2026: [words not kept].

Rules (accepted with the page):
1. Closed screen: every button stands in the side column, under the camera (Apple, Human Interface Guidelines, "Designing for iPhone Duo"). Order from the top: the way out (Mailboxes, Back, Cancel), the act of the screen (Done, Send, Undo), the screen's tools, a space, the keys of the phone's bottom bar, the key beside the field (Compose, More).
2. The field stays across the foot of the closed screen: search in the list, reply in a mail. A text field cannot stand upright.
3. A key keeps its place from screen to screen. Only its sign and its word change, inside MOTION_MAX_MS.
4. After Send, the Send key is Undo for UNDO_SEND_DEFAULT_S, with a ring that empties. Then it is Done.
5. Opened, held sideways: the list on the left with the phone's own bar at its foot, the mail on the right, the mail's keys in the side column at the same height as on the closed screen. The selected line is solid, as on the Mac.
6. Opened, held upright: the mail above the fold, the list below it, bars across the top and the foot (Apple's exception).
7. Partly folded: nothing sits in the fold's band.
8. The app lays out from the space it gets, never from a known size (Apple, developer.apple.com/iphone-duo/prepare).

24 Nov 2026, the owner, on his real iPhone Duo, with Apple Mail's pictures beside Whoosh's: [words not kept]. M6 (the writing desk) and M7 (the desk deck) are RETIRED on those words. The Duo has no screen of its own at the half fold: a partly open Duo draws the opened layout of its space, the screen that filled the closed Duo keeps its half in the same places, and point 7 stands (nothing sits in the fold's band). The blur at the start of the opening is the system's (the lead's film of the outer screen, 24 Nov); whether Whoosh adds a blur of its own on the inner screen's arriving half is decided on the lead's pictures of the Duo at rest at each hinge angle. Ruling D1 and its sources: `lead-tools/research/duo-fold-continuity.md`. The page's drawings of M6 and M7 stay as history.


24 Nov 2026 (16:2x), the owner, on his real iPhone Duo: [words not kept]. THE OPENED DUO SHOWS TWO LEVELS. The right half is the screen the closed Duo shows; the hinge never changes it. The left half is the level above that screen. One level deeper: the right half's screen moves to the left half and the new screen arrives in the right half; Back does the reverse. Upright, the same two levels stand above and below the fold (the closed screen's level above). This replaces the fixed halves of 18 Nov (the list always left, the mail always right); drawings O1, O2 and O3 already follow it.

| The closed Duo shows (the right half when opened) | The left half when opened |
|---|---|
| Mailboxes (the accounts and their mailboxes) | no level above: as built today, until the owner's word (open point) |
| A message list (All inboxes, a mailbox, a label, a smart folder) | Mailboxes |
| An open mail | its message list (drawing O1) |
| The reply | the mail it answers, the whole thread (the owner, 21 Nov 2026 02:27; this replaces the compact head of drawing O2) |
| A new message | the screen it was started from |
| The search results | the list the search started from |
| A found mail | the search results (drawing O3) |
| Settings | Mailboxes |
| A page of Settings, of a label or of a person | the page that opened it |

THE WAY UP ONE LEVEL ON THE OPENED DUO IS A DRAWN KEY, NEVER A GESTURE ALONE (the lead's design, 24 Nov 2026, from the owner's and his rule that every control is clicked once by a driven check). The control is already in drawing O1: the Mailboxes key at the left of the left list's foot. With a mail in the right half and its list in the left half, that key closes the mail: the list takes the right half and Mailboxes stands in the left half, where the key was pressed. A tap on a mail in the right list goes down again: the mail arrives right, the list moves left. The system's back swipe does the same as the key. The reply leaves by Cancel in the column, the search results by Cancel. The mail's own Back link is not drawn on the opened Duo. A driven case presses the drawn key, never a write that stands for a swipe.

Facts: Apple publishes pixels only (closed 1398 by 2034, opened 1878 by 2670; support.apple.com/en-us/148588). The points drawn (466 by 678, 951 by 669), the column's width (84), the fold's band (40) and the keyboard's height (273) are outside measures or the lead's: none is Apple's, none was run (this Mac has Xcode 26.6, no Duo). Sources and quotes: `lead-tools/audit/iphone-design/notes.md`, section "iPhone Duo".
Ten mechanics are proposed on the page (M1 to M10), each marked as resting on a written Apple rule or as our own idea to try on a phone. They are accepted as designs with the page. Each enters the iPhone build plan when that plan is written; the five that are our own (M2, M6, M7, M8, M10) are tried on a phone first.

labels-edit-on-mac: drop
