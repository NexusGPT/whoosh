#!/usr/bin/env python3
"""
systemsettingsphone: Whoosh's page in the iPhone's own Settings (screen 73; SPEC A179; docs/lanes/iphone-plan.json functionality-systemsettings).

    python3 checks/systemsettingsphone-check.py             source half always; driven half on the running phone app ($WHOOSH_SOCKET_DIR)
    python3 checks/systemsettingsphone-check.py --selftest  a stand-in phone, no app: every check clean, then once per MUTANT; exit 0 only when each is red

Prints `N checks, F failed, U not judged` last; exit 1 when F or U is above 0.

What screen 73 holds that the app can write: the system draws the rows "Allow Whoosh to access" (Siri and Search, Notifications, Background
App Refresh, Mobile Data, Calendars, Camera, Photos, Local Network), Default Mail App and Language itself, from the app's Info.plist and
capabilities. The app's own Settings.bundle holds the section "Whoosh": the group and its footer, "Reset the first start" (a switch), "Version".
Expected values come from this file's tables, the project file (apps/ios/project.yml, read only) and the catalogue
(Sources/Resources/Localizable.xcstrings), never from a built screen. The stand-in in this file is the mutation rig only.

Driven half (the lead runs it): WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> --
python3 checks/systemsettingsphone-check.py. It reads the installed copy's bundle with `xcrun simctl get_app_container` (a read; no window) and
drives the app by its control socket. It never opens the iPhone's Settings app and never changes the simulator.

The app's ids (the patch _captures/systemsettings/outside-owns.patch adds them to the settings part's files):
  rows   iphone-settings.outside   one row: ax, title, group, index, calls (how often the door was called), url (the last one called)
  clicks iphone-settings.row.outside   calls the open-settings door once (a test copy records the call and does not leave the app)
"""
import glob
import json
import os
import plistlib
import re
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE_REL = "apps/ios/SettingsBundle/Settings.bundle"
PROJECT_REL = "apps/ios/project.yml"
CATALOGUE_REL = "Sources/Resources/Localizable.xcstrings"
PREFIX = "IP-systemsettings-"

# The rows of screen 73 that the bundle holds, in the drawing's order (docs/design/boards/iphone-screens-s1/g5.mjs, n: 73).
GROUP = {"Type": "PSGroupSpecifier", "Title": "Whoosh", "FooterText": "Everything else lives in the app’s own Settings."}
SWITCH = {"Type": "PSToggleSwitchSpecifier", "Title": "Reset the first start", "Key": "whoosh.reset_first_start", "DefaultValue": False}
VERSION_TITLE = "Version"
VERSION_KEY = "whoosh.version"
# unit N1b (the lead's page docs/design/boards/iphone-notices-r1, ruling ii of 29 Nov 11:48): the fourth row opens Whoosh's Notifications pane
CHILD = {"Type": "PSChildPaneSpecifier", "Title": "Notifications", "File": "Notifications"}
# the pane's rows in the page's order: (type, title, key, default); the four strengths' titles and values (the values are the app's NoticeWeight words)
STRENGTHS = [("Breaks through", "breaks-through"), ("Banner", "quiet-banner"), ("Badge only", "badge-only"), ("Off", "nothing")]
PANE = [("group", "Mail", None, None),
        ("multi", "Sign-in codes", "notices.weight.sign_in_codes", "breaks-through"), ("multi", "VIPs", "notices.weight.vip", "breaks-through"),
        ("multi", "Mail to answer", "notices.weight.needs_reply", "breaks-through"), ("multi", "Other primary mail", "notices.weight.primary", "quiet-banner"),
        ("multi", "Updates", "notices.weight.updates", "badge-only"), ("multi", "Promotions", "notices.weight.promotions", "nothing"),
        ("group", "Whoosh tells you", None, None),
        ("multi", "A snoozed mail is back", "notices.weight.snooze_back", "quiet-banner"), ("multi", "A send failed", "notices.weight.send_failed", "breaks-through"),
        ("multi", "An account needs you", "notices.weight.account_needs_you", "quiet-banner"),
        ("multi", "A reply draft is waiting", "notices.weight.draft_waiting", "badge-only"), ("multi", "The morning count", "notices.weight.morning_count", "nothing"),
        ("hour", "Morning count at", "notices.morning_hour", 8),
        ("group", "The icon", None, None),
        ("basis", "The badge counts", "notices.badge", "needs-reply")]
