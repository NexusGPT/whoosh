"""The runner's own cases for round 7 (lib/firststart.py): R8 green on the fixed flow's lines and red on today's, and the driven first-launch case on
two stand-in phones: green on a phone whose welcome holds the screen, red on one where the Mac's flow took the word. Round 10: R9 green on the phone side
that registers the AI setup's clicks, red on round 7's `[:]`."""
import shutil
import tempfile

import firststart
import judge
import onestack
from selfmodel import write

FIXED_MODEL = ("    nonisolated static let runsHere: Bool = {\n        #if os(macOS)\n        return true\n        #else\n        return false\n        #endif\n    }()\n"
               "    func open() {\n        guard Self.runsHere else { active = false; return }\n")
FIXED_FEATURE = ("    public static func view(for slot: SurfaceSlot) -> AnyView? {\n        slot == .macOverlay && FirstStartModel.runsHere ? A() : nil\n    }\n"
                 "    public static func keyBindings() -> [String: (AppModel) -> Bool] {\n        guard FirstStartModel.runsHere else { return [:] }\n"
                 "    public static func typeText(_ t: String, _ a: AppModel) -> Bool { FirstStartModel.runsHere && m.tryType(t) }\n"
                 "    public static func clickTargets() -> [String: (AppModel) -> Bool] { FirstStartModel.runsHere ? c() : AISetupRows.clickTargets() }\n"
                 "    public static func paletteCommands() -> [(title: String, key: String)] { FirstStartModel.runsHere ? p() : [] }\n")
TODAY_MODEL = "    func open() {\n        active = true; step = 1\n        AppModel.shared.surface = \"mac-main\"\n"
TODAY_FEATURE = "    public static func view(for slot: SurfaceSlot) -> AnyView? {\n        slot == .macOverlay ? A() : nil\n    }\n"


# round 7's phone side: the flow's clicks closed, and with them the AI setup's (the bug of round 10)
ROUND7_FEATURE = FIXED_FEATURE.replace("AISetupRows.clickTargets()", "[:]")


def _source(model, feature, row=0, extra=None):
    t = tempfile.mkdtemp(prefix="iphone-run-first-")
    try:
        write(t, firststart.MODEL, model)
        write(t, firststart.FEATURE, feature)
        for rel, text in (extra or {}).items():
            write(t, rel, text)
        return firststart.source_cases(t)[row]
    finally:
        shutil.rmtree(t)


def _r8(model, feature):
    return _source(model, feature)


class Phone:
    """A phone at first launch: `fixed` = the welcome holds the screen; else the Mac's flow took the word (and, an older build, serves no flow row)."""
    def __init__(self, fixed):
        self.fixed = fixed

    def rows(self, ax):
        if ax == "mac-first-start.state":
            return [{"active": False}] if self.fixed else []
        if ax == "iphone-welcome.step":
            return [{"step": "first" if self.fixed else "scanning", "scans": 0}]
        return []

    def uistate(self):
        return {"surface": "iphone-welcome-accounts" if self.fixed else "mac-main"}


def cases():
    def s17_r8():
        good, bad = _r8(FIXED_MODEL, FIXED_FEATURE), _r8(TODAY_MODEL, TODAY_FEATURE)
        ok = good[1] == "PASS" and bad[1] == "FAIL"
        return ("PASS" if ok else "FAIL"), "R8 green on the fixed lines, red on today's: %s / %s" % (good[1], bad[2][:120])

    def s18_first_launch():
        keep = onestack.WAIT_S
        onestack.WAIT_S = 0.3
        try:
            good, bad = firststart.driven_cases(Phone(True))[0], firststart.driven_cases(Phone(False))[0]
        finally:
            onestack.WAIT_S = keep
        ok = good[1] == "PASS" and bad[1] == "FAIL"
        return ("PASS" if ok else "FAIL"), "first launch: green with the welcome on screen, red with the Mac's flow on it: %s / %s" % (good[1], bad[2][:120])

    def s22_ai_clicks():
        fixed, round7 = _source(FIXED_MODEL, FIXED_FEATURE, 1), _source(FIXED_MODEL, ROUND7_FEATURE, 1)
        moved = _source(FIXED_MODEL, ROUND7_FEATURE, 1, {"Sources/App/PhoneRegistry.swift": "    t.merge(AISetupRows.clickTargets()) { a, _ in a }\n"})
        ok = fixed[1] == "PASS" and round7[1] == "FAIL" and moved[1] == "PASS"
        return ("PASS" if ok else "FAIL"), "R9 green on the phone side naming the AI clicks, red on round 7's [:], green when a phone file registers them: %s / %s / %s" % (
            fixed[1], round7[2][:100], moved[1])

    def s23_runner_line_ends():
        """Round 10, fault B: a check-list line that runs the runner is judged by the runner's own cases and ends; its plain --selftest would be this run again."""
        t = tempfile.mkdtemp(prefix="iphone-run-self-")
        try:
            write(t, "checks/iphone/run.py", RUNNER_STAND_IN)   # the path the lead's line names, never judge.RUNNER (the mutant changes that one)
            got = judge.seen_red(t, "checks/iphone/run.py", 3)
        finally:
            shutil.rmtree(t)
        return ("PASS" if got[0] == "PASS" else "FAIL"), "a line running the runner ends within 3 s with its own cases: %s %s" % got

    return [("S17", s17_r8), ("S18", s18_first_launch), ("S22", s22_ai_clicks), ("S23", s23_runner_line_ends)]


# the runner as a check-list line sees it: its own cases answer at once; its --selftest is the whole run again (here: a wait longer than the limit)
RUNNER_STAND_IN = ("import sys, time\nif '--selftest-runner' in sys.argv:\n    print('PASS       mutant.x :: turns S1 red: True')\n"
                   "    print('1 checks, 0 failed, 0 not judged')\n    sys.exit(0)\nif '--selftest' in sys.argv:\n    time.sleep(30)\n")


MUTANTS = {"limit-not-read": ("S17", (firststart, "source_cases", lambda root: [("R8", "PASS", "not read")])),
           "wait-reports-wanted": ("S18", (onestack, "wait_for", lambda ctl, probe, want: want)),
           "ai-clicks-not-read": ("S22", (firststart, "ai_clicks_case", lambda root, feature: ("R9", "PASS", "not read"))),
           "runner-judged-by-its-selftest": ("S23", (judge, "RUNNER", "checks/not-the-runner.py"))}
