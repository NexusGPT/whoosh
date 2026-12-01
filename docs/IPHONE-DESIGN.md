# The iPhone app, designed from first principles (draft 1, 18 Nov 2026)

Owner, 18 Nov 2026: [words not kept].
Then: "do the design yourself, no subagent". This document is written by the lead alone. It is a DRAFT until the owner reads it: every line marked
"choice" is the owner's to change. No screen is drawn here. The journeys, the layout drawings and the look follow, each with its own sign-off.

State of the phone app today (read in the code and the documents on 18 Nov):
- One phone screen was designed with the owner: the inbox (layout "mail-26", the owner's Apple Mail 26 reference; look
  "Paper and Glass", "Light first"). The nine other screens only say "inherited" (docs/surfaces/iphone-*.md).
- About 7,800 lines of phone screen code exist (Sources/Features/*Phone). They were never run: the Rust core does not link for the iPhone targets
  yet and the iOS simulator platform is not installed.
- docs/IPHONE-PARITY.md carries the Mac decisions A26 to A100 to the phone. It stops on 9 Nov. This document replaces it for the design and covers
  every ask up to A170.

## 1. What the phone is for

The Mac is where the owner sits and works through mail with a keyboard. The phone is in a hand, for a short time, often with one thumb, often on a
poor network, and it is the device that is always there. From that, five jobs, in the order of how often they happen:

1. **Know what matters, without opening the app.** The Lock Screen and the Dynamic Island do on the phone what the notch does on the Mac.
2. **Clear the inbox with the thumb.** One swipe per act, the same acts as the Mac's keys, under 50 ms each, with Undo.
3. **Answer short.** Reply in a few words, by voice, or accept a draft the AI wrote. A long mail can start on the phone and end on the Mac.
4. **Find a mail.** The same one search, with the same result order.
5. **Send something from the phone.** A photo, a file, a share from another app.

Setting things up (labels and their flows, the AI reply prompts, the sources) happens seldom. It is fully possible on the phone, and it never
sits in the thumb's way.

Three rules follow, and they decide every later choice:
- **The phone works alone.** A person with no Mac gets a complete mail app. Nothing needs a Mac to exist. A Mac makes the phone better, it is never
  required.
- **Nothing is lost, and nothing is faked.** Each feature has one of five routes on the phone (section 4). A feature the phone cannot run says
  where it is done and shows its result.
- **The same rules as the Mac.** Under 50 ms per act (owner), everything fetched is stored on the
  phone ("Also it should store locally"), one language, motion with no latency, every control driven by a check.

## 2. What a phone can and cannot do (the limits, each with its source)

| Limit | The fact | Source |
|---|---|---|
| Memory | Our own budget for the phone app is 250 MB (the Mac: 600 MB). | docs/CONSTANTS.md, MEM_MAC_MB / MEM_IPHONE_MB |
| The search-by-meaning model | One 1.49 GB file. The Mac app may reach 2,200 MB with it loaded. | docs/CONSTANTS.md, EMBED_MODEL_BYTES, RSS_MODEL_MAX_MB |
| The labelling models | Laya: 843 MB to download, up to 1,400 MB of growth while it judges. KnowLine 0.8B: 1,729 MB. GLiDE 0.8B: 1,525 MB. | docs/CONSTANTS.md, DECISION_MODEL_*_MB, LAYA_GROWTH_MAX_MB |
| A model of our own on a phone | Apple engineers advise keeping an app's own model under about 2 GB on iOS. | a WWDC26 lab remark, developer.apple.com/videos/play/wwdc2026/8016 (a remark, not a documented limit) |
| Work while the app is closed | A background refresh gets "up to 30 seconds". Heavy work is run by the system when it suits it, for example at night on the charger. | Apple, "Choosing background strategies for your app" |
| Work the owner started | Since iOS 26, a task started by a person's act can continue after the app goes to the background. Apple publishes no time limit. | Apple, BGContinuedProcessingTask; WWDC25 session 227 |
| A new mail while the app is closed | The app is woken by a push. The small program that prepares the notice gets "a limited amount of time". | Apple, "Modifying and presenting notifications" (the figures 30 s and 24 MB are from a forum, not from Apple) |
| The phone's own language model | Recent iPhones carry Apple's model. An app asks it typed questions (yes or no, pick one). Its memory is the system's, not the app's. It needs a phone that supports Apple Intelligence. | Apple, Foundation Models framework; WWDC25 sessions 286 and 301 |
| Default mail app | An app can be the phone's default mail app with one entitlement, granted by Apple on request. | Apple, com.apple.developer.mail-client |
| Waking the app silently | Apple: silent pushes are low priority and not guaranteed; "don't try to send more than two or three per hour". | Apple's text as quoted on Apple's forum, thread 721026; Apple's archived guide says "a few notifications per hour" |
| The graphics chip with the app closed | iOS stops a closed app from using the graphics chip. iOS 26 has a permission for it; developers report it is not available on iPhones. So the phone indexes while the app is open. | Apple's forum, threads 76818 and 807957 (reports, not Apple's documentation) |
| Live notices | A Live Activity stays up to eight hours, then up to four more on the Lock Screen. | Apple's documentation as quoted on Apple's forum, thread 797676 |
| App memory, Apple's side | Apple publishes no figure for an app's memory. "Failure to reduce your app's memory usage may result in your app's termination." The app can ask how much it may still take; "Memory limits can change during the app life cycle and don't necessarily correspond to the amount of physical memory available on the device." | Apple, "Responding to memory warnings"; Apple, os_proc_available_memory |
| Battery and night-time work | A long task "can take minutes to complete". "Processing tasks run only when the device is idle. The system terminates any background processing tasks running when the user starts using the device." The app can ask for the charger: the task "requires a device connected to power". | Apple, BGProcessingTask; Apple, BGProcessingTaskRequest (requiresExternalPower) |
| Downloads while the app is closed | The system can run a download in another process and relaunch the app when it ends. It does this for "HTTP and HTTPS uploads or downloads" only. A transfer the system may delay waits for conditions "such as when the device is plugged in or connected to Wi-Fi". | Apple, "Downloading files in the background"; Apple, URLSessionConfiguration background(withIdentifier:) |
| iCloud storage | "Data in the private database counts toward the user's iCloud storage quota." The data of one record "must not exceed 1 MB"; a larger thing goes in a separate file (an asset). With no iCloud account on the phone, every use fails with an error. | Apple, CKContainer privateCloudDatabase; Apple, CKRecord |

Our reading of the four rows above (18 Nov 2026), not Apple's words: (1) a mail server speaks IMAP, not HTTP, so mail does not arrive by a background download; with the app closed it arrives only when a push wakes the app. (2) Night-time indexing can ask for the charger and an idle phone, and it stops when the owner picks the phone up. (3) The encrypted sync uses the owner's own iCloud storage and keeps each record under 1 MB.

**What the limits mean.** The two big models of the Mac app do not fit a phone's memory budget. Everything else does: the mail store, the word
search, the rules, the sync with the mail server, the screens. So the design question is small and precise: what replaces the two models on the
phone. Section 3 answers it.

## 3. Which device does which work

"Travels" below means: the encrypted sync between the owner's devices that the data plan already holds (docs/DATA-MAP.md, checked by the owner on
7 Nov: "On-device database, synced Mac to iPhone encrypted"). It is designed and not live yet: it needs the owner's iCloud container.

| Work | On the Mac | On the iPhone | With no Mac awake |
|---|---|---|---|
| Fetch and store mail | talks to the mail server itself | talks to the mail server itself; stores every mail it fetched | the same: the phone needs no Mac |
| Fixed rules (labels, tabs, VIPs, notify) | runs them | runs the same rules at arrival; the rules travel | the same |
| AI sorting ("ask the model" in a label or a tab) | the model on the Mac, or the cloud model | **choice, section 3.1** | depends on the choice |
| Word search | local index | local index, built on the phone | the same |
| Search by meaning | the model on the Mac | the text part of the same model, on the phone itself (section 3.2) | the same, for text |
| AI reply drafts | the cloud writing model with the owner's key | the same model, the same key, the same prompts (they travel) | the same |
| Dictation | the Mac's speech model or a cloud key | the phone's own on-device speech, or the same cloud key | the same |
| What is inside attachments (PDF, documents, pictures, audio, video) | reads them all | reads the files it holds: text with the text part of the model, pictures with the picture part (section 3.2); sound and video from a Mac or a server | text and pictures of the files on the phone |
| New-mail notice | the notch | the Lock Screen and the Dynamic Island, through the relay's push | the same |
| Import of mail files from other apps | yes | no: a phone holds no such files. The imported mail reaches the phone through its account | not on the phone |
| Outside AI apps that search the mail | yes ("this Mac only" in the data plan) | no. The phone offers the system's Shortcuts and Siri one act instead: "Search my mail" | not on the phone |

### 3.1 Labelling on the phone (the owner's example)

What is true today in the data plan: a mail's tab and its labels travel from the Mac to the phone. So "all the labelling done on the Mac" already
has its route. What it lacks is the phone's own answer when the Mac sleeps and a mail arrives.

The design: **Settings › Decisions › Engine** has the same three choices as the Mac, worded for the phone, plus one. The label and tab pages are the
same pages (one ordered list of rules and "ask the model" entries); only the engine differs.

| Engine on the phone | What happens to a new mail | Nothing leaves the phone | Works with no Mac |
|---|---|---|---|
| **My Mac decides** (default when a Mac is paired) | The phone applies the fixed rules at once. An "ask the model" entry waits for the Mac's answer, which travels. Until then the mail sits where the rules put it, with a small "not sorted yet" mark. | yes | rules only |
| **This iPhone decides** (offered on phones that carry Apple's model) | The phone asks the system's own model the label's question. No download, no memory of ours. | yes | yes |
| **Jev** (the cloud model, the owner's key) | The phone asks Jev, as the Mac does. The same sentence says what leaves the device, with the same switches. | no | yes |
| **Off** | Rules only. Every "ask the model" entry is skipped. | yes | yes |
| **My server decides** (the owner's idea, 18 Nov, section 3.3) | A machine that never sleeps labels the mail for every device. | no: the mail reaches the server | yes |

- When two devices could both decide, one decides: the Mac when it is awake, else the phone. The row's "Why here?" names the device and the entry.
- A correction made on the phone (move to another tab, remove a label) travels to the Mac and teaches there.
- To prove before "This iPhone decides" is promised: a test of Apple's model on our own label questions against the Mac's answers. Until that
  test passes, the choice is shown as "coming soon".
- A fourth route was weighed and left out: one of our own models on the phone. The smallest is 843 MB to download and grows by up to 1,400 MB.

### 3.2 Search by meaning, on the phone itself (owner, 18 Nov)

The phone runs the same Gemma model as the Mac, for text. It can, because of what the model file holds. Measured on our own file on 18 Nov
(1,488.9 MB, 744 million numbers at 16 bits each):

| Part of the model file | Size today | Needed on the phone |
|---|---|---|
| Text | 542 MB (271 million numbers) | yes |
| Pictures | 335 MB (168 million numbers) | yes, on the owner's ask of 18 Nov: loaded only while a picture is indexed |
| Sound | 610 MB (305 million numbers) | open: possible by the same route, the largest part |

- **A smaller download.** The phone gets the text part only, stored at 4 or 8 bits per number: about 136 MB or 271 MB. This is arithmetic on the
  measured count; the file itself is still to make.
- **Everything stays on the phone.** The phone turns each stored mail into its number list itself (512 one-byte numbers per piece of text, as on
  the Mac), newest mail first, while the app is open and on the charger. The typed question is turned into numbers on the phone too.
- **Memory.** The model is loaded for a search or an indexing pass and released after it, as on the Mac. The phone's memory limit gets a second
  line for "model loaded", as the Mac's has.
- **The same list.** Matches, related, "All other mail". A mail not indexed yet sorts under the ranked ones, and one line says how many are indexed.
- **The same code.** The Mac's embedder is built on Apple's MLX library, and Apple says MLX works on iOS (Apple's 2025 developer session
  "Get started with MLX for Apple silicon", developer.apple.com/videos/play/wwdc2025/315). A report says it fails on the iPhone 11's chip
  (github.com/ml-explore/mlx-swift/issues/526), so old phones get the word search only.
- **Pictures in attachments, on the phone too** (owner, 18 Nov, read as "the phone"). The picture part is
  168 million numbers: about 84 MB at 4 bits, 168 MB at 8 bits. Text and pictures together: about 220 MB or 439 MB. A search loads the text
  part only, because the question is text; the picture part loads only while the phone indexes a picture, then leaves.
- **Files, on the phone too** (owner, 18 Nov). Yes.
  The Mac already reads five kinds of attachment: PDF, documents, pictures (the words in them and what they show), audio and video
  (Sources/Features/AttachmentIndex). Its readers are the system's own (PDF, text recognition, speech, video) and exist on the iPhone; the reader
  of word-processor files has a Mac part to redo for the phone. One cost is not the model: the phone must hold a file to read it. Today a file is
  fetched when it is first opened, so the design adds one rule: on Wi-Fi and on the charger the phone fetches the files of the newest mail and
  reads them, up to a size the owner sets.
- **Sound and video.** The sound part is the largest (about 152 MB at 4 bits). It follows the same route if the picture test passes; until then
  sound and video lists come from a Mac or a server. A question typed on the phone finds them, because all the lists live in the same space.
- **With a Mac or a server,** their number lists travel to the phone and the phone skips that work.

Three things to prove, each with its pass line written before its run:
1. **Quality.** The text part at 4 bits and at 8 bits gives the same first results as the full model on our test searches. This can run on this Mac.
2. **Speed and memory on a real iPhone.** The time per piece of text (the constants list has the line EMBED_MS_IPHONE with no number; the Mac's
   median is 74 ms on a debug build) and the memory with the model loaded. This needs the owner's iPhone and the engine built for it.
3. **Indexing with the app closed.** Reports on Apple's forum say an iPhone does not give the graphics chip to a closed app (section 2). So
   this draft plans the indexing while the app is open, newest mail first, and tests on the real iPhone whether the processor alone is fast enough
   for night-time work.

### 3.3 A machine that never sleeps (owner, 18 Nov)

Four jobs need a judge that is awake when the phone is in a pocket and the Mac's lid is closed:
- **the right notice for a new mail.** "By weight" (a banner for a VIP, silence for a promotion) needs the label BEFORE the notice shows. A closed
  phone app cannot run a model in the short time a notice gives it;
- **labels and tabs** on mail that arrives at night;
- **auto-drafts** ready when the owner opens the phone;
- **search by meaning** over mail the Mac has not seen yet.

Three machines can be that judge. They differ in what they see of the mail and in what they cost.

| The judge | What it is | What it sees of the mail | What it costs |
|---|---|---|---|
| **A Mac that stays awake** | the Mac app with a switch "Keep working for my iPhone while the lid is open and on power"; a Mac mini does it all year | nothing leaves the owner's devices | no new part; the Mac must stay on |
| **The owner's own server** | the Whoosh engine with no screen, on a machine the owner runs (open source, as the relay is; ours can sit on Nexus) | everything: it signs in to the mail accounts and reads the mail, as the Mac does | a machine, its upkeep, the accounts' secrets on a server; the models must run there (to study: the Mac runs them on Apple's own machine-learning layer, a server needs another one) |
| **The cloud model, asked by the relay** | the relay asks Jev with the owner's key when a mail arrives | what Jev is sent today: sender, recipients, subject, the first 2,000 characters | the relay stops being blind: today it holds a device token and a routing number only |

What this draft proposes, for the owner to rule on:
- The app names one place, **Settings › Devices › "Who works while I am away"**, with the three judges above and "Nobody" (rules only at night).
- A Mac that stays awake is the default when a Mac is paired: nothing new leaves the owner's hands.
- The owner's own server is built as the same engine, so every feature that needs a judge works with no Mac at all. It is the largest piece of
  new work in this design and it changes the privacy sentence of the app, so it is a decision of its own (section 6, choice 1).

## 4. Every feature and its route on the phone

The five routes: **Same** (the same thing, drawn for the phone) · **Adapted** (the same job by another gesture or place) · **Mac does it** (the Mac
does the work, the phone shows the result) · **Choice** (the owner picks in Settings) · **Not on the phone** (with the reason).

"Code today" says what the phone folders already hold (never run). The numbers are the lines of docs/SPEC.md.

### Accounts and first start
| Feature (SPEC) | Route | On the phone | Code today |
|---|---|---|---|
| Add an account by address and password, servers found alone (A18, A41, A76) | Same | one full-screen card | the "no Mac" fields exist |
| Sign in with Microsoft, own or default ID, consent sentences (A77, A88, A97, A98, A87) | Same | the system's sign-in sheet; the same sentences | no |
| Google and Yahoo sign-in "coming soon" (A19) | Same | the same line | no |
| The guide for the organisation's app ID (A90, A90b, A90c) | Adapted | one step per screen, swipe forward; "Send this guide to my Mac" | no |
| Move accounts from the Mac by QR code (journey J4.9 to J4.11) | Same | the camera scans the Mac's code | yes |
| 30 and more accounts; "All" selected by default; add an account from the list (A1, A48, A49) | Same | the account picker of the Mailboxes screen | partly |
| Account emblem and colour, the account strip (A8, A17, A24, A25, A61) | Same | the same glass chip on rows | no |
| First-start flow with its steps and loops (A82, A84, A85, A89, A170) | Adapted | the same steps at phone size; the keys step becomes a swipes step; "Show again" in Settings | steps exist, old content |
| Quick-start AI step and the amber "missing" mark (A127, A128) | Same | one card, three lines; the mark on every AI control | no |
| The app icon and the glass envelope mark (A14, A51, A86) | Same | the iPhone icon set; the mark on the welcome card and the add-account card | no |
| One authorisation ask, ever (A100) | Same | the iPhone build is signed by the same team; the keychain asks once | no |
| Import mail from Apple Mail, Outlook, Thunderbird (A83) | Not on the phone | no mail files on a phone; the imported mail arrives through the account | n/a |

### Inbox
| Feature (SPEC) | Route | On the phone | Code today |
|---|---|---|---|
| Unified inbox, tabs, pinned labels as tabs, Primary and All (A8, A33, A36, A91) | Same | a tab strip under the title, same order, swipe between tabs | yes |
| The inbox frame picked on 7 Nov, the Apple Mail 26 skeleton (A12) | Same | the starting frame of the layout round | yes |
| Unread filter (A91, A103) | Same | one filter control in the title band (its exact place is a layout question) | no |
| Mailbox list: Outbox first, every standard mailbox, Spam, labels (A30, A34) | Adapted | the Mailboxes screen behind the back button | yes |
| Several mailboxes at once (A9) | Same | "Show selected" on the Mailboxes screen | yes |
| Right-click menu (A31) | Adapted | long press on a row or a mailbox | no |
| Hide the sidebar, pane widths (A42, A50, A56) | Not on the phone | one pane at a time | n/a |
| Clicking a label filters the list (A107) | Same | a tap on a label opens its list | yes |

### Acting on a mail
| Feature (SPEC) | Route | On the phone | Code today |
|---|---|---|---|
| One key per act: done, reply, snooze, label, delete, pin, unread, spam, reply all (A35, A43, A67) | Adapted | swipes on a row (short and long, both sides, the owner sets them), a bar of acts in an open mail, long press for the rest | swipes and settings exist |
| The collapse of a done row, also in a series (A79, A139) | Same | the row follows the finger, then the list closes; a second swipe never waits | no |
| Undo for every act (journeys) | Same | the capsule above the bar; a shake does the same | yes |
| Keys shown on controls, hold ⌘, the foot strip, digit keys on every layout (A39, A62, A66, A73, A78, A99, A105, A106) | Adapted | no keys on a phone; with a hardware keyboard the same key map applies and hold ⌘ shows it | no |
| Shortcut training (the Mac trainer) | Adapted | a swipe coach in the first start and in Settings | no |
| Suggestions such as "block this sender" (A35) | Same | in the long-press menu and after a Spam swipe | no |
| Select several, act on all | Same | "Select", then the bar of acts | yes |

### Reading
| Feature (SPEC) | Route | On the phone | Code today |
|---|---|---|---|
| Conversation view (A9) | Same | one column; earlier mails folded to one line each | yes |
| The whole mail at once; a written mail in the app's colours, a designed mail on its paper; one switch (A129, A101, A104) | Same | the same two ways; the switch in the More menu | body only |
| Quoted history, signature and legal text behind three dots (A129) | Same | the same pill | no |
| A wide mail fits the screen; pinch to zoom, then scroll both ways (A146) | Same | this matters more on a phone than on a Mac | no |
| Header expand per message (A70) | Same | a tap on the sender line | no |
| Trackers blocked, pictures on ask, one line with the counts | Same | the same line | no |
| Attachments: thumbnails, gallery, preview, save, share (A55, A57, A68, A69, A72, A123, A131) | Adapted | the system's preview on tap; the share sheet in place of drag out | list exists |
| Sign-in code pill with Copy (A10, the notch) | Same | on the mail and on the notice | yes |
| Notes and reminders on a mail (J8) | Same | in the More menu | yes |

### Replying and writing
| Feature (SPEC) | Route | On the phone | Code today |
|---|---|---|---|
| Quick reply under the mail; Enter opens and replies (A102) | Adapted | a reply bar docked above the keyboard in the open mail | reply opens the composer |
| Reply header: To, Cc, Bcc, subject, From (A71, A44) | Same | folded to one line, a tap opens it | yes |
| Send, the undo window with its timer, the sent card in the thread (A64, A112b, A145) | Same | the same card and capsule; a Live Activity shows the countdown outside the app | undo exists |
| Draft card; one draft per conversation; delete with undo (A65, A74, A147, A164, A165, A167, A169) | Same | the same card | no |
| Not sent: the card, retry, edit; the mail stays whole, one card (A144, A163, A168) | Same | the same card; a notice when the app is closed | no |
| The send wave (A54, A75) | Same | across the phone screen, inside the motion budget | no |
| Full composer; attach by picker, camera, files, paste (A160) | Adapted | adds the camera and the photo library | yes |
| Dictation (A3, A118) | Adapted | a microphone button; the phone's on-device speech or the owner's cloud key | yes |
| AI draft on a thread with the change field (A109e) | Same | under the reply bar | no |
| Auto-draft by label and filter (A109g, A109h) | Mac does it, or Same | a draft written on either device travels as a draft; the phone writes one when it is the device awake | no |
| Tracking of a sent mail, per message (A11) | Same | the same switch | no |
| Rich text and the prompt editor (A124) | Adapted | the same live editor; variables as pills; a bar above the keyboard in place of @ and ⌘S | no |

### Search
| Feature (SPEC) | Route | On the phone | Code today |
|---|---|---|---|
| One search for mail and questions (A26, A27, A38) | Same | the pill at the foot of the inbox; the "Ask" screen retires as on the Mac | both exist, Ask is a stub |
| The search field keeps the keyboard; the search key runs the search (A46, A47, A113) | Adapted | the keyboard belongs to the field that shows the cursor; a scroll puts it away; back leaves the search | yes |
| Suggestions while typing; a tap makes a pill; domain pill (A142, A143, A153) | Adapted | a tap in place of Tab; the pills sit in the field | filters exist as a menu |
| Result order: matches with the evidence, related, "All other mail" (A141, A149, A150) | Same | the same three parts | no |
| The reader shows the selected result; back keeps the results (A138, A148) | Adapted | a tap opens the mail; back returns to the same place in the results | partly |
| Search by meaning (A5, A28, A112a, A151, A152) | Same | the text part of the model runs on the phone, section 3.2 | a download line exists |
| What is inside attachments: text, files, pictures (A29, A53, A176) | Same | the phone reads the files it holds; sound and video from a Mac or a server | no |
| Save a search as a smart folder | Same | the same | yes |
| The index progress line and the model's download line (A135, A137) | Same | in Settings and at the foot of the results | no |

### Labels and decisions
| Feature (SPEC) | Route | On the phone | Code today |
|---|---|---|---|
| Labels: list, nesting, colour, scope, pin as tab, re-arrange; the built-in labels filled in (A32, A33, A36, A37, A121) | Same | a labels page; drag by a handle | list, cards, pin |
| A label's three steps: entry rules, AI sorting, exit filter, with the live counts; the AI may read the rest of the thread (A63, A92 to A94, A108, A140, A158, A159, A161) | Same | three full-width cards, one under the other; today's "edit on the Mac" line goes away | no |
| "Why here?" on a mail (A93) | Same | in the More menu and on a long press | no |
| Re-run a label, preview on 20 mails (A37, A136) | Mac does it, or Same | the device that holds the engine runs it; the phone shows the progress | no |
| The decision pages: tab, needs reply, sign-in codes, VIPs, notify, labels (A10) | Same | Settings › Decisions, one page per decision | no |
| The engine (A22, A122, A125, A126, A133, A134) | Choice | section 3.1 | no |
| Corrections teach (A10) | Same | a move on the phone travels and teaches | no |
| Contacts: cards, merge | Same | the same | yes |

### The notch's jobs, on the phone
| Feature (SPEC, picks of 14 Nov) | Route | On the phone | Code today |
|---|---|---|---|
| A new mail shows by its weight: card, one line, a light, nothing (A4, A21) | Adapted | VIPs and must-answer: a banner that breaks through, with Reply, Done and Snooze on it. Other real mail: a quiet banner. Updates: the badge and the list only. Promotions and social: nothing. One value per kind, as on the Mac. | notices post, no weights |
| Sign-in code with Copy and Fill | Adapted | the code in the notice with a Copy button; "Fill" into the field in front: to check in Apple's documentation whether a mail app may offer a code to the keyboard | pill on the mail |
| "X opened your mail" | Same | a quiet notice | no |
| Open a mail, reply, search from the notch | Adapted | reply from the notice itself; a home-screen widget with the search field and the count of mail to answer | no |
| The notch's key from any app | Adapted | the Action Button and the Control Centre can open the search | no |
| Follow Focus; hidden during a screen share | Same | a Focus filter picks the accounts and the kinds that may notify | no |

### Settings
| Feature (SPEC) | Route | On the phone | Code today |
|---|---|---|---|
| General, language with 14 languages, appearance (A52, A59) | Same | the phone's grouped list | yes |
| Accounts, notifications per account and per kind | Same | the same | yes |
| AI and agents: providers, keys, the model per agent, speech (A81, A117, A118) | Same | keys arrive from the Mac through the keychain sync; typed on the phone when there is no Mac | a page exists |
| Replies: sources, search prompt, excerpts, filter, voice, the page, which messages (A109 to A109h, A115, A116, A119, A124) | Same | six pages under Replies; folders "on this iPhone" | no |
| Calendars as a source (A109d, A120) | Same | the phone's own calendars, asked once | no |
| Swipes (the phone's "Shortcuts" page) | Adapted | which act on which swipe | yes |
| Devices: this iPhone, my Mac, what travels, the relay address (A80) | Same | one page; "Sync now" | sync line exists |
| Vendor logos in their real colours (A60, A81) | Same | the same marks | no |

### Not screens: rules that bind the phone as they bind the Mac
Under 50 ms per act and everything stored locally (A101) · memory and processor budgets, to set for the phone (A58, A132) · motion with no latency
(A16, A40) · award-level design (A7) · one language (A52) · titles as nouns, one name per thing (A110) · no coloured strip on a card's edge ·
every control driven by a check on a hidden test device, never on the owner's screen (A44) · no test in Chrome (A130) · open source, no vendor
address in the code (A6, A20, A77, A80) · the App Store list (A95) · reuse before new code (A2) · review from the first wave (A13) · the outside accounts
wait for the owner (A15) · the iOS simulator platform (A23) · every pick on the localhost picks page (A45) · the question that started the phone
table (A96) · the build orders and the install right after a build (A111, A114, A155, A156, A157) · no Swift unit tests (A154) · the lead walks
search, read and reply itself (A162, A166).

Count, checked by a script on 18 Nov: docs/SPEC.md holds 180 numbered lines and this section names each of them, in a feature line of the
tables or in the rules paragraph above. A new ask gets its line here the turn it is made. The asks of 18 Nov, A171 to A181, are this
document itself: the design (A171), by the lead alone (A172), a machine that never sleeps (A173, section 3.3), the search on the phone itself
(A174, section 3.2), pictures too (A175, section 3.2), files too (A176, section 3.2), the layout (A177, docs/DESIGN.md), every screen in that layout (A178), the app's page in the iPhone's Settings (A179), the journeys around the phone's touches (A180, docs/IPHONE-JOURNEYS.md), the look round (A181).

Sources of this section: the route of each line is the lead's design. A line that names a system feature of the iPhone (widget, Focus filter,
Action Button, Control Centre, share sheet, Live Activity, Siri and Shortcuts) comes from the lead's knowledge of iOS and gets its Apple source in
draft 2. A line that fails its source is redrawn.

## 5. What the phone adds that the Mac does not have
A phone can do a few things a Mac cannot. Each one serves a job of section 1 and none is an extra screen:
- the camera and the photo library in the composer; a scan of a paper as a PDF;
- "Share to Whoosh" from any app, which starts a mail with the shared thing attached;
- a widget with the search field and the count of mail to answer;
- a Live Activity for a send that waits (the undo window, a mail in the Outbox with no network);
- "Search my mail" and "New mail to …" for Siri and Shortcuts;
- Whoosh as the phone's default mail app (Apple grants this on request);
- "Continue on my Mac": a draft, a search or a label page opened on the phone opens at the same place on the Mac.

## 6. Open choices for the owner (listed here, asked when the owner reads this)
1. Who works while the owner is away (section 3.3): a Mac that stays awake (this draft's default), the owner's own server (the owner's idea of
   18 Nov; the mail then reaches that server), the cloud model asked by the relay, or nobody. And, on the phone itself: "My Mac decides" (this
   draft) or "This iPhone decides" where the phone can.
2. The oldest iPhone system to support. The picked look is Apple Mail on iOS 26; Apple's own model needs a recent phone. This draft: iOS 26 only.
3. iPad now or later. This draft: later; the hardware keyboard map is kept ready for it.
4. The search model on the phone: about 136 MB or about 271 MB to download (section 3.2). This draft: the smaller one if the quality test passes.
5. The accounts only the owner can open: the iCloud container for the sync, the push key for the relay, the default-mail-app request.

## 7. What comes next
1. The owner reads sections 1 to 3 and 6 (they are also in the chat).
2. The phone journeys, for sign-off (docs/JOURNEYS.md).
3. Layout drawings at the real iPhone size on localhost: the app's frame and its core screens, 2 to 3 alternatives, drawn by the lead. The picked
   inbox ("mail-26") is the starting frame, not a closed question: the owner picked it before the labels, the three-part search, the reply cards
   and the notch's weights existed.
4. The look, on the picked layout. Then a live build on the simulator, then the screens.