BASIS = [("Mail to answer", "needs-reply"), ("Unread", "unread")]
# titles that are the same word in a language (the catalogue's own value equals the English there), and the hours, the same everywhere
PANE_SAME = {"Notifications": {"fr"}, "Mail": {"da", "de", "es", "fi", "fr", "it", "ja", "nl", "pt", "zh-Hans"}, "VIPs": {"de", "pt"},
             "Updates": {"de", "nl"}, "Promotions": {"fr"}}
BRAND_WORDS = {"Whoosh"}          # the one word that is the same in every language
# "Version" is the same word in these languages: the catalogue's own `Version %@` is "Version %@" there (Sources/Resources/Localizable.xcstrings)
SAME_AS_ENGLISH = {"Version": {"da", "de", "fr", "sv"}, "Notifications": {"fr"}}
ROW_KEY = "iPhone Settings"       # the app's General row (catalogue key = English text); the patch adds it to the catalogue
ROW_AX = "iphone-settings.outside"
ROW_CLICK = "iphone-settings.row.outside"
OPEN_URL_PREFIX = "app-settings:"  # UIApplication.openSettingsURLString
WELCOME = "iphone-welcome"
WAIT_S = 5.0     # a word follows a tap by 0.1 s or more under load (round 3, red 1): a step waits for the word it wants up to this, never for two equal reads
STEP_S = 0.1
LOOK_AT_WELCOME = True   # the mutant `welcome-not-looked-at` sets False
REMEDY = ("the app is on its first-launch welcome (surface %s), so Settings cannot be reached; run it with the welcome left: "
          "RIG_LEAVE_WELCOME=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/systemsettingsphone-check.py")
# Info.plist keys that make the system draw its own rows of screen 73; a note, never a verdict (apps/ios/project.yml is the root part's).
SYSTEM_ROW_KEYS = [("Camera", "NSCameraUsageDescription"), ("Calendars", "NSCalendarsFullAccessUsageDescription"),
                   ("Photos", "NSPhotoLibraryUsageDescription"), ("Local Network", "NSLocalNetworkUsageDescription")]


class Unreadable(Exception):
    """A read or an action failed: the check that needed it is not judged."""


# ---- the source half ------------------------------------------------------------------------------------------------------------

def read_text(path):
    with open(path, encoding="utf-8") as h:
        return h.read()


def project_facts(root):
    """(version, bundle id, languages, resources lists the bundle) from the project file, by text."""
    t = read_text(os.path.join(root, PROJECT_REL))
    v = re.search(r'MARKETING_VERSION:\s*"([^"]+)"', t)
    b = re.search(r"PRODUCT_BUNDLE_IDENTIFIER:\s*(\S+)", t)
    l = re.search(r"CFBundleLocalizations:\s*\[([^\]]*)\]", t)
    return (v.group(1) if v else None, b.group(1) if b else None,
            [x.strip() for x in l.group(1).split(",")] if l else [],
            re.search(r"-\s*path:\s*SettingsBundle/Settings\.bundle\s*\n\s*buildPhase:\s*resources", t) is not None, t)


def read_strings(path):
    """{key: value} of a Root.strings, text or compiled (an installed bundle holds the compiled form)."""
    with open(path, "rb") as h:
        raw = h.read()
    try:
        d = plistlib.loads(raw)
        if isinstance(d, dict):
            return {str(k): str(v) for k, v in d.items()}
    except Exception:
        pass
    text = raw.decode("utf-8")
    return {re.sub(r'\\(["\\])', r"\1", k): re.sub(r'\\(["\\])', r"\1", v)
            for k, v in re.findall(r'^"((?:[^"\\]|\\.)*)"\s*=\s*"((?:[^"\\]|\\.)*)"\s*;', text, re.M)}


def read_plist(path):
    with open(path, "rb") as h:
        return plistlib.load(h)


def expected_keys():
    return [GROUP["Title"], GROUP["FooterText"], SWITCH["Title"], VERSION_TITLE, CHILD["Title"]]


def plist_rows(bundle, version):
    """[(id, ok, detail)] of Root.plist against the rows of screen 73, in order."""
    p = os.path.join(bundle, "Root.plist")
    if not os.path.isfile(p):
        return [("plist", False, "no Root.plist in %s" % bundle)]
    d = read_plist(p)
    specs = d.get("PreferenceSpecifiers", [])
    want = [dict(GROUP), dict(SWITCH), {"Type": "PSTitleValueSpecifier", "Title": VERSION_TITLE, "Key": VERSION_KEY, "DefaultValue": version}, dict(CHILD)]
    out = [("StringsTable", d.get("StringsTable") == "Root", "StringsTable is %r, wanted 'Root'" % d.get("StringsTable")),
           ("row count", len(specs) == len(want), "%d specifiers, wanted %d" % (len(specs), len(want)))]
    for i, w in enumerate(want):
        got = specs[i] if i < len(specs) else {}
        bad = {k: (got.get(k), v) for k, v in w.items() if got.get(k) != v}
        out.append(("row %d %s" % (i, w["Title"]), not bad, "differs (got, wanted): %s" % bad))
    return out


