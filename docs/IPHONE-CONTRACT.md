# iPhone contract (root cut, 18 Nov 2026)

What every part of the iPhone build (the 30 lanes of docs/lane-dag.json) shares, so 29 parts work side by side without editing a shared file.
Owner of this file: the root part. A part that needs a change here asks the lead; it never edits this file.

## 0. One navigation stack (lead's ruling, 18 Nov 2026, docs/lanes/root-round3.md)

1. The phone has ONE `NavigationStack`: the root's, in `Sources/App/PhoneRootStack.swift`.
2. A pushed screen never opens a `NavigationStack`. This binds all 30 parts. Measured on the hidden phone: one inner stack left Mailboxes on screen and every later push blank.
3. A screen with pages of its own registers them (section 1, "Pages"); the root draws them in its one stack, after the screen's own route.
4. A sheet is a separate presentation. No sheet holds a stack today; a part that needs one asks the lead first.

Checked by `checks/iphone/run.py --routes`: R5 (one `NavigationStack(` in Sources, in PhoneRootStack.swift), R6 (every page owner is a registered screen), D:settings-pages and D:labels-pages (driven).

## 1. Registering without a root edit

The app's root files are Sources/App/PhoneRootStack.swift, PhoneRouter.swift, PhoneRoutes.swift and PhoneRegistry.swift. No part edits them to add a screen, an arrangement or a settings page.

- Every part with a Swift folder has ONE registration file: `Sources/Features/<Folder>/<Folder>Registration.swift`, an `@MainActor enum <Folder>Registration` with `static func register()`. The root wrote all 22 at the cut (most empty) and `PhoneRegistry.registerAll()` already calls each one, in docs/lane-dag.json order. After the cut the file is its part's own: the part fills `register()`.
- `register()` runs once, on the main actor, when the router starts. It only calls the three `PhoneRegistry.add…` functions below. It never reads `PhoneRouter.shared` (the router is the caller).
- A screen: `PhoneRegistry.addScreen(surface: "iphone-<surface>", overlay: "<word>" or nil, door: ["<ax id>", …], leave: { … }) { argument in <View> }`, written on ONE line up to the closing `]` of `door` (checks/iphone/run.py --routes reads it from the source).
  - `surface` is the `AppModel.surface` word; `overlay` the `AppModel.overlay` word while the screen is up (nil: a surface, not an overlay).
  - `door` is the path of socket clicks that reaches the screen from `fixture reset` (the app starts on the inbox). The routes check walks it.
  - `leave` runs when the stack drops the screen (system Back, a deep link over it); default: nothing.
  - The view gets the argument the screen was opened on ("" for none).
  - To open it: `PhoneRouter.shared.openPart("iphone-<surface>", argument: "…")`, or set `AppModel.overlay` to its overlay word (it opens with argument "").
  - The four routes of the seed stay built-in cases of `PhoneRoute` (inbox, thread, settings, labelsContacts) because the unit tests and the deep link name them. Their screens are still registered by their parts: InboxPhone, ThreadPhone, SettingsPhone, LabelsPhone. A registered surface outside those four becomes `PhoneRoute.part(PhoneScreenKey)`.
- An arrangement: `PhoneRegistry.addArrangement(id: "two-panes", rank: <Int>, accepts: { space in Bool }) { space in <View> }`. With none registered the root draws the phone stack exactly as before the cut (no GeometryReader). With some, the root reads its space and draws the highest-ranked arrangement that accepts it, else the stack. The stack itself is `PhoneStack()`, which an arrangement may embed.
- The frame: `PhoneRegistry.setFrame { content in <View> }`, once, the phoneframe part's. It wraps the whole root (the `--layout-space` container is drawn here).
- A settings page: `PhoneRegistry.addSettingsPage(id: "<page word>", order: <Int>) { <View> }`; read back with `PhoneRegistry.settingsPages` and `PhoneRegistry.settingsPageView(id)`. The seed's five pages are registered (accounts 10, sync 20, ai 30 by SettingsAIPhone, language 40, appearance 50). SettingsPhoneRoot still switches on its own enum until the settings part moves its destination and home list to the registry (the change is in docs/lanes/root.md, section "Changes outside the root's files").
- A second registration of a surface, an arrangement id, a page id or a frame is kept out and named in `PhoneRegistry.conflicts`.
- A surface no part registered draws an empty view marked `iphone-root.unregistered.<surface>`; the routes check reads that mark as red.
- Pages: `PhoneRegistry.addPages(owner: "iphone-<surface>", read: { <state>.path }, write: { <state>.path = $0 }) { page in <View> }`, written with `owner:` on the same line as `addPages(`. `owner` is the part's registered screen; `Page` is the part's own `Hashable` page type, so nothing is encoded into strings. The part's state path stays the truth; push and Back write it. The root's stack draws one path: each route of `PhoneNav.path`, then the pages its owner holds (`PhoneStackItem`, Sources/App/PhoneStackPath.swift). The system's pop or swipe back splits it again: routes to the router, pages to the owner's `write`. `PhoneNav` and its reducer stay routes only. A page draws its own header and Back (the root hides the system bar).
- Parts with no Swift folder (rig, widgets, share, systemsettings, iphone-seams, duo-b-rig, duo-b-poses) register nothing in the app. The widgets, liveactivity and share parts own their extension targets' folders (apps/ios/Widgets/Home, apps/ios/Widgets/LiveActivity, apps/ios/ShareExtension); systemsettings owns apps/ios/SettingsBundle. The two widget kinds are two extension targets, so no source file is shared.

