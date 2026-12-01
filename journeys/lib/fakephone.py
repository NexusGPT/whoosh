"""A stand-in for the iPhone app's control socket and for the Mac rig copy, for journeys/J7.py --selftest (no simulator runtime needed).

Ported from _captures/tests-j7/fakephone.py and cut to what J7 (J7.1 to J7.5, and P6.1 to P6.7 of docs/IPHONE-JOURNEYS.md) reads and does. It serves what docs/JOURNEYS.md J7, the design
fixture (docs/design/fixtures/mac-main-sample.json) and fixtures/tests-j7.json say the phone shows, so J7's own checks can be seen green on a model
of the right answer and red on one broken copy each. It proves the checks can fail; it proves nothing about the app.

A broken copy is `Phone.mut`:
    ("read", ("rows", ax) | ("core", path) | ("measure", ax) | ("uistate", ""), kind)   one read changed; kind: "empty" | "dropfirst" | "dup" | "change" | "dec" | "allids" | dict (row appended)
    ("act", (verb, key))                                                               one action answers ok and does nothing; key as in `Server.handle`
    ("flag", name)                                                                     a named behaviour of the model (`Phone.flag(name)` is asked where it applies)
Every read and act the model served is listed in `Phone.reads` / `Phone.acts` (a self-test can show what a broken copy touched).

`CopyServer` serves a journeys/lib/sharedserver.py stand-in copy (its --selftest model of one phone or Mac copy on one mail server) on the same
socket wire, so J7.5's shared-server mode (`drive_shared`) can run its own code against it.
"""
import json
import os
import re
import socket
import tempfile
import threading

from lib.fixture import FX, ROOT, const

T = json.load(open(os.path.join(ROOT, "fixtures", "tests-j7.json"), encoding="utf-8"))
ACC = {a["id"]: a for a in FX["accounts"]}
ARR = T["arrival"]
NOTE = "No push while your Mac sleeps"


# The notices part's rig (Sources/Features/NoticesPhone/NoticeRig.swift samples; weights: checks/noticesphone-check.py KINDS, screen 55's start values):
# kind -> (fixture mail, weight). A promotion posts no notice. Grant 46 (22 Nov): this stand-in answers the `iphone-notices.*` doors for J7's P6 steps.
NOTICE_KINDS = {"vip": ("msg-01", "breaks-through"), "needs_reply": ("msg-07", "breaks-through"), "primary": ("msg-08", "quiet-banner"),
                "updates": ("msg-04", "badge-only"), "promotions": ("msg-13", "nothing"), "sign_in_codes": ("msg-09", "breaks-through")}
NOTICE_ACTS = {"sign_in_codes": ["copy"]}                    # every other posted kind: reply, done, snooze (screen 66)
MSGS = {x["id"]: x for x in FX["messages"]}

SNOOZE_LINES = ("tomorrow", "next-week")   # SnoozeChoice ids the sheet serves (SnoozeRequest.swift); later-today and weekend depend on the hour


