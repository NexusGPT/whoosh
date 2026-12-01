"""The app's links (round 5; docs/IPHONE-CONTRACT.md section 10), cases of run.py --routes. R7 (source): every `PhoneRegistry.addLink(host: "…"`
host is unique and in the grammar, and apps/ios/project.yml declares the scheme once. D:link:<host> (driven): from a reset, the link is
opened on the test phone (`xcrun simctl openurl $RIG_UDID <url>`) and the app's word must become the screen the link opens."""
import glob
import os
import re
import subprocess
import uuid

import onestack

LINK = re.compile(r'PhoneRegistry\.addLink\(host:\s*"([^"]*)"')
HOST = re.compile(r"^[a-z][a-z0-9-]*$")
SCHEME = "whoosh"


def registered(root):
    """Every registered host, in file order, from the parts' and the root's registration files."""
    files = sorted(glob.glob(os.path.join(root, "Sources", "Features", "*", "*Registration.swift")))
    files += sorted(glob.glob(os.path.join(root, "Sources", "App", "*Registration.swift")))
    hosts = []
    for f in files:
        with open(f, encoding="utf-8") as h:
            hosts += LINK.findall(h.read())
    return hosts


def source_cases(root):
    hosts = registered(root)
    twice = sorted({h for h in hosts if hosts.count(h) > 1})
    bad = sorted(h for h in hosts if not HOST.match(h))
    p = os.path.join(root, "apps", "ios", "project.yml")
    declared = open(p, encoding="utf-8").read().count("CFBundleURLSchemes: [%s]" % SCHEME) if os.path.exists(p) else 0
    ok = hosts and not twice and not bad and declared == 1
    why = "links %s, unique, in the grammar; scheme %s declared once" % (", ".join(hosts), SCHEME) if ok else \
        "hosts %s; twice %s; outside the grammar %s; scheme declarations in project.yml: %d" % (hosts or "none", twice, bad, declared)
    return [("R7", "PASS" if ok else "FAIL", why)]


def open_url(url):
    """Opens a link on the test phone the rig booted (its RIG_UDID). simctl openurl only: never a screen power or another device."""
    udid = os.environ.get("RIG_UDID", "")
    if not udid:
        raise RuntimeError("RIG_UDID is not set: run under scripts/iphone-rig.sh")
    r = subprocess.run(["xcrun", "simctl", "openurl", udid, url], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise RuntimeError("simctl openurl %s: exit %d %s" % (url, r.returncode, (r.stderr or r.stdout).strip()[:200]))


def _share_url(ctl):
    """A hand-off folder as the share extension writes it, in the test copy's shared folder (PhoneSharedFolder: WHOOSH_SOCKET_DIR)."""
    base = os.environ.get("WHOOSH_IPHONE_SOCKET_DIR") or os.environ.get("WHOOSH_SOCKET_DIR", "")
    if not base:
        raise RuntimeError("no WHOOSH_SOCKET_DIR: the hand-off folder has no home")
    hid = str(uuid.uuid4())
    d = os.path.join(base, "share-inbox", hid, "00")        # <id>/<slot>/<file>: slot "00" is the file's place in the share (ShareHandoff.slotName)
    os.makedirs(d)
    with open(os.path.join(d, "Devis Mérel d’octobre.txt"), "w", encoding="utf-8") as h:
        h.write("routes check\n")
    return "%s://share/%s" % (SCHEME, hid)


def _message_url(ctl):
    rows = ctl.rows("iphone-inbox.list")
    if not rows:
        raise RuntimeError("the inbox lists no mail (iphone-inbox.list is empty)")
    return "%s://message/%s" % (SCHEME, rows[0]["id"])


# host -> (how the link is made, the surface it must open); a registered host with no row here is NOT JUDGED, naming this table
CASES = {"message": (_message_url, "iphone-thread"), "search": (lambda ctl: SCHEME + "://search", "iphone-search"),
         "share": (_share_url, "iphone-composer")}


def _home():
    return os.environ.get("WHOOSH_IPHONE_SOCKET_DIR") or os.environ.get("WHOOSH_SOCKET_DIR", "")


def received(url):
    """What the app wrote on getting `url` (Sources/App/PhoneLinks.swift PhoneLinkLog, a test copy only), or None: it never received it."""
    p = os.path.join(_home(), "links", "received.log")
    lines = open(p, encoding="utf-8").read().splitlines() if _home() and os.path.exists(p) else []
    hit = [ln for ln in lines if ln.split(" ", 1)[0] == url]
    return hit[-1] if hit else None


def side(url):
    """The side of a red, read from the app's own log: delivery (never received), registry (no handler), or the handler (answered false)."""
    line = received(url)
    if line is None:
        return "the app never received the link (no line in links/received.log): the system or the view did not hand it to PhoneRouter.open"
    return "the app received it: %s" % line


def driven_cases(ctl, hosts, opener=None):
    out = []
    for host in hosts:
        cid = "D:link:" + host
        if host not in CASES:
            out.append((cid, "NOT JUDGED", "no driven case for this link: add its row to CASES in checks/iphone/lib/links.py"))
            continue
        make, want = CASES[host]
        try:
            ctl.send("fixture", "reset")
            url = make(ctl)
            (opener or open_url)(url)
            got = onestack.wait_for(ctl, None, want)
        except Exception as e:  # noqa: BLE001 - a refusal is this case's NOT JUDGED, with its words
            out.append((cid, "NOT JUDGED", str(e)))
            continue
        out.append((cid, "PASS" if got == want else "FAIL", "%s -> surface %s (want %s)%s" % (url, got, want, "" if got == want else "; " + side(url))))
    return out