## 2. Ids

- Id grammar: `iphone-<surface>.<part>[.<part>…][.<index>]`. `<surface>` is lowercase words joined by `-`, the same word as the screen's `AppModel.surface` without the `iphone-` prefix (inbox, thread, settings, labels-contacts, search, mailboxes …). Example: `iphone-inbox.list.row.0.swipe-leading`.
- A surface word is `iphone-<surface>`; checked by `^iphone-[a-z0-9]+(-[a-z0-9]+)*$`. A door id by `^iphone-[a-z0-9]+(-[a-z0-9]+)*(\.[A-Za-z0-9-]+)+$`.
- Duo screens are arrangements of the same surfaces, not new surfaces: an arrangement id is a plain word (`stack`, `two-panes`, `upright-split`, `half-folded`, `beside-app`).

## 3. Key slots (the frame's one model of keys)

One ordered list of key slots per screen; the phoneframe part draws it as the foot bar on the phone and as the side column on the closed Duo (docs/DESIGN.md:182 rule 1).

| slot | holds | phone foot bar | Duo closed column (top to bottom) |
|---|---|---|---|
| `way-out` | Mailboxes, Back, Cancel | left key | 1 |
| `act` | Done, Send, Undo | in the screen | 2 |
| `tools` | the screen's tools, in order | in the screen or More | 3 |
| `space` | nothing (a gap) | none | 4 |
| `bar` | the phone's bottom bar keys | as drawn | 5 |
| `field-key` | the key beside the field (New mail, More) | right key | 6 |
| `field` | the field (search in a list, reply in a mail) | middle | across the foot, never upright (rule 2) |

A key keeps its slot from screen to screen; only its sign and word change, within MOTION_MAX_MS (rule 3). A slot's ax id is `iphone-<surface>.key.<slot>`.

## 4. Error and empty words

