#!/usr/bin/env python3
"""Whoosh beside another app on the iPhone Duo (M9, docs/lanes/iphone-plan.json todo mobile-duo-splitapp; drawn: iphone-duo-s1 d.mjs "M9").

Drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR). The lead launches it twice at a half's space with the outer edge injected
(RIG_SPACE=<half> RIG_OUTER_EDGE=leading, then =trailing); the check reads which edge was injected from the app's own row and judges that side:
  rows iphone-duo-splitapp.state   outer_edge, rule_edge, frame_edge, arrangement, beside, content_side
  rows iphone-frame.state          the frame's arrangement, mode (column or foot), edge, the keys drawn
Cases: DSA-1.outer-known (NOT JUDGED with the remedy when no outer edge was injected), .half (the one stack shows), .rule (the rule's edge is the outer edge),
.column (the frame draws the keys in a column on that edge), .app-beside (the app's box stands on the other side of the column), .key (the first key is
clicked once and its screen opens), .field-key-clear (SP1: the field key's drawn box never crosses the field's drawn box), source cases on the Swift folder. No Duo size is typed anywhere: the half is the space the rig gives.
Self-test: python3 checks/duosplitapp-check.py --selftest   (a stand-in phone; clean is green for both edges, every mutant turns its case red)
Last line: 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
"""
import os
import re
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
FOLDER = os.path.join(ROOT, "Sources", "Features", "DuoSplitApp")
SPLIT, FRAME = "iphone-duo-splitapp.state", "iphone-frame.state"
OPPOSITE = {"leading": "trailing", "trailing": "leading"}
WAIT_S, STEP_S = 5.0, 0.1
REMEDY = ("no outer edge was injected: run the Duo launch with RIG_SPACE=<a half's space> and RIG_OUTER_EDGE=leading (then trailing), "
          "docs/IPHONE-DIGEST.md; the lead runs it")

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead)
# MUT edge-ignored            | DSA-1.column      | the frame always draws the column on the trailing edge, whatever the outer edge
# MUT edge-swapped            | DSA-1.column      | the column on the edge opposite to the outer edge (the left app gets controls on the right)
# MUT keys-in-foot            | DSA-1.column      | the keys stay in the foot bar beside another app (mode foot)
# MUT app-under-column        | DSA-1.app-beside  | the app keeps the whole space: its box is not narrowed by the column
# MUT rule-not-applied        | DSA-1.rule        | the rule answers no edge (the frame's edge and the rule's differ)
# MUT not-a-half              | DSA-1.half        | the space is wide enough for two panes: not a half, the stack does not show
# MUT key-inert               | DSA-1.key         | the first key of the column opens nothing
# MUT field-key-on-field      | DSA-1.field-key-clear | the field key drawn at the APP box's edge, not in the column (K3.1's place in a stand-in: the overlay sized to the app's box)
# MUT no-outer-edge           | (DSA-1.outer-known NOT JUDGED, names the remedy) | the launch carries no outer edge
# MUT origin-moved            | DSA-1.space-on-screen | the space's top on the screen 2 pt lower on the leading edge (the box the device gives moved)
# MUT title-moved             | DSA-1.title-in-space | the title's top 2 pt lower inside the space (the app's own layout moved)
# MUT src-size-typed          | DSA-src.no-size   | a Duo size typed in the rule (the literal 469)
# MUT src-stack-gate-removed  | DSA-src.stack-gate | the outer edge counts in any arrangement (the `arrangement == stack` test removed)
# MUT src-system-last         | DSA-src.system-wins | the system's reported edge no longer comes first
# MUT src-inner-stack         | DSA-src.one-stack | a `NavigationStack {` opened in this folder


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class Run:
    def __init__(self, ctl, clock):
        self.ctl, self.clock, self.cases = ctl, clock, []

    def case(self, cid, fn):
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def wait_for(self, read, want):
        end, got = self.clock.now() + WAIT_S, read()
        while got != want and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def row(self, ax):
        return self.ctl.rows(ax)[0]


def read_folder(folder):
    out = {}
    for n in sorted(os.listdir(folder)):
        if n.endswith(".swift"):
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                out[n] = f.read()
    return out


def code(text):
    return "\n".join(l.split("//")[0] for l in text.splitlines())


