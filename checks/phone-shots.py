#!/usr/bin/env python3
"""phone-shots: a picture of each iPhone screen in its states, light and dark, from the iPhone app on the simulator, one local page. No window.

Run (the lead; the hidden phone rig, test engine; never against a real phone):
  WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh "$IPHONE_APP" -- python3 checks/phone-shots.py <outdir>
  python3 checks/phone-shots.py --selftest         (a fake socket and a fake xcrun, no app, no simulator)
  python3 checks/phone-shots.py --rejudge <folder>  (judges pictures already taken, by file name <screen>-<state>-<theme>.png: size is not read, blank and words are; no simulator, exit 1 on any FAIL or NOT JUDGED)
Options: --screens a,b   only the states of these screens (default all)    --list    print every state and its steps, no socket, exit 0
         --live-space WxH  send the socket verb `layout.space WxH` once before the first state (the app changes its space live), then crop to it

The space (docs/lanes/rig.md): when RIG_SPACE=WxH is set (the rig passed `--layout-space WxH` to the app), each picture is cropped to W x H points times the
device scale, centred on the device screen (RIG_SPACE_AT=X,Y: the top-left corner in points), BEFORE the still-screen, blank and words rules read it. A space
larger than the device screen cannot be cropped: NOT JUDGED naming both sizes, never a silent full-size picture.

States: the 11 built-in ones below (a screen of a part that has its own file is pictured once: the built-in line carries that part's words), plus the states of every file checks/phone-shots.d/*.json (override: WHOOSH_SHOTS_DIR), one file per lane. A file is a JSON
list (or {"states": [...]}) of {"screen", "state", "caption", "steps", "want", "must", "absent"}; steps are ["click", id], ["fixture", word, ...] ["type", text] (the socket's `type` verb: the text goes to the focused field) or ["wait", id] (reads `rows <id>` until the app answers, up to SURFACE_WAIT_S and SURFACE_MIN_READS reads, then FAIL naming the id; it never clicks). A state may carry "welcome": true (it starts from a fresh welcome: the runner does not leave it, and neither WELCOME_WORDS nor the Mac first-start words are held against its picture; its own steps (a test door such as `iphone-welcome.test-restart`) bring the welcome back; the screen it ends on is judged as for any state). A state may carry "first": true (a screen that never stands still, such as a countdown: it is judged once its screen has ARRIVED, that is two pictures in a row that differ by at most FIRST_DIFF_PCT, never on a page still sliding in). A state may carry "empty": true (a true empty state drawn on purpose: the blank-screen rule does not fail it, its `must` words still must be read). A state
with no `must` word or no `absent` word, a duplicate, or a file that does not parse is REFUSED at load (exit 2): a state is never pictured unjudged.

It runs INSIDE the rig command: the socket folder is $WHOOSH_SOCKET_DIR (the rig exports it), the device is $RIG_UDID. It opens no window: the pictures are
`xcrun simctl io "$RIG_UDID" screenshot <file>` (a PNG of the device screen, no Simulator.app) and the theme is `xcrun simctl ui "$RIG_UDID" appearance
light|dark` (a simctl call, no window). The socket's own `shot` verb is not used: it is refused on iOS (Sources/App/WindowShot.swift:90-92).

Writes <outdir>/index.html and <outdir>/pics/<screen>-<state>-<theme>.png. One line per picture: PASS / FAIL / NOT JUDGED, then the totals line
'<n> checks, <f> failed, <u> not judged'; exit 1 when f > 0 or u > 0. A picture PASSES when the screen the state names was reached (uistate surface),
the PNG exists and has the size of the geometry file times its density (docs/design/geometry/iphone-inbox.json: 402x874 at 3 = 1206x2622). A state whose
step the app refused is NOT JUDGED naming the step (its picture is still taken); the wrong screen or the wrong size is FAIL. A BLANK picture is FAIL: one
flat colour on FLAT_MAX_PCT or more of its surface (owner 18 Nov 2026; 13 of 20 pictures were a blank
screen with SwiftUI's yellow mark and read PASS, because only the screen's name and the size were read). Measured: a drawn screen is at most 84 % one
colour (the set of 12 Nov 19:32), a blank or half-drawn one 91 % or more (the set of 18 Nov 18:37). That no row is clipped is still read by a person
from index.html: a number cannot say it.

States are driven only through verbs the app serves on the phone (click, fixture) and ids that the phone checks use (checks/settingsphone-check.py:179-263,
checks/threadphone-check.py:115-216, checks/palettephone-check.py, checks/inboxphone-check.py:52). The Labels screen is reached by iphone-inbox.back then iphone-mailboxes.labels (InboxPhoneFeature.swift:45). The welcome accounts have no door id: not pictured, not invented.
"""
import hashlib
import html
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable      # noqa: E402
from lib import phonestart                              # noqa: E402

GEO = os.path.join(ROOT, "docs", "design", "geometry", "iphone-inbox.json")
SHOTS_DIR = os.environ.get("WHOOSH_SHOTS_DIR") or os.path.join(ROOT, "checks", "phone-shots.d")
THEMES = ("light", "dark")
XCRUN_LIMIT_S = 60
FLAT_MAX_PCT = 90.0       # a picture with one colour on this share of its surface, or more, is a blank screen (see the docstring for the measures)
_now, _sleep = time.time, time.sleep   # the still check's clock; the self-test swaps in its own (a count of looks, not the load of the Mac)
STILL_STEP_S = 0.3        # the pause between two pictures of the same screen, to see whether it still moves
STILL_CEILING_S = 6.0     # a screen is NOT JUDGED only after this many seconds AND STILL_MIN_SHOTS pictures without two equal in a row
STILL_MIN_SHOTS = 6       # the fewest pictures a screen must fail to stand still over before it is NOT JUDGED (a picture can take 3 s under load)
STILL_HARD_S = 120.0      # the hard limit in seconds: past it the screen is NOT JUDGED whatever the number of pictures
FIRST_DIFF_PCT = 4.0       # a "first" state: its screen has arrived when two pictures in a row differ by at most this share (a countdown ring moves a little, a page sliding in moves a lot)
STILL_DIFF_PCT = 0.3      # two pictures are equal when at most this share of the pixels below the status bar band differ (a blinking caret)
STATUS_BAND_PCT = 8.0     # the top share of the picture (the clock, the island) that is left out when two pictures are compared
WELCOME_WORDS = ["Scan the code", "Add your mail"]   # the welcome screen, absent on every state: the screen the phone shows when it has not left the welcome
MAC_FIRST_START_WORDS = ["Step 1 of 10", "never leaves this Mac"]   # the Mac first-start card (Sources/Features/FirstStart/FirstStartWords.swift), absent on every phone picture: a phone picture of the Mac's card is the wrong app
NOT_ON_A_PHONE_PICTURE = WELCOME_WORDS + MAC_FIRST_START_WORDS
OCR_SRC = os.path.join(ROOT, "checks", "lib", "ocr.swift")
OCR_COMPILE_S = 240       # the limit for compiling the text tool, once
SURFACE_WAIT_S = 6.0     # a sheet shows a moment after its door, and `fixture reset` leaves the surface at another word for a moment (phone4)
SURFACE_MIN_READS = 5    # ... but a wait ends only after this many reads of the screen's name too (a read takes seconds under load): seconds AND work done

# (screen, state, caption, steps, surface the state must reach, must, absent).  A step is ("click", ax) or ("fixture", word, ...).  Every state starts from
# `fixture reset` and the inbox (the app launches on it, PhoneRoutes.swift), then runs its steps.  must: at least one of these is read on the picture;
# absent: none of these is read (they are the words of the screens this one is mistaken for: the Mailboxes screen itself carries Settings, Labels, Accounts).
# "proven" = read on a real picture of this screen (shots-fixtures/true); "unproven" = from the source only, to be proven on the live round.
BUILTIN_STATES = [
    # proven (inbox list light and dark): the tab "Primary" and the foot bar "Search" (InboxPhoneState); "Needs Reply" is not used: the Labels screen has it too; absent words are Mailboxes and Settings words
    ("iphone-inbox", "list", "9 The inbox list, the fixture mail with account marks", [], "iphone-inbox",
     ["Primary", "Search"], ["Unified", "Appearance", "Subject"]),
    # round 2 of the mailboxes part (docs/lanes/mailboxes.md section 5 and "Round 2"): screen 16 has a LABELS card, so "Needs Reply" is no longer absent; the old Accounts card is gone
    ("iphone-mailboxes", "home", "Mailboxes, reached by the inbox Back door", [("click", "iphone-inbox.back")], "iphone-mailboxes",
     ["Mailboxes", "All inboxes", "Smart folders"], ["Unified", "Appearance", "Show 2 selected", "Outbox"]),
    # the home lists the groups of screen 52 (SettingsPhoneItems.swift); Appearance and Language moved into General (docs/lanes/settings.md Round 5)
    ("iphone-settings", "home", "Settings home", [("click", "iphone-inbox.back"), ("click", "iphone-mailboxes.settings")], "iphone-settings",
     ["Accounts", "Notifications", "Swipes", "Devices", "General", "About"], ["Unified", "Appearance", "Language"]),
    # unproven: the Sync page lines (SettingsPhoneSync.swift:38-47, SettingsPhoneWords syncOwn)
    ("iphone-settings", "sync-ok", "Settings, Sync healthy", [("fixture", "sync", "ok"), ("click", "iphone-inbox.back"), ("click", "iphone-mailboxes.settings"), ("click", "iphone-settings.row.sync")], "iphone-settings",
     ["In sync with", "Last sync", "Sync now", "Latest change wins"], ["Unified", "Appearance", "Language"]),
    # unproven: the failing line, its reason line and Retry (SettingsPhoneSyncPage.swift:39)
    ("iphone-settings", "sync-broken", "Settings, Sync broken, with its reason and Retry", [("fixture", "sync", "broken"), ("click", "iphone-inbox.back"), ("click", "iphone-mailboxes.settings"), ("click", "iphone-settings.row.sync")], "iphone-settings",
     ["Not in sync with", "Sync now", "The last sync did not finish"], ["Unified", "Appearance", "Language"]),
    # the open mail: "Why here?" is the word only it holds. The two folded earlier mails of msg-01's thread show their first words on the phone (root/frame 4748e561f: "Could you quote 12,000 units…", "Thanks Assem. Our estimator is on it…"; docs/design/fixtures/mac-main-sample.json open_thread.messages[].first_line), no longer "Not downloaded yet"; "Reply" is not used: the composer, the inbox tab "Needs Reply" carry it; the composer words are absent
    ("iphone-thread", "open", "23 The open mail, opened from the first inbox row", [("click", "iphone-inbox.list.row.0")], "iphone-thread",
     ["Why here?"], ["Archive", "Mailboxes", "Compose", "Primary"]),
    # unproven: the rows of More (docs/lanes/openmail.md section 6 and rounds 2 and 3); the bar is the frame's, More is its field key
    ("iphone-thread", "more-menu", "28 The open mail's More menu", [("click", "iphone-inbox.list.row.0"), ("click", "iphone-thread.key.field-key")], "iphone-thread",
     ["Mark unread", "Snooze", "Note", "Pin", "Unpin", "Reply all", "Forward", "Junk", "Block sender"], ["Mailboxes", "Compose"]),   # 23 Nov: drawing 28 draws "Original colours" (boards/iphone-screens-s1/g2.mjs, screen 28) and the part's own entry dropped it; the Duo run reads this line
    # the reply is its own full screen (docs/lanes/reply.md section 6, screen 33); the composer gets its picture through the new-message door (checks/phone-shots.d/newmessage.json)
    ("iphone-reply", "open", "33 The reply screen, opened from a thread's reply door", [("click", "iphone-inbox.list.row.0"), ("click", "iphone-thread.reply"), ("wait", "iphone-reply.dictate"), ("click", "iphone-reply.body"), ("type", "Thanks Karen. 12,000 units works for us, with delivery in week 4. Can you hold the press slot until Tuesday?")], "iphone-reply",
     ["Draft kept", "Thanks Karen"], ["Quick reply", "Mailboxes", "Not sent", "Primary"]),
    # unproven: PalettePhoneWords placeholder, headers
    ("iphone-palette", "open", "The command palette sheet", [("click", "iphone-palette.open")], "iphone-palette",
     ["Find a command", "Suggested", "Commands", "Go to"], ["Subject", "Unified", "Primary"]),
    # screen 18 (docs/lanes/search.md section 7): the idle list; absent are the words the old results screen had
    ("iphone-search", "open", "18 The search, idle: recent searches, smart folders, people", [("click", "iphone-search.open")], "iphone-search",
     ["Recent", "Smart folders", "People", "Search or type a command"], ["Results", "Top results", "Primary"]),
    # screen 44 (docs/lanes/labels.md section 5 and "Round 2"): the label names are the fixture's; no Smart folders and no People section any more
    ("iphone-labels-contacts", "home", "44 Labels, reached from Mailboxes", [("click", "iphone-inbox.back"), ("click", "iphone-mailboxes.labels")], "iphone-labels-contacts",
     ["Promotions", "Social", "Yours", "Tabs"], ["Smart folders", "People", "Entry filter"]),
]


# On the REAL closed Duo (DUO_DISPLAY set by the wrapper) the phone's own doors are not drawn: the column draws the keys. The phone id and the key that stands in for it
# (checks/phone-shots.d: a click on the left is moved to the right on a Duo; a state needing more says so in its "duo" field).
DUO_IDS = {"iphone-inbox.back": "iphone-inbox.key.way-out", "iphone-search.save": "iphone-search.key.tools.1"}


def duo_on():
    return bool(os.environ.get("DUO_DISPLAY", "").strip())