- Every word comes from the catalogue (Sources/Resources/Localizable.xcstrings) through `Words.text`; no literal user-facing text in Swift (the checks' "no literal text" cases read every folder).
- An empty state is a noun line that says what is absent, then one control at most: "No match", "No labels yet.", "No mail account yet." (existing keys). The socket reads it as `uistate.empty_state`.
- An error says what failed, keeps what was typed and offers the next act: "Could not fetch the inbox.", "Not sent" with Send now, Continue draft, Discard draft (SPEC A144, A165, A169). The engine's own words go under Details. The socket reads it as `uistate.last_failure`.
- Offline is not an error on the phone: "No network. Showing stored mail." and the stored list stays (risk RI-35).
- One thing has one name everywhere; a name the Mac already uses is reused (CONSTRAINTS: titles and text rule of 2026-11-10).

## 5. Which number is which

| you see | it is | lives in |
|---|---|---|
| screen 9, screen 33 | a screen id of the accepted design (1 to 74, 6a, 6b, 8a to 8c; Duo C1-C5, O1-O5) | docs/lanes/iphone-plan.json screen_map (104 rows) |
| IP-inbox-1 | a test row | docs/TEST-PLAN.md "iPhone build of 18 Nov 2026" |
| RI-14 | a risk | docs/RISKS-IPHONE.md |
| A188 | a SPEC row | docs/SPEC.md |
| 466x678, 951x669, 669x951, 469x669 | Duo spaces in points, outside measures | only the rig, docs/TEST-PLAN.md and docs/design/geometry/iphone-duo-*.json; never in Sources |
| 402x874 | the iPhone 17 Pro rig device in points, at 3x | docs/design/geometry/iphone-inbox.json; never in Sources |
| INTERACTION_COMMIT_MS 50, MOTION_MAX_MS 200, UNDO_SEND_DEFAULT_S 10, MEM_IPHONE_MB 250, LAUNCH_WARM_MS 400, SENDWAVE_MS 720, LAND_AURORA_MS 480, PERF_LOAD_MAX 12 | budgets and timings | docs/CONSTANTS.md (each number lives once there) |
| 60 (ms) | the test-only delay, RIG_ACT_DELAY_MS | docs/CONSTANTS.md (row to add, see docs/lanes/root.md); passed by a check as `--rig-act-delay-ms`, never typed in Swift |

## 6. Test-only delay

`--rig-act-delay-ms <n>` in the app's launch arguments (the rig passes it through `RIG_APP_ARGS`) holds an act's result back n ms, so every speed check has a broken copy that turns it red. It is read only in a test copy (`WHOOSH_SOCKET_DIR` set); without the test socket it does nothing. Today it holds back every step that moves the phone's stack (PhoneRouter.send: open a mail, Back, Mailboxes, Settings). Acts that commit through `AppModel.perform` (Done, Undo, Send, a swipe) wait once the one-line change in docs/lanes/root.md lands in Sources/App/AppModel.swift.

## 7. Check-list files

- One file per part: `checks/iphone/<part>.check`, named as the part's `owns` names it in docs/lane-dag.json. One line per check: `name|kind|command`.
  - `name`: unique in the round; a new name starts with the part id (`swipes-…`). The 19 names of the round before the cut keep their names.
  - `kind`: `p` phone only, `m` Mac and phone (`--with-mac`), `s` Mac and phone on one shared loopback mail server (`--with-mac --shared-server`).
  - `command`: a shell line run by `sh -c` inside the rig; `$OUT` is the round's out folder.
  - Blank lines and lines starting with `#` are skipped.
- `scripts/iphone-round.sh` loads them through `python3 checks/iphone/run.py --list`: by file name, then line; checks that run a `perf/` file go last. A bad line, a name used twice, an empty file or zero checks stops the round red before any rig starts.
- A check is trusted when its file carries a MUTANTS table and its own `--selftest` exits 0 (`run.py --selftest`, IP-root-1). Every phone check file of the repo is loaded by some line, or waived in `checks/iphone/lib/waived.txt` with its reason (`run.py --orphans`, IP-root-2).
- Every check prints `N checks, F failed, U not judged` last and exits 1 when F or U is above 0.

## 8. Check-id prefixes (one per part, disjoint)

A part's check ids (test rows, case ids it prints) start with its prefix; no prefix is the start of another.

| part | prefix | part | prefix | part | prefix |
|---|---|---|---|---|---|
| root | `IP-root-` | labels | `IP-labels-` | duo-column | `IP-duo-column-` |
| phoneframe | `IP-phoneframe-` | people | `IP-people-` | duo-panes | `IP-duo-panes-` |
| rig | `IP-rig-` | settings | `IP-settings-` | duo-upright | `IP-duo-upright-` |
| swipes | `IP-swipes-` | settingsai | `IP-settingsai-` | duo-fold | `IP-duo-fold-` |
| inbox | `IP-inbox-` | notices | `IP-notices-` | duo-splitapp | `IP-duo-splitapp-` |
| mailboxes | `IP-mailboxes-` | liveactivity | `IP-liveactivity-` | iphone-seams | `IP-seams-` |
| search | `IP-search-` | widgets | `IP-widgets-` | duo-b-rig | `IP-duo-b-rig-` |
| openmail | `IP-openmail-` | share | `IP-share-` | duo-b-skill | `IP-duo-b-skill-` |
| reply | `IP-reply-` | intents | `IP-intents-` | duo-b-poses | `IP-duo-b-poses-` |
| newmessage | `IP-newmessage-` | systemsettings | `IP-systemsettings-` | quickstart | `IP-quickstart-` |

The search part also keeps `IP-palettephone-keep` (its existing row) until the owner answers Q2.

## 9. Running the runner's three modes (round 4)

| mode | how it is run | needs the app | ends green with |
|---|---|---|---|
| `--selftest` | `perl -e 'alarm 3600; exec @ARGV' python3 checks/iphone/run.py --selftest` in the repo | no: it runs each loaded check's own `--selftest` (300 s limit each) | `N checks, 0 failed, 0 not judged` |
| `--orphans` | `python3 checks/iphone/run.py --orphans` in the repo | no (reads `git ls-files`) | same |
| `--routes` | `WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<the iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/iphone/run.py --routes` | yes, the hidden test phone, with the welcome LEFT | same |

- `--routes` with the welcome up: the source half still judges, and every driven case says NOT JUDGED, naming the welcome's surface and this remedy. A test copy always starts on the welcome; only `RIG_LEAVE_WELCOME=1` leaves it before the command.
- `--routes` with no socket: the driven cases say NOT JUDGED ("no phone app socket").
- How `--selftest` trusts a check: it RUNS `python3 <file> --selftest` and reads the answer, never a word in the file. Trusted means three things:
  - exit 0;
  - the output names at least one mutant or broken copy;
  - no line says a mutant stayed green (`NOT RED`, `MISSED`, `STAYED GREEN`, `NO MUTANT`, `STRAY MUTANT`).
  - Otherwise the row says what is missing.
- `scripts/iphone-round.sh` runs the `.check` lines only; these three modes are run by the lead beside it.

## 10. Links and the app group (round 5, lead's ruling of 18 Nov 2026)

**Links.**
- The app has one scheme, `whoosh`, declared once in apps/ios/project.yml (CFBundleURLTypes) by the root.
- A link `whoosh://<host>…` is registered like a screen, from a registration file: `PhoneRegistry.addLink(host: "<host>") { url in … return Bool }`. The host is written as a literal on the same line as `addLink(`.
- `PhoneRouter.open(url:)` asks the registry (Sources/App/PhoneLinks.swift). No part edits PhoneRouter.swift to add a link.
- Host grammar: `^[a-z][a-z0-9-]*$`, unique.
- A part with no Swift folder in the app (widgets, share) asks the root for its line in Sources/App/PhoneOutsideRegistration.swift. That file holds `message` (a notice, the Mac), `search` (the Home widget) and `share` (the share extension).
- Checked by `run.py --routes`:
  - R7 (hosts unique and in the grammar, the scheme declared once);
  - `D:link:<host>`: from a reset, `xcrun simctl openurl $RIG_UDID <url>` on the test phone, then the app's word must become the link's screen. A host with no row in `CASES` of checks/iphone/lib/links.py is NOT JUDGED until its part adds the row.
  - With the welcome up, the link cases are NOT JUDGED like the other driven cases.

**The app group.**
- ONE app group, `group.io.nexus.whoosh`, for the app and its three extensions (Home widgets, Live Activity, share). Each has its own entitlements file in apps/ios/App/Config, written by the root.
- Both sides find the shared folder through ONE function, `PhoneSharedFolder.folder("<part>")` (Sources/App/PhoneSharedFolder.swift). That file is compiled into the app and into each extension (project.yml lists it in their sources).
- On a test copy (WHOOSH_SOCKET_DIR set) the root is the test folder, so a check reads it from the host. Otherwise it is the group's container.
- Each part has its own folder: `share-inbox` (share), `widgets` (widgets). No part types the group id or another path.
- An extension's other shared files (the widgets' design tokens, sample and catalogue) are listed in project.yml by the root, on the part's ask.