def hits(texts, pattern):
    return ["%s:%d" % (n, i + 1) for n, t in texts.items() for i, l in enumerate(code(t).splitlines()) if re.search(pattern, l)]


def source_cases(r, folder):
    texts = read_folder(folder)
    rule = code(texts.get("DuoSplitAppEdge.swift", ""))
    size = hits(texts, r"\b(466|469|678|669|951|874|402)\b")
    r.case("DSA-src.no-size", lambda: (not size, "a Duo or phone size typed: %s" % size if size else "no size typed: a half is the space the app is given"))
    dev = hits(texts, r"UIScreen|UIDevice|\.main\.bounds|userInterfaceIdiom|horizontalSizeClass")
    r.case("DSA-src.no-device-read", lambda: (not dev, "a device read: %s" % dev if dev else "no device or screen read"))
    stack = hits(texts, r"NavigationStack\s*[({]")
    r.case("DSA-src.one-stack", lambda: (not stack, "NavigationStack opened in %s" % stack if stack else "none in %d files" % len(texts)))
    gate = "arrangement == PhoneArrangementRule.stack ? outer : nil" in rule
    r.case("DSA-src.stack-gate", lambda: (gate, "the outer edge counts only in the stack arrangement (a half)" if gate else "the outer edge counts without the stack test"))
    order = rule.find("if let system { return system }")
    bar = rule.find("if let barInput { return barInput }")
    outer = rule.find("arrangement == PhoneArrangementRule.stack")
    ok = 0 <= order < bar < outer
    r.case("DSA-src.system-wins", lambda: (ok, "the system's edge first, the rig's bar edge second, the outer edge last" if ok else "the order system, bar input, outer edge is broken"))


# THE PLACEMENT FIGURES (the lead, grant 82, 23 Nov: the split space's pictures moved 1 to 3 points from one launch to the next, both edges):
# per outer edge, the title's top inside the space (head_y - rig_y) and the space's top on the screen (origin_y), points. None until the first
# device run gives them: the cases then read NOT JUDGED naming the measured value, never green.
PLACEMENT = {"leading": {"title": None, "origin": None}, "trailing": {"title": None, "origin": None}}


def placement_cases(r, fr, outer, figures):
    """One line of the served placement at the run's first state (printed on a pass too), then the two cases: the title's top in the space
    (it names the app's own layout) and the space's top on the screen (it names the box the device gives, its safe-area top)."""
    num = lambda k: float(fr[k]) if isinstance(fr.get(k), (int, float)) else None
    vals = {k: num(k) for k in ("origin_y", "rig_y", "scale", "given_x", "given_y", "given_w", "given_h", "head_y")}
    if not r.quiet:
        print("DSA-placement %s: origin_y %s, rig_y %s, scale %s, given [x %s, y %s, w %s, h %s] (its y the safe-area top), head_y %s" % (
            outer, vals["origin_y"], vals["rig_y"], vals["scale"], vals["given_x"], vals["given_y"], vals["given_w"], vals["given_h"], vals["head_y"]))
    fig = figures.get(outer, {})

    def against(cid, got, want, what):
        if got is None:
            r.cases.append((cid, "NOT JUDGED", "%s is not served (origin_y, rig_y, head_y: root/frame dda96b381)" % what))
        elif want is None:
            r.cases.append((cid, "NOT JUDGED", "%s measured %.2f pt on the %s edge: no figure stated yet (PLACEMENT, the first device run gives it)" % (what, got, outer)))
        else:
            r.case(cid, lambda: (abs(got - want) <= 0.5, "%s %.2f pt on the %s edge, the figure %.2f (within 0.5)" % (what, got, outer, want)))
    title = vals["head_y"] - vals["rig_y"] if vals["head_y"] is not None and vals["rig_y"] is not None else None
    against("DSA-1.title-in-space", title, fig.get("title"), "the title's top in the space (head_y - rig_y)")
    against("DSA-1.space-on-screen", vals["origin_y"], fig.get("origin"), "the space's top on the screen (origin_y)")


