#!/usr/bin/env python3
"""The system's own values on the closed iPhone Duo (part duo-b-skill; todo mobile-duo-b-skill, docs/lanes/iphone-plan.json; the skill's
steps in docs/lanes/duo-skill-apply.md).

Run (the lead, on a phone build of this commit, through the Duo tool, in its default pose, which is closed, with NO injected space, edge,
column or fold band):
  WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 sh scripts/iphone-duo-rig.sh <phone .app> -- python3 checks/duosystem-check.py
  python3 checks/duosystem-check.py --selftest    the stand-in, the source cases on this tree, and every broken copy below; no app, no device
Reads (the app's socket): rows iphone-frame.state (the frame's space, its edge and the system's, the launch's inputs, the app's box and the
column's layer). Reads (the check's own environment): DUO_DISPLAY and DUO_DISPLAY_OUTER (exported by scripts/iphone-duo-rig.sh only) and the
rig's injection inputs RIG_SPACE, RIG_BAR_EDGE, RIG_SYSTEM_COLUMN, RIG_FOLD_BAND, RIG_POSE, RIG_OUTER_EDGE, RIG_APP_ARGS.
Clicks nothing. Writes nothing.

The system's column inset is read from the frame's own boxes: the column's layer reaches the screen's edge, the app's box is the space the
system gave the frame; the difference at the reported edge is the inset the system put there (the frame reads no inset, PhoneFrame.swift).
The source cases read the whole phone tree for the skill's shared-state, orientation, idiom and layout-guide patterns, and the frame's path
(the files that turn the system's values into the arrangement) for its safe-area patterns. Sites of a safe-area pattern OUTSIDE the frame's
path are printed as `note:` lines on every run (their parts own them; docs/lanes/duo-skill-apply.md "Open, outside this part").
"""
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
FRAME = "iphone-frame.state"
TREES = ["Sources", os.path.join("apps", "ios")]
# The frame's path: the files that read the system's space and edge and hand them to the arrangement.
FRAME_PATH = ["Sources/Features/PhoneFrame/", "Sources/Features/DuoSystem/", "Sources/App/PhoneRootStack.swift", "Sources/App/PhoneRegistry.swift"]
FRAME_SWIFT, INPUTS_SWIFT = "Sources/Features/PhoneFrame/PhoneFrame.swift", "Sources/Features/PhoneFrame/PhoneFrameInputs.swift"
RULE_SWIFT, APP_SWIFT = "Sources/Features/PhoneFrame/PhoneArrangementRule.swift", "apps/ios/App/WhooshPhoneApp.swift"
SCENE_SWIFT = "Sources/App/ShellScenes.swift"
PROJECT, PLIST = "apps/ios/project.yml", "apps/ios/App/Info.plist"
OWN = "Sources/Features/DuoSystem/"
INJECT_ENV = ["RIG_SPACE", "RIG_BAR_EDGE", "RIG_SYSTEM_COLUMN", "RIG_FOLD_BAND", "RIG_POSE", "RIG_OUTER_EDGE"]
INJECT_FLAGS = ["--layout-space", "--fold-band", "--vertical-bar-edge", "--system-column", "--pose", "--outer-edge"]
SETTLE_S, STEP_S, WAIT_S = 0.5, 0.25, 6.0
STEADY = ["surface", "mode", "edge", "system_edge", "space_w", "space_h", "content_x", "content_w", "column_x", "column_w", "scale"]
REMEDY = "run it through the Duo tool, default pose, nothing injected: WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 sh scripts/iphone-duo-rig.sh <app> -- python3 checks/duosystem-check.py"

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: a changed row or environment; src: a changed copy of one file)
# MUT space-injected      | IP-duosystem-1.no-layout-space   | the row's input_space is 466x678 (the launch carried --layout-space)
# MUT space-env           | IP-duosystem-1.launch-clean      | RIG_SPACE=466x678 in the run's environment
# MUT app-args-band       | IP-duosystem-1.launch-clean      | RIG_APP_ARGS carries --fold-band 455
# MUT edge-injected       | IP-duosystem-1.no-injected-edge  | the row's input_edge is trailing (the launch carried --vertical-bar-edge)
# MUT column-injected     | IP-duosystem-1.no-injected-edge  | the row's system_column is 84 (the stand-in column of --system-column)
# MUT band-injected       | IP-duosystem-1.no-fold-input     | the row's fold_band is 40 (the launch carried --fold-band)
# MUT pose-injected       | IP-duosystem-1.no-fold-input     | the row's pose is closed (the launch carried --pose)
# MUT no-system-edge      | IP-duosystem-1.system-edge       | the row's system_edge is empty (toolbarVerticalEdge read nil, or never read)
# MUT edge-not-system     | IP-duosystem-1.edge-is-system    | the frame's edge is leading while the system reports trailing
# MUT foot-mode           | IP-duosystem-1.column-mode       | the row's mode is foot: the arrangement did not take the system's column
# MUT no-inset            | IP-duosystem-1.system-inset      | the app's box reaches the screen's edge under the system's bar (no inset)
# MUT inset-twice         | IP-duosystem-1.space-is-the-box  | the frame's space is the app's box less the inset again (an inset subtracted from the size)
# MUT scaled              | IP-duosystem-1.device-scale      | the row's scale is 0.68 (a test space larger than the device)
# MUT plain-rig           | IP-duosystem-1.on-the-duo        | no DUO_DISPLAY: the run came through scripts/iphone-rig.sh, not the Duo tool
# MUT inner-screen        | IP-duosystem-1.on-the-duo        | DUO_DISPLAY is the inner screen (3): not the closed pose
# MUT src-main-screen     | IP-duosystem-src.no-main-screen  | DuoSystem/ gains `let w = UIScreen.main.bounds.width`
# MUT src-device          | IP-duosystem-src.no-shared-state | DuoSystem/ gains `let pad = UIDevice.current.model`
# MUT src-orientation     | IP-duosystem-src.no-orientation  | DuoSystem/ gains `if scene.interfaceOrientation.isLandscape {}`
# MUT src-idiom           | IP-duosystem-src.no-idiom        | DuoSystem/ gains `let big = traitCollection.userInterfaceIdiom == .pad`
# MUT src-not-compact     | IP-duosystem-src.room-is-regular | DuoSystem/ gains `let room = sizeClass != .compact`
# MUT src-layout-guide    | IP-duosystem-src.no-old-guides   | DuoSystem/ gains `let g = topLayoutGuide`
# MUT src-inset-minus     | IP-duosystem-src.no-inset-from-size | DuoSystem/ gains `let w = g.size.width - g.safeAreaInsets.trailing`
# MUT src-inset-stored    | IP-duosystem-src.no-inset-stored | DuoSystem/ gains `kept = g.safeAreaInsets.trailing`
# MUT src-inset-read      | IP-duosystem-src.no-inset-read   | PhoneFrame.swift reads outer.safeAreaInsets
# MUT src-edge-unread     | IP-duosystem-src.edge-from-system | PhoneSystemEdgeReader hands down nil, not the environment's edge
# MUT src-decision-moved  | IP-duosystem-src.no-inset-read   | the frame's one listed inset read (F6) changed into another read: unlisted, red
# MUT src-input-first     | IP-duosystem-src.system-first    | PhoneBarEdge.resolve answers input ?? system
# MUT src-edge-from-size  | IP-duosystem-src.system-first    | PhoneBarEdge.resolve answers .trailing for a tall space
# MUT src-device-column   | IP-duosystem-src.no-column-on-device | PhoneFrame.reserved keeps PhoneMetrics.columnWidth with no input
# MUT src-space-not-proxy | IP-duosystem-src.space-from-proxy | the frame's context reads box (the injected space), not geo.size
# MUT src-inputs-always   | IP-duosystem-src.inputs-test-only | PhoneFrameInputs.launch parses the arguments without the test socket
# MUT src-app-lifecycle   | IP-duosystem-src.scene-life      | the app delegate gains applicationDidEnterBackground
# MUT src-no-window-group | IP-duosystem-src.scene-life      | WhooshScene's WindowGroup replaced by a bare view's scene
# MUT src-no-launch-screen | IP-duosystem-src.project-keys   | project.yml and Info.plist lose UILaunchScreen
# MUT src-full-screen     | IP-duosystem-src.project-keys    | project.yml gains UIRequiresFullScreen: true
# MUT src-duo-size        | IP-duosystem-src.no-duo-size     | DuoSystem/ gains the literal 466
# MUT src-hand-colour     | IP-duosystem-src.no-duo-size     | DuoSystem/ gains Color(red: 1, green: 0, blue: 0)
# MUT src-new-minus       | IP-duosystem-src.kept-list       | InboxPhone/ gains a file with `let w = g.size.width - g.safeAreaInsets.leading`
# MUT src-new-walk        | IP-duosystem-src.kept-list       | PhoneKeyboardWatch.swift gains a second screen read through UIApplication.shared (a new line in a listed file)
# MUT src-new-stored      | IP-duosystem-src.kept-list       | SettingsPhone/ gains a file storing `kept = view.safeAreaInsets.top`
# MUT src-geo-action      | IP-duosystem-src.kept-list       | SettingsPhone/ gains `.onGeometryChange(for: CGFloat.self) { $0.safeAreaInsets.bottom } action: { kept = $0 }`
# MUT src-geo-action-lines | IP-duosystem-src.kept-list      | the same, its value and action on three lines
# MUT src-geo-action-model | IP-duosystem-src.kept-list      | the same, kept in a model: `action: { state.inset = $0 }`
# MUT src-on-appear       | IP-duosystem-src.kept-list       | SettingsPhone/ gains `.onAppear { kept = g.safeAreaInsets.bottom }`
# MUT src-on-change       | IP-duosystem-src.kept-list       | SettingsPhone/ gains `.onChange(of: g.safeAreaInsets.bottom) { _, v in kept = v }`
# MUT src-preference      | IP-duosystem-src.kept-list       | SettingsPhone/ gains `.preference(key: InsetKey.self, value: g.safeAreaInsets.bottom)`
# MUT src-frame-geo-action | IP-duosystem-src.no-inset-stored | DuoSystem/ gains the onGeometryChange line that keeps the inset
NEW = OWN + "DuoSystemMutant.swift"
SRC_MUTANTS = {
    "src-main-screen": (NEW, None, "let w = UIScreen.main.bounds.width\n"),
    "src-device": (NEW, None, "let pad = UIDevice.current.model\n"),
    "src-orientation": (NEW, None, "func f() { if scene.interfaceOrientation.isLandscape {} }\n"),
    "src-idiom": (NEW, None, "let big = traitCollection.userInterfaceIdiom == .pad\n"),
    "src-not-compact": (NEW, None, "let room = sizeClass != .compact\n"),
    "src-layout-guide": (NEW, None, "let g = topLayoutGuide\n"),
    "src-inset-minus": (NEW, None, "let w = g.size.width - g.safeAreaInsets.trailing\n"),
    "src-inset-stored": (NEW, None, "func f() { kept = g.safeAreaInsets.trailing }\n"),
    "src-inset-read": (FRAME_SWIFT, "let given = outer.size", "let given = outer.size; let _ = outer.safeAreaInsets"),
    # SC2g (the lead's ruling of 29 Nov 22:2x, F6): the listed read alone is green; the same read of another inset on its line is a new site
    "src-decision-moved": (FRAME_SWIFT, "footUnder = PhoneFootKeyboard.under(laid: outer.safeAreaInsets.bottom)", "footUnder = PhoneFootKeyboard.under(laid: outer.safeAreaInsets.top)"),
    "src-edge-unread": (FRAME_SWIFT, "var body: some View { content(edge) }", "var body: some View { content(nil) }"),
    "src-input-first": (RULE_SWIFT, "        system ?? input\n", "        input ?? system\n"),
    "src-edge-from-size": (RULE_SWIFT, "        system ?? input\n", "        system ?? input ?? (space.width < space.height ? .trailing : nil)\n"),
    "src-device-column": (FRAME_SWIFT, "return inputs.outerEdge == nil ? 0 :", "return inputs.outerEdge == nil ? PhoneMetrics.columnWidth :"),
    "src-space-not-proxy": (FRAME_SWIFT, "let ctx = context(space: geo.size, system: system)", "let ctx = context(space: box, system: system)"),
    "src-inputs-always": (INPUTS_SWIFT, 'guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return .none }', ""),
    "src-app-lifecycle": (APP_SWIFT, "final class WhooshPhoneAppDelegate: NSObject, UIApplicationDelegate {",
                          "final class WhooshPhoneAppDelegate: NSObject, UIApplicationDelegate {\n    func applicationDidEnterBackground(_ application: UIApplication) {}"),
    "src-no-window-group": (SCENE_SWIFT, 'WindowGroup("Whoosh", id: SurfaceSlot.macMain.id) { RootView() }', 'Window("Whoosh", id: SurfaceSlot.macMain.id) { RootView() }'),
    "src-no-launch-screen": ("@launch", None, None),
    "src-full-screen": (PROJECT, "        UILaunchScreen: {}", "        UILaunchScreen: {}\n        UIRequiresFullScreen: true"),
    "src-duo-size": (NEW, None, "let side = 466\n"),
    "src-hand-colour": (NEW, None, "let c = Color(red: 1, green: 0, blue: 0)\n"),
    "src-new-minus": ("Sources/Features/InboxPhone/DuoSystemMutant.swift", None, "let w = g.size.width - g.safeAreaInsets.leading\n"),
    "src-new-walk": ("Sources/Features/PhoneFrame/PhoneKeyboardWatch.swift", "    static let pass = false\n",
                     "    static let pass = false\n    static var h: CGFloat { UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first?.screen.bounds.width ?? 0 }\n"),
    "src-new-stored": ("Sources/Features/SettingsPhone/DuoSystemMutant.swift", None, "func f() { kept = view.safeAreaInsets.top }\n"),
    "src-geo-action": ("Sources/Features/SettingsPhone/DuoSystemMutant.swift", None, "let x = v.onGeometryChange(for: CGFloat.self) { $0.safeAreaInsets.bottom } action: { kept = $0 }\n"),
    "src-geo-action-lines": ("Sources/Features/SettingsPhone/DuoSystemMutant.swift", None, "let x = v.onGeometryChange(for: CGFloat.self) {\n    $0.safeAreaInsets.bottom\n} action: {\n    kept = $0\n}\n"),
    "src-geo-action-model": ("Sources/Features/SettingsPhone/DuoSystemMutant.swift", None, "let x = v.onGeometryChange(for: CGFloat.self) { $0.safeAreaInsets.bottom } action: { state.inset = $0 }\n"),
    "src-on-appear": ("Sources/Features/SettingsPhone/DuoSystemMutant.swift", None, "let x = v.onAppear { kept = g.safeAreaInsets.bottom }\n"),
    "src-on-change": ("Sources/Features/SettingsPhone/DuoSystemMutant.swift", None, "let x = v.onChange(of: g.safeAreaInsets.bottom) { _, v in kept = v }\n"),
    "src-preference": ("Sources/Features/SettingsPhone/DuoSystemMutant.swift", None, "let x = v.preference(key: InsetKey.self, value: g.safeAreaInsets.bottom)\n"),
    "src-frame-geo-action": (NEW, None, "let x = v.onGeometryChange(for: CGFloat.self) { $0.safeAreaInsets.bottom } action: { kept = $0 }\n"),
}


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Run:
    def __init__(self):
        self.cases, self.notes = [], []

    def case(self, cid, fn):
        """fn returns (ok, detail); None as ok = not judged; a read that raises is not judged, never green."""
        try:
            ok, detail = fn()
        except Exception as e:      # noqa: BLE001
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))


