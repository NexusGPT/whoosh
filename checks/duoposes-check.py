#!/usr/bin/env python3
"""
duoposes: every phone screen on the iPhone Duo in five poses (closed, half open at 30, 90 and 150 degrees, open); part duo-b-poses,
docs/TEST-PLAN.md IP-duo-b-poses-closed|30|90|150|open, docs/CONSTRAINTS.md lines 27, 28, 34.

DRIVEN (the lead; the hidden Duo wrapper, NO pose told to the app, the hinge set by AXe from inside the check):
    WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 sh scripts/iphone-duo-rig.sh <phone .app> -- python3 checks/duoposes-check.py
    DUOPOSES_POSES=90 DUOPOSES_SCREENS=duo  ... same line ...         one slice: the Duo's own screens, pose 90
    python3 checks/duoposes-check.py --selftest      the model world, no simulator: the clean model, then each MUTANT; exit 0 only when every one reads red
    python3 checks/duoposes-check.py --list          the screen ids and the poses, no socket
    WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 sh scripts/iphone-duo-rig.sh <phone .app> -- python3 checks/duoposes-check.py --hinge-probe [--part hinge,opened]
                                                     TR1b: a RECORD, no verdict: the hinge row and the frame's arrangement each 0.5 s for 15 s after each of
                                                     closed-30, 30-45, 45-60, 60-75, 75-90, closed-90, 30-90; then, open, the frame's keys and the five N2 ids

Environment (all optional): DUOPOSES_SCREENS  ids (screen.state), surface words (iphone-inbox), globs (iphone-thread.*), or `duo` (the Duo column states), comma separated;
DUOPOSES_POSES  closed,30,90,150,open; DUOPOSES_OUT  the folder (default _captures/duo-poses); DUOPOSES_BUILD  the build stamp (default: this tree's HEAD);
DUOPOSES_AXE  the AXe path (default /opt/homebrew/bin/axe). The same words as --screens a,b and --poses 30,90.

ONE PICTURE per (screen, pose): <out>/<screen id>/<pose>.png, and <out>/manifest.json (screen, pose, hinge read back, verdict, reason, build). A later run SKIPS a row the
manifest holds as judged (PASS or FAIL, its picture on disk) for the same build stamp; NOT JUDGED rows run again. ORDER: every screen at one pose, then the next pose (one
hinge move per pose with work to do; none for a pose that is all judged). The device is set to closed again at the end, also when the run stops early (an error, an interrupt).

What a row judges, from the app's own records (rows iphone-frame.state, duo-fold.band, duo-fold.hinge, iphone-duo.panes, and `measure` of the fold's ids), never from pixels
(the lead reads the pictures one by one, docs/CONSTRAINTS.md): hinge-follows (the pose came from the SYSTEM's hinge, source "system", the status and the angle read back),
arrangement (closed: stack; half: the opened layout, two-panes or upright-split, ruling D1.1 of 24 Nov; open: two-panes), band-clear (no key box meets the fold's band;
half open the panes' own boxes stand where they stand open, D1.1), keys-beside-column (closed: the keys stand in the system's column at the edge the system reports,
outside the app's stack), half-open-draws-the-opened-layout (pose 90: no desk and no deck, the opened layout; was m6-m7 before ruling D1), fills-space (open: the panes
fill the app's box, no box outside the space), picture (a PNG was taken). A screen the Duo cannot show (its door refused, its screen not reached) is NOT JUDGED with the reason.
Prints one line per row and last `N checks, F failed, J not judged`; exit 1 when F or J is above 0.
The simulator is never touched but through `axe hinge set` and `xcrun simctl io <udid> screenshot --display=N`: no Simulator window, no `axe mirror`, no `axe agent`, no screen power command, no lsof.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))

POSES = ["closed", "30", "90", "150", "open"]
HINGE_ARG = {"closed": "closed", "30": "30", "90": "90", "150": "150", "open": "180"}     # the argument of `axe hinge set`
HINGE_WANT = {"closed": ("closed", 0.0), "30": ("partly-open", 30.0), "90": ("partly-open", 90.0), "150": ("partly-open", 150.0), "open": ("open", 180.0)}
HINGE_TOL_DEG = 10.0       # the angle read back (radians in the row) is within this of the pose's angle
HINGE_SETTLE_S = 3.0       # the wait after `axe hinge set --no-wait` (the lead's measure)
HINGE_POLL_S = 12.0        # then the row is read until it shows the status, this long at most
# CHANGED BECAUSE OF RULING D1 (the lead, 24 Nov): half open draws the opened layout of its space, never a half fold of its own
ARRANGEMENT = {"closed": ("stack",), "half": ("two-panes", "upright-split"), "open": ("two-panes",)}
TOL = 0.5                  # points: a box meets the band only by more than this
EDGE_TOL = 2.0            # points: a global frame is read within two points
AXE = os.environ.get("DUOPOSES_AXE") or "/opt/homebrew/bin/axe"
AXE_LIMIT_S, SHOT_LIMIT_S = 30, 60
DESK_IDS = ["iphone-reply.key.way-out", "iphone-reply.key.tools.0", "iphone-reply.key.tools.1", "iphone-reply.key.tools.2", "iphone-reply.key.act"]
DECK_IDS = ["iphone-thread.key.way-out", "iphone-thread.key.snooze", "iphone-thread.key.field.mic", "iphone-thread.key.wheel.down"]
M6_SURFACE, M7_SURFACE = "iphone-reply", "iphone-thread"     # the screens 5b9be8990 gave the writing desk (M6) and the desk deck (M7): gone since D1
GONE_IDS = ["duo-fold.stage", "duo-fold.desk", "duo-fold.deck"]   # the old half fold's own views: none may answer since ruling D1
DUO_DIR = os.path.join(ROOT, "checks", "phone-shots-duo.d")
# TR1c N2: the page doors NO Duo layout registers (the column draws the keys at every pose: ComposerPhoneKeys.inColumn is ReplyPhoneKeys.columnDrawn):
# the composer's ComposerPhoneKeys.pageDoors (ComposerPhoneKeys.swift:34, removed at ComposerPhoneFeature.swift:90) and the search's filter and save
# (registered only `if hasList && !column`, SearchPhoneFeature.swift:60-63). The self-test reads both sources and refuses any state clicking one.
DUO_UNDRAWN = ["iphone-composer.cancel", "iphone-composer.send", "iphone-composer.attach", "iphone-composer.camera", "iphone-composer.dictate", "iphone-composer.ai.write",
               "iphone-search.filter", "iphone-search.save"]
# ... and the key each opened pose's state clicks instead: the closed Duo's own lists (phone-shots.d "duo" steps, phone-shots DUO_IDS) and the opened
# Duo's passing new-message cases (duopanes-check.py COMPOSER_TOOLS, composer_tools_answer: key.tools.1 is Attach, key.tools.0 Write a draft);
# the hinge record of 1 Dec at open: key.act "Send", iphone-search.key.tools.0 "Filter", .tools.1 "Save"
OPENED_IDS = {"iphone-composer.attach": "iphone-composer.key.tools.1", "iphone-composer.ai.write": "iphone-composer.key.tools.0", "iphone-composer.send": "iphone-composer.key.act",
              "iphone-search.filter": "iphone-search.key.tools.0", "iphone-search.save": "iphone-search.key.tools.1"}

# MUTANTS: mutant | the case it turns red (selftest, model world) | the broken copy of the app or of this check it stands for
# MUT frame-keyed-on-opened-width | arrangement       | the frame reports two-panes on the closed Duo (it keyed on the opened width only)
# MUT band-ignored                | band-clear        | a key's box stands in the fold's band at 30, 90 and 150 degrees
# MUT desk-at-half                | half-open-draws-the-opened-layout | at 90 the reply draws the desk and the open mail the deck (5b9be8990, before ruling D1)
# MUT arrangement-forced-stack    | arrangement       | the opened Duo draws the one stack (O1-O5 lost)
# MUT keys-in-the-stack           | keys-beside-column| the closed screen's keys are drawn inside the app's stack, not in the column
# MUT keys-in-the-foot            | keys-beside-column| the closed screen draws its keys in the foot bar (the edge the system reports was not read)
# MUT hinge-reading-wrong         | arrangement       | the hinge row reads closed at 90 degrees and the frame draws two panes (TR1c: judged against the status read)
# MUT stack-while-partly-open     | arrangement       | the system says partly-open at 90 and the app draws the stack
# MUT system-closed-at-30         | status            | (not an app fault) the system says closed at 31 degrees: every row of pose 30 NOT JUDGED, one line at the step's end
# MUT pose-told-to-the-app        | hinge-follows     | the hinge's source is the test's input (the wrapper ran with --pose)
# MUT clipped-row                 | fills-space       | open: a key's box and the mail pane end past the space
# MUT picture-missing             | picture           | the shot step wrote no file
# MUT stale-build-resumed         | run.resume        | the manifest's rows of ANOTHER build stamp are skipped as judged
# MUT hinge-moved-per-screen      | run.order         | the hinge is set again for each screen, not once per pose
# MUT device-left-open            | run.closed-again  | an early stop leaves the hinge where the last pose put it
# MUT slice-ignored               | run.slice         | DUOPOSES_SCREENS / DUOPOSES_POSES select everything
# MUT phone-ids-opened            | n2.no-state-clicks-an-undrawn-door | the opened poses click the page's own doors (TR1c N2: refused, "nothing to click")


# ------------------------------------------------------------------------------------------------------------ the screens
def phone_shots():
    """checks/phone-shots.py as a module (read-only use: its state list and its door driver)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("phone_shots", os.path.join(ROOT, "checks", "phone-shots.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def state_id(screen, state):
    return "%s.%s" % (screen, state)


def states_for(ps, pose, opened_ids=True):
    """The states of one pose: (list of (id, state tuple), errors). The closed Duo has no phone doors (the column draws the keys: phone-shots' DUO_IDS), so its
    states load with the Duo's display set; every other pose keeps the phone's own door ids, but for the page doors no Duo layout registers
    (DUO_UNDRAWN), clicked as the column's keys (OPENED_IDS; TR1c N2). opened_ids=False: the lists as written (the hinge probe's record of the old steps)."""
    old = os.environ.get("DUO_DISPLAY")
    if pose == "closed":
        os.environ["DUO_DISPLAY"] = os.environ.get("DUO_DISPLAY_OUTER") or "1"
    else:
        os.environ.pop("DUO_DISPLAY", None)
    try:
        extra, errs = ps.load_states(ps.SHOTS_DIR, ps.BUILTIN_STATES, replace_builtin=True)
        keys = {(e[0], e[1]) for e in extra}
        states = [b for b in ps.BUILTIN_STATES if (b[0], b[1]) not in keys] + extra
        duo, errs2 = ps.load_states(DUO_DIR, states)
        states += duo
    finally:
        if old is None:
            os.environ.pop("DUO_DISPLAY", None)
        else:
            os.environ["DUO_DISPLAY"] = old
    if pose != "closed" and opened_ids and not SEAM["phone_ids_opened"]:
        states = [tuple(s[:3]) + ([tuple([x[0], OPENED_IDS.get(x[1], x[1])] + list(x[2:])) if len(x) >= 2 and x[0] in ("click", "wait") else x for x in s[3]],) + tuple(s[4:])
                  for s in states]
    return [(state_id(s[0], s[1]), s) for s in states], errs + errs2


def pick(ids, spec):
    """(chosen ids in order, unknown words) for a slice spec: ids, surface words, globs, `duo`; empty spec: all."""
    if not spec:
        return list(ids), []
    chosen, unknown = [], []
    for w in [x.strip() for x in spec if x.strip()]:
        hit = [i for i in ids if i == w or i.split(".", 1)[0] == w or fnmatch.fnmatch(i, w) or (w == "duo" and i.split(".", 1)[1].startswith("duo-"))]
        if not hit:
            unknown.append(w)
        chosen += [i for i in hit if i not in chosen]
    return [i for i in ids if i in chosen], unknown


def select_ids(ids, spec):
    return pick(ids, [] if SEAM["all_screens"] else spec)


def split_env(name, argv, flag):
    if flag in argv and argv.index(flag) + 1 < len(argv):
        return [x for x in argv[argv.index(flag) + 1].split(",") if x]
    return [x for x in os.environ.get(name, "").split(",") if x.strip()]


# ------------------------------------------------------------------------------------------------------------ judging (pure: records in, cases out)
OK, FAIL, NJ = "ok", "fail", "nj"


def kind_of(pose):
    return "closed" if pose == "closed" else ("open" if pose == "open" else "half")


def to_space(rec, f):
    """A global box [x, y, w, h] in the space's points (the frame row's origin and scale)."""
    fs = rec.get("frame") or {}
    s, ox, oy = (fs.get("scale") or 1.0), (fs.get("origin_x") or 0.0), (fs.get("origin_y") or 0.0)
    return {"x": (f[0] - ox) / s, "y": (f[1] - oy) / s, "w": f[2] / s, "h": f[3] / s}


def control_boxes(rec):
    """{name: box in the space's points} of every control the records hold: the drawn keys, the fold's desk and deck keys, the two panes."""
    out = {}
    fs = rec.get("frame") or {}
    for k, b in zip(fs.get("keys") or [], fs.get("key_frames") or []):
        if len(b) == 4:
            out[k] = to_space(rec, b)
    for k, b in (rec.get("measured") or {}).items():
        out[k] = to_space(rec, [b["x"], b["y"], b["w"], b["h"]])
    p = rec.get("panes") or {}
    if p.get("drawn"):
        for n in ("list", "mail"):
            out["pane." + n] = to_space(rec, [p[n + "_x"], p[n + "_y"], p[n + "_w"], p[n + "_h"]])
    return out


# TR1c (the lead, 1 Dec, on the hinge record hinge-probe-01081932.out): the system's status is not a function of the angle (at 93 degrees closed
# when reached by steps of 15, partly-open in one move; at 31 partly-open for 1.5 s, then closed), and the app's arrangement followed the status on
# all 310 readings. So the check wants no status from an angle: the arrangement is judged against the status READ, and a status that is not the one
# the step was written for makes the row NOT JUDGED (the status and the angle named), never PASS.
STATUS_KIND = {"closed": "closed", "partly-open": "half", "open": "open"}


def kind_read(rec, pose):
    """The layout kind the system's status read asks for (closed, half, open); the pose's own when no status is read."""
    return STATUS_KIND.get((rec.get("hinge") or {}).get("status")) or kind_of(pose)


def status_other(rec, pose):
    """True when the status read is not the one this pose's step was written for."""
    h = rec.get("hinge")
    return bool(h) and h.get("source") == "system" and h.get("status") != HINGE_WANT[pose][0]


def case_hinge(rec, pose):
    h = rec.get("hinge")
    if not h:
        return NJ, "the app serves no `rows duo-fold.hinge`"
    if h.get("source") != "system":
        return FAIL, "the pose came from the test's input (source %r), not the system's hinge: the run must start the wrapper with no --pose" % h.get("source")
    status, want = HINGE_WANT[pose]
    deg = float(h.get("angle") or 0.0) * 180.0 / 3.141592653589793
    if h.get("status") != status:
        return NJ, "the hinge was set to %s and the system reports status %r at angle %.0f; this step is written for %r" % (pose, h.get("status"), deg, status)
    if status == "partly-open" and abs(deg - want) > HINGE_TOL_DEG:
        return NJ, "the hinge was set to %s degrees and stands at %.0f (tolerance %.0f)" % (pose, deg, HINGE_TOL_DEG)
    return OK, "hinge %s, %.0f degrees, source system" % (h.get("status"), deg)


def case_arrangement(rec, pose):
    want = ARRANGEMENT[kind_read(rec, pose)]
    got = (rec.get("frame") or {}).get("arrangement")
    st = (rec.get("hinge") or {}).get("status")
    return (OK if got in want else FAIL), "the frame draws %r at %s while the system reports %r (wanted %s)" % (got, pose, st, " or ".join(want))


def band_of(rec):
    b = rec.get("band")
    if not b or not (b.get("set") or b.get("band_source") == "middle") or not float(b.get("to") or 0) > float(b.get("from") or 0):
        return None
    return b


def case_band(rec, pose):
    if kind_read(rec, pose) != "half":
        return OK, "no band at %s" % pose
    if rec.get("band") is None:
        return NJ, "the app serves no `rows duo-fold.band`"
    b = band_of(rec)
    if b is None:
        return FAIL, "half open at %s and the fold has no band (band_source %r)" % (pose, (rec.get("band") or {}).get("band_source"))
    axis = b.get("axis") or "x"
    inside = []
    # RULING D1.1 (24 Nov): half open, the panes' own boxes are the opened Duo's (the closed screen's content in the same places), so a pane's
    # box is not judged against the hinge's band; every key's box is (D1.3)
    for name, f in sorted((n, f) for n, f in control_boxes(rec).items() if not n.startswith("pane.")):
        lo, hi = (f["x"], f["x"] + f["w"]) if axis == "x" else (f["y"], f["y"] + f["h"])
        if hi > b["from"] + TOL and lo < b["to"] - TOL:
            inside.append("%s %.0f-%.0f" % (name, lo, hi))
    return (not inside and OK or FAIL), "no box meets the band %.0f-%.0f (axis %s)%s" % (b["from"], b["to"], axis, "" if not inside else "; in the band: %s" % inside)


def case_keys(rec, pose):
    if pose != "closed" or kind_read(rec, pose) != "closed":
        return None
    fs = rec.get("frame") or {}
    if fs.get("mode") == "none":
        return OK, "this screen draws no keys (mode none)"
    if fs.get("mode") != "column":
        return FAIL, "the closed Duo draws its keys in mode %r (the foot bar), not in the system's column beside the camera" % fs.get("mode")
    edge, sysedge = fs.get("edge"), fs.get("system_edge")
    # TR1b (the lead, 1 Dec): column_x/column_w are the column LAYER's own box, the app's box and the system's column together
    # (PhoneDuoColumn.swift:107-110, since 8dab95d3b and 9ac8cba90), 0 to 466 on the closed Duo: it holds the stack, so the stack is judged
    # against each key's OWN box (key_frames, global points), and the layer's box only holds them
    cx, cw = float(fs.get("column_x") or 0), float(fs.get("column_w") or 0)
    sx, sw = float(fs.get("stack_x") or 0), float(fs.get("stack_w") or 0)
    bad, nobox, lo, hi = [], [], None, None
    if not cw > 0:
        bad.append("the column has no width")
    if sysedge and edge != sysedge:
        bad.append("the keys' edge %r is not the system's %r" % (edge, sysedge))
    over = set(fs.get("column_overflow") or [])
    for k, b in zip(fs.get("keys") or [], fs.get("key_frames") or []):
        if k in over:
            continue
        if len(b) != 4:
            nobox.append(k)      # named apart: a drawn key the app gives no box (the people pages, dev-cca1bed9e)
            continue
        lo, hi = (b[0] if lo is None else min(lo, b[0])), (b[0] + b[2] if hi is None else max(hi, b[0] + b[2]))
        if edge == "trailing" and b[0] < sx + sw - EDGE_TOL:
            bad.append("%s at x %.0f-%.0f starts inside the stack that ends at %.0f" % (k, b[0], b[0] + b[2], sx + sw))
        if edge == "leading" and b[0] + b[2] > sx + EDGE_TOL:
            bad.append("%s at x %.0f-%.0f ends inside the stack that starts at %.0f" % (k, b[0], b[0] + b[2], sx))
        if cw > 0 and (b[0] < cx - EDGE_TOL or b[0] + b[2] > cx + cw + EDGE_TOL):
            bad.append("%s at x %.0f-%.0f is outside the column's layer %.0f-%.0f" % (k, b[0], b[0] + b[2], cx, cx + cw))
    keys_at = "x %.0f-%.0f" % (lo, hi) if lo is not None else "no box"
    return ((not bad and not nobox) and OK or FAIL), "the keys' own boxes stand at %s at the %s edge, beside the stack %.0f-%.0f (the column's layer %.0f-%.0f)%s%s" % (
        keys_at, edge, sx, sx + sw, cx, cx + cw, "" if not bad else "; " + "; ".join(bad[:3]), "" if not nobox else "; drawn with no box: %s" % ", ".join(nobox))


def case_opened_at_half(rec, pose, surface):
    """CHANGED BECAUSE OF RULING D1 (24 Nov; was m6-m7: the reply drew the desk, the open mail the deck): at 90 the reply and the open mail
    stand in the opened layout; the fold's row names it and none of the old half fold's views answers."""
    if pose != "90" or surface not in (M6_SURFACE, M7_SURFACE) or kind_read(rec, pose) != "half":
        return None
    got = (rec.get("band") or {}).get("arrangement")
    drawn = [ax for ax in GONE_IDS if ax in (rec.get("drawn") or [])]
    ok = got in ARRANGEMENT["half"] and not drawn
    return (OK if ok else FAIL), "%s at 90: the fold's row names %r (wanted %s); old half-fold views on screen: %s" % (
        surface, got, " or ".join(ARRANGEMENT["half"]), drawn or "none")


def case_fills(rec, pose):
    if pose != "open" or kind_read(rec, pose) != "open":
        return None
    fs, p = rec.get("frame") or {}, rec.get("panes") or {}
    if not p.get("drawn"):
        return FAIL, "the two panes are not drawn on the opened Duo (iphone-duo.panes drawn=false)"
    sw, sh = float(fs.get("space_w") or 0), float(fs.get("space_h") or 0)
    # TR1c (the hinge record of 1 Dec: a column key's own box 867,253,68,69 at open, the panes' app_w 867): the space is the APP's box and the
    # column's keys stand right of it, in the system's column; they are held by the column's layer (column_x/column_w, column_y/column_h, the
    # app's box and the column), every other box by the space
    col = set(fs.get("keys") or []) if fs.get("mode") == "column" else set()
    cw_, ch_ = float(fs.get("column_w") or 0), float(fs.get("column_h") or 0)
    lay = to_space(rec, [float(fs.get("column_x") or 0), float(fs.get("column_y") or 0), cw_, ch_]) if ch_ > 0 else None
    if cw_ > 0 and ch_ <= 0:
        lay = dict(to_space(rec, [float(fs.get("column_x") or 0), 0.0, cw_, 0.0]), y=0.0, h=sh)
    def outside(n, f):
        x0, y0, x1, y1 = (lay["x"], lay["y"], lay["x"] + lay["w"], lay["y"] + lay["h"]) if (n in col and lay) else (0.0, 0.0, sw, sh)
        return f["x"] < x0 - EDGE_TOL or f["y"] < y0 - EDGE_TOL or f["x"] + f["w"] > x1 + EDGE_TOL or f["y"] + f["h"] > y1 + EDGE_TOL
    out = [n for n, f in sorted(control_boxes(rec).items()) if outside(n, f)]
    mail = to_space(rec, [p["mail_x"], p["mail_y"], p["mail_w"], p["mail_h"]])
    lst = to_space(rec, [p["list_x"], p["list_y"], p["list_w"], p["list_h"]])
    app_w = float(p.get("app_w") or sw)
    if mail["x"] + mail["w"] < app_w - EDGE_TOL * 2 - 1:
        out.append("the mail pane ends at %.0f, short of the app's %.0f" % (mail["x"] + mail["w"], app_w))
    if lst["x"] + lst["w"] > mail["x"] + EDGE_TOL:
        out.append("the list pane overlaps the mail pane")
    return (not out and OK or FAIL), "the panes fill the app's box %.0f x %.0f%s" % (app_w, sh, "" if not out else "; " + "; ".join(out[:3]))


def judge(rec, pose, surface):
    """[(case id, status, why)] for one screen at one pose. A status read that is not the step's: the hinge NOT JUDGED and the arrangement
    against that status only (an app that draws another layout than the status asks is still red)."""
    if status_other(rec, pose):
        return [("hinge-follows",) + case_hinge(rec, pose), ("arrangement",) + case_arrangement(rec, pose)]
    rows = [("hinge-follows",) + case_hinge(rec, pose), ("arrangement",) + case_arrangement(rec, pose), ("band-clear",) + case_band(rec, pose)]
    for cid, r in (("keys-beside-column", case_keys(rec, pose)), ("half-open-draws-the-opened-layout", case_opened_at_half(rec, pose, surface)), ("fills-space", case_fills(rec, pose))):
        if r is not None:
            rows.append((cid,) + r)
    return rows


def verdict_of(cases):
    if any(c[1] == FAIL for c in cases):
        return "FAIL"
    return "NOT JUDGED" if any(c[1] == NJ for c in cases) else "PASS"


def why_of(cases):
    bad = [c for c in cases if c[1] != OK]
    return "; ".join("%s: %s" % (c[0], c[2]) for c in (bad or cases))[:700]


# ------------------------------------------------------------------------------------------------------------ the run (one world: real or the model)
SEAM = {"stale_ok": False, "hinge_each": False, "keep_open": False, "all_screens": False, "phone_ids_opened": False}   # the self-test's broken copies of the run; always False in a real run


def png_ok(path):
    try:
        with open(path, "rb") as f:
            head = f.read(24)
    except OSError:
        return False
    return len(head) == 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR"


def load_manifest(out):
    try:
        with open(os.path.join(out, "manifest.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get("rows"), dict) else {"rows": {}}
    except (OSError, ValueError):
        return {"rows": {}}


def save_manifest(out, man):
    os.makedirs(out, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=out, prefix=".manifest.")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(man, f, indent=1, sort_keys=True)
    os.replace(tmp, os.path.join(out, "manifest.json"))     # a run cut here keeps the last whole manifest


def row_key(i, pose):
    return "%s@%s" % (i, pose)


def judged(prev, out, stamp):
    """A manifest row that a new run skips: PASS or FAIL, for the same build stamp, its picture on disk."""
    if not prev or prev.get("verdict") not in ("PASS", "FAIL"):
        return False
    if prev.get("build") != stamp and not SEAM["stale_ok"]:
        return False
    return png_ok(os.path.join(out, prev.get("picture") or "-"))


def take_row(world, driver, st, pose, i, out, row):
    """One screen at the pose in place: its door, the records, the picture, the cases; fills `row`."""
    v, vwhy = driver.reach(st)
    rec = world.records(st[4])
    row["hinge"] = {k: (rec.get("hinge") or {}).get(k) for k in ("status", "angle", "source")}
    rel = os.path.join(i, "%s.png" % pose)
    sok, swhy = world.shot(os.path.join(out, rel), pose)
    cases = judge(rec, pose, st[4])
    cases.append(("picture", OK if (sok and png_ok(os.path.join(out, rel))) else FAIL, "the picture %s%s" % (rel, "" if sok else " was not taken: " + swhy)))
    if sok:
        row["picture"] = rel
    if v == "NOT JUDGED":
        row["verdict"], row["reason"] = "NOT JUDGED", "the screen was not shown: %s" % vwhy
    elif v == "FAIL":
        row["verdict"], row["reason"] = "FAIL", vwhy
    else:
        row["verdict"], row["reason"] = verdict_of(cases), why_of(cases)


def run_slice(world, driver, states_for_pose, ids, poses, out, stamp, say=print):
    """Every chosen screen at one pose, then the next pose; one hinge move per pose that has work. The hinge is closed again at the end, early stop included.
    states_for_pose(pose) -> {id: state tuple}; driver.reach(state) -> (verdict, why); world: hinge(pose) -> (ok, why), records(surface), shot(path, pose) -> (ok, why), close()."""
    man = load_manifest(out)
    rows = []
    moved = False
    try:
        for pose in poses:
            states = states_for_pose(pose)
            todo = []
            for i in ids:
                prev = man["rows"].get(row_key(i, pose))
                if judged(prev, out, stamp):
                    rows.append(prev)
                    say("%s %s@%s (kept from the manifest, build %s) %s" % (prev["verdict"], i, pose, prev.get("build"), prev.get("reason", "")[:200]))
                else:
                    todo.append(i)
            if not todo:
                continue
            ok, why = world.hinge(pose)
            moved = True
            for i in todo:
                st = states.get(i)
                row = {"screen": i, "pose": pose, "build": stamp, "hinge": None, "verdict": "NOT JUDGED", "reason": "", "picture": ""}
                if SEAM["hinge_each"] and i != todo[0]:
                    world.hinge(pose)
                if not ok:
                    row["reason"] = "the hinge could not be set to %s: %s" % (pose, why)
                elif st is None:
                    row["reason"] = "no such state at this pose"
                else:
                    try:
                        take_row(world, driver, st, pose, i, out, row)
                    except Exception as e:       # the app or the socket went away on this screen: this row is NOT JUDGED, the next one tries again (BaseException, an interrupt, stops the run)
                        row["verdict"], row["reason"] = "NOT JUDGED", "the app did not answer on this screen: %s" % str(e)[:200]
                rows.append(row)
                man["rows"][row_key(i, pose)] = row
                save_manifest(out, man)
                say("%s %s@%s %s" % (row["verdict"], i, pose, row["reason"]))
            other = [r for r in rows if r["pose"] == pose and (r.get("hinge") or {}).get("status") not in (None, HINGE_WANT[pose][0])]
            if other:
                angs = sorted({"%.0f" % (float(r["hinge"].get("angle") or 0.0) * 180.0 / 3.141592653589793) for r in other})
                say("pose %s: %d of %d screens read the system's status %s at angle %s, not the %s this step is written for: NOT JUDGED" % (
                    pose, len(other), len([r for r in rows if r["pose"] == pose]), ",".join(sorted({str(r["hinge"].get("status")) for r in other})), ",".join(angs), HINGE_WANT[pose][0]))
    finally:
        if moved and not SEAM["keep_open"]:
            world.close()
    return rows


def totals(rows):
    f = sum(1 for r in rows if r["verdict"] == "FAIL")
    j = sum(1 for r in rows if r["verdict"] == "NOT JUDGED")
    return "%d checks, %d failed, %d not judged" % (len(rows), f, j), (0 if f == 0 and j == 0 and rows else 1)


# ------------------------------------------------------------------------------------------------------------ the real world: AXe, the socket, simctl
def axe_argv(pose, udid):
    return axe_set_argv(HINGE_ARG[pose], udid)


class RealWorld:
    def __init__(self, ctl, udid, say=print):
        self.ctl, self.udid, self.say = ctl, udid, say
        self.pose = "closed"   # the pose last set (records reads the old half fold's views at a half pose only)

    def _rows(self, rid):
        from lib.ctl import Unreadable
        try:
            r = self.ctl.send("rows", rid).get("rows") or []
            return r[0] if r else None
        except Unreadable:
            return None

    def _measure(self, ax):
        from lib.ctl import Unreadable
        try:
            f = self.ctl.send("measure", ax).get("frame")
            return {k: float(f[k]) for k in ("x", "y", "w", "h")} if f else None
        except (Unreadable, KeyError, TypeError, ValueError):
            return None

    def _axe(self, argv):
        try:
            r = subprocess.run(argv, capture_output=True, text=True, timeout=AXE_LIMIT_S, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, "%s: %s" % (" ".join(argv[1:3]), e)
        return r.returncode == 0, (r.stdout + r.stderr).strip()[:300]

    def hinge(self, pose):
        self.pose = pose
        ok, text = self._axe(axe_argv(pose, self.udid))
        if not ok:
            return False, text
        time.sleep(HINGE_SETTLE_S)
        want = HINGE_WANT[pose][0]
        end = time.time() + HINGE_POLL_S
        while (self._rows("duo-fold.hinge") or {}).get("status") != want and time.time() < end:
            time.sleep(0.5)
        return True, ""

    def records(self, surface):
        rec = {"frame": self._rows("iphone-frame.state") or {}, "band": self._rows("duo-fold.band"), "hinge": self._rows("duo-fold.hinge"),
               "panes": self._rows("iphone-duo.panes"), "measured": {}, "drawn": []}
        # since ruling D1 the half fold draws no view of its own: each old id is measured at a half pose, and any that answers is recorded
        if kind_of(self.pose) == "half":
            for ax in GONE_IDS:
                if self._measure(ax):
                    rec["drawn"].append(ax)
        return rec

    def shot(self, path, pose):
        disp = (os.environ.get("DUO_DISPLAY_OUTER") or "1") if pose == "closed" else (os.environ.get("DUO_DISPLAY_INNER") or "3")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            r = subprocess.run(["xcrun", "simctl", "io", self.udid, "screenshot", "--display=%s" % disp, path], capture_output=True, text=True, timeout=SHOT_LIMIT_S, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, str(e)
        return r.returncode == 0, (r.stdout + r.stderr).strip()[:200]

    def set_hinge(self, arg):
        """The probe's set: the same command as hinge(), with no settle and no poll (the probe records the wait itself)."""
        return self._axe(axe_set_argv(arg, self.udid))

    def hinge_rows(self):
        return self._rows("duo-fold.hinge"), self._rows("iphone-frame.state")

    def frame_row(self):
        return self._rows("iphone-frame.state")

    def measure_box(self, ax):
        """The id's element on screen (`measure`: 'nothing on screen carries that id' reads None)."""
        return self._measure(ax)

    def close(self):
        ok, text = self._axe(axe_argv("closed", self.udid))
        self.say("the hinge is set to closed again%s" % ("" if ok else " (FAILED: %s)" % text))


class RealDriver:
    def __init__(self, ctl, ps):
        self.ctl, self.ps = ctl, ps

    def reach(self, st):
        screen, state, caption, steps, want = st[:5]
        return self.ps.drive(self.ctl, steps, want, (screen, state) in self.ps.WELCOME_OK)


def build_stamp():
    if os.environ.get("DUOPOSES_BUILD"):
        return os.environ["DUOPOSES_BUILD"]
    try:
        return subprocess.run(["git", "-C", ROOT, "rev-parse", "--short=9", "HEAD"], capture_output=True, text=True, timeout=20).stdout.strip() or "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


def refuse(why):
    print("NOT JUDGED all: %s" % why)
    print("0 checks, 0 failed, 1 not judged")
    return 1


def main_driven(argv):
    from lib.ctl import Ctl, CouldNotDrive
    udid, hidden = os.environ.get("RIG_UDID", ""), os.environ.get("WHOOSH_RIG_HIDDEN") == "1"
    if not udid or not os.environ.get("DUO_DISPLAY_INNER"):
        return refuse("this runs inside `sh scripts/iphone-duo-rig.sh <phone .app> -- python3 checks/duoposes-check.py` (no RIG_UDID or no Duo display in the environment: the plain phone rig has no hinge)")
    if not hidden:
        return refuse("WHOOSH_RIG_HIDDEN=1 is not set (no window may show on the owner's screen)")
    poses = split_env("DUOPOSES_POSES", argv, "--poses") or list(POSES)
    badp = [p for p in poses if p not in POSES]
    if badp:
        print("usage: poses are %s; not a pose: %s" % (",".join(POSES), badp))
        return 2
    poses = [p for p in POSES if p in poses]
    ps = phone_shots()
    first, errs = states_for(ps, poses[0])
    if errs:
        print("REFUSED: phone-shots state files: %s" % errs[:3])
        return 2
    ids = [i for i, _ in first]
    chosen, unknown = select_ids(ids, split_env("DUOPOSES_SCREENS", argv, "--screens"))
    if unknown:
        print("usage: not a screen id, surface word or glob: %s (see --list)" % unknown)
        return 2
    import signal
    def stop(sig, frame):       # the lead's time limit (perl alarm) or a kill: the hinge is still set closed (run_slice's finally)
        raise KeyboardInterrupt("signal %d" % sig)
    for s_ in (signal.SIGTERM, signal.SIGALRM, signal.SIGHUP):
        signal.signal(s_, stop)
    ctl = Ctl()
    try:
        ctl.connect()
    except CouldNotDrive as e:
        return refuse(str(e))
    out = os.environ.get("DUOPOSES_OUT") or os.path.join(ROOT, "_captures", "duo-poses")
    stamp = build_stamp()
    print("duoposes: %d screens x %d poses (%s), build %s, out %s" % (len(chosen), len(poses), ",".join(poses), stamp, out), flush=True)
    world, driver = RealWorld(ctl, udid), RealDriver(ctl, ps)
    rows = run_slice(world, driver, lambda p: dict(states_for(ps, p)[0]), chosen, poses, out, stamp, say=lambda s: print(s, flush=True))
    ctl.close()
    line, code = totals(rows)
    print(line)
    return code


# ------------------------------------------------------------------------------------------------------------ TR1b: the hinge probe (a record; it judges nothing)
# The lead, 1 Dec (TR1 G3, G4): at which angle the system says partly-open, and whether 30 to 90 stays closed. Each move sets the hinge by the
# check's own command (`axe hinge set <arg> --no-wait`) and prints the app's hinge row and the frame's arrangement every 0.5 s for 15 s.
PROBE_MOVES = [("closed", "30"), ("30", "45"), ("45", "60"), ("60", "75"), ("75", "90"), ("closed", "90"), ("30", "90")]
PROBE_EVERY_S, PROBE_FOR_S = 0.5, 15.0


def axe_set_argv(arg, udid):
    return [AXE, "hinge", "set", arg, "--no-wait", "--udid", udid]


def probe_arg(word):
    """The argument of `axe hinge set` for a probe word: a pose's own (closed, open as 180) or the degrees as written."""
    return HINGE_ARG.get(word, word)


def probe_plan():
    """[(move word, the hinge word set)]: the lead's moves in order, each preceded by the move to its start when the hinge is not there
    (start-closed first; 90-closed before closed-90; 90-30 before 30-90). Every move is recorded the same way."""
    out, at = [], None
    for frm, to in PROBE_MOVES:
        if at != frm:
            out.append(("%s-%s" % (at or "start", frm), frm))
        out.append(("%s-%s" % (frm, to), to))
        at = to
    return out


def probe_word(x):
    """A record's value as one code word: none when absent, any other character than a letter, digit, dot, dash or comma as _."""
    return "none" if x is None or x == "" else re.sub(r"[^A-Za-z0-9.,-]", "_", str(x))


def probe_line(move, t, h, f):
    h, f = h or {}, f or {}
    a = h.get("angle")
    deg = "none" if a is None else "%.0f" % (float(a) * 180.0 / math.pi)
    return "probe part=hinge move=%s t=%.1f status=%s angle=%s source=%s arrangement=%s" % (
        move, t, probe_word(h.get("status")), deg, probe_word(h.get("source")), probe_word(f.get("arrangement")))


def hinge_probe(world, say, now=time.monotonic, sleep=time.sleep):
    """world.set_hinge(arg) -> (ok, why): the check's own `axe hinge set <arg> --no-wait`; world.hinge_rows() -> (rows duo-fold.hinge, rows iphone-frame.state).
    Each move: the set, then a reading at 0, 0.5, ... 15 s from the set's start (t is the clock's, read after the rows). Returns (readings, refused sets)."""
    n, refused = 0, 0
    per = int(round(PROBE_FOR_S / PROBE_EVERY_S)) + 1
    for move, to in probe_plan():
        t0 = now()
        ok, why = world.set_hinge(probe_arg(to))
        if not ok:
            refused += 1
            say("probe part=hinge move=%s set=%s axe=refused" % (move, probe_word(probe_arg(to))))
            continue
        for k in range(per):
            wait = t0 + k * PROBE_EVERY_S - now()
            if wait > 0:
                sleep(wait)
            h, f = world.hinge_rows()
            say(probe_line(move, now() - t0, h, f))
            n += 1
    return n, refused


def main_probe(argv):
    """--hinge-probe: the record of TR1b, inside the hidden Duo wrapper as a driven run; judges nothing. Exit 0 when every set ran, else 1."""
    from lib.ctl import Ctl, CouldNotDrive
    udid, hidden = os.environ.get("RIG_UDID", ""), os.environ.get("WHOOSH_RIG_HIDDEN") == "1"
    if not udid or not os.environ.get("DUO_DISPLAY_INNER"):
        return refuse("this runs inside `sh scripts/iphone-duo-rig.sh <phone .app> -- python3 checks/duoposes-check.py --hinge-probe` (no RIG_UDID or no Duo display in the environment)")
    if not hidden:
        return refuse("WHOOSH_RIG_HIDDEN=1 is not set (no window may show on the owner's screen)")
    parts = split_env("DUOPOSES_PROBE", argv, "--part") or ["hinge", "opened"]
    if [x for x in parts if x not in ("hinge", "opened")]:
        print("usage: --part hinge,opened (one or both); not a part: %s" % [x for x in parts if x not in ("hinge", "opened")])
        return 2
    import signal
    def stop(sig, frame):
        raise KeyboardInterrupt("signal %d" % sig)
    for s_ in (signal.SIGTERM, signal.SIGALRM, signal.SIGHUP):
        signal.signal(s_, stop)
    ctl = Ctl()
    try:
        ctl.connect()
    except CouldNotDrive as e:
        return refuse(str(e))
    say = lambda x: print(x, flush=True)
    world = RealWorld(ctl, udid, say=say)
    say("probe part=start build=%s parts=%s every=%.1f for=%.0f" % (probe_word(build_stamp()), ",".join(parts), PROBE_EVERY_S, PROBE_FOR_S))
    n = refused = missed = 0
    try:
        if "hinge" in parts:
            n, refused = hinge_probe(world, say)
        if "opened" in parts:
            ps = phone_shots()
            plan = opened_plan(states_for(ps, "open", opened_ids=False)[0], dict(states_for(ps, "closed")[0]), getattr(ps, "DUO_IDS", {}))
            missed = opened_probe(world, say, plan, lambda steps, want: ps.drive(ctl, steps, want, False))
    finally:
        world.close()
        ctl.close()
    say("probe part=end readings=%d refused=%d missed=%d" % (n, refused, missed))
    return 0 if refused == 0 and missed == 0 else 1


# TR1b N2 (the lead, 1 Dec): at open, the composer's and the search's steps were refused ("nothing to click at <id>") for these five ids
PROBE_IDS = ["iphone-composer.attach", "iphone-composer.send", "iphone-composer.ai.write", "iphone-search.filter", "iphone-search.save"]


def opened_plan(open_states, closed_states, duo_ids):
    """[{id, state, steps, want, key}] per N2 id: the first opened state (list order) whose steps click the id, its steps BEFORE that click,
    and the key the closed list clicks at the same step (the Duo's own list, phone-shots' DUO_IDS when the steps differ in length).
    `key` is the lists' claim of which frame key does the id's act; the app serves no such map."""
    plan = []
    for ax in PROBE_IDS:
        row = {"id": ax, "state": "", "steps": [], "want": "", "key": duo_ids.get(ax, "")}
        for sid, st in open_states:
            steps = [tuple(x) for x in st[3]]
            idx = next((n for n, x in enumerate(steps) if x[:1] == ("click",) and len(x) >= 2 and x[1] == ax), None)
            if idx is None:
                continue
            cs = closed_states.get(sid)
            if cs is not None and len(cs[3]) == len(steps):
                c = tuple(cs[3][idx])
                if c[:1] == ("click",) and len(c) >= 2 and c[1] != ax:
                    row["key"] = c[1]
            row.update(state=sid, steps=steps[:idx], want=st[4])
            break
        plan.append(row)
    return plan


def opened_probe(world, say, plan, drive):
    """At open: per plan row, the state's steps up to the refused click, then the frame row's keys, whether an element carries the id
    (`measure`), and the lists' key for it with its box, word and kind as the frame serves them. Judges nothing; returns the rows not reached."""
    ok, why = world.hinge("open")
    h, f = world.hinge_rows()
    h, f = h or {}, f or {}
    a = h.get("angle")
    say("probe part=opened step=hinge set=%s status=%s angle=%s arrangement=%s" % ("yes" if ok else "refused", probe_word(h.get("status")),
        "none" if a is None else "%.0f" % (float(a) * 180.0 / math.pi), probe_word(f.get("arrangement"))))
    if not ok:
        return len(plan)
    missed = 0
    box = lambda b: ",".join("%.0f" % float(v) for v in b) if b and len(b) == 4 else "none"
    for r in plan:
        ax = r["id"]
        if not r["state"]:
            missed += 1
            say("probe part=opened id=%s state=none" % ax)
            continue
        v, vwhy = drive(r["steps"], r["want"])
        missed += 0 if v == "PASS" else 1
        say("probe part=opened id=%s state=%s reached=%s why=%s" % (ax, r["state"], {"PASS": "pass", "FAIL": "fail"}.get(v, "not-judged"), probe_word(vwhy)[:160]))
        fr = world.frame_row() or {}
        keys = list(fr.get("keys") or [])
        say("probe part=opened id=%s surface=%s arrangement=%s mode=%s keys=%s" % (ax, probe_word(fr.get("surface")), probe_word(fr.get("arrangement")), probe_word(fr.get("mode")),
            ",".join(probe_word(k) for k in keys) or "none"))
        m = world.measure_box(ax)
        k = r["key"]
        n = keys.index(k) if k in keys else None
        pick_ = lambda name: (fr.get(name) or [])[n] if n is not None and n < len(fr.get(name) or []) else None
        say("probe part=opened id=%s carried=%s box=%s key=%s key_drawn=%s key_box=%s key_word=%s key_kind=%s" % (
            ax, "yes" if m else "no", box([m["x"], m["y"], m["w"], m["h"]]) if m else "none", probe_word(k), "yes" if n is not None else "no",
            box(pick_("key_frames")), probe_word(pick_("words")), probe_word(pick_("key_kinds"))))
    return missed


# ------------------------------------------------------------------------------------------------------------ the self-test: a model Duo, no simulator
import math
import shutil

MODEL_SURFACES = ["iphone-inbox", "iphone-thread", "iphone-reply", "iphone-settings"]    # keys and the half fold's M6 and M7; one screen with no keys at all
MODEL_KEYS = {"iphone-inbox": ["iphone-inbox.key.way-out", "iphone-inbox.key.field-key"],
              "iphone-thread": ["iphone-thread.key.way-out", "iphone-thread.key.snooze", "iphone-thread.key.field-key"],
              "iphone-reply": ["iphone-reply.key.way-out", "iphone-reply.key.act"], "iphone-settings": []}
BAND = (455.5, 495.5)
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"\x00" * 13


def model_rec(surface, pose, mut=()):
    """The records of a clean Duo (or of the Duo with one defect in `mut`) for a screen at a pose, as the app's rows serve them. The numbers are the model's."""
    if "system-closed-at-30" in mut and pose == "30":
        # the hinge record of 1 Dec (hinge-probe-01081932.out, closed-30): at 31 degrees the system says closed after 1.5 s, the app draws the stack
        r = model_rec(surface, "closed", tuple(m for m in mut if m != "system-closed-at-30"))
        r["hinge"]["angle"] = 31.0 * math.pi / 180.0
        return r
    kind, keys = kind_of(pose), MODEL_KEYS.get(surface, [])
    deg = {"closed": 0.0, "30": 30.0, "90": 90.0, "150": 150.0, "open": 180.0}[pose]
    status = {"closed": "closed", "open": "open"}.get(pose, "partly-open")
    if "hinge-reading-wrong" in mut and pose == "90":
        status, deg = "closed", 0.0
    hinge = {"status": status, "angle": deg * math.pi / 180.0, "source": "input" if "pose-told-to-the-app" in mut else "system"}
    fs = {"scale": 1.0, "origin_x": 0.0, "origin_y": 0.0, "stack_x": 0.0, "surface": surface, "edge": "trailing", "system_edge": "trailing"}
    band, panes, measured, drawn = {"set": False, "band_source": "none", "from": 0.0, "to": 0.0, "axis": "", "arrangement": "flat"}, None, {}, []
    if kind == "closed":
        # column_x/column_w: the column LAYER's own box as the app serves it since 8dab95d3b (19 Nov) and 9ac8cba90 (23 Nov), the app's box and the
        # system's column together (PhoneDuoColumn.swift:107-110), 0 to 466 on the closed Duo (dev-cca1bed9e: "the column 0-466"); the keys' own boxes stand at 390
        fs.update(arrangement="two-panes" if "frame-keyed-on-opened-width" in mut else "stack", space_w=466.0, space_h=678.0, stack_w=382.0, column_x=0.0, column_w=466.0,
                  mode="column" if keys else "none")
        if "keys-in-the-foot" in mut and keys:
            fs["mode"] = "foot"
        x = 300.0 if "keys-in-the-stack" in mut else 390.0
        fs["keys"], fs["key_frames"] = keys, [[x, 100.0 + 70 * n, 52.0, 52.0] for n in range(len(keys))]
    elif kind == "half":
        # since ruling D1 (24 Nov): the opened layout, its boxes as fully open (the panes' boxes below), the keys in the column beside the mail
        desk = "desk-at-half" in mut and pose == "90" and surface in (M6_SURFACE, M7_SURFACE)
        # TR1c (the hinge record of 1 Dec, hinge-probe-01081932.out): the opened Duo's space is the APP's box (867, the panes' app_w), the column's
        # keys stand right of it in the system's column (a key's own box 867,253,68,69) and the column's layer is the app's box and the column (0 to 951)
        fs.update(arrangement="half-fold" if desk else ("stack" if ("stack-while-partly-open" in mut and pose == "90") else "two-panes"), space_w=867.0, space_h=669.0, stack_w=382.0, column_x=0.0, column_w=951.0, column_y=0.0, column_h=669.0,
                  mode="column" if keys else "none")
        fs["keys"] = keys
        fs["key_frames"] = [[(440.0 if ("band-ignored" in mut and n == 0) else 867.0), 100.0 + 70 * n, 68.0, 69.0] for n in range(len(keys))]
        band = {"set": False, "band_source": "middle", "from": BAND[0], "to": BAND[1], "axis": "x", "arrangement": fs["arrangement"]}
        if desk:   # 5b9be8990: the reply's desk, the open mail's deck, their views on screen
            band["arrangement"] = "desk" if surface == M6_SURFACE else "deck"
            drawn = ["duo-fold.stage", "duo-fold." + band["arrangement"]]
        # the panes as open: the list's box across the screen's middle (its content kept clear of the band), the mail after the room
        panes = {"drawn": True, "app_w": 867.0, "list_x": 0.0, "list_y": 0.0, "list_w": 475.5, "list_h": 669.0, "mail_x": 485.0, "mail_y": 0.0, "mail_w": 382.0, "mail_h": 669.0}
    else:
        fs.update(arrangement="stack" if "arrangement-forced-stack" in mut else "two-panes", space_w=867.0, space_h=669.0, stack_w=382.0, column_x=0.0, column_w=951.0, column_y=0.0, column_h=669.0,
                  mode="column" if keys else "none")
        x = 940.0 if "clipped-row" in mut else 867.0
        fs["keys"], fs["key_frames"] = keys, [[x, 100.0 + 70 * n, 68.0, 69.0] for n in range(len(keys))]
        end = 500.0 if "clipped-row" in mut else 382.0
        panes = {"drawn": True, "app_w": 867.0, "list_x": 0.0, "list_y": 0.0, "list_w": 382.0, "list_h": 669.0, "mail_x": 485.0, "mail_y": 0.0, "mail_w": end, "mail_h": 669.0}
    return {"frame": fs, "band": band, "hinge": hinge, "panes": panes, "measured": measured, "drawn": drawn}


class ModelWorld:
    """The model Duo as a run's world: AXe calls and screenshots are logged, never run."""
    def __init__(self, mut=(), stop_after=None):
        self.mut, self.pose, self.surface, self.axe, self.shots, self.stop_after = set(mut), "closed", "", [], 0, stop_after

    def hinge(self, pose):
        self.axe.append(axe_argv(pose, "MODEL-UDID"))
        self.pose = pose
        return True, ""

    def records(self, surface):
        self.surface = surface
        return model_rec(surface, self.pose, self.mut)

    def shot(self, path, pose):
        if "picture-missing" in self.mut:
            return False, "no file written"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(PNG)
        self.shots += 1
        return True, ""

    def close(self):
        self.axe.append(axe_argv("closed", "MODEL-UDID"))


class ModelDriver:
    def __init__(self, refuse=(), die_at=None, gone=()):
        self.refuse, self.die_at, self.calls, self.gone = set(refuse), die_at, 0, set(gone)

    def reach(self, st):
        self.calls += 1
        if self.die_at and self.calls >= self.die_at:
            raise KeyboardInterrupt("the run was cut")
        if st[0] in self.gone:
            raise OSError("socket closed")
        return ("NOT JUDGED", "the door %s is refused" % st[3][0][1]) if st[0] in self.refuse else ("PASS", "reached %s" % st[4])


def model_states(surfaces=MODEL_SURFACES):
    """{id: state tuple} (screen, state, caption, steps, want) for the model's screens."""
    return {state_id(s, "home"): (s, "home", s, [("click", s + ".door")], s) for s in surfaces}


class ProbeClock:
    """The probe's clock in the model: sleep moves it, nothing waits."""
    def __init__(self):
        self.t = 1000.0

    def now(self):
        return self.t

    def sleep(self, d):
        self.t += max(0.0, d)


class ProbeWorld:
    """The model hinge for the probe: `sets` logs each argument; the status is the rule's (status_of(previous arg, arg)), the frame draws stack while closed."""
    def __init__(self, status_of):
        self.sets, self.status_of, self.status, self.deg = [], status_of, "closed", 0.0

    def set_hinge(self, arg):
        prev = self.sets[-1] if self.sets else "closed"
        self.sets.append(arg)
        self.deg = 0.0 if arg == "closed" else float(arg) + 1.0
        self.status = self.status_of(prev, arg)
        return True, ""

    def hinge_rows(self):
        return ({"status": self.status, "angle": self.deg * math.pi / 180.0, "source": "system"},
                {"arrangement": "stack" if self.status == "closed" else "two-panes"})


def probe_rule(prev, arg):
    return "closed" if arg in ("closed", "30") else "partly-open"


def probe_rule_sticky(prev, arg):
    """G4 as read on dev-cca1bed9e: from 30 the move to 90 stays closed."""
    return "closed" if arg in ("closed", "30") or (prev == "30" and arg == "90") else "partly-open"


class OpenedWorld:
    """The model opened Duo for the N2 record: the frame draws `keys` with boxes; `carried` ids answer a measure."""
    def __init__(self, keys, carried=()):
        self.keys, self.carried, self.sets = list(keys), set(carried), []

    def hinge(self, pose):
        self.sets.append(pose)
        return True, ""

    def hinge_rows(self):
        return {"status": "open", "angle": math.pi, "source": "system"}, self.frame_row()

    def frame_row(self):
        return {"surface": "iphone-composer", "arrangement": "two-panes", "mode": "column", "keys": self.keys,
                "key_frames": [[875.0, 100.0 + 70 * n, 68.0, 68.0] for n in range(len(self.keys))], "words": ["Write", "Attach", "Send"][:len(self.keys)],
                "key_kinds": ["press"] * len(self.keys)}

    def measure_box(self, ax):
        return {"x": 10.0, "y": 20.0, "w": 30.0, "h": 40.0} if ax in self.carried else None


class Tally:
    def __init__(self):
        self.n, self.f, self.lines = 0, 0, []

    def case(self, cid, ok, why):
        self.n += 1
        self.f += 0 if ok else 1
        print("%s %s :: %s" % ("PASS" if ok else "FAIL", cid, why))

    def line(self):
        return "%d checks, %d failed, 0 not judged" % (self.n, self.f)


def selftest():
    t = Tally()
    quiet = lambda s: None
    # 1. the clean model: every screen at every pose reads PASS, and the pose-bound cases are judged where they belong
    seen_cases = set()
    for s in MODEL_SURFACES:
        for p in POSES:
            cases = judge(model_rec(s, p), p, s)
            seen_cases |= {c[0] for c in cases}
            t.case("clean.%s@%s" % (s, p), verdict_of(cases) == "PASS", why_of(cases)[:160])
    t.case("clean.every-case-is-judged-somewhere", seen_cases >= {"hinge-follows", "arrangement", "band-clear", "keys-beside-column", "half-open-draws-the-opened-layout", "fills-space"}, "cases judged: %s" % sorted(seen_cases))
    # 2. each MUTANT of the model: the named case reads red on some screen at some pose
    for mut, cid in (("frame-keyed-on-opened-width", "arrangement"), ("band-ignored", "band-clear"), ("desk-at-half", "half-open-draws-the-opened-layout"), ("arrangement-forced-stack", "arrangement"),
                     ("keys-in-the-stack", "keys-beside-column"), ("keys-in-the-foot", "keys-beside-column"), ("hinge-reading-wrong", "arrangement"), ("pose-told-to-the-app", "hinge-follows"), ("clipped-row", "fills-space"),
                     ("stack-while-partly-open", "arrangement")):
        red = [(s, p) for s in MODEL_SURFACES for p in POSES if any(c[0] == cid and c[1] == FAIL for c in judge(model_rec(s, p, (mut,)), p, s))]
        t.case("mutant.%s" % mut, bool(red), "MUTANT %s: %s on %s" % (mut, "red" if red else "NOT RED", ("%s@%s" % red[0]) if red else cid))
    # 2b. TR1b: the stack is judged against the keys' own boxes; the keys-in-the-stack copy reads red by the stack, and a key with no box is named apart
    st_red = [c for c in judge(model_rec("iphone-inbox", "closed", ("keys-in-the-stack",)), "closed", "iphone-inbox") if c[0] == "keys-beside-column"]
    t.case("keys.stack-judged-by-the-keys-own-boxes", bool(st_red) and st_red[0][1] == FAIL and "starts inside the stack that ends at 382" in st_red[0][2], st_red[0][2][:200] if st_red else "no case")
    nb = model_rec("iphone-thread", "closed")
    nb["frame"]["key_frames"][1] = []
    nb_c = [c for c in judge(nb, "closed", "iphone-thread") if c[0] == "keys-beside-column"]
    t.case("keys.no-box-named-apart", bool(nb_c) and nb_c[0][1] == FAIL and "drawn with no box: iphone-thread.key.snooze" in nb_c[0][2] and "inside the stack" not in nb_c[0][2], nb_c[0][2][:200] if nb_c else "no case")
    # 2c. TR1c: the arrangement against the status the system reports; a status not the step's is NOT JUDGED with the status and the angle, never PASS
    mm = judge(model_rec("iphone-inbox", "30", ("system-closed-at-30",)), "30", "iphone-inbox")
    t.case("status.mismatch-not-judged", verdict_of(mm) == "NOT JUDGED" and "'closed'" in why_of(mm) and "angle 31" in why_of(mm) and "partly-open" in why_of(mm),
           "%s: %s" % (verdict_of(mm), why_of(mm)[:220]))
    hw = judge(model_rec("iphone-inbox", "90", ("hinge-reading-wrong",)), "90", "iphone-inbox")
    t.case("status.never-pass-on-another-status", verdict_of(hw) != "PASS", "status closed at 90, two panes drawn: %s" % verdict_of(hw))
    # 3. the run: slices, order, resume, early stop, pictures, not judged
    tmp = tempfile.mkdtemp(prefix="duoposes-self.")
    try:
        states = model_states()
        ids = list(states)
        sfp = lambda pose: dict(states)

        def run(tag, world=None, driver=None, chosen=None, poses=None, stamp="b1"):
            w, d = world or ModelWorld(), driver or ModelDriver()
            out = os.path.join(tmp, tag)
            rows = run_slice(w, d, sfp, chosen if chosen is not None else ids, poses if poses is not None else POSES, out, stamp, say=quiet)
            return rows, w, d, out

        rows, w, d, out = run("full")
        t.case("run.whole", len(rows) == len(ids) * 5 and totals(rows)[0] == "%d checks, 0 failed, 0 not judged" % (len(ids) * 5) and totals(rows)[1] == 0, totals(rows)[0])
        man = load_manifest(out)["rows"]
        k = row_key(ids[1], "90")
        t.case("run.manifest-and-pictures", len(man) == len(rows) and man[k]["hinge"]["status"] == "partly-open" and man[k]["build"] == "b1" and png_ok(os.path.join(out, man[k]["picture"])),
               "%d manifest rows; %s: hinge %s, picture %s" % (len(man), k, man[k]["hinge"], man[k]["picture"]))
        moves = [a[3] for a in w.axe]
        t.case("run.order", moves == ["closed", "30", "90", "150", "180", "closed"], "hinge moves %s (one per pose, then closed)" % moves)
        # order inside: every screen at one pose before the next pose (rows come pose by pose)
        t.case("run.pose-major", [r["pose"] for r in rows] == [p for p in POSES for _ in ids], "poses in row order: %s" % [r["pose"] for r in rows][:6])
        # slice: two screens, one pose
        rows2, w2, d2, _ = run("slice", chosen=ids[:2], poses=["90"])
        t.case("run.slice", [(r["screen"], r["pose"]) for r in rows2] == [(i, "90") for i in ids[:2]] and [a[3] for a in w2.axe] == ["90", "closed"], "%d rows, hinge %s" % (len(rows2), [a[3] for a in w2.axe]))
        pk, bad = pick(["iphone-inbox.list", "iphone-thread.duo-c2", "iphone-thread.open"], ["iphone-thread", "duo", "nope", "iphone-inbox.*"])
        t.case("run.slice-words", pk == ["iphone-inbox.list", "iphone-thread.duo-c2", "iphone-thread.open"] and bad == ["nope"], "chosen %s, unknown %s" % (pk, bad))
        # resume: the same stamp skips every judged row and moves no hinge; another stamp runs again
        out_r = out
        w3, d3 = ModelWorld(), ModelDriver()
        rows3 = run_slice(w3, d3, sfp, ids, POSES, out_r, "b1", say=quiet)
        t.case("run.resume", d3.calls == 0 and w3.axe == [] and len(rows3) == len(rows), "same build: %d doors driven, %d hinge moves, %d rows kept" % (d3.calls, len(w3.axe), len(rows3)))
        w4, d4 = ModelWorld(), ModelDriver()
        run_slice(w4, d4, sfp, ids, POSES, out_r, "b2", say=quiet)
        t.case("run.resume-other-build", d4.calls == len(ids) * 5, "another build stamp: %d of %d doors driven again" % (d4.calls, len(ids) * 5))
        # a row whose picture is gone, and a NOT JUDGED row, run again
        os.remove(os.path.join(out_r, man[k]["picture"]))
        w5, d5 = ModelWorld(), ModelDriver()
        run_slice(w5, d5, sfp, ids, POSES, out_r, "b2", say=quiet)
        t.case("run.resume-lost-picture", d5.calls == 1, "a row with no picture on disk runs again: %d door driven" % d5.calls)
        # NOT JUDGED with its reason, and the totals line says it
        rows6, _, _, _ = run("nj", driver=ModelDriver(refuse=["iphone-settings"]), poses=["closed"])
        nj = [r for r in rows6 if r["verdict"] == "NOT JUDGED"]
        t.case("run.not-judged-names-the-reason", len(nj) == 1 and "refused" in nj[0]["reason"] and totals(rows6)[0] == "4 checks, 0 failed, 1 not judged" and totals(rows6)[1] == 1,
               "%s | %s" % (totals(rows6)[0], nj[0]["reason"] if nj else "none"))
        rows7, _, _, _ = run("nj2", driver=ModelDriver(refuse=["iphone-settings"]), poses=["closed"])
        w8 = ModelWorld(); d8 = ModelDriver()
        run_slice(w8, d8, sfp, ids, ["closed"], os.path.join(tmp, "nj2"), "b1", say=quiet)
        t.case("run.not-judged-runs-again", d8.calls == 1, "a NOT JUDGED row is driven again on the next run (%d door)" % d8.calls)
        # an app that went away on one screen: that row is NOT JUDGED with the error, the others still run
        rowsg, wg, _, _ = run("gone", driver=ModelDriver(gone=["iphone-thread"]), poses=["90"])
        t.case("run.app-gone-on-one-screen", [r["verdict"] for r in rowsg] == ["PASS", "NOT JUDGED", "PASS", "PASS"] and "socket closed" in rowsg[1]["reason"] and wg.axe[-1][3] == "closed", "%s | %s" % ([r["verdict"] for r in rowsg], rowsg[1]["reason"]))
        # a row that fails names the case
        rowsf, _, _, _ = run("fail", world=ModelWorld(mut=["band-ignored"]), poses=["30"])
        t.case("run.fail-names-the-case", any(r["verdict"] == "FAIL" and "band-clear" in r["reason"] for r in rowsf) and totals(rowsf)[1] == 1, totals(rowsf)[0])
        # TR1c: a pose whose rows read another status says so in ONE line at the step's end
        sl30 = []
        rows30 = run_slice(ModelWorld(mut=["system-closed-at-30"]), ModelDriver(), sfp, ids, ["30"], os.path.join(tmp, "s30"), "b1", say=sl30.append)
        endl = [ln for ln in sl30 if ln.startswith("pose 30:")]
        t.case("status.step-end-line", [r["verdict"] for r in rows30] == ["NOT JUDGED"] * len(ids) and len(endl) == 1 and sl30.index(endl[0]) == len(ids)
               and "4 of 4" in endl[0] and "closed" in endl[0] and "31" in endl[0], "%s | %s" % ([r["verdict"] for r in rows30], endl))
        # an early stop closes the hinge
        w9 = ModelWorld()
        try:
            run("early", world=w9, driver=ModelDriver(die_at=7))
        except KeyboardInterrupt:
            pass
        t.case("run.closed-again", bool(w9.axe) and w9.pose != "closed" and w9.axe[-1][3] == "closed", "after a stop at the 7th door the last AXe call was `hinge set %s`" % w9.axe[-1][3])
        # no forbidden command was ever built
        verbs = {a[1] for w_ in (w, w2, w9) for a in w_.axe}
        t.case("run.axe-verbs", verbs == {"hinge"} and all(a[:2] == [AXE, "hinge"] and a[-2] == "--udid" for a in w.axe), "AXe verbs used: %s" % sorted(verbs))
        # 4. the broken copies of the run (SEAM): each reads red on its own case
        SEAM["stale_ok"] = True
        w10, d10 = ModelWorld(), ModelDriver()
        run_slice(w10, d10, sfp, ids, POSES, out_r, "b9", say=quiet)      # the manifest holds b2 rows (and b1 ones overwritten): a stale build stamp skipped
        SEAM["stale_ok"] = False
        t.case("mutant.stale-build-resumed", d10.calls < len(ids) * 5, "MUTANT stale-build-resumed: %s on run.resume-other-build (%d of %d doors driven for a new build)" % ("red" if d10.calls < len(ids) * 5 else "NOT RED", d10.calls, len(ids) * 5))
        SEAM["hinge_each"] = True
        w11 = ModelWorld(); run("each", world=w11, poses=["90"])
        SEAM["hinge_each"] = False
        t.case("mutant.hinge-moved-per-screen", [a[3] for a in w11.axe] != ["90", "closed"], "MUTANT hinge-moved-per-screen: %s on run.order (hinge moves %s)" % ("red" if [a[3] for a in w11.axe] != ["90", "closed"] else "NOT RED", [a[3] for a in w11.axe]))
        SEAM["keep_open"] = True
        w12 = ModelWorld()
        try:
            run("keep", world=w12, driver=ModelDriver(die_at=3), poses=["90"])
        except KeyboardInterrupt:
            pass
        SEAM["keep_open"] = False
        t.case("mutant.device-left-open", w12.axe[-1][3] != "closed", "MUTANT device-left-open: %s on run.closed-again (the last AXe call was `hinge set %s`)" % ("red" if w12.axe[-1][3] != "closed" else "NOT RED", w12.axe[-1][3]))
        SEAM["all_screens"] = True
        sel, _ = select_ids(ids, ids[:1])
        SEAM["all_screens"] = False
        t.case("mutant.slice-ignored", len(sel) != 1, "MUTANT slice-ignored: %s on run.slice (a one-screen slice chose %d)" % ("red" if len(sel) != 1 else "NOT RED", len(sel)))
        rowsm, _, _, _ = run("nopic", world=ModelWorld(mut=["picture-missing"]), poses=["open"])
        t.case("mutant.picture-missing", any(r["verdict"] == "FAIL" and "picture" in r["reason"] for r in rowsm), "MUTANT picture-missing: %s on picture" % ("red" if any(r["verdict"] == "FAIL" and "picture" in r["reason"] for r in rowsm) else "NOT RED"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # 4b. TR1b: the hinge probe keeps every reading, in the lead's order, and judges nothing
    pc, pw, plines = ProbeClock(), ProbeWorld(probe_rule), []
    pn, pref = hinge_probe(pw, plines.append, now=pc.now, sleep=pc.sleep)
    want_sets = ["closed", "30", "45", "60", "75", "90", "closed", "90", "30", "90"]
    t.case("probe.order", pw.sets == want_sets, "hinge set %s" % pw.sets)
    per = int(round(PROBE_FOR_S / PROBE_EVERY_S)) + 1
    moves = [m for m, _ in probe_plan()]
    counts = {m: sum(1 for ln in plines if " move=%s " % m in ln) for m in moves}
    ts = [ln.split(" t=")[1].split(" ")[0] for ln in plines if " move=30-90 " in ln]
    t.case("probe.readings", pn == per * len(want_sets) and pref == 0 and moves[-2:] == ["90-30", "30-90"] and "closed-90" in moves and set(counts.values()) == {per}
           and ts[:2] == ["0.0", "0.5"] and ts[-1] == "15.0", "%d readings, %d per move %s; 30-90 at t %s .. %s" % (pn, per, counts, ts[:2], ts[-1:]))
    t.case("probe.code-words", bool(plines) and all(re.match(r"^probe( [a-z_]+=[A-Za-z0-9._,-]+)+$", ln) for ln in plines) and not any(w in ln for ln in plines for w in ("PASS", "FAIL", "wanted")),
           "every line `probe key=word ...`, no verdict: %s" % (plines[:1] or ["no line"]))
    sc, sw_, sl = ProbeClock(), ProbeWorld(probe_rule_sticky), []
    hinge_probe(sw_, sl.append, now=sc.now, sleep=sc.sleep)
    s3090 = {ln.split(" status=")[1].split(" ")[0] for ln in sl if " move=30-90 " in ln}
    sc90 = {ln.split(" status=")[1].split(" ")[0] for ln in sl if " move=closed-90 " in ln}
    a45 = [ln for ln in sl if " move=30-45 " in ln][-1:]
    t.case("probe.keeps-what-the-row-says", s3090 == {"closed"} and sc90 == {"partly-open"} and bool(a45) and "angle=46 " in a45[0] and "arrangement=two-panes" in a45[0],
           "30-90 statuses %s, closed-90 statuses %s; last 30-45 line: %s" % (sorted(s3090), sorted(sc90), a45))
    # 4c. TR1b N2: the opened record names, per id, the state that clicks it, the closed list's key for it, and what the opened frame serves
    try:
        ps_ = phone_shots()
        plan = opened_plan(states_for(ps_, "open", opened_ids=False)[0], dict(states_for(ps_, "closed")[0]), getattr(ps_, "DUO_IDS", {}))
    except Exception as e:      # the lists could not be read: a red case, never a silent pass
        plan = []
        print("the lists could not be read: %s" % e)
    got = {r["id"]: r["key"] for r in plan}
    want_keys = {"iphone-composer.attach": "iphone-composer.key.tools.1", "iphone-composer.send": "iphone-composer.key.act", "iphone-composer.ai.write": "iphone-composer.key.tools.0",
                 "iphone-search.filter": "iphone-search.key.tools.0", "iphone-search.save": "iphone-search.key.tools.1"}
    t.case("probe.opened-plan-from-the-lists", got == want_keys and all(("click", r["id"]) not in [tuple(x[:2]) for x in r["steps"]] and r["steps"] for r in plan),
           "id -> the closed list's key: %s; states %s" % (got, [r["state"] for r in plan]))
    ow, olines = OpenedWorld(["iphone-composer.key.tools.0", "iphone-composer.key.tools.1", "iphone-composer.key.act"], carried=["iphone-search.save"]), []
    mplan = [{"id": i, "state": "m." + i, "steps": [("click", "door." + i)], "want": i.split(".")[0], "key": k} for i, k in sorted(want_keys.items())]
    refused_one = lambda steps, want: ("NOT JUDGED", "the app refused a step: x") if steps[0][1] == "door.iphone-search.save" else ("PASS", "reached")
    om = opened_probe(ow, olines.append, mplan, refused_one)
    att = [ln for ln in olines if " id=iphone-composer.attach " in ln and " carried=" in ln]
    sav = [ln for ln in olines if " id=iphone-search.save " in ln and " reached=" in ln]
    t.case("probe.opened-record", ow.sets == ["open"] and bool(att) and "carried=no " in att[0] and "key=iphone-composer.key.tools.1 key_drawn=yes key_box=875,170,68,68 key_word=Attach" in att[0]
           and len([ln for ln in olines if " keys=" in ln]) == 5 and any("reached=not-judged" in ln for ln in sav) and om == 1
           and all(re.match(r"^probe( [a-z_]+=[A-Za-z0-9._,-]+)+$", ln) for ln in olines) and not any(w in ln for ln in olines for w in ("PASS", "FAIL")),
           "hinge %s; %d lines, %d missed; attach: %s; save: %s" % (ow.sets, len(olines), om, att[:1], sav[:1]))
    # 5b. TR1c N2: no state at any pose clicks a page door no Duo layout registers; the list of those doors is the app's own
    try:
        src_ = lambda rel: open(os.path.join(ROOT, rel), encoding="utf-8").read()
        ids_ = dict(re.findall(r'static let (\w+) = "(iphone-composer[^"]*)"', src_("Sources/Features/ComposerPhone/ComposerPhoneIds.swift")))
        pd = re.search(r"static let pageDoors = \[([^\]]*)\]", src_("Sources/Features/ComposerPhone/ComposerPhoneKeys.swift")).group(1)
        comp = [ids_.get(n.strip().split(".")[-1], "?" + n.strip()) for n in pd.split(",")]
        blk = re.search(r"if hasList && !column \{(.*?)\n        \}", src_("Sources/Features/SearchPhone/SearchPhoneFeature.swift"), re.S).group(1)
        srch = re.findall(r'c\["(iphone-search[^"]*)"\]', blk)
        t.case("n2.undrawn-doors-are-the-apps", sorted(comp + srch) == sorted(DUO_UNDRAWN), "the app's page doors %s + %s; the check's %s" % (comp, srch, DUO_UNDRAWN))
    except Exception as e:       # a source that moved: a red case, never a silent pass
        t.case("n2.undrawn-doors-are-the-apps", False, "the sources could not be read: %s" % e)
    try:
        ps2 = phone_shots()
        hits = ["%s@%s %s" % (i, p, st_[1]) for p in POSES for i, st in states_for(ps2, p)[0] for st_ in st[3] if st_[:1] in (("click",), ("wait",)) and len(st_) >= 2 and st_[1] in DUO_UNDRAWN]
        t.case("n2.no-state-clicks-an-undrawn-door", not hits, "%d state steps name a page door no Duo layout draws%s" % (len(hits), "" if not hits else ": %s" % hits[:8]))
        SEAM["phone_ids_opened"] = True
        try:
            mh = [i for i, st in states_for(ps2, "open")[0] for st_ in st[3] if st_[:1] == ("click",) and len(st_) >= 2 and st_[1] in DUO_UNDRAWN]
        finally:
            SEAM["phone_ids_opened"] = False
        t.case("mutant.phone-ids-opened", bool(mh), "MUTANT phone-ids-opened: %s on n2.no-state-clicks-an-undrawn-door (%d open states)" % ("red" if mh else "NOT RED", len(mh)))
        mp = dict(states_for(ps2, "open")[0])
        t.case("n2.opened-steps-click-the-keys", [x[1] for x in mp["iphone-composer.add-sheet"][3]][-1] == "iphone-composer.key.tools.1" and [x[1] for x in mp["iphone-search.save-sheet"][3]][-1] == "iphone-search.key.tools.1",
               "open: add-sheet's last click %s, save-sheet's %s" % (mp["iphone-composer.add-sheet"][3][-1], mp["iphone-search.save-sheet"][3][-1]))
    except Exception as e:
        t.case("n2.no-state-clicks-an-undrawn-door", False, "the states could not be loaded: %s" % e)
    # 5. the AXe lines, the screens, the source
    t.case("axe.lines", [axe_argv(p, "U")[1:] for p in POSES] == [["hinge", "set", a, "--no-wait", "--udid", "U"] for a in ("closed", "30", "90", "150", "180")], "the five `axe hinge set` lines")
    src = open(os.path.abspath(__file__), encoding="utf-8").read()
    body = src
    banned = ["ls" + "of", "screen" + "Config", "Simulator" + ".app", "axe " + "mirror", "axe " + "agent", "agent " + "skills", '"mir' + 'ror"', '"ag' + 'ent"']
    cmds = [ln for ln in body.splitlines() if re.search(r"subprocess|\[AXE|\"xcrun\"", ln)]
    hit = [b for b in banned if any(b in ln for ln in cmds)]
    t.case("src.no-forbidden-command", not hit, "no lsof, screen power command, Simulator window, axe mirror or axe agent in a command line of this file%s" % ("" if not hit else ": %s" % hit))
    try:
        ps = phone_shots()
        sts, errs = states_for(ps, "closed")
        got = [i for i, _ in sts]
        t.case("screens.set", not errs and len(got) == len(set(got)) and len(got) >= 100 and any(i.startswith("iphone-outside-") for i in got) and any(".duo-c" in i for i in got),
               "%d screen ids, unique; the outside-the-app previews and the Duo column states are in" % len(got))
        pk, bad = pick(got, ["duo"])
        t.case("screens.duo-slice", len(pk) >= 5 and not bad, "`duo` picks %d ids" % len(pk))
    except Exception as e:   # the state list could not be built: a red case, never a silent pass
        t.case("screens.set", False, "phone-shots states could not be loaded: %s" % e)
    print(t.line())
    return 0 if t.f == 0 else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--hinge-probe" in argv:
        return main_probe(argv)
    if "--list" in argv:
        ps = phone_shots()
        sts, errs = states_for(ps, "closed")
        for i, _ in sts:
            print(i)
        print("poses: %s" % ",".join(POSES))
        return 1 if errs else 0
    return main_driven(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