def load_states(folder, taken=(), replace_builtin=False):
    """(states, errors) from every *.json of a folder (one file per lane). A bad state is an error naming file and state, never a skipped or unjudged one."""
    states, errors = [], []
    seen = set() if replace_builtin else set((s[0], s[1]) for s in taken)
    if not os.path.isdir(folder):
        return states, errors
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".json"):
            continue
        fp = os.path.join(folder, name)
        try:
            with open(fp, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            errors.append("%s: cannot be read as JSON: %s" % (name, e))
            continue
        items = data.get("states") if isinstance(data, dict) else data
        if not isinstance(items, list) or not items:
            errors.append("%s: no list of states" % name)
            continue
        for i, it in enumerate(items):
            who = "%s #%d" % (name, i + 1)
            if not isinstance(it, dict):
                errors.append("%s: a state is an object" % who); continue
            if duo_on() and isinstance(it.get("duo"), dict):
                it = dict(it, **it["duo"])      # the closed Duo's own words, steps or drawing for this state ("duo" in the entry)
            if duo_on() and isinstance(it.get("steps"), list):
                it = dict(it, steps=[[st[0], DUO_IDS.get(st[1], st[1])] + list(st[2:]) if isinstance(st, list) and st[:1] in (["click"], ["wait"]) and len(st) >= 2 else st for st in it["steps"]])
            screen, state, want = it.get("screen"), it.get("state"), it.get("want")
            who = "%s %s/%s" % (name, screen, state)
            if not (isinstance(screen, str) and re.match(r"^iphone-[a-z0-9]+(-[a-z0-9]+)*$", screen) and isinstance(state, str) and re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", state)):
                errors.append("%s: screen must be iphone-<word> and state a lowercase word" % who); continue
            if not (isinstance(want, str) and want.startswith("iphone-")):
                errors.append("%s: `want` (the surface the state must reach) is missing" % who); continue
            words = {}
            for k in ("must", "absent"):
                v = it.get(k)
                if not (isinstance(v, list) and v and all(isinstance(w, str) and w.strip() for w in v)):
                    errors.append("%s: `%s` has no words: a state without its words is refused, never pictured unjudged" % (who, k)); break
                words[k] = v
            if len(words) < 2:
                continue
            steps, bad = [], False
            for st in it.get("steps", []):
                if isinstance(st, list) and len(st) >= 2 and st[0] in ("click", "fixture", "type", "wait", "tab", "clock") and all(isinstance(x, str) for x in st) and (st[0] not in ("type", "wait", "tab") or len(st) == 2) and (st[0] != "clock" or (len(st) == 3 and st[1] == "advance" and st[2].isdigit())):
                    steps.append(tuple(st))
                else:
                    bad = True
            if bad or not isinstance(it.get("steps", []), list):
                errors.append("%s: a step is [\"click\", id], [\"fixture\", word, ...], [\"type\", text], [\"wait\", id], [\"tab\", name] or [\"clock\", \"advance\", seconds]" % who); continue
            if (screen, state) in seen:
                errors.append("%s: the state exists already" % who); continue
            seen.add((screen, state))
            if isinstance(it.get("drawing"), (str, int)) and not isinstance(it.get("drawing"), bool) and str(it["drawing"]).strip():
                DRAWING[(screen, state)] = str(it["drawing"]).strip()
            if isinstance(it.get("all"), list) and it["all"] and all(isinstance(w, str) and w.strip() for w in it["all"]):
                ALL_WORDS[(screen, state)] = it["all"]
            if it.get("first") is True:
                FIRST_OK.add((screen, state))
            if isinstance(it.get("blocked_on"), str) and it["blocked_on"].strip():
                BLOCKED_ON[(screen, state)] = it["blocked_on"].strip()
            if isinstance(it.get("after_sign"), list) and all(isinstance(w, str) and w.strip() for w in it["after_sign"]) and it["after_sign"]:
                AFTER_SIGN[(screen, state)] = it["after_sign"]
            if it.get("welcome") is True:
                WELCOME_OK.add((screen, state))
            if it.get("empty") is True:
                EMPTY_OK.add((screen, state))
            states.append((screen, state, str(it.get("caption") or "%s %s" % (screen, state)), steps, want, words["must"], words["absent"]))
    return states, errors


STATES = list(BUILTIN_STATES)
FIRST_OK = set()          # (screen, state) of the states that carry "first": true: a picture of a screen that never stands still (a countdown): the first picture is judged, the stillness loop is skipped
BLOCKED_ON = {}          # (screen, state) -> what the state waits for ("blocked_on": a test verb the engine does not have yet): a refused step reads NOT JUDGED naming it, never FAIL
AFTER_SIGN = {}          # (screen, state) -> words a drawn sign stands before ("after_sign" in the entry): for these words only, ONE extra leading character is accepted, and the PASS line says so
ALL_WORDS = {}           # (screen, state) -> words that must ALL be read ("all" in the entry): the key elements of the state, so a control cut or off the screen fails
DRAWING = {}             # (screen, state) -> the accepted drawing's frame number ("drawing" in the entry; the built-in states read it from the caption)
WELCOME_OK = set()        # (screen, state) of the states that stay on the welcome ("welcome": true): no leave path, WELCOME_WORDS not held against them
EMPTY_OK = set()          # (screen, state) of the states a part named as a true empty state ("empty": true): the blank-screen rule does not fail them
# the built-in states with the keyboard up also want the words only their raised typing field shows (a keyboard with no field above it is a fault: 22 Nov)
ALL_WORDS[("iphone-search", "open")] = ["Cancel", "Search or type a command"]
ALL_WORDS[("iphone-reply", "open")] = ["Draft kept", "Cancel", "Reply"]   # drawing 33 typed: "Draft kept" is printed only once words are typed; the empty field's hint "Reply to" is gone then
ALL_WORDS_BUILTIN = dict(ALL_WORDS)   # the built-in states' own required words, for the self-test (it clears ALL_WORDS)
_extra, STATE_ERRORS = load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)
_keys = set((e[0], e[1]) for e in _extra)
STATES = [b for b in BUILTIN_STATES if (b[0], b[1]) not in _keys]      # a part's file replaces the built-in state of the same name: no screen is pictured twice
STATES += _extra


def drawing_of(screen, state, caption=""):
    """The frame number of the accepted drawing a state pictures: the entry's `drawing`, else the number its caption starts with, else ''."""
    d = DRAWING.get((screen, state))
    if d:
        return "" if d == "none" else d
    m = re.match(r"^([0-9]+[a-z]?)\b", caption or "")
    return m.group(1) if m else ""


# The screen under a state (the one the runner stood on before the state's last push) and its words. A state passes only on words its own screen holds and its parent does not
# (the owner, 18 Nov; 19 Nov: the inbox list passed as the open mail). PARENT_MARK: words only the parent holds (each state must
# list one as absent); PARENT_SHARED: words the parent's picture can also read (they never count as proof in `must`).
_INBOX = ("inbox", ["Primary", "Select"], ["all inboxes", "done", "search", "cancel", "select", "select all", "primary", "needs reply", "updates", "compose", "mailboxes", "linea supply", "edit", "reply to", "unread"])
_MB = ("mailboxes", ["Smart folders"], ["mailboxes", "smart folders", "all inboxes", "labels", "edit", "done", "settings", "cancel", "outbox"])
PARENT = {"iphone-thread": _INBOX, "iphone-reply": _INBOX, "iphone-composer": _INBOX, "iphone-search": _INBOX, "iphone-mailboxes": _INBOX, "iphone-palette": _INBOX,
          "iphone-live-activity": _INBOX, "iphone-people": _MB, "iphone-notes": _MB, "iphone-labels-contacts": _MB, "iphone-settings": _MB,
          "iphone-settings-ai": ("settings", ["Devices"], ["settings", "devices", "about", "done", "accounts", "notifications", "swipes", "general", "find a setting", "decisions"])}


def unserved_ids(states, source_text):
    """Ids the lists click or wait for that the sources do not serve: the id is a literal there, or built from a literal prefix (`iphone-x.list.row.` + a number), or a key of the frame
    (`<surface>.key.<slot>`) of a surface the sources name. A retired id (`iphone-people.foot.field` after the move to the frame's keys) is none of these."""
    out = []
    for st in states:
        for step in st[3]:
            if step[0] not in ("click", "wait"):
                continue
            i = step[1]
            segs = i.split(".")
            ok = ('"%s"' % i) in source_text or i in source_text
            if not ok and len(segs) >= 3 and segs[1] == "key" and ('"%s"' % segs[0]) in source_text:
                ok = True
            if not ok:
                ok = any(".".join(segs[:n]) + "." in source_text for n in range(2, len(segs)))
            if not ok and len(segs) >= 2:
                ok = (")." + ".".join(segs[1:]) + '"') in source_text      # a row region built on its surface word: "\\(ax).steps"
            if not ok and len(segs) >= 3:
                ok = any(("." + seg + ".") in source_text for seg in segs[1:-1])      # an id built as "\\(ax).step.\\(key)": its middle word stands between two dots
            if not ok:
                out.append("%s/%s: %s" % (st[0], st[1], i))
    return out


def parent_review(states):
    """[(screen/state, why)]: a state whose `must` words the parent can also read, or that lists no word only the parent holds as absent."""
    out = []
    for st in states:
        p = PARENT.get(st[4])
        if not p:
            continue
        shared = [w for w in st[5] if w.lower() in p[2]]
        if shared:
            out.append(("%s/%s" % (st[0], st[1]), "must words the %s screen also holds: %s" % (p[0], ", ".join(shared))))
        elif not any(w in p[1] for w in st[6]):
            out.append(("%s/%s" % (st[0], st[1]), "no absent word of the %s screen (%s)" % (p[0], ", ".join(p[1]))))
    return out


FRAMES = [str(i) for i in range(1, 75)] + ["6a", "6b", "8a", "8b", "8b·1", "8b·2", "8b·3", "8b·4", "8c", "66·b"]     # the 84 frames of the iPhone design (docs/design/boards/iphone-screens-s1)


def parse_space(text):
    """(w, h) in points from 'WxH'; ValueError when it is anything else."""
    m = re.match(r"^([1-9][0-9]*)x([1-9][0-9]*)$", (text or "").strip())
    if not m:
        raise ValueError("%r is not <width>x<height> in points" % text)
    return int(m.group(1)), int(m.group(2))


def space_plan(space, g):
    """((w_px, h_px, off_y_px, off_x_px), None) to crop a device picture to the space; (None, why) when it cannot be done.
    The device screen is g's window at g's density; the space sits centred unless RIG_SPACE_AT=X,Y (points, top-left) says where."""
    sw, sh = space
    dw, dh, d = g["window"]["w"], g["window"]["h"], g.get("density", 1)
    if sw > dw or sh > dh:
        return None, "the space %dx%d does not fit the device screen %dx%d points: a space larger than the screen cannot be cropped from its picture" % (sw, sh, dw, dh)
    at = os.environ.get("RIG_SPACE_AT", "").strip()
    if at:
        m = re.match(r"^([0-9]+),([0-9]+)$", at)
        if not m:
            return None, "RIG_SPACE_AT=%r is not X,Y in points" % at
        x, y = int(m.group(1)), int(m.group(2))
        if x + sw > dw or y + sh > dh:
            return None, "RIG_SPACE_AT=%s puts the space %dx%d outside the device screen %dx%d points" % (at, sw, sh, dw, dh)
    else:
        x, y = (dw - sw) // 2, (dh - sh) // 2
    return (int(round(sw * d)), int(round(sh * d)), int(round(y * d)), int(round(x * d))), None


def geometry_for_display(disp):
    """geometry() as the runner reads it when DUO_DISPLAY is `disp` (used by the self-test)."""
    saved = os.environ.get("DUO_DISPLAY")
    os.environ["DUO_DISPLAY"] = disp
    try:
        return geometry()
    finally:
        if saved is None: os.environ.pop("DUO_DISPLAY", None)
        else: os.environ["DUO_DISPLAY"] = saved


def geometry():
    geo = GEO
    disp = os.environ.get("DUO_DISPLAY", "").strip()
    if disp:      # the Duo's own geometry file (docs/design/geometry/iphone-duo-closed.json outer, -open.json inner), never the iPhone 17 Pro's
        geo = os.path.join(ROOT, "docs", "design", "geometry", "iphone-duo-%s.json" % ("open" if disp == os.environ.get("DUO_DISPLAY_INNER", "3") else "closed"))
    with open(geo, encoding="utf-8") as f:
        g = json.load(f)
    scale = g.get("density", 1)
    return int(round(g["window"]["w"] * scale)), int(round(g["window"]["h"] * scale)), g


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    return struct.unpack(">II", head[16:24])


def xcrun(args):
    """(ok, text). Under a time limit; the answer is kept, never thrown away."""
    try:
        r = subprocess.run(["xcrun", "simctl"] + args, capture_output=True, text=True, timeout=XCRUN_LIMIT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "xcrun simctl %s: %s" % (" ".join(args[:2]), e)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def surface_of(ctl):
    return ctl.send("uistate").get("state", {}).get("surface")


STACK_QUIET_S = 0.45      # the stack's own settle time (PhoneStackPace.settleMs): no new record entry for this long before a door or a picture counts as settled
STACK_WAIT_S = 3.0        # the longest wait for the stack to settle; past it the state is NOT JUDGED with the record on its line


def _stack_id(x):
    """A handed id as a record names it: the page's value hash (`:h1234`) is not part of it."""
    return str(x).split(":h")[0]


def stack_arrived(row):
    """(b) ARRIVED (the frame helper's rule): with a handed path, an entry `appeared iphone-root.page.<surface of handed's last> #<token>` stands after the last MOVE entry
    (`first`, `pushed`, `given`, `system-took`); the root (handed empty) always holds. `built` and `gone` entries never prove arrival. A row with no log holds."""
    log = row.get("log") if isinstance(row, dict) else None
    if not isinstance(log, list) or not log:
        return True
    handed = next((e.get("handed") for e in reversed(log) if isinstance(e, dict) and "handed" in e), None)
    if not handed:
        return True
    name, _, token = _stack_id(handed[-1]).partition("#")
    if str(row.get("shown_top", "")).replace("iphone-root.page.", "") == "%s#%s" % (name, token):
        return True          # the stack's own top mark names the handed top: it is drawn (an in-place overlay of the inbox adds no `appeared` entry after its last move)
    last_move = max((k for k, e in enumerate(log) if isinstance(e, dict) and e.get("act") in ("first", "pushed", "given", "system-took")), default=-1)
    # a POP to a page that is already drawn (the reply closes over the open mail) adds no `appeared` entry: the page appeared earlier and no `gone` entry for it followed
    mark = ".page." + name
    last_app = max((k for k, e in enumerate(log) if isinstance(e, dict) and str(e.get("act", "")).startswith("appeared ") and mark in str(e["act"]) and str(e["act"]).endswith(" #" + token)), default=-1)
    if last_app >= 0 and last_app < last_move and log[last_move].get("act") in ("given", "system-took"):
        gone_after = any(isinstance(e, dict) and str(e.get("act", "")).startswith("gone ") and mark in str(e["act"]) and str(e["act"]).endswith(" #" + token) for e in log[last_app + 1:])
        if not gone_after:
            return True
    for e in log[last_move + 1:]:
        act = str(e.get("act", "")) if isinstance(e, dict) else ""
        if act.startswith("appeared ") and (".page." + name) in act and act.endswith(" #" + token):
            return True
    return False


stack_settled = stack_arrived


def stack_top_appeared(row):
    log = row.get("log") if isinstance(row, dict) else []
    handed = next((e.get("handed") for e in reversed(log or []) if isinstance(e, dict) and "handed" in e), None)
    if not handed:
        return "none needed (the root)"
    name, _, token = _stack_id(handed[-1]).partition("#")
    return "appeared iphone-root.page.%s #%s %s" % (name, token, "present" if stack_arrived(row) else "none")


def stack_wait(ctl):
    """(settled, text). The frame helper's rule: settled when (a) QUIET: the record shows no new entry for STACK_QUIET_S (measured as no change between reads on the run's own clock, never by
    subtracting the app's clock from the Mac's), (b) ARRIVED: stack_arrived, (c) ONE WORD: `rows iphone-frame.state` has surface == stack_word, unless an overlay owns the screen
    (`uistate.overlay` set: a sheet the state itself opened). At most STACK_WAIT_S. On failure the text holds the end of the record and the three values. An unreadable row is settled."""
    t0 = _now(); quiet_from = t0; sig = None
    while True:
        try:
            rows = ctl.send("rows", "iphone-root.stack").get("rows", [])
        except Unreadable:
            return True, ""
        row = rows[0] if rows else {}
        log = row.get("log") if isinstance(row, dict) and isinstance(row.get("log"), list) else []
        now_sig = (len(log), json.dumps(log[-1], sort_keys=True, default=str) if log else "")
        if now_sig != sig:
            sig = now_sig; quiet_from = _now()
        surface = word = overlay = None
        try:
            fr = ctl.send("rows", "iphone-frame.state").get("rows", [{}])
            fr = fr[0] if fr else {}
            surface, word = fr.get("surface"), fr.get("stack_word")
            overlay = ctl.send("uistate").get("state", {}).get("overlay")
        except Unreadable:
            pass
        one_word = word is None or surface is None or surface == word or bool(overlay)
        quiet = _now() - quiet_from
        if stack_arrived(row) and one_word and quiet >= STACK_QUIET_S:
            return True, ""
        if _now() - t0 >= STACK_WAIT_S:
            false_c = [n for n, okc in (("QUIET (no new entry for %.2f s)" % STACK_QUIET_S, quiet >= STACK_QUIET_S), ("ARRIVED (an appeared entry for the top after the last move, or a pop to an already drawn page)", stack_arrived(row)), ("ONE WORD (surface equals stack_word)", one_word)) if not okc]
            vals = "false at the end: %s; needed: quiet %.2f s inside a limit of %.0f s (both counted from the first read of this wait); newest entry quiet for %.2f s; top: %s; surface=%r stack_word=%r overlay=%r" % ("; ".join(false_c) or "none", STACK_QUIET_S, STACK_WAIT_S, quiet, stack_top_appeared(row), surface, word, overlay)
            return False, vals + "; record (the last entries): " + json.dumps(rows, ensure_ascii=False)[-STACK_LINE_CHARS:]
        _sleep(0.05)


def _now_token(x):
    """`{now+N}` in a step's text is the run's own clock plus N seconds, in milliseconds since 1970 (a time a person would meet; never typed into a list)."""
    return re.sub(r"\{now\+([0-9]+)\}", lambda m: str(int((time.time() + int(m.group(1))) * 1000)), x) if isinstance(x, str) else x


def drive(ctl, steps, want_surface, welcome=False):
    stack_wait_on = not welcome       # a welcome state shows the quick start over the stack (surface welcome, stack_word inbox): no stack to settle
    """Run one state. Returns (verdict, why). The picture is taken by the caller whatever this says."""
    try:
        ctl.send("fixture", "reset")
        # a test copy starts its first launch on the welcome: leave it through its own controls (journeys/lib/phonestart.py), then wait for the inbox
        end = time.time() + SURFACE_WAIT_S
        got = surface_of(ctl)
        reads = 1
        step = None
        while not welcome:
            # the welcome is left when its OWN step says `done` (the row iphone-welcome.step), never by the screen word alone: at a first launch the inbox drawn
            # under the welcome writes its word over the welcome's (quick start, round 18). A build with no step row is judged by the word.
            step = phonestart.welcome_step(ctl)
            left = (step == phonestart.DONE) if step is not None else (got != phonestart.WELCOME)
            if left and got == "iphone-inbox":
                break
            if time.time() >= end and reads >= SURFACE_MIN_READS:
                break
            if not left:
                phonestart.leave_welcome(ctl)
            time.sleep(0.2)
            got = surface_of(ctl)
            reads += 1
        if not welcome and step is not None and step != phonestart.DONE:
            return "NOT JUDGED", "the welcome is still up: its step is %r while the screen word reads %r; no inbox key is clicked" % (step, got)
        for st in steps:
            if st[0] == "click":
                ctl.send("click", st[1])
                okk, rec = stack_wait(ctl) if stack_wait_on else (True, "")
                if not okk:
                    return "NOT JUDGED", "the stack did not settle in %.0f s after the click %s; %s" % (STACK_WAIT_S, st[1], rec)
            elif st[0] == "tab":
                # the inbox's tab by the name or view id its probe row gives (rows iphone-inbox.tabs), never by a fixed number
                hit = [r for r in ctl.send("rows", "iphone-inbox.tabs").get("rows", []) if st[1].lower() in (str(r.get("title", "")).lower(), str(r.get("id", "")).lower())]
                if not hit:
                    return "NOT JUDGED", "no tab named %r in the rows of iphone-inbox.tabs" % st[1]
                ctl.send("click", hit[0]["ax"])
            elif st[0] == "wait":
                wend, wreads = time.time() + SURFACE_WAIT_S, 0
                while True:
                    wreads += 1
                    try:
                        ctl.send("rows", st[1]); break
                    except Unreadable:
                        if time.time() >= wend and wreads >= SURFACE_MIN_READS:
                            return "FAIL", "the control %s never answered in %.0f s (%d reads)" % (st[1], SURFACE_WAIT_S, wreads)
                        time.sleep(0.2)
            else:
                ctl.send(*[_now_token(x) for x in st])
        end = time.time() + SURFACE_WAIT_S
        got = surface_of(ctl)
        reads = 1
        while got != want_surface and (time.time() < end or reads < SURFACE_MIN_READS):
            time.sleep(0.2)
            got = surface_of(ctl)
            reads += 1
    except Unreadable as e:
        return "NOT JUDGED", "the app refused a step: %s" % e
    if got == want_surface and stack_wait_on:
        try:
            okk, rec = stack_wait(ctl)
        except Unreadable:
            okk, rec = True, ""
        if not okk:
            return "NOT JUDGED", "the stack did not settle in %.0f s before the picture; %s" % (STACK_WAIT_S, rec)
    if got != want_surface:
        try:
            more = ctl.send("uistate").get("state", {})
            seen = ", ".join("%s=%s" % (k, more.get(k)) for k in ("overlay", "settings_page", "search") if k in more)
        except Unreadable:
            seen = ""
        return "FAIL", "the screen is %r, the state names %r%s" % (got, want_surface, (" (" + seen + ")") if seen else "")
    return "PASS", "reached %s" % want_surface


def small(path):
    """(w, h, step, rows) of the picture scaled down by `sips` (on every Mac; no window): rows are the bytes of each line. None when it cannot be read."""
    tmp = path + ".small.bmp"
    try:
        r = subprocess.run(["sips", "-s", "format", "bmp", "-z", "437", "201", path, "--out", tmp], capture_output=True, text=True, timeout=XCRUN_LIMIT_S)
        if r.returncode != 0 or not os.path.exists(tmp):
            return None
        with open(tmp, "rb") as f:
            b = f.read()
        if b[:2] != b"BM":
            return None
        off, w, h, bpp = struct.unpack("<I", b[10:14])[0], struct.unpack("<i", b[18:22])[0], abs(struct.unpack("<i", b[22:26])[0]), struct.unpack("<H", b[28:30])[0]
        step = bpp // 8
        if step not in (3, 4) or w <= 0 or h <= 0:
            return None
        row = (w * step + 3) // 4 * 4
        return w, h, step, [b[off + y * row: off + y * row + w * step] for y in range(h)]
    except (OSError, subprocess.TimeoutExpired, struct.error):
        return None
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def flat_of(img):
    """The share (0-100) of the most frequent colour of a `small` picture."""
    w, h, step, rows = img
    counts = {}
    for line in rows:
        for x in range(0, len(line), step):
            k = line[x:x + 3]
            counts[k] = counts.get(k, 0) + 1
    return 100.0 * max(counts.values()) / float(w * h) if counts else None


def flat_share(path):
    """The share (0-100) of the picture's most frequent colour. None when it cannot be measured."""
    img = small(path)
    return flat_of(img) if img else None


def diff_pct(a, b):
    """The share (0-100) of pixels that differ between two `small` pictures, below the status bar band. None when they cannot be compared."""
    if a[:3] != b[:3]:
        return None
    w, h, step, ra = a
    rb = b[3]
    top = int(round(h * STATUS_BAND_PCT / 100.0))
    n = 0
    for y in range(top, h):
        if ra[y] != rb[y]:
            for x in range(0, len(ra[y]), step):
                if ra[y][x:x + 3] != rb[y][x:x + 3]:
                    n += 1
    return 100.0 * n / float(w * (h - top))


# ---------------------------------------------------------------------------------------------- the words on a picture (Vision, through checks/lib/ocr.swift)
def ocr_tool():
    """(path, why). The compiled text tool: WHOOSH_OCR_BIN when set (the selftest's fake), else the cache folder's copy for this source's hash, compiled once."""
    forced = os.environ.get("WHOOSH_OCR_BIN")
    if forced:
        return (forced, "") if os.access(forced, os.X_OK) else (None, "the text tool %s is missing or not executable" % forced)
    try:
        with open(OCR_SRC, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()[:16]
    except OSError as e:
        return None, "the text tool source cannot be read: %s" % e
    cache = os.environ.get("WHOOSH_OCR_CACHE") or os.path.join(os.path.expanduser("~"), "Library", "Caches", "whoosh-phone-shots")
    folder = os.path.join(cache, digest)
    exe = os.path.join(folder, "ocr")
    if os.access(exe, os.X_OK):
        return exe, ""
    try:
        os.makedirs(folder, exist_ok=True)
        part = exe + ".part.%d" % os.getpid()
        r = subprocess.run(["xcrun", "swiftc", "-O", OCR_SRC, "-o", part], capture_output=True, text=True, timeout=OCR_COMPILE_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "the text tool could not be compiled: %s" % e
    if r.returncode != 0 or not os.path.exists(part):
        return None, "the text tool could not be compiled: %s" % (r.stdout + r.stderr).strip()[:200]
    os.replace(part, exe)
    return exe, ""


def read_text(path):
    """(lines, why): the lines of text recognised on a picture, top to bottom; lines None and why set when the tool cannot compile or run."""
    exe, why = ocr_tool()
    if not exe:
        return None, why
    try:
        r = subprocess.run([exe, path], capture_output=True, text=True, timeout=XCRUN_LIMIT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "the text tool could not run: %s" % e
    out = r.stdout.rstrip("\n")
    if r.returncode != 0 or "\t" not in out:
        return None, "the text tool gave no answer (exit %d): %s" % (r.returncode, (r.stderr or out).strip()[:160])
    body = out.split("\t", 1)[1]
    if body == "UNREADABLE" or body.startswith("ERROR"):
        return None, "the text tool said: %s" % body[:160]
    return [x.strip() for x in body.split(" | ") if x.strip()], ""


def _norm(t):
    return " ".join(t.lower().split())


def _squeeze(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def words_in(word, lines):
    """True when the word is on the picture: on the lines joined by a space (whole words), or, the recognition having split a phrase over lines, as a run of letters."""
    joined = _norm(" ".join(lines))
    w = _norm(word)
    if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", joined):
        return True
    return len(w) > 6 and " " in w and _squeeze(word) in _squeeze(" ".join(lines))


def sign_token(word, lines):
    """The token of `lines` that is `word` with exactly ONE extra leading character (a sign drawn before the word, read as a letter glued to it), or None. Case as read."""
    w = _norm(word)
    if " " in w:
        return None
    for ln in lines:
        for tok in re.split(r"[^A-Za-z0-9]+", ln):
            if len(tok) == len(w) + 1 and tok[1:].lower() == w:
                return tok
    return None


def nearest_lines(word, lines):
    """The recognised lines that share 5 letters or more in a row with the word (or the word itself when it is shorter)."""
    w = _squeeze(word); k = min(5, len(w))
    grams = set(w[i:i + k] for i in range(len(w) - k + 1))
    return [ln for ln in lines if any(g in _squeeze(ln) for g in grams)]


def judge_words(path, must, absent, welcome=False, every=(), after_sign=()):
    """(verdict, why) of the words rule for one picture."""
    lines, why = read_text(path)
    if lines is None:
        return "NOT JUDGED", why
    seen = " | ".join(lines[:6]) if lines else "nothing"
    notes = []

    def present(w):
        if words_in(w, lines):
            return True
        if w in after_sign:
            tok = sign_token(w, lines)
            if tok:
                notes.append("read '%s': a sign before the word" % tok)
                return True
        return False
    hit = [w for w in ([] if welcome else list(NOT_ON_A_PHONE_PICTURE)) + list(absent) if words_in(w, lines)]
    gone = [w for w in every if not present(w)]
    if gone and not hit:
        near = []
        for w in gone:
            near += [x for x in nearest_lines(w, lines) if x not in near]
        return "FAIL", "a key element of the state is not on the picture: %s was not read (cut off or off the screen); read: %s%s" % (", ".join('"%s"' % w for w in gone), seen, ("; nearest: " + " | ".join(near[:6])) if near else "")
    miss = bool(must) and not any(present(w) for w in must)
    if hit or miss:
        parts = []
        if miss:
            parts.append("none of %s was read" % ", ".join('"%s"' % w for w in must))
        if hit:
            parts.append("%s %s read and must not be here" % (", ".join('"%s"' % w for w in hit), "was" if len(hit) == 1 else "were"))
        near = []
        for w in (list(must) if miss else []) + list(every):
            near += [x for x in nearest_lines(w, lines) if x not in near]
        return "FAIL", "the picture shows another screen: %s; read: %s%s" % ("; and ".join(parts), seen, ("; nearest to the missing word: " + " | ".join(near[:6])) if near else "")
    return "PASS", "read %s%s" % (", ".join('"%s"' % w for w in must if present(w)), ("; " + "; ".join(dict.fromkeys(notes))) if notes else "")


def shoot(udid, path, full=None, crop=None):
    """One picture of the device screen into `path`; with a crop (w_px, h_px, off_y_px, off_x_px) the file is cropped to the space by `sips` (no window) after
    the device picture was checked to be `full` sized. (kind, text): kind is "ok", "fail" (no picture: NOT JUDGED) or "size" (a picture of the wrong size: FAIL)."""
    # a Duo has two screens and no default: the wrapper exports DUO_DISPLAY (1 outer, 3 inner); a plain iPhone sets none and keeps the plain call
    disp = os.environ.get("DUO_DISPLAY", "").strip()
    ok, text = xcrun(["io", udid, "screenshot"] + (["--display=%s" % disp] if disp else []) + [path])
    if not ok:
        return "fail", "screenshot failed: %s" % text[:160]
    if crop is None:
        return "ok", ""
    try:
        size = png_size(path)
    except (OSError, ValueError) as e:
        return "size", "the picture is unreadable: %s" % e
    if size != full:
        return "size", "the picture is %dx%d, the geometry says %dx%d" % (size[0], size[1], full[0], full[1])
    w, h, y, x = crop
    tmp = path + ".crop.png"
    try:
        if y == 0 and x == 0:
            # `sips --cropOffset 0 0` is read as "no offset" and crops from the CENTRE (measured 18 Nov 2026: row 0 of the crop was row 711 of the picture): a one pixel
            # border all round (pad is centred) moves the corner to 1,1, and the crop then starts at the original 0,0
            r = subprocess.run(["sips", "-p", str(full[1] + 2), str(full[0] + 2), "--padColor", "FF0000", path, "--out", tmp], capture_output=True, text=True, timeout=XCRUN_LIMIT_S)
            if r.returncode != 0 or not os.path.exists(tmp):
                return "fail", "the picture could not be cropped to the space (sips pad): %s" % (r.stdout + r.stderr).strip()[:160]
            os.replace(tmp, path)
            y = x = 1
        r = subprocess.run(["sips", "-c", str(h), str(w), "--cropOffset", str(y), str(x), path, "--out", tmp], capture_output=True, text=True, timeout=XCRUN_LIMIT_S)
        if r.returncode != 0 or not os.path.exists(tmp):
            return "fail", "the picture could not be cropped to the space (sips): %s" % (r.stdout + r.stderr).strip()[:160]
        os.replace(tmp, path)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "fail", "the picture could not be cropped to the space (sips): %s" % e
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return "ok", ""


def app_state(ctl, want):
    """The app's own state, as one line: the surface words and the first rows of the screen's nav, state and page regions (the ones that answer). For a blank picture, so the part can tell an unmounted view from a slow one."""
    out = []
    try:
        st = ctl.send("uistate").get("state", {})
        out.append("uistate " + ", ".join("%s=%s" % (k, st.get(k)) for k in ("surface", "overlay", "settings_page") if k in st))
    except Unreadable as e:
        out.append("uistate unreadable: %s" % str(e)[:80])
    for region in ("nav", "state", "page"):
        try:
            rows = ctl.send("rows", "%s.%s" % (want, region)).get("rows", [])
            out.append("%s.%s %s" % (want, region, json.dumps(rows[:2], ensure_ascii=False)[:240]))
        except Unreadable:
            pass
    return "; ".join(out)


def take(udid, path, want, must=(), absent=(), full=None, crop=None, empty=False, welcome=False, every=(), first=False, after_sign=()):
    """Take the picture when the screen stands still: a shot every STILL_STEP_S until two in a row are equal under the status bar band; keep the last.
    With a space (`crop`, `full` = the device picture's size) every shot is cropped to it first, so the still, blank and words rules read the cropped picture."""
    nxt = path + ".next.png"
    try:
        kind, text = shoot(udid, path, full, crop)
        if kind == "fail":
            return "NOT JUDGED", text
        if kind == "size":
            return "FAIL", text
        try:
            size = png_size(path)
        except (OSError, ValueError) as e:
            return "FAIL", "the picture is unreadable: %s" % e
        if size != want:
            return "FAIL", "the picture is %dx%d, the geometry says %dx%d" % (size[0], size[1], want[0], want[1])
        prev = small(path)
        if prev is None:
            return "NOT JUDGED", "%dx%d; the picture could not be measured (sips)" % size
        t_still = _now()
        shots, still = 1, False
        thr = FIRST_DIFF_PCT if first else STILL_DIFF_PCT
        while True:
            spent = _now() - t_still
            if spent >= STILL_HARD_S or (shots >= STILL_MIN_SHOTS and spent >= STILL_CEILING_S):
                break
            _sleep(STILL_STEP_S)
            kind, text = shoot(udid, nxt, full, crop)
            if kind != "ok":
                return ("FAIL" if kind == "size" else "NOT JUDGED"), text
            cur = small(nxt)
            if cur is None:
                return "NOT JUDGED", "%dx%d; the picture could not be measured (sips)" % size
            shots += 1
            d = diff_pct(prev, cur)
            os.replace(nxt, path)
            prev = cur
            if d is not None and d <= thr:
                still = True
                break
        if first and not still:
            still = True         # a countdown never stands still: after the ceiling the last picture is judged
        if not still:
            return "NOT JUDGED", "%dx%d; the screen did not stand still in %.0f s (%d pictures, the last two differ on more than %.1f %% of the pixels)" % (size[0], size[1], _now() - t_still, shots, STILL_DIFF_PCT)
    finally:
        if os.path.exists(nxt):
            os.remove(nxt)
    flat = flat_of(prev)
    if flat is None:
        return "NOT JUDGED", "%dx%d; the picture could not be measured for a blank screen (sips)" % size
    if flat >= FLAT_MAX_PCT and not empty:
        # a sparse page is not a blank one: when EVERY wanted word of the state was read, the one-colour limit does not decide (owner: a drawn page is not "blank");
        # it decides when a wanted word is missing, or when the state has none
        lines, _why = read_text(path)
        wanted = list(must) + list(every)
        if lines is None or not wanted or not all(words_in(w, lines) for w in wanted):
            return "FAIL", "%dx%d; a blank screen: one colour on %.1f %% of the picture (limit %.0f %%)" % (size[0], size[1], flat, FLAT_MAX_PCT)
    v, why = judge_words(path, must, absent, welcome, every, after_sign)
    return v, "%dx%d; %.0f %% one colour; still after %d pictures; %s" % (size[0], size[1], flat, shots, why) if v != "FAIL" else why


def rejudge(folder):
    """Judge the pictures of a folder by file name <screen>-<state>-<theme>.png: the blank rule and the words rule. One line per picture."""
    names = sorted(n for n in os.listdir(folder) if n.endswith(".png")) if os.path.isdir(folder) else []
    if not names:
        print("NOT JUDGED all: no .png in %s" % folder)
        print("0 checks, 0 failed, 1 not judged")
        return 1
    by_name = {}
    for st in STATES:
        for theme in THEMES:
            by_name["%s-%s-%s.png" % (st[0], st[1], theme)] = st
    n = f = u = 0
    for name in names:
        st = by_name.get(name)
        n += 1
        if st is None:
            v, why = "NOT JUDGED", "no state is named like this file"
        else:
            path = os.path.join(folder, name)
            flat = flat_share(path)
            if flat is None:
                v, why = "NOT JUDGED", "the picture could not be measured for a blank screen (sips)"
            elif flat >= FLAT_MAX_PCT and (st[0], st[1]) not in EMPTY_OK:
                v, why = "FAIL", "a blank screen: one colour on %.1f %% of the picture (limit %.0f %%)" % (flat, FLAT_MAX_PCT)
            else:
                v, why = judge_words(path, st[5], st[6], (st[0], st[1]) in WELCOME_OK, ALL_WORDS.get((st[0], st[1]), ()), AFTER_SIGN.get((st[0], st[1]), ()))
        f += v == "FAIL"
        u += v == "NOT JUDGED"
        print("%s %s %s" % (v, name, why))
    print("%d checks, %d failed, %d not judged" % (n, f, u))
    return 0 if f == 0 and u == 0 else 1


def page(out, rows, g, space=None):
    tiles = []
    for r in rows:
        img = '<img src="pics/%s" alt="%s" width="201">' % (html.escape(r.get("x2") or r["file"]), html.escape(r["caption"])) if r["pic"] else "<p>no picture</p>"
        if r.get("shrunk"):
            r = dict(r, verdict=r["verdict"] + " (NOT A DUO PICTURE)")
        tiles.append('<figure><div class="v %s">%s</div>%s<figcaption><b>%s / %s / %s</b><br>%s<br>%s</figcaption></figure>' % (
            r["verdict"].replace(" ", "-"), html.escape(r["verdict"]), img, html.escape(r["screen"]), html.escape(r["state"]), r["theme"],
            html.escape(("drawing %s: " % r["drawing"] if r.get("drawing") else "") + r["caption"]), html.escape(r["why"])))
    body = "\n".join(tiles)
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write('<!doctype html><meta charset="utf-8"><title>iPhone shots</title><style>body{font:13px system-ui;margin:16px}figure{display:inline-block;'
                'vertical-align:top;margin:8px;width:215px}.v{font-weight:600}.PASS{color:#0a7d2c}.FAIL{color:#c00}.NOT-JUDGED{color:#a60}</style>'
                '<h1>%siPhone shots, %dx%d points at %sx%s (read each picture for clipped text)</h1>\n%s\n' % (
                    "NOT A DUO PICTURE (shrunk stand-in): " if any(r.get("shrunk") for r in rows) else "", space[0] if space else g["window"]["w"], space[1] if space else g["window"]["h"], g.get("density"), " (the space the app was given, cropped from the screen)" if space else "", body))


def coverage_line(rows):
    """One line: the frames of the design with at least one picture taken, of all of them."""
    got = set(r.get("drawing") for r in rows if r.get("pic") and r.get("drawing") in FRAMES)
    return "frames of the design with at least one picture: %d of %d" % (len(got), len(FRAMES))


STACK_LINE_CHARS = 300


def stack_record(ctl):
    """The navigation record at this moment (rows iphone-root.stack), whole, as one line of text: what the router holds against what is drawn. An unreadable row is said, never skipped."""
    try:
        return json.dumps(ctl.send("rows", "iphone-root.stack").get("rows", []), ensure_ascii=False)
    except Unreadable as e:
        return "the stack row could not be read: %s" % str(e)[:120]


def _box(ctl, ax):
    f = ctl.send("measure", ax).get("frame")
    return {k: float(f[k]) for k in ("x", "y", "w", "h")}


def box_check(ctl):
    """(verdict, why): on a screen whose foot is drawn, no key's box crosses the typing field's box (the frame's state row names the keys and the field; `measure` gives each box).
    A box the app does not publish is said and skipped, never a fail: ("ok", "not measured: ...") or ("ok", "")."""
    try:
        row = ctl.send("rows", "iphone-frame.state").get("rows", [{}])[0]
    except Unreadable:
        return "ok", ""
    if not row.get("foot_drawn") or not row.get("field"):
        return "ok", ""
    ids = [row["field"], row["field"].replace(".key.field", ".foot.field")]
    field = None
    for i in ids:
        try:
            field = _box(ctl, i); break
        except (Unreadable, KeyError, TypeError, ValueError):
            continue
    if field is None:
        return "ok", "not measured: no box for the field %s (the app publishes none)" % row["field"]
    for k in row.get("keys", []):
        try:
            b = _box(ctl, k)
        except (Unreadable, KeyError, TypeError, ValueError):
            continue
        ox = min(field["x"] + field["w"], b["x"] + b["w"]) - max(field["x"], b["x"])
        oy = min(field["y"] + field["h"], b["y"] + b["h"]) - max(field["y"], b["y"])
        if ox > 1.0 and oy > 1.0:
            return "FAIL", "the key %s crosses the field's box by %.0f x %.0f points (the field's words are hidden)" % (k, ox, oy)
    return "ok", ""


def scaled_plan(space, g, row):
    """((w_px, h_px, off_y_px, off_x_px), scale, None) for a space LARGER than the device screen: the app draws it scaled to fit, the frame's state row gives `origin_x`, `origin_y`
    and `scale` (device points); the box is cropped from the device picture. (None, None, why) when the row does not give them."""
    # The box that is cropped is the WHOLE test box (the launch's size times the scale, from `rig_x`, `rig_y`): the stand-in's column sits inside it, and the closed
    # Duo's form shows the column. An older build serves no rig_x: the app's own box (`origin_x`, `origin_y`) is used then (it equals the whole box when the column
    # is at the trailing edge). Mixing the app's origin with the whole box's width put the right edge past the screen for the leading edge (469 x 0.857 from x 72).
    try:
        sc = float(row["scale"])
        if row.get("rig_x") is not None and row.get("rig_y") is not None:
            ox, oy = float(row["rig_x"]), float(row["rig_y"])
        else:
            ox, oy = float(row["origin_x"]), float(row["origin_y"])
    except (KeyError, TypeError, ValueError):
        return None, None, "the frame's state row gives no origin and scale for the space %dx%d" % space
    d = g.get("density", 1)
    w, h = int(round(space[0] * sc * d)), int(round(space[1] * sc * d))
    dw, dh = int(round(g["window"]["w"] * d)), int(round(g["window"]["h"] * d))
    x, y = int(round(ox * d)), int(round(oy * d))
    if sc <= 0 or w < 8 or h < 8 or x < 0 or y < 0 or x + w > dw + 1 or y + h > dh + 1:
        return None, None, "the frame's box (origin %.0f,%.0f scale %.4f) does not lie on the device screen %dx%d points" % (ox, oy, sc, g["window"]["w"], g["window"]["h"])
    return (w, h, y, x), sc, None


def upscale_copy(path, space):
    """A copy of the cropped picture scaled up to the space's own points at 2x, beside it (<name>.x2.png): for the page and for pairs at the mock-up's scale. True when written."""
    dst = path[:-4] + ".x2.png"
    try:
        r = subprocess.run(["sips", "-z", str(space[1] * 2), str(space[0] * 2), path, "--out", dst], capture_output=True, text=True, timeout=XCRUN_LIMIT_S)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and os.path.exists(dst)


# root's sentence (checks/phoneframe-check.py NOT_DUO, root/frame ae9f420b5), carried word for word
NOT_DUO = ("NOT A DUO PICTURE: this launch draws the app in a box shrunk to %.2f inside an iPhone window; what the frame draws inside the box "
           "can be read, but a pushed or presented page is laid by the window (the iPhone's insets and width), so its picture proves nothing about the Duo")


def shrunk_mark(frow):
    """(mark, unknown): mark is NOT_DUO text when the frame's row says scale_ok false; unknown is True when the row serves no scale_ok (an older build): said once, never read as true."""
    if not isinstance(frow, dict) or "scale_ok" not in frow:
        return "", True
    if frow.get("scale_ok") is False:
        try:
            sc = float(frow.get("scale") or 0)
        except (TypeError, ValueError):
            sc = 0.0
        return NOT_DUO % sc, False
    return "", False


def run(out, screens=None, deadline_s=900.0, live_space=None, themes=None):
    udid = os.environ.get("RIG_UDID", "")
    wp, hp, g = geometry()
    states = [s for s in STATES if not screens or s[0] in screens]
    # the space: --live-space wins over RIG_SPACE (the rig passed it to the app as --layout-space); none: the whole device screen
    space, crop, full, want_px = None, None, None, (wp, hp)
    try:
        space = parse_space(live_space) if live_space else (parse_space(os.environ["RIG_SPACE"]) if os.environ.get("RIG_SPACE") else None)
    except ValueError as e:
        print("NOT JUDGED all: the space %s" % e)
        print("0 checks, 0 failed, 1 not judged")
        return 1
    scale_used, scaled_pending = 1.0, False
    if space:
        crop, why = space_plan(space, g)
        if crop is None and "does not fit the device screen" in why:
            scaled_pending = True          # a Duo layout on the test iPhone: the app draws it scaled; the crop comes from the frame's state row after the connect
        elif crop is None:
            print("NOT JUDGED all: %s" % why)
            print("0 checks, 0 failed, 1 not judged")
            return 1
        else:
            full, want_px = (wp, hp), (crop[0], crop[1])
    os.makedirs(os.path.join(out, "pics"), exist_ok=True)
    rows = []
    ctl = Ctl()
    try:
        ctl.connect()
    except CouldNotDrive as e:
        print("NOT JUDGED all: %s" % e)
        print("0 checks, 0 failed, 1 not judged")
        return 1
    if not udid:
        print("NOT JUDGED all: RIG_UDID is not set (run this inside scripts/iphone-rig.sh)")
        print("0 checks, 0 failed, 1 not judged")
        return 1
    if live_space:
        try:
            ctl.send("layout.space", live_space)
        except Unreadable as e:
            print("NOT JUDGED all: the app refused `layout.space %s`: %s" % (live_space, e))
            print("0 checks, 0 failed, 1 not judged")
            ctl.close()
            return 1
    if scaled_pending:
        try:
            frow = (ctl.send("rows", "iphone-frame.state").get("rows") or [{}])[0]
        except Unreadable as e:
            frow = {}
        crop, scale_used, why = scaled_plan(space, g, frow)
        if crop is None:
            print("NOT JUDGED all: %s" % why)
            print("0 checks, 0 failed, 1 not judged")
            ctl.close()
            return 1
        full, want_px = (wp, hp), (crop[0], crop[1])
    # the simulator's first-run keyboard card ("Speed up your typing by sliding your finger...", the continuous-path introduction) hides the keyboard of every picture with one:
    # its own preference marks it seen (read on the test device: com.apple.keyboard.preferences DidShowContinuousPathIntroduction = true)
    kb_ok, kb_text = xcrun(["spawn", udid, "defaults", "write", "com.apple.keyboard.preferences", "DidShowContinuousPathIntroduction", "-bool", "true"])
    if not kb_ok:
        print("note: the keyboard card could not be marked seen: %s" % kb_text[:120])
    try:
        mrow = (ctl.send("rows", "iphone-frame.state").get("rows") or [{}])[0]
    except Unreadable:
        mrow = {}
    shrunk, scale_unknown = shrunk_mark(mrow)
    if shrunk:
        print(shrunk)
    elif scale_unknown:
        print("scale unknown: the frame's state row serves no scale_ok (an older build); no picture is marked as a Duo or as a shrunk one")
    t0 = time.time()
    try:
        for theme in (themes or THEMES):
            ok, text = xcrun(["ui", udid, "appearance", theme])
            if not ok:
                print("NOT JUDGED theme %s: appearance not set: %s" % (theme, text[:160]))
            for screen, state, caption, steps, want, must, absent in states:
                row = {"screen": screen, "state": state, "theme": theme, "caption": caption, "pic": False, "drawing": drawing_of(screen, state, caption), "file": "%s-%s-%s.png" % (screen, state, theme)}
                if time.time() - t0 > deadline_s:
                    row["verdict"], row["why"] = "NOT JUDGED", "the deadline of %ds passed before this state" % deadline_s
                else:
                    v, why = drive(ctl, steps, want, (screen, state) in WELCOME_OK)
                    path = os.path.join(out, "pics", row["file"])
                    v2, why2 = take(udid, path, want_px, must, absent, full, crop, (screen, state) in EMPTY_OK, (screen, state) in WELCOME_OK, ALL_WORDS.get((screen, state), ()), (screen, state) in FIRST_OK, AFTER_SIGN.get((screen, state), ()))
                    if scale_used < 1.0 and os.path.exists(path):
                        note = "pictured at scale %.2f: soft" % scale_used
                        if upscale_copy(path, space):
                            row["x2"] = row["file"][:-4] + ".x2.png"; note += "; a 2x copy of the space is %s" % row["x2"]
                        row["scale_note"] = note
                        if v2 == "FAIL" and "none of" in why2 and "must not be here" not in why2:
                            v2 = "NOT JUDGED"; why2 = "the words could not be read at scale %.2f (a soft picture), not a wrong screen: %s" % (scale_used, why2)
                    bv, bwhy = box_check(ctl)
                    if bv == "FAIL":
                        why2 = "; ".join(x for x in (why2 if v2 == "FAIL" else "", bwhy) if x); v2 = "FAIL"
                    elif bwhy:
                        why2 += "; " + bwhy
                    if v2 == "FAIL" and "a blank screen" in why2:
                        why2 += "; app state at the shot: " + app_state(ctl, want)
                    row["pic"] = os.path.exists(path)
                    if shrunk:
                        why2 = (why2 + "; " if why2 else "") + "NOT A DUO PICTURE (shrunk stand-in)"
                        row["shrunk"] = True
                    if row.get("scale_note"):
                        why2 = (why2 + "; " if why2 else "") + row["scale_note"]
                    row["verdict"] = "FAIL" if "FAIL" in (v, v2) else ("NOT JUDGED" if "NOT JUDGED" in (v, v2) else "PASS")
                    if v == "NOT JUDGED" and why.startswith("the stack did not settle"):
                        row["verdict"] = "NOT JUDGED"        # a picture of a stack that is truly moving judges nothing, whatever its words read
                    row["why"] = "; ".join(x for x in (why, why2) if x)
                    if v == "NOT JUDGED" and (screen, state) in BLOCKED_ON:
                        row["verdict"] = "NOT JUDGED"        # the state waits for a test verb the app refused: the picture of the state it never reached judges nothing
                        row["why"] = "blocked on: %s; %s" % (BLOCKED_ON[(screen, state)][:160], why)
                    if not ok:
                        row["verdict"] = "NOT JUDGED" if row["verdict"] == "PASS" else row["verdict"]
                        row["why"] += "; the theme could not be set"
                    if row["verdict"] != "PASS":
                        stack_text = stack_record(ctl)
                        try:
                            with open(os.path.join(out, "pics", "%s-%s-%s.stack.txt" % (screen, state, theme)), "w", encoding="utf-8") as sf:
                                sf.write(stack_text + "\n")
                        except OSError:
                            pass
                        row["stack"] = stack_text
                rows.append(row)
                print("%s %s/%s/%s %s%s" % (row["verdict"], screen, state, theme, row["why"], ("; stack (the last entries): " + row["stack"][-STACK_LINE_CHARS:]) if row.get("stack") else ""))
    finally:
        xcrun(["ui", udid, "appearance", "light"])
        ctl.close()
    page(out, rows, g, space)
    print(coverage_line(rows))
    if shrunk:
        print("%d pictures of a shrunk stand-in (not Duo pictures), PASS included" % len(rows))
    n = len(rows); f = sum(1 for r in rows if r["verdict"] == "FAIL"); u = sum(1 for r in rows if r["verdict"] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (n, f, u))
    return 0 if f == 0 and u == 0 and n > 0 else 1


# ---------------------------------------------------------------------------------------------- the selftest: a fake socket and a fake xcrun
# MUTANTS: broken copy | what it breaks | the selftest case that must go red on it
MUTANTS = [
    ("blank-picture", "the app draws a blank screen while it reports the right screen name", "a-blank-picture-is-FAIL"),
    ("half-size-picture", "the picture has another size than the geometry file", "a-picture-of-the-wrong-size-is-FAIL"),
    ("door-does-nothing", "a door leaves the app on the screen before it", "a-door-that-does-nothing-is-FAIL-naming-both-screens"),
    ("step-refused", "the app refuses a step of a state", "a-refused-step-is-NOT-JUDGED-naming-the-step-and-the-picture-is-still-taken"),
    ("another-screen-under-the-name", "the picture shows the Mailboxes screen (its words) under every state's name, the app reports the right screen", "a-picture-of-another-screen-is-FAIL-naming-the-words-read"),
    ("welcome-under-the-name", "the picture shows the welcome screen under every state's name", "the-welcome-screen-is-FAIL-naming-its-words"),
    ("mac-step-word-not-absent", "\"Step 1 of 10\" is left out of the words that must not be on a phone picture", "the-Mac-first-start-card-step-words-are-FAIL-naming-them"),
    ("mac-privacy-word-not-absent", "\"never leaves this Mac\" is left out of the words that must not be on a phone picture", "the-Mac-first-start-card-privacy-words-are-FAIL-naming-them"),
    ("screen-never-stops", "every picture differs from the one before it (a slide or an animation that never ends)", "a-screen-that-never-stops-is-NOT-JUDGED-never-PASS"),
    ("text-tool-missing", "the text tool is not there or cannot run", "a-missing-text-tool-is-NOT-JUDGED-with-the-tool-words-never-PASS"),
    ("slow-pictures", "each picture takes longer than the ceiling, the screen stands still from the second picture on", "slow-pictures-of-a-screen-that-is-still-from-the-second-picture-PASS-not-NOT-JUDGED"),
    ("caret-only-differs", "a tiny share of pixels differs between two pictures (a blinking caret)", "a-blinking-caret-still-counts-as-still"),
    ("space-ignored", "RIG_SPACE is not read: the full 402x874 picture is kept", "a-space-crops-every-picture-to-its-size-times-the-scale"),
    ("second-picture-not-cropped", "only the first picture of the still check is cropped, so the pictures it compares differ in size and the rules read an uncropped one", "a-space-crops-every-picture-to-its-size-times-the-scale"),
    ("crop-from-the-centre-at-0,0", "RIG_SPACE_AT=0,0 is handed to sips as it is, and sips crops from the centre on 0 0", "the-space-is-centred-unless-RIG_SPACE_AT-says-where"),
    ("space-larger-than-the-screen-passes", "a space larger than the device screen is pictured full size instead of NOT JUDGED", "a-space-larger-than-the-screen-is-NOT-JUDGED-naming-both-sizes"),
    ("space-without-the-size-check", "the device picture's size is not checked before the crop", "a-wrong-sized-device-picture-with-a-space-is-FAIL"),
    ("state-without-words-loaded", "a per-lane state with no must or no absent word is pictured unjudged", "a-lane-state-without-its-words-is-refused-at-load"),
    ("duplicate-state-loaded", "a per-lane state named like another one replaces or doubles it", "a-lane-state-named-like-another-is-refused-at-load"),
    ("type-step-not-sent", "drive skips a `type` step", "a-type-step-sends-the-type-verb-with-its-text-once-per-picture"),
    ("type-step-with-two-texts-loaded", "a `type` step with more than a text is accepted", "a-malformed-type-step-is-refused-at-load"),
    ("lane-file-missing-or-broken", "a part's file is missing or does not load: its screens are never pictured", "the-real-lane-files-load-whole-and-every-part-has-its-file"),
    ("wait-clicks", "a `wait` step clicks the control instead of reading it", "a-wait-step-never-clicks"),
    ("wait-never-fails", "a `wait` for a control that never answers passes", "a-wait-for-a-control-that-never-answers-FAILS-naming-it"),
    ("empty-mark-ignored-for-blank", "a blank picture without the empty mark passes", "a-blank-picture-without-the-empty-mark-still-FAILS"),
    ("must-hides-absent", "a picture with a missing must word and an absent word reports only one", "both-the-missing-and-the-absent-words-are-reported-in-one-line"),
    ("blank-fail-without-app-state", "a blank picture's FAIL line does not carry the app's own state", "a-blank-picture-FAIL-line-carries-the-app-state-at-the-shot"),
    ("decisions-again-missing", "the AI settings list has no second shot of decisions after agents, or it differs from the first", "the-ai-settings-list-shoots-decisions-again-after-agents-with-the-same-words-and-the-same-first-steps"),
    ("welcome-state-walked-out", "a state flagged \"welcome\" is still walked out of the welcome by the leave path", "a-welcome-state-is-pictured-on-the-welcome-and-not-walked-out"),
    ("welcome-words-held-against-a-welcome-state", "a welcome state's picture fails on the welcome words", "a-welcome-state-is-pictured-on-the-welcome-and-not-walked-out"),
    ("stuck-phone-not-caught", "the welcome word set no longer holds the words of screen 6 (the old set was kept)", "an-unflagged-state-on-a-stuck-welcome-still-FAILS-naming-the-welcome-words"),
    ("reset-skipped-between-states", "the runner runs `fixture reset` only before the first state of a theme, so a state's inputs leak into the next", "every-state-in-every-theme-starts-from-a-fixture-reset"),
    ("coverage-counts-pictures", "the coverage line counts pictures, not distinct frames", "the-coverage-line-counts-distinct-frames-with-a-picture"),
    ("drawing-not-in-the-caption", "the picture page leaves the drawing number out of a tile's caption", "the-page-prints-the-drawing-number-in-each-caption"),
    ("lane-file-does-not-replace-the-built-in", "a part's file entry with a built-in state's name is refused or doubles it", "a-lane-file-replaces-the-built-in-state-of-its-name"),
    ("numeric-drawing-ignored", "a `drawing` written as a number is ignored, so its frame is never counted", "a-numeric-drawing-in-an-entry-is-read-as-its-frame"),
    ("welcome-judged-by-the-word", "the runner takes the screen word `iphone-inbox` as the welcome being left while the step row says `first`", "a-welcome-step-not-done-is-NOT-JUDGED-whatever-the-screen-word-says"),
    ("parent-pictured-under-the-state-name-passes", "a state's absent list holds no word of its parent screen, so the parent's picture (the inbox under the open mail) passes", "the-parent-screen-pictured-under-a-state-name-is-FAIL"),
    ("parent-review-blind", "the review of the lists finds no state whose words the parent screen also holds", "the-review-names-the-old-open-mail-words"),
    ("key-element-not-required", "a state's `all` words are ignored: a control cut off or off the screen passes on its other words", "a-state-whose-key-element-is-not-read-is-FAIL"),
    ("now-token-typed-as-is", "`{now+N}` is sent to the app as written", "a-now-token-is-the-runs-clock-plus-seconds"),
    ("themes-ignored", "--themes dark still pictures both themes", "themes-dark-pictures-only-the-dark-theme"),
    ("deadline-ignored", "--deadline is read but the run keeps its 900 s", "a-deadline-option-is-the-run-limit"),
    ("drawing-none-counted", "a state marked drawing none still counts for the frame its caption starts with", "a-state-with-drawing-none-counts-for-no-frame"),
    ("sparse-page-called-blank", "a picture on which every wanted word was read is still failed as blank at 90 % one colour", "a-sparse-page-with-every-wanted-word-read-is-not-blank"),
    ("blank-with-a-missing-word-passes", "a one-colour picture passes when some wanted word was not read", "a-one-colour-picture-with-a-wanted-word-missing-is-still-blank"),
    ("stack-record-dropped", "a FAIL or NOT JUDGED line carries no navigation record and no .stack.txt file is written", "a-failed-picture-carries-the-navigation-record-on-its-line-and-in-a-file"),
    ("tab-by-position", "a `tab` step clicks the first tab instead of the one named", "a-tab-step-clicks-the-tab-its-row-names-not-a-number"),
    ("blocked-state-fails", "a state whose `blocked_on` verb the app refuses is FAIL on its words instead of NOT JUDGED", "a-state-blocked-on-a-verb-the-app-refuses-is-NOT-JUDGED-naming-it"),
    ("first-flag-ignored", "a state flagged \"first\" still waits for its screen to stand still, so a countdown is NOT JUDGED", "a-first-state-on-a-screen-that-never-stops-is-judged-on-its-first-picture"),
    ("first-picture-before-arrival", "a state flagged \"first\" is judged on the very first picture, taken while the page is still sliding in", "a-first-state-waits-for-its-screen-to-arrive-before-its-picture"),
    ("search-open-without-its-field-words", "the built-in search open state wants no word only the raised typing field shows, so a keyboard with no field passes", "the-search-open-state-wants-the-raised-field-with-its-cancel-and-placeholder"),
    ("key-over-the-field-not-seen", "the box check never fails a key drawn over the typing field", "a-key-over-the-field-is-FAIL-naming-the-key"),
    ("id-review-blind", "the id review names no retired id", "a-retired-id-is-named-by-the-id-review-and-a-served-or-built-one-is-not"),
    ("duo-wants-the-column-word", "a Duo search state with the keyboard up wants \"Cancel\" read, which the word-drop rule does not draw there (the set of three does not fit above the keyboard)", "the-duo-search-states-with-the-keyboard-up-want-no-column-word"),
    ("duo-list-in-the-normal-folder", "the Duo column states sit in checks/phone-shots.d, so the phone round runs them without the Duo's space", "the-normal-run-does-not-read-the-duo-list"),
    ("stack-wait-removed", "the runner clicks the next door and takes the picture without waiting for the stack to settle", "a-door-waits-for-the-stack-to-settle-before-the-picture"),
    ("stack-never-settles-passes", "a stack that never settles is pictured and judged anyway", "a-stack-that-never-settles-is-NOT-JUDGED-with-its-record"),
    ("row-region-not-recognised", "a wait on a row region built as \"\\(ax).steps\" is named unserved", "a-row-region-built-on-its-surface-word-is-served-and-a-missing-one-is-not"),
    ("duo-display-not-passed", "the screenshot call leaves out --display when DUO_DISPLAY is set, so a Duo refuses it", "with-DUO_DISPLAY-the-screenshot-passes-the-display-and-the-duo-geometry-is-read"),
    ("arrival-not-required", "a pushed screen counts as arrived on its `built` entry alone, without its `appeared` entry", "a-step-back-and-the-root-are-settled-and-a-push-without-its-appeared-entry-is-not"),
    ("scaled-space-refused", "a space larger than the device screen ends the run NOT JUDGED all instead of picturing the app's scaled box", "a-space-larger-than-the-screen-is-pictured-at-the-frames-scale-with-its-note-and-a-2x-copy"),
    ("shown-top-ignored", "the stack's own shown_top is not read, so an overlay of the inbox (no appeared entry after its last move) never settles", "a-top-the-stack-itself-names-is-arrived-without-a-later-appeared-entry"),
    ("welcome-waits-on-the-stack", "a welcome state waits for a stack that holds the inbox under the quick start", "a-welcome-state-does-not-wait-for-the-stack"),
    ("keyboard-card-not-marked-seen", "the run never writes DidShowContinuousPathIntroduction, so the first-run keyboard card hides the keyboard", "the-first-run-keyboard-card-is-marked-seen-before-the-first-picture"),
    ("shrunk-launch-unmarked", "a launch whose row says scale_ok false marks no line, tile or heading", "a-shrunk-row-marks-every-line-and-a-scale-1-row-and-the-duo-wrapper-mark-none"),
    ("sign-allowance-loose", "the after_sign allowance accepts any extra characters, or a word that is not named", "the-sign-allowance-passes-one-leading-character-for-a-named-word-only"),
    ("pop-never-arrives", "a pop to a page already drawn (the reply closing over the open mail) never counts as arrived", "a-pop-to-a-page-already-drawn-is-arrived-and-a-page-gone-is-not"),
    ("duo-ids-not-moved", "on a Duo the phone's undrawn door ids are clicked as they are", "on-a-duo-the-undrawn-phone-ids-move-to-the-column-keys-and-a-duo-field-overrides-words"),
    ("not-sent-armed-with-a-4xx", "the plain not-sent states arm 451 again", "not-sent-states-arm-a-5xx-refusal-and-the-retry-state-a-4xx-and-the-one-account-search-state-is-listed"),
    ("one-account-search-state-missing", "the one-account search state is not listed", "not-sent-states-arm-a-5xx-refusal-and-the-retry-state-a-4xx-and-the-one-account-search-state-is-listed"),
    ("duo-undo-wants-the-reply", "the duo undo state wants iphone-reply again", "the-duo-undo-state-wants-the-open-mail-and-reads-Undo-send"),
    ("rule-line-without-subject", "the rule-line state shows the default Domain rule again", "the-rule-line-state-picks-subject-and-contains-and-commits-order"),
    ("siri-focus-set-after-open", "the Siri state opens the page without setting the Focus accounts", "the-siri-state-sets-the-focus-accounts-before-it-opens-the-page"),
    ("reply-open-types-nothing", "the reply open states are pictured empty again", "the-reply-open-states-type-the-drawn-words-and-must-read-Draft-kept"),
    ("reply-capsule-not-held", "a state that pictures the reply's Undo capsule no longer clicks the hold door right after Send, so the ring counts down under the picture", "every-state-whose-picture-needs-the-reply-capsule-holds-it-right-after-Send"),
    ("clock-step-not-sent", "the runner drops a clock step", "a-clock-step-is-sent-as-the-clock-verb"),
    ("duo-search-clicks-the-phone-filter", "the Duo run of the one-account search state clicks the phone's Filter id again", "on-a-duo-the-one-account-search-state-clicks-the-columns-filter-key-and-on-the-phone-its-own"),
    ("outbox-waiting-capsule-optional", "outbox-waiting does not require the capsule words, so a picture without it passes", "outbox-waiting-needs-the-capsule-on-the-picture-and-no-loosened-stillness"),
    ("reply-open-wants-reply-to", "the reply open state wants the empty field's hint after the words are typed", "the-reply-open-states-type-the-drawn-words-and-must-read-Draft-kept"),
    ("rule-line-types-before-the-focus", "the rule-line state types without waiting for the value field's focus", "the-rule-line-state-picks-subject-and-contains-and-commits-order"),
    ("crop-mixes-app-origin-with-box-width", "the crop uses the app's origin with the whole test box's width, so the leading edge puts its right edge past the screen", "the-leading-edge-space-is-cropped-from-the-whole-test-box-rig-xy-and-an-older-row-falls-back-to-the-app-box"),
    ("rule-line-without-the-value-door", "the rule-line state types order but never presses the value door, so the typed buffer is never set as the rule's value", "the-rule-line-state-picks-subject-and-contains-and-commits-order"),
    ("siri-state-names-no-own-words", "the Siri state wants only words the inbox also shows", "the-siri-picture-passes-and-the-inbox-taken-for-it-fails"),
    ("widgets-forbid-the-search-words", "the widgets state lists Search or type a command as absent", "the-widgets-picture-with-the-search-widget-words-passes-and-another-screen-with-them-still-fails"),
    ("seconds-only-wait", "a door's wait ends on seconds alone, however few reads it made", "a-slow-door-is-waited-for-by-reads-and-not-only-by-seconds"),
    ("live-space-verb-not-sent", "--live-space crops but never tells the app", "a-live-space-sends-layout.space-once-and-crops-to-it"),
]
def _png(w, h, blank=False, shift=0, dot=False):
    # a drawn picture: bands of 16 greys, so no colour holds more than a sixteenth of it; a blank one: one white; shift moves the bands (a screen in motion);
    # dot: a few black pixels low on the page (a caret)
    def line(y):
        if blank:
            return b"\xff" * w
        v = bytes([(((y + shift) * 16 // h) % 16) * 17]) * w
        return (v[:w // 2] + b"\x00" * 2 + v[w // 2 + 2:]) if dot and y > h * 0.5 and y < h * 0.5 + 12 else v
    raw = b"".join(b"\x00" + line(y) for y in range(h))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b"")


def selftest():
    import socket
    import threading
    global STATES
    BUILTIN_ALL = dict(ALL_WORDS)          # the built-in states' raised-field words, read by the case below; the fake text tool reads one word per picture, so the run cases below start without them
    ALL_WORDS.clear()
    STATES = list(BUILTIN_STATES)          # the real lane files (checks/phone-shots.d) hold doors this fake app does not know: the selftest runs on the built-in states
    base = tempfile.mkdtemp(prefix="pshot.", dir="/tmp")           # short: a unix socket path is limited to 104 bytes
    wp, hp, _ = geometry()
    bindir = os.path.join(base, "bin"); os.makedirs(bindir)
    png = os.path.join(base, "good.png"); open(png, "wb").write(_png(wp, hp))
    bad = os.path.join(base, "bad.png"); open(bad, "wb").write(_png(wp // 2, hp // 2))
    blank = os.path.join(base, "blank.png"); open(blank, "wb").write(_png(wp, hp, blank=True))
    moving = [os.path.join(base, "move%d.png" % i) for i in (1, 2)]
    for i, m in enumerate(moving): open(m, "wb").write(_png(wp, hp, shift=(i + 1) * 40))
    caret = os.path.join(base, "caret.png"); open(caret, "wb").write(_png(wp, hp, dot=True))
    log = os.path.join(base, "xcrun.log")
    cnt = os.path.join(base, "count")
    with open(os.path.join(bindir, "xcrun"), "w") as f:
        f.write('#!/bin/sh\necho "xcrun $*" >> "%s"\nif [ "$3" = screenshot ] || [ "$4" = screenshot ]; then\n  src="%s"; [ -n "${FAKE_BAD_PNG:-}" ] && src="%s"; [ -n "${FAKE_BLANK_PNG:-}" ] && src="%s"\n'
                '  n=$(cat "%s" 2>&1); n=$((n+1)); echo $n > "%s"\n'
                '  if [ -n "${FAKE_MOVING:-}" ]; then if [ $((n %% 2)) = 0 ]; then src="%s"; else src="%s"; fi; fi\n'
                '  if [ -n "${FAKE_LAG:-}" ]; then sleep "$FAKE_LAG"; fi\n'
                '  if [ -n "${FAKE_SLOW:-}" ]; then sleep "$FAKE_SLOW"; if [ "$n" = 1 ]; then src="%s"; fi; fi\n'
                '  if [ -n "${FAKE_CARET:-}" ] && [ $((n %% 2)) = 0 ]; then src="%s"; fi\n'
                '  dst=""; for a in "$@"; do dst="$a"; done\n'
                '  if [ -n "${DUO_DISPLAY:-}" ]; then case "$*" in *--display=*) ;; *) echo "Invalid argument" >&2; exit 1;; esac; fi\n'
                '  cp "$src" "$dst"\nfi\n' % (log, png, bad, blank, cnt, cnt, moving[0], moving[1], moving[0], caret))
    open(cnt, "w").write("0")
    os.chmod(os.path.join(bindir, "xcrun"), 0o755)
    # a fake text tool: prints, for the file <screen>-<state>-<theme>.png, the words in the table (FAKE_OCR_AS picks another file's words)
    table = os.path.join(base, "words.tsv")
    with open(table, "w") as f:
        for st in STATES:
            for th in THEMES:
                f.write("%s-%s-%s.png\t%s\n" % (st[0], st[1], th, " | ".join(["9:41", st[5][0]])))
        f.write("welcome.png\tScan the code from | your Mac | Add your mail\n")
        f.write("macstart.png\tStep 1 of 10 | Welcome to Whoosh | All your inboxes in one fast, quiet window\n")
        f.write("macprivacy.png\tWhoosh | sorted by a model that never leaves this Mac. | Continue\n")
        f.write("mailboxes.png\tEdit | Mailboxes | Unified | All Inboxes | Settings | Labels | Accounts\n")
    with open(os.path.join(bindir, "fakeocr"), "w") as f:
        f.write('#!/bin/sh\nb=$(basename "$1")\nk="${FAKE_OCR_AS:-$b}"\nl=$(grep -F "$k" "%s" | head -1 | cut -f2)\nprintf "%%s\\t%%s\\n" "$1" "$l"\n' % table)
    os.chmod(os.path.join(bindir, "fakeocr"), 0o755)
    state = {"surface": "iphone-inbox", "refuse": None, "clicks": [], "reads": 0, "start": "iphone-welcome-accounts", "stuck": None, "verbs": [], "refuse_verb": None, "delay": 0, "pending": None, "typed": [], "rows_ok": {"iphone-reply.dictate": 0}}
    sock_path = os.path.join(base, "whoosh.sock")
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); srv.bind(sock_path); srv.listen(4)
    NAV = {"iphone-inbox.back": "iphone-mailboxes", "iphone-mailboxes.settings": "iphone-settings", "iphone-inbox.list.row.0": "iphone-thread",
           "iphone-thread.reply": "iphone-reply", "iphone-mailboxes.labels": "iphone-labels-contacts", "iphone-palette.open": "iphone-palette", "iphone-search.open": "iphone-search"}

    def serve():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            buf = b""
            while True:
                try:
                    d = c.recv(65536)
                except OSError:
                    break
                if not d:
                    break
                buf += d
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    q = json.loads(line.decode()); v, a = q["verb"], q.get("args", [])
                    if v == "fixture" and a[:1] == ["reset"]:
                        state["resets"] = state.get("resets", 0) + 1
                        if state.get("step_start") is not None: state["step_row"] = state["step_start"]
                        state["surface"] = "mac-main"; state["reads"] = 0; r = {"ok": True}
                    elif v == "type":
                        state["typed"].append(list(a)); r = {"ok": True}
                    elif v == "clock":
                        state["verbs"].append([v] + list(a)); r = {"ok": True}
                    elif v == "layout.space":
                        state["verbs"].append([v] + list(a))
                        r = {"ok": False, "error": "unknown verb layout.space"} if state["refuse_verb"] == v else {"ok": True}
                    elif v == "click":
                        if a[0] == state["refuse"]:
                            r = {"ok": False, "error": "no such control %s" % a[0]}
                        else:
                            state["clicks"].append(a[0])
                            if a[0] == "iphone-welcome.not-now":
                                state["start"] = state["surface"] = "iphone-inbox"
                                if state.get("step_row") is not None and not state.get("step_stuck"): state["step_row"] = "done"
                            elif a[0] != state["stuck"] and state["surface"] != "iphone-welcome-accounts":
                                if state["delay"] and a[0] in NAV: state["pending"] = [NAV[a[0]], state["delay"]]
                                else: state["surface"] = NAV.get(a[0], state["surface"])
                            r = {"ok": True}
                    elif v == "rows" and a[0] == "iphone-frame.state" and state.get("frame_row") is not None:
                        r = {"ok": True, "rows": [state["frame_row"]]}
                    elif v == "measure":
                        r = {"ok": True, "frame": state["boxes"][a[0]]} if a[0] in state.get("boxes", {}) else {"ok": False, "error": "no measurement at %s" % a[0]}
                    elif v == "rows" and a[0] == "iphone-inbox.tabs":
                        r = {"ok": True, "rows": [{"ax": "iphone-inbox.tabs.0", "id": "all", "title": "Primary"}, {"ax": "iphone-inbox.tabs.2", "id": "needs-reply", "title": "Needs Reply"}]}
                    elif v == "rows" and a[0] == "iphone-welcome.step" and state.get("step_row") is not None:
                        r = {"ok": True, "rows": [{"step": state["step_row"], "scans": 0}]}
                    elif v == "rows" and a[0] == "iphone-root.stack" and state.get("stack_script"):
                        state["stack_reads"] = state.get("stack_reads", 0) + 1
                        sc = state["stack_script"]; r = {"ok": True, "rows": [sc[min(state["stack_reads"] - 1, len(sc) - 1)]]}
                    elif v == "rows" and a[0] in state.get("state_rows", {}):
                        r = {"ok": True, "rows": state["state_rows"][a[0]]}
                    elif v == "rows":
                        state["rows_asked"] = state.get("rows_asked", 0) + 1
                        okk = a[0] in state.get("rows_ok", {}) and state["rows_asked"] > state["rows_ok"][a[0]]
                        r = {"ok": True, "rows": []} if okk else {"ok": False, "error": "no rows at %s" % a[0]}
                    elif v == "fixture" and a[:1] == [state.get("refuse_fixture")]:
                        r = {"ok": False, "error": "unknown fixture verb %s" % a[0]}
                    elif v == "fixture":
                        r = {"ok": True}
                    elif v == "uistate":
                        state["reads"] += 1
                        if state["surface"] == "mac-main" and state["reads"] > 2: state["surface"] = state["start"]
                        if state["pending"]:
                            state["pending"][1] -= 1
                            if state["pending"][1] <= 0: state["surface"], state["pending"] = state["pending"][0], None
                        r = {"ok": True, "state": {"surface": state["surface"]}}
                    else:
                        r = {"ok": False, "error": "unknown verb"}
                    c.sendall((json.dumps(r) + "\n").encode())
            c.close()
    threading.Thread(target=serve, daemon=True).start()

    def once(env_extra=None, refuse=None, screens=None, udid="AAAA", stuck=None, live=None, refuse_verb=None, delay=0, themes=None, deadline=900.0):
        out = os.path.join(base, "out-%d" % len(os.listdir(base)))
        state["refuse"] = refuse; state["stuck"] = stuck; state["clicks"] = []; state["verbs"] = []; state["refuse_verb"] = refuse_verb; state["delay"] = delay; state["pending"] = None; state["typed"] = []; state["rows_asked"] = 0; state["resets"] = 0
        open(log, "w").close()
        open(cnt, "w").write("0")
        env = dict(os.environ, PATH=bindir + os.pathsep + os.environ["PATH"], WHOOSH_SOCKET_DIR=base, RIG_UDID=udid, WHOOSH_OCR_BIN=os.path.join(bindir, "fakeocr"))
        env.update(env_extra or {})
        saved = dict(os.environ); os.environ.clear(); os.environ.update(env)
        try:
            import io, contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = run(out, screens, deadline_s=deadline, live_space=live, themes=themes)
            return rc, buf.getvalue(), out
        finally:
            os.environ.clear(); os.environ.update(saved)

    n = bad_n = 0
    def ok(name, cond):
        nonlocal n, bad_n
        n += 1
        print(("PASS " if cond else "FAIL ") + name)
        if not cond: bad_n += 1

    global STILL_STEP_S, STILL_CEILING_S, STILL_MIN_SHOTS, STILL_HARD_S, _now, _sleep
    clock = [0.0]       # the self-test's clock: it moves only by the still check's own pauses, so the result does not depend on how long a real picture takes
    def fake_sleep(sec): clock[0] += sec
    real_now, real_sleep = _now, _sleep
    _now, _sleep = (lambda: clock[0]), fake_sleep
    STILL_STEP_S, STILL_CEILING_S, STILL_MIN_SHOTS, STILL_HARD_S = 0.05, 1.0, 2, 30.0       # the fake pictures come at once: a short step and ceiling keep the selftest quick
    total = len(STATES) * 2
    rc, text, out = once()
    ok("clean-run-every-state-in-both-themes-passes (%d pictures)" % total, rc == 0 and ("%d checks, 0 failed, 0 not judged" % total) in text)
    ok("pictures-and-index-written", len(os.listdir(os.path.join(out, "pics"))) == total and "iphone-settings / sync-broken / dark" in open(os.path.join(out, "index.html")).read())
    calls = open(log).read().splitlines()
    ok("theme-set-light-then-dark-then-light-back-and-device-named", [c for c in calls if " appearance " in c] == ["xcrun simctl ui AAAA appearance light", "xcrun simctl ui AAAA appearance dark", "xcrun simctl ui AAAA appearance light"])
    ok("no-call-of-open-or-Simulator", not any(c.split()[1:2] not in (["simctl"],) for c in calls) and all(" io AAAA screenshot " in c or " ui AAAA appearance " in c or " spawn AAAA defaults write com.apple.keyboard.preferences DidShowContinuousPathIntroduction " in c for c in calls))
    ok("the-first-run-keyboard-card-is-marked-seen-before-the-first-picture", any(" spawn AAAA defaults write com.apple.keyboard.preferences DidShowContinuousPathIntroduction -bool true" in c for c in calls) and next(i for i, c in enumerate(calls) if " spawn " in c) < next(i for i, c in enumerate(calls) if " screenshot " in c))
    rc, text, out = once(refuse="iphone-settings.row.sync")
    ok("a-refused-step-is-NOT-JUDGED-naming-the-step-and-the-picture-is-still-taken", rc == 1 and "NOT JUDGED iphone-settings/sync-ok/light the app refused a step" in text and "iphone-settings.row.sync" in text and os.path.exists(os.path.join(out, "pics", "iphone-settings-sync-ok-light.png")))
    rc, text, out = once(env_extra={"FAKE_BAD_PNG": "1"})
    ok("a-picture-of-the-wrong-size-is-FAIL", rc == 1 and "FAIL iphone-inbox/list/light reached iphone-inbox; the picture is %dx%d" % (wp // 2, hp // 2) in text and ("%d checks, %d failed" % (total, total)) in text)
    rc, text, out = once(env_extra={"FAKE_BLANK_PNG": "1", "FAKE_OCR_AS": "nothing.png"})
    ok("a-blank-picture-is-FAIL", rc == 1 and "FAIL iphone-thread/open/dark reached iphone-thread; %dx%d; a blank screen: one colour on 100.0 %%" % (wp, hp) in text and ("%d checks, %d failed" % (total, total)) in text)
    rc, text, out = once(udid="")
    ok("no-RIG_UDID-is-NOT-JUDGED-and-exit-1", rc == 1 and "RIG_UDID is not set" in text)
    rc, text, out = once(screens=["iphone-thread"])
    ok("--screens-picks-only-those-screens", rc == 0 and "4 checks, 0 failed, 0 not judged" in text)
    global SURFACE_WAIT_S
    SURFACE_WAIT_S = 1.0
    rc, text, out = once(stuck="iphone-search.open", screens=["iphone-search"])
    ok("a-door-that-does-nothing-is-FAIL-naming-both-screens", rc == 1 and "FAIL iphone-search/open/light the screen is 'iphone-inbox', the state names 'iphone-search'" in text)
    SURFACE_WAIT_S = 6.0
    rc, text, out = once(env_extra={"FAKE_OCR_AS": "mailboxes.png"}, screens=["iphone-settings"])
    ok("a-picture-of-another-screen-is-FAIL-naming-the-words-read", rc == 1 and 'FAIL iphone-settings/home/light reached iphone-settings; the picture shows another screen: ' in text and '"Unified" was read and must not be here' in text and "3 checks, 3 failed" not in text and "6 checks, 6 failed, 0 not judged" in text)
    rc, text, out = once(env_extra={"FAKE_OCR_AS": "welcome.png"}, screens=["iphone-inbox"])
    ok("the-welcome-screen-is-FAIL-naming-its-words", rc == 1 and '"Scan the code", "Add your mail" were read' in text and "2 checks, 2 failed, 0 not judged" in text)
    rc, text, out = once(env_extra={"FAKE_OCR_AS": "macstart.png"}, screens=["iphone-inbox"])
    ok("the-Mac-first-start-card-step-words-are-FAIL-naming-them", rc == 1 and '"Step 1 of 10" was read and must not be here' in text and "2 checks, 2 failed, 0 not judged" in text)
    rc, text, out = once(env_extra={"FAKE_OCR_AS": "macprivacy.png"}, screens=["iphone-inbox"])
    ok("the-Mac-first-start-card-privacy-words-are-FAIL-naming-them", rc == 1 and '"never leaves this Mac" was read and must not be here' in text and "2 checks, 2 failed, 0 not judged" in text)
    rc, text, out = once(env_extra={"FAKE_MOVING": "1"}, screens=["iphone-inbox"])
    ok("a-screen-that-never-stops-is-NOT-JUDGED-never-PASS", rc == 1 and "NOT JUDGED iphone-inbox/list/light reached iphone-inbox; %dx%d; the screen did not stand still in 1 s" % (wp, hp) in text and "PASS" not in text and "2 checks, 0 failed, 2 not judged" in text)
    rc, text, out = once(env_extra={"FAKE_MOVING": "1", "FAKE_LAG": "2"}, screens=["iphone-inbox"])
    ok("a-moving-screen-with-slow-pictures-is-still-NOT-JUDGED-in-the-same-words (the clock is the still check's own, not the machine's)", rc == 1 and "the screen did not stand still in 1 s" in text and "PASS" not in text and "2 checks, 0 failed, 2 not judged" in text)
    _now, _sleep = real_now, real_sleep      # this case is about real time: pictures slower than the ceiling
    STILL_CEILING_S, STILL_MIN_SHOTS = 0.3, 4       # slow pictures: each takes 0.5 s, longer than the ceiling; the screen moves at the first picture only
    rc, text, out = once(env_extra={"FAKE_SLOW": "0.5"}, screens=["iphone-inbox"])
    ok("slow-pictures-of-a-screen-that-is-still-from-the-second-picture-PASS-not-NOT-JUDGED", rc == 0 and "2 checks, 0 failed, 0 not judged" in text and "still after 3 pictures" in text)
    STILL_CEILING_S, STILL_MIN_SHOTS = 1.0, 2
    _now, _sleep = (lambda: clock[0]), fake_sleep
    rc, text, out = once(env_extra={"FAKE_CARET": "1"}, screens=["iphone-inbox"])
    ok("a-blinking-caret-still-counts-as-still", rc == 0 and "2 checks, 0 failed, 0 not judged" in text)
    rc, text, out = once(env_extra={"WHOOSH_OCR_BIN": os.path.join(base, "no-such-tool")}, screens=["iphone-inbox"])
    ok("a-missing-text-tool-is-NOT-JUDGED-with-the-tool-words-never-PASS", rc == 1 and "NOT JUDGED iphone-inbox/list/light" in text and "the text tool %s is missing or not executable" % os.path.join(base, "no-such-tool") in text and "PASS" not in text)
    rc, text, out = once(screens=["iphone-labels-contacts"])
    ok("the-labels-state-is-driven-through-the-inbox-Back-door-then-the-Mailboxes-Labels-row", rc == 0 and "2 checks, 0 failed, 0 not judged" in text)
    ok("the-still-check-keeps-no-extra-file", all(not n.endswith(".next.png") for n in os.listdir(os.path.join(out, "pics"))))
    # ---- the space: every picture is cropped to RIG_SPACE times the scale, and the rules read the cropped picture
    SP = {"RIG_SPACE": "200x400"}                                    # 200x400 points at 3x = 600x1200 pixels, on the 402x874 test phone
    rc, text, out = once(env_extra=SP, screens=["iphone-inbox"])
    sizes = sorted(set(png_size(os.path.join(out, "pics", f)) for f in os.listdir(os.path.join(out, "pics"))))
    ok("a-space-crops-every-picture-to-its-size-times-the-scale (200x400 -> 600x1200, both themes)", rc == 0 and sizes == [(600, 1200)] and "2 checks, 0 failed, 0 not judged" in text and "600x1200" in text)
    rc, text, out = once(env_extra=dict(SP, RIG_SPACE_AT="0,0"), screens=["iphone-inbox"])
    top = open(os.path.join(out, "pics", "iphone-inbox-list-light.png"), "rb").read()
    rc2, text2, out2 = once(env_extra=SP, screens=["iphone-inbox"])
    mid = open(os.path.join(out2, "pics", "iphone-inbox-list-light.png"), "rb").read()
    first = lambda o: small(os.path.join(o, "pics", "iphone-inbox-list-light.png"))[3][0][0]      # the grey of the top row of the cropped picture: 0 at the screen's top, 68 at its centre (the fake bands)
    ok("the-space-is-centred-unless-RIG_SPACE_AT-says-where (RIG_SPACE_AT=0,0 starts at the screen's own corner, not sips's centre; both 600x1200)", rc == 0 and rc2 == 0 and top != mid and first(out) < 10 and first(out2) > 40 and png_size(os.path.join(out, "pics", "iphone-inbox-list-light.png")) == (600, 1200))
    rc, text, out = once(env_extra=dict(SP, RIG_SPACE_AT="300,500"), screens=["iphone-inbox"])
    ok("a-space-placed-outside-the-screen-is-NOT-JUDGED-naming-it", rc == 1 and "NOT JUDGED all: RIG_SPACE_AT=300,500 puts the space 200x400 outside the device screen 402x874" in text and "0 checks, 0 failed, 1 not judged" in text)
    rc, text, out = once(env_extra={"RIG_SPACE": "466x678"}, screens=["iphone-inbox"])
    ok("a-space-larger-than-the-screen-is-NOT-JUDGED-when-the-frame-gives-no-scale (466x678 on 402x874)", rc == 1 and "NOT JUDGED all: the frame's state row gives no origin and scale for the space 466x678" in text and "0 checks, 0 failed, 1 not judged" in text and not os.path.exists(os.path.join(out, "pics", "iphone-inbox-list-light.png")))
    rc, text, out = once(env_extra={"RIG_SPACE": "wide"}, screens=["iphone-inbox"])
    ok("a-malformed-RIG_SPACE-is-NOT-JUDGED-naming-it", rc == 1 and "NOT JUDGED all: the space 'wide' is not <width>x<height> in points" in text)
    rc, text, out = once(env_extra=dict(SP, FAKE_BAD_PNG="1"), screens=["iphone-inbox"])
    ok("a-wrong-sized-device-picture-with-a-space-is-FAIL (the device picture is checked before the crop)", rc == 1 and "FAIL iphone-inbox/list/light reached iphone-inbox; the picture is %dx%d, the geometry says %dx%d" % (wp // 2, hp // 2, wp, hp) in text and "2 checks, 2 failed" in text)
    rc, text, out = once(env_extra=dict(SP, FAKE_BLANK_PNG="1", FAKE_OCR_AS="nothing.png"), screens=["iphone-inbox"])
    ok("the-rules-read-the-cropped-picture: a blank one is FAIL", rc == 1 and "a blank screen: one colour on 100.0 %" in text and "600x1200" in text)
    rc, text, out = once(env_extra=dict(SP, FAKE_OCR_AS="mailboxes.png"), screens=["iphone-inbox"])
    ok("the-rules-read-the-cropped-picture: another screen's words are FAIL", rc == 1 and '"Unified" was read' in text and "2 checks, 2 failed" in text)
    rc, text, out = once(env_extra=dict(SP, FAKE_MOVING="1"), screens=["iphone-inbox"])
    ok("the-rules-read-the-cropped-picture: a screen that never stops is NOT JUDGED", rc == 1 and "the screen did not stand still" in text and "600x1200" in text and "2 checks, 0 failed, 2 not judged" in text)
    rc, text, out = once(live="200x400", screens=["iphone-inbox"])
    ok("a-live-space-sends-layout.space-once-and-crops-to-it (no RIG_SPACE set)", rc == 0 and state["verbs"] == [["layout.space", "200x400"]] and sorted(set(png_size(os.path.join(out, "pics", f)) for f in os.listdir(os.path.join(out, "pics")))) == [(600, 1200)])
    rc, text, out = once(live="200x400", screens=["iphone-inbox"], refuse_verb="layout.space")
    ok("a-live-space-the-app-refuses-is-NOT-JUDGED-naming-the-verb", rc == 1 and "NOT JUDGED all: the app refused `layout.space 200x400`" in text and "0 checks, 0 failed, 1 not judged" in text)
    # ---- a wait counts reads as well as seconds: a door that shows its screen on the fourth read, with no seconds to spare
    SURFACE_WAIT_S = 0.0
    rc, text, out = once(screens=["iphone-search"], delay=3)
    ok("a-slow-door-is-waited-for-by-reads-and-not-only-by-seconds (SURFACE_WAIT_S 0, the screen shows on the 4th read)", rc == 0 and "2 checks, 0 failed, 0 not judged" in text)
    SURFACE_WAIT_S = 6.0
    # ---- per-lane state files: loaded from a folder, refused when a state has no words, a duplicate or a bad file
    lane = os.path.join(base, "lanes"); os.makedirs(lane)
    good = {"screen": "iphone-people", "state": "home", "caption": "People", "steps": [["click", "iphone-inbox.back"], ["click", "iphone-mailboxes.people"]], "want": "iphone-people", "must": ["Contacts"], "absent": ["Unified"]}
    def put(name, data):
        with open(os.path.join(lane, name), "w") as f: f.write(data if isinstance(data, str) else json.dumps(data))
    put("people.json", [good])
    got, errs = load_states(lane, STATES)
    ok("a-lane-file-adds-its-states-with-their-words", errs == [] and len(got) == 1 and got[0][0:2] == ("iphone-people", "home") and got[0][5] == ["Contacts"] and got[0][6] == ["Unified"] and got[0][3] == [("click", "iphone-inbox.back"), ("click", "iphone-mailboxes.people")])
    for k in ("must", "absent"):
        for bad_v in (None, []):
            d = dict(good)
            if bad_v is None: d.pop(k)
            else: d[k] = bad_v
            put("people.json", [d])
            got, errs = load_states(lane, STATES)
            ok("a-lane-state-without-its-words-is-refused-at-load (%s %s)" % (k, "missing" if bad_v is None else "empty"), got == [] and len(errs) == 1 and ("`%s` has no words" % k) in errs[0] and "people.json iphone-people/home" in errs[0])
    put("people.json", [good, good])
    got, errs = load_states(lane, STATES)
    ok("a-lane-state-named-like-another-is-refused-at-load (twice in one file)", len(got) == 1 and len(errs) == 1 and "exists already" in errs[0])
    d = dict(good, screen="iphone-inbox", state="list"); put("people.json", [d])
    got, errs = load_states(lane, STATES)
    ok("a-lane-state-named-like-another-is-refused-at-load (a built-in one)", got == [] and len(errs) == 1 and "exists already" in errs[0])
    put("people.json", "{not json")
    got, errs = load_states(lane, STATES)
    ok("a-lane-file-that-does-not-parse-is-refused-at-load", got == [] and len(errs) == 1 and "cannot be read as JSON" in errs[0])
    put("people.json", [dict(good, steps=[["tap", "x"]])])
    got, errs = load_states(lane, STATES)
    ok("a-lane-state-with-an-unknown-step-is-refused-at-load", got == [] and len(errs) == 1 and "a step is" in errs[0])
    ok("no-lane-folder-is-no-state-and-no-error", load_states(os.path.join(base, "none"), STATES) == ([], []))
    # a lane state is pictured and judged by its own words, like a built-in one
    put("people.json", [dict(good, screen="iphone-inbox", state="lane-extra", steps=[], want="iphone-inbox", must=["Primary"], absent=["Subject"])])
    got, errs = load_states(lane, STATES)
    STATES.extend(got)
    with open(table, "a") as f: f.write("iphone-inbox-lane-extra-light.png\t9:41 | Primary\niphone-inbox-lane-extra-dark.png\t9:41 | Primary\n")
    rc, text, out = once(screens=["iphone-inbox"])
    ok("a-lane-state-is-pictured-and-judged-by-its-words", rc == 0 and "4 checks, 0 failed, 0 not judged" in text and "iphone-inbox/lane-extra/dark" in text)
    rc, text, out = once(env_extra={"FAKE_OCR_AS": "mailboxes.png"}, screens=["iphone-inbox"])
    ok("a-lane-state-on-another-screen-is-FAIL", rc == 1 and "FAIL iphone-inbox/lane-extra/light" in text and "4 checks, 4 failed" in text)
    STATES[:] = list(BUILTIN_STATES)
    # ---- the step kind `type`: the text goes to the socket's `type` verb, once, after the clicks before it, and a malformed one is refused at load
    put("people.json", [dict(good, screen="iphone-search", state="typed", steps=[["click", "iphone-search.open"], ["type", "Li"]], want="iphone-search", must=["Recent"], absent=["Unified"])])
    got, errs = load_states(lane, STATES)
    ok("a-type-step-loads-as-a-step-of-two-words", errs == [] and len(got) == 1 and got[0][3] == [("click", "iphone-search.open"), ("type", "Li")])
    STATES.extend(got)
    with open(table, "a") as f: f.write("iphone-search-typed-light.png\t9:41 | Recent\niphone-search-typed-dark.png\t9:41 | Recent\n")
    rc, text, out = once(screens=["iphone-search"])
    ok("a-type-step-sends-the-type-verb-with-its-text-once-per-picture (2 pictures)", rc == 0 and state["typed"] == [["Li"], ["Li"]] and "iphone-search/typed/light" in text)
    STATES[:] = list(BUILTIN_STATES)
    for bad_step in (["type"], ["type", "a", "b"], ["type", 5]):
        put("people.json", [dict(good, steps=[bad_step])])
        got, errs = load_states(lane, STATES)
        ok("a-malformed-type-step-is-refused-at-load (%r)" % (bad_step,), got == [] and len(errs) == 1 and "a step is" in errs[0])
    # ---- a blank picture's FAIL line carries the app's own state; the AI settings list shoots decisions twice
    state["state_rows"] = {"iphone-inbox.nav": [{"stack": "iphone-inbox", "top": "inbox"}]}
    rc, text, out = once(env_extra={"FAKE_BLANK_PNG": "1", "FAKE_OCR_AS": "nothing.png"}, screens=["iphone-inbox"])
    ok("a-blank-picture-FAIL-line-carries-the-app-state-at-the-shot", rc == 1 and "a blank screen" in text and "app state at the shot: uistate surface=iphone-inbox" in text and '"top": "inbox"' in text)
    state["state_rows"] = {}
    def sai():
        l = json.load(open(os.path.join(SHOTS_DIR, "settingsai.json")))
        ids = [x["state"] for x in l]
        if "decisions" not in ids or "decisions-again" not in ids or "agents" not in ids: return False
        a, b, c = (l[ids.index(k)] for k in ("decisions", "agents", "decisions-again"))
        return ids.index("decisions") == 0 and ids.index("decisions") < ids.index("agents") < ids.index("decisions-again") and all(a[k] == c[k] for k in ("must", "absent", "want")) and c["steps"][:len(a["steps"])] == a["steps"]
    ok("the-ai-settings-list-shoots-decisions-again-after-agents-with-the-same-words-and-the-same-first-steps", sai())
    # ---- a state that stays on the welcome; an unflagged state stuck on it still fails
    put("people.json", [dict(good, screen="iphone-welcome-accounts".replace("-accounts", ""), state="six", steps=[], want="iphone-welcome-accounts", must=["Add your mail"], absent=["Unified"], welcome=True)])
    got, errs = load_states(lane, STATES)
    ok("a-welcome-flag-loads", errs == [] and len(got) == 1 and ("iphone-welcome", "six") in WELCOME_OK)
    STATES.extend(got)
    with open(table, "a") as f: f.write("iphone-welcome-six-light.png\tStep 1 of 10 | Add your mail | Coming soon\niphone-welcome-six-dark.png\tStep 1 of 10 | Add your mail | Coming soon\n")
    state["start"] = "iphone-welcome-accounts"
    rc, text, out = once(screens=["iphone-welcome"])
    ok("a-welcome-state-is-pictured-on-the-welcome-and-not-walked-out (reads Step 1 of 10 and Add your mail)", rc == 0 and "PASS iphone-welcome/six/light" in text and "iphone-welcome.not-now" not in state["clicks"] and "iphone-welcome.skip" not in state["clicks"])
    state["start"] = "iphone-inbox"
    rc, text, out = once(screens=["iphone-welcome"])
    ok("a-welcome-state-is-judged-by-the-screen-it-ends-on-not-by-a-leave", "FAIL iphone-welcome/six/light the screen is 'iphone-inbox', the state names 'iphone-welcome-accounts'" in text)
    WELCOME_OK.clear(); STATES[:] = list(BUILTIN_STATES)
    with open(table, "a") as f: f.write("stuck.png\tStep 1 of 10 | Add your mail | Password\n")
    rc, text, out = once(env_extra={"FAKE_OCR_AS": "stuck.png"}, screens=["iphone-inbox"])
    ok("an-unflagged-state-on-a-stuck-welcome-still-FAILS-naming-the-welcome-words", rc == 1 and '"Add your mail", "Step 1 of 10" were read and must not be here' in text)
    state["start"] = "iphone-inbox"
    # ---- the welcome is left by its own step, not by the screen word
    STATES[:] = list(BUILTIN_STATES); state["start"] = "iphone-inbox"
    state["step_start"] = "first"; state["step_stuck"] = True
    rc, text, out = once(screens=["iphone-thread"])
    ok("a-welcome-step-not-done-is-NOT-JUDGED-whatever-the-screen-word-says", rc == 1 and "NOT JUDGED iphone-thread/open/light the welcome is still up: its step is 'first' while the screen word reads 'iphone-inbox'" in text and "iphone-inbox.list.row.0" not in state["clicks"] and "PASS" not in text)
    state["step_stuck"] = False
    rc, text, out = once(screens=["iphone-thread"])
    ok("a-welcome-whose-step-reaches-done-through-its-own-controls-is-pictured", rc == 0 and "iphone-welcome.not-now" in state["clicks"] and "PASS iphone-thread/open/light" in text)
    state["step_start"] = None; state["step_row"] = None
    # ---- every state in every theme starts from `fixture reset`; the coverage line; the drawing in the caption; a part's file replaces the built-in state
    STATES[:] = list(BUILTIN_STATES)
    state["start"] = "iphone-inbox"
    rc, text, out = once()
    ok("every-state-in-every-theme-starts-from-a-fixture-reset (%d resets)" % total, rc == 0 and state["resets"] == total)
    want_frames = set(drawing_of(st[0], st[1], st[2]) for st in STATES) & set(FRAMES)
    ok("the-coverage-line-counts-distinct-frames-with-a-picture", ("frames of the design with at least one picture: %d of 84" % len(want_frames)) in text and len(want_frames) < len(STATES))
    DRAWING[("iphone-inbox", "list")] = "9"
    rc, text, out = once(screens=["iphone-inbox"])
    ok("the-page-prints-the-drawing-number-in-each-caption", "drawing 9: " in open(os.path.join(out, "index.html")).read())
    DRAWING.clear()
    put("people.json", [dict(good, drawing=19)])
    DRAWING.clear(); got, errs = load_states(lane, STATES)
    ok("a-numeric-drawing-in-an-entry-is-read-as-its-frame", DRAWING.get(("iphone-people", "home")) == "19")
    DRAWING.clear()
    put("people.json", [dict(good, screen="iphone-inbox", state="list", must=["Primary"], absent=["Unified"])])
    got, errs = load_states(lane, STATES, replace_builtin=True)
    ok("a-lane-file-replaces-the-built-in-state-of-its-name", errs == [] and len(got) == 1 and got[0][1] == "list")
    # ---- no key's box crosses the typing field's box
    STATES[:] = [("iphone-search", "foot", "Foot", [], "iphone-inbox", ["Primary"], ["Unified"])]; state["start"] = "iphone-inbox"
    with open(table, "a") as f: f.write("iphone-search-foot-light.png\t9:41 | Primary\niphone-search-foot-dark.png\t9:41 | Primary\n")
    state["frame_row"] = {"foot_drawn": True, "field": "iphone-people.key.field", "keys": ["iphone-people.key.way-out", "iphone-people.key.field-key"]}
    state["boxes"] = {"iphone-people.foot.field": {"x": 60, "y": 800, "w": 280, "h": 44}, "iphone-people.key.way-out": {"x": 8, "y": 800, "w": 44, "h": 44}, "iphone-people.key.field-key": {"x": 200, "y": 800, "w": 44, "h": 44}}
    rc, text, out = once(screens=["iphone-search"])
    ok("a-key-over-the-field-is-FAIL-naming-the-key", rc == 1 and "FAIL iphone-search/foot/light" in text and "the key iphone-people.key.field-key crosses the field's box" in text)
    state["boxes"]["iphone-people.key.field-key"] = {"x": 350, "y": 800, "w": 44, "h": 44}
    rc, text, out = once(screens=["iphone-search"])
    ok("keys-beside-the-field-pass", rc == 0 and "PASS iphone-search/foot/light" in text)
    state["boxes"] = {}
    rc, text, out = once(screens=["iphone-search"])
    ok("a-field-the-app-publishes-no-box-for-is-said-and-not-a-fail", rc == 0 and "not measured: no box for the field" in text)
    state["frame_row"] = None; state["boxes"] = {}
    STATES[:] = list(BUILTIN_STATES)
    # ---- a state on a screen that never stands still: flagged "first" it is judged on its first picture, unflagged it stays NOT JUDGED
    STATES[:] = [("iphone-search", "count", "Count", [], "iphone-inbox", ["Primary"], ["Unified"])]; state["start"] = "iphone-inbox"
    with open(table, "a") as f: f.write("iphone-search-count-light.png\t9:41 | Primary\niphone-search-count-dark.png\t9:41 | Primary\n")
    FIRST_OK.add(("iphone-search", "count"))
    rc, text, out = once(env_extra={"FAKE_MOVING": "1"}, screens=["iphone-search"])
    ok("a-first-state-on-a-screen-that-never-stops-is-judged-on-its-first-picture", rc == 0 and "PASS iphone-search/count/light" in text and "NOT JUDGED" not in text)
    FIRST_OK.clear()
    FIRST_OK.add(("iphone-search", "count"))
    open(log, "w").close()
    rc, text, out = once(env_extra={"FAKE_SLOW": "0.01"}, screens=["iphone-search"])
    shots_taken = sum(1 for ln in open(log).read().splitlines() if " screenshot " in ln)
    ok("a-first-state-waits-for-its-screen-to-arrive-before-its-picture (%d screenshots for 2 pictures)" % shots_taken, rc == 0 and shots_taken >= 4)
    FIRST_OK.clear()
    rc, text, out = once(env_extra={"FAKE_MOVING": "1"}, screens=["iphone-search"])
    ok("an-unflagged-state-on-a-screen-that-never-stops-stays-NOT-JUDGED", rc == 1 and "NOT JUDGED iphone-search/count/light" in text)
    STATES[:] = list(BUILTIN_STATES)
    # ---- a state blocked on a verb the app does not have
    BLOCKED_ON[("iphone-search", "blk")] = "the test engine has no `fixture tab-empty`"
    STATES[:] = [("iphone-search", "blk", "Blocked", [("fixture", "tab-empty", "needs-reply")], "iphone-inbox", ["Never read"], ["Unified"])]; state["start"] = "iphone-inbox"; state["refuse_fixture"] = "tab-empty"
    rc, text, out = once(screens=["iphone-search"])
    state["refuse_fixture"] = None
    ok("a-state-blocked-on-a-verb-the-app-refuses-is-NOT-JUDGED-naming-it", rc == 1 and "NOT JUDGED iphone-search/blk/light blocked on: the test engine has no `fixture tab-empty`" in text and "FAIL iphone-search/blk" not in text)
    BLOCKED_ON.clear(); STATES[:] = list(BUILTIN_STATES)
    # ---- the tab step
    STATES[:] = [("iphone-search", "tabbed", "Tabbed", [("tab", "Needs Reply")], "iphone-inbox", ["Primary"], ["Unified"])]; state["start"] = "iphone-inbox"
    with open(table, "a") as f: f.write("iphone-search-tabbed-light.png\t9:41 | Primary\niphone-search-tabbed-dark.png\t9:41 | Primary\n")
    rc, text, out = once(screens=["iphone-search"])
    ok("a-tab-step-clicks-the-tab-its-row-names-not-a-number", "iphone-inbox.tabs.2" in state["clicks"] and "iphone-inbox.tabs.0" not in state["clicks"])
    STATES[:] = [("iphone-search", "tabbed", "Tabbed", [("tab", "Nowhere")], "iphone-inbox", ["Primary"], ["Unified"])]
    rc, text, out = once(screens=["iphone-search"])
    ok("a-tab-step-with-no-such-tab-is-NOT-JUDGED-naming-it", rc == 1 and "NOT JUDGED iphone-search/tabbed/light no tab named 'Nowhere'" in text)
    STATES[:] = list(BUILTIN_STATES)
    # ---- a space larger than the screen: the frame's box (origin, scale) is cropped, noted, and copied at 2x
    STATES[:] = [b for b in BUILTIN_STATES if b[0] == "iphone-inbox"]; state["start"] = "iphone-inbox"
    state["frame_row"] = {"scale": 0.4227, "origin_x": 0.0, "origin_y": 295.0}
    rc, text, out = once(env_extra={"RIG_SPACE": "951x669"}, screens=["iphone-inbox"], themes=["light"])
    x2 = os.path.join(out, "pics", "iphone-inbox-list-light.x2.png")
    ok("a-space-larger-than-the-screen-is-pictured-at-the-frames-scale-with-its-note-and-a-2x-copy", "NOT JUDGED all" not in text and "pictured at scale 0.42: soft" in text and os.path.exists(x2) and png_size(x2) == (1902, 1338) and png_size(os.path.join(out, "pics", "iphone-inbox-list-light.png")) == (1206, 848))
    state["frame_row"] = None
    STATES[:] = list(BUILTIN_STATES)
    # ---- the Duo: --display=$DUO_DISPLAY on every screenshot, the Duo's own geometry; a plain iPhone keeps the plain call
    STATES[:] = [("iphone-search", "duo", "Duo", [], "iphone-inbox", ["Primary"], ["Unified"])]; state["start"] = "iphone-inbox"
    with open(table, "a") as f: f.write("iphone-search-duo-light.png\t9:41 | Primary\niphone-search-duo-dark.png\t9:41 | Primary\n")
    dw, dh, dg = (lambda e: (lambda g: (int(round(g["window"]["w"] * g.get("density", 1))), int(round(g["window"]["h"] * g.get("density", 1))), g))(json.load(open(os.path.join(ROOT, "docs", "design", "geometry", "iphone-duo-closed.json")))))(None)
    duo_png = os.path.join(base, "duo.png"); open(duo_png, "wb").write(_png(dw, dh))
    open(log, "w").close()
    rc, text, out = once(env_extra={"DUO_DISPLAY": "1", "DUO_DISPLAY_INNER": "3"}, screens=["iphone-search"])
    shot_calls = [ln for ln in open(log).read().splitlines() if " screenshot " in ln]
    ok("with-DUO_DISPLAY-the-screenshot-passes-the-display-and-the-duo-geometry-is-read", bool(shot_calls) and all("--display=1" in ln for ln in shot_calls) and geometry_for_display("1")[0] == dw)
    STATES[:] = list(BUILTIN_STATES)
    # ---- a welcome state shows the quick start over the stack: no wait on it
    STATES[:] = [("iphone-welcome-accounts", "wl", "Welcome", [("click", "iphone-search.open")], "iphone-inbox", ["Primary"], ["Unified"])]; WELCOME_OK.add(("iphone-welcome-accounts", "wl")); state["start"] = "iphone-inbox"
    with open(table, "a") as f: f.write("iphone-welcome-accounts-wl-light.png\t9:41 | Primary\niphone-welcome-accounts-wl-dark.png\t9:41 | Primary\n")
    state["stack_script"] = [{"log": [{"at_ms": 1, "act": "first", "handed": ["iphone-inbox#1"]}, {"at_ms": 2, "act": "pushed", "handed": ["iphone-inbox#1", "iphone-thread#9"]}]}]; state["stack_reads"] = 0
    rc, text, out = once(screens=["iphone-welcome-accounts"], themes=["light"])
    ok("a-welcome-state-does-not-wait-for-the-stack", "did not settle" not in text and "welcome" in text)
    WELCOME_OK.discard(("iphone-welcome-accounts", "wl")); state["stack_script"] = None; STATES[:] = list(BUILTIN_STATES)
    # ---- the closed Duo: column ids for the phone's doors, and a state's own duo words
    os.environ["DUO_DISPLAY"] = "1"
    put("people.json", [dict(good, steps=[["click", "iphone-inbox.back"], ["click", "iphone-search.save"], ["type", "x"]], duo={"must": ["Zed"]})])
    dgot, derrs = load_states(lane, STATES)
    os.environ.pop("DUO_DISPLAY", None)
    pgot, perrs = load_states(lane, STATES)
    ok("on-a-duo-the-undrawn-phone-ids-move-to-the-column-keys-and-a-duo-field-overrides-words", derrs == [] and dgot[0][3][0] == ("click", "iphone-inbox.key.way-out") and dgot[0][3][1] == ("click", "iphone-search.key.tools.1") and dgot[0][5] == ["Zed"] and pgot[0][3][0] == ("click", "iphone-inbox.back") and pgot[0][5] != ["Zed"])
    # ---- "Search or type a command" is a wrong-screen word for the foot's field, not for the widgets page whose search widget says it
    wl = [e for e in load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0] if e[0] == "iphone-outside-widgets"]
    os.environ["WHOOSH_OCR_BIN"] = os.path.join(bindir, "fakeocr")
    with open(table, "a") as f: f.write("wpic.png\tNeeds Reply | Search | Search or type a command\n")
    open(os.path.join(base, "wpic.png"), "wb").write(open(os.path.join(base, "good.png"), "rb").read())
    pw = judge_words(os.path.join(base, "wpic.png"), wl[0][5] if wl else ["x"], wl[0][6] if wl else ["x"])
    pi = judge_words(os.path.join(base, "wpic.png"), ["Primary"], ["Search or type a command"])
    os.environ.pop("WHOOSH_OCR_BIN", None)
    ok("the-widgets-picture-with-the-search-widget-words-passes-and-another-screen-with-them-still-fails", bool(wl) and pw[0] == "PASS" and pi[0] == "FAIL")
    # ---- the Siri preview: its own words pass; a picture of the inbox taken for it fails
    sl2 = [e for e in load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0] if e[0] == "iphone-outside-siri"]
    os.environ["WHOOSH_OCR_BIN"] = os.path.join(bindir, "fakeocr")
    with open(table, "a") as f: f.write("spic.png\tSiri and Shortcuts | Whoosh | 2 acts | Search my mail | New message | Focus | Accounts\nipic.png\tPrimary | Search or type a command | Mailboxes | Needs Reply\n")
    for nm in ("spic.png", "ipic.png"): open(os.path.join(base, nm), "wb").write(open(os.path.join(base, "good.png"), "rb").read())
    ev = ALL_WORDS.get(("iphone-outside-siri", "preview"), ())
    ps = judge_words(os.path.join(base, "spic.png"), sl2[0][5] if sl2 else ["x"], sl2[0][6] if sl2 else ["x"], False, ev)
    pn = judge_words(os.path.join(base, "ipic.png"), sl2[0][5] if sl2 else ["x"], sl2[0][6] if sl2 else ["x"], False, ev)
    os.environ.pop("WHOOSH_OCR_BIN", None)
    sst = [tuple(x) for x in sl2[0][3]] if sl2 else []
    ok("the-siri-state-sets-the-focus-accounts-before-it-opens-the-page", sst[:1] == [("fixture", "intent", "focus", "acc-01,acc-04")] and sst[-1] == ("click", "iphone-outside-siri.preview.open") and len(sst) == 2)
    rs = {e[1]: e for e in list(BUILTIN_STATES) + load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0] if e[0] == "iphone-reply"}
    def _typed(e): return [x[1] for x in e[3] if x[0] == "type"]
    ok("the-reply-open-states-type-the-drawn-words-and-must-read-Draft-kept",
       _typed(rs["open"]) == ["Thanks Karen. 12,000 units works for us, with delivery in week 4. Can you hold the press slot until Tuesday?"] and ("click", "iphone-reply.body") in rs["open"][3]
       and _typed(rs["header-open"]) == ["Thanks Karen. 12,000 units works for us."] and "Draft kept" in ALL_WORDS_BUILTIN.get(("iphone-reply", "open"), ()) and "Reply to" not in ALL_WORDS_BUILTIN.get(("iphone-reply", "open"), ()) and ALL_WORDS.get(("iphone-reply", "header-open")) == ["Draft kept"])
    STATES[:] = [("iphone-mailboxes", "clocked", "Clocked", [("click", "iphone-inbox.back"), ("clock", "advance", "11")], "iphone-inbox", ["Primary"], ["Unified"])]; state["start"] = "iphone-inbox"
    rc, text, out = once(screens=["iphone-mailboxes"], themes=["light"])
    STATES[:] = list(BUILTIN_STATES)
    ob2 = [e for e in load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0] if e[0] == "iphone-mailboxes" and e[1] == "outbox-waiting"]
    cap_all = list(load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0]) + list(load_states(os.path.join(ROOT, "checks", "phone-shots-duo.d"), BUILTIN_STATES, replace_builtin=True)[0])
    def _held(sc, stt):
        e = [x for x in cap_all if x[0] == sc and x[1] == stt]
        if not e: return False
        ids = [x[1] for x in e[0][3] if x[0] == "click"]
        return "iphone-reply.key.act" in ids and ids.index("iphone-reply.key.act") + 1 < len(ids) and ids[ids.index("iphone-reply.key.act") + 1] == "iphone-reply.test-hold-undo"
    ok("every-state-whose-picture-needs-the-reply-capsule-holds-it-right-after-Send",
       _held("iphone-mailboxes", "outbox-waiting") and _held("iphone-thread", "reply-sent") and _held("iphone-thread", "duo-c3-undo")
       and ("iphone-thread", "reply-sent") not in FIRST_OK)
    ok("outbox-waiting-needs-the-capsule-on-the-picture-and-no-loosened-stillness", bool(ob2) and ("iphone-mailboxes", "outbox-waiting") not in FIRST_OK
       and all(w in ALL_WORDS.get(("iphone-mailboxes", "outbox-waiting"), ()) for w in ("Outbox", "Sending to", "Undo")) and not any(x[0] == "clock" for x in ob2[0][3]))
    ok("a-clock-step-is-sent-as-the-clock-verb", ["clock", "advance", "11"] in state["verbs"])
    os.environ["DUO_DISPLAY"] = "1"
    dsr = [e for e in load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0] if e[0] == "iphone-search" and e[1] == "no-match-one-account"]
    os.environ.pop("DUO_DISPLAY", None)
    psr = [e for e in load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0] if e[0] == "iphone-search" and e[1] == "no-match-one-account"]
    dids = [x[1] for x in dsr[0][3] if x[0] == "click"] if dsr else []
    pids = [x[1] for x in psr[0][3] if x[0] == "click"] if psr else []
    ok("on-a-duo-the-one-account-search-state-clicks-the-columns-filter-key-and-on-the-phone-its-own",
       bool(dsr) and "iphone-search.key.tools.0" in dids and "iphone-search.filter" not in dids and dids[-2:] == ["iphone-search.filter.account", "iphone-search.filter.account.acc-04"]
       and bool(psr) and "iphone-search.filter" in pids and "iphone-search.key.tools.0" not in pids)
    g_lead = {"density": 3, "window": {"w": 402, "h": 874}}
    p_lead, _, w_lead = scaled_plan((469, 669), g_lead, {"scale": 0.857142, "origin_x": 72.0, "origin_y": 60.0, "rig_x": 0.0, "rig_y": 60.0})
    p_old, _, w_old = scaled_plan((469, 669), g_lead, {"scale": 0.857142, "origin_x": 0.0, "origin_y": 295.0})
    p_mix, _, w_mix = scaled_plan((469, 669), g_lead, {"scale": 0.857142, "origin_x": 72.0, "origin_y": 60.0})
    ok("the-leading-edge-space-is-cropped-from-the-whole-test-box-rig-xy-and-an-older-row-falls-back-to-the-app-box",
       w_lead is None and p_lead is not None and p_lead[2:] == (180, 0) and w_old is None and p_old is not None and p_old[2:] == (885, 0) and w_mix is not None)
    ok("the-siri-picture-passes-and-the-inbox-taken-for-it-fails", bool(sl2) and sl2[0][2].startswith("72 Siri and Shortcuts: Whoosh, 2 acts as tiles") and "Focus" in sl2[0][5] and "Accounts" in sl2[0][5] and sl2[0][1] == "preview" and bool(ev) and ps[0] == "PASS" and pn[0] == "FAIL")
    # ---- the plain not-sent states arm a permanent refusal (5xx); the retry state keeps its 4xx; the one-account search state is listed
    real_sts = load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0]
    def _code(st):
        return [x[4] for x in st[3] if x[0] == "fixture" and x[1] == "fail-next"]
    ns = {e[1]: _code(e) for e in real_sts if e[0] == "iphone-thread" and e[1].startswith("reply-not-sent")}
    oa = [e for e in real_sts if e[0] == "iphone-search" and e[1] == "no-match-one-account"]
    ok("not-sent-states-arm-a-5xx-refusal-and-the-retry-state-a-4xx-and-the-one-account-search-state-is-listed",
       ns.get("reply-not-sent", [""])[0][:1] == "5" and ns.get("reply-not-sent-details", [""])[0][:1] == "5" and ns.get("reply-not-sent-retry", [""])[0][:1] == "4"
       and bool(oa) and "Search every account" in oa[0][5])
    rl = [e for e in load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0] if e[0] == "iphone-labels-contacts" and e[1] == "rule-line"]
    rids = [x[1] for x in rl[0][3] if x[0] == "click"] if rl else []
    ok("the-rule-line-state-picks-subject-and-contains-and-commits-order", bool(rl) and any(i.endswith(".kind.subject") for i in rids) and any(i.endswith(".op.contains") for i in rids)
       and rl[0][3][-2] == ("type", "order") and rl[0][3][-3] == ("wait", "iphone-labels-contacts.rulesheet.focus") and rl[0][3][-1] == ("click", "iphone-labels-contacts.chain.entry.rule.0.value") and "order" in ALL_WORDS.get(("iphone-labels-contacts", "rule-line"), ()) and "Subject" in rl[0][5])
    # ---- a sign drawn before a word is read glued to it: allowed for a named word, one leading character, and said
    sl = ["USending", "Undo", "XXSending", "Sendingx"]
    os.environ["WHOOSH_OCR_BIN"] = os.path.join(bindir, "fakeocr")
    pj = lambda w, a: judge_words(os.path.join(base, "good.png"), [w], ["Zzz"], False, (), a)
    with open(table, "a") as f: f.write("good.png\tUSending | Undo\n")
    r_named = pj("Sending", ("Sending",)); r_unnamed = pj("Sending", ())
    with open(table, "a") as f: f.write("good2.png\tXXSending | Sendingx\n")
    import shutil as _sh; _sh.copy(os.path.join(base, "good.png"), os.path.join(base, "good2.png"))
    r_two = judge_words(os.path.join(base, "good2.png"), ["Sending"], ["Zzz"], False, (), ("Sending",))
    ok("the-sign-allowance-passes-one-leading-character-for-a-named-word-only", r_named[0] == "PASS" and "read 'USending': a sign before the word" in r_named[1] and r_unnamed[0] == "FAIL" and r_two[0] == "FAIL" and "nearest to the missing word" in r_two[1])
    os.environ.pop("WHOOSH_OCR_BIN", None)
    # ---- a shrunk stand-in launch is marked on every line; scale 1 and the Duo wrapper are not
    STATES[:] = [b for b in BUILTIN_STATES if b[0] == "iphone-inbox"]; state["start"] = "iphone-inbox"
    state["frame_row"] = {"scale": 0.86, "scale_ok": False}
    rc, text, out = once(screens=["iphone-inbox"], themes=["light"])
    m1 = text.count("NOT A DUO PICTURE (shrunk stand-in)") == 1 and "NOT A DUO PICTURE: this launch draws the app in a box shrunk to 0.86" in text and "pictures of a shrunk stand-in" in text and "NOT A DUO PICTURE" in open(os.path.join(out, "index.html")).read()
    state["frame_row"] = {"scale": 1.0, "scale_ok": True}
    rc, text, out = once(screens=["iphone-inbox"], themes=["light"])
    m2 = "NOT A DUO" not in text
    rc, text, out = once(env_extra={"DUO_DISPLAY": "1"}, screens=["iphone-inbox"], themes=["light"])
    m3 = "NOT A DUO" not in text
    state["frame_row"] = {"scale": 1.0}
    rc, text, out = once(screens=["iphone-inbox"], themes=["light"])
    m4 = "scale unknown" in text and "NOT A DUO PICTURE" not in text
    ok("a-shrunk-row-marks-every-line-and-a-scale-1-row-and-the-duo-wrapper-mark-none", m1 and m2 and m3 and m4)
    state["frame_row"] = None; STATES[:] = list(BUILTIN_STATES)
    # ---- the stack must settle before the next door and before the picture
    STATES[:] = [("iphone-search", "paced", "Paced", [("click", "iphone-search.open")], "iphone-search", ["Primary"], ["Unified"])]; state["start"] = "iphone-inbox"
    with open(table, "a") as f: f.write("iphone-search-paced-light.png\t9:41 | Primary\niphone-search-paced-dark.png\t9:41 | Primary\n")
    bad_row = {"log": [{"at_ms": 1, "act": "first", "handed": ["iphone-notes#5"]}, {"at_ms": 2, "act": "pushed", "handed": ["iphone-notes#5", "iphone-thread#237"]},
                       {"at_ms": 3, "act": "built iphone-thread #237 on iphone-notes>iphone-thread", "handed": ["iphone-notes#5", "iphone-thread#237"]}]}
    good_row = {"log": bad_row["log"] + [{"at_ms": 4, "act": "appeared iphone-root.page.iphone-thread #237", "handed": ["iphone-notes#5", "iphone-thread#237"]}]}
    # a step back as the app writes it (ios-local2-round log): the pop hands a shorter path, the system rebuilds the popped screens (built entries never prove arrival); the root hands []
    back_row = {"log": [{"act": "pushed", "at_ms": 1795183609892, "handed": ["iphone-inbox#52", "iphone-thread#66", "iphone-reply#67"]},
                        {"act": "appeared iphone-root.page.iphone-reply #67", "at_ms": 1795183609908, "handed": ["iphone-inbox#52", "iphone-thread#66", "iphone-reply#67"]},
                        {"act": "given", "at_ms": 1795183609339, "handed": ["iphone-inbox#52"]},
                        {"act": "built iphone-reply #65 on iphone-inbox", "at_ms": 1795183609341, "handed": ["iphone-inbox#52"]},
                        {"act": "appeared iphone-root.page.iphone-inbox #52", "at_ms": 1795183609344, "handed": ["iphone-inbox#52"]},
                        {"act": "built iphone-reply #65 on iphone-inbox", "at_ms": 1795183609480, "handed": ["iphone-inbox#52"]}]}
    root_row = {"log": [{"act": "given", "at_ms": 1, "handed": []}, {"act": "built iphone-inbox #1 on ", "at_ms": 2, "handed": []}]}
    top_row = dict(bad_row, shown_top="iphone-root.page.iphone-thread#237")
    pop_row = {"log": [{"act": "pushed", "at_ms": 1, "handed": ["iphone-inbox#36", "iphone-thread#37"]}, {"act": "appeared iphone-root.page.iphone-thread #37", "at_ms": 2, "handed": ["iphone-inbox#36", "iphone-thread#37"]},
                       {"act": "pushed", "at_ms": 3, "handed": ["iphone-inbox#36", "iphone-thread#37", "iphone-reply#38"]}, {"act": "appeared iphone-root.page.iphone-reply #38", "at_ms": 4, "handed": ["iphone-inbox#36", "iphone-thread#37", "iphone-reply#38"]},
                       {"act": "given", "at_ms": 5, "handed": ["iphone-inbox#36", "iphone-thread#37"]}, {"act": "gone iphone-root.page.iphone-reply #38", "at_ms": 6, "handed": ["iphone-inbox#36", "iphone-thread#37"]}], "shown_top": "iphone-root.page.iphone-inbox#36"}
    gone_row = {"log": pop_row["log"][:5] + [{"act": "gone iphone-root.page.iphone-thread #37", "at_ms": 6, "handed": ["iphone-inbox#36", "iphone-thread#37"]}], "shown_top": "iphone-root.page.iphone-inbox#36"}
    ok("a-pop-to-a-page-already-drawn-is-arrived-and-a-page-gone-is-not", stack_arrived(pop_row) and not stack_arrived(gone_row))
    ok("a-top-the-stack-itself-names-is-arrived-without-a-later-appeared-entry", stack_arrived(top_row) and not stack_arrived(dict(bad_row, shown_top="iphone-root.page.iphone-inbox#1")))
    ok("a-step-back-and-the-root-are-settled-and-a-push-without-its-appeared-entry-is-not", stack_arrived(back_row) and stack_arrived(root_row) and not stack_arrived(bad_row) and stack_arrived(good_row))
    state["stack_script"] = [bad_row] * 6 + [good_row]; state["stack_reads"] = 0
    rc, text, out = once(screens=["iphone-search"], themes=["light"])
    ok("a-door-waits-for-the-stack-to-settle-before-the-picture (%d reads of the record)" % state["stack_reads"], rc == 0 and state["stack_reads"] >= 7 and "PASS iphone-search/paced/light" in text)
    state["stack_script"] = [bad_row]; state["stack_reads"] = 0
    rc, text, out = once(screens=["iphone-search"], themes=["light"])
    ok("a-stack-that-never-settles-is-NOT-JUDGED-with-its-record", rc == 1 and "NOT JUDGED iphone-search/paced/light the stack did not settle in 3 s" in text and "pushed" in text and "iphone-thread#237" in text and "quiet for" in text and "top: appeared iphone-root.page.iphone-thread #237 none" in text and "PASS" not in text)
    state["stack_script"] = None; STATES[:] = list(BUILTIN_STATES)
    # ---- the navigation record of a bad picture
    STATES[:] = list(BUILTIN_STATES); state["start"] = "iphone-inbox"
    state["state_rows"] = {"iphone-root.stack": [{"router": "iphone-notes", "drawn": "iphone-mailboxes"}]}
    SURFACE_WAIT_S_SAVED = SURFACE_WAIT_S
    SURFACE_WAIT_S = 1.0
    rc, text, out = once(stuck="iphone-search.open", screens=["iphone-search"])
    SURFACE_WAIT_S = SURFACE_WAIT_S_SAVED
    rec = os.path.join(out, "pics", "iphone-search-open-light.stack.txt")
    ok("a-failed-picture-carries-the-navigation-record-on-its-line-and-in-a-file", "FAIL iphone-search/open/light" in text and '; stack (the last entries): [{"router": "iphone-notes", "drawn": "iphone-mailboxes"}]' in text and os.path.exists(rec) and '"drawn": "iphone-mailboxes"' in open(rec).read())
    state["state_rows"] = {}
    # ---- a sparse page is not a blank one
    STATES[:] = [("iphone-search", "sparse", "Sparse", [], "iphone-inbox", ["Primary"], ["Unified"]), ("iphone-search", "sparse2", "Sparse 2", [], "iphone-inbox", ["Primary", "Second word"], ["Unified"])]
    state["start"] = "iphone-inbox"
    with open(table, "a") as f: f.write("iphone-search-sparse-light.png\t9:41 | Primary\niphone-search-sparse-dark.png\t9:41 | Primary\niphone-search-sparse2-light.png\t9:41 | Primary\niphone-search-sparse2-dark.png\t9:41 | Primary\n")
    rc, text, out = once(env_extra={"FAKE_BLANK_PNG": "1"}, screens=["iphone-search"])
    ok("a-sparse-page-with-every-wanted-word-read-is-not-blank", "PASS iphone-search/sparse/light" in text and "FAIL iphone-search/sparse/light" not in text)
    ok("a-one-colour-picture-with-a-wanted-word-missing-is-still-blank", "FAIL iphone-search/sparse2/light" in text and "a blank screen" in text)
    STATES[:] = list(BUILTIN_STATES)
    # ---- key elements, the clock token, themes, deadline, drawing none
    STATES[:] = list(BUILTIN_STATES); state["start"] = "iphone-inbox"
    ALL_WORDS[("iphone-thread", "open")] = ["Why here?", "Cut Key"]
    rc, text, out = once(screens=["iphone-thread"])
    ok("a-state-whose-key-element-is-not-read-is-FAIL", rc == 1 and "FAIL iphone-thread/open/light" in text and 'a key element of the state is not on the picture: "Cut Key" was not read' in text)
    ALL_WORDS.clear()
    t0 = time.time()
    seen_ms = _now_token("{now+300}")
    ok("a-now-token-is-the-runs-clock-plus-seconds", t0 + 299 <= int(seen_ms) / 1000.0 <= time.time() + 301 and _now_token("x") == "x")
    rc, text, out = once(screens=["iphone-thread"], themes=["dark"])
    ok("themes-dark-pictures-only-the-dark-theme", rc == 0 and "iphone-thread/open/dark" in text and "/light" not in text and "2 checks" in text)
    rc, text, out = once(screens=["iphone-thread"], deadline=-1.0)
    ok("a-deadline-option-is-the-run-limit", rc == 1 and "the deadline of -1s passed" in text)
    DRAWING[("iphone-thread", "open")] = "none"
    ok("a-state-with-drawing-none-counts-for-no-frame", drawing_of("iphone-thread", "open", "23 The open mail") == "")
    DRAWING.clear()
    ok("the-search-open-state-wants-the-raised-field-with-its-cancel-and-placeholder", BUILTIN_ALL.get(("iphone-search", "open")) == ["Cancel", "Search or type a command"] and "Search or type a command" in [b for b in BUILTIN_STATES if (b[0], b[1]) == ("iphone-search", "open")][0][5])
    duo_dir = os.path.join(ROOT, "checks", "phone-shots-duo.d")
    duo_states, duo_errs = load_states(duo_dir, BUILTIN_STATES, replace_builtin=True)
    ok("the-separate-duo-list-loads-whole (%d states; run with WHOOSH_SHOTS_DIR=checks/phone-shots-duo.d RIG_SPACE=466x678 RIG_BAR_EDGE=trailing)" % len(duo_states), duo_errs == [] and len(duo_states) >= 7)
    du = [e for e in duo_states if e[1] == "duo-c3-undo"]
    ok("the-duo-undo-state-wants-the-open-mail-and-reads-Undo-send", duo_errs == [] and len(du) == 1 and du[0][0] == "iphone-thread" and du[0][4] == "iphone-thread" and "Undo send" in du[0][5] and "Send" not in du[0][6])
    ok("the-normal-run-does-not-read-the-duo-list", not any(st[1].startswith("duo-") for st in load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0]))
    # DS1 (the lead, 1 Dec; dev-cca1bed9e duo-shots: iphone-search/pill FAIL '"Cancel" was not read'): on the closed Duo the search's way-out is the
    # column's key (the raised field holds none there, PhoneFootBar.swift:21), and with the keyboard up the column's set does not fit its room, so the
    # word-drop rule draws every key without its word (PhoneColumnLine.swift:72, FL69; the device's own search-save-whole reads "words False"):
    # the Duo's keyboard-up search states want no "Cancel" read; the phone's keep it (its raised field draws the word)
    def raised_words(duo):
        was_env, was_all = os.environ.get("DUO_DISPLAY"), dict(ALL_WORDS)
        try:
            if duo:
                os.environ["DUO_DISPLAY"] = "1"
            else:
                os.environ.pop("DUO_DISPLAY", None)
            ALL_WORDS.clear(); ALL_WORDS.update(ALL_WORDS_BUILTIN)
            got = load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)[0]
            return {st[1]: list(ALL_WORDS.get((st[0], st[1]), ())) for st in got if st[0] == "iphone-search" and st[1] in ("pill", "command", "move-list")}
        finally:
            ALL_WORDS.clear(); ALL_WORDS.update(was_all)
            if was_env is None:
                os.environ.pop("DUO_DISPLAY", None)
            else:
                os.environ["DUO_DISPLAY"] = was_env
    on_duo, on_phone = raised_words(True), raised_words(False)
    ok("the-duo-search-states-with-the-keyboard-up-want-no-column-word (Duo %s; phone %s)" % (on_duo, on_phone),
       len(on_duo) == 3 and all("Cancel" not in w for w in on_duo.values()) and len(on_phone) == 3 and all("Cancel" in w for w in on_phone.values()))
    # ---- every id the lists click is served by the sources of the same tree (a part that renames an id must not leave a list clicking a dead one)
    fake_src = '"iphone-people.key.field" "iphone-people.list.person.\\(i)" "iphone-inbox.list.row." PhoneKeySet.id surface "iphone-people"'
    dead = [("iphone-people", "x", "X", [("click", "iphone-people.foot.field"), ("click", "iphone-people.list.person.0"), ("click", "iphone-people.key.way-out")], "iphone-people", ["a"], ["b"])]
    bad = unserved_ids(dead, fake_src)
    ok("a-retired-id-is-named-by-the-id-review-and-a-served-or-built-one-is-not", len(bad) == 1 and "iphone-people.foot.field" in bad[0])
    rr = [("iphone-labels-contacts", "r", "R", [("wait", "iphone-labels-contacts.steps"), ("wait", "iphone-labels-contacts.gone")], "iphone-labels-contacts", ["a"], ["b"])]
    bad_r = unserved_ids(rr, '"\\(ax).steps": { m in Probe.steps(m) },')
    ok("a-row-region-built-on-its-surface-word-is-served-and-a-missing-one-is-not", len(bad_r) == 1 and "gone" in bad_r[0])
    src_all = ""
    for root_, _dirs, files_ in os.walk(os.path.join(ROOT, "Sources")):
        for fn_ in files_:
            if fn_.endswith(".swift"):
                try:
                    with open(os.path.join(root_, fn_), encoding="utf-8") as fh_: src_all += fh_.read() + "\n"
                except OSError:
                    pass
    joined = all(w in src_all for w in ("iphone-welcome.test-transfer-off", "iphone-reply.dictation.settled", "iphone-welcome.try.field"))      # only a tree that holds the parts' newest ids (the integration tree) can judge every id; an older tree skips the real read
    ids_loaded, _e2 = load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)
    ids_states = [b for b in BUILTIN_STATES if (b[0], b[1]) not in set((r[0], r[1]) for r in ids_loaded)] + ids_loaded
    unserved = unserved_ids(ids_states, src_all) if joined else []
    ok("every-id-the-lists-click-is-served-by-the-sources-of-this-tree (%s%s)" % (("%d unserved" % len(unserved)) if joined else "skipped: this tree lacks the parts' newest ids", (": " + "; ".join(unserved[:4])) if unserved else ""), not unserved)
    # ---- a pass on the parent's words is not a pass
    real_all, _e = load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)
    real_all = [b for b in BUILTIN_STATES if (b[0], b[1]) not in set((r[0], r[1]) for r in real_all)] + real_all
    rv = parent_review(real_all)
    ok("every-list-state-passes-only-on-words-its-parent-does-not-hold (%d states reviewed%s)" % (sum(1 for r in real_all if r[4] in PARENT), ("; offending: " + "; ".join("%s: %s" % x for x in rv)) if rv else ""), rv == [])
    old = [x for x in real_all if (x[0], x[1]) == ("iphone-thread", "open")][0]
    ok("the-review-names-the-old-open-mail-words", parent_review([old[:5] + (["All inboxes", "Why here?", "Reply to", "Done"], ["Archive", "Mailboxes", "Compose"])]) != [])
    with open(table, "a") as f: f.write("inboxpic.png\t19:04 | All inboxes | 31 unread | Primary | Select | Reply to Linea Supply\n")
    STATES[:] = [old]
    rc, text, out = once(env_extra={"FAKE_OCR_AS": "inboxpic.png"}, screens=["iphone-thread"])
    ok("the-parent-screen-pictured-under-a-state-name-is-FAIL", rc == 1 and "FAIL iphone-thread/open/light" in text and '"Primary"' in text and "PASS" not in text)
    STATES[:] = list(BUILTIN_STATES)
    # ---- the step kind `wait`, the mark `empty`, and both word failures in one line
    put("people.json", [dict(good, screen="iphone-search", state="waited", steps=[["click", "iphone-search.open"], ["wait", "iphone-x.late"]], want="iphone-search", must=["Recent"], absent=["Unified"], empty=True)])
    got, errs = load_states(lane, STATES)
    ok("a-wait-step-and-the-empty-mark-load", errs == [] and got[0][3][1] == ("wait", "iphone-x.late") and ("iphone-search", "waited") in EMPTY_OK)
    for bad_step in (["wait"], ["wait", "a", "b"]):
        put("people.json", [dict(good, steps=[bad_step])])
        g2, e2 = load_states(lane, STATES)
        ok("a-malformed-wait-step-is-refused-at-load (%r)" % (bad_step,), g2 == [] and len(e2) == 1 and "a step is" in e2[0])
    EMPTY_OK.clear()
    put("people.json", [dict(good, screen="iphone-search", state="waited", steps=[["click", "iphone-search.open"], ["wait", "iphone-x.late"]], want="iphone-search", must=["Recent"], absent=["Unified"])])
    got, errs = load_states(lane, STATES)
    STATES.extend(got)
    with open(table, "a") as f: f.write("iphone-search-waited-light.png\t9:41 | Recent\niphone-search-waited-dark.png\t9:41 | Recent\n")
    state["rows_ok"] = {"iphone-x.late": 3}
    rc, text, out = once(screens=["iphone-search"])
    ok("a-wait-for-a-control-that-answers-late-passes", rc == 0 and "iphone-search/waited/light" in text)
    ok("a-wait-step-never-clicks", "iphone-x.late" not in state["clicks"])
    state["rows_ok"] = {}
    rc, text, out = once(screens=["iphone-search"])
    ok("a-wait-for-a-control-that-never-answers-FAILS-naming-it", rc == 1 and "FAIL iphone-search/waited/light the control iphone-x.late never answered" in text)
    state["rows_ok"] = {"iphone-x.late": 3}
    rc, text, out = once(env_extra={"FAKE_BLANK_PNG": "1", "FAKE_OCR_AS": "nothing.png"}, screens=["iphone-search"])
    ok("a-blank-picture-without-the-empty-mark-still-FAILS", rc == 1 and "FAIL iphone-search/waited/light" in text and "a blank screen" in text)
    EMPTY_OK.add(("iphone-search", "waited"))
    rc, text, out = once(env_extra={"FAKE_BLANK_PNG": "1"}, screens=["iphone-search"])
    ok("a-blank-picture-with-the-empty-mark-passes-its-words-are-still-read", "PASS iphone-search/waited/light" in text and "FAIL iphone-search/open/light" in text)
    EMPTY_OK.clear()
    with open(table, "a") as f: f.write("both.png\t9:41 | Unified | Sheet\n")
    rc, text, out = once(env_extra={"FAKE_OCR_AS": "both.png"}, screens=["iphone-search"])
    ok("both-the-missing-and-the-absent-words-are-reported-in-one-line", 'none of "Recent" was read; and "Unified" was read and must not be here' in text)
    STATES[:] = list(BUILTIN_STATES)
    # the real lists: every part of the second wave has its file and the lot loads (a broken file would refuse the whole run at load, exit 2)
    real, real_errs = load_states(SHOTS_DIR, BUILTIN_STATES, replace_builtin=True)
    parts = ("labels", "mailboxes", "newmessage", "openmail", "people", "reply", "search", "settingsai", "swipes", "inbox", "settings", "quickstart", "liveactivity")
    ok("the-real-lane-files-load-whole-and-every-part-has-its-file (%d states)" % len(real), real_errs == [] and all(os.path.isfile(os.path.join(SHOTS_DIR, p + ".json")) for p in parts) and len(real) >= 60)
    # the Duo geometry files carry the screens' sizes of the simulator profile
    def pxof(n):
        g = json.load(open(os.path.join(ROOT, "docs", "design", "geometry", "iphone-duo-%s.json" % n)))
        return (g["window"]["w"] * g["density"], g["window"]["h"] * g["density"]), (g["pixels"]["w"], g["pixels"]["h"]), g["display"]
    ok("the-Duo-geometry-files-match-the-simulator-profile (466x678 and 669x951 at 3x = 1398x2034 and 2007x2853)", pxof("closed") == ((1398, 2034), (1398, 2034), "LCD") and pxof("open") == ((2007, 2853), (2007, 2853), "LCD-1"))
    state["surface"] = "x"
    srv.close()
    print("MUTANTS (each broken copy is run above and must turn its case red):")
    for m in MUTANTS:
        print("  | %s | %s | %s |" % m)
    print("selftest: %d cases, %d failed" % (n, bad_n))
    print("%d checks, %d failed, 0 not judged" % (n, bad_n))
    import shutil
    shutil.rmtree(base, ignore_errors=True)
    return 0 if bad_n == 0 else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if STATE_ERRORS:
        for e in STATE_ERRORS:
            print("REFUSED: %s: %s" % (SHOTS_DIR, e))
        print("phone-shots: %d state file problem(s); nothing was pictured" % len(STATE_ERRORS))
        return 2
    if "--rejudge" in argv:
        i = argv.index("--rejudge")
        if i + 1 >= len(argv):
            print("usage: phone-shots.py --rejudge <folder>"); return 2
        return rejudge(argv[i + 1])
    if "--list" in argv:
        for screen, state, caption, steps, want, must, absent in STATES:
            print("%s/%s: %s -> %s  [%s]" % (screen, state, steps, want, caption))
        return 0
    args = [a for a in argv if not a.startswith("--")]
    screens, live = None, None
    if "--screens" in argv:
        i = argv.index("--screens"); screens = argv[i + 1].split(","); args = [a for a in args if a != argv[i + 1]]
    themes, deadline = None, 900.0
    if "--themes" in argv:
        i = argv.index("--themes"); themes = [t for t in argv[i + 1].split(",") if t in THEMES]; args = [a for a in args if a != argv[i + 1]]
        if not themes:
            print("usage: --themes light|dark|light,dark"); return 2
    if "--deadline" in argv:
        i = argv.index("--deadline")
        try:
            deadline = float(argv[i + 1]); args = [a for a in args if a != argv[i + 1]]
        except (IndexError, ValueError):
            print("usage: --deadline <seconds>"); return 2
    if "--live-space" in argv:
        i = argv.index("--live-space")
        if i + 1 >= len(argv):
            print("usage: phone-shots.py <outdir> --live-space WxH"); return 2
        live = argv[i + 1]; args = [a for a in args if a != live]
    if not args:
        print("usage: phone-shots.py <outdir> [--screens a,b] [--themes light|dark] [--deadline S] [--live-space WxH] | --selftest | --list | --rejudge <folder>"); return 2
    return run(args[0], screens, deadline_s=deadline, live_space=live, themes=themes)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
