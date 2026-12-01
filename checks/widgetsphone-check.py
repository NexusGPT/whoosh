#!/usr/bin/env python3
"""
widgetsphone: the two Home widgets of the iPhone (screen 70 of the accepted design; test row IP-widgets-1 of docs/TEST-PLAN.md).

    python3 checks/widgetsphone-check.py             sources of apps/ios/Widgets/Home, then the running phone app over the control socket
                                                     ($WHOOSH_SOCKET_DIR, $RIG_UDID: run it inside scripts/iphone-rig.sh with the welcome left)
    python3 checks/widgetsphone-check.py --selftest  every case against a stand-in (no app), clean, then once per MUTANT: each must turn its case red

Prints `N checks, F failed, U not judged` last; exit 1 when F or U is above 0. It starts no build, no window and no server. Expected values come
from docs/design/fixtures/mac-main-sample.json (the Needs Reply tab's `waiting`), the catalogue and the app's icon file, never from a built screen.

What the cases read
  IP-widgets-source-*  the files of apps/ios/Widgets/Home (the count tab, the link, the two widgets, no hand-typed colour, the real logo, the words, the timeline,
                       the time rule of the phone's list, the first-names line that is never cut, the field's word)
  IP-widgets-count     the app's own `waiting` of the Needs Reply tab (uistate) equals the sample's: the number the feed publishes and the widget draws
  IP-widgets-published the count the app wrote into the widgets file of the shared (test) folder equals it
  IP-widgets-link      `xcrun simctl openurl $RIG_UDID whoosh://search` from the inbox lands on surface iphone-search with its field row up

MUTANTS (broken copy -> the case that turns red; made by --selftest, no file of the repo changes)
  link-opens-inbox        the stand-in app opens the inbox on whoosh://search                  IP-widgets-link
  link-late               the stand-in opens the search 3 s after the link (past the ceiling)  IP-widgets-link
  count-another           the stand-in app counts 5 waiting, not the sample's                  IP-widgets-count
  published-stale         the stand-in feed wrote another count                                IP-widgets-published
  search-link-source      Home/HomeWidgetShared.swift: searchLink is whoosh://inbox            IP-widgets-source-link
  count-tab-primary       Home/HomeWidgetShared.swift: needsReplyTab is primary                IP-widgets-source-count
  one-widget              Home/HomeWidgets.swift: the bundle drops the search widget           IP-widgets-source-bundle
  hand-colour             Home/HomeCountWidget.swift: a Color(red:...) typed by hand           IP-widgets-source-colour
  logo-altered            the imageset's png is not the app icon                               IP-widgets-source-logo
  word-off-catalogue      Home/HomeSearchWidget.swift: configurationDisplayName("Search or ask")  IP-widgets-source-words
  time-12-hour            PhoneFrame/PhoneTime.swift: the clock loses its 24-hour form          IP-widgets-source-time
  time-system-locale      PhoneFrame/PhoneTime.swift: the language's default is the system's      IP-widgets-source-time
  time-raw-string         Home/HomeSearchWidget.swift: rows print the feed's `time` word          IP-widgets-source-time
  names-full              Home/HomeCountWidget.swift: the line joins the full sender names        IP-widgets-source-names
  names-no-budget         Home/HomeWidgetNames.swift: budget 60 (a name would be cut)             IP-widgets-source-names
  names-first-dropped     Home/HomeWidgetNames.swift: the line keeps the whole sender             IP-widgets-source-names
  hand-copy-back          Home/ holds HomeWidgetClock.swift again                                 IP-widgets-source-nocopy
  project-lines-missing   project.yml drops the shared names file from the widget's sources     IP-widgets-source-project
  field-search            Home/HomeSearchWidget.swift: the field says "Search"                    IP-widgets-source-field
  timeline-never          Home/HomeProvider.swift: policy .never                               IP-widgets-source-timeline
  group-differs           the app's feed writes another folder word                            IP-widgets-source-group
  file-too-long           Home/HomeCountWidget.swift holds 201 more lines                      IP-widgets-source-size
"""
import glob
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = "apps/ios/Widgets/Home"
SHARED_VIEWS = "Sources/Features/OutsidePreviews/HomeWidgetViews.swift"
SHARED_TIME = "Sources/Features/PhoneFrame/PhoneTime.swift"                    # the phone's time rule, Foundation only (grant 42)
SHARED_NAMES = "Sources/Features/OutsidePreviews/HomeWidgetNames.swift"        # the small widget's names rule, Foundation only (grant 42)
HAND_COPIES = ("HomeWidgetClock.swift", "HomeWidgetNames.swift")               # the two files the widget once held by hand
PROJECT = "apps/ios/project.yml"
PNG = HOME + "/Assets.xcassets/WhooshMark.imageset/WhooshMark.png"
ICON = "apps/ios/App/Assets.xcassets/AppIcon.appiconset/icon_1024.png"
SHARED = "Sources/App/PhoneSharedFolder.swift"
FEED = "Sources/App/PhoneWidgetFeed.swift"
SAMPLE = "docs/design/fixtures/mac-main-sample.json"
CATALOGUE = "Sources/Resources/Localizable.xcstrings"
WELCOME = "iphone-welcome"
REMEDY = ("the app is on its first-launch welcome (surface %s): run the check with the welcome left: "
          "RIG_LEAVE_WELCOME=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/widgetsphone-check.py")
