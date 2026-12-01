# The iPhone journeys, written around the phone's own mechanisms (draft 1, 18 Nov 2026)

Owner, 18 Nov 2026: [words not kept]. This document carries every mechanism of the Mac app to a mechanism of the phone, then walks each journey
with the touch that does each step. It is a DRAFT, not signed. Written by the lead alone. The screen numbers are those of the page of all screens
(http://127.0.0.1:8792/design/boards/iphone-layout-r5/). The Mac journeys it starts from are J1 to J10 of docs/JOURNEYS.md.

## 1. Four rules for every touch

1. **One touch per act.** The Mac has one key per act. The phone has one swipe or one tap per act. No act needs two screens.
2. **No act lives only in a gesture.** Every act done by a swipe, a long press or a shake is also a word you can tap: in More, in the long-press
   menu, or on the bar. A gesture is the fast way, never the only way. People who use VoiceOver get each act as a named action on the row.
3. **The touch answers at once.** The thing moves with the finger on the same frame. A small tap in the hand (a haptic) says the act is taken. Undo
   is always offered, for the length of the undo window.
4. **The keyboard belongs to the field that shows the cursor.** The search key runs the search, Send sends the reply. A scroll puts the keyboard
   away. This is the Mac's rule "a key means what the place holding the cursor says", on a phone.

## 2. From the Mac's mechanisms to the phone's

| On the Mac | What it does in Whoosh | On the iPhone | Also by (rule 2) |
|---|---|---|---|
| One key per act (E, H, L, P, U and the others) | done, snooze, label, pin, unread, spam | a swipe on the row: short and long, to the right and to the left, four acts you set; in an open mail, Done on the bar | More · the long-press menu |
| Arrows, J and K | move in the list | scroll with the thumb; a tap opens | none needed |
| Enter | open the mail and reply | a tap on the row opens it; a tap on the field starts the reply | Reply in More |
| Esc | go back one step | a swipe from the left edge; the back mark; pull a sheet down; Cancel on the field | the back mark |
| ⌘K and / | put the cursor in the search field | a tap on the field at the foot | the widget · the Action Button · "Search my mail" by voice |
| Tab on a suggestion | make a pill (an exact filter) | a tap on the suggestion; the delete key on an empty field removes the last pill | the filter control |
| Tab, ⌘1 to ⌘9 | next tab, tab number N | a tap on a tab; a swipe on the tab strip | "Go to …" in the field |
| The pointer over a row | shows the row's act icons and their keys | nothing hovers on a phone: the swipe shows the act's word under the finger, the long press lists every act | a coach line the first three times |
| Right click | the menu of a row, a mailbox, a label | a long press: the row lifts, a peek of the mail, the menu under it | More |
| Hold ⌘ | shows every key on the screen | no keys on a phone; Settings › Swipes shows the map; with a hardware keyboard, hold ⌘ shows the Mac's keys | Settings › Swipes |
| ⇧H | open a message's header | a tap on the sender line | none needed |
| Space, double click on a file | preview; open in its app | a tap on the file previews it; Share › Open in… | the files page |
| Drag a file out, drag a mail out | save it elsewhere | Share: Save to Files, send to another app | Print in More |
| Drop or paste a file in | attach it | the Add sheet: photo library, camera, scan, Files; paste in the text | "Share to Whoosh" from any app |
| Drag to re-arrange (labels, accounts, tabs, rules) | set the order | Edit, then drag by the handle | Move up, Move down in the long-press menu |
| Drag a pane's edge, hide the sidebar | change the window | none: one pane at a time. On the opened iPhone Duo: the key Hide list, first in the side column | none |
| ⌘ click, ⇧ click, ⌘A | select several | Select, then tap the ticks; a drag down the ticks selects a run; Select all | none needed |
| Z, ⌘Z | undo the last act, undo typing | the undo capsule above the bar; a shake; in text, the system's undo | Undo in More while the window runs |
| ⌘Enter | send | the Send mark on the row above the keyboard | none needed |
| A long press on Send has no Mac twin (the Mac uses a menu) | send later, track this mail | a long press on Send | the same choices in More of a new mail |
| Hold the dictation key | dictate | a tap on the microphone in the field; speak; tap Done | the system's own dictation key |
| Select text, then rewrite | AI rewrite of a passage | select the text: the edit menu gains "Rewrite" (shorter, warmer, your instruction) | "Change it" under an AI draft |
| The notch (pointer, click, its key) | a new mail by its weight, read, reply, search | the Lock Screen notice: a long press opens its acts and a reply field; the Dynamic Island for a send; the widget's field | the app itself |
| The Dock badge, the menu bar | counts, quick commands | the icon's badge; a long press on the icon: New mail, Search | none needed |
| Scroll and zoom | read | scroll; pinch on a mail; a double tap fits a column to the width; a tap on the top of the screen goes to the top | none needed |
| Tooltips with the key | name a control | a long press on a bar button shows its name; each control has a spoken name | none needed |
| Window size, full screen | more room | the text follows the size set in the iPhone's Settings; upright only in this version. The iPhone Duo is the exception: closed, opened sideways and opened upright each have their layout (P10) | none |

## 3. Where two touches could fight, and who wins

| The two touches | The rule |
|---|---|
| A swipe on a row, and the swipe from the left edge that goes back | Back starts at the very edge of the screen. A swipe that starts on the row acts on the row. In the inbox there is no "back", so the edge is free. |
| A swipe on a row, and a swipe to the next tab | The list never changes tab on a sideways swipe: rows own it. Tabs change on the tab strip. |
| Pull down to refresh, and pull a sheet down | A sheet takes the pull while it is open. The list takes it otherwise. |
| A long press on a row, and a drag to re-arrange | Rows of mail are never re-arranged. Lists you can order (labels, accounts, rules) show handles after Edit. |
| Scroll inside a mail, and go to the next mail | The next and previous marks on the top row. At the very end of a mail, one more pull up shows "next mail" and a second one goes. |
| Pinch on a mail, and scroll | Two fingers zoom, one finger scrolls. After a zoom, one finger moves in both directions. |
| A tap on the field, and a tap on the bar's buttons | Three separate targets, each 60 points high and at least 56 wide. |
| A shake to undo, and a phone that moves in a pocket | A shake only offers Undo while an undo window runs, and asks nothing otherwise. |
| On the iPhone Duo: a tap on Undo, and a second quick tap on the key that was Send | The key takes no tap for the first 300 ms after Send. The number is the lead's, to set on a phone. |
| On the iPhone Duo: a tap on one arrow, and a slide along the pair of arrows | A tap moves one mail. A slide starts when the thumb moves along the pair, and opens the mail under the thumb when it lifts. |

## 4. The journeys

Columns: the step · the screen (its number on the all-screens page) · the touch · what you see and feel · the same act without the gesture ·
what is read and written (the names of docs/DATA-MAP.md).

### P1. Clear the morning's mail (the Mac's J1)
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 Open | 9 Inbox | tap the icon, or a notice | the list, from the mail stored on the phone, before any network answer | none | reads message, message-category, split-tab |
| 2 Done | 10, then 15 | swipe the row to the right, short | the row follows the finger, the word "Done" under it; past the word, one tick in the hand; the row leaves, the list closes, the undo capsule shows | long press › Done · More | writes message (archived), pending-action, undo-entry |
| 3 Snooze | 10, 30 | swipe the row to the left, short; tap "Tomorrow" | the sheet of times rises from the foot | long press › Snooze | writes snooze |
| 4 Pin | 10 | swipe to the right, long | a second word replaces the first as the finger goes on; a second tick | long press › Pin | writes pin |
| 5 Label | 10, 29 | swipe to the left, long; type three letters; tap the label | the label sheet with its field on the keyboard | long press › Label | writes label-assignment |
| 6 Read | 23 Open mail | tap the row | the mail's words at once; earlier mails folded | none | reads message, thread; writes message (read) |
| 7 Reply | 33, 37 | tap the field; the reply opens as a full screen; type; tap Send | the mail you answer stays as one folded line that opens; on Send, your reply sits in the conversation with its timer; the send wave crosses the screen | Reply in More | writes draft, outbox-entry |
| 8 Back, undo | 9, 15 | swipe from the left edge; tap Undo on the capsule, or shake | the list again; the sent reply comes back as a draft | the back mark | writes outbox-entry (cancelled) |
| 9 A rare act | 19 | tap the field; type "move"; tap "Move to another account" | commands show among the results | More | writes message |
| 10 Several at once | 12 | tap Select; drag down the ticks; tap Done on the bar | the bar becomes the acts for all the ticked mails | none | writes message |
| 11 Another tab | 9 | tap a tab, or swipe the tab strip | the list of that tab | "Go to …" in the field | reads split-tab |
| 12 Learn the swipes | 3, 64 | the first three swipes show one coach line; Settings › Swipes any time | the sample row you can try | none | reads and writes shortcut-preset |

### P2. Find a mail (the Mac's J2)
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 Start | 18 | tap the field | recent searches and saved ones, before any letter | the widget · "Search my mail" | reads search-history, smart-folder |
| 2 Type | 19 | type | the list changes on every letter; the letters are marked in each match | dictate the words | reads text-index, vector-index |
| 3 Narrow | 19 | tap a suggestion ("From Linea") | a pill in the field: an exact filter | the filter control | none |
| 4 Launch | 20 | the search key | the keyboard leaves; matches, related, "All other mail" | none | writes search-history |
| 5 Open a result | 23 | tap it | the mail, opened at the passage that matched | none | reads message |
| 6 The file | 26, 27 | tap the file strip; tap a file | the preview, with progress while the file is fetched | the files page | reads and writes attachment-file |
| 7 Take the file out | 27 | Share › Save to Files | the system's sheet | none | none |
| 8 Back to the results | 20 | swipe from the left edge | the results at the same place | the back mark | none |
| 9 Keep the search | 22, 16 | tap Save; name it | a smart folder in Mailboxes | none | writes smart-folder |
| 10 A picture | 19 | type what a photo shows | the mail that holds the photo, with the photo shown as the proof | none | reads vector-index |
| 11 Change a label | 16, 45 | Mailboxes; long press the label › Edit | the label's page with its three steps | Settings › Labels | writes label, rule |
| 12 Order the labels | 44 | Edit; drag by the handle | the row lifts and the others make room; one tick when it lands | Move up, Move down | writes label |

### P3. Write and send (the Mac's J3)
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 New mail | 40 | tap New mail on the bar | the header at the top, the cursor in To | long press on the icon › New mail | writes draft |
| 2 To | 41 | type two letters; tap the person | people from the mail received and sent | paste an address | reads contact |
| 3 Speak | 36 | tap the microphone; speak; tap Done | your words appear as you speak | the system's dictation key | reads speech-engine |
| 4 Ask the AI | 35 | tap "Write a draft"; type or speak one instruction | the draft on the reply screen; one line says how many passages it used | none | reads vector-index, voice-profile; writes draft |
| 5 Change a passage | 35 | select the text; tap Rewrite › Shorter | the passage changes in place | "Change it" under the draft | writes draft |
| 6 Add a file | 42 | tap the file mark; tap "Take a photo" | the camera; the photo becomes a tile | paste · Share to Whoosh | writes draft |
| 7 Send | 37, 69 | tap Send | the send wave; the undo capsule; outside the app the Dynamic Island shows the timer | none | writes outbox-entry |
| 8 Undo | 38 | tap Undo, or shake | the mail is a draft again | Undo in the Dynamic Island | writes outbox-entry, draft |
| 9 Send later | 43 | long press Send; tap a time | the sheet of times | More | writes outbox-entry |
| 10 Not sent | 39 | tap "Send now" on the card | one sentence says why; a notice tells you when the app is closed | Continue draft, Discard draft on the card | writes outbox-entry |

### P4. Start, and bring the accounts (the Mac's J4 and J9)
The quick start is the Mac's first start on a phone: the same ten steps, in the same order, with the same words, over the real inbox under a veil
(owner, 18 Nov 2026). A phone has no keys: Continue, Skip and Back are buttons at the foot of the card.
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 Welcome | 1 | tap Continue | the app icon crowns the card; "Step 1 of 10" | Skip jumps to step 6 | none |
| 2 Search | 2 | tap the stage's field; type a word | sample mail found by its meaning | Continue without trying | none |
| 3 Swipes (the Mac's Keys) | 3 | swipe a sample card right, then left | "Marked done", then a reminder; the cards come back | Continue without trying | none |
| 4 Labels | 4 | tap Continue | each sample line carries its label and who decided it | Back | none |
| 5 Privacy | 5 | tap Continue | what lives on this iPhone and what on your Mac; the two optional parts are off | Back | none |
| 6 Your account | 6 | type the address and the password; tap Continue | the servers are found alone; the flow goes on when the account exists | Skip opens an empty inbox with "Add account" (8c) | writes account, account-credential |
| 6 From the Mac | 6a | tap "Scan the code from your Mac"; point the camera at the Mac | every account arrives; no password asked | "No Mac yet" | writes account, account-credential (through iCloud Keychain) |
| 6 A refusal | 6b | paste the app ID; tap Sign in | one plain sentence; the server's own words under Details | "How to get your app ID" | none |
| 7 AI | 7 | tap an action on a line, or Continue | three lines; what is missing keeps its mark | Settings later | writes ai-provider, decision_model, setting |
| 8 Replies | 8 | tap a choice on each line; tap Continue | an example draft on the stage | Skip keeps the defaults | writes setting |
| 9 Notifications | 8a | tap "Allow notifications" | the system's own question, once (the Mac's step 9 is the import; a phone has nothing to import) | Skip | writes notification-setting, push-registration |
| 10 The inbox | 8b | none | the veil lifts, one ring crosses, the newest mail first | none | writes message, sync-state |
| 9 Repair an account | 54 | tap the amber line in the inbox; tap "Sign in again" | the account's page, its state in words | Settings › Accounts | writes account-credential |
| 10 Order, name, emblem | 53, 54 | Edit, drag by the handle; tap the emblem | the library of emblems, or a photo | none | writes account, account-icon |

### P5. Labels, decisions and questions (the Mac's J5 and the label flow)
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 The engine | 56 | Settings › Decisions; tap a choice | "My Mac decides", "This iPhone decides", Jev, Off, each with its state | the first start's AI card | writes decision_model |
| 2 A new label | 44, 45 | tap New; type its name and its meaning | the three steps, each with its count | "New label …" in the field | writes label |
| 3 An entry rule | 46, 47 | tap "Add a rule"; pick the field, the condition; type the value | the count changes as you type: "these rules pick 48 mails" | none | writes rule |
| 4 The AI's part | 48 | drag the trust level | "accepts 12 of 48 at this level", and the 48 with each ruling | none | reads message-category; writes label |
| 5 See before saving | 45 | tap Preview | what Save would change: who joins, who leaves | none | none |
| 6 Save and re-run | 45 | tap Save; tap Re-run | progress; a line says which device runs it | none | writes label-assignment |
| 7 Why is this mail here | 31 | long press the mail › "Why here?" | the step, the score, the device that decided | More › Why here? | reads message-category |
| 8 Correct it | 31 | tap "Wrong? Move it" | the mail moves; the correction counts on the label's page | drag is not needed | writes label-assignment, message-category |
| 9 Ask a question | 19, 20 | tap the field; type or speak "what did suppliers quote me this spring?" | the same result list; the passage that answers is shown under each mail | none | reads vector-index |
| 10 Label all the answers | 12, 29 | Select › Select all › Label | one label on every result | none | writes label-assignment |

### P6. A mail arrives while the phone is in a pocket (the Mac's J6 and J7)
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 It arrives | 66, 67 | none | by its weight: a banner that breaks through, a quiet banner, the badge only, or nothing | none | reads notification-setting, message-category |
| 2 Act from the notice | 66 | long press the notice; tap Done or Snooze | the notice leaves; the app never opened | swipe the notice to open its acts | writes message, snooze |
| 3 Answer from the notice | 68 | long press › Reply; type or speak; Send | a field on the notice; the undo runs in the Dynamic Island | open the mail | writes outbox-entry |
| 4 Open it | 23 | tap the notice | the mail, already stored | none | reads message |
| 5 A sign-in code | 67 | tap Copy on the notice | the code is copied; one tick in the hand | the pill on the mail | reads message (the code) |
| 6 "X opened your mail" | 67 | none | a quiet notice, when tracking is on for that mail | none | reads tracking events |
| 7 Quiet hours | 72 | set a Focus in the iPhone's Settings | only the accounts and kinds you allowed in that Focus notify | Settings › Notifications | reads notification-setting |
| 8 The Mac follows | 9 on the Mac | none | the same mail is done on the Mac | none | the mail server and the encrypted sync |

### P7. A note, a reminder (the Mac's J8)
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 Write a note | 32 | More › Note; type | the note is kept with the mail, never sent | long press › Note | writes note |
| 2 A reminder | 32 | tap "Remind me"; pick a time | a notice at that time opens the mail | Snooze | writes reminder |
| 3 Every note | 51 | Mailboxes › Notes | notes and reminders, each on its mail | "Go to Notes" in the field | reads note, reminder |

### P8. Replies written by the AI (the Mac's J10)
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 What it may read | 61 | Settings › Replies › Sources; tick folders; switch calendars on | per account, "on this iPhone" or "from my Mac" | the first start | writes setting |
| 2 Your voice | 59 | tap Voice › "Read my sent mail" | progress, then the tone text, yours to edit | none | reads message (sent); writes voice-profile |
| 3 The prompt | 60 | tap in the text; type; tap @ on the keyboard's bar for a variable | variables are pills; Save keeps a version | none | writes template |
| 4 Which mail gets a draft | 59 | Auto-draft › Which messages | the three label cards with their counts | none | writes rule |
| 5 A draft waits | 35 | open the mail; tap the field | the draft is on the reply screen, marked "AI draft" | none | reads draft |
| 6 Change it | 35 | tap "Change it"; type or speak "shorter" | the draft changes in place | edit by hand | writes draft |
| 7 On demand | 35 | tap the field; tap "Write a draft" | the same, on any mail | none | writes draft |

### P9. Set up the phone itself
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 Notices by kind | 55 | Settings › Notifications; tap a kind; pick a style | the four styles drawn small | none | writes notification-setting |
| 2 Your swipes | 64 | Settings › Swipes; tap a swipe; pick its act | the sample row to try | none | writes shortcut-preset |
| 3 Who works while you are away | 63 | Settings › Devices; tap a choice | each choice says what it sees of your mail | the first start's AI card | writes setting |
| 4 Search on this phone | 62 | Settings › Search; tap Download | the size, then "1,240 of 3,000 mails ready" | the first start | writes setting; builds vector-index |
| 5 Default mail app | 73 | the iPhone's Settings › Whoosh | the system's own page | Settings › General links there | none |
| 6 A widget | 70 | long press the Home Screen; add Whoosh | the count, or the field | none | reads message-category |
| 7 From another app | 71 | Share › Whoosh | a new mail with the shared thing | none | writes draft |
| 8 By voice | 72 | "Search my mail for …" | the results in Whoosh | Shortcuts | reads text-index |

### P10. The same mail on the iPhone Duo, closed and opened
The Duo's screens are those of the page http://127.0.0.1:8792/design/boards/iphone-duo-s1/ (C = closed, O = opened, A = a moving figure, M = a
mechanic). The owner accepted that design on 18 Nov 2026: [words not kept]. On the closed screen every button stands in a column on the
right; the steps of P1 to P9 stay the same, with the button's place changed. This journey holds the steps that only exist on the Duo.
| Step | Screen | The touch | What you see and feel | Also by | Reads · writes |
|---|---|---|---|---|---|
| 1 Clear mail, closed | C1, C2, A1 | swipe a row; tap a row; tap Done in the column | the mail takes the full height; each key of the column keeps its place and changes its sign | long press › Done · More | writes message (archived), undo-entry |
| 2 Open the phone on a mail | A4, O1 | open the phone | the list arrives on the left with that mail selected; the mail and its keys stay under the right thumb, at the same height | none needed | reads message, thread |
| 3 The next mail | O1 | tap a row on the left, or an arrow in the column | the mail on the right changes at once; the selected line moves | slide the thumb along the pair of arrows (M8) | reads message; writes message (read) |
| 4 Reply beside the mail | O2 | tap the reply box; type | the mail stays whole on the left, your reply is on the right | Reply in More | writes draft |
| 5 Send, then take it back | A3, M10 | tap Send; tap the same key while its ring runs | the send wave crosses the screen; Send becomes Undo with a ring that empties; on Undo the reply comes back as a draft | the undo capsule · a shake | writes outbox-entry; on Undo, outbox-entry (cancelled) |
| 6 Search with a preview | O3 | tap the field; type; tap a result | the results on the left, the mail of the selected result on the right with the found words marked | none needed | reads text-index, vector-index, message; writes search-history |
| 7 A file into the reply | M5 | hold the file in the mail; drop it in the reply | the file follows the finger across the fold; the reply shows it attached | the Add sheet › A file from another mail | reads attachment-file; writes draft |
| 8 Close the phone | A4 | close it | the same mail on the closed screen, at the line you were reading; a reply you started is still open | none needed | none |
| 9 Turn it upright | O4 | turn the opened phone | the mail above the fold, the list below it, the bars across the top and the foot | none needed | none |
| 10 Half folded on a table | M6, M7 | fold the phone half way; put it down | to write: the mail and your reply on the upright half, the keyboard on the other. To clear mail: one mail in large words, four large keys | the flat screen does the same acts | writes draft, message |
| 11 Beside another app | M9 | the iPhone's own two-app view | Whoosh takes one half and looks like the closed screen, its keys on its outer side | Share › Whoosh | writes draft |

Open on P10: how an app learns that the phone is half folded is not on Apple's page (step 10); the sizes of the Duo's screens in points are
outside measures; nothing was run on a Duo. Sources: lead-tools/audit/iphone-design/notes.md, section "iPhone Duo".

## 5. What is not written yet
- Drawn on 18 Nov 2026: the box diagram of these journeys, http://127.0.0.1:8792/design/boards/iphone-journeys-diagram/ (95 boxes, built from this file by lead-tools/iphone-journeys-diagram.py), walked on the sample mail msg-01 from Linea Supply. Not done: the owner's walk and sign-off.
- The real records the phone journeys run on (the owner names them).
- The data rows that are new for the phone (the search model on the phone, "who works while I am away") in docs/DATA-MAP.md.
- The Apple sources of the system mechanisms named here (the notice's acts and reply field, the Dynamic Island, widgets, Focus, the icon's long
  press): from the lead's knowledge of iOS, to source before the sign-off.