# ---------------------------------------------------------------------------------------------------------------- the live cases
def settled_row(ctl, clock):
    """The frame's row once its layout fields read the same twice SETTLE_S apart; None after WAIT_S."""
    end = clock.now() + WAIT_S
    last = ctl.rows(FRAME)[0]
    while clock.now() < end:
        clock.sleep(SETTLE_S)
        now = ctl.rows(FRAME)[0]
        if all(now.get(k) == last.get(k) for k in STEADY):
            return now
        last = now
    return None


def inset_at_edge(s):
    """The system's column inset, from the frame's boxes: the layer reaches the screen's edge, the app's box is the space it got."""
    sc = s.get("scale") or 1
    c0, c1 = s["column_x"] / sc, (s["column_x"] + s["column_w"]) / sc
    a0, a1 = s["content_x"] / sc, (s["content_x"] + s["content_w"]) / sc
    if s.get("system_edge") == "trailing":
        return c1 - a1, (c0, c1, a0, a1)
    if s.get("system_edge") == "leading":
        return a0 - c0, (c0, c1, a0, a1)
    return None, (c0, c1, a0, a1)


def live_cases(r, ctl, env, clock):
    disp, outer = env.get("DUO_DISPLAY", ""), env.get("DUO_DISPLAY_OUTER", "")
    on_duo = bool(disp) and disp == outer
    r.case("IP-duosystem-1.on-the-duo", lambda: (on_duo, "DUO_DISPLAY %r, the outer screen %r (wanted the Duo tool's closed pose: the outer screen)%s"
                                                 % (disp, outer, "" if on_duo else "; " + REMEDY)))
    injected = ["%s=%s" % (k, env[k]) for k in INJECT_ENV if env.get(k)]
    args = env.get("RIG_APP_ARGS", "")
    injected += ["RIG_APP_ARGS carries %s" % f for f in INJECT_FLAGS if f in args.split()]
    r.case("IP-duosystem-1.launch-clean", lambda: (not injected, "injected: %s" % (injected or "none")))
    if not on_duo:
        for cid in ["no-layout-space", "no-injected-edge", "no-fold-input", "system-edge", "edge-is-system", "column-mode", "system-inset",
                    "space-is-the-box", "device-scale"]:
            r.case("IP-duosystem-1." + cid, lambda: (None, "not on the closed Duo: " + REMEDY))
        return
    s = settled_row(ctl, clock)
    if s is None:
        for cid in ["no-layout-space", "no-injected-edge", "no-fold-input", "system-edge", "edge-is-system", "column-mode", "system-inset",
                    "space-is-the-box", "device-scale"]:
            r.case("IP-duosystem-1." + cid, lambda: (None, "the frame's row did not settle in %.0f s" % WAIT_S))
        return
    r.case("IP-duosystem-1.no-layout-space", lambda: (s.get("input_space", "") == "", "the launch's --layout-space %r (wanted none)" % s.get("input_space")))
    r.case("IP-duosystem-1.no-injected-edge", lambda: (s.get("input_edge", "") == "" and not s.get("system_column"),
                                                       "the launch's --vertical-bar-edge %r, --system-column %r (wanted none and 0)" % (s.get("input_edge"), s.get("system_column"))))
    r.case("IP-duosystem-1.no-fold-input", lambda: (not s.get("fold_band") and s.get("pose", "") == "" and s.get("outer_edge", "") == "",
                                                    "the launch's --fold-band %r, --pose %r, --outer-edge %r (wanted 0 and none: the closed Duo has no band)"
                                                    % (s.get("fold_band"), s.get("pose"), s.get("outer_edge"))))
    r.case("IP-duosystem-1.system-edge", lambda: (s.get("system_edge") in ("leading", "trailing"),
                                                  "toolbarVerticalEdge read by the frame: %r (wanted leading or trailing on the closed Duo)" % s.get("system_edge")))
    r.case("IP-duosystem-1.edge-is-system", lambda: (bool(s.get("edge")) and s.get("edge") == s.get("system_edge"),
                                                     "the frame's edge %r, the system's %r" % (s.get("edge"), s.get("system_edge"))))
    r.case("IP-duosystem-1.column-mode", lambda: (s.get("mode") == "column", "mode %r on %s, placement %r (wanted column: the keys in the system's column)%s"
                                                  % (s.get("mode"), s.get("surface"), s.get("column_place"),
                                                     "" if s.get("mode") == "column" else "; a screen with no keys (the welcome?) needs RIG_LEAVE_WELCOME=1")))

    def inset():
        v, (c0, c1, a0, a1) = inset_at_edge(s)
        if v is None:
            return None, "no system edge: the inset has no side to be read at"
        return v >= 1 and s.get("column_w", 0) > 0, "the column's layer %.0f to %.0f, the app's box %.0f to %.0f: the system's inset %.0f at the %s edge (wanted above 0)" % (c0, c1, a0, a1, v, s.get("system_edge"))
    r.case("IP-duosystem-1.system-inset", inset)

    def box():
        sc = s.get("scale") or 1
        v, _ = inset_at_edge(s)
        ok = abs(s["content_w"] / sc - s["space_w"]) <= 1 and v is not None and abs(s["space_w"] + v - s["column_w"] / sc) <= 1
        return ok, "the frame's space %.0f, the app's box %.0f, the inset %s, the layer %.0f (wanted space = box, space + inset = layer)" % (
            s["space_w"], s["content_w"] / sc, "none" if v is None else "%.0f" % v, s["column_w"] / sc)
    r.case("IP-duosystem-1.space-is-the-box", box)
    r.case("IP-duosystem-1.device-scale", lambda: (s.get("scale") == 1 and s.get("scale_ok") is True,
                                                   "scale %r, scale_ok %r (wanted 1: the device's own size)" % (s.get("scale"), s.get("scale_ok"))))


