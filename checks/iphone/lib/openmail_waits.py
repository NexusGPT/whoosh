"""The checks' own waits, ONE copy for checks/threadphone-check.py and checks/duopanes-check.py (unit C6, the lead's rules R1 to R4, R6, R8).

R1  every press waits, up to SETTLE_CEILING_S, until the app serves its target as pressable; at the ceiling it is pressed anyway.
R3  a read of drawn places waits for the page at rest (no cover moving or closing, the settle door idle three times over SETTLE_SPAN_MS).
R4  every FAIL and NOT JUDGED line ends with the app's facts: surface, overlay, the frame's keys, field_sign, cover_moving, cover_closing,
    how long the case waited and the last press with its wait.
R6  after those facts, the run's last 12 presses: the second (from the run's first press wait), the key, its wait, and the app's surface and
    foot_keys_of read right after it.
R8  (the Duo check) a step that ended failed or not judged leaves the reply and the composer closed before the next step starts.
C9  (unit C9) once a search step's mail is on screen, the FIRST read that sees the app elsewhere with no press of the step since takes the
    app's own record ONCE (the tail of `rows iphone-nav.trace`, the search's, the stack's and the frame's rows) into a file, and every FAIL or
    NOT JUDGED line of that step names it (`| record: <file>`); so does a found word's move that never finished with the mail on screen.
The waits read the stand-in's own clock when it has one (`clock`), one read on an instant stand-in, the machine's clock on the app. A stand-in
that serves `peek_rows` is read through it (reads the app would not notice must not move a stand-in's clock of reads). Standard library only.
"""
from lib.ctl import Unreadable
import composer_doors   # unit M2.10: the new message's doors as a person has them (this folder)

SETTLE_CEILING_S = 30.0   # a bound on the wait for the app's own finished state, never a verdict's time (no wait here is longer)
# The app's no-op door (DuoPanesFeature.swift:14-18, registered for every arrangement by FeatureRegistry.swift:56) and the duo check's idle
# rule (checks/duopanes-check.py idle_no_op and focus_or_settle): a no-op whose wait before dispatch and queued work after it are both under
# SETTLE_IDLE_MS finds the main thread idle; three in a row over SETTLE_SPAN_MS is the app at rest.
SETTLE_DOOR, SETTLE_IDLE_MS, SETTLE_SPAN_MS = "iphone-duo.test.settle", 5.0, 250.0
FRAME = "iphone-frame.state"
PANES = "iphone-duo.panes"
LIST = "iphone-inbox.list"
PRESSES_SHOWN = 12        # rule R6
TRACE, TRACE_TAIL = "iphone-nav.trace", 60     # unit C9: the app's navigation record (PhoneNavTrace.swift) and how much of it a take keeps
SEARCH_ROW, STACK_ROW = "iphone-search.state", "iphone-root.stack"
SEARCH_KEYS = ("active", "state", "text", "keyboard", "results_drawn", "results_covered", "focus_source")
RECORD_DIR = None         # unit C9: where a take is written; None: $OPENMAIL_RECORD_DIR, else the folder the check runs in (the self-test sets its own)
READ_ERRORS = (Unreadable, IndexError, KeyError, TypeError, ValueError, AttributeError)
REPLY = "iphone-reply"


class NeverFinished(Exception):
    """Ruling C6.10 (round 3): a wait for the app's finished state reached the ceiling with the app AT REST: a failure, not "late". The
    step's record (decorate) turns it into a FAIL whose line is this text."""


def composer_way_out(ctl):
    """Ruling C6.12 (round 3), M2.10: the new message's Cancel as a person has it, from the one shared answer (composer_doors): the frame's
    `iphone-composer.key.way-out` when its keys hold it (unit D4 moves it into the Duo's side column), else the screen's own
    `iphone-composer.cancel`. On a column the frame is read, up to the waits' bound, until it holds the new message's keys."""
    clk = clock_of(ctl)
    def read(c):            # a frame row that cannot be read is no column yet: read again, as before (READ_ERRORS)
        try:
            return frame_row(c)
        except READ_ERRORS:
            return {}
    return composer_doors.door_when_ready(ctl, "cancel", bound_of(ctl), clk.now, clk.sleep, read=read)   # unit CD1: the one shared function


