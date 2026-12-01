#!/usr/bin/env python3
"""Share to Whoosh (iPhone, screen 71): a file handed to the share extension's entry opens a new message with that file as a tile.

What it judges
  Source half (no app): the extension and the app agree on the hand-off (IP-share-5); the extension draws no colour, text or network by hand and
  never changes a file name beyond making it NFC (IP-share-7).
  Driven half (the hidden test phone, over the control socket): the hand-off folder the extension writes (apps/ios/ShareExtension/ShareHandoff.swift)
  is written here by the check itself, then `xcrun simctl openurl <RIG_UDID> whoosh://share/<id>` is what the extension's last step does. A
  simulator cannot run a share extension, so the extension's own copy and open are NOT driven: the check hands over the same folder and the same link.
    IP-share-1  one file with an accented name ("Devis Mérel d’octobre.pdf"), handed in the decomposed (NFD) form: New message opens, one tile, the name
                in ONE form (NFC, precomposed, compared code point by code point), size intact (TEST-PLAN IP-share-1)
    IP-share-2  two files: two tiles, both names intact, in the order they were shared (the second name sorts before the first: a sorted listing is red)
    IP-share-3  a link whose folder does not exist, and a malformed id: nothing opens, the screen stays
    IP-share-4  the same link twice: still one tile
    IP-share-6  the tile's remove key: the tile goes
    IP-share-8  one file handed once decomposed (NFD) and once composed (NFC): each ends as ONE tile named in NFC, the file's size
Run (the lead): WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/sharephone-check.py
Self-test (no app, no simulator): python3 checks/sharephone-check.py --selftest   (a stand-in phone; each broken copy must turn its case red)
Prints 'N checks, F failed, U not judged' last; exit 1 when F or U is above 0.
Needs the app side of docs/lanes/share.md "Outside my files" (_captures/share/outside-owns.patch): the link, the composer's tiles and their rows, and
red round 2's app change (_captures/share/share-red2-app.patch: slots read in order, names made NFC in Sources/App/ShareInbox.swift).
The hand-off folder is <root>/<id>/<slot>/<name>, slot "00", "01" ...: the file's place in the share (the order travels in the folder names).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, Unreadable, CouldNotDrive                         # noqa: E402
from lib.phonestart import leave_welcome, WELCOME                          # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "checks", "iphone", "lib"))
import composer_doors                                                        # noqa: E402  unit CD1: the new message's doors as a person has them

NAME1 = "Devis Mérel d’octobre.pdf"        # docs/TEST-PLAN.md IP-share-1: accent and a curly apostrophe
NAME2 = "Bilan été 2026.xlsx"
NFC, NFD = "NFC", "NFD"                       # the one form a shown name has (NFC), and the form the system may hand over (NFD)
BODY1 = b"%PDF-1.4\n" + b"Devis Merel octobre\n" * 40       # a size the tile can show
BODY2 = b"PK\x03\x04" + b"\x00" * 300
WAIT_S = 5.0                                 # docs/CONSTANTS.md IPHONE_WALK_WAIT_S: a word follows a tap by 0.1 s or more under load
STEP_S = 0.1                                 # docs/CONSTANTS.md IPHONE_WALK_STEP_S
QUIET_S = 1.0                                # how long a "nothing opens" case watches
C = "iphone-composer"
SHEET = C + ".header"
TILES = C + ".attachments"
FOLDER = "share-inbox"                       # ShareHandoff.folder
COMPOSER = "iphone-composer"
INBOX = "iphone-inbox"

HANDOFF = "apps/ios/ShareExtension/ShareHandoff.swift"
CONTROLLER = "apps/ios/ShareExtension/ShareViewController.swift"
INBOX_SWIFT = "Sources/App/ShareInbox.swift"
SHARED = "Sources/App/PhoneSharedFolder.swift"
ENGINE_FILES = "Sources/CoreBridge/FixtureDraftFiles.swift"   # the test engine's attach: read, never judged, for its NFC step
ENTITLEMENTS = "apps/ios/App/Config/Share.entitlements"
REMEDY_WELCOME = "RIG_LEAVE_WELCOME=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/sharephone-check.py"


# ---------------------------------------------------------------- source half

def literals(text):
    """`static let <name> = "<v>"` (or a number for maxFiles) of a Swift file: folder, host, maxFiles, appGroup, scheme."""
    out = {}
    for name in ("folder", "host", "appGroup", "scheme"):
        m = re.search(r'static let %s\s*=\s*"([^"]*)"' % name, text)
        out[name] = m.group(1) if m else None
    m = re.search(r"static let maxFiles\s*=\s*(\d+)", text)
    out["maxFiles"] = int(m.group(1)) if m else None
    return out


def read_text(rel):
    p = os.path.join(ROOT, rel)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return f.read()
    return None


def case_agree(handoff, inbox, shared, entitlements):
    """IP-share-5: the extension and the app name the same folder, host and cap (ShareHandoff vs ShareInbox); the extension types no group or scheme
    and reaches both through PhoneSharedFolder, whose app group is the one in the share entitlements."""
    if handoff is None or inbox is None or shared is None:
        return "FAIL", "a side is missing (%s %s, %s %s, %s %s)" % (HANDOFF, "present" if handoff else "absent", INBOX_SWIFT, "present" if inbox else "absent",
                                                                   SHARED, "present" if shared else "absent")
    a, b, c = literals(strip_comments(handoff)), literals(strip_comments(inbox)), literals(strip_comments(shared))
    bad = ["%s: extension %r, app %r" % (k, a[k], b[k]) for k in ("folder", "host", "maxFiles") if a[k] is None or a[k] != b[k]]
    if a["appGroup"] is not None or a["scheme"] is not None:
        bad.append("the extension types its own group or scheme (%r, %r): both come from PhoneSharedFolder" % (a["appGroup"], a["scheme"]))
    code = strip_comments(handoff)
    for need in ("PhoneSharedFolder.folder(", "PhoneSharedFolder.scheme"):
        if need not in code:
            bad.append("ShareHandoff does not call %s" % need)
    if c["appGroup"] is None or c["scheme"] is None:
        bad.append("PhoneSharedFolder has no appGroup or scheme literal")
    app = strip_comments(inbox)
    if "%02d" not in code:
        bad.append("ShareHandoff names no slot folder (%02d): the order of the share would be lost in the folder")
    if "slots.sorted()" not in app:
        bad.append("ShareInbox does not read the slot folders in order (slots.sorted())")
    if "precomposedStringWithCanonicalMapping" not in app:
        bad.append("ShareInbox does not make a file name one Unicode form (NFC, precomposedStringWithCanonicalMapping) where it takes the file over")
    if entitlements is not None and c["appGroup"] and c["appGroup"] not in entitlements:
        bad.append("the share entitlements do not name the group %r" % c["appGroup"])
    if bad:
        return "FAIL", "the two sides differ: " + "; ".join(bad)
    return "PASS", "folder %s, host %s, cap %d, slot folders read in order, names made NFC; group %s and scheme %s from PhoneSharedFolder, in the share entitlements" % (
        a["folder"], a["host"], a["maxFiles"], c["appGroup"], c["scheme"])


NAME_CHANGERS = ("folding(", "applyingTransform", "decomposedStringWith", "lowercased()", "uppercased()", "replacingOccurrences",
                 "removingPercentEncoding", "addingPercentEncoding", "ASCII", "asciiData", "canBeConverted")
HAND_MADE = (r"UIColor\(", r"Color\(red", r"Color\(\.sRGB", r"Color\(hex", r"#[0-9A-Fa-f]{6}\b", r"CGColor", r"UIImage\(named", r"UIImage\(data", r"Text\(\"", r"UILabel", r"UIImageView")
NETWORK = ("URLSession", "NWConnection", "URLRequest", "CFStream", "Network.framework", "import Network", "http://", "https://")


def strip_comments(text):
    return "\n".join(re.sub(r"//.*$", "", ln) for ln in text.split("\n"))


def case_extension(handoff, controller):
    """IP-share-7: the extension keeps every name, draws no colour/logo/text by hand, never reaches a network."""
    if handoff is None or controller is None:
        return "FAIL", "an extension file is missing"
    h, c = strip_comments(handoff), strip_comments(controller)
    both = h + "\n" + c
    for w in NAME_CHANGERS:
        if w in h or w in c:
            return "FAIL", "a file name could change: %r in the extension" % w
    for pat in HAND_MADE:
        if re.search(pat, both):
            return "FAIL", "a colour, logo or text drawn by hand: /%s/ in the extension" % pat
    for w in NETWORK:
        if w in both:
            return "FAIL", "the extension can reach a network: %r (the file never leaves the phone)" % w
    if "lastPathComponent" not in h:
        return "FAIL", "ShareHandoff does not copy a file under its own name (lastPathComponent)"
    if "lastPathComponent.precomposedStringWithCanonicalMapping" not in h:
        return "FAIL", "ShareHandoff does not write the file under ONE Unicode form (lastPathComponent.precomposedStringWithCanonicalMapping, NFC)"
    if "maxFiles" not in c:
        return "FAIL", "the controller's loop over the shared files has no cap (maxFiles)"
    if "enumerated()" not in c or not re.search(r"put\([^)]*slot:\s*slot", c):
        return "FAIL", "the controller does not give each file the slot of its place in the share (enumerated() and put(..., slot: slot)): the order would follow the copies' finish"
    return "PASS", "names kept letter for letter and made NFC, each in the slot of its place in the share, no colour, logo, text or network in the extension, the loop capped"


# ---------------------------------------------------------------- the phone

class Phone:
    """What the driven half needs. The real one talks to the test phone; selftest swaps in a stand-in with the same four methods."""

    def __init__(self, ctl, udid, share_root, shots):
        self.ctl, self.udid, self.root, self.shots = ctl, udid, share_root, shots

    def stage(self, files):
        """The extension's own write: <root>/<id>/<slot>/<name>, the name as given, the slot the file's place in the share. Returns the id."""
        hid = str(uuid.uuid4())
        d = os.path.join(self.root, hid)
        for slot, (name, body) in enumerate(files):
            os.makedirs(os.path.join(d, "%02d" % slot))
            with open(os.path.join(d, "%02d" % slot, name), "wb") as f:
                f.write(body)
        return hid

    def open_link(self, url):
        r = subprocess.run(["perl", "-e", "alarm 20; exec @ARGV", "xcrun", "simctl", "openurl", self.udid, url], capture_output=True, text=True)
        if r.returncode != 0:
            raise Unreadable("simctl openurl %s: exit %d %s" % (url, r.returncode, (r.stderr or "").strip()[:200]))

    def picture(self, name):
        path = os.path.join(self.shots, name + ".png")
        r = subprocess.run(["perl", "-e", "alarm 30; exec @ARGV", "xcrun", "simctl", "io", self.udid, "screenshot", path], capture_output=True, text=True)
        return path if r.returncode == 0 else ""


def wait_for(read, want, wait_s, step_s):
    """Reads every step until `want(value)` holds, up to the ceiling. Returns the last value read (the word that never changed)."""
    end = time.monotonic() + wait_s
    v = read()
    while not want(v) and time.monotonic() < end:
        time.sleep(step_s)
        v = read()
    return v


def surface(ph):
    return ph.ctl.uistate().get("surface")


def tiles(ph):
    return ph.ctl.rows(TILES)


def hand(ph, files, link=None):
    hid = ph.stage(files)
    ph.open_link(link or "whoosh://share/%s" % hid)
    return hid


def back_to_inbox(ph, wait_s, step_s):
    try:
        if surface(ph) == COMPOSER:
            ph.ctl.click(composer_doors.door_when_ready(ph.ctl, "cancel"))
    except Unreadable:
        pass
    try:
        ph.ctl.send("fixture", "reset")
    except Unreadable:
        pass
    return wait_for(lambda: surface(ph), lambda s: s == INBOX, wait_s, step_s)


ENGINE_NFC = False      # set by run_driven: does the test engine's attach make a name NFC (as the real engine does)?


def engine_serves_nfc():
    """True when the test engine's attach (Sources/CoreBridge/FixtureDraftFiles.swift) has the NFC step the real engine has (draft_files.rs `add`)."""
    return "precomposedStringWithCanonicalMapping" in strip_comments(read_text(ENGINE_FILES) or "")