# ---------------------------------------------------------------------------------------------------------------- the source cases
class Tree:
    """The repo's text, file by file, with a broken copy's overrides (path -> text; None removes nothing, a new path adds a file)."""
    def __init__(self, root, over=None):
        self.root, self.over = root, dict(over or {})

    def files(self, prefixes=None):
        out = set(p for p in self.over if p.endswith(".swift"))
        for t in (TREES if self.root else []):   # no root: the model tree alone (the self-test)
            for d, _, fs in os.walk(os.path.join(self.root, t)):
                for f in fs:
                    if f.endswith(".swift"):
                        out.add(os.path.relpath(os.path.join(d, f), self.root))
        out = sorted(out)
        return [p for p in out if not prefixes or any(p.startswith(x) for x in prefixes)]

    def text(self, rel):
        if rel in self.over:
            return self.over[rel]
        with open(os.path.join(self.root, rel), encoding="utf-8") as fh:
            return fh.read()


def code_lines(text):
    """The lines with their comments removed (a `//` comment and a `///` doc line say nothing a build runs)."""
    out = []
    for i, line in enumerate(text.split("\n"), 1):
        out.append((i, re.sub(r"//.*$", "", line)))
    return out


# A stored inset in the shapes a one-line `= ...safeAreaInsets.` misses (the two-halves builder's line, lane/duopanes2 8fd5060ec
# DuoPanesView.swift:135): matched over a whole file (comments removed), each reported at the line of its assignment.
STORED_LINE = r"^(?!.*\blet\s+\w+\s*=\s*[\w$.]*safeAreaInsets)(?=.*(?<![=!<>])=\s*[\w$.]*safeAreaInsets\.)"
STORED_FILE = [
    # an inset read in onGeometryChange's value and kept in its action: `{ $0.safeAreaInsets.bottom } action: { kept = $0 }`
    r"onGeometryChange\(for:[^)]*\)\s*\{[^}]*safeAreaInsets[^}]*\}\s*action:\s*\{[^}]*?\b\w+\s*=\s*\$0",
    # an inset watched by onChange and kept from the closure's new value: `.onChange(of: g.safeAreaInsets.bottom) { _, v in kept = v }`
    r"onChange\(of:[^{]*safeAreaInsets[^{]*\{\s*(?:\w+\s*,\s*)?(\w+)\s+in\b[^}]*?\b\w+\s*=\s*\1\b",
    # an inset sent up a preference key (kept by whoever reads it): `.preference(key: K.self, value: g.safeAreaInsets.bottom)`
    r"preference\(key:[^)]*value:[^)]*safeAreaInsets",
]


