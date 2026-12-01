"""Pushes with no wait between them draw each page, on the phone's one stack (root round 16h; pacing and guard removed in round 16n).

Integration 14b drew a blank white page with the system's own Back, and the words named another screen, at the first open of the AI settings'
Decisions page (iphone-settings-ai-decisions-light) and of the Notes "due" page in the dark run (iphone-notes-due-dark). The stack now draws the path
it is given after the render pass in which the router changed (Sources/App/PhoneStackPace.swift); the lead's trial (19 Nov, a483e4653) drew every page
in 20 runs with no wait and no guard. These cases keep that true.

Driven through the app's control socket ($WHOOSH_SOCKET_DIR, the phone rig's test copy). Each pushed screen carries a mark the stack draws behind it
(`iphone-root.page.<surface>`, PhoneRootStack.swift PhoneStackMark): `measure` answers its frame only when the screen is really drawn.

  K1 two-pushes-no-wait      from `fixture reset`: iphone-inbox.back, iphone-mailboxes.settings, iphone-settings.row.decisions, no wait between them;
                             within WAIT_S the Decisions screen is drawn: its mark spans the screen from x 0, still SETTLE_S later, and the words say
                             `iphone-settings-ai`
  K2 again-in-the-same-launch  the same three doors once more: the same outcome
  K3 add-key-no-wait         iphone-inbox.back, iphone-mailboxes.chip.more (screen 17), its + key iphone-mailboxes.add-account, no wait: the add screen
                             is drawn and the words say `iphone-add-account`
  K4 add-key-with-waits      the same doors with GAP_S between them: the same outcome
  K5 notes-due-no-wait       iphone-inbox.back, iphone-mailboxes.notes, iphone-notes.tab.due, no wait: the Notes screen is drawn, words `iphone-notes`
  K6 decisions-after-theme   the device's appearance switched to the other one (`xcrun simctl ui $RIG_UDID appearance`, as the picture run does),
                             then at once K1's doors: the Decisions screen is drawn, words right; the appearance is put back after K7
  K7 notes-due-after-theme   the appearance switched back, then at once K5's doors: the Notes screen is drawn, words right (14b: blank in dark)
  K9 smart-line-opens-inbox  iphone-inbox.back, then Mailboxes' smart folder line iphone-mailboxes.smart.sf-3: the inbox is drawn, words `iphone-inbox`
  K10 lone-push-after-reopen  iphone-inbox.back, iphone-mailboxes.all (the inbox opened again: a path GIVEN after the stack was created), then row 0:
                             the thread drawn, words `iphone-thread`. K10 green with K8 red names the path the stack was created with (`[inbox]`, inside
                             the welcome's opacity transition, WelcomePhoneFeature.swift:105-110). No K11: a test copy always starts the quick start
                             (PhoneRoutes.swift `launchIsDone`: `!testCopy && ...`), so no door gives a start with the stack created outside it
  K12 preview-from-settings  iphone-inbox.back, iphone-mailboxes.settings, iphone-live-activity.preview.open: [settings] -> [settings, live-activity];
                             the preview drawn, words `iphone-live-activity`. Drawn here and not from the inbox puts kind 1 in the inbox's page
  K13 thread-from-a-person   iphone-inbox.back, iphone-mailboxes.people, iphone-people.list.person.0, iphone-people.contact.messages.0: the thread
                             pushed over [people, people's page]; drawn, words `iphone-thread`
  K14 system-back-within-settle  from `fixture reset`, row 0 (the thread pushed), then at once `stack system-back` (the path minus its top, which is
                             the path handed before the last one): within the settle time it is the stack's stale copy, dropped: the thread stays drawn,
                             words `iphone-thread` (the minimal trial's record: the system wrote it 36 ms after a push, after the page appeared)
  K15 system-back-after-settle  the same write after SETTLE_WAIT_S: a Back: the inbox is drawn, words `iphone-inbox`
  K16 stale-copy-keeps-person  People, person 0, then at once `stack system-previous`: the person's page stays drawn (mark iphone-root.page.
                             iphone-people.page), the words say `iphone-people`, and People's own row `rows iphone-people.page` keeps kind `contact`
  K17 previous-after-settle    the same write after SETTLE_WAIT_S: a Back: People's list is drawn and its row says kind `list`
  K18 reset-from-a-part      People pushed on Mailboxes and drawn, then `fixture reset` ([people] -> [inbox], a replace) and at once `stack system-empty`
                             (the old path minus its top, written by the system during the replace): the inbox stays drawn, words `iphone-inbox`. The
                             contacts check's stop ("fixture reset did not land on the inbox (surface iphone-mailboxes)", trial-minimal19 and
                             trial-stored19 people runs): the empty write is neither the handed path nor the one before it, so the stale rule takes it
  K19 stale-after-a-real-pop  People's person page drawn, then `stack system-pop-stale`: the binding hands the path before it, so the system's
                             screen REALLY goes back, and 80 ms later its write of that shorter path arrives inside the settle time and is named
                             stale (merge 21's second pass, contacts run 1: appeared, stale write 21 ms later, page gone 14 ms after, the router
                             kept it). Wanted: the person's page drawn again within WAIT_S, the words `iphone-people`, People's row kind `contact`
  K21 swipe-back-inside-the-window  the lead's ruling of 20 Nov 16:1x: row 0 pushed and drawn, then `stack system-pop-stale 100`: the system's
                             screen really goes back and its write of the shorter path comes 100 ms later, inside the settle time (a person's early
                             swipe back looks the same), so it is dropped. After the settle time the one-shot reconcile (PhoneStackReconcile) finds
                             the stack showing the inbox under the router's thread and hands the router's path once. Wanted, RECONCILE_WAIT_S later:
                             the thread drawn, the words `iphone-thread`, the frame's `stack_word` `iphone-thread`, `rows iphone-root.stack`
                             shown_top == handed_top and no reconcile fault. Never the inbox under the mail's word and keys
  K20 find-field-above-keyboard  `iphone-search.open` (the field focused, the keyboard up): the raised field's bottom (`find_field_y` + `find_field_h`)
                             stands above the keyboard's top (`keyboard_top`, from the keyboard's own frame notice); NOT JUDGED when no keyboard
                             frame was seen (a hardware keyboard on the simulator). The search pictures `open` and `offers` drew it behind the keys
  K14 to K19 play the system's WRITES through the stack's binding (`stack system-back|system-previous|system-empty|system-pop-stale`, a test copy
  only), not a swipe.
  K8 lone-push-from-the-inbox  from `fixture reset` (the inbox on top), ONE door, iphone-inbox.list.row.0: the thread is drawn, words `iphone-thread`
                             (round 19: a lone push left the stack on the old path while the words named the new screen; live activity check)
SOURCE case (no app), printed first:
  S2 echo-is-no-move         the binding's get records the path it hands (`pace.hand`) and `systemSet` drops a write equal to that path: an echo,
                             not a Back (round 19: the smart folder's line moved the router to the inbox and the stack's echo of Mailboxes popped it)
  S3 older-path-before-appear  systemSet drops a write of the path handed BEFORE the last one, or a shorter piece of it (round 16ab), until the new top screen's mark has appeared
                             (PhoneStackMark.onAppear -> pace.acknowledge); kind 2 of trials A and B (a move taken back, the word back on Mailboxes).
                             No driven case: the socket cannot place a write between the render and the appearance; the stand-in plays it on K9.
  S6 write-behind-the-router  systemSet drops a write made while the router's routes differ from the path last handed: after `fixture reset` and before
                             the next render pass the system can still write about the old path (round 16ab, with K18)
  S4 one-token-per-push      PhoneStackPath.swift: every item carries a token; PhoneStackTokens keeps the tokens of the common prefix and draws a new
                             one per pushed item from a counter that only grows, so two pushes of one route never give equal items (trial D: K8, K10)
  S1 body-reads-shown        PhoneRootStack.swift reads `pace.path(...)` in the body (`let shownPath = pace.path(target)`) and the binding's `get` returns
                             that value: read only inside `get`, the stack never observed `shown`
Not covered: "right after launch". The socket cannot relaunch the app; K1 is the first push of a fresh copy only when this check runs first.
K6 and K7 are NOT JUDGED without RIG_UDID (the socket's `theme` verb is served on the Mac only, WindowControl.setTheme).

Every case, PASS or FAIL, ends with one `stack:` line from `rows iphone-root.stack` for that case's own moves: how many, and every write the system
made (`system-took`) with its path. A FAIL adds `rows iphone-root.stack` whole and `rows iphone-add-account.state` when the add screen serves it.

  python3 checks/iphone/lib/stackpace.py              the driven run; without a socket every case is NOT JUDGED (exit 1)
  python3 checks/iphone/lib/stackpace.py --selftest   a stand-in socket: clean green, each MUTANTS row red on its own case
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402
from lib.phonestart import leave_welcome  # noqa: E402

DOORS = ("iphone-inbox.back", "iphone-mailboxes.settings", "iphone-settings.row.decisions")
SURFACE = "iphone-settings-ai"
ADD_DOORS = ("iphone-inbox.back", "iphone-mailboxes.chip.more", "iphone-mailboxes.add-account")
ADD_SURFACE = "iphone-add-account"
NOTES_DOORS = ("iphone-inbox.back", "iphone-mailboxes.notes", "iphone-notes.tab.due")
NOTES_SURFACE = "iphone-notes"
GAP_S = 1.0       # between the doors of K4: every push has ended
WAIT_S = 3.0      # a system push and its render passes, with a margin
SETTLE_S = 0.3    # two reads this far apart: the page no longer moves
CASES = ("K1 two-pushes-no-wait", "K2 again-in-the-same-launch", "K3 add-key-no-wait", "K4 add-key-with-waits", "K5 notes-due-no-wait",
         "K6 decisions-after-theme", "K7 notes-due-after-theme", "K8 lone-push-from-the-inbox", "K9 smart-line-opens-inbox", "K10 lone-push-after-reopen",
         "K12 preview-from-settings", "K13 thread-from-a-person",
         "K14 system-back-within-settle", "K15 system-back-after-settle", "K16 stale-copy-keeps-person", "K17 previous-after-settle",
         "K18 reset-from-a-part", "K19 stale-after-a-real-pop",
         "K20 find-field-above-keyboard", "K21 swipe-back-inside-the-window")
K20_REST_S = 0.5      # K20: the second read, the resting screen, this long after the keyboard's notice (the first read is the notice itself)
POP_WAIT_S = 0.3      # K19: past the verb's 80 ms forced pop and its stale write, still inside the settle time of the case's own reads
SETTLE_WAIT_S = 0.6   # past PhoneStackPace.settleMs (450 ms), with a margin
RECONCILE_WAIT_S = 1.3   # K21: the settle time, the reconcile's one hand and its second look (two settle times and margins)
PREVIEW = "iphone-live-activity"
PEOPLE_DOORS = ("iphone-inbox.back", "iphone-mailboxes.people", ("drawn", "iphone-people"), "iphone-people.list.person.0",
                ("drawn", "iphone-people.page"), "iphone-people.contact.messages.0")
SMART = "iphone-mailboxes.smart.sf-3"
ROW0 = "iphone-inbox.list.row.0"
ROOT_STACK = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "Sources", "App", "PhoneRootStack.swift")


def source_cases(path=ROOT_STACK):
    """S1: the body reads `shown` (through pace.path) and the binding's get hands that value over."""
    import re
    text = "\n".join(re.sub(r"//.*$", "", l) for l in open(path, encoding="utf-8").read().splitlines())
    # trial/root-samepass: the binding's get hands the router's path of THIS pass (`target`, read in the body), never `shown`
    ok = re.search(r"Binding\(get:\s*\{\s*pace\.hand\(target\)\s*\}", text) is not None and "get: { pace.path(" not in text
    out = [("S1 body-reads-shown", "PASS" if ok else "FAIL", "the binding's get hands target, the path of the pass in which it changed: %s" % ok)]
    pace = "\n".join(re.sub(r"//.*$", "", l) for l in open(os.path.join(os.path.dirname(path), "PhoneStackPace.swift"), encoding="utf-8").read().splitlines())
    echo = "get: { pace.hand(" in text and re.search(r"if let h = handed, items == h \{[^}]*return \}", pace) is not None
    out.append(("S2 echo-is-no-move", "PASS" if echo else "FAIL",
                "the binding records the path it hands (pace.hand) and systemSet drops a write equal to it: %s" % echo))
    stale = re.search(r"if let p = previous, Self\.isPrefix\(items, of: p\), !acked \|\| withinSettle \{[^\n]*return \}", pace) is not None \
        and re.search(r"items\.count <= of\.count && Array\(of\.prefix\(items\.count\)\) == items", pace) is not None \
        and re.search(r"\.onAppear \{\s*PhoneStackPace\.shared\.acknowledge\(id", text) is not None
    out.append(("S3 older-path-before-appear", "PASS" if stale else "FAIL",
                "systemSet drops the path handed before the last one, or a shorter piece of it, until the top screen's mark appears (onAppear acknowledges): %s" % stale))
    spath = "\n".join(re.sub(r"//.*$", "", l) for l in open(os.path.join(os.path.dirname(path), "PhoneStackPath.swift"), encoding="utf-8").read().splitlines())
    tok = ("case route(PhoneRoute, token: Int)" in spath and "case page(owner: String, AnyHashable, token: Int)" in spath
           and re.search(r"tokens\.append\(next\);\s*next \+= 1", spath) is not None and len(re.findall(r"\bnext\s*=(?!=)", spath)) == 1
           and "PhoneStackTokens.assign(keys)" in spath)
    settle = (re.search(r"private var withinSettle: Bool \{ sinceHandMs < Double\(Self\.settleMs\) \}", pace) is not None
              and re.search(r"var sinceHandMs: Double \{ handedAt\.map \{ Date\(\)\.timeIntervalSince\(\$0\) \* 1000 \}", pace) is not None
              and len(re.findall(r"static let settleMs\s*=", pace)) == 1 and "handedAt = Date()" in pace and "!acked || withinSettle" in pace)
    out.append(("S5 stale-within-settle", "PASS" if settle else "FAIL",
                "the stale rule also holds for settleMs (one named value) after the last hand, not only until the page appears: %s" % settle))
    # the router's path as the stack holds it: without a cover on top (root/frame db36e3673, the reply drawn over the stack, not pushed)
    behind = re.search(r"if let h = handed, Self\.routes\(h\) != PhoneCover\.stacked\(router\.nav\.path\)\.map\(PhoneThreadInPlace\.stackForm\) \{[^\n]*return \}", pace) is not None
    out.append(("S6 write-behind-the-router", "PASS" if behind else "FAIL",
                "systemSet drops a write made while the router has moved past the path last handed (a reset before the next pass): %s" % behind))
    root_src = text
    rec_path = os.path.join(os.path.dirname(path), "PhoneStackReconcile.swift")
    rec = "\n".join(re.sub(r"//.*$", "", l) for l in open(rec_path, encoding="utf-8").read().splitlines()) if os.path.exists(rec_path) else ""
    sites = pace.count("PhoneStackReconcile.shared.dropped(self, sinceHandMs: sinceHandMs); return }") == 2 and "resyncOnDrop" not in pace
    one_hand = (pace.count("resync &+= 1") == 1 and "func rehand() { note(\"reconcile\", handed ?? []); resync &+= 1 }" in pace
                and rec.count("pace.rehand()") == 1 and "guard !armed else { return }" in rec
                and "if second {\n            faults &+= 1\n            armed = false\n            pace.noteReconcile(\"reconcile-fault\")" in rec   # unit S10.5: the reconcile's own block (N1.6's net has one too)
                and "Double(PhoneStackPace.settleMs) - sinceHandMs" in rec)
    marks = "PhoneStackReconcile.shared.appeared(id, token: token, copy: copy)" in root_src and "PhoneStackReconcile.shared.gone(id, token: token, copy: copy)" in root_src
    resync = sites and one_hand and marks and "let _ = (pace.resync, pace.testRedraw)" in root_src
    out.append(("S7 one-reconcile-after-a-drop", "PASS" if resync else "FAIL",
                ("both drop sites arm the one-shot reconcile (no hand at the drop: trial22c), which waits the settle time, compares the shown top "
                 "with the router's and hands at most once (a second difference counts a fault); the test verb hands nothing; the marks feed it; the "
                 "body reads the resync: %s (sites %s, one hand %s, marks %s)") % (resync, sites, one_hand, marks)))
    cap = (re.search(r"#if DEBUG\s*static let logCap = (\d+)\s*#else\s*static let logCap = 30\s*#endif", pace) is not None
           and int(re.search(r"#if DEBUG\s*static let logCap = (\d+)", pace).group(1)) >= 300
           and "if log.count > Self.logCap { log.removeFirst(log.count - Self.logCap) }" in pace)
    out.append(("S8 record-holds-the-walk", "PASS" if cap else "FAIL",
                "a test copy's stack record keeps at least 300 moves (the whole walk), a Release build 30: %s" % cap))
    out.append(("S4 one-token-per-push", "PASS" if tok else "FAIL",
                "each pushed item carries a token drawn once from a counter that only grows, kept for the common prefix: %s" % tok))
    # the lead's finger runs (0c64ab835 s6, join34 f6 on the phone): a person's finished pop is never dropped as stale; the write after it is
    # taken, and when its transition completes the path is set to the controller's own depth, whichever write came first
    swipe_path = os.path.join(os.path.dirname(path), "PhoneBackSwipe.swift")
    swipe_path = swipe_path if os.path.exists(swipe_path) else os.path.join(os.path.dirname(ROOT_STACK), "PhoneBackSwipe.swift")
    swipe = "\n".join(re.sub(r"//.*$", "", l) for l in open(swipe_path, encoding="utf-8").read().splitlines())
    finger = ("if fingerPop {" in pace and 'note("system-took-finger", items)' in pace
              and "let items = Array(now.prefix(max(0, depth - 1)))" in pace and 'note("finger-reconciled", items)' in pace
              and "PhoneStackPace.shared.fingerFinished(depth: depth)" in swipe and "coordinator.animate(alongsideTransition: nil)" in swipe)
    out.append(("S9 finger-pop-taken", "PASS" if finger else "FAIL",
                "a finished finger's pop is taken, and its completed transition sets the path to the controller's depth: %s" % finger))
    return out