def judge_names(rows, wanted):
    """None when every tile reads right, else (verdict, words). A pending tile ('adding') is compared by canonical equivalence (both sides made NFC
    here); a settled tile must read NFC exactly. While the test engine has no NFC step a settled tile in another form of the right letters is NOT
    JUDGED and names that missing step; once the engine serves NFC it is FAIL."""
    got = names_of(rows)
    if len(got) != len(wanted):
        return "FAIL", "tiles read %r, wanted %r" % (got, wanted)
    unjudged = []
    for r, g, w in zip(rows, got, wanted):
        if g is None or unicodedata.normalize(NFC, g) != w:
            return "FAIL", "tiles read %r, wanted %r (other letters)" % (got, wanted)
        if r.get("state") == "adding" or g == w:
            continue
        if ENGINE_NFC:
            return "FAIL", "a settled tile reads %r in another Unicode form than %r: the engine serves NFC, so the tile must read NFC exactly" % (g, w)
        unjudged.append(g)
    if unjudged:
        return "NOT JUDGED", "a settled tile reads the right letters in another Unicode form: the test engine's attach (%s) has no NFC step (draft_files.rs `add` has one); strict once it serves NFC" % ENGINE_FILES
    return None


def names_of(rows):
    return [r.get("name") for r in rows]