def stored_hits(tree, prefixes=None):
    out = set(hits(tree, STORED_LINE, prefixes))
    rxs = [re.compile(x, re.S) for x in STORED_FILE]
    for p in tree.files(prefixes):
        text = "\n".join(l for _, l in code_lines(tree.text(p)))
        for rx in rxs:
            for m in rx.finditer(text):
                out.add("%s:%d" % (p, text.count("\n", 0, m.end()) + 1))
    return sorted(out)


def hits(tree, pattern, prefixes=None):
    rx = re.compile(pattern)
    return ["%s:%d" % (p, i) for p in tree.files(prefixes) for i, line in code_lines(tree.text(p)) if rx.search(line)]


PATTERNS = {   # case -> (pattern, scope, the skill's line)
    "no-main-screen": (r"UIScreen\.(main|mainScreen|screens)\b", None, "uiscreen-task.md detection; SKILL.md:31"),
    "no-shared-state": (r"UIDevice\.current|UITraitCollection\.current|currentTraitCollection", None, "SKILL.md:51; uiscreen-task.md:37"),
    "no-orientation": (r"interfaceOrientation|statusBarOrientation|UIInterfaceOrientationIs|UIDevice\.current\.orientation|didUpdate previousCoordinateSpace",
                       None, "orientation-task.md detection"),
    "no-idiom": (r"userInterfaceIdiom|UI_USER_INTERFACE_IDIOM|\bisiPad\b|\bisPad\b|\bisPhone\b|\bIS_PAD\b", None, "idiom-task.md detection"),
    "room-is-regular": (r"!=\s*\.compact\b", None, "idiom-task.md:181"),
    "no-old-guides": (r"\b(topLayoutGuide|bottomLayoutGuide)\b", None, "safe-area-task.md:18"),
    "no-inset-from-size": (r"size\.(width|height)\s*-\s*[\w$.]*safeAreaInsets", FRAME_PATH, "safe-area-task.md:258"),
    "no-inset-stored": (r"(?<![=!<>])=\s*[\w$.]*safeAreaInsets\.", FRAME_PATH, "safe-area-task.md:165-167"),
    "no-inset-read": (r"safeAreaInsets", FRAME_PATH, "safe-area-task.md:256 (the frame reads proxy.size only)"),
}


