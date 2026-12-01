"""Control socket client. Standard library only.

Wire contract (planned verbs; docs/CONTROL-SOCKET.md replaces this once it exists
in the repo, and only this file then changes):
  socket   : $WHOOSH_SOCKET_DIR/whoosh.sock, a Unix stream socket
  request  : one JSON line  {"verb": "<verb>", "args": [...]}
  reply    : one JSON line  {"ok": true, ...} or {"ok": false, "error": "<words>"}
  actions  : type <text> | key <chord> | click <ax-id>
  asserts  : rows <ax-id> | uistate | winframes | measure <ax-id> | core state <path>
  capture  : capture shot <name>
Reply fields the journeys read (one place to adapt):
  rows     -> {"rows": [{"ax","sender","subject","account","unread","pinned","chips"}]}
  uistate  -> {"state": {"surface","tab","counts","focus","overlay","theme", ...}}
  measure  -> {"ms": <number>} or {"frame": {"x","y","w","h"}}
  core     -> {"value": <any>}
"""
import json
import os
import re
import socket
import sys
import time

TIMEOUT_S = 5.0
# unit FL2 (the lead's ruling, 30 Nov): a request that timed out leaves ONE reply owed. Before the next request is sent, the owed reply is read
# and dropped, waiting at most OWED_WAIT_S; when it does not come, the next request is refused (Unreadable naming the request still
# unanswered) and nothing is sent. The size: twelve times the request's own limit. A reply late by more than a minute is a hung main thread
# (the first timeout already takes a stack sample, _hang), not a slow answer; a minute bounds what any one later request pays for it, and a
# check that waits longer for the app (checks/phoneframe-check.py's guard, 300 s) asks again, each ask waiting up to this limit.
OWED_WAIT_S = 60.0
# unit S8.11: a click on a list line returns once the inbox's asked open has run (its state row's `open_pending` empty), 2 s at most
OPEN_WAIT_S, OPEN_NAP_S = 2.0, 0.02
_LINE = re.compile(r"iphone-inbox\.list\.row\.\d+$")   # the line itself: never its swipe, press or menu doors, never a Mac id
try:
    from . import shotwait
except ImportError:   # run as a script (`python3 journeys/lib/ctl.py --selftest`): the folder itself is on the path
    import shotwait


class CouldNotDrive(Exception):
    """No socket, or it refused: nothing can be judged."""


class Unreadable(Exception):
    """One read or action failed: the check that needed it is not judged."""