class Phone:
    def __init__(self):
        self.mut = None
        self.reads, self.acts = [], []
        self.speech = ""
        self.reset()

    def flag(self, name):
        return self.mut == ("flag", name)

    def reset(self):
        self.undo_s = const("UNDO_SEND_DEFAULT_S")
        self.surface, self.cur, self.thread_from = "iphone-inbox", None, "iphone-inbox"
        self.m = {x["id"]: dict(x, archived=False, snoozed=False, read=not x["unread"], fetched=True) for x in FX["messages"]}
        self.order = [x["id"] for x in FX["messages"]]
        self.m[ARR["id"]] = dict(id=ARR["id"], account=ARR["account"], sender=ARR["sender"], subject=ARR["subject"], unread=True,
                                 archived=False, snoozed=False, read=False, fetched=False)
        self.undone = set()
        self.delivered, self.undo, self.toast, self.failure = False, [], False, None
        self.clip, self.offline, self.pill_copied = None, False, False
        self.outbox, self.clock, self.body_dictated, self.model = [], 0, "", "ready"
        self.mic = "idle"
        self.sheet = None                      # the Snooze sheet's row while it is open (root round 14)                      # the reply's microphone (root round 12): idle, downloading, listening, text
        self.sent_text = None
        self.speech = ""
        self.hidden = set()                    # rows a swipe hid without the core holding the change (the flags "archive-hides-only", "snooze-hides-only")
        self.notices, self.copied, self.notice_reply, self.notice_outbox, self.focus = [], None, None, [], []   # the notices part (P6)

    # ---------- derived
    def visible(self):
        return [i for i in self.order if i not in self.hidden and not self.m[i]["archived"] and not self.m[i]["snoozed"]]

    def out_state(self, e):
        if e["cancelled"]:
            return "cancelled"
        return "sent" if self.clock >= e["until"] else "undoable"

    # ---------- reads
    def rows(self, ax):
        m = self.m
        if ax == "iphone-inbox.list":
            shown = self.visible()
            if self.flag("archive-keeps-row"):             # the swiped row is still drawn, at the end of the list
                shown += [i for i in self.order if m[i]["archived"]]
            if self.flag("snooze-keeps-row"):
                shown += [i for i in self.order if m[i]["snoozed"]]
            return [dict(id=i, sender=m[i]["sender"], subject=m[i]["subject"], account=m[i]["account"], unread=not m[i]["read"],
                         mark_colour=ACC[m[i]["account"]]["colour"]) for i in shown]
        if ax == "iphone-inbox.undo":
            return [dict(text="Undo")] if self.toast else []
        if ax == "iphone-inbox.failure":
            return [dict(text=self.failure)] if self.failure else []
        if ax == "iphone-inbox.accounts":
            return [dict(id=a["id"], name=a["name"], address=a["address"], colour=a["colour"],
                         note=(NOTE if (a["provider"] in T["no_push_providers"] and not self.flag("no-push-silent")) or self.flag("every-account-noted") else ""))
                    for a in FX["accounts"]]
        if ax == "iphone-lock.notifications":
            return [dict(sender=ARR["sender"], subject=ARR["subject"], account=ACC[ARR["account"]]["name"])] if self.delivered else []
        if ax == "iphone-lock.notifications.actions":
            return [dict(title="Archive"), dict(title="Reply")] if self.delivered else []
        if ax.startswith("iphone-thread."):
            return self.thread_rows(ax)
        # root round 12: the reply screen (Sources/Features/ReplyPhone, ReplyPhoneProbe): its state row and dictation row while it is up, then on the thread
        # the send's cards and the capsule with Undo while the send waits
        if ax == "iphone-reply.state":
            if self.surface != "iphone-reply":
                return []
            acc = self.m[self.cur]["account"] if not self.flag("reply-from-other") else T["refused_account"]
            return [dict(surface=self.surface, phase="editing", text=self.body_dictated, ai_mark="", **{"from": ACC[acc]["address"]})]
        if ax == "iphone-reply.dictate":
            if self.surface != "iphone-reply":
                return []
            model = "downloading" if self.model == "missing-active" else ("missing" if self.model == "missing" else "ready")
            return [dict(state=self.mic, model=model, percent=30 if model == "downloading" else 0, dictated=self.body_dictated)]
        if ax == "iphone-reply.cards":
            return [dict(state="sent" if self.out_state(e) == "sent" else "waiting", text=e["text"]) for e in self.outbox if self.out_state(e) != "cancelled"]
        if ax == "iphone-reply.capsule":
            return [dict(undo="iphone-reply.capsule.undo", seconds=self.undo_s)] if any(self.out_state(e) == "undoable" for e in self.outbox) else []
        if ax == "iphone-swipe-row.snooze":
            return [dict(mail=self.visible()[self.sheet], lines=list(SNOOZE_LINES))] if self.sheet is not None and self.sheet < len(self.visible()) else []
        if ax == "mac-main.list":
            return [dict(id=i) for i in self.visible()]
        if ax.startswith("iphone-notices."):
            return self.notice_rows(ax[len("iphone-notices."):])
        return None

    def notice_rows(self, region):
        if region == "recorded":
            return [dict(id=n["id"], kind=n["kind"], weight=n["weight"], account_id=n["account"], action_ids=n["acts"], copy=n["copy"]) for n in self.notices]
        if region == "copied":
            return [dict(code=self.copied)] if self.copied else []
        if region == "reply":
            return [dict(notice=self.notice_reply[0], text=self.notice_reply[1])] if self.notice_reply else []
        if region == "outbox":
            return [dict(from_account=e["account"], from_address=ACC[e["account"]]["address"], body=e["body"], state="undoable") for e in self.notice_outbox]
        return None

    def arrive(self, kind):
        if kind not in NOTICE_KINDS:
            return False
        mid, weight = NOTICE_KINDS[kind]
        x = MSGS[mid]
        if (weight == "nothing" and not self.flag("promotion-posts")) or (self.focus and x["account"] not in self.focus and not self.flag("focus-ignored")):
            return True                                   # decided: no notice (a promotion; an account the Focus leaves out)
        if self.focus and self.flag("focus-blocks-all"):
            return True
        code = str(x.get("login_code", ""))
        self.notices.append(dict(id=mid, kind=kind, weight=weight, account=x["account"], acts=NOTICE_ACTS.get(kind, ["reply", "done", "snooze"]), copy=code))
        return True

    def notice_act(self, i, act):
        if i >= len(self.notices) or act not in self.notices[i]["acts"]:
            return False
        n = self.notices[i]
        if self.flag("notice-act-opens-app"):
            self.open(n["id"], "iphone-inbox")
        if act == "done":
            self.m[n["id"]]["archived"] = True
        elif act == "snooze":
            self.m[n["id"]]["snoozed"] = True
        elif act == "copy":
            self.copied = n["copy"]
        elif act == "reply":
            self.notice_reply = (i, "")
        return True

    def type(self, text):
        if self.notice_reply is None:
            return False
        self.notice_reply = (self.notice_reply[0], self.notice_reply[1] + text)
        return True

    def thread_rows(self, ax):
        m = self.m[self.cur]
        if ax == "iphone-thread.subject":
            return [dict(subject=m["subject"])]
        if ax == "iphone-thread.code-pill":
            if self.cur != ARR["id"]:
                return []
            return [dict(code=ARR["code"], text=("Copied" if self.pill_copied else "Copy " + ARR["code"]), clipboard=("000000" if self.flag("wrong-clipboard") else self.clip))]
        if ax == "iphone-thread.body":
            return [dict(text="Not downloaded yet" if self.offline else "Your code is " + ARR["code"])]
        return None

    def core(self, path):
        p = [x for x in re.split(r"[/.]", path) if x]
        if p[0] == "message":
            x = self.m[p[1]]
            return {"archived": x["archived"], "read": x["read"], "snoozed": x["snoozed"], "account": x["account"], "fetched": x["fetched"]}[p[2]]
        if p[:2] == ["undo_entry", "count"]:
            return len(self.undo)
        if p[0] == "outbox_entry":
            return self.out_state(self.outbox[int(p[1])])
        raise KeyError(path)

    # ---------- acts
    def click(self, ax):
        # Root round 14: the swipes part's acts (SwipesPhoneFeature.swift:41): `.swipe.right-short` is Done (the archive), `.swipe.left-short` opens the
        # Snooze sheet and a line of it snoozes the row. The inbox's old test doors `.swipe-archive` and `.swipe-snooze` are gone: nothing to click.
        m = re.match(r"iphone-inbox\.list\.row\.(\d+)(?:\.swipe\.(right-short|left-short))?$", ax)
        v = self.visible()
        line = re.match(r"iphone-swipe-row\.snooze\.([a-z-]+)$", ax)
        if line:
            if self.sheet is None or line.group(1) not in SNOOZE_LINES:
                return False
            i, self.sheet = self.sheet, None
            return self.swipe_act(i, v, "snooze")
        if m:
            i = int(m.group(1))
            if i >= len(v):
                return False
            if not m.group(2):
                return self.open(v[i], "iphone-inbox")
            if m.group(2) == "left-short":
                self.sheet = i
                return True
            return self.swipe_act(i, v, "archive")
        return self.click_other(ax)

    def swipe_act(self, i, v, what):
        if i >= len(v):
            return False
        x = self.m[v[i]]
        if x["account"] == T["refused_account"]:
            self.failure = ACC[x["account"]]["name"] + " needs you to sign in again"
            if self.flag("refused-drops-row"):
                self.hidden.add(x["id"])
            return True
        if self.flag("snooze-takes-row-above") and what == "snooze" and i > 0:
            self.hidden.add(v[i - 1])
        if not self.flag(what + "-hides-only"):
            x["archived" if what == "archive" else "snoozed"] = True
        else:
            self.hidden.add(x["id"])
        self.undo.append(x["id"])
        self.toast = True
        return True

    def click_other(self, ax):
        arr = re.match(r"iphone-notices\.stage\.arrive\.([a-z_]+)$", ax)
        if arr:
            return self.arrive(arr.group(1))
        act = re.match(r"iphone-notices\.recorded\.(\d+)\.action\.([a-z]+)$", ax)
        if act:
            return self.notice_act(int(act.group(1)), act.group(2))
        if ax == "iphone-notices.reply.send":
            if self.notice_reply is None:
                return False
            n = self.notices[self.notice_reply[0]]
            acc = T["refused_account"] if self.flag("notice-reply-other-account") else n["account"]
            body = "" if self.flag("notice-reply-loses-words") else self.notice_reply[1]
            self.notice_outbox.append(dict(account=acc, body=body))
            self.notice_reply = None
            return True
        if ax == "iphone-thread.back":
            self.surface = self.thread_from
            return True
        if ax == "iphone-thread.code-pill":
            self.pill_copied, self.clip = True, ARR["code"]
            self.m[ARR["id"]]["read"] = True
            return True
        if ax == "iphone-thread.reload":
            return True
        if ax == "iphone-thread.reply":
            self.surface, self.body_dictated, self.mic = "iphone-reply", "", "idle"
            return True
        if ax == "iphone-reply.key.tools.1":           # the reply's microphone
            if self.model == "missing":
                self.model, self.mic = "missing-active", "downloading"   # the first tap with the model missing starts its download
            elif self.model == "ready":
                self.mic = "listening"
            return True
        if ax == "iphone-reply.dictate.stop":
            if self.speech and self.mic == "listening" and not self.flag("dictation-lost"):
                self.body_dictated = (self.body_dictated + " " + self.speech).strip()
            self.mic = "text"
            return True
        if ax == "iphone-reply.key.act":                # Send: back to the thread, the send waits in its window (the words, a blank line, the signature)
            if self.surface != "iphone-reply":
                return False
            sig = "" if self.flag("no-signature") else FX["open_thread"]["quick_reply"]["signature"]
            text = self.body_dictated + ("\n\n" + sig if sig else "")
            self.outbox.append(dict(until=self.clock + self.undo_s, cancelled=False, text=text))
            self.sent_text, self.surface = self.body_dictated, "iphone-thread"
            return True
        return False

    def open(self, mid, came_from):
        self.cur, self.surface, self.thread_from = mid, "iphone-thread", came_from
        x = self.m[mid]
        x["read"] = True
        if mid == ARR["id"]:
            x["fetched"] = True
        return True

    def fixture(self, args):
        a = args[0]
        if a == "reset":
            self.reset()
            return True
        if a == "deliver":
            if args[1] != ARR["id"]:
                return True
            self.delivered = True
            self.m[ARR["id"]]["fetched"] = True
            if ARR["id"] not in self.order:
                self.order.insert(0, ARR["id"])
            return True
        if a == "notification-tap" and len(args) > 1 and args[1] != ARR["id"]:   # a notice's tap on any stored mail opens it (PhoneRouter.notificationTapped)
            return self.open(args[1], "iphone-inbox") if args[1] in self.m else False
        if a == "notification-tap":
            return self.open(ARR["id"], "iphone-inbox") if self.delivered else False
        if a == "offline":
            self.offline = args[1] == "on"
            return True
        if a == "speech-model":
            self.model = args[1]
            return True
        if a == "intent" and len(args) > 2 and args[1] == "focus":   # IntentsPhoneRig: `fixture intent focus <ids,..>|off`
            self.focus = [] if args[2] == "off" else args[2].split(",")
            return True
        if a == "speak":
            self.speech = args[1]
            if self.model == "missing-active":         # the download landed while the words were being prepared, and the session listens
                self.model, self.mic = "ready", "listening"
            return True
        return False

    def clock_adv(self, s):
        self.clock += s
        return True

    def uistate(self):
        return {"surface": self.surface}