def split_cases(r):
    st = r.row(SPLIT)
    outer = st.get("outer_edge", "")
    if outer not in OPPOSITE:
        r.cases.append(("DSA-1.outer-known", "NOT JUDGED", REMEDY))
        return
    r.cases.append(("DSA-1.outer-known", "PASS", "outer edge %s injected" % outer))
    fr = r.row(FRAME)
    placement_cases(r, fr, outer, r.figures)
    r.case("DSA-1.half", lambda: (fr.get("arrangement") == "stack", "arrangement %r in a space %sx%s (wanted the one stack: a half is not two panes)" % (fr.get("arrangement"), fr.get("space_w"), fr.get("space_h"))))
    r.case("DSA-1.rule", lambda: (st.get("rule_edge") == outer and st.get("frame_edge") == outer, "outer %s, the rule gives %r, the frame drew %r" % (outer, st.get("rule_edge"), st.get("frame_edge"))))
    r.case("DSA-1.column", lambda: (fr.get("mode") == "column" and fr.get("edge") == outer and bool(fr.get("keys")), "mode %r on edge %r with keys %s (wanted a column on %s)" % (fr.get("mode"), fr.get("edge"), fr.get("keys"), outer)))
    r.case("DSA-1.app-beside", lambda: (st.get("content_side") == outer, "the app's box starts %.0f pt from the leading side and ends %.0f pt from the trailing side (the column is on %s: wanted the box on the other side of it)" % (float(st.get("content_left_pt", 0)), float(st.get("content_right_pt", 0)), outer)))
    r.case("DSA-1.field-key-clear", lambda: field_key_clear(r.ctl, fr))
    keys = fr.get("keys") or []
    if keys:
        before = r.ctl.uistate().get("surface")
        r.ctl.click(keys[0])
        r.case("DSA-1.key", lambda: (r.wait_for(lambda: r.ctl.uistate().get("surface") != before, True) is True, "the first key %s was clicked once from %r; the screen is now %r" % (keys[0], before, r.ctl.uistate().get("surface"))))
        r.ctl.send("fixture", "reset")


def field_key_clear(ctl, fr):
    """SP1 (the lead, 1 Dec; dev-492ec9d7e splitapp-*-shots: 20 of 36 FAIL, "the key <screen>.key.field-key crosses the field's box by 58 x 46"):
    beside another app, the foot's field key (Compose) stands in the column, never on the field. The two boxes as DRAWN (`measure`), the field's
    id from the frame's row (`field`, or its `.foot.field` form). None (not judged) when the foot or a box is not there to read."""
    if not fr.get("foot_drawn") or not fr.get("field"):
        return None, "no foot drawn on %r (foot_drawn %r, field %r): nothing to judge" % (fr.get("surface"), fr.get("foot_drawn"), fr.get("field"))
    key = next((k for k in fr.get("keys") or [] if k.endswith(".key.field-key")), None)
    if key is None:
        return None, "no field key among the keys %s" % fr.get("keys")
    box = lambda ax: (lambda f: [float(f["x"]), float(f["y"]), float(f["w"]), float(f["h"])])(ctl.measure(ax)["frame"])
    field = None
    for ax in (fr["field"], fr["field"].replace(".key.field", ".foot.field")):
        try:
            field = box(ax); break
        except Exception:      # noqa: BLE001  (the app publishes the field under one of its two ids)
            continue
    if field is None:
        return None, "no drawn box for the field %s" % fr["field"]
    k = box(key)
    ox = min(field[0] + field[2], k[0] + k[2]) - max(field[0], k[0])
    oy = min(field[1] + field[3], k[1] + k[3]) - max(field[1], k[1])
    crossed = ox > 1.0 and oy > 1.0
    return not crossed, "the field key %s at %s, the field %s at %s: %s" % (
        key, [round(v, 1) for v in k], fr["field"], [round(v, 1) for v in field],
        "crossed by %.0f x %.0f points" % (ox, oy) if crossed else "apart")


def judge(ctl, clock, folder=FOLDER, figures=None):
    r = Run(ctl, clock)
    r.figures = PLACEMENT if figures is None else figures
    r.quiet = figures is not None      # the selftest's stand-in runs: no placement line printed
    source_cases(r, folder)
    if ctl is None:
        r.cases.append(("DSA-driven", "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh (WHOOSH_SOCKET_DIR)"))
        return r.cases
    try:
        split_cases(r)
    except Exception as e:
        r.cases.append(("DSA-driven", "NOT JUDGED", "%s: %s (the part's patch is not applied: no row %s)" % (type(e).__name__, e, SPLIT)))
    return r.cases