class _RealClock:
    @staticmethod
    def now():
        import time
        return time.monotonic()

    @staticmethod
    def sleep(seconds):
        import time
        time.sleep(seconds)


REAL_CLOCK = _RealClock()


def clock_of(ctl):
    """The clock the waits read and sleep on: the stand-in's own when it has one, else the machine's."""
    return getattr(ctl, "clock", None) or REAL_CLOCK


def bound_of(ctl):
    """The waits' bound: SETTLE_CEILING_S on the app and on a stand-in with its own clock; one read on the instant stand-in."""
    if getattr(ctl, "clock", None) is not None:
        return SETTLE_CEILING_S
    return 0.0 if getattr(ctl, "instant", False) else SETTLE_CEILING_S


def read_rows(ctl, ax):
    peek = getattr(ctl, "peek_rows", None)
    return peek(ax) if peek is not None else ctl.rows(ax)


def frame_row(ctl):
    return (read_rows(ctl, FRAME) or [{}])[0]


# R1: a sheet's row is pressable while its sheet is served as up (the rows the checks already read for their cases)
SHEET_OF = (("iphone-thread.more.", "iphone-thread.more"), ("iphone-thread.label.row.", "iphone-thread.label"),
            ("iphone-thread.snooze.", "iphone-thread.snooze"), ("iphone-thread.note.", "iphone-thread.note"),
            ("iphone-thread.why.", "iphone-thread.why"), ("iphone-thread.block.", "iphone-thread.block"))


def pressable(ctl, ax):
    """R1: does the app serve `ax` as pressable now? (ok, facts), never raises. Every target: no cover moving or closing (PhoneFrameFeature
    .swift:154). A frame key (`<surface>.key.<slot>`): the doors registered are the bar owner's set (`foot_keys_of`), listed as `keys`,
    `foot_key_ids` (PhoneFootTrace.swift:48), `field`, `field_sign`, `mic` (PhoneFrameFeature.swift:95, :103-104); a reply tool standing in
    the pane with the keyboard up (the column lists only Cancel and Send) is served when it is measured. Two panes: a key of the list pane's
    surface is served when the panes' row names that surface as the list pane's foot (`list_foot`); unread, only the rest is read. A sheet's
    row: its sheet served up. An inbox row: the list serves that row."""
    facts = {}
    try:
        fr = frame_row(ctl)
    except READ_ERRORS as e:
        return False, {"frame": "unread: %s" % str(e)[:120]}
    facts.update(surface=fr.get("surface", "unserved"), cover_moving=fr.get("cover_moving", "unserved"), cover_closing=fr.get("cover_closing", "unserved"))
    ok = not fr.get("cover_moving") and not fr.get("cover_closing")
    try:
        if ".key." in ax:
            served = list(fr.get("keys") or []) + list(fr.get("foot_key_ids") or []) + [fr.get(k) for k in ("field", "field_sign", "mic") if fr.get(k)]
            facts.update(keys=served, foot_keys_of=fr.get("foot_keys_of", "unserved"))
            here = ax in served
            if ax.startswith(REPLY + ".key.tools."):
                # ruling C6.11 (round 3; run 2 of 3ef216066, line 14: "served" at 0.0 s and refused): a reply tool is pressable only when the
                # frame's drawn `keys` hold it or the pane's capsule draws it (measured), AND the reply's row reads `dictating` false. The
                # listing `foot_key_ids` is not a door for the tools: while the microphone listens it may still name them (TimedDuoCtl
                # held_tools pins that reading; the device's own cause is not measured here)
                here = ax in list(fr.get("keys") or [])
                if not here:
                    try:
                        here = bool((ctl.measure(ax) or {}).get("frame"))
                        facts["measured"] = here
                    except READ_ERRORS as e:
                        facts["measured"] = "nothing: %s" % str(e)[:80]
                try:
                    dictating = (read_rows(ctl, REPLY + ".state") or [{}])[0].get("dictating")
                except READ_ERRORS:
                    dictating = "unread"
                facts["dictating"] = dictating
                here = here and dictating is not True
            elif not here and ".key.tools." in ax:
                try:
                    here = bool((ctl.measure(ax) or {}).get("frame"))
                    facts["measured"] = here
                except READ_ERRORS as e:
                    facts["measured"] = "nothing: %s" % str(e)[:80]
            surface = ax.split(".key.")[0]
            if not here and fr.get("arrangement") == "two-panes" and fr.get("foot_keys_of") and surface != fr.get("foot_keys_of"):
                try:
                    foot = (read_rows(ctl, PANES) or [{}])[0].get("list_foot", "unserved")
                except READ_ERRORS as e:
                    foot = "unserved"
                facts["list_foot"] = foot
                here = foot == surface or foot == "unserved"
            ok = ok and here
        elif ax.startswith(LIST + ".row.") and ax.rsplit(".", 1)[1].isdigit():
            n = len(read_rows(ctl, LIST))
            facts["listed"] = n
            ok = ok and int(ax.rsplit(".", 1)[1]) < n
        else:
            for prefix, sheet in SHEET_OF:
                if ax.startswith(prefix):
                    up = (read_rows(ctl, sheet) or [{}])[0].get("open")
                    facts[sheet + ".open"] = up
                    ok = ok and up is True
                    break
    except READ_ERRORS as e:
        facts["unread"] = str(e)[:120]
        ok = False
    return ok, facts