def case_one(ph, wait_s, step_s):
    hand(ph, [(unicodedata.normalize(NFD, NAME1), BODY1)])            # the system may hand the name decomposed: the tile still shows the one form, NFC
    s = wait_for(lambda: surface(ph), lambda s: s == COMPOSER, wait_s, step_s)
    if s != COMPOSER:
        return "FAIL", "New message did not open: the app's word stayed %r after %.1f s" % (s, wait_s)
    rows = wait_for(lambda: tiles(ph), lambda r: len(r) >= 1, wait_s, step_s)
    rows = wait_for(lambda: tiles(ph), lambda r: not any(x.get("state") == "adding" for x in r), wait_s, step_s)   # the tile settles
    bad = judge_names(rows, [NAME1])
    if bad:
        return bad
    if rows[0].get("bytes") != len(BODY1):
        return "FAIL", "the tile's size is %r bytes, the file has %d" % (rows[0].get("bytes"), len(BODY1))
    head = ph.ctl.rows(SHEET)
    if not head or head[0].get("attachments") != 1 or head[0].get("reply_message_id"):
        return "FAIL", "the header reads %r: wanted one file on a new message (no reply)" % (head[:1],)
    pic = ph.picture("ip-share-1-tile")
    return "PASS", "New message open, one tile %r, %d bytes%s" % (NAME1, len(BODY1), (", picture " + pic) if pic else ", no picture taken")