def report(cases):
    f = sum(1 for c in cases if c[1] == "FAIL")
    u = sum(1 for c in cases if c[1] == "NOT JUDGED")
    for cid, v, d in cases:
        print("%-24s %-10s %s" % (cid, v, d))
    print("%d checks, %d failed, %d not judged" % (len(cases), f, u))
    return 1 if f or u else 0


# ---------------------------------------------------------------- the selftest: a stand-in phone written from the plan, never from the app
class FakeClock:
    t = 1000.0

    def now(self):
        return self.t

    def sleep(self, d):
        self.t += d


class StandIn:
    W, H, COL = 469.0, 669.0, 70.0
    TOP, TITLE = 62.0, 40.0          # the stand-in's space top on the screen and its title's top in the space (STANDIN_PLACEMENT)
    KEYS = ["iphone-inbox.back", "iphone-inbox.compose", "iphone-inbox.key.field-key"]
    FIELD_Y, FIELD_H, KEY_W, KEY_H, SIDE, PAD = 594.0, 54.0, 68.0, 68.7, 16.0, 1.0   # SP1: the foot row as drawn (the field 54 tall; the key 68 x 68.7)

    def __init__(self, mut, outer):
        self.mut, self.outer, self.surface = set(mut), ("" if "no-outer-edge" in mut else outer), "iphone-inbox"

    def edge(self):
        if "rule-not-applied" in self.mut:
            return ""
        if "keys-in-foot" in self.mut:
            return ""
        e = self.outer
        if "edge-ignored" in self.mut:
            return "trailing"
        if "edge-swapped" in self.mut:
            return OPPOSITE.get(e, "")
        return e

    def uistate(self):
        return {"surface": self.surface}

    def send(self, verb, *a):
        self.surface = "iphone-inbox"
        return {"ok": True}

    def measure(self, ax):
        e, col = self.edge() or "trailing", self.COL
        app0, app1 = (col, self.W) if e == "leading" else (0.0, self.W - col)
        if ax == "iphone-inbox.foot.field":
            return {"frame": {"x": app0 + self.SIDE, "y": self.FIELD_Y, "w": app1 - app0 - 2 * self.SIDE, "h": self.FIELD_H}}
        if ax == "iphone-inbox.key.field-key":
            if "field-key-on-field" in self.mut:   # K3.1 in a stand-in: the key at the app box's own edge
                x = app0 + self.PAD if e == "leading" else app1 - self.PAD - self.KEY_W
            else:                                   # in the column, at the screen's edge
                x = self.PAD if e == "leading" else self.W - self.PAD - self.KEY_W
            return {"frame": {"x": x, "y": self.FIELD_Y - 4.0, "w": self.KEY_W, "h": self.KEY_H}}
        raise RuntimeError("not measured: " + ax)

    def click(self, ax):
        if ax == "iphone-inbox.back" and "key-inert" not in self.mut:
            self.surface = "iphone-mailboxes"
        return {"ok": True}

    def rows(self, ax):
        e = self.edge()
        if ax == FRAME:
            top = self.TOP + (2.0 if "origin-moved" in self.mut and self.outer == "leading" else 0.0)
            title = self.TITLE + (2.0 if "title-moved" in self.mut else 0.0)
            return [{"arrangement": "two-panes" if "not-a-half" in self.mut else "stack", "space_w": self.W, "space_h": self.H, "mode": "column" if e else "foot",
                     "edge": e, "keys": self.KEYS if e else [], "origin_y": top, "rig_y": top, "scale": 0.857, "given_x": 0.0, "given_y": top,
                     "given_w": 402.0, "given_h": 812.0, "head_y": top + title,
                     "surface": "iphone-inbox", "foot_drawn": bool(e), "field": "iphone-inbox.key.field"}]
        if ax == SPLIT:
            col = 0.0 if "app-under-column" in self.mut else self.COL
            left, right = (col, 0.0) if e == "leading" else ((0.0, col) if e == "trailing" else (0.0, 0.0))
            side = "leading" if left > right + 1 else ("trailing" if right > left + 1 else "")
            return [{"outer_edge": self.outer, "rule_edge": "" if "rule-not-applied" in self.mut else self.outer, "frame_edge": e, "arrangement": "stack",
                     "content_left_pt": left, "content_right_pt": right, "content_side": side}]
        raise RuntimeError("not modelled: " + ax)