def pane_rows(bundle):
    """[(id, ok, detail)] of Notifications.plist against the lead's page: the rows in order, their keys and defaults, the four strengths on each type."""
    p = os.path.join(bundle, "Notifications.plist")
    if not os.path.isfile(p):
        return [("pane", False, "no Notifications.plist in %s" % bundle)]
    d = read_plist(p)
    specs = d.get("PreferenceSpecifiers", [])
    out = [("StringsTable", d.get("StringsTable") == "Notifications", "StringsTable is %r, wanted 'Notifications'" % d.get("StringsTable")),
           ("row count", len(specs) == len(PANE), "%d specifiers, wanted %d" % (len(specs), len(PANE)))]
    for i, (kind, title, key, default) in enumerate(PANE):
        got = specs[i] if i < len(specs) else {}
        if kind == "group":
            want = {"Type": "PSGroupSpecifier", "Title": title}
        else:
            want = {"Type": "PSMultiValueSpecifier", "Title": title, "Key": key, "DefaultValue": default}
            if kind == "multi":
                want.update({"Titles": [t for t, _ in STRENGTHS], "Values": [v for _, v in STRENGTHS]})
            elif kind == "basis":
                want.update({"Titles": [t for t, _ in BASIS], "Values": [v for _, v in BASIS]})
        bad = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
        if kind == "hour" and (not got.get("Values") or default not in got.get("Values", [])):
            bad["Values"] = (got.get("Values"), "a list of hours holding %r" % default)
        out.append(("row %d %s" % (i, title), not bad, "differs (got, wanted): %s" % bad))
    return out


def pane_strings_rows(bundle, languages):
    """[(id, ok, detail)]: one Notifications.strings per language of the app, every title of the pane there (the rows', the strengths', the basis'), none
    empty, none left in English but the words that are the same in that language (PANE_SAME) and the hours."""
    p = os.path.join(bundle, "Notifications.plist")
    if not os.path.isfile(p):
        return [("pane", False, "no Notifications.plist")]
    specs = read_plist(p).get("PreferenceSpecifiers", [])
    keys = sorted({x["Title"] for x in specs if x.get("Title")} | {t for x in specs for t in x.get("Titles", []) if not str(t)[:1].isdigit()})
    out = []
    for lang in languages:
        sp = os.path.join(bundle, lang + ".lproj", "Notifications.strings")
        if not os.path.isfile(sp):
            out.append((lang, False, "no %s.lproj/Notifications.strings" % lang))
            continue
        d = read_strings(sp)
        miss = [k for k in keys if k not in d or not d[k].strip()]
        same = [] if lang == "en" else [k for k in keys if k in d and d[k] == k and k not in BRAND_WORDS and lang not in PANE_SAME.get(k, ())]
        out.append((lang, not miss and not same, "missing or empty: %s; left in English: %s" % (miss, same)))
    return out


def strings_rows(bundle, languages):
    """[(id, ok, detail)]: one Root.strings per language of the app; every key there, none empty, none left in English (the brand word apart)."""
    out = []
    keys = expected_keys()
    for lang in languages:
        p = os.path.join(bundle, lang + ".lproj", "Root.strings")
        if not os.path.isfile(p):
            out.append((lang, False, "no %s.lproj/Root.strings" % lang))
            continue
        d = read_strings(p)
        miss = [k for k in keys if k not in d or not d[k].strip()]
        same = [] if lang == "en" else [k for k in keys if k in d and d[k] == k and k not in BRAND_WORDS and lang not in SAME_AS_ENGLISH.get(k, ())]
        out.append((lang, not miss and not same, "missing or empty: %s; left in English: %s" % (miss, same)))
    return out