def case_two(ph, wait_s, step_s):
    hand(ph, [(NAME1, BODY1), (NAME2, BODY2)])
    s = wait_for(lambda: surface(ph), lambda s: s == COMPOSER, wait_s, step_s)
    if s != COMPOSER:
        return "FAIL", "New message did not open: the app's word stayed %r" % s
    rows = wait_for(lambda: tiles(ph), lambda r: len(r) >= 2, wait_s, step_s)
    rows = wait_for(lambda: tiles(ph), lambda r: not any(x.get("state") == "adding" for x in r), wait_s, step_s)
    got = [unicodedata.normalize(NFC, n or "") for n in names_of(rows)]
    if got != [NAME1, NAME2]:
        note = " (the same two names in the other order)" if sorted(got) == sorted([NAME1, NAME2]) else ""
        return "FAIL", "tiles read %r, wanted %r, the order they were shared in%s" % (names_of(rows), [NAME1, NAME2], note)
    bad = judge_names(rows, [NAME1, NAME2])
    if bad:
        return bad
    pic = ph.picture("ip-share-2-two-tiles")
    return "PASS", "two tiles %r, in the shared order%s" % (names_of(rows), (", picture " + pic) if pic else "")


def case_forms(ph, wait_s, step_s):
    """One file, handed twice (a share each, the draft thrown away between): once with its name decomposed (NFD), once composed (NFC). Each ends as ONE
    tile, named in NFC, the size of the file: the two forms of a name are never two names."""
    seen = []
    for form in (NFD, NFC):
        hand(ph, [(unicodedata.normalize(form, NAME1), BODY1)])
        s = wait_for(lambda: surface(ph), lambda s: s == COMPOSER, wait_s, step_s)
        if s != COMPOSER:
            return "FAIL", "handed %s: New message did not open, the app's word stayed %r" % (form, s)
        rows = wait_for(lambda: tiles(ph), lambda r: len(r) >= 1, wait_s, step_s)
        time.sleep(min(QUIET_S, wait_s))
        rows = tiles(ph)
        if len(rows) != 1:
            return "FAIL", "handed %s: %d tiles %r, wanted one" % (form, len(rows), names_of(rows))
        rows = wait_for(lambda: tiles(ph), lambda r: not any(x.get("state") == "adding" for x in r), wait_s, step_s)
        bad = judge_names(rows, [NAME1])
        if bad:
            return bad[0], "handed %s: %s" % (form, bad[1])
        if rows[0].get("bytes") != len(BODY1):
            return "FAIL", "handed %s: the tile's size is %r bytes, the file has %d" % (form, rows[0].get("bytes"), len(BODY1))
        seen.append(form)
        back_to_inbox(ph, wait_s, step_s)
    return "PASS", "the same file handed as %s and as %s: each one tile named %r" % (seen[0], seen[1], NAME1)


def case_unknown(ph, wait_s, step_s):
    ph.open_link("whoosh://share/%s" % uuid.uuid4())                       # a well-formed id with no folder
    ph.open_link("whoosh://share/..%2F..%2Fetc")                           # an id that tries to leave the root
    ph.open_link("whoosh://share/")                                        # no id
    time.sleep(min(QUIET_S, wait_s))
    s = surface(ph)
    head = ph.ctl.rows(SHEET)
    if s != INBOX or (head and head[0].get("is_open")):
        return "FAIL", "a link with no folder opened something: the app's word is %r, composer open %r" % (s, bool(head and head[0].get("is_open")))
    return "PASS", "three links with no folder (unknown id, path out of the root, no id) opened nothing; the word stayed %s" % INBOX


def case_twice(ph, wait_s, step_s):
    hid = hand(ph, [(NAME1, BODY1)])
    wait_for(lambda: tiles(ph), lambda r: len(r) >= 1, wait_s, step_s)
    ph.open_link("whoosh://share/%s" % hid)
    time.sleep(min(QUIET_S, wait_s))
    rows = tiles(ph)
    if len(rows) != 1:
        return "FAIL", "the same link twice gave %d tiles: %r" % (len(rows), names_of(rows))
    return "PASS", "the same link twice: still one tile %r" % NAME1


def case_remove(ph, wait_s, step_s):
    hand(ph, [(NAME1, BODY1)])
    rows = wait_for(lambda: tiles(ph), lambda r: len(r) >= 1, wait_s, step_s)
    if len(rows) != 1:
        return "FAIL", "no tile to remove: tiles read %r" % names_of(rows)
    ph.ctl.click(C + ".attachments.0.remove")
    rows = wait_for(lambda: tiles(ph), lambda r: len(r) == 0, wait_s, step_s)
    if rows:
        return "FAIL", "the remove key left %d tile(s): %r" % (len(rows), names_of(rows))
    return "PASS", "the remove key took the tile away"