SRC_MUTANTS = {
    "src-size-typed": ("DuoSplitAppEdge.swift", "if let system { return system }", "if let system { return system }\n        let half = 469"),
    "src-stack-gate-removed": ("DuoSplitAppEdge.swift", "arrangement == PhoneArrangementRule.stack ? outer : nil", "outer"),
    "src-system-last": ("DuoSplitAppEdge.swift", "if let system { return system }\n        if let barInput { return barInput }", "if let barInput { return barInput }\n        if let system { return system }"),
    "src-inner-stack": ("DuoSplitAppFeature.swift", None, "\nstruct SplitStack: View { var body: some View { NavigationStack { EmptyView() } } }\n"),
}


def mutated_folder(name):
    fname, old, new = SRC_MUTANTS[name]
    d = tempfile.mkdtemp(prefix="duosplit-mutant-")
    for f in os.listdir(FOLDER):
        if f.endswith(".swift"):
            shutil.copy(os.path.join(FOLDER, f), d)
    p = os.path.join(d, fname)
    text = open(p, encoding="utf-8").read()
    if old is None:
        text += new
    else:
        if old not in text:
            raise RuntimeError("mutant %s: %r not found in %s" % (name, old, fname))
        text = text.replace(old, new)
    open(p, "w", encoding="utf-8").write(text)
    return d


STANDIN_PLACEMENT = {e: {"title": StandIn.TITLE, "origin": StandIn.TOP} for e in ("leading", "trailing")}


def standin_run(mut=(), outer="leading", folder=FOLDER, figures=STANDIN_PLACEMENT):
    out = {}
    for cid, verdict, _d in judge(StandIn(mut, outer), FakeClock(), folder, figures):
        out.setdefault(cid, []).append(verdict)
    return out


def selftest():
    table = [[p.strip() for p in l[len("# MUT "):].split("|")] for l in open(os.path.abspath(__file__), encoding="utf-8") if l.startswith("# MUT ")]
    clean = {e: standin_run((), e) for e in ("leading", "trailing")}
    bad = [(e, c) for e, res in clean.items() for c, v in res.items() if any(x != "PASS" for x in v)]
    for e, res in clean.items():
        for cid, v in sorted(res.items()):
            print("clean %-9s %-22s %s" % (e, cid, ",".join(v)))
    print("| mutant | case it turns red | seen red |")
    print("|---|---|---|")
    missed = []
    for name, case, _how in table:
        reds = []
        for e in ("leading", "trailing"):
            folder = mutated_folder(name) if name in SRC_MUTANTS else FOLDER
            try:
                res = standin_run((name,), e, folder)
            finally:
                if folder != FOLDER:
                    shutil.rmtree(folder, ignore_errors=True)
            if name == "no-outer-edge":
                reds.append("NOT JUDGED" in res.get("DSA-1.outer-known", []) and "DSA-1.column" not in res)
            else:
                reds.append("FAIL" in res.get(case, []))
        red = any(reds) if name in ("edge-ignored", "origin-moved") else all(reds)      # a fault of one edge is red on that edge's launch
        print("| %s | %s | %s |" % (name, case, "RED on this case" if red else "NOT RED %s" % reds))
        if not red:
            missed.append(name)
    # the rule while no figure is stated: both placement cases NOT JUDGED naming the value, never green
    unstated = standin_run((), "leading", FOLDER, PLACEMENT if all(v is None for d in PLACEMENT.values() for v in d.values()) else {e: {"title": None, "origin": None} for e in ("leading", "trailing")})
    held = unstated.get("DSA-1.title-in-space") == ["NOT JUDGED"] and unstated.get("DSA-1.space-on-screen") == ["NOT JUDGED"]
    print("no figure stated: the two placement cases read NOT JUDGED %s" % held)
    n = sum(len(r) for r in clean.values()) + len(table) + 1
    f = len(bad) + len(missed) + (0 if held else 1)
    print("clean launches: %d not green %s; %d mutants, %d not seen red %s" % (len(bad), bad, len(table), len(missed), missed))
    print("%d checks, %d failed, 0 not judged" % (n, f))
    return 0 if f == 0 and table else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    from lib.ctl import Ctl, CouldNotDrive
    from lib.phonestart import leave_welcome
    try:
        ctl = Ctl().connect()
    except CouldNotDrive as e:
        sys.stderr.write("not driven: %s\n" % e)
        ctl = None
    leave_welcome(ctl)
    return report(judge(ctl, Clock))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