def simctl_appearance(udid, mode=None):
    """The device's appearance ("light" or "dark"), read, or set to `mode` (the picture run's own command). Raises on a failure, with its words."""
    cmd = ["xcrun", "simctl", "ui", udid, "appearance"] + ([mode] if mode else [])
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise RuntimeError("%s: exit %d: %s" % (" ".join(cmd), r.returncode, (r.stderr or r.stdout).strip()[:160]))
    return (r.stdout.strip() or mode or "").lower()


APPEARANCE = {"get": lambda udid: simctl_appearance(udid), "set": lambda udid, mode: simctl_appearance(udid, mode)}


def frame(ctl, surface):
    try:
        return (ctl.measure("iphone-root.page." + surface) or {}).get("frame")
    except Unreadable:
        return None   # "no measurement at ...": the screen is not drawn


def drawn(f):
    return bool(f) and abs(f.get("x", 99)) < 1 and f.get("w", 0) > 200 and f.get("h", 0) > 200


def evidence(ctl):
    out = []
    for ax in ("iphone-root.stack", ADD_SURFACE + ".state"):
        try:
            out.append("%s %r" % (ax, ctl.rows(ax)))
        except Unreadable as e:
            out.append("%s: %s" % (ax, str(e)[:80]))
    return "; ".join(out)


