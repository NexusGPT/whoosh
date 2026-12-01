"""
iphone-seams, the driven half (IP-seams-same): one fixture mail, msg-01, reads the same on screens 9, 16, 20, 23 (the phone) and C1, O1 (the Duo).
Loaded by checks/seams/iphone-seams.py; never run alone.

Every expected value comes from the fixture the FixtureCore serves (docs/design/fixtures/mac-main-sample.json, WHOOSH_FIXTURE_PATH overrides),
never from the app's reply. ONE launch reads the screens of its space: the phone's (9, 16, 20, 23), the closed Duo's C1 (RIG_SPACE=466x678,
RIG_BAR_EDGE=trailing) or the opened Duo's O1 (RIG_SPACE=951x669). Each screen is judged against the fixture, so the six agree when the three
launches are green. A screen is read only once the frame is at rest on the screen's surface (`iphone-frame.state`: surface and foot_keys_of
the screen's, cover_moving and cover_closing False, the same twice 150 ms apart; the lead's ruling C8.1 of 25 Nov).

Values (each one cell per screen that shows it):
  subject   the mail's subject                                      9 list row, 20 result row, 23 thread subject, C1 list row, O1 list row and thread
  emblem    the mail's account mark: colour and icon                9, 16 (account row), 20, 23 (thread account), C1, O1
  label     the account mark's name (mark_label)                    9, 16, C1, O1
  unread    the mail is unread                                      9, 20, 23, C1, O1 (read once opened: 23, then 20; O1's pane and
            the list's line beside it, unread_beside)
  count     the unread count drawn: the tab's on 9, C1, O1 (the file's 23 plus the seeded flow mail kept in
            Primary: "31 unread"); on 16 the All inboxes count (the categories' sum, 228) and msg-01's account line ("6 unread")
"""
import json
import os
import re
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MSG = "msg-01"
WAIT_S = 8.0
SCREENS = {"phone": ["9", "16", "20", "23"], "C1": ["C1"], "O1": ["O1"]}
SPACE = {"466x678": "C1", "951x669": "O1"}


class NJ(Exception):
    """A value that could not be read: the cell is NOT JUDGED with this reason."""