# FALLBACK, not a ledger value: the ceiling a step waits for the word it wants (checks/iphone/lib/onestack.py WAIT_S; docs/CONSTANTS.md IPHONE_WALK_WAIT_S to add)
WAIT_S = 5.0
STEP_S = 0.1
CMD_S = 20
NAMES_FIT = 22        # characters of the small widget's 13 point line before the system cuts a name (screen 70's line has 19)
LINE_MAX = 200        # components: docs/CONSTRAINTS (code organisation, guard.sh structural)


class Unreadable(Exception):
    """A read or an action failed: the case that needed it is not judged."""


def read(rel, root=ROOT, mode="r"):
    with open(os.path.join(root, rel), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as h:
        return h.read()


def expected_waiting(root=ROOT):
    tabs = json.loads(read(SAMPLE, root))["tabs"]
    return next(t["waiting"] for t in tabs if t["id"] == "needs-reply")


def load_tree(root=ROOT):
    """Everything the source cases read, as plain values (a mutant changes one value)."""
    swift = {os.path.basename(p): read(os.path.relpath(p, root), root) for p in sorted(glob.glob(os.path.join(root, HOME, "*.swift")))}
    # the widgets' plain views are one file both the extension and the app's package compile (outsidepreviews part): read it as part of the widgets' code
    home_files = sorted(swift)
    for rel in (SHARED_VIEWS, SHARED_TIME, SHARED_NAMES):
        if os.path.exists(os.path.join(root, rel)):
            swift[os.path.basename(rel)] = read(rel, root)
    feed = read(FEED, root) if os.path.exists(os.path.join(root, FEED)) else ""
    keys = set(json.loads(read(CATALOGUE, root))["strings"])
    sha = lambda rel: hashlib.sha256(read(rel, root, "rb")).hexdigest()
    senders = [m["sender"] for m in json.loads(read(SAMPLE, root))["messages"][:3]]
    return {"swift": swift, "home_files": home_files, "project": read(PROJECT, root), "senders": senders, "outside": feed, "keys": keys, "png": sha(PNG), "icon": sha(ICON)}


def code(text):
    return "\n".join(l.split("//", 1)[0] for l in text.splitlines())


# ---------------------------------------------------------------- source cases

FIELD_WORD = "Search or type a command"   # ListHeader.swift:41, InboxPhoneKeys.swift:28, SearchPhoneRows.swift:64 (the Mac and the phone), a catalogue key


def clock_ok(sw):
    clock, search, data = code(sw.get("PhoneTime.swift", "")), code(sw.get("HomeSearchWidget.swift", "")), code(sw.get("HomeWidgetData.swift", ""))
    every = code("\n".join(sw.values()))
    # the locale: since fd3b8fceb (23 Nov) PhoneTime reads the app's language (`Locale(identifier: language())`), whose default is "en_GB" (the
    # widget compiles PhoneTime alone and keeps that default); both parts are pinned (the lead's ruling of 29 Nov 13:50)
    locale = "Locale(identifier: language())" in clock and 'static var language: () -> String = { "en_GB" }' in clock
    return (".hour(.twoDigits(amPM: .omitted))" in clock and locale and "isDateInYesterday" in clock
            and "$0.shownTime(" in search and "PhoneTime.words(" in data and ".shortened" not in every and "time: $0.time" not in search)


def project_ok(yml):
    block = re.search(r"^  WhooshHomeWidgets:\n(.*?)(?=^  \S|\Z)", yml, re.S | re.M)
    src = re.search(r"^    sources:\n(.*?)(?=^    \S)", block.group(1), re.S | re.M) if block else None
    paths = re.findall(r"- path: (\S+)", src.group(1)) if src else []
    return all("../../" + p in paths for p in (SHARED_TIME, SHARED_NAMES))


def names_line(senders, budget, joiner=" \u00b7 "):
    """The rule of HomeWidgetNames.line, in Python (the spec the Swift is read against)."""
    words = [s.split() for s in senders if s.split()]
    shown = [w[0] + (" " + w[1][0] + "." if len(w) > 1 and any(j != i and v[0] == w[0] for j, v in enumerate(words)) else "") for i, w in enumerate(words)]
    out = []
    for n in shown:
        if out and len(joiner.join(out + [n])) > budget:
            break
        out.append(n)
    return joiner.join(out)


def names_ok(sw, senders):
    names, count = code(sw.get("HomeWidgetNames.swift", "")), code(sw.get("HomeCountWidget.swift", ""))
    b = re.search(r"static let budget\s*=\s*(\d+)", names)
    wired = "HomeWidgetNames.line(entry.snapshot.recent.map(\\.sender))" in count and ".joined(separator" not in count
    firsts = "split(whereSeparator: \\.isWhitespace)" in names and bool(re.search(r": w\[0\]\s*\n", names))
    if not (b and wired and firsts):
        return False, "the small widget's line comes from HomeWidgetNames.line (wired %s, first names %s, budget %s)" % (wired, firsts, b and b.group(1))
    budget, line = int(b.group(1)), names_line(senders, int(b.group(1)))
    parts = line.split(" \u00b7 ")
    whole = all(p.split()[0] in [s.split()[0] for s in senders] for p in parts)
    ok = budget <= NAMES_FIT and len(parts) == len(senders) and len(line) <= max(budget, len(parts[0])) and whole and "\u2026" not in line and "..." not in line
    return ok, "first names in order within %d characters (the small widget holds %d): %r for the senders %s" % (budget, NAMES_FIT, line, senders)

def source_cases(t, want):
    sw, rows = t["swift"], []
    add = lambda cid, ok, why: rows.append(("IP-widgets-source-" + cid, "PASS" if ok else "FAIL", why))
    shared, data, bundle = sw.get("HomeWidgetShared.swift", ""), sw.get("HomeWidgetData.swift", ""), sw.get("HomeWidgets.swift", "")
    tab = re.search(r'needsReplyTab\s*=\s*"([^"]*)"', shared)
    reads_waiting = '["waiting"]' in data and "HomeWidgetShared.needsReplyTab" in data
    add("count", bool(tab) and tab.group(1) == "needs-reply" and reads_waiting,
        "the count is the tab %r's waiting (the sample's %d); the loader reads that tab's waiting by the shared tab word" % (tab and tab.group(1), want))
    link = re.search(r'searchLink\s*=\s*"([^"]*)"', shared)
    search = sw.get("HomeSearchWidget.swift", "")
    # the field is a Link in the shared view; the search widget hands it the shared search URL
    uses = ("searchURL: HomeWidgetShared.searchURL" in search and "Link(destination: searchURL)" in sw.get("HomeWidgetViews.swift", "")) \
        or "Link(destination: HomeWidgetShared.searchURL)" in search
    add("link", bool(link) and link.group(1) == "whoosh://search" and uses and ".widgetURL" not in code("\n".join(sw.values())),
        "the search field is a Link to %r (the router's search link)" % (link and link.group(1)))
    kinds = re.findall(r'(?:countKind|searchKind)\s*=\s*"([^"]*)"', shared)
    ok = ("HomeCountWidget()" in bundle and "HomeSearchWidget()" in bundle and len(kinds) == 2 and len(set(kinds)) == 2
          and sum(v.count("@main") for v in sw.values()) == 1)
    add("bundle", ok, "one bundle holds the count widget and the search widget, kinds %s" % kinds)
    bad = re.compile(r"\bColor\s*\(|#colorLiteral|UIColor|\b0x[0-9A-Fa-f]{6}\b|RGBA\s*\(|\.(red|blue|green|white|black|gray|orange|yellow|pink|purple|primary|secondary)\b")
    hits = ["%s:%d" % (n, i) for n, v in sw.items() for i, l in enumerate(code(v).splitlines(), 1) if bad.search(l)]
    pal = all(w in "\n".join(sw.values()) for w in ("WhooshPalette.background", "WhooshPalette.accent", "WhooshPalette.label"))
    add("colour", not hits and pal, "every colour is a WhooshPalette token; typed by hand: %s" % (hits or "none"))
    add("logo", t["png"] == t["icon"] and 'Image("WhooshMark")' in "\n".join(sw.values()),
        "the mark is the app's own icon file (sha256 %s), drawn from the imageset" % t["icon"][:12])
    add("time", clock_ok(sw), "the rows print a mail's time by the phone list's rule (the shared PhoneTime.words, not a copy: 24-hour clock, Yesterday, weekday, d MMM), never the system's short style")
    have = [f for f in t["home_files"] if f in HAND_COPIES]
    add("nocopy", not have, "the widget holds no hand copy of the time or names rule in Home/ (found: %s); it compiles the shared files" % (have or "none"))
    add("project", project_ok(t["project"]), "apps/ios/project.yml lists %s and %s under WhooshHomeWidgets' sources" % (SHARED_TIME, SHARED_NAMES))
    ok, why = names_ok(sw, t["senders"])
    add("names", ok, why)
    add("field", 'searchWord: String(localized: "%s")' % FIELD_WORD in search, "the search field says %r, the catalogue sentence the Mac's and the phone's search field use" % FIELD_WORD)
    keys = re.findall(r'(?:Text\(|configurationDisplayName\(|String\(localized: )"([^"\\]*)"\)', code("\n".join(sw.values())))
    miss = sorted({k for k in keys if k not in t["keys"]})
    add("words", bool(keys) and not miss, "each word %s is a catalogue key; not in it: %s" % (sorted(set(keys)), miss or "none"))
    prov = sw.get("HomeProvider.swift", "")
    secs = re.search(r"refreshSeconds:\s*TimeInterval\s*=\s*(\d+)", shared)
    add("timeline", ".after(" in prov and ".never" not in prov and bool(secs) and int(secs.group(1)) > 0,
        "the timeline asks again after %s s, never `.never`" % (secs and secs.group(1)))
    add("nonet", not re.search(r"URLSession|NSURLConnection|https?://", code("\n".join(sw.values()))), "the widgets open no connection; their links are whoosh:// only")
    long = ["%s %d" % (n, len(v.splitlines())) for n, v in sw.items() if len(v.splitlines()) > LINE_MAX]
    add("size", not long, "every file of Home/ is within %d lines; over: %s" % (LINE_MAX, long or "none"))
    out = t["outside"]
    mf, mn = re.search(r'folder\s*=\s*"([^"]*)"', shared), re.search(r'\bfile\s*=\s*"([^"]*)"', shared)
    ff, fn = re.search(r'folder\s*=\s*"([^"]*)"', out), re.search(r'\bfile\s*=\s*"([^"]*)"', out)
    ok = (bool(mf) and bool(mn) and bool(ff) and bool(fn) and (mf.group(1), mn.group(1)) == (ff.group(1), fn.group(1))
          and "PhoneSharedFolder.folder(HomeWidgetShared.folder)" in data and not re.search(r"group\.[a-z0-9.]+|UserDefaults", code("\n".join(sw.values()))))
    add("group", ok, "the widget reads %s/%s through PhoneSharedFolder, the same two words as the app's feed %s/%s; no group id or UserDefaults in Home/" %
        (mf and mf.group(1), mn and mn.group(1), ff and ff.group(1), fn and fn.group(1)))
    return rows


# ---------------------------------------------------------------- live cases

def wait_for(read_fn, want_fn, ceiling):
    """The last value read once want_fn says yes, or when the ceiling passes: a step waits for the word it wants, never for two equal reads."""
    end, last = time.time() + ceiling, None
    while True:
        last = read_fn()
        if want_fn(last) or time.time() >= end:
            return last
        time.sleep(STEP_S)


def live_cases(ctl, want, ceiling=WAIT_S):
    ids = ["IP-widgets-count", "IP-widgets-published", "IP-widgets-link"]
    try:
        start = ctl.uistate().get("surface") or ""
        if start.startswith(WELCOME):
            return [(i, "NOT JUDGED", REMEDY % start) for i in ids]
        ctl.fixture("reset")
        wait_for(lambda: ctl.uistate().get("surface"), lambda s: s == "iphone-inbox", ceiling)
        rows = []
        got = wait_for(lambda: (ctl.uistate().get("waiting") or {}).get("needs-reply"), lambda v: v == want, ceiling)
        rows.append(("IP-widgets-count", "PASS" if got == want else "FAIL", "the app's Needs Reply tab waits %r; the sample's is %d" % (got, want)))
        pub = wait_for(ctl.published, lambda p: p is not None and p[0] == want, ceiling)
        if pub is None:
            rows.append(("IP-widgets-published", "NOT JUDGED", "no snapshot file in the widgets folder of the test folder (the app's feed never wrote one: is the outside-owns patch applied?)"))
        else:
            rows.append(("IP-widgets-published", "PASS" if pub[0] == want else "FAIL", "the app wrote waiting %r (%s); the sample's is %d" % (pub[0], pub[1], want)))
        before = ctl.uistate().get("surface")
        ctl.openurl("whoosh://search")
        surf = wait_for(lambda: ctl.uistate().get("surface"), lambda s: s == "iphone-search", ceiling)
        field = []
        try:
            field = ctl.rows("iphone-search.field") if surf == "iphone-search" else []
        except Unreadable:
            field = []
        ok = before == "iphone-inbox" and surf == "iphone-search" and len(field) == 1
        rows.append(("IP-widgets-link", "PASS" if ok else "FAIL",
                     "from %r the link whoosh://search lands on %r with %d search field row(s); first_responder read: %r" %
                     (before, surf, len(field), ctl.uistate().get("first_responder"))))
        return rows
    except Unreadable as e:
        return [(i, "NOT JUDGED", str(e)) for i in ids]



# FL3 (the lead, 30 Nov): the requests go through journeys/lib/ctl.py's client: a reply still owed by a request that timed out is read
# and dropped before the next request (or the next request is refused), so no reply is ever read as another request's. Imported at
# the first connect, not with the file: a check copied alone into a tree with no journeys/ still starts (and says what it misses).
def _ctl():
    """journeys/lib/ctl.py, imported once at the first use."""
    if "lib.ctl" not in sys.modules:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "journeys"))
        import lib.ctl  # noqa: F401
    return sys.modules["lib.ctl"]

