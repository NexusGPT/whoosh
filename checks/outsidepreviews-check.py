#!/usr/bin/env python3
"""Outside previews (iPhone, drawings 70 and 73): two test-only pages that draw the Home Screen widgets and the app's page in the iPhone's Settings.

Source cases read the files of the part and the widget extension (no app); driven cases open each page by its door over the control socket and read what it draws
against the sample and the Settings bundle's own files. The share extension (drawing 71) has no view: it draws nothing and hands the file to the app's New message.
Run (the lead): WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/outsidepreviews-check.py
Self-test (no app): python3 checks/outsidepreviews-check.py --selftest
"""
import os, plistlib, re, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.harness import run_journey, Journey, declared_mutants              # noqa: E402
from lib.ctl import Unreadable                                              # noqa: E402
from lib.phonestart import leave_welcome                                    # noqa: E402

ID = "outsidepreviews"
TITLE = "Outside previews (iPhone, drawings 70 and 73)"
TARGET = "LOCAL"
VISIBLE_OUTCOME = "the widgets page draws the Needs Reply count and the Search widget's newest mail; the Settings page draws the rows the Settings bundle declares"
STEP = "outsidepreviews"
W, S = "iphone-outside-widgets", "iphone-outside-settings"
PART = "Sources/Features/OutsidePreviews/"
STYLE = "apps/ios/Widgets/Home/HomeWidgetStyle.swift"
BUNDLE = "apps/ios/SettingsBundle/Settings.bundle/"
FEED = "Sources/App/PhoneWidgetFeed.swift"
TIME = "Sources/Features/PhoneFrame/PhoneTime.swift"
# the phone list's rule (PhoneTime.words): today the 24 hour clock, yesterday "Yesterday", this week the weekday, older "4 Nov"; never "11:59 AM"
TIME_RULE = r"^(\d{2}:\d{2}|Yesterday|Mon|Tue|Wed|Thu|Fri|Sat|Sun|\d{1,2} [A-Z][a-z]{2,3})$"
FIELD_WORD = "Search or type a command"
SRC = {"root": ROOT}
def source(rel):
    path = os.path.join(SRC["root"], rel)
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise Unreadable("file not readable: %s (%s)" % (path, e.strerror))


def swift_text():
    base = os.path.join(SRC["root"], PART)
    try:
        names = sorted(n for n in os.listdir(base) if n.endswith(".swift"))
    except OSError as e:
        raise Unreadable("folder not readable: %s (%s)" % (base, e.strerror))
    return [(n, source(PART + n)) for n in names]


def count(pattern):
    rx = re.compile(pattern)
    return sum(1 for _, t in swift_text() for l in t.splitlines() if rx.search(l) and not l.lstrip().startswith("//"))


def bundle_rows():
    """(titles, footer, version) from the Settings bundle's own files: the English words of its strings table and its plist."""
    specs = plistlib.loads(open(os.path.join(SRC["root"], BUNDLE, "Root.plist"), "rb").read())["PreferenceSpecifiers"]
    strings = dict(re.findall(r'^"(.*?)" = "(.*?)";', source(BUNDLE + "en.lproj/Root.strings"), re.M))
    said = lambda k: strings.get(k, k)
    titles = "|".join(said(s["Title"]) for s in specs)
    foot = next(said(s["FooterText"]) for s in specs if "FooterText" in s)
    ver = next(s["DefaultValue"] for s in specs if s.get("Type") == "PSTitleValueSpecifier")
    return titles, foot, ver


def bundle_switches():
    specs = plistlib.loads(open(os.path.join(SRC["root"], BUNDLE, "Root.plist"), "rb").read())["PreferenceSpecifiers"]
    return sum(1 for x in specs if x.get("Type") == "PSToggleSwitchSpecifier")


def row(s, ax):
    return s.ctl.rows(ax)[0]