# The kinds the lead's rulings keep at their listed sites (docs/lanes/duo-skill-apply.md "Departs from the skill, kept"): four of 22 Nov, and
# "decision" of 29 Nov (SC2g, F6): a proxy's inset read in the frame's path for a yes or no, never stored, never applied as a length. A kind's
# third term, when there is one, is its scope (the frame's path for "decision", where no-inset-read rules every other line).
KINDS = {"minus": ("an inset subtracted from a geometry size", PATTERNS["no-inset-from-size"][0]),
         "stored": ("an inset kept in a stored value", stored_hits),
         "never": ("a scroll view told to ignore its safe area", r"contentInsetAdjustmentBehavior\s*=\s*\.never"),
         "shared": ("a screen or window reached through UIApplication.shared", r"UIApplication\.shared\.(connectedScenes|windows|keyWindow)"),
         "decision": ("a proxy's inset read in the frame's path for a yes or no", PATTERNS["no-inset-read"][0], FRAME_PATH)}
# kind | file | a part of the line that names the site (the line moves, the words stay) | the entry in the apply file
KEPT = [("minus", "Sources/Features/InboxPhone/InboxPhoneOverlays.swift", "$0.size.width - $0.safeAreaInsets.leading - $0.safeAreaInsets.trailing", "F1"),
        ("stored", "Sources/App/PhoneStackCover.swift", "restInset = g.safeAreaInsets.bottom", "F2"),
        ("shared", "Sources/Features/PhoneFrame/PhoneKeyboardWatch.swift", "first?.screen.bounds.height", "F3"),
        ("shared", "Sources/Features/PhoneFrame/PhoneKeyboardWatch.swift", "let scene = UIApplication.shared.connectedScenes", "F3"),
        ("never", "Sources/Features/ThreadPhone/ThreadPhonePaper.swift", "w.scrollView.contentInsetAdjustmentBehavior = .never", "F4"),
        ("shared", "Sources/App/PhoneBackSwipe.swift", "let roots = UIApplication.shared.connectedScenes", "N1"),
        ("shared", "Sources/Design/SendWave/SendWavePhoneStage.swift", "UIApplication.shared.connectedScenes.compactMap", "N2"),
        ("shared", "Sources/Features/SignIn/PhoneSignInSheet.swift", "let scenes = UIApplication.shared.connectedScenes", "N3"),
        ("decision", FRAME_SWIFT, "footUnder = PhoneFootKeyboard.under(laid: outer.safeAreaInsets.bottom)", "F6")]