class Rig:
    """The control socket (docs/CONTROL-SOCKET.md) and the one simctl link verb."""

    def __init__(self, sock_dir, udid):
        self.path, self.udid, self.s, self.buf = os.path.join(sock_dir, "whoosh.sock") if sock_dir else "", udid, None, b""

    def connect(self):
        if not self.path or not os.path.exists(self.path):
            raise Unreadable("no phone app socket at %r (run inside scripts/iphone-rig.sh)" % self.path)
        ctl = _ctl()
        try:
            self.c = ctl.Ctl(os.path.dirname(self.path)).connect()   # FL3: journeys/lib/ctl.py's client, its 5 s limit
        except ctl.CouldNotDrive as e:
            raise OSError(str(e))   # a refused connect stays an OSError, as the socket's own was
        self.s = self.c.sock   # the same socket: what closed it before (a self-test, a relaunch) closes it still
        return self

    def send(self, verb, *args):
        """FL3: journeys/lib/ctl.py's Ctl.send (the same line protocol, the same limits, the same words); its Unreadable is this check's."""
        try:
            return self.c.send(verb, *args)
        except _ctl().Unreadable as e:
            raise Unreadable(str(e))

    def uistate(self):
        return self.send("uistate").get("state", {})

    def fixture(self, *args):
        return self.send("fixture", *args)

    def rows(self, ax):
        return self.send("rows", ax).get("rows", [])

    def simctl(self, *args):
        if not self.udid:
            raise Unreadable("RIG_UDID is not set (run inside scripts/iphone-rig.sh)")
        try:
            p = subprocess.run(["xcrun", "simctl", *args], capture_output=True, text=True, timeout=CMD_S)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Unreadable("xcrun simctl %s: %s" % (args[0], e))
        return p

    def openurl(self, url):
        p = self.simctl("openurl", self.udid, url)
        if p.returncode != 0:
            raise Unreadable("simctl openurl %s: exit %d %s" % (url, p.returncode, p.stderr.strip()))

    def published(self):
        """(count, where) the app's feed wrote: the file in the widgets folder under the test folder ($WHOOSH_SOCKET_DIR, PhoneSharedFolder.root); None when it is not there."""
        shared = read(HOME + "/HomeWidgetShared.swift")
        folder = re.search(r'folder\s*=\s*"([^"]*)"', shared).group(1)
        name = re.search(r'\bfile\s*=\s*"([^"]*)"', shared).group(1)
        path = os.path.join(os.path.dirname(self.path), folder, name)
        try:
            with open(path, encoding="utf-8") as h:
                return json.load(h)["waiting"], "the file %s/%s in the test folder" % (folder, name)
        except (OSError, ValueError, KeyError):
            return None