def press_wait(ctl, ax):
    """R1: waits, up to SETTLE_CEILING_S, until the app serves `ax` as pressable; (served, seconds, facts). The caller presses at the end
    whatever was read: a target that never comes still answers for itself (a refused press, a failed case)."""
    clk = clock_of(ctl)
    t0 = clk.now()
    end = t0 + bound_of(ctl)
    while True:
        ok, facts = pressable(ctl, ax)
        if ok or clk.now() >= end:
            return ok, round(clk.now() - t0, 2), facts
        clk.sleep(0.1)


def idle_no_op(ctl):
    """One no-op through the settle door, then the socket's timing of it (`measure mac-main.interaction.phases`): idle when it waited for no
    dispatch and left no queued work (SETTLE_IDLE_MS). The door is pressed as itself (no R1 wait, not in the press log)."""
    getattr(ctl, "_raw_click", ctl.click)(SETTLE_DOOR)
    ph = ctl.measure("mac-main.interaction.phases").get("phases") or {}
    return float(ph.get("arrival.queue") or 0) <= SETTLE_IDLE_MS and float(ph.get("update.queue") or 0) <= SETTLE_IDLE_MS, ph


def page_at_rest(ctl):
    """R3: waits, up to SETTLE_CEILING_S, for the page at rest: the frame serves no cover moving or closing, and the settle door finds the app
    idle three times in a row over SETTLE_SPAN_MS (one read on the instant stand-in). A build that serves no settle door rests on the frame's
    signs alone (said in the facts). Returns the facts, `at_rest` True or False; never raises."""
    clk = clock_of(ctl)
    t0 = clk.now()
    end = t0 + bound_of(ctl)
    need = 1 if bound_of(ctl) == 0 else 3
    run, run_start, door, fr, ph = 0, None, "served", {}, {}
    while True:
        try:
            fr = frame_row(ctl)
        except READ_ERRORS as e:
            fr = {"unread": str(e)[:120]}
        still = "unread" not in fr and not fr.get("cover_moving") and not fr.get("cover_closing")
        idle = False
        if still and door == "served":
            try:
                idle, ph = idle_no_op(ctl)
            except READ_ERRORS as e:
                door = "unserved: %s" % str(e)[:100]
        if still and door != "served":
            idle = True
        if still and idle:
            run += 1
            run_start = clk.now() if run == 1 else run_start
        else:
            run, run_start = 0, None
        facts = {"cover_moving": fr.get("cover_moving", "unserved"), "cover_closing": fr.get("cover_closing", "unserved"),
                 "settle_door": door, "phases": {k: ph.get(k) for k in ("arrival.queue", "update.queue")}}
        if run >= need and (need == 1 or (clk.now() - run_start) * 1000 >= SETTLE_SPAN_MS):
            return dict(facts, at_rest=True, rest_waited_s=round(clk.now() - t0, 2))
        if clk.now() >= end:
            return dict(facts, at_rest=False, rest_waited_s=round(clk.now() - t0, 2))
        clk.sleep(0.05)