def listed(tree, kind, hit):
    """A hit (path:line) is a listed site of that kind: its file is the entry's and its line holds the entry's words."""
    path, line = hit.rsplit(":", 1)
    text = code_lines(tree.text(path))[int(line) - 1][1]
    return any(k[0] == kind and k[1] == path and k[2] in text for k in KEPT)


def source_cases(r, tree):
    for cid, (pat, scope, where) in PATTERNS.items():
        found = stored_hits(tree, scope) if cid == "no-inset-stored" else hits(tree, pat, scope)
        if cid == "no-inset-read":   # F6 (the lead's ruling of 29 Nov): the one listed decision read is the kept list's; every other read stays red
            found = [h for h in found if not listed(tree, "decision", h)]
        r.case("IP-duosystem-src." + cid, lambda found=found, scope=scope, where=where: (
            not found, "%s in %s: %s" % (where, "the frame's path" if scope else "every Swift file of Sources and apps/ios", found or "none")))

    def edge_reader():
        t = tree.text(FRAME_SWIFT)
        ok = "@Environment(\\.toolbarVerticalEdge) private var edge" in t and "var body: some View { content(edge) }" in t
        return ok, "PhoneSystemEdgeReader reads toolbarVerticalEdge and hands it down: %s (safe-area-task.md:219)" % ok
    r.case("IP-duosystem-src.edge-from-system", edge_reader)

    def system_first():
        t = tree.text(RULE_SWIFT)
        m = re.search(r"enum PhoneBarEdge \{.*?static func resolve\([^)]*\)[^{]*\{(.*?)\n    \}", t, re.S)
        body = m.group(1).strip() if m else None
        return body == "system ?? input", "PhoneBarEdge.resolve body %r (wanted `system ?? input`: the system's edge wins, none from a size, safe-area-task.md:115)" % body
    r.case("IP-duosystem-src.system-first", system_first)

    def device_column():
        t = tree.text(FRAME_SWIFT)
        ok = "return inputs.outerEdge == nil ? 0 :" in t and "if inputs.barEdge != nil {" in t
        return ok, "PhoneFrame.reserved keeps 0 with no input (the device's own safe area makes the column): %s" % ok
    r.case("IP-duosystem-src.no-column-on-device", device_column)

    def space_proxy():
        t = tree.text(FRAME_SWIFT)
        ok = "let ctx = context(space: geo.size, system: system)" in t
        return ok, "the frame's arrangement reads the inner reader's size (proxy.size, statement 7): %s" % ok
    r.case("IP-duosystem-src.space-from-proxy", space_proxy)

    def test_only():
        t = tree.text(INPUTS_SWIFT)
        ok = 'guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return .none }' in t and "#else\n        return .none" in t
        return ok, "the rig's inputs read only in a test copy (the test socket), none in a Release build: %s" % ok
    r.case("IP-duosystem-src.inputs-test-only", test_only)

    def scene_life():
        t, s = tree.text(APP_SWIFT), tree.text(SCENE_SWIFT)
        app = re.search(r"struct \w+: App \{", t) is not None and "var body: some Scene { WhooshScene() }" in t
        m = re.search(r"struct WhooshScene: Scene \{(.*?)#if os\(macOS\)", s, re.S)   # the phone's part of the scene: before the Mac's own windows
        group = m is not None and "WindowGroup(" in m.group(1)
        old = re.findall(r"applicationDidBecomeActive|applicationWillResignActive|applicationDidEnterBackground|applicationWillEnterForeground", t)
        return app and group and not old, "a SwiftUI App whose scene is WhooshScene: %s; WhooshScene a WindowGroup (scenes by SwiftUI): %s; application life-cycle methods: %s (scene-lifecycle-task.md:7, :38)" % (app, group, old or "none")
    r.case("IP-duosystem-src.scene-life", scene_life)

    def project_keys():
        y, p = tree.text(PROJECT), tree.text(PLIST)
        launch = re.search(r"^\s+UILaunchScreen\b", y, re.M) is not None and "<key>UILaunchScreen</key>" in p
        full = "UIRequiresFullScreen" in y or "UIRequiresFullScreen" in p
        return launch and not full, "UILaunchScreen in project.yml and Info.plist: %s; UIRequiresFullScreen: %s (SKILL.md:66-70)" % (launch, full)
    r.case("IP-duosystem-src.project-keys", project_keys)

    def own():
        bad = hits(tree, r"\b(466|678|951|669|382|84)\b|Color\(\s*red:|#[0-9A-Fa-f]{6}\b|UIColor\(\s*red:", [OWN])
        return not bad, "Duo sizes or hand colours in Sources/Features/DuoSystem: %s" % (bad or "none")
    r.case("IP-duosystem-src.no-duo-size", own)

    # Outside the frame's path: printed on every run, and held to the kept list (docs/lanes/duo-skill-apply.md "Departs from the skill, kept"):
    # a NEW site of one of the four kinds, anywhere, is red; a listed site that is gone is a note (fixed by its owner).
    new_sites, seen = [], set()
    for kind, spec in KINDS.items():
        what, pat, scope = spec[0], spec[1], (spec[2] if len(spec) > 2 else None)
        for h in (pat(tree) if callable(pat) else hits(tree, pat, scope)):
            path, line = h.rsplit(":", 1)
            text = code_lines(tree.text(path))[int(line) - 1][1]
            keep = [k for k in KEPT if k[0] == kind and k[1] == path and k[2] in text]
            if keep:
                seen.add(keep[0]); r.notes.append("note: %s at %s (%s, kept: docs/lanes/duo-skill-apply.md \"Departs from the skill, kept\")" % (what, h, keep[0][3]))
            else:
                new_sites.append("%s at %s" % (what, h))
    for k in KEPT:
        if k not in seen:
            r.notes.append("note: the kept site %s %s (%s) is gone: its entry can leave the list" % (k[1], k[2], k[3]))
    r.case("IP-duosystem-src.kept-list", lambda: (not new_sites, "sites of the four kept kinds outside the list: %s (the list: %d sites)" % (new_sites or "none", len(KEPT))))