def stack_line(ctl, since_ms):
    """The case's own moves (PhoneStackPace.log entries at or after since_ms) and every write the system made, with its path."""
    try:
        row = (ctl.rows("iphone-root.stack") or [{}])[0]
    except Unreadable as e:
        return "stack: not served (%s)" % str(e)[:80]
    moves = [m for m in row.get("log", []) if m.get("at_ms", 0) >= since_ms]
    took = [m.get("path") for m in moves if m.get("act") == "system-took"]
    return "stack: %d moves, %d system write(s) taken %r" % (len(moves), len(took), took)


def measure_words(ctl, surface):
    """The answer of `measure iphone-root.page.<surface>` as words: its frame, or the refusal's words."""
    try:
        return "%r" % ((ctl.measure("iphone-root.page." + surface) or {}).get("frame"),)
    except Unreadable as e:
        return "refused: %s" % str(e)[:120]


def doors_then_page(ctl, doors, surface, gap=0.0, before=None, also=(), surface_words=None):
    leave_welcome(ctl)
    ctl.send("fixture", "reset")
    since_ms = int(time.time() * 1000)
    if before:
        before()   # K6, K7: the appearance switched right before the doors
    for d in doors:
        if isinstance(d, tuple) and d[0] in ("system-back", "system-previous", "system-empty", "system-pop-stale"):   # the system's write, played (test copy only)
            ctl.send("stack", *d)   # with its delay when given (K21: `stack system-pop-stale 100`)
            continue
        if isinstance(d, tuple) and d[0] == "reset":   # K18: `fixture reset` in the middle of the doors
            ctl.send("fixture", "reset")
            continue
        if isinstance(d, tuple) and d[0] == "wait":   # past the settle time
            if getattr(ctl, "instant", False):
                ctl.settled = True
            else:
                time.sleep(d[1])
            continue
        if isinstance(d, tuple) and d[0] == "drawn":   # round 16y: wait for that page's mark before the next door (K12, K13)
            end = time.time() + WAIT_S
            while not drawn(frame(ctl, d[1])) and time.time() < end and not getattr(ctl, "instant", False):
                time.sleep(0.05)
            if not drawn(frame(ctl, d[1])):
                return False, "the page %s was not drawn before the next door; %s" % (d[1], evidence(ctl))
            continue
        ctl.click(d)   # with gap 0 no wait between them
        if gap:
            time.sleep(gap)
    end = time.time() + WAIT_S
    f = frame(ctl, surface)
    while not drawn(f) and time.time() < end and not getattr(ctl, "instant", False):
        time.sleep(0.1)
        f = frame(ctl, surface)
    if not getattr(ctl, "instant", False):
        time.sleep(SETTLE_S)
    g = frame(ctl, surface)
    words = ctl.uistate().get("surface")
    ok = drawn(f) and g == f and words == (surface_words or surface)
    detail = "mark iphone-root.page.%s: %r, %.1f s later %r; the words say %r; %s" % (surface, f, SETTLE_S, g, words, stack_line(ctl, since_ms))
    if not ok:
        detail += "".join("; measure iphone-root.page.%s %s" % (a, measure_words(ctl, a)) for a in also)
    return ok, detail if ok else detail + "; " + evidence(ctl)


