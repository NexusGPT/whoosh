#!/usr/bin/env python3
"""
duofold: the Duo's fold band (O5) and the half fold as ONE MOTION (ruling D1, the lead, 24 Nov 2026, on the owner's "from closed duo to half
open to open continuity"); docs/TEST-PLAN.md IP-duo-fold-1. The desk (M6) and the deck (M7) are gone: a partly open Duo draws the opened
layout of its space, the closed screen's content in the same places as fully open, the fold's band kept clear.

    WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_SPACE=951x669 RIG_FOLD_BAND=<X,Y,WxH> RIG_POSE=half-open DUOFOLD_BOXES=<file> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/duofold-check.py
    WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_SPACE=951x669 RIG_FOLD_BAND=<X,Y,WxH> DUOFOLD_BOXES=<file> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/duofold-check.py --flat
    python3 checks/duofold-check.py --selftest      the stand-in (no app): the clean model, then each MUTANT of it; exit 0 only when every one reads red

Prints one line per case and last `N checks, F failed, U not judged`. The band and the pose are rig INPUT (the app reads them from its launch arguments, in a
test copy only); the check reads them back from `duo-fold.band`. TWO LAUNCHES of one space and band: the posed one (half open) and the flat one
(open); both draw the two panes around the band, and IP-duofold.closed-content-keeps-its-half compares the mail's box the two launches wrote to
the DUOFOLD_BOXES file (one launch alone: NOT JUDGED). Every frame and box is read in the SPACE's points (the socket answers global points).
Ids: rows duo-fold.band | duo-fold.hinge | iphone-duo.panes | iphone-duo.drawn | iphone-frame.state. The old desk's ids (duo-fold.stage, .desk,
.deck, .last, .deck.card, .desk.ground), its row duo-fold.state and its doors duo-fold.mode.desk|deck must all answer nothing (D1.1).
"""
# MUTANTS: mutant | the case it turns red | the broken copy of the app
# MUT desk-at-half           | IP-duofold.half-open-draws-the-opened-layout, IP-duofold.hinge-draws-the-opened-layout | 5b9be8990: half folded draws the desk
# MUT band-ignored           | IP-duofold.band-clear                 | half folded, the panes leave a hairline in the band
# MUT gap-hairline           | IP-duofold.panes-around-band          | DuoPanesLayout.widths ignores the band (flat)
# MUT mail-moves-at-half     | IP-duofold.closed-content-keeps-its-half | the mail's box half open is not its box open
# MUT desk-registered        | IP-duofold-src.no-desk                | the half fold's own arrangement registered (5b9be8990's DuoPanesRegistration.swift:20)
# MUT hinge-band-moves-the-panes | IP-duofold-src.opened-boxes-at-every-angle | the hinge's band moves the panes (5b9be8990's DuoPanesView.swift:17)
# MUT size-typed             | IP-duofold-src.no-size                | a Duo size (951, 669, 455.5, 495.5) typed in a file of the folder
# MUT sentence-not-in-catalogue | IP-duofold-src.catalogue           | a Words.text( sentence of the folder is not a catalogue key with 14 languages
# MUT two-empty-reader       | IP-duofold.nothing-open (two panes)   | TR2b: the D1 drawing: the empty reader on the right in place of the list (a7a4a7aca's two levels)
# MUT two-mail-by-lines      | IP-duofold.lines-arrive (two panes)   | TR2b: the lines' arrival opens a mail by itself on the right
# MUT two-mail-by-reset      | IP-duofold.reset-opens-a-mail (two panes) | TR2b: a reset with nothing open opens a mail by itself on the right
import json
import os
import re
import socketserver
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