def rested(ctl):
    """R3: the page at rest before a read of drawn places; "not judged: late" with what was served when it never came to rest."""
    rest = page_at_rest(ctl)
    if not rest["at_rest"]:
        raise Unreadable("not judged: late: the page did not come to rest within %.0f s: %s" % (SETTLE_CEILING_S, rest))
    return rest


def _rows_or(ctl, ax):
    """One read for a take: the row list, or a word for what could not be read (never raises)."""
    try:
        return read_rows(ctl, ax)
    except READ_ERRORS as e:
        return "unread: %s" % str(e)[:120]


def arm_watch(j, step_id, mid):
    """C9: a search step's mail agreed on screen (mail_on_screen): from now until the step's next press, a read that sees the app elsewhere
    takes the record once. A step that already took one keeps it (one take per step)."""
    if j.ctl is None or step_id in getattr(j, "records", {}):
        return
    j.watch = {"step": step_id, "mid": mid, "presses": len(getattr(j, "press_log", []))}


def watch_read(j, what, value):
    """C9: called on every `uistate` and on the search's and the reply's rows (install_waits). The mail left with no press of the step since:
    the screen word is not the mail's, the router's top is not the mail, or the search went down."""
    w = getattr(j, "watch", None)
    if not w or w.get("busy"):
        return
    if len(getattr(j, "press_log", [])) != w["presses"]:
        j.watch = None          # a press of the step: what moves after it is that press's own
        return
    why = None
    if what == "surface" and value != "iphone-thread":
        why = "the screen word read %r" % (value,)
    elif what == "stack" and isinstance(value, str) and value.split(">")[-1] != "iphone-thread":
        why = "the router's top read %r" % (value,)
    elif what == "search" and value is False:
        why = "the search's active read False"
    if why:
        take(j, w["step"], "the mail left with no press: %s" % why)


def take(j, step_id, why, found=False):
    """C9: the take, ONCE per step: the tail of the navigation record, the search's, the stack's and the frame's rows (and, for a found
    word's move that never finished, the mail's body, subject and open rows whole), written whole to a file; the step's failing lines name it.
    Reads go through `read_rows` (a stand-in's peek when it serves one). Never raises."""
    records = j.__dict__.setdefault("records", {})
    if step_id in records:
        return records[step_id]
    w = getattr(j, "watch", None) or {}
    w["busy"] = True
    ctl = j.ctl
    try:
        trace = _rows_or(ctl, TRACE)
        search = _rows_or(ctl, SEARCH_ROW)
        stack = _rows_or(ctl, STACK_ROW)
        frame = _rows_or(ctl, FRAME)
        rec = {"step": step_id, "why": why, "mail": w.get("mid"), "t": round(clock_of(ctl).now() - getattr(j, "press_t0", 0.0), 2),
               "presses": list(getattr(j, "press_log", []))[-PRESSES_SHOWN:],
               "trace_tail": trace[-TRACE_TAIL:] if isinstance(trace, list) else trace,
               "search": {k: search[0].get(k, "unserved") for k in SEARCH_KEYS} if isinstance(search, list) and search else search,
               "stack": stack[0] if isinstance(stack, list) and stack else stack,
               "frame": {k: frame[0].get(k, "unserved") for k in ("surface", "keys", "foot_keys_of", "field", "cover_moving", "cover_closing")}
                        if isinstance(frame, list) and frame else frame}
        if found:
            for ax in ("iphone-thread.body", "iphone-thread.subject", "iphone-thread.open"):
                rec[ax] = _rows_or(ctl, ax)
        path = _write_record(step_id, rec)
        records[step_id] = {"path": path, "why": why, "trace_entries": len(rec["trace_tail"]) if isinstance(rec["trace_tail"], list) else 0}
    except Exception as e:      # a take never breaks the check: its failure is named in the line instead
        records[step_id] = {"path": "not written: %s" % str(e)[:120], "why": why, "trace_entries": 0}
    finally:
        w["busy"] = False
        j.watch = None
    return records[step_id]