def drive(j):
    s = j.step(STEP, "Outside previews")
    s._act(lambda: leave_welcome(s.j.ctl))
    s.expect("widgets-draw-the-extensions-views", lambda: ("HomeCountSmallView(" in source(PART + "OutsidePreviewsWidgets.swift"), "HomeSearchMediumView(" in source(PART + "OutsidePreviewsWidgets.swift"),
                                                          "import WidgetKit" in source(PART + "HomeWidgetViews.swift")), (True, True, False))
    s.expect("no-colour-typed-by-hand", lambda: count(r'"#[0-9A-Fa-f]{6}|0x[0-9A-Fa-f]{6}|Color\(\s*(red|\.sRGB)'), 0)
    s.expect("one-navigation-stack", lambda: count(r"NavigationStack\("), 0)
    s.expect("words-from-the-catalogue", lambda: (count(r'Text\("[A-Za-z]'), count(r'Words\.text\("Needs Reply"\)') + count(r'Words\.text\("Search or type a command"\)')), (0, 2))
    # grant 41 (lead, 21 Nov): the widgets and their preview print a mail's time by the phone list's ONE rule (PhoneTime.words, a file the
    # extension compiles too), the feed hands the widget the mail's own moment, the names line by the widget's rule, the system's switch whole
    s.expect("time-by-the-list-rule", lambda: (count(r"time: \.shortened") + source(FEED).count("time: .shortened"), "PhoneTime.words(r.receivedAtMs)" in source(PART + "OutsidePreviewsSample.swift"),
                                               "time: PhoneTime.words(r.receivedAtMs), receivedAtMs: r.receivedAtMs" in source(FEED), "enum PhoneTime" in source(TIME)), (0, True, True, True))
    s.expect("names-by-the-widget-rule", lambda: "HomeWidgetNames.line(recent.map(\\.sender))" in source(PART + "OutsidePreviewsSample.swift"), True)
    s.expect("settings-switch-whole", lambda: ("Toggle(isOn: .constant(r.value == \"on\"))" in source(PART + "OutsidePreviewsSettings.swift"),
                                               "Capsule().fill" in source(PART + "OutsidePreviewsSettings.swift")), (True, False))
    s.expect("settings-reads-the-bundle", lambda: 'subdirectory: "Settings.bundle"' in source(PART + "OutsidePreviewsSettings.swift"), True)
    s.expect("group-title-is-uppercase", lambda: (".textCase(.uppercase)" in source(PART + "OutsidePreviewsSettings.swift"), "tracking(M.groupTracking)" in source(PART + "OutsidePreviewsSettings.swift")), (True, True))
    s.expect("icon-is-the-apps-own", lambda: "SettingsPhoneAppIcon.bundleIcon" in source(PART + "OutsidePreviewsWidgets.swift"), True)
    s.click(W + ".preview.open")
    s.expect("widgets-open", lambda: s.ctl.uistate().get("surface"), W)
    s.expect("widgets-draw-the-sample", lambda: (row(s, W + ".preview")["waiting"] > 0, row(s, W + ".preview")["recent"], bool(row(s, W + ".preview")["names"])), (True, 3, True))
    s.expect("widgets-times-and-words", lambda: (all(re.match(TIME_RULE, t) for t in row(s, W + ".preview")["times"]) and len(row(s, W + ".preview")["times"]) > 0,
                                                  row(s, W + ".preview")["field"], "  " in row(s, W + ".preview")["names"]), (True, FIELD_WORD, False))
    s.click(W + ".back")
    s.expect("widgets-back", lambda: s.ctl.uistate().get("surface"), "iphone-inbox")
    s.click(S + ".preview.open")
    s.expect("settings-open", lambda: s.ctl.uistate().get("surface"), S)
    titles, foot, ver = bundle_rows()
    s.expect("settings-draw-the-bundle", lambda: (row(s, S + ".preview")["titles"], row(s, S + ".preview")["footer"], row(s, S + ".preview")["version"]), (titles, foot, ver))
    s.expect("settings-switches", lambda: row(s, S + ".preview")["switches"], bundle_switches())
    s.click(S + ".back")
    s.expect("settings-back", lambda: s.ctl.uistate().get("surface"), "iphone-inbox")