## 11. The frame's top line and foot field (root, 20 Nov 2026; Sources/Features/PhoneFrame/PhoneTopLine.swift, PhoneKeySlots.swift)
- A screen draws its top line with `PhoneTopLine(surface:, left:, acts:, note:)`. The left holds `left` when given, else the parent link (only when the screen under it is not the stack's root), else nothing. The right holds `note` (`PhoneTopNote(id:, words:, live:)`, the second ink, the danger red when `live`) and the `acts` as accent words. The foot keeps its own Back key in every case.
- An act's `action` is given as a CLOSURE: `PhoneTopAct(id: ..., word: ..., action: { state.save() })` or the trailing-closure form. Never a stored or named function value (`action: save`, `action: act`). Why: `action` is `@MainActor () -> Void`, and a stored `() -> Void` does not convert to it, so the build fails (merge 21's dry compile: five lines in three parts). framelook FL17 fails on `PhoneTopAct(… action: <a bare name>)` anywhere under Sources/Features.
- A screen title registers once with `PhoneTitles.add(surface:title:)` (the catalogue word its title draws), read for a child's parent link.
- Keys: `PhoneKey.tone` (`.plain` default, `.accent` for the open mail's check); the field's signs: `PhoneKeySet.fieldAccessory` (the microphone) and `PhoneKeySet.fieldSign` (a second sign before it, its own id and act); a typing field: `PhoneKeySet.find` (`PhoneFootFind(text:, focused:)`).