def field_above_keyboard(ctl):
    """K20: the search screen's find field takes the focus (`iphone-search.open`): the raised field's bottom stands above the keyboard's top (state row
    `find_field_y` + `find_field_h` <= `keyboard_top`; the search pictures `open` and `offers` drew it behind the keyboard). Read TWICE (lead, 20 Nov):
    once when the keyboard's notice has arrived (the state row has its top and the field is raised), and once K20_REST_S later; the SECOND read is
    judged (the resting screen), both are printed, each with the page's box (`content_y` + `content_h`), the keyboard's height and the device's."""
    leave_welcome(ctl)
    ctl.send("fixture", "reset")
    ctl.click("iphone-search.open")
    end = time.time() + WAIT_S
    st = {}
    while True:
        st = (ctl.rows("iphone-frame.state") or [{}])[0]
        if (st.get("keyboard_top") or 0) > 0 and st.get("find_raised") or time.time() > end or getattr(ctl, "instant", False):
            break
        time.sleep(0.1)
    first = st
    if not getattr(ctl, "instant", False):
        time.sleep(K20_REST_S)
    st = (ctl.rows("iphone-frame.state") or [{}])[0]   # the resting read, always a second read (the stand-in only skips the wait)

    def said(r):
        y, h = r.get("find_field_y") or 0, r.get("find_field_h") or 0
        return "field %.0f to %.0f, keyboard top %.0f (h %r), page %r+%r, device_h %r, foot %r+%r, foot_lift %r" % (
            y, y + h, r.get("keyboard_top") or 0, r.get("keyboard_h"), r.get("content_y"), r.get("content_h"), r.get("device_h"),
            r.get("foot_y"), r.get("foot_h"), r.get("foot_lift"))
    top, y, h = st.get("keyboard_top") or 0, st.get("find_field_y") or 0, st.get("find_field_h") or 0
    words = "find_raised %r, find_focus %r, find_flag %r; on the notice: %s; %.1f s later (judged): %s" % (
        st.get("find_raised"), st.get("find_focus"), st.get("find_flag"), said(first), K20_REST_S, said(st))
    if top <= 0:
        raise RuntimeError("no keyboard frame was seen (keyboard_top 0): a software keyboard is needed; " + words)
    return bool(st.get("find_raised")) and h > 0 and y + h <= top + 0.5, words


def stale_after_pop(ctl):
    """K19: the person's page drawn, the system's screen really goes back, its stale write follows; the page must be drawn again."""
    doors = ("iphone-inbox.back", "iphone-mailboxes.people", ("drawn", "iphone-people"), "iphone-people.list.person.0", ("drawn", "iphone-people.page"),
             ("system-pop-stale",), ("wait", POP_WAIT_S))
    ok, detail = doors_then_page(ctl, doors, "iphone-people.page", surface_words="iphone-people")
    try:
        kind = (ctl.rows("iphone-people.page") or [{}])[0].get("kind")
    except Unreadable as e:
        kind = "refused: %s" % str(e)[:80]
    return ok and kind == "contact", "%s; rows iphone-people.page kind %r (wanted 'contact')" % (detail, kind)