# MUTANTS: per check, the mutation that must turn it red.
# outsidepreviews/widgets-draw-the-extensions-views | the widgets page redraws a widget by hand and not with the shared view code
# outsidepreviews/no-colour-typed-by-hand | a view types a hex colour
# outsidepreviews/one-navigation-stack | a page opens a NavigationStack of its own
# outsidepreviews/words-from-the-catalogue | a page types a word in Text("...") and not through Words.text
# outsidepreviews/settings-reads-the-bundle | the Settings page draws typed rows and not the bundle
# outsidepreviews/group-title-is-uppercase | the Settings page sets its group title in the catalogue's case (drawing 73 sets it uppercase, `.sh`)
# outsidepreviews/icon-is-the-apps-own | the widget mark is drawn by hand
# outsidepreviews/widgets-open | the widgets door opens nothing
# outsidepreviews/widgets-draw-the-sample | the widgets page draws no count or no mail
# outsidepreviews/widgets-back | Back on the widgets page stays
# outsidepreviews/time-by-the-list-rule | the preview prints a mail's time as "11:59 AM" (.shortened), not by the list's rule
# outsidepreviews/names-by-the-widget-rule | the preview joins every sender's whole name, not the widget's first-names rule
# outsidepreviews/settings-switch-whole | the Settings page draws its switch as a grey pill without a knob
# outsidepreviews/widgets-times-and-words | the widgets page serves a time like "11:59 AM" or the field word "Search"
# outsidepreviews/settings-switches | the Settings page draws no switch for the bundle's toggle
# outsidepreviews/settings-open | the settings door opens nothing
# outsidepreviews/settings-draw-the-bundle | the Settings page draws other rows, footer or version than the bundle holds
# outsidepreviews/settings-back | Back on the Settings page stays


class Model:
    instant = True

    def __init__(self, mut=()):
        self.mut, self.surface = set(mut), "iphone-inbox"

    def has(self, n): return "outsidepreviews/" + n in self.mut
    def send(self, *a): return {"ok": True}
    def key(self, c): raise Unreadable("key: not modelled")
    def type(self, t): return {"ok": True}
    def measure(self, ax): raise Unreadable("measure: not modelled")
    def uistate(self): return {"surface": self.surface}
    def close(self): pass

    def click(self, ax):
        for name, surf, door in (("widgets", W, W + ".preview.open"), ("settings", S, S + ".preview.open")):
            if ax == door and not self.has(name + "-open"):
                self.surface = surf
            elif ax == surf + ".back" and not self.has(name + "-back"):
                self.surface = "iphone-inbox"
        return {"ok": True}

    def rows(self, ax):
        if ax == W + ".preview" and self.surface == W:
            bad = self.has("widgets-draw-the-sample")
            tw = self.has("widgets-times-and-words")
            return [{"waiting": 0 if bad else 3, "recent": 3, "names": "Linea · Ton", "times": ["11:59 AM" if tw else "09:12", "Yesterday", "Thu"],
                     "field": "Search" if tw else FIELD_WORD}]
        if ax == S + ".preview" and self.surface == S:
            t, f, v = bundle_rows()
            return [{"titles": t + ("x" if self.has("settings-draw-the-bundle") else ""), "footer": f, "version": v,
                     "switches": 0 if self.has("settings-switches") else bundle_switches()}]
        raise Unreadable("rows %s: not modelled" % ax)


