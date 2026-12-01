# Risks of the iPhone build (18 Nov 2026)

What can go wrong for the owner on the phone and the iPhone Duo, ranked. Written by the test designer from docs/lanes/dossier-iphone-plan.md, docs/SPEC.md, docs/CONSTRAINTS.md, docs/IPHONE-JOURNEYS.md and docs/lane-dag.json at commit cd434c3ab. Each risk names the test rows of docs/TEST-PLAN.md, section "iPhone build of 18 Nov 2026", that go red on it.

Severity: P0 = mail or a draft lost, wrong or sent wrongly, or an owner hard rule broken (a window on his screen, a real account on a simulator) · P1 = a screen, act or Duo pose the owner cannot reach or use, a speed or memory budget broken, a check that cannot fail · P2 = slower or harder than designed, cosmetic, a door outside the app · P3 = open owner questions.

| id | risk (what the owner would see) | sev | where it comes from | test rows that fail on it |
|---|---|---|---|---|
| RI-01 | A reply or new mail he undid still leaves, or Undo does not bring the draft back | P0 | IPHONE-JOURNEYS.md P1.8, P3.8; dossier-iphone-plan.md:52; SPEC A165 | IP-reply-2, IP-newmessage-2, IP-liveactivity-1, IP-duo-column-3, IP-seams-P1, IP-seams-P3 |
| RI-02 | The same mail sent twice, or a draft card beside the open reply | P0 | SPEC A165, A169 | IP-reply-3 |
| RI-03 | A "Not sent" mail loses its words (Send now, Continue draft, Discard draft do the wrong thing) | P0 | SPEC A144; lane-dag reply acceptance | IP-reply-4, IP-seams-P3 |
| RI-04 | A swipe or Done acts on another mail than the one under the finger, or its undo restores the wrong one | P0 | IPHONE-JOURNEYS.md P1.2-P1.5; lane-dag swipes acceptance | IP-swipes-1, IP-swipes-2, IP-inbox-2, IP-seams-P1 |
| RI-05 | Mac and phone disagree after an act: a mail done on the phone is still in the Mac inbox, a reply from the phone is not in the Mac thread | P0 | IPHONE-JOURNEYS.md P6.8; checks/seams/device-parity.py:2 | IP-seams-parity-shared, IP-seams-P6 |
| RI-06 | A reply from a notice goes out from the wrong account, or without an outbox entry he can undo | P0 | lane-dag notices acceptance; IPHONE-JOURNEYS.md P6.3 | IP-notices-2, IP-seams-P6 |
| RI-07 | On the Duo, opening or closing the phone loses the open draft or the reading place | P0 | dossier-iphone-plan.md:106-107 (A4, M1); IPHONE-JOURNEYS.md P10.8 | IP-duo-panes-3, IP-duo-upright-2, IP-seams-P10 |
| RI-08 | On the closed Duo, a second quick tap on the key that was Send undoes the send by accident | P0 | dossier-iphone-plan.md:108 (M2); IPHONE-JOURNEYS.md section 3 | IP-duo-column-3 |
| RI-09 | Send later or tracking set to another time or mail than the one picked | P0 | IPHONE-JOURNEYS.md P3.9; lane-dag newmessage acceptance | IP-newmessage-3 |
| RI-10 | Merge joins addresses that are not the same person | P0 | lane-dag people acceptance; IPHONE-JOURNEYS.md P2 | IP-people-1 |
| RI-11 | A label's AI step that failed is kept as a "no": mail silently left out of a label | P0 | SPEC A158 | IP-labels-3 |
| RI-12 | A real mail account is signed in on a simulator, or anything leaves this Mac during a check | P0 | CONSTRAINTS.md:32, :9 | IP-rig-2, IP-seams-noreal |
| RI-13 | A check shows a window on the owner's screen (Apple's Simulator window, a preview) | P0 | CONSTRAINTS.md:18, :34 | IP-rig-1, IP-duo-b-rig-1 |
| RI-14 | A screen of the accepted design cannot be reached from the screen before it by a tap | P1 | lane-dag phoneframe and every surface acceptance; screen_map (104 rows) in docs/lanes/iphone-plan.json | IP-phoneframe-1, IP-rig-3, every surface row, IP-seams-P1 to IP-seams-P10 |
| RI-15 | A button or control on a screen does nothing when tapped | P1 | CONSTRAINTS.md:16 | IP-inbox-1, IP-openmail-1, IP-reply-1, IP-newmessage-1, IP-settings-1, IP-settingsai-1, IP-labels-1, IP-people-1, IP-mailboxes-1, IP-search-1, IP-quickstart-1 |
| RI-16 | An act takes more than 50 ms to show its result on the phone | P1 | CONSTRAINTS.md:22; SPEC A196 | IP-seams-speed-1 to IP-seams-speed-8, IP-swipes-3, IP-duo-panes-2 |
| RI-17 | Launch is slow, or the phone app holds more memory than its budget with 30 accounts | P1 | CONSTRAINTS.md:17; docs/CONSTANTS.md:9, :16 | IP-seams-launch, IP-seams-memory |
| RI-18 | Two languages on one screen, or a sentence falling back to English | P1 | lane-dag settings acceptance ("no mixed language"); lane-dag iphone-seams acceptance; SPEC A134 | IP-settings-2, IP-seams-lang |
| RI-19 | A colour, emblem, provider mark or icon on the phone differs from the Mac's | P1 | SPEC A184; CONSTRAINTS.md:20 | IP-seams-brand, IP-seams-same, IP-mailboxes-1, IP-seams-account-mark |
| RI-20 | Closed Duo: a key is not in the side column, or moves when the screen changes | P1 | SPEC A193; lane-dag duo-column acceptance | IP-duo-column-1, IP-duo-column-2, IP-duo-splitapp-1 |
| RI-21 | Opened Duo: no list beside the mail, or the right pane does not follow the tapped row | P1 | SPEC A192; lane-dag duo-panes acceptance | IP-duo-panes-1, IP-duo-panes-2 |
| RI-22 | Half-open Duo: a button or a text line sits in the fold | P1 | CONSTRAINTS.md:27-28; dossier-iphone-plan.md:102 | IP-duo-fold-1, IP-duo-b-poses-30, -90, -150 |
| RI-23 | A phone screen never checked on the Duo simulator closed, half open and open | P1 | CONSTRAINTS.md:27-31; SPEC A196 | IP-duo-b-poses-closed, -30, -90, -150, -open, IP-duo-b-skill-1 |
| RI-24 | The layout is cut for one known screen size and breaks on the real Duo | P1 | CONSTRAINTS.md:33; dossier-iphone-plan.md:25, :88 | IP-phoneframe-2, IP-duo-b-skill-1 |
| RI-25 | A check runs on another simulator than the one named, or the removed iOS 26.5 runtime makes every check "not judged" while it reads as done | P1 | SPEC A197; dossier-iphone-plan.md:127; scripts/iphone-rig.sh:280, :390 | IP-rig-4, IP-duo-b-rig-1 |
| RI-26 | Search misses a mail: a word inside a longer word or an address is not found, a typed "from" becomes a pill, the domain filter keeps the wrong mail | P1 | SPEC A142, A149, A150, A153 | IP-search-2, IP-search-3, IP-seams-P2 |
| RI-27 | Open mail: a wide mail is cut at the right, a designed mail loses its paper, quoted text is not folded | P1 | SPEC A129, A146 | IP-openmail-2 |
| RI-28 | The quick start is not the Mac's ten steps with the Mac's words | P1 | SPEC A182; IPHONE-JOURNEYS.md P4 | IP-quickstart-1, IP-seams-P4 |
| RI-29 | Camera, microphone or photos asked before the tap that needs it | P1 | dossier-iphone-plan.md:155 (PRD:30, :38) | IP-quickstart-2, IP-newmessage-4, IP-reply-5 |
| RI-30 | A VIP mail gives no notice, a promotion does, the notice shows the wrong emblem, the badge count is wrong | P1 | SPEC A188, A191; lane-dag notices acceptance | IP-notices-1, IP-notices-3 |
| RI-31 | AI settings show a false state: "not downloaded" while a download runs, a model that cannot be changed, no mark when a model is missing | P1 | SPEC A117, A127, A134, A135 | IP-settingsai-2, IP-settingsai-3 |
| RI-32 | An act exists only as a gesture: no word in More, in the long-press menu or as a named accessibility action | P1 | IPHONE-JOURNEYS.md section 1 rule 2 | IP-swipes-4, IP-inbox-3 |
| RI-33 | The same sample mail shows a different subject, emblem, count or label on two screens | P1 | lane-dag iphone-seams acceptance | IP-seams-same |
| RI-34 | "3 of 30 shown" filters the wrong accounts: mail hidden from him | P1 | lane-dag mailboxes acceptance | IP-mailboxes-2 |
| RI-35 | With no network the phone shows no mail, or an act waits on the network | P1 | CONSTRAINTS.md:22; lane-dag inbox acceptance (screen 14) | IP-inbox-4 |
| RI-36 | A phone check reads green without ever having been red on its broken copy | P1 | docs/TESTING.md:6; CONSTRAINTS.md:12 | IP-root-1 and the red-first column of every row |
| RI-37 | The round loses a check: a check file exists that no default runner loads | P1 | REF/test-contract.md section 5; dossier-iphone-plan.md:19 | IP-root-2 |
| RI-38 | Undo capsule: its outline does not empty over the undo window | P2 | SPEC A112b | IP-phoneframe-3 |
| RI-39 | Two touches fight: a row swipe takes the back gesture, a sideways swipe changes tab | P2 | IPHONE-JOURNEYS.md section 3 | IP-swipes-5 |
| RI-40 | The Live Activity countdown is wrong, or Undo leaves it running | P1 | lane-dag liveactivity acceptance | IP-liveactivity-1 |
| RI-41 | A widget, intent, share sheet or the iPhone Settings page does not open the right screen | P2 | lane-dag widgets, intents, share, systemsettings acceptance | IP-widgets-1, IP-intents-1, IP-share-1, IP-systemsettings-1 |
| RI-42 | A Focus filter lets through notices of an account he did not allow | P2 | IPHONE-JOURNEYS.md P6.7; lane-dag intents acceptance | IP-intents-2 |
| RI-43 | Labels: a rule row cannot be removed, field and condition are one menu, Preview differs from what Save does | P1 | SPEC A159, A161; IPHONE-JOURNEYS.md P5.5 | IP-labels-2 |
| RI-44 | A Duo motion over its time (sign change, send wave) | P2 | lane-dag duo-column, duo-panes acceptance; docs/CONSTANTS.md MOTION_MAX_MS, SENDWAVE_MS | IP-duo-column-2, IP-duo-panes-4 |
| RI-45 | Whoosh beside another app shows its keys on the wrong side | P2 | lane-dag duo-splitapp acceptance | IP-duo-splitapp-1 |
| RI-46 | A drop of a file across the Duo fold does not attach it | P2 | dossier-iphone-plan.md:111 (M5) | IP-duo-panes-5 |
| RI-47 | An old check pinned to a replaced screen stays green, or blocks the round, or is dropped without a word | P2 | REF/test-contract.md section 6; brief bar 4 | prune list below the section |
| RI-48 | Open questions decide whether a screen exists: the Ask stub, the palette sheet, the "edit on the Mac" line, the notice capability on an unsigned build | P3 | dossier-iphone-plan.md:124-126 (Q1-Q3), :144 | IP-palettephone-keep, IP-labels-4, IP-notices-1 (NOT JUDGED case) |

Uncovered here: success criteria that need a real iPhone, a signed build, the relay or real accounts (dossier-iphone-plan.md:158, gap G7) and the owner's review on his own mail (Q7). Each is listed in the section's "Uncovered risks" table with how it is watched instead.