def swipe_inside_window(ctl):
    """K21: a write of the shorter path inside the settle time, after the system's screen really went back: the reconcile draws the mail again."""
    doors = (ROW0, ("drawn", "iphone-thread"), ("system-pop-stale", "100"), ("wait", RECONCILE_WAIT_S))
    ok, detail = doors_then_page(ctl, doors, "iphone-thread")
    st = (ctl.rows("iphone-root.stack") or [{}])[0]
    word = (ctl.rows("iphone-frame.state") or [{}])[0].get("stack_word")
    same = bool(st.get("shown_top")) and st.get("shown_top") == st.get("handed_top") and not st.get("reconcile_faults")
    return ok and same and word == "iphone-thread", "%s; shown top %r, handed top %r, reconcile hands %r, faults %r; stack_word %r" % (
        detail, st.get("shown_top"), st.get("handed_top"), st.get("reconcile_hands"), st.get("reconcile_faults"), word)


def person_page(ctl, settle):
    """K16 / K17: People's person page, then the system's write of the path handed before the last one (the person's page dropped)."""
    doors = ["iphone-inbox.back", "iphone-mailboxes.people", ("drawn", "iphone-people"), "iphone-people.list.person.0", ("drawn", "iphone-people.page")]
    doors += [("wait", SETTLE_WAIT_S)] if settle else []
    doors += [("system-previous",)]
    want_mark, want_kind = ("iphone-people", "list") if settle else ("iphone-people.page", "contact")
    ok, detail = doors_then_page(ctl, tuple(doors), want_mark, surface_words="iphone-people")
    try:
        kind = (ctl.rows("iphone-people.page") or [{}])[0].get("kind")
    except Unreadable as e:
        kind = "refused: %s" % str(e)[:80]
    return ok and kind == want_kind, "%s; rows iphone-people.page kind %r (wanted %r)" % (detail, kind, want_kind)


def cases(ctl, udid=None):
    out = []

    def case(cid, fn):
        try:
            ok, detail = fn()
            out.append((cid, "PASS" if ok else "FAIL", detail))
        except Unreadable as e:
            out.append((cid, "FAIL", "the app refused: %s" % e))
        except RuntimeError as e:
            out.append((cid, "NOT JUDGED", "the appearance could not be switched: %s" % e))
    case(CASES[0], lambda: doors_then_page(ctl, DOORS, SURFACE))
    case(CASES[1], lambda: doors_then_page(ctl, DOORS, SURFACE))
    case(CASES[2], lambda: doors_then_page(ctl, ADD_DOORS, ADD_SURFACE))
    case(CASES[3], lambda: doors_then_page(ctl, ADD_DOORS, ADD_SURFACE, GAP_S))
    case(CASES[4], lambda: doors_then_page(ctl, NOTES_DOORS, NOTES_SURFACE))
    case(CASES[7], lambda: doors_then_page(ctl, (ROW0,), "iphone-thread", also=("iphone-inbox",)))   # is the inbox's page still live after the push?
    case(CASES[8], lambda: doors_then_page(ctl, ("iphone-inbox.back", SMART), "iphone-inbox"))
    case(CASES[9], lambda: doors_then_page(ctl, ("iphone-inbox.back", "iphone-mailboxes.all", ROW0), "iphone-thread"))
    case(CASES[10], lambda: doors_then_page(ctl, ("iphone-inbox.back", "iphone-mailboxes.settings", ("drawn", "iphone-settings"),
                                                  PREVIEW + ".preview.open"), PREVIEW))
    case(CASES[11], lambda: doors_then_page(ctl, PEOPLE_DOORS, "iphone-thread"))
    case(CASES[12], lambda: doors_then_page(ctl, (ROW0, ("system-back",)), "iphone-thread"))
    case(CASES[13], lambda: doors_then_page(ctl, (ROW0, ("drawn", "iphone-thread"), ("wait", SETTLE_WAIT_S), ("system-back",)), "iphone-inbox"))
    case(CASES[14], lambda: person_page(ctl, settle=False))
    case(CASES[15], lambda: person_page(ctl, settle=True))
    case(CASES[17], lambda: stale_after_pop(ctl))
    case(CASES[19], lambda: swipe_inside_window(ctl))
    case(CASES[18], lambda: field_above_keyboard(ctl))
    case(CASES[16], lambda: doors_then_page(ctl, ("iphone-inbox.back", "iphone-mailboxes.people", ("drawn", "iphone-people"), ("reset",), ("system-empty",)),
                                            "iphone-inbox"))
    if not udid:
        why = "RIG_UDID is not set: the phone's appearance is switched with `xcrun simctl ui <udid> appearance` (the socket's theme verb is Mac only)"
        out += [(CASES[5], "NOT JUDGED", why), (CASES[6], "NOT JUDGED", why)]
    else:
        start = None
        try:
            start = APPEARANCE["get"](udid)
            other = "light" if start == "dark" else "dark"
            case(CASES[5], lambda: doors_then_page(ctl, DOORS, SURFACE, before=lambda: APPEARANCE["set"](udid, other)))
            case(CASES[6], lambda: doors_then_page(ctl, NOTES_DOORS, NOTES_SURFACE, before=lambda: APPEARANCE["set"](udid, start)))
        except RuntimeError as e:
            done = {c for c, _, _ in out}
            out += [(c, "NOT JUDGED", "the appearance could not be read: %s" % e) for c in CASES[5:] if c not in done]
        finally:
            if start in ("light", "dark"):
                try:
                    APPEARANCE["set"](udid, start)
                except RuntimeError as e:
                    out.append(("appearance-restored", "FAIL", "the device's appearance was not put back to %s: %s" % (start, e)))
    try:
        ctl.send("fixture", "reset")
    except Unreadable:
        pass
    return out


def report(rows):
    for cid, verdict, detail in rows:
        print("%s %s: %s" % (verdict, cid, detail))
    failed = sum(v == "FAIL" for _, v, _ in rows)
    nj = sum(v == "NOT JUDGED" for _, v, _ in rows)
    print("%d checks, %d failed, %d not judged" % (len(rows), failed, nj))
    return 1 if failed or nj else 0


