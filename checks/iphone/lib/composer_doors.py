"""The new message's doors as a person has them on the arrangement that stands (unit M2 round 3, ruling M2.10). ONE copy for every check.

Unit D4 (Sources/Features/ComposerPhone/ComposerPhoneKeys.swift): wherever the frame draws the column (a Duo), the new message hands Cancel,
Send and its tools to the frame's keys, and the page's own doors are not registered there (ComposerPhoneFeature.swift:90 drops
ComposerPhoneKeys.pageDoors: cancel, send, attach, camera, dictate, AI write). Elsewhere (the plain phone) the page draws its own controls.

The answer is read from the frame's own row (`rows iphone-frame.state`): when its `keys` or `foot_key_ids` hold the new message's way-out key,
the column holds the keys and the door is the key; else it is the page's. A press on a page door the design refuses is left only in a case
that TESTS that refusal (checks/duopanes-check.py page_doors_refused, newmessage_build). Standard library only.

Unit CD1 (the lead, 29 Nov 16:2x, "Make every check leave the new message as a person does"): `door_when_ready` is the ONE function a check
presses with: on a column the frame is read again, up to a bound, until it holds the new message's keys (they arrive after the page, unit D4),
the wait each check kept in its own copy before. `python3 checks/iphone/lib/composer_doors.py --selftest` holds it, red on its broken copies.
"""

FRAME = "iphone-frame.state"
# the page's doors (ComposerPhoneIds) and the frame's keys that take their acts on a Duo (ComposerPhoneKeys.set: way-out, act, tools 0 to 2)
PAGE = {"cancel": "iphone-composer.cancel", "send": "iphone-composer.send", "attach": "iphone-composer.attach"}
KEY = {"cancel": "iphone-composer.key.way-out", "send": "iphone-composer.key.act", "attach": "iphone-composer.key.tools.1"}


def keys_of(frame_row):
    """Every key id the frame draws now: the column's `keys` and the closed Duo's foot row `foot_key_ids`."""
    row = frame_row or {}
    return list(row.get("keys") or []) + list(row.get("foot_key_ids") or [])


def in_column(frame_row):
    """True when the frame holds the new message's keys (a Duo since unit D4)."""
    return KEY["cancel"] in keys_of(frame_row)


def door(act, frame_row):
    """The id a person presses for `act` ("cancel", "send" or "attach") in the new message, given the frame's row read now."""
    return KEY[act] if in_column(frame_row) else PAGE[act]


def frame_row_of(ctl):
    """The frame's row from a check's driver: `rows(FRAME)` (a list, or a reply holding `rows`), else `row(FRAME)`; {} when none is served."""
    if hasattr(ctl, "rows"):
        rows = ctl.rows(FRAME)
        if isinstance(rows, dict):
            rows = rows.get("rows", [])
        return (rows or [{}])[0]
    return ctl.row(FRAME) if hasattr(ctl, "row") else {}


def door_of(ctl, act):
    """`door` with the frame's row read from `ctl` now; the page's door when no frame row can be read (the plain phone's form)."""
    try:
        return door(act, frame_row_of(ctl))
    except Exception:       # noqa: BLE001 - a driver that serves no frame row: the page's own door, as on the plain phone
        return PAGE[act]


def door_when_ready(ctl, act, secs=3.0, now=None, sleep=None, read=None):
    """The id a person presses for `act` once the frame can say it: anywhere but a column, at once; on a column (a Duo) the frame is read
    again, up to `secs`, until it holds the new message's keys, then `door`. A driver that serves no frame row: the page's door (the plain
    phone's form). `now`/`sleep`: the check's own clock (a stand-in's fake clock), else time.monotonic and time.sleep; `read`: the check's own
    frame reader, else `frame_row_of`."""
    import time
    now, sleep, read = now or time.monotonic, sleep or time.sleep, read or frame_row_of
    end = now() + secs
    while True:
        try:
            fr = read(ctl) or {}
        except Exception:       # noqa: BLE001 - no frame row served: the phone's form
            return PAGE[act]
        if fr.get("mode") != "column" or in_column(fr) or now() >= end:
            return door(act, fr)
        sleep(0.05)


def selftest():
    """door_when_ready on four drivers: the phone (no column), a Duo whose keys arrive on the third read, a column that never gets them
    (the bound, then the page's door), a driver with no frame row; and its broken copies: no wait (the page's door on a late column), no
    column answer (the page's door with the keys there)."""
    class Clock:
        def __init__(self):
            self.t = 0.0
        def now(self):
            return self.t
        def sleep(self, d):
            self.t += d

    class Driver:
        def __init__(self, frames):
            self.frames, self.reads = list(frames), 0
        def rows(self, ax):
            self.reads += 1
            return [self.frames[min(self.reads - 1, len(self.frames) - 1)]]

    class NoFrame:
        def rows(self, ax):
            raise RuntimeError("no frame row served")

    column, late = {"mode": "column", "keys": [KEY["cancel"], KEY["send"]]}, {"mode": "column", "keys": []}
    def run(fn, frames, act="cancel"):
        c = Clock()
        return fn(Driver(frames) if frames is not None else NoFrame(), act, 3.0, c.now, c.sleep)
    def no_wait(ctl, act, secs=3.0, now=None, sleep=None):
        return door(act, frame_row_of(ctl))
    def no_column(ctl, act, secs=3.0, now=None, sleep=None):
        return PAGE[act]
    cases = [("the phone: the page's door at once", lambda f: run(f, [{"mode": "foot", "keys": ["iphone-inbox.key.way-out"]}]), PAGE["cancel"]),
             ("a Duo whose keys arrive on the third read: the column's key", lambda f: run(f, [late, late, column]), KEY["cancel"]),
             ("a Duo, Send: the column's act key", lambda f: run(f, [column], "send"), KEY["send"]),
             ("a column that never gets them: the page's door at the bound", lambda f: run(f, [late]), PAGE["cancel"]),
             ("no frame row served: the page's door", lambda f: run(f, None), PAGE["cancel"])]
    bad = 0
    for name, fn, want in cases:
        got = fn(door_when_ready)
        bad += got != want
        print("%s %s: %s (wanted %s)" % ("PASS" if got == want else "FAIL", name, got, want))
    for copy, case in ((no_wait, 1), (no_column, 2)):
        name, fn, want = cases[case]
        red = fn(copy) != want
        bad += not red
        print("%s broken copy %s turns '%s' red" % ("PASS" if red else "FAIL", copy.__name__, name))
    print("%d checks, %d failed" % (len(cases) + 2, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    import sys
    sys.exit(selftest() if "--selftest" in sys.argv else 2)