# ---------------------------------------------------------------- the report

def report(rows):
    for cid, verdict, detail in rows:
        print("%-10s %s :: %s" % (verdict, cid, detail))
    f, u = sum(r[1] == "FAIL" for r in rows), sum(r[1] == "NOT JUDGED" for r in rows)
    if not rows:
        print("FAIL       zero :: a run of zero checks is red")
        f = 1
    print("%d checks, %d failed, %d not judged" % (len(rows), f, u))
    return 1 if f or u else 0


def run_live():
    want = expected_waiting()
    rows = source_cases(load_tree(), want)
    try:
        ctl = Rig(os.environ.get("WHOOSH_SOCKET_DIR", ""), os.environ.get("RIG_UDID", "")).connect()
        rows += live_cases(ctl, want)
    except Unreadable as e:
        rows += [(i, "NOT JUDGED", str(e)) for i in ("IP-widgets-count", "IP-widgets-published", "IP-widgets-link")]
    return report(rows)


# ---------------------------------------------------------------- --selftest

class Stand:
    """A stand-in for the phone app: the same four reads and the link, with one switch per mutant."""

    def __init__(self, want, welcome=False, link_to="iphone-search", link_delay=0.15, waiting=None, wrote=None):
        self.surface = WELCOME + "-accounts" if welcome else "iphone-inbox"
        self.want, self.link_to, self.link_delay = want, link_to, link_delay
        self.waiting = want if waiting is None else waiting
        self.wrote = want if wrote is None else wrote
        self.t_link = None

    def _tick(self):
        if self.t_link is not None and time.time() - self.t_link >= self.link_delay:
            self.surface, self.t_link = self.link_to, None

    def uistate(self):
        self._tick()
        return {"surface": self.surface, "waiting": {"needs-reply": self.waiting}, "first_responder": None}

    def fixture(self, *args):
        if not self.surface.startswith(WELCOME):
            self.surface, self.t_link = "iphone-inbox", None

    def rows(self, ax):
        self._tick()
        return [{"ax": ax}] if ax == "iphone-search.field" and self.surface == "iphone-search" else []

    def openurl(self, url):
        if url == "whoosh://search":
            self.t_link = time.time()

    def published(self):
        return self.wrote, "stand-in"


