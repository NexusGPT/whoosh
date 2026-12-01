#!/usr/bin/env python3
"""A REAL notice on the hidden test iPhone (quiet, in the list: the test door asks for PROVISIONAL permission first): a push file handed to the simulator's own `simctl push` (no network, no account, no window), the banner and the
Lock Screen list photographed with `simctl io screenshot` into $OUT (default _captures/notices/push). It proves what the SYSTEM draws from the three parts
the app hands it (title the sender, subtitle the subject, body the mail's first words) for a plain alert. It does NOT prove the sender's emblem or the app
badge: those need the notification service extension (a communication notice), which apps/ios/project.yml does not yet have a target for.
    RIG_UDID=<hidden device> python3 checks/noticesphone-push.py          pushes and photographs; prints one line per picture
    under the rig: sh scripts/iphone-rig.sh <phone .app> -- sh -c 'RIG_UDID="$RIG_UDID" python3 checks/noticesphone-push.py'  (the rig exports RIG_UDID)
    python3 checks/noticesphone-push.py --selftest                         builds the payload and checks its three parts (no simulator)
Mail text comes from journeys/lib/fixture.py (msg-01), never typed here."""
import json, os, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.fixture import MSG  # noqa: E402
BUNDLE = "io.nexus.whoosh"        # apps/ios/project.yml PRODUCT_BUNDLE_IDENTIFIER
MAIL = MSG["msg-01"]


def payload(m=MAIL):
    return {"aps": {"alert": {"title": m["sender"], "subtitle": m["subject"], "body": m["preview"]}, "interruption-level": "time-sensitive", "thread-id": m["account"], "mutable-content": 1},
            # the signal the extension reads (PushPayload.parse): which account, which message. With it the extension asks its lookup for the mail;
            # while the lookup answers "not available" (ExtensionWiring.swift AppGroupMailLookup) the notice stays this plain alert, with no emblem.
            "whoosh": {"v": 1, "account": m["account"], "message": "msg-01"},
            "Simulator Target Bundle": BUNDLE}


DOOR, AUTH = "iphone-notices.test-provisional", "iphone-notices.auth"
AUTH_WAIT_S = 6.0


def judge_auth(read, click, sleep=time.sleep, wait=AUTH_WAIT_S):
    """Clicks the test door (provisional permission: no question to a person), then reads the `auth` row until the system has answered, at most `wait` seconds.
    Returns (status, why): status is "provisional" or "authorized" when a push can be delivered; else why says what was read."""
    if not click():
        return None, "the door %s is not served: this is not a test copy, or the part's door is missing" % DOOR
    end, got = time.monotonic() + wait, None
    while time.monotonic() < end:
        rows = read()
        got = rows[0].get("auth") if rows else None
        if got in ("provisional", "authorized", "denied"):
            break
        sleep(0.2)
    if got in ("provisional", "authorized"):
        return got, ""
    return None, "the app's notification permission reads %r (row %s) after the door was clicked" % (got, AUTH)


def run(udid, out, ctl=None):
    os.makedirs(out, exist_ok=True)
    if ctl is not None:
        status, why = judge_auth(lambda: ctl.rows(AUTH), lambda: soft_click(ctl))
        if status is None:
            return [("permission", "unjudged", why)]
    with tempfile.NamedTemporaryFile("w", suffix=".apns", delete=False) as f:
        json.dump(payload(), f)
    p = subprocess.run(["xcrun", "simctl", "push", udid, BUNDLE, f.name], capture_output=True, text=True)
    if p.returncode:
        why = p.stderr.strip()
        if "not authorized" in why.lower():
            why = ("the app has no notification permission on this device (UNErrorDomain 2003); the permission door did not give it. simulator said: " + why)
        return [("push", "unjudged", why)]
    res = []
    time.sleep(8.0)
    png = os.path.join(out, "push-lock-list.png")
    s = subprocess.run(["xcrun", "simctl", "io", udid, "screenshot", png], capture_output=True, text=True)
    res.append(("lock-list", "taken" if s.returncode == 0 else "unjudged", png if s.returncode == 0 else s.stderr.strip()))
    # a provisional permission delivers quietly (the list and the Notification Centre); a banner needs the person's own yes
    res.append(("banner", "unjudged", "not judged: a banner needs the person's own yes (provisional permission delivers quietly, with no banner)"))
    return res


def soft_click(ctl):
    try:
        ctl.click(DOOR)
        return True
    except Exception:
        return False