def _write_record(step_id, rec):
    import json, os, time
    d = RECORD_DIR or os.environ.get("OPENMAIL_RECORD_DIR") or os.getcwd()
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "openmail-record-%s-%s.json" % (step_id, time.strftime("%Y%m%d-%H%M%S")))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, default=str)
    return path


def record_part(j, step_id):
    """C9: the `| record:` part of a FAIL or NOT JUDGED line of a step that took a record; "" otherwise."""
    r = getattr(j, "records", {}).get(step_id)
    if not r:
        return ""
    return " | record: %s (%s; %d trace entries)" % (r["path"], r["why"], r["trace_entries"])


def presses_line(j):
    """R6: the run's last PRESSES_SHOWN presses, one entry each: `t=<second>s <key> waited <s>s -> <surface> <foot_keys_of>`."""
    log = list(getattr(j, "press_log", []))[-PRESSES_SHOWN:]
    return "last %d presses: %s" % (len(log), "; ".join("t=%.1fs %s waited %.1fs -> %s %s" % (
        p["t"], p["ax"], p["waited_s"], str(p["surface"]).replace(" ", "_"), str(p["foot_keys_of"]).replace(" ", "_")) for p in log))


def app_facts(j, case_s):
    """R4: what tells the app from the check, for a FAIL or NOT JUDGED line; then R6's presses. Never raises."""
    parts = []
    try:
        u = j.ctl.uistate()
        parts.append("surface=%s overlay=%s" % (u.get("surface"), u.get("overlay")))
    except READ_ERRORS as e:
        parts.append("surface=unread (%s)" % str(e)[:80])
    try:
        fr = frame_row(j.ctl)
        parts.append("keys=%s field_sign=%s cover_moving=%s cover_closing=%s" % (
            list(fr.get("keys") or []), fr.get("field_sign", "unserved"), fr.get("cover_moving", "unserved"), fr.get("cover_closing", "unserved")))
    except READ_ERRORS as e:
        parts.append("keys=unread cover_moving=unread (%s)" % str(e)[:80])
    parts.append("the case waited %.1f s" % case_s)
    p = getattr(j, "last_press", None)
    if p:
        parts.append("last press %s waited %.1f s (%s)" % (p["ax"], p["waited_s"], "served" if p["served"] else "not served at the ceiling: %s" % p["facts"]))
    return "app: " + "; ".join(parts) + " | " + presses_line(j)


def decorate(j, step):
    """R4 and R6: every FAIL and NOT JUDGED line of the step ends with app_facts (the harness's own line is kept whole before it)."""
    record = step._record

    def rec(name, fn):
        clk = clock_of(j.ctl)
        t0, n = clk.now(), len(step.checks)

        def guarded():
            try:
                return fn()
            except NeverFinished as e:     # ruling C6.10: never finished at rest: a FAIL with the facts
                return False, str(e)
        record(name, guarded)
        if j.ctl is None or len(step.checks) == n:
            return
        c = step.checks[-1]
        if c.state in ("fail", "unjudged"):
            c.detail = "%s | %s%s" % (c.detail, app_facts(j, clk.now() - t0), record_part(j, step.id))
    step._record = rec
    return step