def mutated(tree, name):
    t = {k: (dict(v) if isinstance(v, dict) else v) for k, v in tree.items()}
    sw = t["swift"]
    edit = {"search-link-source": ("HomeWidgetShared.swift", lambda s: s.replace('"whoosh://search"', '"whoosh://inbox"')),
            "count-tab-primary": ("HomeWidgetShared.swift", lambda s: s.replace('needsReplyTab = "needs-reply"', 'needsReplyTab = "primary"')),
            "one-widget": ("HomeWidgets.swift", lambda s: s.replace("HomeSearchWidget()", "")),
            "hand-colour": ("HomeCountWidget.swift", lambda s: s + "\nlet typed = Color(red: 0.1, green: 0.2, blue: 0.3)\n"),
            "word-off-catalogue": ("HomeSearchWidget.swift", lambda s: s.replace('configurationDisplayName("Search")', 'configurationDisplayName("Search or ask")', 1)),
            "time-12-hour": ("PhoneTime.swift", lambda s: s.replace(".hour(.twoDigits(amPM: .omitted))", ".hour()")),
            "time-system-locale": ("PhoneTime.swift", lambda s: s.replace('static var language: () -> String = { "en_GB" }', "static var language: () -> String = { Locale.current.identifier }")),
            "time-raw-string": ("HomeSearchWidget.swift", lambda s: s.replace("$0.shownTime(now: entry.date)", "$0.time")),
            "names-full": ("HomeCountWidget.swift", lambda s: s.replace("HomeWidgetNames.line(entry.snapshot.recent.map(\\.sender))", 'entry.snapshot.recent.map(\\.sender).joined(separator: " \u00b7 ")')),
            "names-no-budget": ("HomeWidgetNames.swift", lambda s: re.sub(r"static let budget = \d+", "static let budget = 60", s)),
            "names-first-dropped": ("HomeWidgetNames.swift", lambda s: re.sub(r"return clash[^\n]*", 'return w.joined(separator: " ")', s)),
            "field-search": ("HomeSearchWidget.swift", lambda s: s.replace('String(localized: "Search or type a command")', 'String(localized: "Search")')),
            "timeline-never": ("HomeProvider.swift", lambda s: s.replace(".after(", ".never // ")),
            "file-too-long": ("HomeCountWidget.swift", lambda s: s + "\n" * (LINE_MAX + 1))}
    if name in edit:
        f, fn = edit[name]
        sw[f] = fn(sw[f])
    elif name == "hand-copy-back":
        t["home_files"] = t["home_files"] + ["HomeWidgetClock.swift"]
    elif name == "project-lines-missing":
        t["project"] = t["project"].replace("      - path: ../../" + SHARED_NAMES + "\n", "")
    elif name == "logo-altered":
        t["png"] = "0" * 64
    elif name == "group-differs":
        t["outside"] = t["outside"].replace('folder = "widgets"', 'folder = "other"', 1)
    return t