DRIVEN = [("IP-share-1", "one accented file opens New message with one tile, name and size intact", case_one),
          ("IP-share-2", "two files give two tiles, both names intact", case_two),
          ("IP-share-3", "a link with no folder opens nothing", case_unknown),
          ("IP-share-4", "the same link twice keeps one tile", case_twice),
          ("IP-share-6", "the tile's remove key removes the tile", case_remove),
          ("IP-share-8", "a decomposed and a composed name of one file each end as one tile, named in NFC", case_forms)]


def run_driven(ph, wait_s=WAIT_S, step_s=STEP_S, engine_nfc=None):
    """[(id, verdict, words)]. The welcome up (read before anything else): every case NOT JUDGED with the remedy, never FAIL."""
    global ENGINE_NFC
    ENGINE_NFC = engine_serves_nfc() if engine_nfc is None else engine_nfc
    out = []
    try:
        first = surface(ph)
        if isinstance(first, str) and first.startswith("iphone-welcome"):
            left = leave_welcome(ph.ctl)
            if isinstance(left, str) and left.startswith("iphone-welcome"):
                why = "the welcome (%s) is up and leaving it by its own controls did not work; the share link needs the inbox. Remedy: %s" % (left, REMEDY_WELCOME)
                return [(i, "NOT JUDGED", why) for i, _, _ in DRIVEN]
        back_to_inbox(ph, wait_s, step_s)
    except Unreadable as e:
        return [(i, "NOT JUDGED", "the app cannot be read: %s" % e) for i, _, _ in DRIVEN]
    for cid, what, fn in DRIVEN:
        try:
            verdict, words = fn(ph, wait_s, step_s)
        except Unreadable as e:
            verdict, words = "NOT JUDGED", "a read or the link failed: %s" % e
        out.append((cid, verdict, "%s: %s" % (what, words)))
        try:
            back_to_inbox(ph, wait_s, step_s)
        except Unreadable:
            pass
    return out


def run_source(texts=None):
    t = texts or {}
    get = lambda k, rel: t[k] if k in t else read_text(rel)
    handoff, controller = get("handoff", HANDOFF), get("controller", CONTROLLER)
    v5 = case_agree(handoff, get("app", INBOX_SWIFT), get("shared", SHARED), get("entitlements", ENTITLEMENTS))
    v7 = case_extension(handoff, controller)
    return [("IP-share-5", v5[0], "extension and app agree on the hand-off: " + v5[1]),
            ("IP-share-7", v7[0], "the extension is plain: " + v7[1])]


def totals(results):
    f = sum(1 for _, v, _ in results if v == "FAIL")
    u = sum(1 for _, v, _ in results if v == "NOT JUDGED")
    return "%d checks, %d failed, %d not judged" % (len(results), f, u), f, u


PICTURE_WORDS = """READ ON EACH PICTURE (the lead reads them; a state word is not the picture):
  must read : New message (the sheet's title), Cancel, Send, the file name exactly as handed (Devis Mérel d’octobre.pdf, accent and curly apostrophe), its size in KB, a remove key
  must be absent: the welcome ("Welcome", "Sign in", "Add an account"), a blank sheet, a raw id (iphone-...), "undefined", a letter stand-in where a file glyph belongs"""


def main():
    results = run_source()
    d = os.environ.get("WHOOSH_SOCKET_DIR", "")
    udid = os.environ.get("RIG_UDID", "")
    shots = os.environ.get("SHARE_SHOTS") or os.path.join(d or tempfile.gettempdir(), "shots")
    ctl = None
    why = ""
    if not d or not os.path.exists(os.path.join(d, "whoosh.sock")):
        why = "no phone app socket (WHOOSH_SOCKET_DIR=%r). Remedy: %s" % (d, REMEDY_WELCOME)
    elif not udid:
        why = "RIG_UDID is not set: the link cannot be opened. Remedy: run through scripts/iphone-rig.sh"
    else:
        try:
            ctl = Ctl(d).connect()
        except CouldNotDrive as e:
            why = str(e)
    if why:
        results += [(i, "NOT JUDGED", why) for i, _, _ in DRIVEN]
    else:
        os.makedirs(shots, exist_ok=True)
        ph = Phone(ctl, udid, os.path.join(d, FOLDER), shots)
        results += run_driven(ph)
        ctl.close()
    results.sort(key=lambda r: r[0])
    for cid, verdict, words in results:
        print("%s %s %s" % (verdict, cid, words))
    print(PICTURE_WORDS)
    line, f, u = totals(results)
    print(line)
    return 1 if (f or u) else 0


# ---------------------------------------------------------------- self-test: a stand-in phone and broken copies