def self_cases(payload, judge_auth, mail):
    """The self-test's four cases on the given functions (this file's own, or a broken copy's): [(id, passed, detail)]."""
    a = payload()["aps"]["alert"]
    parts = (a["title"], a["subtitle"], a["body"]) == (mail["sender"], mail["subject"], mail["preview"]) and bool(a["body"]) and a["subtitle"] != a["body"]
    # the permission step on a model: a door that answers provisional is judged; a status that stays undetermined, or a missing door, is not
    yes = judge_auth(lambda: [{"auth": "provisional"}], lambda: True, lambda s: None, 1)[0] == "provisional"
    stuck = judge_auth(lambda: [{"auth": "undetermined"}], lambda: True, lambda s: None, 0.05)
    nodoor = judge_auth(lambda: [], lambda: False, lambda s: None, 0.05)
    return [("P1 payload-parts", parts, "payload parts: %r" % (a,)),
            ("P2 provisional-judged", yes, "provisional judged %s" % yes),
            ("P3 undetermined-not-judged", stuck[0] is None and "'undetermined'" in stuck[1], "undetermined -> %r" % (stuck,)),
            ("P4 no-door-not-judged", nodoor[0] is None and "not served" in nodoor[1], "no door -> %r" % (nodoor,))]


# J3 (the lead, 30 Nov): the self-test's broken copies, each a change of THIS file's text (loaded apart, never written), and the case it turns red
BROKEN = {
    "subtitle-is-the-body": ("P1 payload-parts", '"subtitle": m["subject"]', '"subtitle": m["preview"]'),
    "title-is-the-account": ("P1 payload-parts", '"title": m["sender"]', '"title": m["account"]'),
    "provisional-refused": ("P2 provisional-judged", '    if got in ("provisional", "authorized"):\n        return got, ""',
                            '    if got in ("authorized",):\n        return got, ""'),
    "undetermined-taken": ("P3 undetermined-not-judged", '    if got in ("provisional", "authorized"):\n        return got, ""',
                           '    if got in ("provisional", "authorized", "undetermined"):\n        return got, ""'),
    "door-unasked": ("P4 no-door-not-judged", "    if not click():\n", "    if not click() and False:\n"),
}


def broken(name):
    """This file's functions with one broken copy's change, loaded under this file's path (a module of its own, nothing on disk changed)."""
    _, old, new = BROKEN[name]
    head, sep, tail = open(os.path.abspath(__file__), encoding="utf-8").read().partition("\nBROKEN = {")   # the code above this table only
    if head.count(old) != 1:
        raise RuntimeError("selftest bug: broken copy %s: its text is not once in this file's code" % name)
    ns = {"__name__": "noticesphone_push_broken", "__file__": os.path.abspath(__file__)}
    exec(compile(head.replace(old, new) + sep + tail, os.path.abspath(__file__), "exec"), ns)
    return ns["payload"], ns["judge_auth"], ns["MAIL"]


def main():
    if "--selftest" in sys.argv:
        rows = self_cases(payload, judge_auth, MAIL)
        for cid, ok, why in rows:
            print("%-5s %s: %s" % ("PASS" if ok else "FAIL", cid, why[:200]))
        failed = sum(1 for r in rows if not r[1])
        n = len(rows)
        for name, (want, _, _) in BROKEN.items():
            got = {c: (ok, why) for c, ok, why in self_cases(*broken(name))}
            red = not got[want][0]
            n += 1
            failed += 0 if red else 1
            print("%-5s broken copy %s turns %s red (%s)%s" % ("PASS" if red else "FAIL", name, want, got[want][1][:140], "" if red else "  NOT RED"))
        print("%d checks, %d failed, 0 not judged" % (n, failed))
        return 1 if failed else 0
    udid = os.environ.get("RIG_UDID", "")
    if not udid:
        print("not judged: RIG_UDID (the hidden test iPhone) is not set")
        print("1 checks, 0 failed, 1 not judged")
        return 1
    ctl = None
    try:
        sys.path.insert(0, os.path.join(ROOT, "journeys"))
        from lib.ctl import Ctl
        ctl = Ctl().connect()
    except Exception as e:     # no socket: the permission cannot be given, so the push is not tried blind
        print("permission unjudged no control socket (WHOOSH_SOCKET_DIR): %s" % e)
        print("1 checks, 0 failed, 1 not judged")
        return 1
    res = run(udid, os.environ.get("OUT", os.path.join(ROOT, "_captures", "notices", "push")), ctl)
    for r in res:
        print("%s %s %s" % r)
    nj = sum(1 for r in res if r[1] == "unjudged")
    print("%d checks, 0 failed, %d not judged" % (len(res), nj))      # a picture taken is the proof; one that could not be taken is not judged, never green
    return 1 if nj else 0


if __name__ == "__main__":
    sys.exit(main())