def source_cases(root=ROOT):
    """[(name, verdict, detail)]: IP-systemsettings-6 to 9, from the files only."""
    version, _bid, langs, in_project, _t = project_facts(root)
    bundle = os.path.join(root, BUNDLE_REL)
    res = []
    rows = plist_rows(bundle, version)
    bad = [("%s: %s" % (n, d)) for n, ok, d in rows if not ok]
    res.append((PREFIX + "6", "FAIL" if bad else "PASS", "; ".join(bad) if bad else "Root.plist holds the group, its footer, the switch, the version and the Notifications pane, in order"))
    srows = strings_rows(bundle, langs)
    bad = ["%s: %s" % (n, d) for n, ok, d in srows if not ok]
    res.append((PREFIX + "7", "FAIL" if bad else "PASS", "; ".join(bad) if bad else "Root.strings in %d languages, every key worded" % len(langs)))
    dv = None
    p = os.path.join(bundle, "Root.plist")
    if os.path.isfile(p):
        for s in read_plist(p).get("PreferenceSpecifiers", []):
            if s.get("Key") == VERSION_KEY:
                dv = s.get("DefaultValue")
    res.append((PREFIX + "8", "PASS" if version and dv == version else "FAIL",
                "the version row shows %r, the project says %r" % (dv, version)))
    res.append((PREFIX + "9", "PASS" if in_project else "FAIL",
                "apps/ios/project.yml lists SettingsBundle/Settings.bundle as a resource of the app" if in_project else "the project file does not list SettingsBundle/Settings.bundle as a resource"))
    # unit N1b: the Notifications pane (the lead's page iphone-notices-r1): its rows, keys and defaults; its words in the 14 languages
    bad = ["%s: %s" % (n, d) for n, ok, d in pane_rows(bundle) if not ok]
    res.append((PREFIX + "10", "FAIL" if bad else "PASS", "; ".join(bad) if bad else "Notifications.plist holds the %d rows of the page in order, each key and default" % len(PANE)))
    bad = ["%s: %s" % (n, d) for n, ok, d in pane_strings_rows(bundle, langs) if not ok]
    res.append((PREFIX + "11", "FAIL" if bad else "PASS", "; ".join(bad) if bad else "Notifications.strings in %d languages, every title worded" % len(langs)))
    return res


def notes(root=ROOT):
    """The rows the system draws from the Info.plist; absent keys are a gap for the root part, said but never judged here."""
    t = read_text(os.path.join(root, PROJECT_REL))
    return ["NOTE %s row of screen 73 needs %s in the Info.plist; the project file has none (the root part's file)" % (n, k)
            for n, k in SYSTEM_ROW_KEYS if k not in t]


# ---- the driven half ------------------------------------------------------------------------------------------------------------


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
    """Control-socket client (docs/CONTROL-SOCKET.md). One JSON line out, one back."""

    def __init__(self, sock_dir):
        self.path = os.path.join(sock_dir, "whoosh.sock") if sock_dir else ""
        self.s, self.buf = None, b""

    def connect(self):
        if not self.path or not os.path.exists(self.path):
            raise Unreadable("no phone app socket at %r (run under scripts/iphone-rig.sh)" % self.path)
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

    def click(self, ax):
        return self.send("click", ax)

    def rows(self, ax):
        return self.send("rows", ax).get("rows", [])

    def one(self, ax):
        got = self.rows(ax)
        if len(got) != 1:
            raise Unreadable("rows %s: wanted one row, got %d" % (ax, len(got)))
        return got[0]

    def surface(self):
        return (self.send("uistate").get("state") or {}).get("surface") or ""


def wait_until(read, want_ok):
    """Reads every STEP_S until want_ok(value), up to WAIT_S; returns the last value. Never ends on two equal reads."""
    end = time.time() + WAIT_S
    v = read()
    while not want_ok(v) and time.time() < end:
        time.sleep(STEP_S)
        v = read()
    return v


def load_catalogue(root=ROOT):
    with open(os.path.join(root, CATALOGUE_REL), encoding="utf-8") as h:
        return json.load(h)["strings"]


def word(catalogue, key, code):
    """The catalogue's text for `key` in `code`; the English key itself for `en`; LookupError when there is no entry."""
    if code in ("system", "en"):
        return key
    try:
        return catalogue[key]["localizations"][code]["stringUnit"]["value"]
    except KeyError:
        raise LookupError("the catalogue has no %r entry in %s" % (key, code))