# ------------------------------------------------------------------ the stand-in: the router, the stack, the system, the device's appearance
class StandIn:
    """The router takes each door at once and the stack is given the path after the render pass (PhoneStackPace.follow, at each read here).
    Broken copies, each a real way the 14b symptom can come back:
      page-never-drawn      a push resolves no destination: no mark, the screen stays blank (the 14b picture)
      route-taken-back      the system writes back the path without the new route and the router takes it: the words go back
      row-inert             Settings' Decisions row does nothing
      blank-after-theme     the pushes made right after an appearance change resolve no destination (the 14b dark Notes picture)"""
    instant = True

    def __init__(self, mut=None):
        self.mut, self.theme, self.theme_moved = mut, "light", False
        self.reset()

    def reset(self):
        self.routes, self.shown, self.blank, self.log = ["inbox"], ["inbox"], set(), []
        self.searching = False
        self.created = True   # the shown path is the one the stack was created with (no write has given it since)
        self.theme_moved = False

    def _note(self, act, path):
        self.log.append({"at_ms": int(time.time() * 1000), "act": act, "path": list(path)})

    def _give(self):
        target = list(self.routes)
        if target == self.shown:
            return
        if getattr(self, "stuck", None) == target:   # K19's broken copy: after a dropped write nothing hands the router's path again
            return
        added = target[len(self.shown):] if target[:len(self.shown)] == self.shown else []
        if added and (self.mut == "page-never-drawn" or (self.mut == "blank-after-theme" and self.theme_moved)):
            self.blank.update(added)
        if added and self.mut == "created-path-push" and self.created:   # kind 1: the first push onto the path the stack was created with
            self.blank.update(added)
        if added and self.mut == "inbox-page-blocks" and target[:1] == ["inbox"] and len(target) > 1:   # kind 1 read as the inbox's page
            self.blank.update(added)
        self.created = False
        self.prev_shown, self.settled = list(self.shown), False   # the path handed before, and the settle time running
        self.shown = target
        self._note("pushed" if added else "given", target)
        if added and getattr(self, "stale_next", False):
            self.stale_next = False
            if self.mut == "older-taken":   # the stack before round 16u: the older path taken as a Back
                self.routes = self.shown = target[:len(target) - len(added)]
                self._note("system-took", self.shown)
            else:
                self._note("system-stale", target[:len(target) - len(added)])
        if added and self.mut == "route-taken-back":
            self.shown = self.routes = target[:-1]
            self._note("system-took", self.shown)

    def set_appearance(self, mode):
        self.theme, self.theme_moved = mode, True
        return mode

    def send(self, verb, *args):
        if verb == "fixture" and args[0] == "reset":
            old = list(self.shown)
            self.reset()
            if old != ["inbox"]:   # K18: a reset from a moved stack is a hand like any other ([people] -> [inbox]); the settle time runs
                self.prev_shown, self.settled = old, False
                self._note("given", ["inbox"])
            return {"ok": True}
        if verb == "stack" and args[:1] == ("system-pop-stale",):   # the system's screen really goes back, then its stale write is dropped
            self._give()
            prev = list(getattr(self, "prev_shown", []))
            self.shown = prev
            self._note("system-stale", prev)
            if self.mut == "no-resync":
                self.stuck = list(self.routes)
            return {"ok": True, "path": prev}
        if verb == "stack" and args[:1] in (("system-back",), ("system-previous",), ("system-empty",)):   # PhoneStackPace: the system's write, played
            self._give()
            if self.mut == "back-lost":   # the write dropped: the router never pops
                return {"ok": True, "path": []}
            prev = list(getattr(self, "prev_shown", []))
            back = self.shown[:-1] if args[0] == "system-back" else ([] if args[0] == "system-empty" else prev)
            # the stale copy: the path handed before the last one OR a shorter piece of it (round 16ab: the replace's empty write); the broken copy
            # reset-empty-taken keeps b726c0132's equality, so the empty write after a reset from People is taken
            older = back == prev if self.mut == "reset-empty-taken" else (hasattr(self, "prev_shown") and back == prev[:len(back)])
            stale = older and not getattr(self, "settled", False)
            if stale and self.mut != "no-settle-rule":   # within the settle time: the stack's own stale copy, dropped
                self._note("system-stale", back)
                return {"ok": True, "path": back}
            self._note("system-took", back)
            self.routes = self.shown = back
            return {"ok": True, "path": back}
        raise Unreadable("%s %s not modelled" % (verb, args))

    def click(self, ax):
        if self.mut == "body-misses-shown":
            self._give()   # round 19's stack: the path given is the one of the PREVIOUS redraw, a lone push is never given
        if ax == "iphone-inbox.back":
            self.routes = []
        elif ax == "iphone-mailboxes.settings":
            self.routes = ["iphone-settings"]
        elif ax == "iphone-settings.row.decisions":
            if self.mut == "row-inert":
                raise Unreadable("click ('%s',): %s did nothing" % (ax, ax))
            self.routes = ["iphone-settings", SURFACE]
        elif ax == "iphone-mailboxes.add-account":
            self.routes = [ADD_SURFACE]
        elif ax == "iphone-mailboxes.notes":
            self.routes = [NOTES_SURFACE]
        elif ax in ("iphone-mailboxes.chip.more", "iphone-notes.tab.due"):   # a mode of Mailboxes; a tab of Notes: no push
            pass
        elif ax == ROW0 and self.routes == ["inbox"]:
            self.routes = ["inbox", "iphone-thread"]
        elif ax == "iphone-search.open":   # K20: the search screen, its field focused (the keyboard up)
            self.searching = True
        elif ax == "iphone-mailboxes.all":
            self.routes = ["inbox"]
        elif ax == PREVIEW + ".preview.open":
            self.routes = self.routes + [PREVIEW]
        elif ax == "iphone-mailboxes.people":
            self.routes = ["iphone-people"]
        elif ax == "iphone-people.list.person.0":
            self.routes = ["iphone-people", "iphone-people.page"]
        elif ax == "iphone-people.contact.messages.0":
            self.routes = self.routes + ["iphone-thread"]
        elif ax == SMART:
            self.routes = ["inbox"]
            if self.mut != "echo-taken":
                self.stale_next = True   # kind 2: after this push the system writes back the path it had, before the new screen appeared
            if self.mut == "echo-taken":   # round 19: the stack writes back the path it was handed (Mailboxes) and the write is taken as a Back
                self._give()
                self.routes = self.shown = []
                self._note("system-took", [])
        if self.mut != "body-misses-shown":
            self._give()
        return {"ok": True}

    def measure(self, ax):
        if self.mut != "body-misses-shown":
            self._give()
        top = self.shown[-1] if self.shown else None
        name = "iphone-inbox" if top == "inbox" else top   # the route .inbox draws the surface iphone-inbox
        if ax == "iphone-root.page." + str(name) and top not in self.blank:
            return {"frame": {"x": 0.0, "y": 0.0, "w": 402.0, "h": 874.0}}
        raise Unreadable("measure ('%s',): no measurement at %s" % (ax, ax))

    def uistate(self):
        if self.mut != "body-misses-shown":
            self._give()
        top = self.routes[-1] if self.routes else "iphone-mailboxes"
        if top.endswith(".page"):   # a page's words are its owner screen's
            top = top[:-len(".page")]
        return {"surface": "iphone-inbox" if top == "inbox" else top}

    def rows(self, ax):
        if ax == "iphone-people.page":   # People's own row: kind contact while its page is on the path, list while People is on top
            top = self.routes[-1] if self.routes else None
            return [{"kind": "contact" if top == "iphone-people.page" else ("list" if top == "iphone-people" else "closed")}]
        if ax == "iphone-root.stack":
            return [{"router": list(self.routes), "shown": list(self.shown), "log": list(self.log),
                     "shown_top": self.shown[-1] if self.shown else "", "handed_top": self.routes[-1] if self.routes else "", "reconcile_faults": 0}]
        if ax == "iphone-frame.state":   # K20: the raised find field and the keyboard's top
            if not getattr(self, "searching", False):
                return [{"find_raised": False, "keyboard_top": 0, "stack_word": self.uistate()["surface"]}]
            self.reads = getattr(self, "reads", 0) + 1
            y = 820.0 if self.mut == "field-under-keyboard" else 584.0
            if self.mut == "settles-late":   # under the keyboard on the notice, on it at rest: K20 judges the resting read, so green
                y = 820.0 if self.reads == 1 else 584.0
            if self.mut == "wrong-at-rest":  # right on the notice, under the keyboard at rest: red
                y = 584.0 if self.reads == 1 else 820.0
            return [{"find_raised": True, "find_focus": True, "find_flag": True, "find_field_y": y, "find_field_h": 56.0, "keyboard_top": 650.0}]
        raise Unreadable("rows ('%s',): no rows at %s" % (ax, ax))