# ---------------------------------------------------------------------------------------------------------------- the stand-in
CLEAN_ROW = {"ax": FRAME, "surface": "iphone-inbox", "arrangement": "stack", "mode": "column", "edge": "trailing", "system_edge": "trailing",
             "input_space": "", "input_edge": "", "system_column": 0.0, "fold_band": 0.0, "pose": "", "outer_edge": "", "column_place": "own",
             "input_place": "", "space_w": 382.0, "space_h": 678.0, "origin_x": 0.0, "origin_y": 0.0, "scale": 1.0, "scale_ok": True,
             "content_x": 0.0, "content_w": 382.0, "column_x": 0.0, "column_w": 466.0}   # the real closed Duo's row (duo-frame.log, 22 Nov)
CLEAN_ENV = {"DUO_DISPLAY": "1", "DUO_DISPLAY_OUTER": "1", "DUO_DISPLAY_INNER": "3", "RIG_LEAVE_WELCOME": "1"}
ROW_MUTANTS = {"space-injected": {"input_space": "466x678"}, "edge-injected": {"input_edge": "trailing"}, "column-injected": {"system_column": 84.0},
               "band-injected": {"fold_band": 40.0}, "pose-injected": {"pose": "closed"}, "no-system-edge": {"system_edge": ""},
               "edge-not-system": {"edge": "leading"}, "foot-mode": {"mode": "foot", "column_place": "foot"}, "no-inset": {"content_w": 466.0},
               "inset-twice": {"space_w": 298.0}, "scaled": {"scale": 0.68, "scale_ok": False}}
ENV_MUTANTS = {"space-env": {"RIG_SPACE": "466x678"}, "app-args-band": {"RIG_APP_ARGS": "--fold-band 455"}, "plain-rig": {"DUO_DISPLAY": None},
               "inner-screen": {"DUO_DISPLAY": "3"}}


class StandIn:
    def __init__(self, row):
        self.row = row

    def rows(self, ax):
        if ax != FRAME:
            raise RuntimeError("no rows at " + ax)
        return [dict(self.row)]


def mutant_cases():
    out = {}
    for m in re.finditer(r"# MUT (\S+)\s+\| (\S+)", open(os.path.abspath(__file__), encoding="utf-8").read()):
        out[m.group(1)] = m.group(2)
    return out


# THE MODEL TREE (the self-test's clean case): the smallest files that hold every rule of the source cases, with one site of each
# kept kind on its listed line. The self-test judges the check's rules on it, never on the live Sources, so the self-test stays green
# while the live tree is red on an open site (the lead, 22 Nov: a kept list that hides an open breach is how this check went wrong once).
MODEL = {
    FRAME_SWIFT: """import SwiftUI
struct PhoneFrame: View {
    var body: some View {
        PhoneSystemEdge { system in
            GeometryReader { outer in
                let given = outer.size
                let box = given, footUnder = PhoneFootKeyboard.under(laid: outer.safeAreaInsets.bottom)
                GeometryReader { geo in
                    let ctx = context(space: geo.size, system: system)
                }
            }
        }
    }
    static func reserved(_ inputs: PhoneFrameInputs) -> CGFloat {
        if inputs.barEdge != nil { return inputs.systemColumn > 0 ? inputs.systemColumn : PhoneMetrics.columnWidth }
        return inputs.outerEdge == nil ? 0 : max(inputs.systemColumn, PhoneMetrics.columnWidth)
    }
}
private struct PhoneSystemEdgeReader<Content: View>: View {
    @Environment(\\.toolbarVerticalEdge) private var edge
    let content: (HorizontalEdge?) -> Content

    var body: some View { content(edge) }
}
""",
    RULE_SWIFT: """enum PhoneBarEdge {
    static func resolve(system: HorizontalEdge?, input: HorizontalEdge?) -> HorizontalEdge? {
        system ?? input
    }
}
""",
    INPUTS_SWIFT: """struct PhoneFrameInputs {
    static let launch: PhoneFrameInputs = {
        #if os(macOS) || DEBUG
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return .none }
        return parse(info.arguments)
        #else
        return .none
        #endif
    }()
}
""",
    APP_SWIFT: """final class WhooshPhoneAppDelegate: NSObject, UIApplicationDelegate {
}
@main
struct WhooshPhoneApp: App {
    var body: some Scene { WhooshScene() }
}
""",
    SCENE_SWIFT: """public struct WhooshScene: Scene {
    public var body: some Scene {
        WindowGroup("Whoosh", id: SurfaceSlot.macMain.id) { RootView() }
        #if os(macOS)
        #endif
    }
}
""",
    PROJECT: "targets:\n  Whoosh:\n    info:\n      properties:\n        UILaunchScreen: {}\n",
    PLIST: "<dict>\n\t<key>UILaunchScreen</key>\n\t<dict/>\n</dict>\n",
    "Sources/Features/PhoneFrame/PhoneKeyboardWatch.swift": """enum PhoneKeyboardWatch {
    static let pass = false
    static func take() {
        let device = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first?.screen.bounds.height ?? 0
    }
    static var window: CGRect? {
        let scene = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first
        return scene?.windows.first?.bounds
    }
}
""",
    "Sources/Features/InboxPhone/InboxPhoneOverlays.swift": "let w = { $0.size.width - $0.safeAreaInsets.leading - $0.safeAreaInsets.trailing }\n",
    "Sources/App/PhoneStackCover.swift": "func f() { restInset = g.safeAreaInsets.bottom }\n",
    "Sources/Features/ThreadPhone/ThreadPhonePaper.swift": "func f() { w.scrollView.contentInsetAdjustmentBehavior = .never }\n",
    "Sources/App/PhoneBackSwipe.swift": "let roots = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }\n",
    "Sources/Design/SendWave/SendWavePhoneStage.swift": "let w = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }\n",
    "Sources/Features/SignIn/PhoneSignInSheet.swift": "let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }\n",
}