class Server:
    """The control socket of one copy: the phone (mac=False) or the Mac rig copy (mac=True, rows only)."""

    def __init__(self, phone, mac=False):
        self.p, self.mac = phone, mac
        self.dir = tempfile.mkdtemp(prefix="fakephone")
        self.path = os.path.join(self.dir, "whoosh.sock")
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(self.path)
        self.sock.listen(4)
        self.alive = True
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        while self.alive:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(c,), daemon=True).start()

    def serve(self, c):
        buf = b""
        while True:
            try:
                d = c.recv(65536)
            except OSError:
                return
            if not d:
                return
            buf += d
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    rep = self.handle(json.loads(line))
                    c.sendall((json.dumps(rep) + "\n").encode())
                except OSError:
                    return

    def perturb(self, key, val):
        mu = self.p.mut
        if not mu or mu[0] != "read" or mu[1] != key:
            return val
        kind = mu[2]
        if isinstance(val, list) and isinstance(kind, dict):
            return val + [kind]
        if isinstance(val, list) and kind == "allids":
            return val + [dict(id=i) for i in self.p.m]
        if isinstance(val, list):
            if kind == "empty":
                return []
            if kind == "dropfirst":
                return val[1:]
            if kind == "dup":
                return val + val[:1]
            out = []
            for r in val:
                r = dict(r)
                for k, v in r.items():
                    r[k] = (v + "X") if isinstance(v, str) else (not v) if isinstance(v, bool) else (v + 1) if isinstance(v, (int, float)) else ([] if isinstance(v, list) else v)
                out.append(r)
            return out
        if isinstance(val, bool):
            return not val
        if isinstance(val, (int, float)):
            return val * 1000 + 1 if kind != "dec" else val - 1
        if isinstance(val, str):
            return val + "X"
        return "X"

    def handle(self, req):
        v, a, p = req["verb"], req.get("args", []), self.p
        ok = lambda **kw: dict(ok=True, **kw)
        err = lambda w: dict(ok=False, error=w)
        try:
            if v in ("click", "key", "type", "fixture", "clock") and not self.mac:
                key = (v, a[0] if v != "fixture" else a[0] + ":" + (a[1] if len(a) > 1 else ""))
                p.acts.append(key)
                if p.mut and p.mut[0] == "act" and p.mut[1] == key:
                    return ok()
                if v == "click":
                    return ok() if p.click(a[0]) else err("nothing at " + a[0])
                if v == "fixture":
                    return ok() if p.fixture(a) else err("reserved")
                if v == "clock":
                    return ok() if p.clock_adv(float(a[1])) else err("no")
                if v == "type":
                    return ok() if p.type(a[0]) else err("no taker for typed words")
                return err("no input")
            if v == "rows":
                r = p.rows(a[0])
                if r is None:
                    return err("no rows at " + a[0])
                p.reads.append(("rows", a[0]))
                return ok(rows=self.perturb(("rows", a[0]), r))
            if v == "uistate" and not self.mac:
                p.reads.append(("uistate", ""))
                s = p.uistate()
                if p.mut and p.mut[:2] == ("read", ("uistate", "")):
                    s = dict(s, surface=s["surface"] + "X")
                return ok(state=s)
            if v == "measure" and not self.mac and a[0].startswith("iphone-root.page."):   # root round 16s: the page mark of the screen on top, drawn at once
                if a[0] == "iphone-root.page." + p.uistate().get("surface", ""):
                    return ok(frame={"x": 0.0, "y": 0.0, "w": 402.0, "h": 874.0})
                return dict(ok=False, error="measure ('%s',): no measurement at %s" % (a[0], a[0]))
            if v == "measure" and not self.mac:
                p.reads.append(("measure", a[0]))
                ms = 2000
                if p.mut and p.mut[:2] == ("read", ("measure", a[0])):
                    ms = 10 ** 7
                return ok(ms=ms)
            if v == "core" and not self.mac:
                val = p.core(a[1])
                p.reads.append(("core", a[1]))
                return ok(value=self.perturb(("core", a[1]), val))
        except (KeyError, IndexError, ValueError) as e:
            return err("unknown: %s" % e)
        return err("verb " + v)

    def close(self):
        self.alive = False
        self.sock.close()


class CopyServer(Server):
    """The same wire over a sharedserver.py stand-in copy (an object with click, type, key, uistate, rows; raising lib.ctl.Unreadable when the app refuses)."""

    def __init__(self, copy):
        self.copy = copy
        Server.__init__(self, None)

    def handle(self, req):
        from lib.ctl import Unreadable
        v, a, c = req["verb"], req.get("args", []), self.copy
        try:
            if v == "rows":
                return dict(ok=True, rows=c.rows(a[0]))
            if v == "uistate":
                return dict(ok=True, state=c.uistate())
            if v in ("click", "type", "key"):
                getattr(c, v)(a[0])
                return dict(ok=True)
            if v == "measure" and hasattr(c, "measure"):   # root round 16q: the drive waits for a pushed page's mark (journeys/lib/pagedrawn.py)
                return dict(ok=True, **c.measure(a[0]))
            if v == "core" and hasattr(c, "core") and a[:1] == ["state"]:   # the drive's evidence line reads the Mac's Sent folder
                return dict(ok=True, value=c.core(a[1]))
        except Unreadable as e:
            return dict(ok=False, error=str(e))
        return dict(ok=False, error="verb " + v)