class Ctl:
    def __init__(self, sock_dir=None):
        self.dir = sock_dir if sock_dir is not None else os.environ.get("WHOOSH_SOCKET_DIR", "")
        self.path = os.path.join(self.dir, "whoosh.sock") if self.dir else ""
        self.sock = None
        self.buf = b""
        self.owed = None   # FL2: the request whose reply has not come yet (it timed out), else None

    def connect(self):
        if not self.dir:
            raise CouldNotDrive("WHOOSH_SOCKET_DIR is not set")
        if not os.path.exists(self.path):
            raise CouldNotDrive("no socket at %s (the app is not running)" % self.path)
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(TIMEOUT_S)
        try:
            s.connect(self.path)
        except OSError as e:
            s.close()
            raise CouldNotDrive("socket %s refused: %s" % (self.path, e))
        self.sock = s
        self.buf, self.owed = b"", None
        return self

    def send(self, verb, *args):
        """One request, one reply. Raises Unreadable on timeout, bad JSON or ok:false. FL2: a reply still owed to an earlier request that timed
        out is read and dropped first (OWED_WAIT_S at most); not come: this request is refused, nothing is sent. A reply is never handed to a
        request that did not ask for it."""
        if self.sock is None:
            raise Unreadable("not connected")
        if self.owed is not None:
            self._settle(verb, args)
        line = (json.dumps({"verb": verb, "args": list(args)}) + "\n").encode()
        sent = False
        try:
            self.sock.settimeout(shotwait.timeout_for(verb, args, TIMEOUT_S))   # a shot may wait for motion and the page (journeys/lib/shotwait.py)
            self.sock.sendall(line)
            sent = True
            reply = json.loads(self._readline().decode())
            self.sock.settimeout(TIMEOUT_S)
        except (OSError, ValueError) as e:
            if sent and isinstance(e, socket.timeout):
                self.owed = "%s %s" % (verb, args)   # its reply comes when the app is free: read and dropped before the next request
            raise Unreadable("%s %s: %s" % (verb, args, e) + _hang(e, verb, args))
        if not isinstance(reply, dict) or reply.get("ok") is not True:
            err = reply.get("error") if isinstance(reply, dict) else reply
            raise Unreadable("%s %s: %s" % (verb, args, err))
        return reply

    def _settle(self, verb, args):
        """FL2: read and drop the reply owed to the request that timed out, waiting OWED_WAIT_S at most; else refuse `verb` (nothing sent)."""
        try:
            self.sock.settimeout(OWED_WAIT_S)
            self._readline()
            self.owed = None
        except socket.timeout:
            raise Unreadable("%s %s: not sent: the reply to %s is still owed after %.0f s" % (verb, args, self.owed, OWED_WAIT_S))
        except OSError as e:
            raise Unreadable("%s %s: not sent: the reply to %s could not be read (%s)" % (verb, args, self.owed, e))
        finally:
            try:
                self.sock.settimeout(TIMEOUT_S)
            except OSError:
                pass

    def _readline(self):
        while b"\n" not in self.buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise OSError("socket closed")
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return line

    def close(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None
        self.buf, self.owed = b"", None

    # actions
    def type(self, text):
        return self.send("type", text)

    def key(self, chord):
        return self.send("key", chord)

    def click(self, ax):
        reply = self.send("click", ax)
        if _LINE.match(str(ax)):
            self._open_ran(ax)
        return reply

    def _open_ran(self, ax):
        """Unit S8.11: the tap opens its mail a main turn after the click (InboxPhoneOpenAsk); this returns once the state row reads no
        mail asked. No row (a build before S8.5) or a refused read: at once, the case's own read judges. Past OPEN_WAIT_S: a note, then back."""
        end = time.monotonic() + OPEN_WAIT_S
        while True:
            try:
                rows = self.rows("iphone-inbox.state")
            except Unreadable:
                return
            if not rows or not rows[0].get("open_pending"):
                return
            if time.monotonic() >= end:
                print("note: click %s returned with open_pending %r still set after %.1f s (unit S8.11)" % (ax, rows[0].get("open_pending"), OPEN_WAIT_S))
                return
            time.sleep(OPEN_NAP_S)

    # assertions
    def rows(self, ax):
        return self.send("rows", ax).get("rows", [])

    def uistate(self):
        return self.send("uistate").get("state", {})

    def winframes(self):
        return self.send("winframes").get("frames", [])

    def measure(self, ax):
        return self.send("measure", ax)

    def core(self, path):
        return self.send("core", "state", path).get("value")

    def shot(self, name):
        return self.send("capture", "shot", name)


def click_now(c, ax):
    """Unit S8.11: a click that returns at its reply, with no read after it (duopanes-o1: the commit is the first read, P10.3). The checks'
    press wrapper is skipped too (openmail_waits.install_waits: its wait before, its log, its reads after); a stand-in that is no Ctl clicks
    through its own click under that wrapper."""
    return c.send("click", ax) if isinstance(c, Ctl) else (getattr(c, "_raw_click", None) or c.click)(ax)


def _hang(e, verb, args):
    """The first read of a launch that times out takes one stack sample of the app (checks/iphone/lib/hangsample.py); the words name it."""
    if not isinstance(e, socket.timeout):
        return ""
    try:
        here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        sys.path.insert(0, os.path.join(here, "checks", "iphone", "lib"))
        import hangsample
        path = hangsample.on_timeout(verb, args)
    except Exception as err:   # the sample never costs the check its own error
        return " (no stack sample: %s)" % err
    return " (stack sample: %s)" % path if path else ""


# ---- FL2's self-test: a stand-in server on a unix socket, python only, no app. `python3 journeys/lib/ctl.py --selftest`
def selftest():
    """Cases: (1) a request answered late is dropped and the next request reads its own reply; (2) the broken copy (no drain) hands the late
    reply to the next request, and the case sees it; (3) an app that never answers: the next request is refused at OWED_WAIT_S and is never
    sent; (4) a request with nothing owed reads its own reply. The limits are made small for the run (TIMEOUT_S 0.3 s, OWED_WAIT_S 1 s)."""
    import tempfile
    import threading
    global TIMEOUT_S, OWED_WAIT_S, _hang
    saved = (TIMEOUT_S, OWED_WAIT_S, _hang)
    TIMEOUT_S, OWED_WAIT_S = 0.3, 1.0
    _hang = lambda e, verb, args: ""   # never sample a real app from the self-test
    base = tempfile.mkdtemp(prefix="ctl-fl2-")   # a short path: a unix socket's path is at most 104 bytes on macOS

    class Server(threading.Thread):
        """Answers each request line: `late` after LATE_S, `never` not at all, anything else at once, with the verb and its first word."""
        LATE_S = 0.6

        def __init__(self, path):
            super().__init__(daemon=True)
            self.srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.srv.bind(path)
            self.srv.listen(1)
            self.got = []

        def run(self):
            conn, _ = self.srv.accept()
            buf = b""
            while True:
                chunk = conn.recv(65536)
                if not chunk:
                    return
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    req = json.loads(line.decode())
                    self.got.append(req["verb"])
                    if req["verb"] == "never":
                        continue
                    if req["verb"] == "late":
                        time.sleep(self.LATE_S)
                    try:
                        conn.sendall((json.dumps({"ok": True, "for": req["verb"], "arg": (req["args"] or [""])[0]}) + "\n").encode())
                    except OSError:   # the client closed first (a case ended): the stand-in stops
                        return

    def client(name):
        d = os.path.join(base, name)
        os.makedirs(d)
        srv = Server(os.path.join(d, "whoosh.sock"))
        srv.start()
        return Ctl(d).connect(), srv

    results = []

    def case(name, fn):
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, "%s: %s" % (type(e).__name__, e)
        results.append(ok)
        print("%-4s %-34s %s" % ("PASS" if ok else "FAIL", name, detail))

    def late_dropped():
        c, srv = client("late")
        try:
            c.send("late", "a")
            return False, "the late request did not time out"
        except Unreadable as e:
            first = str(e)
        reply = c.send("echo", "b")
        c.close()
        return reply.get("for") == "echo" and reply.get("arg") == "b", "first: %s; the next request read %r (wanted its own: echo b)" % (first, reply)

    def broken_copy_seen():
        c, srv = client("broken")
        c._settle = lambda verb, args: None   # the broken copy: the owed reply not drained
        try:
            c.send("late", "a")
        except Unreadable:
            pass
        time.sleep(Server.LATE_S)   # the late reply has come by now
        reply = c.send("echo", "b")
        c.close()
        return reply.get("for") == "late", "without the drain the next request read %r: the late reply (seen)" % reply

    def never_refused():
        c, srv = client("never")
        try:
            c.send("never", "a")
            return False, "the unanswered request did not time out"
        except Unreadable:
            pass
        t0 = time.monotonic()
        try:
            c.send("echo", "b")
            return False, "the next request was answered while a reply was owed"
        except Unreadable as e:
            took, words = time.monotonic() - t0, str(e)
        time.sleep(0.1)
        c.close()
        sent = "echo" in srv.got
        ok = "still owed" in words and "never" in words and abs(took - OWED_WAIT_S) < 0.5 and not sent
        return ok, "refused after %.2f s (limit %.1f): %s; the server received %s" % (took, OWED_WAIT_S, words, srv.got)

    def plain():
        c, srv = client("plain")
        reply = c.send("echo", "x")
        c.close()
        return reply.get("for") == "echo" and reply.get("arg") == "x", "read %r" % reply

    try:
        case("late-reply-dropped", late_dropped)
        case("broken-copy-no-drain-seen", broken_copy_seen)
        case("never-answered-refused-at-limit", never_refused)
        case("nothing-owed-own-reply", plain)
    finally:
        TIMEOUT_S, OWED_WAIT_S, _hang = saved
        import shutil
        shutil.rmtree(base, ignore_errors=True)
    failed = sum(1 for r in results if not r)
    print("%d checks, %d failed" % (len(results), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print("usage: python3 journeys/lib/ctl.py --selftest")
    sys.exit(2)