def broken_tree(name):
    f, old, new = SRC_MUTANTS[name]
    if f == "@launch":
        return Tree(None, dict(MODEL, **{PROJECT: MODEL[PROJECT].replace("UILaunchScreen", "UILaunchStoryboardGone"),
                                         PLIST: MODEL[PLIST].replace("<key>UILaunchScreen</key>", "<key>UILaunchGone</key>")})), None
    if old is None:
        return Tree(None, dict(MODEL, **{f: "import SwiftUI\n" + new})), None
    t = MODEL.get(f, "")
    if old not in t:
        return None, "ANCHOR MISSING in the model's %s" % f
    return Tree(None, dict(MODEL, **{f: t.replace(old, new, 1)})), None


def selftest():
    rows, bad = [], []
    r = Run(); live_cases(r, StandIn(CLEAN_ROW), CLEAN_ENV, FakeClock()); source_cases(r, Tree(None, MODEL))
    for cid, v, d in r.cases:
        rows.append("clean  %-40s %s" % (cid, v))
        if v != "PASS":
            bad.append(cid); rows.append("       " + d)
    named = mutant_cases()
    table = ["MUTANTS (a check is green only after it has been seen red on its mutant)", "| mutant | case it turns red | seen |", "|---|---|---|"]
    for name, cid in named.items():
        rm = Run()
        if name in ROW_MUTANTS:
            row = dict(CLEAN_ROW); row.update(ROW_MUTANTS[name]); live_cases(rm, StandIn(row), CLEAN_ENV, FakeClock())
        elif name in ENV_MUTANTS:
            env = dict(CLEAN_ENV)
            for k, v in ENV_MUTANTS[name].items():
                env.pop(k, None) if v is None else env.__setitem__(k, v)
            live_cases(rm, StandIn(CLEAN_ROW), env, FakeClock())
        elif name in SRC_MUTANTS:
            tree, err = broken_tree(name)
            if err:
                table.append("| %s | %s | %s |" % (name, cid, err)); bad.append(name); continue
            source_cases(rm, tree)
        else:
            table.append("| %s | %s | NO BROKEN COPY MADE |" % (name, cid)); bad.append(name); continue
        red = [c for c, v, _ in rm.cases if c == cid and v == "FAIL"]
        table.append("| %s | %s | %s |" % (name, cid, "RED on this case" if red else "NOT RED"))
        if not red:
            bad.append(name)
    unnamed = [n for n in list(ROW_MUTANTS) + list(ENV_MUTANTS) + list(SRC_MUTANTS) if n not in named]
    for n in unnamed:
        table.append("| %s | (no MUT line) | NOT IN THE TABLE |" % n); bad.append(n)
    print("\n".join(rows + table + r.notes))
    total = len(r.cases) + len(named)
    print("%d checks, %d failed, 0 not judged" % (total, len(bad)))
    return 0 if not bad else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    if "--source" in sys.argv:   # --source <root>: the source cases alone on that tree (read only; no app)
        r = Run(); source_cases(r, Tree(sys.argv[sys.argv.index("--source") + 1]))
        for cid, v, d in r.cases:
            print("%-10s %-40s %s" % (v, cid, d))
        for n in r.notes:
            print(n)
        failed = sum(1 for _, v, _ in r.cases if v == "FAIL")
        print("%d checks, %d failed, 0 not judged" % (len(r.cases), failed))
        return 0 if not failed else 1
    from lib.ctl import Ctl
    r = Run()
    try:
        ctl = Ctl(); ctl.connect()
    except Exception as e:      # noqa: BLE001  no app to read: every live case says so, never green
        ctl = None
        r.case("IP-duosystem-1.socket", lambda: (None, "%s: %s; %s" % (type(e).__name__, e, REMEDY)))
    if ctl is not None:
        live_cases(r, ctl, dict(os.environ), Clock())
    source_cases(r, Tree(ROOT))
    for cid, v, d in r.cases:
        print("%-10s %-40s %s" % (v, cid, d))
    for n in r.notes:
        print(n)
    failed = sum(1 for _, v, _ in r.cases if v == "FAIL"); nj = sum(1 for _, v, _ in r.cases if v == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(r.cases), failed, nj))
    return 0 if not failed and not nj else 1


if __name__ == "__main__":
    sys.exit(main())