MUT_FILES = {
    "widgets-draw-the-extensions-views": ("OutsidePreviewsWidgets.swift", r"HomeSearchMediumView\(", "Text(verbatim: \"\")"),
    "no-colour-typed-by-hand": ("OutsidePreviewsWidgets.swift", r"\.foregroundStyle\(WhooshPalette\.accent\)\n", '.foregroundStyle(Color(hex: "#007AFF"))\n'),
    "one-navigation-stack": ("OutsidePreviewsSettings.swift", r"VStack\(alignment: \.leading, spacing: M\.gap\) \{", "NavigationStack() { VStack(alignment: .leading, spacing: M.gap) {"),
    "words-from-the-catalogue": ("OutsidePreviewsSample.swift", r'Words\.text\("Search or type a command"\)', '"Search"'),
    "time-by-the-list-rule": ("OutsidePreviewsSample.swift", r"time: PhoneTime\.words\(r\.receivedAtMs\)", "time: Date(timeIntervalSince1970: Double(r.receivedAtMs) / 1000).formatted(date: .omitted, time: .shortened)"),
    "names-by-the-widget-rule": ("OutsidePreviewsSample.swift", r"HomeWidgetNames\.line\(recent\.map\(\\\.sender\)\)", 'recent.map(\\.sender).joined(separator: " · ")'),
    "settings-switch-whole": ("OutsidePreviewsSettings.swift", r'Toggle\(isOn: \.constant\(r\.value == "on"\)\) \{ EmptyView\(\) \}\.labelsHidden\(\)\.allowsHitTesting\(false\)',
                              "Capsule().fill(WhooshPalette.fill).frame(width: 51, height: 31)"),
    "settings-reads-the-bundle": ("OutsidePreviewsSettings.swift", r'subdirectory: "Settings\.bundle"', 'subdirectory: "Other"'),
    "group-title-is-uppercase": ("OutsidePreviewsSettings.swift", r"\.textCase\(\.uppercase\)", ""),
    "icon-is-the-apps-own": ("OutsidePreviewsWidgets.swift", r"SettingsPhoneAppIcon\.bundleIcon", "Optional<UIImage>.none"),
}


def run(mut=(), root=None):
    SRC["root"] = root or ROOT
    try:
        j = Journey(ID, Model(mut)); drive(j)
    finally:
        SRC["root"] = ROOT
    cs = j.checks()
    return {c.label for c in cs if c.state == "fail"}, {c.label for c in cs if c.state == "unjudged"}, {c.label for c in cs}


def broken(name):
    fname, pat, rep = MUT_FILES[name]
    tmp = tempfile.mkdtemp(prefix="outside-mutant-")
    for rel in (PART, "apps/ios/Widgets/Home/", BUNDLE, "Sources/App/", "Sources/Features/PhoneFrame/"):
        shutil.copytree(os.path.join(ROOT, rel), os.path.join(tmp, rel))
    p = os.path.join(tmp, PART + fname)
    t = open(p, encoding="utf-8").read()
    t2, n = re.subn(pat, lambda _m: rep, t, count=1)
    if n != 1:
        raise SystemExit("selftest bug: mutant %s did not apply" % name)
    open(p, "w", encoding="utf-8").write(t2)
    return tmp


def selftest(path):
    labels = declared_mutants(path)
    bf, bu, brun = run()
    missed = []
    print("| check | how | seen red |\n|---|---|---|")
    for lab in labels:
        name = lab.split("/", 1)[1]
        if name in MUT_FILES:
            tmp = broken(name)
            try:
                f, _, _ = run((), tmp)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            how = "a broken copy of the files"
        else:
            f, _, _ = run((lab,)); how = "the model carries it"
        print("| %s | %s | %s |" % (lab, how, "RED" if lab in f else "NOT RED"))
        if lab not in f: missed.append(lab)
    stray = sorted(brun - set(labels))
    print("%d mutants, %d not seen red; %d clean failures, %d clean not judged, %d labels without a mutant" % (len(labels), len(missed), len(bf), len(bu), len(stray)))
    return 0 if not (missed or bf or bu or stray) else 1


def main():
    path = os.path.abspath(__file__)
    if "--selftest" in sys.argv:
        return selftest(path)
    r = run_journey(sys.modules[__name__], path, force_dry="--dry" in sys.argv)
    for line in r["fail_list"]: sys.stderr.write("FAIL %s\n" % line)
    sys.stderr.write("%s: %s\n" % (r["verdict"], r["evidence"]))
    print("%d checks, %d failed, %d not judged" % (r["checks"], r["failed"], r["unjudged"]))
    return 0 if r["failed"] == 0 and r["unjudged"] == 0 and r["checks"] > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