def selftest():
    want, tree, lines, bad = expected_waiting(), load_tree(), [], 0
    clean = source_cases(tree, want) + live_cases(Stand(want), want, 1.0)
    for r in clean:
        print("clean      %s %s :: %s" % (r[1], r[0], r[2]))
    stray = [r for r in clean if r[1] != "PASS"]
    if stray or len(clean) < 12:
        print("FAIL: the clean copy is not all green (%d not PASS of %d)" % (len(stray), len(clean)))
        bad += 1
    welcome = live_cases(Stand(want, welcome=True), want, 1.0)
    ok = all(r[1] == "NOT JUDGED" and "RIG_LEAVE_WELCOME=1" in r[2] for r in welcome)
    print("%-10s welcome up: every live case is NOT JUDGED with the remedy (%s)" % ("ok" if ok else "FAIL", [r[1] for r in welcome]))
    bad += 0 if ok else 1
    live = {"link-opens-inbox": (dict(link_to="iphone-inbox"), "IP-widgets-link"), "link-late": (dict(link_delay=3.0), "IP-widgets-link"),
            "count-another": (dict(waiting=5), "IP-widgets-count"), "published-stale": (dict(wrote=want + 1), "IP-widgets-published")}
    src = {"search-link-source": "link", "count-tab-primary": "count", "one-widget": "bundle", "hand-colour": "colour", "logo-altered": "logo",
           "word-off-catalogue": "words", "time-12-hour": "time", "time-system-locale": "time", "time-raw-string": "time", "names-full": "names", "names-no-budget": "names",
           "names-first-dropped": "names", "field-search": "field", "hand-copy-back": "nocopy", "project-lines-missing": "project", "timeline-never": "timeline", "group-differs": "group", "file-too-long": "size"}
    for name, (kw, case) in live.items():
        rows = live_cases(Stand(want, **kw), want, 1.0)
        red = [r[0] for r in rows if r[1] == "FAIL"]
        good = case in red and all(r[1] == "PASS" for r in rows if r[0] != case)
        print("%-10s mutant %s -> %s red (failing: %s)" % ("RED" if good else "NOT RED", name, case, red))
        bad += 0 if good else 1
    for name, case in src.items():
        rows = source_cases(mutated(tree, name), want)
        red = [r[0] for r in rows if r[1] == "FAIL"]
        good = "IP-widgets-source-" + case in red and len(red) == 1
        print("%-10s mutant %s -> IP-widgets-source-%s red (failing: %s)" % ("RED" if good else "NOT RED", name, case, red))
        bad += 0 if good else 1
    print("%d checks, %d failed, 0 not judged" % (len(clean) + 1 + len(live) + len(src), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else run_live())