WAIT_S = 15.0
LANGS = ["en", "fr", "es", "pt", "de", "it", "nl", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans"]
# the keys 5b9be8990's desk and deck drew (the reply's and the open mail's own): the stand-in's broken copies draw them in a "desk" half
DESK_IDS = ["iphone-reply.key.way-out", "iphone-reply.key.tools.0", "iphone-reply.key.tools.1", "iphone-reply.key.tools.2", "iphone-reply.key.act"]
DECK_IDS = ["iphone-thread.key.way-out", "iphone-thread.key.snooze", "iphone-thread.key.field.mic", "iphone-thread.key.wheel.down"]
DIR = os.path.join(ROOT, "Sources", "Features", "DuoFold")


class NotJudged(Exception):
    pass


class NotForThisLaunch(Exception):
    """A case that cannot apply to the launch's axis or input (an upright case on a sideways fold, a hinge case while the test gives the pose):
    not counted in that launch's verdict; its line says so."""


CASES = []


def case(cid, mutant, words, mode="main"):
    def deco(fn):
        CASES.append((cid, mutant, words, mode, fn))
        return fn
    return deco


def wait(pred, secs=None, step=0.1):
    end = time.time() + (WAIT_S if secs is None else secs)
    while True:
        v = pred()
        if v or time.time() > end:
            return v
        time.sleep(step)


def band(c):
    r = c.rows("duo-fold.band")[0]
    if not r.get("set") and r.get("band_source") != "middle":
        raise NotForThisLaunch("no band: none injected (RIG_FOLD_BAND) and no middle band of the hinge; the band's cases are for a launch with one")
    return r


def half_by(c):
    """How the app is half folded: "the pose" (the test's RIG_POSE), "the hinge" (the system's hinge partly open), or None."""
    b = (c.rows("duo-fold.band") or [{}])[0]
    if b.get("pose"):
        return "the pose %r" % b.get("pose")
    hinge = ((c.rows("duo-fold.hinge") or [{}])[0]).get("status")
    return "the hinge (%s)" % hinge if hinge == "partly-open" else None


def posed(c):
    r = band(c)
    if not half_by(c):
        raise NotJudged("not half folded: no pose injected and the hinge not partly open (run with RIG_POSE=half-open)")
    return r


# RULING D1 (the lead, 24 Nov, on the owner's words): the half fold has NO SCREEN OF ITS OWN.
# The desk (M6) and the deck (M7) are gone; a partly open Duo draws the opened layout of its space. The ids the old desk and deck served,
# each of which must now answer nothing:
GONE_IDS = ["duo-fold.stage", "duo-fold.desk", "duo-fold.deck", "duo-fold.last", "duo-fold.deck.card", "duo-fold.desk.ground"]
GONE_DOORS = ["duo-fold.mode.desk", "duo-fold.mode.deck"]
OPENED = ("two-panes", "upright-split")


def gone(c, ax):
    try:
        f = c.measure(ax).get("frame")
    except Unreadable:
        return True
    return not f


def door_refused(c, ax):
    try:
        c.click(ax)
    except Unreadable:
        return True
    return False


@case("IP-duofold.half-open-draws-the-opened-layout", "desk-at-half", "half folded (the pose or the hinge partly open) the app draws a screen of "
      "its own (the desk or the deck) instead of the opened layout of its space (ruling D1.1)")
def _(c):
    # CHANGED BECAUSE OF RULING D1 (24 Nov): replaces IP-duofold.pose-arrangements, deck-keys, every-key and test-reset, which asked for the desk
    how = half_by(c)
    if not how:
        raise NotJudged("not half folded: no pose injected and the hinge not partly open (run with RIG_POSE=half-open)")
    arr = (c.rows("iphone-frame.state") or [{}])[0].get("arrangement")
    fold = (c.rows("duo-fold.band") or [{}])[0].get("arrangement")
    d = (c.rows(DRAWN) or [{}])[0]
    desk_items = sorted(str(i.get("id")) for i in d.get("items") or [] if i.get("half") == "desk")
    shown = [ax for ax in GONE_IDS if not gone(c, ax)]
    doors = [ax for ax in GONE_DOORS if not door_refused(c, ax)]
    try:
        state_row = bool(c.rows("duo-fold.state"))
    except Unreadable:
        state_row = False   # the row is not served: what D1.1 asks
    ok = arr in OPENED and fold in OPENED and d.get("arrangement") in OPENED and not desk_items and not shown and not doors and not state_row
    return ok, ("half folded by %s: the frame draws %r, the fold's row says %r, the drawn listing %r; desk items %s; old ids on screen %s; "
                "old doors answered %s; a duo-fold.state row served %s" % (how, arr, fold, d.get("arrangement"), desk_items, shown, doors, state_row))


@case("IP-duofold.band-clear", "band-ignored", "half folded with the test's band, a pane's box stands in the fold's band (O5; the two panes around it)")
def _(c):
    # CHANGED BECAUSE OF RULING D1 (24 Nov): the half fold draws the two panes, so the band is judged on their boxes, as the flat launch does
    b = posed(c)
    if not b.get("set"):
        raise NotForThisLaunch("no band injected (RIG_FOLD_BAND): the hinge's own band is the hinge case's")
    r = (c.rows("iphone-duo.panes") or [{}])[0]
    if not r.get("drawn"):
        return False, "half folded by %s and the two panes are not drawn (iphone-duo.panes drawn=%r)" % (half_by(c), r.get("drawn"))
    lst = to_space(c, {"x": r["list_x"], "y": r["list_y"], "w": r["list_w"], "h": r["list_h"]})
    mail = to_space(c, {"x": r["mail_x"], "y": r["mail_y"], "w": r["mail_w"], "h": r["mail_h"]})
    ins = [n for n, f in (("list", lst), ("mail", mail)) if overlap(f, b, b.get("axis") or "x") > BAND_TOUCH_PT]
    return not ins, "the band %s-%s; the list %s; the mail %s; in the band: %s" % (b["from"], b["to"], lst, mail, ins or "none")


# CLOSED-CONTENT-KEEPS-ITS-HALF reads TWO launches of the same space and band (the posed one and the flat one, checks/iphone/duofold.check):
# each run writes the mail's box it read, under its pose, to the file DUOFOLD_BOXES names; the second run compares. Never one launch alone.
def boxes_file(c):
    v = getattr(c, "boxes_file", None) or os.environ.get("DUOFOLD_BOXES")
    if not v:
        raise NotJudged("no DUOFOLD_BOXES file named: the half-open and the open boxes come from two launches")
    return v


@case("IP-duofold.closed-content-keeps-its-half", "mail-moves-at-half", "the mail's own box (the closed screen's content) is not the same half "
      "open as fully open (ruling D1.1: the screen that filled the closed Duo stays in its half, in the same places)", "boxes")
def _(c):
    # NEW, RULING D1 (24 Nov)
    path = boxes_file(c)
    fs = (c.rows("iphone-frame.state") or [{}])[0]
    p = (c.rows("iphone-duo.panes") or [{}])[0]
    pose = "half" if half_by(c) else "open"
    mail = to_space(c, {"x": float(p.get("mail_x") or 0), "y": float(p.get("mail_y") or 0), "w": float(p.get("mail_w") or 0), "h": float(p.get("mail_h") or 0)})
    space = [fs.get("space_w"), fs.get("space_h")]
    rec = json.load(open(path)) if os.path.exists(path) else {}
    rec[pose] = {"mail": mail, "space": space, "arrangement": fs.get("arrangement")}
    with open(path, "w") as f:
        json.dump(rec, f)
    other = rec.get("open" if pose == "half" else "half")
    if not other:
        raise NotJudged("this launch's %s box written to %s (%s); the other pose's launch not run yet" % (pose, path, mail))
    h, o = rec["half"], rec["open"]
    if h["space"] != o["space"]:
        raise NotJudged("the two launches had other spaces (%s half open, %s open): not the same Duo" % (h["space"], o["space"]))
    diff = {k: round(h["mail"][k] - o["mail"][k], 2) for k in ("x", "y", "w", "h")}
    ok = all(abs(v) <= 0.5 for v in diff.values())
    return ok, "the mail half open %s (%s), open %s (%s); the difference %s" % (h["mail"], h["arrangement"], o["mail"], o["arrangement"], diff)


@case("IP-duofold-src.no-desk", "desk-registered", "the half fold is still an arrangement of its own (the desk or the deck registered, their file, "
      "their keys' doors or the fold's mode doors) (ruling D1.1)", "src")
def _(c):
    # NEW, RULING D1 (24 Nov)
    reg = panes_registration(c)
    feat = fold_text(c, "DuoFoldFeature.swift")
    files = sorted(os.listdir(DIR)) + list(getattr(c, "extra_files", []))
    return missing({"no half-fold arrangement registered": "DuoFoldArrangement" not in reg and "PhoneRegistry.addArrangement(id: PhoneArrangementRule.halfFold" not in reg,
                    "no drawn keys of the fold's": "addDrawnKeys" not in reg,
                    "no desk file": "DuoFoldStage.swift" not in files,
                    "no mode door": '"duo-fold.mode.' not in feat and '"duo-fold.state"' not in feat})


@case("IP-duofold-src.opened-boxes-at-every-angle", "hinge-band-moves-the-panes", "the hinge's middle band moves the two panes (the closed screen's "
      "half changes between half open and open), or the list's text is not kept clear of it (rulings D1.1, D1.3)", "src")
def _(c):
    # NEW, RULING D1 (24 Nov): only the test's band (`--fold-band`) moves the panes; the hinge's band is kept clear by the list's own inset
    v = body(panes_text(c, "DuoPanes/DuoPanesView.swift"), "static func pane(_ space: CGSize) -> PhoneSidePane")
    st = panes_text(c, "DuoPanes/DuoPanesState.swift")
    view = panes_text(c, "DuoPanes/DuoPanesView.swift")
    return missing({"the boxes from the test's band only": "let band = DuoFoldInputs.launch.band" in v
                    and "DuoPanesLayout.widths(app, band: band, column: column)" in v,
                    "the hinge's band clears the list": "DuoPanesLayout.foldClear(DuoFoldInputs.band(for: space), list: size)" in v
                    and ".padding(.trailing, foldClear)" in view
                    and "return min(list, max(0, list - b.from))" in body(st, "static func foldClear(_ band: DuoFoldBand?, list: CGFloat) -> CGFloat")})




def frame(c, ax):
    """A view's frame in the space's own points (the socket's global points less the frame's origin, divided by its scale); None off screen."""
    try:
        f = c.measure(ax).get("frame")
    except Unreadable:
        return None
    return to_space(c, f) if f else None


def to_space(c, f):
    r = c.rows("iphone-frame.state")
    r = r[0] if r else {}
    s, ox, oy = (r.get("scale") or 1.0), (r.get("origin_x") or 0.0), (r.get("origin_y") or 0.0)
    return {"x": (f["x"] - ox) / s, "y": (f["y"] - oy) / s, "w": f["w"] / s, "h": f["h"] / s}


def meets(f, b, axis):
    lo, hi = (f["x"], f["x"] + f["w"]) if axis == "x" else (f["y"], f["y"] + f["h"])
    return hi > b["from"] and lo < b["to"]


# A ROUNDING, NOT AN OVERLAP (round 9, the lead: on 831090e10 the row and its ground ended at 291.50000000000006 + 82.0 = 373.50000000000006
# against the band's start read at rest, 373.5: they touch, 6e-14 apart, and `meets` counted that as inside). The conversion of a global box
# into the space's points (origin 81.99999999999994, the scale) leaves errors near 1e-13; one device pixel is 1/3 pt. A box is in the band only
# when it overlaps it by more than BAND_TOUCH_PT: far above that float error, under the smallest real overlap the device showed (0.17 pt).
BAND_TOUCH_PT = 0.01


def overlap(f, b, axis):
    """How far a box reaches into the band, in points (0 when it only touches it or stands outside)."""
    lo, hi = (f["x"], f["x"] + f["w"]) if axis == "x" else (f["y"], f["y"] + f["h"])
    return max(0.0, min(hi, b["to"]) - max(lo, b["from"]))


@case("IP-duofold-src.no-size", "size-typed", "a Duo size or the band's numbers are typed in the code (the layout comes from the space and the band it is given)", "src")
def _(c):
    bad = []
    for f in sorted(os.listdir(DIR)):
        if f.endswith(".swift"):
            for n, line in enumerate(open(os.path.join(DIR, f), encoding="utf-8").read().splitlines(), 1):
                code = line.split("//")[0]
                if re.search(r"\b(951|669|455\.5|495\.5)\b", code):
                    bad.append("%s:%d" % (f, n))
    if getattr(c, "inject_size", False):
        bad.append("Injected.swift:1")
    return not bad, "no Duo size in the folder" if not bad else "typed: %s" % bad


@case("IP-duofold-src.catalogue", "sentence-not-in-catalogue", "a sentence of the folder is not a catalogue key with its 14 languages", "src")
def _(c):
    lits = {}
    for f in sorted(os.listdir(DIR)):
        if f.endswith(".swift"):
            for m in re.finditer(r'Words\.text\(\s*"((?:[^"\\]|\\.)*)"', open(os.path.join(DIR, f), encoding="utf-8").read()):
                lits.setdefault(m.group(1), f)
    if getattr(c, "inject_nokey", False):
        lits["A sentence nobody put in the catalogue"] = "Injected.swift"
    cat = getattr(c, "catalogue", None)
    if cat is None:
        cat = json.load(open(os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings"), encoding="utf-8")).get("strings", {})
    bad = []
    for k, f in sorted(lits.items()):
        have = (cat.get(k) or {}).get("localizations", {})
        got = [l for l in LANGS if (have.get(l) or {}).get("stringUnit", {}).get("value")]
        if len(got) < len(LANGS):
            bad.append("%r (%s): %d of 14" % (k, f, len(got)))
    return not bad, ("all %d sentences are catalogue keys with 14 languages" % len(lits)) if not bad else "%d not in the catalogue: %s" % (len(bad), bad[:3])


# ---- the system's hinge (the lead, 22 Nov; since ruling D1 a real half fold draws the opened layout) ------------------------------------

FOLD_BAND_PT = 40.0   # the drawings' band (iphone-duo-s1 O5): DuoFoldMetrics.bandWidth


def panes_registration(c):
    """The panes part's registration (it registers the half fold and its drawn keys' doors), or the self-test's broken copy of it."""
    t = open(os.path.join(ROOT, "Sources", "Features", "DuoPanes", "DuoPanesRegistration.swift"), encoding="utf-8").read()
    patch = getattr(c, "src_patch", None)
    if patch and patch[0] == "DuoPanesRegistration.swift":
        t = t.replace(patch[1], patch[2])
    return t


def panes_text(c, rel):
    """A Swift file under Sources/Features (`rel`, e.g. DuoPanes/DuoPanesActs.swift) as written, or the self-test's broken copy of it."""
    t = open(os.path.join(ROOT, "Sources", "Features", rel), encoding="utf-8").read()
    patch = getattr(c, "src_patch", None)
    if patch and patch[0] == rel:
        t = t.replace(patch[1], patch[2])
    return t


@case("IP-duofold-src.reader-empty-in-the-pass", "reader-empty-reads-drawn", "the reader's empty state reads `panes.drawn` or the stored context, written after the pass in which the half fold gave way: that pass draws the frame's column of the inbox's keys beside the list (device 6560c668f by the hinge)", "src")
def _(c):
    # round 6 (24 Nov): duofold-half-device on 6560c668f, at once after the reset: 'two-panes', reader 'iphone-inbox', Select 2 and Filter 2
    a = panes_text(c, "DuoPanes/DuoPanesActs.swift")
    u = panes_text(c, "DuoUpright/DuoUprightView.swift")
    right, now = body(a, "static func rightIsEmpty(_ m: AppModel) -> Bool"), body(a, "static func arrangementNow() -> String")
    upright = body(u, "static func readerEmpty(_ m: AppModel) -> Bool")
    return missing({"the two panes' empty reader on the pass's arrangement": "arrangementNow() == PhoneArrangementRule.twoPanes" in right and "panes.drawn" not in right,
                    "the pass's arrangement is the frame's rule on the space": "PhoneArrangementRule.drawn(for: PhoneFrameState.shared.context.space)" in now,
                    "the upright empty reader on the pass's arrangement": "DuoPanesActs.arrangementNow() == PhoneArrangementRule.uprightSplit" in upright
                    and "context.arrangement" not in upright})


@case("IP-duofold-src.mail-event-when-m1-can-act", "mail-event-before-drawn", "the panes' event for the empty reader beside lines turns true in the reset's pass, while M1's first guard (`panes.drawn`) still returns: nothing fires again and no mail opens after the reset (device 23c4ecfa3, both fold launches)", "src")
def _(c):
    # round 7 (24 Nov): reset-opens-a-mail FAILED on 23c4ecfa3 (1192e6574), 'two-panes', reader 'empty' for 3 s; it passed on 6560c668f, where
    # the event read `panes.drawn` through rightIsEmpty and turned true when `drawn` did
    a = panes_text(c, "DuoPanes/DuoPanesActs.swift")
    want, keep = body(a, "static func wantsAMail(_ m: AppModel) -> Bool"), body(a, "static func keepAMailOpen(_ m: AppModel)")
    return missing({"M1's first guard is `drawn`": "guard panes.drawn else { return }" in keep,
                    "the event holds that guard": "DuoPanesState.shared.drawn && rightIsEmpty(m)" in want,
                    "the empty reader still on the pass's arrangement": "guard arrangementNow() == PhoneArrangementRule.twoPanes" in body(a, "static func rightIsEmpty(_ m: AppModel) -> Bool")})


def fold_text(c, name):
    """A Swift file of the fold's folder as written, or the self-test's broken copy of it (`src_patch`: file, text, broken text)."""
    t = open(os.path.join(DIR, name), encoding="utf-8").read()
    patch = getattr(c, "src_patch", None)
    if patch and patch[0] == name:
        t = t.replace(patch[1], patch[2])
    return t


def body(text, head):
    i = text.find(head)
    if i < 0:
        return ""
    depth, j = 0, text.find("{", i)
    for k in range(j, len(text)):
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        if depth == 0:
            return text[i:k + 1]
    return text[i:]


def missing(found):
    gone = sorted(k for k, ok in found.items() if not ok)
    return not gone, "all there" if not gone else "missing: %s" % gone


@case("IP-duofold-src.hinge-api", "hinge-unguarded", "the hinge's types are used without their availability check (iOS 27.1) or without UIKit", "src")
def _(c):
    h = fold_text(c, "DuoFoldHinge.swift")
    return missing({"one reader, among the root's ambient views": "PhoneRegistry.addAmbient { Color.clear.duoFoldHinge() }" in fold_text(c, "DuoFoldRegistration.swift"),
                    "the reader at the view's size": "background { DuoFoldHingeReader().accessibilityHidden(true) }" in h and "frame(width: 0, height: 0)" not in h,
                    "UIKit on iOS": "#if os(iOS)\nimport UIKit\n#endif" in h,
                    "guarded": "if #available(iOS 27.1, *) {" in h and "@available(iOS 27.1, *)\nextension DuoFoldHinge.Status" in h,
                    "the interaction": "v.addInteraction(UIHingeInteraction { _, update in" in h,
                    "nil outside a hinge hierarchy": "guard let hinge = update.hinge else { DuoFoldHinge.shared.take(.none, angle: 0); return }" in h,
                    "status and angle": "DuoFoldHinge.Status(hinge.status), angle: Double(hinge.angle)" in h})


@case("IP-duofold-src.status-alone-observed", "angle-observed", "the hinge's angle is observed by views (a moving hinge redraws the panes each frame)", "src")
def _(c):
    h = body(fold_text(c, "DuoFoldHinge.swift"), "final class DuoFoldHinge")
    return missing({"angle not observed": "@ObservationIgnored private(set) var angle" in h,
                    "status written only when it changes": "if status != now { status = now }" in h})


@case("IP-duofold-src.input-overrides-the-hinge", "hinge-over-input", "the system's hinge wins over the test's `--pose` or `--fold-band`", "src")
def _(c):
    b = fold_text(c, "DuoFoldBand.swift")
    half, band_ = body(b, "@MainActor static var halfFolded: Bool"), body(b, "@MainActor static func band(for space: CGSize) -> DuoFoldBand?")
    return missing({"the pose first": half.find("if let p = launch.pose?.lowercased() {") >= 0
                    and half.find("if let p = launch.pose?.lowercased() {") < half.find("return DuoFoldHinge.shared.status == .partlyOpen"),
                    "the band first": band_.find("if let b = launch.band { return b }") >= 0
                    and band_.find("if let b = launch.band { return b }") < band_.find("guard launch.pose == nil, DuoFoldHinge.shared.status == .partlyOpen")})


@case("IP-duofold-src.middle-band", "band-at-the-edge", "with the hinge partly open and no band given, the band is not centred on the screen's middle along the fold's axis (the space's place on the screen taken off)", "src")
def _(c):
    b = body(fold_text(c, "DuoFoldBand.swift"), "@MainActor static func band(for space: CGSize) -> DuoFoldBand?")
    return missing({"the fold's axis (the screen's shape)": "let along = foldAxis(space)" in b
                    and "let tallest = readings.max { $0.height / $0.width < $1.height / $1.width } ?? space" in fold_text(c, "DuoFoldBand.swift"),
                    "the drawings' width": "let w = min(DuoFoldMetrics.bandWidth, length)" in b,
                    "on the screen's middle": "let from = foldCenter(along, space) - w / 2" in b
                    and "return along == .vertical ? (screen.midY - s.origin.y) / k : (screen.midX - s.origin.x) / k" in fold_text(c, "DuoFoldBand.swift")})


# the device's angle read as closed / open; the app's angle against the device's: TWO INSTRUMENTS (AXe's read-back 85.4, the system's 92.6 on
# the real Duo, dev-ed28b5cac): the status must match; the angle fails only beyond 15 degrees (the lead's ruling of 22 Nov)
HINGE_CLOSED_DEG, HINGE_OPEN_DEG, HINGE_SAME_DEG = 10.0, 170.0, 15.0


def device_hinge(c):
    """The hinge the device REALLY has, in degrees, told by the launch (DUOFOLD_DEVICE_HINGE, the lead's run sets it from AXe's own answer); the
    stand-in's `device_hinge`. Without it a hinge case cannot be judged: it reads NOT JUDGED, never a pass (upright-u5: the app read none at
    85.4 degrees and the case passed)."""
    v = getattr(c, "device_hinge", None)
    if v is None:
        v = os.environ.get("DUOFOLD_DEVICE_HINGE")
    if v in (None, ""):
        raise NotJudged("the launch tells no device hinge (DUOFOLD_DEVICE_HINGE): the app's reading of the real hinge cannot be judged")
    return float(v)


def hinge_state(c):
    r = c.rows("duo-fold.hinge")
    if not r:
        raise NotJudged("the app serves no `rows duo-fold.hinge` (the hinge's row is not in this build)")
    r = r[0]
    if r.get("source") != "system":
        raise NotForThisLaunch("the pose is the test's input (source %r): the hinge cases are for a launch with no RIG_POSE, the hinge set by the film tool" % r.get("source"))
    return r


def hinge_seen(c, h):
    """The app's reading against the device's: the status the device's angle means, and the angle within HINGE_SAME_DEG. None when alike,
    else the two readings."""
    import math
    dev = device_hinge(c)
    want = "closed" if dev <= HINGE_CLOSED_DEG else ("open" if dev >= HINGE_OPEN_DEG else "partly-open")
    app_deg = math.degrees(float(h.get("angle") or 0))
    if h.get("status") != want:
        return "the status differs: the device's hinge %.1f degrees (%s); the app reads %s at %.1f degrees" % (dev, want, h.get("status"), app_deg)
    if abs(app_deg - dev) > HINGE_SAME_DEG:
        return "the angle differs by more than %.0f degrees: the device's %.1f, the app's %.1f (status %s on both)" % (HINGE_SAME_DEG, dev, app_deg, want)
    return None


@case("IP-duofold.hinge-draws-the-opened-layout", "desk-at-half", "a real half fold (the hinge partly open) draws a screen of its own, not "
      "the opened layout of its space; or fully open does (ruling D1.1)", "hinge")
def _(c):
    # CHANGED BECAUSE OF RULING D1 (24 Nov): was IP-duofold.hinge-drives-the-desk (partly open drew the desk)
    h = hinge_state(c)
    unseen = hinge_seen(c, h)
    if unseen:
        return False, unseen
    import math
    arr = (c.rows("iphone-frame.state") or [{}])[0].get("arrangement")
    fold = (c.rows("duo-fold.band") or [{}])[0].get("arrangement")
    ok = arr in OPENED and fold in OPENED
    return ok, "hinge %s: the device's %.1f degrees, the app's %.1f: the frame draws %r, the fold's row %r" % (
        h.get("status"), device_hinge(c), math.degrees(float(h.get("angle") or 0)), arr, fold)


@case("IP-duofold.hinge-middle-band", "band-not-middle", "a real half fold with no band given keeps no band, or one off the middle of the space", "hinge")
def _(c):
    h = hinge_state(c)
    unseen = hinge_seen(c, h)   # the device's hinge the launch tells (DUOFOLD_DEVICE_HINGE): never judged against nothing
    if unseen:
        return False, unseen
    b = c.rows("duo-fold.band")[0]
    if b.get("set"):
        raise NotForThisLaunch("a band is the test's input (RIG_FOLD_BAND): the middle rule is for a launch with none")
    if h.get("status") != "partly-open":
        return b.get("band_source") == "none", "hinge %s: band_source %s (none wanted)" % (h.get("status"), b.get("band_source"))
    # ON THE SCREEN'S FOLD (the lead, dev-77ab7d081 on the real Duo upright: the band centred in the safe space stood at 499.5 for the fold at
    # 475.5). THE REFERENCE IS A BOX THAT IS THE SCREEN (dev-0fcaafead: this case read the frame's clear layer's top, 82, with the device's
    # height, 951, two boxes mixed, and judged against 557.5): the screen box the app read (`fold_screen`, its window: origin 0, the device's
    # size) and, along y, the frame's device height (`screen_h`, root/frame PhoneFrameFeature.swift:153) as a second witness; both must agree.
    # The fold's middle is turned ONCE into the view's points (less the frame's origin, by its scale) and compared with the band's centre,
    # within 1 point; both are printed in the screen's points too.
    fs = c.rows("iphone-frame.state")[0]
    sc = fs.get("scale") or 1.0
    x = b.get("axis") == "x"
    box = b.get("fold_screen") if isinstance(b.get("fold_screen"), list) and len(b.get("fold_screen")) == 4 else None
    if not box or not float(box[2]) or not float(box[3]):
        raise NotJudged("the app serves no screen box it read for the fold (`fold_screen` %r, path %r)" % (b.get("fold_screen"), b.get("fold_path")))
    s0, slen = float(box[0 if x else 1]), float(box[2 if x else 3])
    device_h = float(fs.get("screen_h") or 0)
    if b.get("fold_path") != "window":   # the fold read from anything but the screen (the frame's layer, the rest tables) is the fault itself
        return False, ("the fold read by the path %r from %s, not the screen (the frame's device height %s): band %s to %s"
                       % (b.get("fold_path"), [round(float(v), 1) for v in box], device_h or None, b.get("from"), b.get("to")))
    if not x and device_h and abs(s0 + slen - device_h) > 1:
        raise NotJudged("two screens disagree: the app's window ends at %.1f, the frame's device height is %.1f" % (s0 + slen, device_h))
    origin = float(fs.get("origin_x" if x else "origin_y") or 0)
    fold_view = (s0 + slen / 2 - origin) / sc            # the screen's middle in the view's points
    mid, width = (b["from"] + b["to"]) / 2, b["to"] - b["from"]
    ok = (b.get("band_source") == "middle" and b.get("fold_path") == "window" and abs(mid - fold_view) * sc <= 1
          and abs(width - FOLD_BAND_PT) <= 0.5)
    kt = float(fs.get("keyboard_top") or 0)
    return ok, ("band %s to %s (%s) along %s, centre %.1f against the fold %.1f in the view's points; on the screen %.1f to %.1f, centre %.1f "
                "against the screen's middle %.1f (the screen %s read by the path %r, the frame's device height %s, origin %.1f, scale %s; %s)"
                % (b.get("from"), b.get("to"), b.get("band_source"), b.get("axis"), mid, fold_view, origin + b["from"] * sc, origin + b["to"] * sc,
                   origin + mid * sc, s0 + slen / 2, [round(float(v), 1) for v in box], b.get("fold_path"), device_h or None, origin, sc,
                   "the keyboard's top %.1f" % kt if kt else "the keyboard down: no second witness"))


# ---- THE HALF FOLD WITH NOTHING TO OPEN (the lead's R4 of 24 Nov; the owner's first picture, build 75f72d98e: Cancel, Write a draft, Attach a
# file, Dictate and Send in a row beside the clock, no message written, no account). The app's own listing of what each half draws (`rows
# iphone-duo.drawn`, Sources/Features/DuoPanes/DuoPanesDrawn.swift), never a picture; counted as checks/duopanes-check.py counts it.
DRAWN = "iphone-duo.drawn"
WRITING_WORDS = ("Cancel", "Write a draft", "Attach a file", "Dictate", "Send")
TWO, UPRIGHT_SPLIT = "two-panes", "upright-split"


def drawn_facts(c, head=True):
    """What the Duo draws, counted from the app's served listing. A build that serves no listing gives what it does serve (the frame's
    arrangement, mode, keys and field; the fold's own row): a red."""
    try:
        rows = c.rows(DRAWN)
    except Unreadable as e:
        rows, why = [], str(e)
    else:
        why = "no row"
    if not rows:
        fs = (c.rows("iphone-frame.state") or [{}])[0]
        return {"served": "no rows %s (%s)" % (DRAWN, why), "frame_arrangement": fs.get("arrangement"), "frame_mode": fs.get("mode"),
                "frame_keys": fs.get("keys"), "fold": (c.rows("duo-fold.band") or [{}])[0].get("arrangement")}
    row = rows[0]
    items = row.get("items") or []
    def n(word):
        return sum(1 for i in items if i.get("word") == word)
    facts = {"arrangement": row.get("arrangement"), "inbox": n("inbox"), "field": n("field"), "Compose": n("Compose"), "Mailboxes": n("Mailboxes"),
             "reader": row.get("reader"), "empty_readers": row.get("empty_readers"),
             "reader_holds": sorted(str(i.get("id")) for i in items if i.get("half") == "reader"),
             "column_or_top": sorted(str(i.get("id")) for i in items if i.get("half") in ("column", "top")),
             "writing_keys": sorted(str(i.get("id")) for i in items if i.get("word") in WRITING_WORDS or str(i.get("id", "")).startswith("iphone-reply.key."))}
    if head:
        facts.update(title=n("title"), Select=n("Select"), Filter=n("Filter"))
    return facts


def nothing_open_want(arrangement):
    """R4: the half fold not taken, the space's ordinary layout with R2's or R3's facts (the upright split's title, Select and Filter are
    the upright check's own case, checks/duoupright-check.py upright-inbox-head-once)."""
    want = {"arrangement": arrangement, "inbox": 1, "field": 1, "Compose": 1, "Mailboxes": 1, "reader": "empty", "empty_readers": 1,
            "reader_holds": ["iphone-duo.reader.empty"], "column_or_top": [], "writing_keys": []}
    if arrangement == UPRIGHT_SPLIT:
        # MOVED, unit D1b (the lead's rule of 16:1x): upright the list on top takes the whole space: no empty reader, nothing in a reader's half
        want.update(reader="iphone-inbox", empty_readers=0, reader_holds=[])
    if arrangement == TWO:
        # UNIT TR2b (the lead, 1 Dec): THE TWO-LEVELS RULE (a7a4a7aca, 24 Nov, "opened on the list, the list keeps the right half and Mailboxes
        # stands left"): nothing opens by itself, the reader's half holds the list. The facts that rule names, nothing of the layout's own
        # boxes (the fields and the keys' halves depend on the column and the space: the device served field 2 and the keys in the column)
        want = {"arrangement": arrangement, "inbox": 1, "Compose": 1, "Mailboxes": 1, "reader": "iphone-inbox", "empty_readers": 0,
                "writing_keys": [], "title": 1, "Select": 1, "Filter": 1}
    return want


TWO_KEYS = ("arrangement", "inbox", "Compose", "Mailboxes", "reader", "empty_readers", "writing_keys", "title", "Select", "Filter")


@case("IP-duofold.nothing-open", "desk-without-writing", "half folded with nothing open, the desk draws the five writing keys though nothing is written (the owner's first picture)")
def _(c):
    # half folded by the test's pose or by the real hinge (as pose-arrangements reads it); the sample engine lists no account (FixtureVerbs.swift:104),
    # read for 5 s at most until the facts stand; the accounts back and the reset after, whatever the verdict
    hinge = ((c.rows("duo-fold.hinge") or [{}])[0]).get("status")
    if not (c.rows("duo-fold.band") or [{}])[0].get("pose") and hinge != "partly-open":
        raise NotJudged("not half folded: no pose injected and the app's hinge reads %r (run with RIG_POSE=half-open, or the hinge partly open)" % hinge)
    c.send("fixture", "accounts", "none")
    try:
        end = time.time() + min(WAIT_S, 5.0)
        while True:
            got = drawn_facts(c)
            arr = got.get("arrangement")
            want = nothing_open_want(arr if arr in (TWO, UPRIGHT_SPLIT) else TWO)
            if arr == UPRIGHT_SPLIT:
                got = {k: v for k, v in got.items() if k not in ("title", "Select", "Filter")}
            elif arr == TWO:
                got = {k: v for k, v in got.items() if k in TWO_KEYS}
            if got == want or time.time() > end:
                break
            time.sleep(0.1)
    finally:
        c.send("fixture", "accounts", "all")
        c.send("fixture", "reset")
    return got == want, "half folded by %s; served %s; wanted %s" % ("the pose" if hinge != "partly-open" else "the hinge", got, want)


ARRIVE_S = 3.0   # R7: lines arriving in an empty list open a mail within 3 s (read every 0.1 s, each read judged)


def inbox_twice(row):
    """The inbox's own things (ids starting `iphone-inbox`) drawn more than once in one served listing, by word: {} when each stands once."""
    counts = {}
    for i in row.get("items") or []:
        if str(i.get("id", "")).startswith("iphone-inbox"):
            counts[i.get("word")] = counts.get(i.get("word"), 0) + 1
    return {w: n for w, n in counts.items() if n > 1}


@case("IP-duofold.lines-arrive", "desk-over-the-inbox", "half folded, the accounts' lines arrive and no mail opens: the half fold is taken over the inbox, its foot gone (91d238ed3's `foldHasWork` counted a row to open)")
def _(c):
    # R1b, R4 and R7 (24 Nov): no account (the half fold not taken, waited 5 s), then every account back; each listing read for 3 s:
    # never the inbox's things twice, the opened layout kept. UNIT TR2b (the lead, 1 Dec): in BOTH opened layouts no mail opens by itself
    # (two panes: the two-levels rule of a7a4a7aca, the list keeps the right half; upright: unit D1b's rule of 16:1x), so EVERY read of the
    # 3 s is judged: a mail in the reader's half at any read is a mail opened by itself
    hinge = ((c.rows("duo-fold.hinge") or [{}])[0]).get("status")
    if not (c.rows("duo-fold.band") or [{}])[0].get("pose") and hinge != "partly-open":
        raise NotJudged("not half folded: no pose injected and the app's hinge reads %r (run with RIG_POSE=half-open, or the hinge partly open)" % hinge)
    want = {"inbox_twice": {}, "mail_open": False, "opened_layout": True}
    c.send("fixture", "accounts", "none")
    try:
        wait(lambda: drawn_facts(c).get("reader") in ("empty", "iphone-inbox"), min(WAIT_S, 5.0))
        c.send("fixture", "accounts", "all")
        start, twice, reads, last, mail = time.time(), {}, 0, {}, False
        while True:
            rows = c.rows(DRAWN)
            if not rows:
                got = {"served": "no rows %s" % DRAWN}
                break
            last, reads = rows[0], reads + 1
            for w, n in inbox_twice(last).items():
                twice[w] = max(n, twice.get(w, 0))
            mail = mail or last.get("reader") == "iphone-thread"
            if time.time() - start >= ARRIVE_S:
                got = {"inbox_twice": twice, "mail_open": mail, "opened_layout": last.get("arrangement") in OPENED}
                break
            time.sleep(0.1)
    finally:
        c.send("fixture", "accounts", "all")
        c.send("fixture", "reset")
    return got == want, "served %s after %d reads, %.2f s (last arrangement %r, reader %r); wanted %s" % (
        got, reads, time.time() - start, last.get("arrangement"), last.get("reader"), want) if "served" not in got else "served %s; wanted %s" % (got, want)


def writing_without_reply(row):
    """The five writing keys (or any iphone-reply.key.*) drawn while the served top is not the reply: R4 said plainly (24 Nov)."""
    if row.get("reader") == "iphone-reply":
        return []
    return sorted(str(i.get("id")) for i in row.get("items") or []
                  if i.get("word") in WRITING_WORDS or str(i.get("id", "")).startswith("iphone-reply.key."))


@case("IP-duofold.lines-no-writing-keys", "writing-keys-over-the-inbox", "half folded with lines in the list and nothing written, the desk draws the five writing keys over the inbox (the lead's device s46, picture 01, bed0025be)")
def _(c):
    # R4 said plainly (24 Nov): accounts present, nothing opened by hand (`fixture reset`), read at once and again after one second: no writing
    # key unless the served top is the reply, the inbox's own things once
    hinge = ((c.rows("duo-fold.hinge") or [{}])[0]).get("status")
    if not (c.rows("duo-fold.band") or [{}])[0].get("pose") and hinge != "partly-open":
        raise NotJudged("not half folded: no pose injected and the app's hinge reads %r (run with RIG_POSE=half-open, or the hinge partly open)" % hinge)
    c.send("fixture", "accounts", "all")
    c.send("fixture", "reset")
    reads = []
    for pause in (0.0, 1.0):
        time.sleep(pause)
        rows = c.rows(DRAWN)
        if not rows:
            return False, "served no rows %s" % DRAWN
        r = rows[0]
        reads.append({"writing_keys": writing_without_reply(r), "inbox_twice": inbox_twice(r), "arrangement": r.get("arrangement"), "reader": r.get("reader")})
    ok = all(x["writing_keys"] == [] and x["inbox_twice"] == {} for x in reads)
    return ok, "read at once and after 1 s: %s" % reads


@case("IP-duofold.reset-opens-a-mail", "reset-no-mail", "half folded, after a reset with nothing open the reader's half is not the list (an empty reader, or a mail opened by itself)")
def _(c):
    # CHANGED BECAUSE OF RULING D1 (24 Nov), then UNIT TR2b (the lead, 1 Dec): after a reset with nothing open, in BOTH opened layouts the
    # list stays where the rule puts it and no mail opens by itself (two panes: the two-levels rule of a7a4a7aca, the list keeps the right
    # half; upright: D1b's rule of 16:1x, the list on top). Accounts present, `fixture reset`, every read of 3 s judged.
    if not half_by(c):
        raise NotJudged("not half folded: no pose injected and the hinge not partly open (run with RIG_POSE=half-open)")
    c.send("fixture", "accounts", "all")
    c.send("fixture", "reset")
    start, twice, reads, last, mail = time.time(), {}, 0, {}, False
    while True:
        rows = c.rows(DRAWN)
        if not rows:
            return False, "served no rows %s" % DRAWN
        last, reads = rows[0], reads + 1
        for w, n in inbox_twice(last).items():
            twice[w] = max(n, twice.get(w, 0))
        mail = mail or last.get("reader") == "iphone-thread"
        if time.time() - start >= ARRIVE_S:
            break
        time.sleep(0.1)
    got = {"mail_opened_by_itself": mail, "reader": last.get("reader"), "opened_layout": last.get("arrangement") in OPENED, "inbox_twice": twice}
    want = {"mail_opened_by_itself": False, "reader": "iphone-inbox", "opened_layout": True, "inbox_twice": {}}
    return got == want, "served %s after %d reads, %.2f s (last arrangement %r); wanted %s" % (got, reads, time.time() - start, last.get("arrangement"), want)


def run_cases(c, modes):
    out = []
    for cid, _m, _w, mode, fn in CASES:
        if mode not in modes:
            continue
        try:
            ok, d = fn(c)
            out.append((cid, "PASS" if ok else "FAIL", d))
        except NotForThisLaunch as e:
            out.append((cid, "NOT FOR THIS LAUNCH", str(e)))
        except NotJudged as e:
            out.append((cid, "NOT JUDGED", str(e)))
        except Unreadable as e:
            out.append((cid, "NOT JUDGED", "a read or an act failed: %s" % e))
        except (KeyError, IndexError, TypeError, ValueError) as e:
            out.append((cid, "FAIL", "reply shape: %s %s" % (type(e).__name__, e)))
    return out


def report(res, left=None):
    for cid, v, d in res:
        print("%-34s %-10s %s" % (cid, v, d))
    if left is not None:   # the state the check leaves, just above the count (a leftover shows in the log)
        print("state left: %s" % left)
    res = [r for r in res if r[1] != "NOT FOR THIS LAUNCH"]   # a case that cannot apply to this launch is not counted (its line says so)
    f = sum(1 for r in res if r[1] == "FAIL")
    u = sum(1 for r in res if r[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(res), f, u))
    return 1 if (f or u or not res) else 0


# ---- the stand-in -------------------------------------------------------------------------------------------------------------------

class Model:
    """Answers as the rig phone does: boxes and frames in GLOBAL points, the 951 pt space drawn at 402 / 951 from an origin (0, 62). Since
    ruling D1 (24 Nov) the half fold draws the opened layout: the posed launch draws the two panes around the injected band, as the flat one;
    the hinge's launch (669 by 835 upright, the hinge partly open) the upright split. The mutant `desk-at-half` is 5b9be8990's app: the desk
    (arrangement half-fold, the fold's row "desk", the desk's ids on screen, its mode doors, the duo-fold.state row)."""
    SCALE, OX, OY = 402.0 / 951.0, 0.0, 62.0

    def g(self, x, y, w, h):
        # THE DEVICE'S OWN SHAPE of a `measure` reply's frame (Sources/App/WindowControl.swift:56, iOS: a published frame)
        return {"x": self.OX + x * self.SCALE, "y": self.OY + y * self.SCALE, "w": w * self.SCALE, "h": h * self.SCALE, "source": "published"}

    def __init__(self, mut):
        self.mut = set(mut)
        self.flat = "flat" in self.mut   # the flat launch: no pose, the two panes drawn around the band
        self.hinge = "hinge" in self.mut   # no input: the system's hinge partly open (the film tool's 90 degrees), no band given
        self.open = "hinge-open" in self.mut   # fully open (the film tool's 180)
        self.desk = "desk-at-half" in self.mut and not self.flat and not self.open   # 5b9be8990: the half fold draws the desk

    def handle(self, verb, args):
        if verb == "rows":
            return {"ok": True, "rows": self.rows(args[0])}
        if verb == "measure":
            return self.measure(args[0])
        if verb == "click":
            return self.click(args[0])
        if verb == "fixture":
            if args[:1] == ["reset"]:
                self.reset_seen = True
                # round 6: the reset under the half fold with lines takes the mail away for one pass, then M1 opens a mail
                self.passing = not self.no_accounts_now() and not self.flat
                self.stuck_empty = self.passing and "event-before-drawn" in self.mut
            if args[:1] == ["accounts"]:
                self.arrived = args[1:] == ["all"] and getattr(self, "no_accounts", False)   # unit D1c: the lines arrive after none
                self.no_accounts = args[1:] == ["none"]   # FixtureVerbs.swift:104: no account, no row; the open mail goes (R5)
                self.arrived_no_mail = not self.no_accounts and "desk-over-the-inbox" in self.mut
            return {"ok": True}
        return {"ok": False, "error": "unknown verb"}

    def arrangement(self):
        if self.desk:
            return "half-fold"
        return "upright-split" if self.hinge or "upright-main" in self.mut else "two-panes"

    def rows(self, ax):
        if ax == "duo-fold.state":
            # 5b9be8990's row (DuoFoldFeature.swift: deck, last, desk_place); since D1 not served
            return [{"ax": ax, "deck": False, "last": "", "desk_place": "under-the-fold"}] if self.desk else []
        if self.hinge and ax == "duo-fold.hinge":
            if "hinge-unseen" in self.mut:   # upright-u5: the device at 85.4 degrees, the app reading none at 0
                return [{"status": "none", "angle": 0.0, "source": "system", "half_folded": False}]
            if self.open:
                return [{"status": "open", "angle": 3.1416, "source": "system", "half_folded": False}]
            return [{"status": "partly-open", "angle": 1.5708, "source": "system", "half_folded": True}]
        if ax == "duo-fold.hinge":
            return [{"status": "none", "angle": 0.0, "source": "system" if self.flat else "input", "half_folded": not self.flat}]
        if self.hinge and self.open and ax == "duo-fold.band":
            return [{"set": False, "from": 0.0, "to": 0.0, "pose": "", "axis": "", "band_source": "none", "arrangement": self.arrangement()}]
        if self.hinge and ax == "duo-fold.band":
            src = "none" if "band-not-middle" in self.mut else "middle"
            # the space 82 in from the screen's start and 34 short of its end (the real Duo, dev-77ab7d081): the band on the screen's middle
            safe = "band-in-the-safe-middle" in self.mut or "band-off-the-fold" in self.mut
            lo = (835.0 - FOLD_BAND_PT) / 2 if safe else 951.0 / 2 - 82.0 - FOLD_BAND_PT / 2
            path = "layer" if "band-in-the-safe-middle" in self.mut else "window"
            screen = [0.0, 82.0, 669.0, 835.0] if path == "layer" else [0.0, 0.0, 669.0, 951.0]
            return [{"set": False, "from": 0.0 if src == "none" else lo, "to": 0.0 if src == "none" else lo + FOLD_BAND_PT, "pose": "",
                     "arrangement": "desk" if self.desk else self.arrangement(), "axis": "" if src == "none" else "y", "band_source": src,
                     "fold_path": path, "fold_screen": screen}]
        if self.hinge and ax == "iphone-frame.state":
            return [{"scale": 1.0, "origin_x": 0.0, "origin_y": 82.0, "space_w": 669.0, "space_h": 835.0, "screen_x": 0.0, "screen_y": 82.0,
                     "screen_w": 669.0, "screen_h": 951.0, "keyboard_top": 0.0, "arrangement": self.arrangement()}]
        if ax == "duo-fold.band":
            return [{"set": True, "from": 455.5, "to": 495.5, "pose": "" if self.flat else "half", "axis": "x", "band_source": "input",
                     "arrangement": "desk" if self.desk else self.arrangement(), "half_folded": not self.flat}]
        if ax == "iphone-frame.state":
            return [{"scale": self.SCALE, "origin_x": self.OX, "origin_y": self.OY, "space_w": 951.0, "space_h": 669.0, "arrangement": self.arrangement()}]
        if ax == "iphone-duo.panes":
            if self.desk:   # 5b9be8990: the desk's side pane, the panes not drawn, the stack in the upright half
                l, r = self.g(0, 0, 0, 0), self.g(0, 0, 455.5, 669)
                return [{"drawn": False, "list_x": l["x"], "list_y": l["y"], "list_w": l["w"], "list_h": l["h"],
                         "mail_x": r["x"], "mail_y": r["y"], "mail_w": r["w"], "mail_h": r["h"]}]
            narrow = "gap-hairline" in self.mut or ("band-ignored" in self.mut and not self.flat)
            hi = 475.5 if narrow else 495.5
            lo = 475.0 if narrow else 455.5
            if "mail-moves-at-half" in self.mut and not self.flat:   # the hinge's band moved the mail half open: 10 points over
                hi += 10.0
            l, r = self.g(0, 0, lo, 669), self.g(hi, 0, 951 - hi, 669)
            return [{"drawn": True, "list_x": l["x"], "list_y": l["y"], "list_w": l["w"], "list_h": l["h"],
                     "mail_x": r["x"], "mail_y": r["y"], "mail_w": r["w"], "mail_h": r["h"]}]
        if ax == "iphone-duo.drawn":
            return [self.drawn()]
        return []

    def drawn(self):
        """`rows iphone-duo.drawn` of the stand-in (DuoPanesDrawn): the opened layout at every pose since D1; the broken copies draw the desk."""
        if "upright-main" in self.mut:
            return self.drawn_upright()
        items = []
        arr = "upright-split" if self.hinge else "two-panes"
        def add(half, ax, word):
            items.append({"half": half, "id": ax, "word": word})
        def inbox(half):
            add(half, "iphone-inbox", "inbox")
            for ax, word in (("iphone-inbox.title", "title"), ("iphone-inbox.back", "emblems"), ("iphone-inbox.select", "Select"), ("iphone-inbox.filter", "Filter")):
                add(half, ax, word)
        def list_foot():
            for ax, word in (("iphone-inbox.key.way-out", "Mailboxes"), ("iphone-inbox.key.field", "field"), ("iphone-inbox.key.field-key", "Compose")):
                add("list", ax, word)
        none = getattr(self, "no_accounts", False)
        if none and "two-empty-reader" in self.mut:   # TR2b's broken copy: the D1 drawing, the empty reader on the right
            inbox("list")
            list_foot()
            add("reader", "iphone-duo.reader.empty", "No conversation open")
            return {"ax": "iphone-duo.drawn", "arrangement": "two-panes", "reader": "empty", "empty_readers": 1, "accounts": 0, "items": items}
        if none and "desk-without-writing" not in self.mut:
            # the two-levels rule (a7a4a7aca): opened on the list, the list keeps the right half (the reader's), Mailboxes stands left
            inbox("reader")
            list_foot()
            return {"ax": "iphone-duo.drawn", "arrangement": "two-panes", "reader": "iphone-inbox", "empty_readers": 0, "accounts": 0, "items": items}
        if none:   # the owner's first picture: the desk's five writing keys beside the clock
            inbox("reader")
            for ax, word in zip(DESK_IDS, WRITING_WORDS):
                add("desk", ax, word)
            return {"ax": "iphone-duo.drawn", "arrangement": "half-fold", "reader": "iphone-inbox", "empty_readers": 0, "accounts": 0, "items": items}
        if getattr(self, "reset_seen", False) and "reset-no-mail" in self.mut:
            inbox("list")
            list_foot()
            add("reader", "iphone-duo.reader.empty", "No conversation open")
            return {"ax": "iphone-duo.drawn", "arrangement": arr, "reader": "empty", "empty_readers": 1, "accounts": 3, "items": items}
        if getattr(self, "reset_seen", False) and "inbox-twice-after-reset" in self.mut:
            inbox("list")
            for ax, word in (("iphone-inbox.key.tools.0", "Filter"), ("iphone-inbox.key.tools.1", "Select")):
                add("column", ax, word)
            return {"ax": "iphone-duo.drawn", "arrangement": arr, "reader": "iphone-inbox", "empty_readers": 0, "accounts": 3, "items": items}
        if getattr(self, "reset_seen", False) and "writing-keys-over-the-inbox" in self.mut:
            inbox("reader")
            for ax, word in zip(DESK_IDS, WRITING_WORDS):
                add("desk", ax, word)
            return {"ax": "iphone-duo.drawn", "arrangement": "half-fold", "reader": "iphone-inbox", "empty_readers": 0, "accounts": 3, "items": items}
        if getattr(self, "stuck_empty", False):
            inbox("list")
            list_foot()
            add("reader", "iphone-duo.reader.empty", "No conversation open")
            return {"ax": "iphone-duo.drawn", "arrangement": arr, "reader": "empty", "empty_readers": 1, "accounts": 3, "items": items}
        if getattr(self, "passing", False):
            self.passing = False
            if "drawn-late" in self.mut or "drawn-late-edge" in self.mut:
                inbox("reader")
                if "drawn-late-edge" in self.mut:
                    for ax, word in (("iphone-inbox.key.tools.0", "Filter"), ("iphone-inbox.key.tools.1", "Select")):
                        add("column", ax, word)
                return {"ax": "iphone-duo.drawn", "arrangement": arr, "reader": "iphone-inbox", "empty_readers": 0, "accounts": 3, "items": items}
            add("reader", "iphone-duo.reader.empty", "No conversation open")
            return {"ax": "iphone-duo.drawn", "arrangement": arr, "reader": "empty", "empty_readers": 0, "accounts": 3, "items": items}
        if getattr(self, "arrived_no_mail", False):
            inbox("reader")
            return {"ax": "iphone-duo.drawn", "arrangement": "half-fold", "reader": "iphone-inbox", "empty_readers": 0, "accounts": 3, "items": items}
        if self.desk:   # 5b9be8990 with a mail open: the deck's four keys
            for ax in DECK_IDS:
                add("desk", ax, ax)
            return {"ax": "iphone-duo.drawn", "arrangement": "half-fold", "reader": "iphone-thread", "empty_readers": 0, "accounts": 3, "items": items}
        # the two-levels rule (a7a4a7aca): no mail opens by itself, the list keeps the reader's half; TR2b's broken copies open one
        mail = (getattr(self, "arrived", False) and "two-mail-by-lines" in self.mut) or (getattr(self, "reset_seen", False) and "two-mail-by-reset" in self.mut)
        inbox("list" if mail else "reader")
        list_foot()
        return {"ax": "iphone-duo.drawn", "arrangement": arr, "reader": "iphone-thread" if mail else "iphone-inbox", "empty_readers": 0, "accounts": 3, "items": items}

    def drawn_upright(self):
        """UNIT D1b and D1c (the lead's rule of 16:1x): the upright split half folded as the design asks: the list on top takes the space, no
        empty reader, no mail opened by itself (lines arriving, a reset). Broken copies: the empty reader again, a mail opened by the lines'
        arrival, a mail opened by a reset."""
        items = []
        def add(half, ax, word):
            items.append({"half": half, "id": ax, "word": word})
        none = getattr(self, "no_accounts", False)
        add("list", "iphone-inbox", "inbox")
        for ax, word in (("iphone-inbox.title", "title"), ("iphone-inbox.select", "Select"), ("iphone-inbox.filter", "Filter")):
            add("list", ax, word)
        for ax, word in (("iphone-inbox.key.way-out", "Mailboxes"), ("iphone-inbox.key.field", "field"), ("iphone-inbox.key.field-key", "Compose")):
            add("list", ax, word)
        empty = none and "upright-empty-reader" in self.mut
        mail = not none and ((getattr(self, "arrived", False) and "upright-mail-by-lines" in self.mut)
                             or (getattr(self, "reset_seen", False) and "upright-mail-by-reset" in self.mut))
        if empty:
            add("reader", "iphone-duo.reader.empty", "No conversation open")
        reader = "iphone-thread" if mail else ("empty" if empty else "iphone-inbox")
        return {"ax": "iphone-duo.drawn", "arrangement": "upright-split", "reader": reader, "empty_readers": 1 if empty else 0,
                "accounts": 0 if none else 3, "items": items}

    def no_accounts_now(self):
        return getattr(self, "no_accounts", False)

    def measure(self, ax):
        if self.desk and ax in ("duo-fold.stage", "duo-fold.desk"):
            return {"ok": True, "frame": self.g(0, 0, 951, 669)}
        return {"ok": False, "error": "no measurement at %s: nothing on screen carries that id" % ax}

    def click(self, ax):
        if self.desk and ax in GONE_DOORS:
            return {"ok": True}
        return {"ok": False, "error": "no such control %s" % ax}


class _H(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            req = json.loads(line.decode())
            rep = self.server.model.handle(req["verb"], req["args"])
            self.wfile.write((json.dumps(rep) + "\n").encode())


class _S(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True


def with_fake(model, fn, **flags):
    d = tempfile.mkdtemp(prefix="dffake")
    # the stand-in's socket is bound and reached by its name inside its own folder: a TMPDIR deep in a working copy passes the 104 bytes a Unix
    # socket's path may hold (the duo-empty unit, 24 Nov: TMPDIR under _captures/ gave "AF_UNIX path too long")
    here = os.getcwd()
    os.chdir(d)
    srv = _S("whoosh.sock", _H)
    srv.model = model
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    c = Ctl(".")
    try:
        c.connect()
        for k, v in flags.items():
            setattr(c, k, v)
        return fn(c)
    finally:
        c.close()
        srv.shutdown()
        srv.server_close()
        os.chdir(here)
        for n in os.listdir(d):
            os.unlink(os.path.join(d, n))
        os.rmdir(d)


# unit D1c: the three cases with an upright branch (the lead's rule of 16:1x) and each one's broken copy on the upright stand-in
UPRIGHT_THREE = {"IP-duofold.nothing-open": "upright-empty-reader", "IP-duofold.lines-arrive": "upright-mail-by-lines",
                 "IP-duofold.reset-opens-a-mail": "upright-mail-by-reset"}
# UNIT TR2b: the same three cases' two-panes branches, each red on its own broken copy of the two-levels rule
TWO_THREE = {"IP-duofold.nothing-open": "two-empty-reader", "IP-duofold.lines-arrive": "two-mail-by-lines",
             "IP-duofold.reset-opens-a-mail": "two-mail-by-reset"}


def selftest():
    global WAIT_S
    WAIT_S = 0.5
    cat = {k: {"localizations": {l: {"stringUnit": {"value": "x"}} for l in LANGS}} for k in ["Reply", "Needs Reply", "Done", "Snooze", "Reply by voice", "Next", "Cancel", "Write a draft", "Attach", "Dictate", "Send"]}
    bad = 0
    out = tempfile.mkdtemp(prefix="dfboxes")
    def boxes(name):
        return os.path.join(out, name + ".json")
    # the two launches of one Duo: posed (half) then flat (open), one boxes file
    first = with_fake(Model(set()), lambda c: run_cases(c, {"main", "src", "boxes"}), catalogue=cat, boxes_file=boxes("clean"))
    # the first launch's closed-content line is NOT JUDGED by design (its box written, the other launch not run yet): the second judges
    base = [r for r in first if r[0] != "IP-duofold.closed-content-keeps-its-half"]
    first_box = [r for r in first if r[0] == "IP-duofold.closed-content-keeps-its-half"]
    if not (len(first_box) == 1 and first_box[0][1] == "NOT JUDGED"):
        bad += 1
        print("  FIRST LAUNCH NOT AS WANTED: %s" % first_box)
    base += with_fake(Model({"flat"}), lambda c: run_cases(c, {"flat", "boxes"}), catalogue=cat, boxes_file=boxes("clean"))
    base += with_fake(Model({"hinge"}), lambda c: run_cases(c, {"hinge"}), catalogue=cat, device_hinge=90.0)
    base += with_fake(Model({"hinge", "hinge-open"}), lambda c: run_cases(c, {"hinge"}), catalogue=cat, device_hinge=180.0)
    # the device's other line (duofold-6560c668f.log line 33): the posed launch of the same build passed lines-no-writing-keys; the stand-in's
    # late `drawn` with no column edge must pass it too, or the stand-in models a red the device did not show
    posed_late = [r for r in with_fake(Model({"drawn-late"}), lambda c: run_cases(c, {"main"}), catalogue=cat) if r[0] == "IP-duofold.lines-no-writing-keys"]
    print("posed launch with a late drawn (6560c668f's posed line): %s" % posed_late)
    base += posed_late
    # unit D1c (the lead's gap of D1b): the three cases' upright branches on an upright stand-in, the half fold posed
    up = [r for r in with_fake(Model({"upright-main"}), lambda c: run_cases(c, {"main"}), catalogue=cat) if r[0] in UPRIGHT_THREE]
    print("upright stand-in, the three cases' upright branches: %s" % up)
    bad += 0 if len(up) == len(UPRIGHT_THREE) else 1
    base += up
    # the half-open launch alone: closed-content-keeps-its-half is NOT JUDGED (one launch is never a verdict)
    alone = [r for r in with_fake(Model(set()), lambda c: run_cases(c, {"boxes"}), catalogue=cat, boxes_file=boxes("alone")) if r[0] == "IP-duofold.closed-content-keeps-its-half"]
    alone_ok = len(alone) == 1 and alone[0][1] == "NOT JUDGED"
    print("one launch alone: %s: %s" % (alone, "as wanted" if alone_ok else "NOT AS WANTED"))
    bad += 0 if alone_ok else 1
    for cid, v, d in base:
        if v != "PASS":
            bad += 1
            print("  BASE %s %s: %s" % (v, cid, d))
    print("base model: %d checks, %d not green" % (len(base), sum(1 for r in base if r[1] != "PASS")))
    print("| mutant | case | seen red |")
    print("|---|---|---|")
    flags = {"size-typed": {"inject_size": True}, "sentence-not-in-catalogue": {"inject_nokey": True},
             "hinge-unguarded": {"src_patch": ("DuoFoldHinge.swift", "if #available(iOS 27.1, *) {", "do {")},
             "angle-observed": {"src_patch": ("DuoFoldHinge.swift", "@ObservationIgnored private(set) var angle", "private(set) var angle")},
             "hinge-over-input": {"src_patch": ("DuoFoldBand.swift", "if let b = launch.band { return b }", "")},
             "band-at-the-edge": {"src_patch": ("DuoFoldBand.swift", "let from = foldCenter(along, space) - w / 2", "let from: CGFloat = 0")},
             "hinge-not-ambient": {"src_patch": ("DuoFoldRegistration.swift", "        PhoneRegistry.addAmbient { Color.clear.duoFoldHinge() }", "")},
             "mail-event-before-drawn": {"src_patch": ("DuoPanes/DuoPanesActs.swift", "{ DuoPanesState.shared.drawn && rightIsEmpty(m) &&", "{ rightIsEmpty(m) &&")},
             "reader-empty-reads-drawn": {"src_patch": ("DuoPanes/DuoPanesActs.swift", "guard arrangementNow() == PhoneArrangementRule.twoPanes, !panes", "guard panes.drawn, !panes")},
             # 5b9be8990's registration: the half fold's own arrangement and its drawn keys
             "desk-registered": {"src_patch": ("DuoPanesRegistration.swift", "        DuoPanesReset.register()",
                                               "        PhoneRegistry.addArrangement(id: DuoFoldArrangement.id, rank: DuoFoldArrangement.rank, accepts: { _ in DuoFoldInputs.halfFolded }, side: { space in\n"
                                               "            DuoPanesSidePane.desk(space)\n        })\n        DuoPanesReset.register()")},
             "desk-file-kept": {"extra_files": ["DuoFoldStage.swift"]},
             "mode-door-kept": {"src_patch": ("DuoFoldFeature.swift", "clickTargets() -> [String: (AppModel) -> Bool] { [:] }",
                                              'clickTargets() -> [String: (AppModel) -> Bool] { ["duo-fold.mode.desk": { _ in true }] }')},
             # 5b9be8990's side pane: the boxes from the hinge's band too
             "hinge-band-moves-the-panes": {"src_patch": ("DuoPanes/DuoPanesView.swift", "let band = DuoFoldInputs.launch.band\n", "let band = DuoFoldInputs.band(for: space)\n")},
             "list-in-the-hinge-band": {"src_patch": ("DuoPanes/DuoPanesView.swift", ".padding(.trailing, foldClear)", ".padding(.trailing, 0)")}}
    extra = [("IP-duofold-src.no-desk", "desk-file-kept", "", "src", None),
             ("IP-duofold-src.no-desk", "mode-door-kept", "", "src", None),
             ("IP-duofold-src.opened-boxes-at-every-angle", "list-in-the-hinge-band", "", "src", None),
             ("IP-duofold.hinge-draws-the-opened-layout", "hinge-unseen", "", "hinge", None),
             ("IP-duofold.lines-no-writing-keys", "inbox-twice-after-reset", "", "main", None),   # round 5: Select and Filter twice at once after the reset
             ("IP-duofold.lines-no-writing-keys", "drawn-late-edge", "", "main", None),   # round 6: the pass after the reset reads a late `drawn` (6560c668f, the hinge)
             ("IP-duofold.reset-opens-a-mail", "event-before-drawn", "", "main", None),   # round 7: the event in the reset's pass, M1's guard still false
             ("IP-duofold-src.hinge-api", "hinge-not-ambient", "", "src", None),
             ("IP-duofold.hinge-middle-band", "hinge-unseen", "", "hinge", None),
             ("IP-duofold.hinge-middle-band", "band-in-the-safe-middle", "", "hinge", None),   # the band centred in the safe space: 499.5 for 475.5
             ("IP-duofold.hinge-middle-band", "band-off-the-fold", "", "hinge", None)]   # the window read, the band still at 397.5 (dev-0fcaafead)
    for cid, mut, words, mode, _fn in CASES + extra:
        told = {"device_hinge": 90.0} if mode == "hinge" else {}   # the device's hinge the launch tells
        if mode == "boxes":
            # the flat launch first (open, clean), then the posed launch with the mutant
            f = boxes("mut-" + mut)
            with_fake(Model({"flat"}), lambda c: run_cases(c, {"boxes"}), catalogue=cat, boxes_file=f)
            res = with_fake(Model({mut}), lambda c: run_cases(c, {"boxes"}), catalogue=cat, boxes_file=f)
        else:
            res = with_fake(Model({mut} | ({"flat"} if mode == "flat" else set()) | ({"hinge"} if mode == "hinge" else set())),
                            lambda c: run_cases(c, {mode}), catalogue=cat, **dict(flags.get(mut, {}), **told))
        red = [r[0] for r in res if r[1] == "FAIL"]
        ok = cid in red
        bad += 0 if ok else 1
        print("| %s | %s | %s |" % (mut, cid, "RED on this case" if ok else "NOT RED (red: %s)" % red))
    for cid, mut in UPRIGHT_THREE.items():   # unit D1c: each upright branch red on its own broken copy
        res = with_fake(Model({"upright-main", mut}), lambda c: run_cases(c, {"main"}), catalogue=cat)
        red = [r[0] for r in res if r[1] == "FAIL"]
        ok = cid in red
        bad += 0 if ok else 1
        print("| %s | %s (upright) | %s |" % (mut, cid, "RED on this case" if ok else "NOT RED (red: %s)" % red))
    for cid, mut in TWO_THREE.items():   # unit TR2b: each two-panes branch red on its own broken copy
        res = with_fake(Model({mut}), lambda c: run_cases(c, {"main"}), catalogue=cat)
        red = [r[0] for r in res if r[1] == "FAIL"]
        ok = cid in red
        bad += 0 if ok else 1
        print("| %s | %s (two panes) | %s |" % (mut, cid, "RED on this case" if ok else "NOT RED (red: %s)" % red))
    for n in os.listdir(out):
        os.unlink(os.path.join(out, n))
    os.rmdir(out)
    print("selftest: %s" % ("every case seen red on its mutant" if not bad else "%d problem(s)" % bad))
    print("%d checks, %d failed, 0 not judged" % (len(base) + 1 + len(CASES) + len(extra) + len(UPRIGHT_THREE) + len(TWO_THREE), bad))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    want = "flat" if "--flat" in argv else "main"   # the flat launch (band, no pose) or the posed one (band and pose)
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        sys.stderr.write("not driven: %s\n" % e)
        return report([(cid, "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh") for cid, _m, _w, mode, _f in CASES if mode == want] + run_cases(None, {"src"}))
    from lib.phonestart import leave_welcome
    leave_welcome(c)
    res = run_cases(c, {want, "src", "hinge", "boxes"})
    return report(res)   # the hinge cases NOT JUDGED while the test gives the pose


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