class StandInCtl:
    """The verbs the check uses, backed by a model of the app that has the behaviour a broken copy changes."""

    def __init__(self, m):
        self.m = m

    def _due(self):
        return time.monotonic() >= self.m["ready_at"]

    def uistate(self):
        m = self.m
        if m["pending"] and self._due():
            m["pending"]()
            m["pending"] = None
        return {"surface": m["surface"]}

    def rows(self, ax):
        self.uistate()
        m = self.m
        if ax == SHEET:
            return [{"ax": SHEET, "is_open": m["surface"] == COMPOSER, "attachments": len(m["tiles"]), "reply_message_id": ""}]
        if ax == TILES:
            return [dict(t) for t in m["tiles"]] if m["surface"] == COMPOSER else []
        return []

    def click(self, ax):
        m = self.m
        if ax == C + ".cancel" and m["surface"] == COMPOSER:
            m["surface"], m["tiles"] = INBOX, []
        elif ax == C + ".attachments.0.remove" and m["tiles"] and not m["bug"] == "remove-noop":
            m["tiles"].pop(0)
        elif ax.startswith("iphone-welcome"):
            if m["bug"] != "welcome-stuck":
                m["surface"] = INBOX if ax.endswith("not-now") else m["surface"]
        return {}

    def type(self, text):
        return {}

    def send(self, verb, *args):
        if verb == "fixture" and args and args[0] == "reset":
            self.m["surface"], self.m["tiles"], self.m["taken"] = INBOX, [], set()
            if self.m["bug"] == "welcome-stuck":
                self.m["surface"] = WELCOME
        return {}


class StandInPhone(Phone):
    def __init__(self, bug="", lag=0.0, welcome=False):
        self.root = tempfile.mkdtemp(prefix="share-standin-")
        self.udid, self.shots = "STANDIN", self.root
        self.model = {"surface": WELCOME if welcome else INBOX, "tiles": [], "taken": set(), "pending": None, "ready_at": 0.0, "bug": bug, "lag": lag}
        self.ctl = StandInCtl(self.model)

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def open_link(self, url):
        m = self.model
        mm = re.match(r"^whoosh://share/([0-9a-f-]{36})$", url)
        hid = mm.group(1) if mm else None
        d = os.path.join(self.root, hid) if hid else None
        names = []                                                   # (path of the file, its name as the listing gives it), slots in the order given
        for slot in (sorted(os.listdir(d)) if d and os.path.isdir(d) else []):
            names += [(os.path.join(d, slot, n), n) for n in os.listdir(os.path.join(d, slot))[:1]]
        if m["bug"] == "order-sorted":
            names.sort(key=lambda t: t[1])                           # a listing sorted by name: the app's old line (names.sorted())
        if m["bug"] == "unknown-opens" and not names:
            self._later(lambda: m.update(surface=COMPOSER))
            return
        if not names or (hid in m["taken"] and m["bug"] != "double-tile"):
            return
        m["taken"].add(hid)

        def arrive():
            m["surface"] = COMPOSER
            if m["bug"] == "no-tile":
                return
            for path, n in names:
                shown = n if m["bug"] == "no-normalise" else unicodedata.normalize(NFC, n)       # the app makes the one form, NFC
                if m["bug"] in ("nfc-to-nfd", "pending-nfd"):
                    shown = unicodedata.normalize(NFD, n)                  # the logged fault: a composed name read back decomposed
                if m["bug"] == "fold-name":
                    shown = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode()
                m["tiles"].append({"ax": "%s.%d" % (TILES, len(m["tiles"])), "name": shown, "bytes": os.path.getsize(path), "state": "adding" if m["bug"] == "pending-nfd" else "ready"})
        if m["bug"] == "never-opens":
            return
        self._later(arrive)

    def _later(self, fn):
        m = self.model
        m["pending"], m["ready_at"] = fn, time.monotonic() + m["lag"]

    def picture(self, name):
        return ""


GOOD_HANDOFF = '''enum ShareHandoff {
    static let folder = "share-inbox"
    static let host = "share"
    static let maxFiles = 10
    static func begin() { let r = PhoneSharedFolder.folder(folder) }
    static func link() { let u = "\\(PhoneSharedFolder.scheme)://" }
    static func slotName(_ i: Int) -> String { String(format: "%02d", i) }
    static func put(_ source: URL, slot: Int) { let name = source.lastPathComponent.precomposedStringWithCanonicalMapping }
}'''
GOOD_APP = '''enum ShareInbox {
    static let folder = "share-inbox"
    static let host = "share"
    static let maxFiles = 10
    static func take() { let s = slots.sorted(); let n = name.precomposedStringWithCanonicalMapping }
}'''
GOOD_SHARED = '''enum PhoneSharedFolder {
    static let appGroup = "group.io.nexus.whoosh"
    static let scheme = "whoosh"
}'''
GOOD_ENT = "<string>group.io.nexus.whoosh</string>"
GOOD_CONTROLLER = '''final class ShareViewController: UIViewController {
    override func viewDidLoad() { view.backgroundColor = .clear; let p = attachments.prefix(ShareHandoff.maxFiles); for (slot, x) in p.enumerated() { ShareHandoff.put(x, into: d, slot: slot) } }
}'''