def installed_bundle(bundle_id):
    """The Settings.bundle folder inside the rig's installed app, or None (the app bundle without it)."""
    udid = os.environ.get("RIG_UDID", "")
    if not udid:
        raise Unreadable("RIG_UDID is not set: run under scripts/iphone-rig.sh")
    try:
        r = subprocess.run(["xcrun", "simctl", "get_app_container", udid, bundle_id, "app"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unreadable("simctl get_app_container: %s" % e)
    if r.returncode != 0:
        raise Unreadable("simctl get_app_container exit %d: %s" % (r.returncode, r.stderr.strip()[:200]))
    p = os.path.join(r.stdout.strip(), "Settings.bundle")
    return p if os.path.isdir(p) else None


def to_settings(r):
    """Settings from a reset: the app starts on the inbox; Back reaches Mailboxes, whose foot opens Settings (door of the settings part)."""
    r.send("fixture", "reset")
    r.click("iphone-inbox.back")
    r.click("iphone-mailboxes.settings")
    s = wait_until(r.surface, lambda x: x == "iphone-settings")
    if s != "iphone-settings":
        raise Unreadable("Settings did not open: the surface reads %r" % s)


def calls_of(r):
    return int(r.one(ROW_AX).get("calls"))


def driven_checks(r, root=ROOT, find_bundle=installed_bundle, catalogue=None):
    """[(name, verdict, detail)] for IP-systemsettings-1 to 5; verdict pass | fail | unjudged. One function, one phone."""
    names = [PREFIX + str(i) for i in range(1, 6)]
    if LOOK_AT_WELCOME:
        try:
            surface = r.surface()
        except Unreadable as e:
            return [(n, "unjudged", str(e)) for n in names]
        if surface.startswith(WELCOME):
            return [(n, "unjudged", REMEDY % surface) for n in names]
    version, bundle_id, langs, _p, _t = project_facts(root)
    res = {}

    def run(name, fn):
        try:
            ok, detail = fn()
            res[name] = ("pass" if ok else "fail", detail)
        except Unreadable as e:
            res[name] = ("unjudged", str(e))
        except LookupError as e:
            res[name] = ("fail", str(e))
        except (KeyError, IndexError, TypeError, ValueError) as e:
            res[name] = ("fail", "reply shape: %s %s" % (type(e).__name__, e))

    def c1():
        got = find_bundle(bundle_id)
        if got is None:
            return False, "the installed app holds no Settings.bundle"
        src = os.path.join(root, BUNDLE_REL)
        bad = []
        if read_plist(os.path.join(got, "Root.plist")) != read_plist(os.path.join(src, "Root.plist")):
            bad.append("Root.plist differs from the source")
        for lang in langs:
            p = os.path.join(got, lang + ".lproj", "Root.strings")
            if not os.path.isfile(p) or read_strings(p) != read_strings(os.path.join(src, lang + ".lproj", "Root.strings")):
                bad.append("%s.lproj/Root.strings missing or different" % lang)
        return not bad, "; ".join(bad) or "the installed bundle holds Root.plist and %d languages of Root.strings, as the source" % len(langs)

    cat = catalogue if catalogue is not None else load_catalogue(root)
    state = {}

    def c2():
        to_settings(r)
        row = r.one(ROW_AX)
        base = int(row["calls"])
        state["base"] = base
        r.click(ROW_CLICK)
        got = wait_until(lambda: calls_of(r), lambda n: n >= base + 1)
        url = str(r.one(ROW_AX).get("url", ""))
        ok = got == base + 1 and url.startswith(OPEN_URL_PREFIX)
        return ok, "the open-settings door was called %d time(s) after one tap (wanted 1), last url %r (wanted %s…)" % (got - base, url, OPEN_URL_PREFIX)

    def c3():
        to_settings(r)
        row = r.one(ROW_AX)
        pages = r.rows("iphone-settings.pages")
        general = [p for p in pages if p.get("group") == "general"]
        ok = (row.get("group") == "general" and row.get("title") == word(cat, ROW_KEY, "en") and general
              and int(row.get("index")) == len(pages) and pages[-1].get("group") == "general")
        return bool(ok), "row %r in group %r at index %r after %d pages (the last in %r)" % (row.get("title"), row.get("group"), row.get("index"), len(pages), pages[-1].get("group") if pages else None)

    def c4():
        to_settings(r)
        try:
            r.click("iphone-settings.language.fr")
            want = word(cat, ROW_KEY, "fr")
            got = wait_until(lambda: r.one(ROW_AX).get("title"), lambda t: t == want)
        finally:
            try:
                r.click("iphone-settings.language.system")
            except Unreadable:
                pass
        return got == want, "in French the row reads %r, the catalogue says %r" % (got, want)

    def c5():
        to_settings(r)
        start = calls_of(r)
        for i in (1, 2):
            r.click(ROW_CLICK)
            wait_until(lambda: calls_of(r), lambda n: n >= start + i)
        time.sleep(STEP_S * 3)
        got = calls_of(r) - start
        return got == 2, "two taps gave %d call(s) of the door (wanted 2: one per tap)" % got

    for name, fn in zip(names, [c1, c2, c3, c4, c5]):
        run(name, fn)
    return [(n, res[n][0], res[n][1]) for n in names]


# ---- running --------------------------------------------------------------------------------------------------------------------

def summary(rows):
    f = sum(1 for _n, v, _d in rows if v in ("fail", "FAIL"))
    u = sum(1 for _n, v, _d in rows if v == "unjudged")
    return "%d checks, %d failed, %d not judged" % (len(rows), f, u), f, u


def main():
    if "--selftest" in sys.argv:
        return selftest()
    rows = [(n, v.lower(), d) for n, v, d in source_cases()]
    try:
        rig = Rig(os.environ.get("WHOOSH_SOCKET_DIR") or os.environ.get("D") or "").connect()
        rows += driven_checks(rig)
    except Unreadable as e:
        rows += [(PREFIX + str(i), "unjudged", str(e)) for i in range(1, 6)]
    for n in notes():
        print(n)
    for n, v, d in sorted(rows, key=lambda x: int(x[0].rsplit("-", 1)[1])):
        print("  %s %s: %s" % (v.upper(), n, d))
    line, f, u = summary(rows)
    print(line)
    return 1 if (f or u) else 0


# ---- the stand-in phone and the mutants -----------------------------------------------------------------------------------------

STAND_IN_LAG_S = 0.3   # the stand-in's call count follows the tap this late: the clean check must wait for it (the mutant `reads-once` does not)
STAND_IN_WAIT_S = 1.5  # the ceiling during the selftest, so a missed word costs 1.5 s, never 5


class Model:
    """A stand-in for the phone app (no app, no simulator): the socket verbs the check uses. `mutants` is a set of broken behaviours."""

    def __init__(self, mutants=(), welcome=False):
        self.m, self.welcome = set(mutants), welcome
        self.surface = "iphone-welcome-accounts" if welcome else "iphone-inbox"
        self.lang, self.due = "en", []
        self.t0 = time.time()

    def calls(self):
        return sum(n for t, n in self.due if time.time() >= t)

    def handle(self, verb, args):
        if verb == "fixture":
            if not self.welcome:
                self.surface = "iphone-inbox"
            return {"ok": True}
        if verb == "uistate":
            return {"ok": True, "state": {"surface": self.surface}}
        if verb == "click":
            return self.click(args[0])
        if verb == "rows":
            return {"ok": True, "rows": self.rows(args[0])}
        return {"ok": False, "error": "unknown verb"}

    def click(self, ax):
        if self.welcome:
            return {"ok": False, "error": "did nothing"}
        if ax == "iphone-inbox.back" and self.surface == "iphone-inbox":
            self.surface = "iphone-mailboxes"
        elif ax == "iphone-mailboxes.settings" and self.surface == "iphone-mailboxes":
            self.surface = "iphone-settings"
        elif ax.startswith("iphone-settings.language.") and self.surface == "iphone-settings":
            c = ax.rsplit(".", 1)[1]
            self.lang = "en" if c == "system" else c
        elif ax == ROW_CLICK and self.surface == "iphone-settings":
            n = 0 if "door-never-called" in self.m else (2 if "door-called-twice" in self.m else 1)
            self.due.append((time.time() + STAND_IN_LAG_S, n))
        else:
            return {"ok": False, "error": "%s did nothing" % ax}
        return {"ok": True}

    def rows(self, ax):
        if ax == "iphone-settings.pages":
            return [{"ax": "iphone-settings.row.%s" % p, "id": p, "group": g, "index": i}
                    for i, (p, g) in enumerate([("accounts", "mail"), ("sync", "sync"), ("ai", "ai"), ("language", "general"), ("appearance", "general")])]
        if ax == ROW_AX:
            title = ROW_KEY if (self.lang == "en" or "row-english-only" in self.m) else SELFTEST_CATALOGUE[ROW_KEY]["localizations"][self.lang]["stringUnit"]["value"]
            return [{"ax": ROW_AX, "title": title, "group": "mail" if "row-in-wrong-group" in self.m else "general", "index": 5,
                     "calls": self.calls(), "url": "https://example.invalid" if "door-wrong-url" in self.m else OPEN_URL_PREFIX}]
        return []


SELFTEST_CATALOGUE = {ROW_KEY: {"localizations": {"fr": {"stringUnit": {"value": "Réglages de l’iPhone"}}}}}   # the stand-in's own entry: the real catalogue gets it with the patch


class _H(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            try:
                req = json.loads(line.decode())
                rep = self.server.model.handle(req["verb"], req.get("args", []))
            except Exception as e:
                rep = {"ok": False, "error": "model: %s" % e}
            self.wfile.write((json.dumps(rep) + "\n").encode())


class _S(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def with_fake(model, fn):
    d = tempfile.mkdtemp(prefix="sysfake")
    srv = _S(os.path.join(d, "whoosh.sock"), _H)
    srv.model = model
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    r = None
    try:
        r = Rig(d).connect()
        return fn(r)
    finally:
        if r is not None and r.s is not None:
            r.s.close()
        srv.shutdown()
        srv.server_close()
        for n in os.listdir(d):
            os.unlink(os.path.join(d, n))
        os.rmdir(d)


def copy_tree():
    """A scratch copy of the files the source half reads: the bundle, the project file, the catalogue is not needed."""
    t = tempfile.mkdtemp(prefix="sysroot")
    shutil.copytree(os.path.join(ROOT, BUNDLE_REL), os.path.join(t, BUNDLE_REL))
    os.makedirs(os.path.join(t, "apps/ios"), exist_ok=True)
    shutil.copy(os.path.join(ROOT, PROJECT_REL), os.path.join(t, PROJECT_REL))
    return t


def edit(root, rel, fn):
    p = os.path.join(root, rel)
    with open(p, encoding="utf-8") as h:
        text = h.read()
    new = fn(text)
    assert new != text, "the mutation changed nothing in %s" % rel
    with open(p, "w", encoding="utf-8") as h:
        h.write(new)


# mutant key -> (check it must turn red, words, how the broken copy is produced on the scratch tree)
SOURCE_MUTANTS = [
    ("toggle-row-dropped", 6, "the Reset the first start switch is not in Root.plist",
     lambda t: edit(t, BUNDLE_REL + "/Root.plist", lambda s: re.sub(r"\t\t<dict>\n\t\t\t<key>Type</key>\n\t\t\t<string>PSToggleSwitchSpecifier</string>.*?</dict>\n", "", s, flags=re.S))),
    ("switch-key-renamed", 6, "the switch's Key is not whoosh.reset_first_start",
     lambda t: edit(t, BUNDLE_REL + "/Root.plist", lambda s: s.replace("whoosh.reset_first_start", "reset"))),
    ("strings-table-wrong", 6, "StringsTable is not Root",
     lambda t: edit(t, BUNDLE_REL + "/Root.plist", lambda s: s.replace("<string>Root</string>", "<string>Other</string>"))),
    ("fr-lproj-missing", 7, "fr.lproj is left out",
     lambda t: shutil.rmtree(os.path.join(t, BUNDLE_REL, "fr.lproj"))),
    ("de-left-in-english", 7, "the German footer is the English text",
     lambda t: edit(t, BUNDLE_REL + "/de.lproj/Root.strings", lambda s: re.sub(r'(= )"Alles andere[^"]*"', r'\1"Everything else lives in the app’s own Settings."', s))),
    ("version-drifted", 8, "the version row shows 1.0 while the project says 0.1.0",
     lambda t: edit(t, BUNDLE_REL + "/Root.plist", lambda s: s.replace("<string>0.1.0</string>", "<string>1.0</string>"))),
    ("pane-row-dropped", 6, "Root.plist has no Notifications child pane",
     lambda t: edit(t, BUNDLE_REL + "/Root.plist", lambda s: re.sub(r"\t\t<dict>\n\t\t\t<key>Type</key>\n\t\t\t<string>PSChildPaneSpecifier</string>.*?</dict>\n", "", s, flags=re.S))),
    ("pane-default-drifted", 10, "the VIPs row starts at Banner, not Breaks through",
     lambda t: edit(t, BUNDLE_REL + "/Notifications.plist", lambda s: re.sub(r"(<string>notices\.weight\.vip</string>\n\t\t\t<key>DefaultValue</key>\n\t\t\t<string>)breaks-through(</string>)", r"\1quiet-banner\2", s))),
    ("pane-strengths-three", 10, "the first strength row offers three strengths (Off left out)",
     lambda t: edit(t, BUNDLE_REL + "/Notifications.plist", lambda s: s.replace("<string>nothing</string>\n\t\t\t</array>", "</array>", 1))),
    ("ja-pane-words-missing", 11, "ja.lproj has no Notifications.strings",
     lambda t: os.remove(os.path.join(t, BUNDLE_REL, "ja.lproj", "Notifications.strings"))),
    ("bundle-not-in-project", 9, "the project file does not list Settings.bundle as a resource",
     lambda t: edit(t, PROJECT_REL, lambda s: s.replace("      - path: SettingsBundle/Settings.bundle\n        buildPhase: resources\n", ""))),
]
# driven mutants: (key, check, words, how produced); `how` is a Model flag, or a bundle edit of the stand-in's installed copy
DRIVEN_MUTANTS = [
    ("bundle-left-out", 1, "Settings.bundle left out of the build", "bundle"),
    ("bundle-rows-differ", 1, "the installed Root.plist lacks a row", "bundle"),
    ("door-never-called", 2, "the row's tap never calls the open-settings door", "model"),
    ("door-wrong-url", 2, "the door is called with another url", "model"),
    ("row-in-wrong-group", 3, "the row sits in Mail, not General", "model"),
    ("row-english-only", 4, "the row stays English in French", "model"),
    ("door-called-twice", 5, "one tap calls the door twice", "model"),
]
CHECK_MUTANTS = [
    ("reads-once", 2, "the check reads the count once, at once, never waits for the word (WAIT_S = 0)"),
    ("welcome-not-looked-at", 2, "the check does not look at the welcome first: on the welcome it fails instead of saying NOT JUDGED"),
]


def stand_in_bundle(kind):
    """A scratch 'installed app' folder: the source bundle as built, or broken. Returns a find_bundle function."""
    t = tempfile.mkdtemp(prefix="sysinst")
    if kind != "bundle-left-out":
        shutil.copytree(os.path.join(ROOT, BUNDLE_REL), os.path.join(t, "Settings.bundle"))
        if kind == "bundle-rows-differ":
            edit(t, "Settings.bundle/Root.plist", lambda s: re.sub(r"\t\t<dict>\n\t\t\t<key>Type</key>\n\t\t\t<string>PSTitleValueSpecifier</string>.*?</dict>\n", "", s, flags=re.S))
    return t, (lambda _id: os.path.join(t, "Settings.bundle") if os.path.isdir(os.path.join(t, "Settings.bundle")) else None)


def run_driven(model, find_bundle):
    return with_fake(model, lambda r: driven_checks(r, ROOT, find_bundle, SELFTEST_CATALOGUE_FULL))


# the stand-in catalogue handed to the check: fr only; en is the key itself
SELFTEST_CATALOGUE_FULL = SELFTEST_CATALOGUE


def selftest():
    """Clean copy: every check green. Then one broken copy per mutant: its own check must be red. Exit 0 only then."""
    global WAIT_S, LOOK_AT_WELCOME
    bad = 0
    real_wait = WAIT_S
    WAIT_S = STAND_IN_WAIT_S
    try:
        clean_t, clean_find = stand_in_bundle("clean")
        base = [(n, v.lower(), d) for n, v, d in source_cases(ROOT)] + run_driven(Model(), clean_find)
        shutil.rmtree(clean_t)
        line, f, u = summary(base)
        print("clean copy: " + line)
        for n, v, d in base:
            if v != "pass":
                bad += 1
                print("  CLEAN %s %s: %s" % (v.upper(), n, d))
        welcome = run_driven(Model(welcome=True), clean_find)
        w_ok = all(v == "unjudged" and "RIG_LEAVE_WELCOME=1" in d for _n, v, d in welcome)
        bad += 0 if w_ok else 1
        print("welcome up: %s (every driven check says NOT JUDGED with the remedy)" % ("ok" if w_ok else "WRONG: %s" % welcome))
        print("| mutant | check | the broken copy | seen red |")
        print("|---|---|---|---|")

        def row(key, num, words, red):
            nonlocal bad
            bad += 0 if red else 1
            print("| %s | %s%d | %s | %s |" % (key, PREFIX, num, words, ("red on %s%d" % (PREFIX, num)) if red else "NOT RED"))

        for key, num, words, mutate in SOURCE_MUTANTS:
            t = copy_tree()
            try:
                mutate(t)
                res = {n: v for n, v, _d in source_cases(t)}
            finally:
                shutil.rmtree(t)
            row(key, num, words, res.get("%s%d" % (PREFIX, num)) == "FAIL")
        for key, num, words, how in DRIVEN_MUTANTS:
            t, find = stand_in_bundle(key if how == "bundle" else "clean")
            try:
                res = {n: v for n, v, _d in run_driven(Model({key} if how == "model" else ()), find)}
            finally:
                shutil.rmtree(t)
            row(key, num, words, res.get("%s%d" % (PREFIX, num)) == "fail")
        t, find = stand_in_bundle("clean")
        try:
            WAIT_S = 0.0
            res = {n: v for n, v, _d in run_driven(Model(), find)}
            row("reads-once", 2, CHECK_MUTANTS[0][2], res.get(PREFIX + "2") == "fail")
            WAIT_S = STAND_IN_WAIT_S
            LOOK_AT_WELCOME = False
            blind = run_driven(Model(welcome=True), find)
            row("welcome-not-looked-at", 2, CHECK_MUTANTS[1][2], not all(v == "unjudged" and "RIG_LEAVE_WELCOME=1" in d for _n, v, d in blind))
        finally:
            LOOK_AT_WELCOME = True
            shutil.rmtree(t)
    finally:
        WAIT_S = real_wait
    print("selftest: %s" % ("every check seen red on its mutant" if not bad else "%d problem(s)" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