MUTANTS = {   # name: the cases it must turn red
    "page-never-drawn": ("K1 two-pushes-no-wait", "K5 notes-due-no-wait"),
    "route-taken-back": ("K3 add-key-no-wait", "K4 add-key-with-waits"),
    "row-inert": ("K1 two-pushes-no-wait",),
    "blank-after-theme": ("K6 decisions-after-theme", "K7 notes-due-after-theme"),
    "body-misses-shown": ("K8 lone-push-from-the-inbox",),
    "back-lost": ("K15 system-back-after-settle", "K17 previous-after-settle"),
    "no-settle-rule": ("K14 system-back-within-settle", "K16 stale-copy-keeps-person", "K18 reset-from-a-part"),
    "reset-empty-taken": ("K18 reset-from-a-part",),
    "no-resync": ("K19 stale-after-a-real-pop", "K21 swipe-back-inside-the-window"),
    "field-under-keyboard": ("K20 find-field-above-keyboard",),
    "wrong-at-rest": ("K20 find-field-above-keyboard",),
    "echo-taken": ("K9 smart-line-opens-inbox",),
    "created-path-push": ("K8 lone-push-from-the-inbox",),
    "older-taken": ("K9 smart-line-opens-inbox",),
    "inbox-page-blocks": ("K8 lone-push-from-the-inbox",),
}