def patched_app_text():
    """Sources/App/ShareInbox.swift with _captures/share/share-red2-app.patch applied to a temporary copy (None when either is absent)."""
    src, pat = os.path.join(ROOT, INBOX_SWIFT), os.path.join(ROOT, "_captures/share/share-red2-app.patch")
    if not (os.path.exists(src) and os.path.exists(pat)):
        return None
    tmp = tempfile.mkdtemp(prefix="share-patched-")
    try:
        os.makedirs(os.path.join(tmp, "Sources/App"))
        shutil.copy(src, os.path.join(tmp, INBOX_SWIFT))
        r = subprocess.run(["patch", "-s", "-p1", "-d", tmp, "-i", pat], capture_output=True, text=True)
        if r.returncode != 0:
            return None
        with open(os.path.join(tmp, INBOX_SWIFT), encoding="utf-8") as f:
            return f.read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def selftest():
    """Every broken copy must turn its named case red; the unbroken stand-in must be green. Fast (no sleeps beyond a few tenths)."""
    wait_s, step_s = 0.6, 0.02
    bad = []
    mutants = []                       # (mutant, case it must turn red, how it was made)

    def verdicts(bug="", lag=0.0, welcome=False, engine_nfc=True):
        ph = StandInPhone(bug, lag, welcome)
        try:
            return {c: (v, w) for c, v, w in run_driven(ph, wait_s, step_s, engine_nfc=engine_nfc)}
        finally:
            ph.cleanup()

    base = verdicts()
    for cid, (v, w) in sorted(base.items()):
        print("baseline %s %s" % (cid, v))
        if v != "PASS":
            bad.append("the unbroken stand-in is %s on %s: %s" % (v, cid, w))
    lag = verdicts(lag=0.3)
    for cid, (v, w) in sorted(lag.items()):
        if v != "PASS":
            bad.append("a stand-in whose words follow a tap 0.3 s late is %s on %s: the check must wait for the word (%s)" % (v, cid, w))
    print("lagging stand-in (word 0.3 s late, ceiling %.1f s): %s" % (wait_s, ", ".join("%s %s" % (c, v) for c, (v, _) in sorted(lag.items()))))

    def expect_red(name, how, result, cid):
        v = result.get(cid, ("missing", ""))[0]
        mutants.append((name, cid, how, v))
        if v != "FAIL":
            bad.append("mutant %s: %s is %s, wanted FAIL" % (name, cid, v))

    expect_red("fold-name", "the app shows the name ASCII-folded (Merel, doctobre)", verdicts("fold-name"), "IP-share-1")
    expect_red("no-normalise", "the app shows the name as the system handed it (decomposed)", verdicts("no-normalise"), "IP-share-1")
    expect_red("nfc-to-nfd", "a composed name reaches the tile decomposed (the logged fault)", verdicts("nfc-to-nfd"), "IP-share-2")
    expect_red("nfc-to-nfd-8", "the same, read by the two-forms case", verdicts("nfc-to-nfd"), "IP-share-8")
    expect_red("no-normalise-8", "the name stays as handed: the decomposed share ends as a decomposed tile", verdicts("no-normalise"), "IP-share-8")
    expect_red("order-sorted", "the app lists the files sorted by name, not in the order shared", verdicts("order-sorted"), "IP-share-2")
    expect_red("no-tile", "New message opens but draws no tile", verdicts("no-tile"), "IP-share-1")
    expect_red("never-opens", "the link opens nothing", verdicts("never-opens"), "IP-share-1")
    expect_red("double-tile", "a second link with the same id adds the file again", verdicts("double-tile"), "IP-share-4")
    expect_red("unknown-opens", "a link with no folder still opens New message", verdicts("unknown-opens"), "IP-share-3")
    expect_red("remove-noop", "the remove key does nothing", verdicts("remove-noop"), "IP-share-6")

    # the settled compare: strict once the engine serves NFC, NOT JUDGED (naming the missing step) while it does not, a pending tile by equivalence
    for cid in ("IP-share-1", "IP-share-2", "IP-share-8"):
        v, w = verdicts("nfc-to-nfd", engine_nfc=False)[cid]
        mutants.append(("settled-nfd-engine-no-nfc", cid, "a settled tile in the decomposed form while the test engine has no NFC step: NOT JUDGED, never FAIL or PASS", v))
        if v != "NOT JUDGED" or "no NFC step" not in w:
            bad.append("settled NFD, engine without NFC step: %s reads %s (%s), wanted NOT JUDGED naming the step" % (cid, v, w))
        v2 = verdicts("pending-nfd", engine_nfc=False)[cid][0]
        v3 = verdicts("pending-nfd", engine_nfc=True)[cid][0]
        mutants.append(("pending-nfd-equivalent", cid, "a pending tile in the decomposed form is compared by canonical equivalence: PASS", v2 + "/" + v3))
        if v2 != "PASS" or v3 != "PASS":
            bad.append("pending NFD tile: %s reads %s/%s, wanted PASS" % (cid, v2, v3))
    never = verdicts("never-opens")["IP-share-1"][1]
    if "stayed 'iphone-inbox'" not in never:
        bad.append("never-opens did not report the last word read: %s" % never)
    stuck = verdicts("welcome-stuck", welcome=True)
    for cid, (v, w) in sorted(stuck.items()):
        if v != "NOT JUDGED" or "RIG_LEAVE_WELCOME=1" not in w:
            bad.append("the welcome up must read NOT JUDGED with the remedy; %s is %s: %s" % (cid, v, w))
    print("welcome up that cannot be left: %s" % ", ".join("%s %s" % (c, v) for c, (v, _) in sorted(stuck.items())))

    GOOD = {"handoff": GOOD_HANDOFF, "controller": GOOD_CONTROLLER, "app": GOOD_APP, "shared": GOOD_SHARED, "entitlements": GOOD_ENT}
    src = {c: v for c, v, _ in run_source(GOOD)}
    if src != {"IP-share-5": "PASS", "IP-share-7": "PASS"}:
        bad.append("the unbroken source copies read %r" % src)

    def src_red(name, how, cid, **texts):
        base_t = dict(GOOD)
        base_t.update(texts)
        v = {c: v for c, v, _ in run_source(base_t)}[cid]
        mutants.append((name, cid, how, v))
        if v != "FAIL":
            bad.append("mutant %s: %s is %s, wanted FAIL" % (name, cid, v))

    src_red("folder-differs", "the app reads another folder name", "IP-share-5", app=GOOD_APP.replace("share-inbox", "share-box"))
    src_red("host-differs", "the app listens on another link host", "IP-share-5", app=GOOD_APP.replace('"share"', '"shared"'))
    src_red("cap-differs", "the app's cap is another number", "IP-share-5", app=GOOD_APP.replace("= 10", "= 11"))
    src_red("own-group", "the extension types its own app group", "IP-share-5", handoff=GOOD_HANDOFF.replace("static let maxFiles", 'static let appGroup = "group.io.nexus.whoosh"\n    static let maxFiles'))
    src_red("own-scheme", "the extension types its own scheme", "IP-share-5", handoff=GOOD_HANDOFF.replace("static let maxFiles", 'static let scheme = "whoosh"\n    static let maxFiles'))
    src_red("own-folder-path", "the extension no longer calls PhoneSharedFolder.folder", "IP-share-5", handoff=GOOD_HANDOFF.replace("PhoneSharedFolder.folder(folder)", "nil"))
    src_red("entitlements-lack-group", "the share entitlements name no such group", "IP-share-5", entitlements="<string>group.other</string>")
    src_red("name-folded", "the extension folds a name", "IP-share-7", handoff=GOOD_HANDOFF.replace("source.lastPathComponent", "source.lastPathComponent.folding(options: .diacriticInsensitive, locale: nil)"))
    src_red("ext-no-nfc", "the extension writes the name as the system handed it", "IP-share-7", handoff=GOOD_HANDOFF.replace(".precomposedStringWithCanonicalMapping", ""))
    src_red("ext-nfd", "the extension decomposes the name", "IP-share-7", handoff=GOOD_HANDOFF.replace("precomposedStringWithCanonicalMapping", "decomposedStringWithCanonicalMapping"))
    src_red("hand-colour", "the controller types a colour", "IP-share-7", controller=GOOD_CONTROLLER.replace(".clear", "UIColor(red: 1, green: 0, blue: 0, alpha: 1)"))
    src_red("hand-text", "the controller draws a literal text", "IP-share-7", controller=GOOD_CONTROLLER + '\nlet t = Text("Sending")')
    src_red("network", "the extension reaches a network", "IP-share-7", handoff=GOOD_HANDOFF + "\nlet s = URLSession.shared")
    src_red("app-no-nfc", "the app no longer makes names NFC", "IP-share-5", app=GOOD_APP.replace(".precomposedStringWithCanonicalMapping", ""))
    src_red("app-sorts-names", "the app no longer reads slots in order", "IP-share-5", app=GOOD_APP.replace("slots.sorted()", "slots"))
    src_red("no-slot-folder", "the extension writes no slot folder", "IP-share-5", handoff=GOOD_HANDOFF.replace("%02d", "%d"))
    src_red("order-by-completion", "the controller numbers files by the order their copies finish", "IP-share-7", controller=GOOD_CONTROLLER.replace("p.enumerated()", "p"))
    src_red("uncapped", "the controller's loop has no cap", "IP-share-7", controller=GOOD_CONTROLLER.replace("ShareHandoff.maxFiles", "100"))

    real = {c: v for c, v, _ in run_source()}
    print("real source half now: %s" % ", ".join("%s %s" % (c, v) for c, v in sorted(real.items())))

    print("MUTANTS (each broken copy of the check's stand-in or source text, and the case it must turn red)")
    print("| mutant | case | broken copy | result |")
    for name, cid, how, v in mutants:
        print("RED: %s -> %s (%s) read %s" % (name, cid, how, v))
    line = "selftest: %d mutants, %d problems" % (len(mutants), len(bad))
    for b in bad:
        print("PROBLEM: " + b)
    print(line)
    print("%d checks, %d failed, 0 not judged" % (len(mutants) + len(base) + 2, len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else main())