def fixture():
    p = os.environ.get("WHOOSH_FIXTURE_PATH") or os.path.join(ROOT, "docs/design/fixtures/mac-main-sample.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


FLOW_LABEL, FLOW_FALLBACK = "needs-reply", "primary"   # FixtureFlow.swift:92 exampleLabelId, :102 exitFallback


def categories():
    """The categories whose figures make All inboxes (FixtureCore.swift:1271-1279): the Primary view and the built-in labels, i.e. the
    SPLIT_TABS_DEFAULT row of docs/CONSTANTS.md (read by contracts label_tabs.rs:186-197) less VIPs, a mailbox, not a label (label_tabs.rs:177)."""
    with open(os.path.join(ROOT, "docs/CONSTANTS.md"), encoding="utf-8") as f:
        row = next(l for l in f.read().splitlines() if l.lstrip().startswith("| SPLIT_TABS_DEFAULT |"))
    names = [n.strip() for n in row.split("|")[2].split(",") if n.strip()]
    return [n.lower().replace(" ", "-") for n in names if n != "VIPs"]


def seeded(fx):
    """{tab id: unread mails} of the flow example the launch seeds into the inbox (FixtureFlow.swift:120-141): each row unread, filed in
    Primary, then a `kept` row filed by the model under the example label and a `rejected` one sent to the label's fallback."""
    ids = {m["id"] for m in fx["messages"]}
    accs = {a["id"] for a in fx["accounts"]}
    out = {}
    for r in fx.get("flow_example") or []:
        if r["id"] in ids or r["account"] not in accs:
            continue
        ids.add(r["id"])
        tab = FLOW_LABEL if r.get("step") == "kept" else FLOW_FALLBACK
        out[tab] = out.get(tab, 0) + 1
    return out


def expected(fx=None):
    """The values every screen must show, from the fixture file read by the core's rules at launch. The tab and All inboxes counts hold the
    flow example's seeded mail; All inboxes is the sum of the categories' figures, never the file's typed 198 (FixtureCore.swift:1277-1279).
    `unread_opened`: the mail once opened is read on every screen (FixtureCore.swift:401-404 from ThreadPhoneState.swift:144; the real
    engine's OpenThread, actions_bridge.rs:101)."""
    fx = fx or fixture()
    m = next(x for x in fx["messages"] if x["id"] == MSG)
    a = next(x for x in fx["accounts"] if x["id"] == m["account"])
    tabs = {t["id"]: t["unread"] for t in fx["tabs"]}
    seed = seeded(fx)
    cur = fx.get("current_tab", m.get("tab", "primary"))
    return {"subject": m["subject"], "colour": a["colour"].upper(), "icon": a.get("icon_id"), "label": a["name"], "unread": bool(m["unread"]),
            "unread_opened": False, "count_tab": tabs[cur] + seed.get(cur, 0),
            "count_all": sum(tabs.get(c, 0) + seed.get(c, 0) for c in categories()), "count_account": a["unread"], "account": a["id"]}


# ---- driving --------------------------------------------------------------------------------------------------------------------------------

def wait(pred, secs=None):
    end = time.time() + (WAIT_S if secs is None else secs)
    while True:
        try:
            v = pred()
        except Exception:   # noqa: BLE001 - a read that fails while the screen moves: try again until the end
            v = None
        if v or time.time() > end:
            return v
        time.sleep(0.1)


def frame(c):
    r = c.rows("iphone-frame.state")
    return r[0] if r else {}


ARRIVED = ("surface", "foot_keys_of", "cover_moving", "cover_closing")
SAME_GAP_S = 0.15


def at_rest(f, surface):
    """The lead's ruling C8.1: the frame shows `surface`, the foot holds that screen's keys and no cover moves or closes."""
    return f.get("surface") == surface and f.get("foot_keys_of") == surface and f.get("cover_moving") is False and f.get("cover_closing") is False


def arrive(c, surface):
    """Wait until the frame is at rest on `surface` (at_rest), read twice in a row SAME_GAP_S apart with the same answer; NJ when it never is.
    `foot_handed` is not read: today it says a cover's card stands over the foot (PhoneFrameState.handFoot), False at rest."""
    t0 = time.time()

    def twice():
        a = frame(c)
        if not at_rest(a, surface):
            return False
        time.sleep(SAME_GAP_S)
        b = frame(c)
        return at_rest(b, surface) and [a.get(k) for k in ARRIVED] == [b.get(k) for k in ARRIVED]
    if not wait(twice):
        f = frame(c)
        raise NJ("never at rest on %s (surface %r, foot_keys_of %r, cover_moving %r, cover_closing %r, %.2f s waited)"
                 % (surface, f.get("surface"), f.get("foot_keys_of"), f.get("cover_moving"), f.get("cover_closing"), time.time() - t0))


def row(rows, key, val):
    for r in rows:
        if r.get(key) == val:
            return r
    raise NJ("no row with %s=%r among %d" % (key, val, len(rows)))


def first_int(text):
    m = re.search(r"\d+", text or "")
    if not m:
        raise NJ("no number in %r" % text)
    return int(m.group(0))


def take(out, screen, name, fn):
    try:
        out.setdefault(screen, {})[name] = fn()
    except NJ as e:
        out.setdefault(screen, {})[name] = NJ(str(e))
    except Exception as e:   # noqa: BLE001 - a refused act or read: the value is not judged, its reason kept
        out.setdefault(screen, {})[name] = NJ("%s: %s" % (type(e).__name__, str(e)[:160]))


def read_list(c, out, screen, exp):
    r = lambda: row(c.rows("iphone-inbox.list"), "id", MSG)
    take(out, screen, "subject", lambda: r()["subject"])
    take(out, screen, "emblem", lambda: (str(r()["mark_colour"]).upper(), r()["mark_icon"]))
    take(out, screen, "label", lambda: r()["mark_label"])
    take(out, screen, "unread", lambda: r()["unread"])
    take(out, screen, "count_tab", lambda: first_int((c.rows("iphone-inbox.title") or [{}])[0].get("line")))


def read_thread(c, out, screen):
    take(out, screen, "subject" if screen == "23" else "subject_open", lambda: (c.rows("iphone-thread.subject") or [{}])[0]["subject"])
    take(out, screen, "emblem" if screen == "23" else "emblem_open",
         lambda: (lambda a: (str(a["mark_colour"]).upper(), a["mark_icon"]))((c.rows("iphone-thread.account") or [{}])[0]))
    take(out, screen, "unread" if screen == "23" else "unread_open", lambda: (c.rows("iphone-thread.open") or [{}])[0]["unread"])


def marked(c, beside):
    """SM1 (the lead's device run on cca1bed9e, seams-o1.log lines 32-33): since unit O2.1 (a10ead3f8, 27 Nov) the open's mark read runs off the
    main thread and the screen's rows follow by the core's event after LIST_REFRESH_COALESCE_MS (ThreadPhoneOpenMark.swift, CoreChanges.swift).
    Wait by fact: the mark landed (`mark_read_landed_ms`), then the open mail (and, `beside`, its list line) agrees with the core's own read
    state of the mail (`read`); the cells are then judged against the fixture as before (never the core's word). SM2: the phone's 23 too.
    `no_mark_wait` on the driver is the self-test's broken copy: read at once, as before."""
    if getattr(c, "no_mark_wait", False):
        return
    op = lambda: (c.rows("iphone-thread.open") or [{}])[0]
    if not wait(lambda: float(op().get("mark_read_landed_ms", -1)) >= 0):
        o = op()
        raise NJ("the open's mark read of %s never landed (mark_read_asked_ms %r, mark_read_landed_ms %r, mark_read_running %r)"
                 % (MSG, o.get("mark_read_asked_ms"), o.get("mark_read_landed_ms"), o.get("mark_read_running")))
    wait(lambda: op().get("read") is not None and op().get("unread") == (not op()["read"])
         and (not beside or row(c.rows("iphone-inbox.list"), "id", MSG).get("unread") == (not op()["read"])))


def open_row(c):
    i = [r.get("id") for r in c.rows("iphone-inbox.list")].index(MSG)
    c.click("iphone-inbox.list.row.%d" % i)


def observe(c, which, exp):
    """{screen: {value: observed or NJ}} for the screens of this launch."""
    out = {}
    if which == "phone":
        try:
            arrive(c, "iphone-inbox")
        except NJ as e:
            return {s: {"arrive": NJ(str(e))} for s in SCREENS["phone"]}
        read_list(c, out, "9", exp)
        # 23: the mail opened from its row (read before the row's unread state can change by the open)
        try:
            open_row(c)
            arrive(c, "iphone-thread")
            marked(c, beside=False)   # SM2: the same wait by fact as the opened Duo's cells
            read_thread(c, out, "23")
            c.click("iphone-thread.back")
            arrive(c, "iphone-inbox")
        except Exception as e:   # noqa: BLE001
            out.setdefault("23", {})["arrive"] = NJ("could not open %s: %s" % (MSG, str(e)[:160]))
        # 16: Mailboxes, from the inbox's way-out key
        try:
            c.click("iphone-inbox.key.way-out")
            arrive(c, "iphone-mailboxes")
            acc = lambda: row(c.rows("iphone-mailboxes.accounts"), "id", exp["account"])
            take(out, "16", "emblem", lambda: (str(acc()["mark_colour"]).upper(), acc()["mark_icon"]))
            take(out, "16", "label", lambda: acc()["mark_label"])
            take(out, "16", "count_account", lambda: first_int(acc().get("line_tail")))
            take(out, "16", "count_all", lambda: row(c.rows("iphone-mailboxes.rows"), "key", "all-inboxes")["count"])
            c.click("iphone-mailboxes.all")   # the All inboxes line (MailboxesRow.ax) back to 9
            arrive(c, "iphone-inbox")
        except Exception as e:   # noqa: BLE001
            out.setdefault("16", {})["arrive"] = NJ("could not reach Mailboxes: %s" % str(e)[:160])
        # 20: the search for the mail's subject
        try:
            c.click("iphone-search.open")
            arrive(c, "iphone-search")
            c.type(exp["subject"])
            res = lambda: row(c.rows("iphone-search.results"), "id", MSG)
            if not wait(res):
                raise NJ("no result row for %s after typing its subject" % MSG)
            take(out, "20", "subject", lambda: res()["subject"])
            take(out, "20", "emblem", lambda: (str(res()["mark_colour"]).upper(), res()["mark_icon"]))
            take(out, "20", "unread", lambda: res()["unread"])
        except Exception as e:   # noqa: BLE001
            out.setdefault("20", {})["arrive"] = NJ("could not search: %s" % str(e)[:160])
        return out
    s = SCREENS[which][0]
    try:
        arrive(c, "iphone-inbox")
    except NJ as e:
        return {s: {"arrive": NJ(str(e))}}
    read_list(c, out, s, exp)
    if which == "O1":   # the opened Duo: the list and the mail side by side; the mail opened from its row
        try:
            open_row(c)
            if not wait(lambda: (c.rows("iphone-thread.open") or [{}])[0].get("message") == MSG):
                raise NJ("the open pane never shows %s" % MSG)
            marked(c, beside=True)
            read_thread(c, out, s)
            # C8.8: the list's line beside the open mail, read after the open: the same mail, so the same read state as the pane
            take(out, s, "unread_beside", lambda: row(c.rows("iphone-inbox.list"), "id", MSG)["unread"])
        except Exception as e:   # noqa: BLE001
            out[s]["subject_open"] = NJ("could not open %s beside the list: %s" % (MSG, str(e)[:160]))
    return out


# ---- judging ------------------------------------------------------------------------------------------------------------------------------

OPENED = {"23", "20"}   # the phone's walk reads these once msg-01 is open (23) or has been (20): by then the mail is read on every screen


def want(name, exp, screen=None):
    base = name.replace("_open", "")
    if base == "unread" and screen in OPENED or name in ("unread_open", "unread_beside"):   # read after the open: 23, 20, the pane and its list line
        return exp["unread_opened"]
    return {"subject": exp["subject"], "emblem": (exp["colour"], exp["icon"]), "label": exp["label"], "unread": exp["unread"],
            "count_tab": exp["count_tab"], "count_all": exp["count_all"], "count_account": exp["count_account"]}[base]


def judge(obs, exp, which):
    """[(cell id, verdict, detail)]: one cell per value per screen of this launch; a screen never reached gives one NOT JUDGED cell."""
    out = []
    for s in SCREENS[which]:
        vals = obs.get(s, {})
        if "arrive" in vals:
            out.append(("IP-seams-same.%s" % s, "NOT JUDGED", str(vals["arrive"])))
        for name, got in sorted(vals.items()):
            if name == "arrive":
                continue
            cid = "IP-seams-same.%s.%s" % (name, s)
            w = want(name, exp, s)
            if isinstance(got, NJ):
                out.append((cid, "NOT JUDGED", str(got)))
            elif got == w:
                out.append((cid, "PASS", "%r as the fixture" % (w,)))
            else:
                out.append((cid, "FAIL", "screen %s shows %r, the fixture %r" % (s, got, w)))
    return out


def oracle(exp, which):
    """What a correct app shows: the observation the judge must pass."""
    em = (exp["colour"], exp["icon"])
    row_ = {"subject": exp["subject"], "emblem": em, "label": exp["label"], "unread": exp["unread"], "count_tab": exp["count_tab"]}
    if which == "phone":
        return {"9": dict(row_), "23": {"subject": exp["subject"], "emblem": em, "unread": exp["unread_opened"]},
                "16": {"emblem": em, "label": exp["label"], "count_account": exp["count_account"], "count_all": exp["count_all"]},
                "20": {"subject": exp["subject"], "emblem": em, "unread": exp["unread_opened"]}}
    if which == "C1":
        return {"C1": dict(row_)}
    return {"O1": dict(row_, subject_open=exp["subject"], emblem_open=em, unread_open=exp["unread_opened"], unread_beside=exp["unread_opened"])}


def _set(obs, s, k, v):
    o = json.loads(json.dumps(obs, default=list))
    o = {sk: {vk: (tuple(vv) if vk.startswith("emblem") else vv) for vk, vv in sv.items()} for sk, sv in o.items()}
    o[s][k] = v(o[s][k]) if callable(v) else v
    return o


# name: (launch, what it breaks, the cell that must go red, fn(obs, exp) -> the broken observation)
MUTANTS = {
    "count-16-other-source": ("phone", "the All inboxes count on 16 read from the tab's unread", "IP-seams-same.count_all.16",
                              lambda o, e: _set(o, "16", "count_all", e["count_tab"])),
    "subject-cut-20": ("phone", "the result row on 20 cuts the subject", "IP-seams-same.subject.20", lambda o, e: _set(o, "20", "subject", lambda v: v[:20])),
    "emblem-colour-23": ("phone", "the open mail's emblem on 23 takes another account's colour", "IP-seams-same.emblem.23",
                         lambda o, e: _set(o, "23", "emblem", lambda v: ("#2F6FED", v[1]))),
    "emblem-letter-C1": ("C1", "the closed Duo's row draws a letter in place of the icon", "IP-seams-same.emblem.C1",
                         lambda o, e: _set(o, "C1", "emblem", lambda v: (v[0], "provider-default"))),
    "label-16": ("phone", "the account row on 16 names the provider in place of the account", "IP-seams-same.label.16",
                 lambda o, e: _set(o, "16", "label", "Fastmail")),
    "unread-kept-O1": ("O1", "the open pane on O1 still says unread after its open marked the mail read", "IP-seams-same.unread_open.O1",
                       lambda o, e: _set(o, "O1", "unread_open", True)),
    "unread-beside-O1": ("O1", "the list's line beside the open mail on O1 still says unread", "IP-seams-same.unread_beside.O1",
                         lambda o, e: _set(o, "O1", "unread_beside", True)),
    "unread-kept-23": ("phone", "the open mail on 23 still says unread after its open marked it read", "IP-seams-same.unread.23",
                       lambda o, e: _set(o, "23", "unread", True)),
    "count-tab-9": ("phone", "the title line on 9 counts the page's unread rows, not the tab's", "IP-seams-same.count_tab.9",
                    lambda o, e: _set(o, "9", "count_tab", 8)),
}


def which_launch(c):
    f = frame(c)
    return SPACE.get(f.get("input_space") or "", "phone"), f


# ---- the stand-in for --selftest: answers the socket's reads from the fixture, as a correct app does ----------------------------------

class FakeCtl:
    def __init__(self, exp, space=""):
        self.e, self.space, self.surface, self.typed, self.opened = exp, space, "iphone-inbox", "", None
        self.read_open = False   # msg-01 opened from its row: read on every screen from then on (expected unread_opened)

    def rows(self, ax):
        e = self.e
        unread = e["unread_opened"] if self.read_open else e["unread"]
        mark = {"mark_colour": e["colour"].lower(), "mark_icon": e["icon"], "mark_label": e["label"]}
        if ax == "iphone-frame.state":
            return [{"surface": self.surface, "foot_handed": True, "input_space": self.space, "foot_keys_of": self.surface,
                     "cover_moving": False, "cover_closing": False}]
        if ax == "iphone-inbox.list":
            return [dict({"id": "msg-00", "subject": "Other"}, **mark), dict({"id": MSG, "subject": e["subject"], "unread": unread}, **mark)]
        if ax == "iphone-inbox.title":
            return [{"text": "All inboxes", "line": "%d unread" % e["count_tab"]}]
        if ax == "iphone-thread.subject" and self.opened:
            return [{"subject": e["subject"]}]
        if ax == "iphone-thread.account" and self.opened:
            return [dict({"id": e["account"]}, **mark)]
        if ax == "iphone-thread.open" and self.opened:   # SM1: the open's mark read landed, the core's read state served (O2.7)
            return [{"message": MSG, "unread": unread, "read": not unread, "mark_read_landed_ms": 10.0}]
        if ax == "iphone-mailboxes.accounts":
            return [dict({"id": e["account"], "line_tail": " · %d unread" % e["count_account"]}, **mark)]
        if ax == "iphone-mailboxes.rows":
            return [{"key": "outbox"}, {"key": "all-inboxes", "count": e["count_all"]}]
        if ax == "iphone-search.results" and self.typed:
            return [dict({"id": MSG, "subject": e["subject"], "unread": unread}, **mark)]
        return []

    def click(self, ax):
        go = {"iphone-inbox.list.row.1": "iphone-thread", "iphone-thread.back": "iphone-inbox", "iphone-inbox.key.way-out": "iphone-mailboxes",
              "iphone-mailboxes.all": "iphone-inbox", "iphone-search.open": "iphone-search"}
        if ax == "iphone-inbox.list.row.1":
            self.opened = MSG
            self.read_open = True   # the open reads the mail on every arrangement (ThreadPhoneState.swift:84)
        if ax not in go:
            raise RuntimeError("no such control %s" % ax)
        if not (self.space == "951x669" and ax == "iphone-inbox.list.row.1"):   # the opened Duo opens the mail beside the list
            self.surface = go[ax]
        return {"ok": True}

    def type(self, text):
        self.typed = text
        return {"ok": True}