def selftest():
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)

    def run(mut=None, udid="STANDIN"):
        s = StandIn(mut)
        saved = dict(APPEARANCE)
        APPEARANCE["get"] = lambda u: s.theme
        APPEARANCE["set"] = lambda u, mode: s.set_appearance(mode)
        try:
            return cases(s, udid), s
        finally:
            APPEARANCE.update(saved)
    clean, s = run()
    ok("the clean stand-in is green on every case (%s)" % [(c, d) for c, v, d in clean if v != "PASS"], all(v == "PASS" for _, v, _ in clean))
    ok("the appearance is put back after K7 (%s)" % s.theme, s.theme == "light")
    k1 = {c: d for c, _, d in clean}.get(CASES[0], "")
    print("    " + k1[k1.find("stack:"):])
    for mut, want in MUTANTS.items():
        got = {c: (v, d) for c, v, d in run(mut)[0]}
        red = [c for c in want if got.get(c, ("",))[0] == "FAIL"]
        ok("broken copy %s turns %s red (%s)" % (mut, ", ".join(want), got.get(want[0], ("", ""))[1][:160]), len(red) == len(want))
    late = {c: v for c, v, _ in run("settles-late")[0]}
    ok("K20 judges the resting read: a field under the keyboard only on the notice, on it 0.5 s later, is green (%s)" % late.get(CASES[18]),
       late.get(CASES[18]) == "PASS")
    gone = {c: v for c, v, _ in run(udid=None)[0]}
    ok("without RIG_UDID, K6 and K7 are NOT JUDGED with the reason", gone.get(CASES[5]) == "NOT JUDGED" and gone.get(CASES[6]) == "NOT JUDGED")
    took = {c: d for c, _, d in run("route-taken-back")[0]}.get(CASES[2], "")
    ok("a write the system made is printed with its path (%s)" % took[took.find("stack:"):], "1 system write(s) taken [[]]" in took)
    got = {c: v for c, v, _ in run("created-path-push")[0]}
    ok("kind 1 on the stand-in: K8 red and K10 green, so K10 separates the path the stack was created with (K8 %s, K10 %s)" % (
        got.get(CASES[7]), got.get(CASES[9])), got.get(CASES[7]) == "FAIL" and got.get(CASES[9]) == "PASS")
    got = {c: v for c, v, _ in run("inbox-page-blocks")[0]}
    ok("kind 1 read as the inbox's page on the stand-in: K8 red, K12 and K13 green (K8 %s, K12 %s, K13 %s)" % (
        got.get(CASES[7]), got.get(CASES[10]), got.get(CASES[11])),
       got.get(CASES[7]) == "FAIL" and got.get(CASES[10]) == "PASS" and got.get(CASES[11]) == "PASS")
    src = source_cases()
    ok("S1 to S6 are green on this tree (%s)" % [d for _, _, d in src], all(v == "PASS" for _, v, _ in src))
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix="stackpace-")
    try:
        broken = os.path.join(d, "PhoneRootStack.swift")
        text = open(ROOT_STACK, encoding="utf-8").read()
        assert "get: { pace.hand(target) }" in text, "selftest bug: the binding line moved"
        pace_src = open(os.path.join(os.path.dirname(ROOT_STACK), "PhoneStackPace.swift"), encoding="utf-8").read()
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src)
        open(os.path.join(d, "PhoneStackPath.swift"), "w", encoding="utf-8").write(
            open(os.path.join(os.path.dirname(ROOT_STACK), "PhoneStackPath.swift"), encoding="utf-8").read())
        rec_src = open(os.path.join(os.path.dirname(ROOT_STACK), "PhoneStackReconcile.swift"), encoding="utf-8").read()
        open(os.path.join(d, "PhoneStackReconcile.swift"), "w", encoding="utf-8").write(rec_src)
        open(broken, "w", encoding="utf-8").write(text.replace("get: { pace.hand(target) }", "get: { pace.path(target) }"))
        got = source_cases(broken)
        ok("S1 is red on a copy whose binding reads pace.path inside get (round 19's line)", got[0][1] == "FAIL")
        open(broken, "w", encoding="utf-8").write(text)
        assert "if let h = handed, items == h" in pace_src, "selftest bug: the echo line moved"
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace(
            '        if let h = handed, items == h { note("system-echo", items); return }\n', ""))
        got = source_cases(broken)
        ok("S2 is red on a copy without the echo rule", got[1][1] == "FAIL")
        stale_line = '        if let p = previous, Self.isPrefix(items, of: p), !acked || withinSettle { note("system-stale", items); PhoneStackReconcile.shared.dropped(self, sinceHandMs: sinceHandMs); return }\n'
        assert stale_line in pace_src, "selftest bug: the stale line moved"
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace(stale_line, ""))
        got = source_cases(broken)
        ok("S3 is red on a copy without the older-path rule", got[2][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src)
        spath_src = open(os.path.join(os.path.dirname(ROOT_STACK), "PhoneStackPath.swift"), encoding="utf-8").read()
        assert "tokens.append(next); next += 1" in spath_src, "selftest bug: the token line moved"
        open(os.path.join(d, "PhoneStackPath.swift"), "w", encoding="utf-8").write(spath_src.replace("tokens.append(next); next += 1", "tokens.append(0)"))
        got = source_cases(broken)
        ok("S4 is red on a copy whose pushes all get the token 0 (two pushes of one route equal)", got[7][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPath.swift"), "w", encoding="utf-8").write(spath_src)
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace("!acked || withinSettle", "!acked"))
        got = source_cases(broken)
        ok("S5 is red on a copy whose stale rule ends at the appearance (no settle time)", got[3][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace(stale_line, stale_line.replace("Self.isPrefix(items, of: p)", "items == p")))
        got = source_cases(broken)
        ok("S3 is red on a copy whose stale rule takes only the exact older path (b726c0132: the reset's empty write let through)", got[2][1] == "FAIL")
        behind_line = '        if let h = handed, Self.routes(h) != PhoneCover.stacked(router.nav.path).map(PhoneThreadInPlace.stackForm) { note("system-behind", items); PhoneStackReconcile.shared.dropped(self, sinceHandMs: sinceHandMs); return }\n'
        assert behind_line in pace_src, "selftest bug: the behind line moved"
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace(behind_line, ""))
        got = source_cases(broken)
        ok("S6 is red on a copy without the behind rule", got[4][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace(behind_line, behind_line.replace("PhoneCover.stacked(router.nav.path)", "router.nav.path")))
        got = source_cases(broken)
        ok("S6 is red on a copy whose behind rule reads the router's path with the reply's cover on top (every write dropped while the reply is up)", got[4][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src)
        open(broken, "w", encoding="utf-8").write(text.replace("let _ = (pace.resync, pace.testRedraw)", "let _ = pace.testRedraw"))
        got = source_cases(broken)
        ok("S7 is red on a copy whose body does not read the resync", got[5][1] == "FAIL")
        open(broken, "w", encoding="utf-8").write(text)
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace(
            "note(\"system-stale\", items); PhoneStackReconcile.shared.dropped(self, sinceHandMs: sinceHandMs); return }", "note(\"system-stale\", items); return }"))
        got = source_cases(broken)
        ok("S7 is red on a copy whose stale drop arms no reconcile (merge 22's form: the inbox under the mail's keys)", got[5][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace(
            "note(\"system-stale\", items); PhoneStackReconcile.shared.dropped(self, sinceHandMs: sinceHandMs); return }",
            "note(\"system-stale\", items); resync &+= 1; return }"))
        got = source_cases(broken)
        ok("S7 is red on a copy that hands at the drop itself (trial22c's resyncOnDrop)", got[5][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src)
        open(os.path.join(d, "PhoneStackReconcile.swift"), "w", encoding="utf-8").write(rec_src.replace(
            "        if second {\n            faults &+= 1\n            armed = false\n            pace.noteReconcile(\"reconcile-fault\")\n            return\n        }\n", ""))
        got = source_cases(broken)
        ok("S7 is red on a copy that hands again on a second difference (a loop, no fault line)", got[5][1] == "FAIL")
        open(os.path.join(d, "PhoneStackReconcile.swift"), "w", encoding="utf-8").write(rec_src)
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace("static let logCap = 400", "static let logCap = 30", 1))
        got = source_cases(broken)
        ok("S8 is red on a copy whose test record keeps 30 moves", got[6][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace("let items = Array(now.prefix(max(0, depth - 1)))", "let items = now", 1))
        got = source_cases(broken)
        ok("S9 is red on a copy whose completed pop keeps the path it had (join34's f6: the frame left on the list)", got[8][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src.replace("        if fingerPop {\n", "        if false {\n", 1))
        got = source_cases(broken)
        ok("S9 is red on a copy that drops a finger's pop as stale (0c64ab835's s6)", got[8][1] == "FAIL")
        open(os.path.join(d, "PhoneStackPace.swift"), "w", encoding="utf-8").write(pace_src)
    finally:
        shutil.rmtree(d)
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    udid = os.environ.get("RIG_UDID", "").strip() or None
    src = source_cases()
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        sys.exit(report(src + [(cid, "NOT JUDGED", str(e)) for cid in CASES]))
    try:
        sys.exit(report(src + cases(c, udid)))
    finally:
        c.close()