def close_writing(j):
    """R8 (the Duo check): the composer's Cancel, then the reply's way out, each pressed while its screen is the overlay and waited for,
    within SETTLE_CEILING_S; returns what was pressed and what stood after (never raises)."""
    ctl = j.ctl
    clk = clock_of(ctl)
    end = clk.now() + bound_of(ctl)
    done = []
    for _ in range(4):
        try:
            ov = ctl.uistate().get("overlay")
        except READ_ERRORS as e:
            done.append("overlay unread: %s" % str(e)[:80])
            break
        ax = composer_way_out(ctl) if ov == "iphone-composer" else "iphone-reply.key.way-out" if ov == "iphone-reply" else None
        if ax is None:
            break
        try:
            ctl.click(ax)
            done.append(ax)
        except Unreadable as e:
            done.append("%s REFUSED (%s)" % (ax, str(e)[:80]))
        while True:
            try:
                now_ov = ctl.uistate().get("overlay")
            except READ_ERRORS:
                now_ov = ov
            if now_ov != ov or clk.now() >= end:
                break
            clk.sleep(0.1)
        if bound_of(ctl) and clk.now() >= end:
            break
    return done


def install_waits(j, close_after_failure=False):
    """The one place: every press of every step goes through the journey's ctl, so its `click` waits for its target first (R1) and is logged
    with what stood after it (R6); every step's lines carry R4's facts and R6's presses. `close_after_failure` (the Duo check, R8): before a
    step starts, when the step before it has a FAIL or a NOT JUDGED, the composer and the reply are closed (kept in the journey's notes)."""
    ctl = j.ctl
    if ctl is None or getattr(ctl, "_raw_click", None) is not None:
        return
    raw = ctl.click
    ctl._raw_click = raw
    # C9: the reads the watch looks at (the screen word, the router's top through the reply's row, the search's being up)
    raw_ui, raw_rows = ctl.uistate, ctl.rows

    def uistate():
        u = raw_ui()
        watch_read(j, "surface", (u or {}).get("surface"))
        return u

    def rows(ax):
        out = raw_rows(ax)
        if ax == "iphone-reply.state":
            watch_read(j, "stack", ((out or [{}])[0]).get("stack"))
        elif ax == SEARCH_ROW:
            watch_read(j, "search", ((out or [{}])[0]).get("active"))
        return out
    ctl.uistate, ctl.rows = uistate, rows
    clk = clock_of(ctl)
    j.press_log, j.press_t0 = [], clk.now()

    def click(ax):
        ok, secs, facts = press_wait(ctl, ax)
        j.last_press = {"ax": ax, "waited_s": secs, "served": ok, "facts": facts}
        entry = {"t": clk.now() - j.press_t0, "ax": ax, "waited_s": secs, "surface": "unread", "foot_keys_of": "unread"}
        j.press_log.append(entry)
        try:
            return raw(ax)
        except Unreadable:
            entry["ax"] = ax + "(refused)"
            raise
        finally:
            try:
                entry["surface"] = ctl.uistate().get("surface")
                entry["foot_keys_of"] = frame_row(ctl).get("foot_keys_of", "unserved")
            except READ_ERRORS as e:
                entry["surface"] = "unread:%s" % type(e).__name__
    ctl.click = click
    make = j.step

    def step(step_id, title):
        if close_after_failure and j.steps and any(c.state in ("fail", "unjudged") for c in j.steps[-1].checks):
            done = close_writing(j)
            if done:
                j.notes.append("%s starts after %s ended failed or not judged: closed %s" % (step_id, j.steps[-1].id, done))
        return decorate(j, make(step_id, title))
    j.step = step
