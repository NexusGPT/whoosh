"""Root round 16j: wait until a pushed phone screen is DRAWN, not only named.

The phone's one stack draws the path it is given after the render pass in which the router changed (Sources/App/PhoneStackPace.swift; until round
16n it also delayed a push up to 450 ms). The router's words name the new screen at once; the screen is drawn a moment later. A screen whose model starts on its first frame takes no row read, no typing and no click
before it is drawn. The stack draws `iphone-root.page.<surface>` behind each pushed screen (Sources/App/PhoneRootStack.swift, PhoneStackMark), which the
socket's `measure` answers only once the screen is on the phone. These helpers read that mark until it answers, with no fixed sleep.
"""
import time

POLL_S = 0.05


def drawn(ctl, surface):
    """True when the pushed screen `surface` is drawn and settled at the left edge. A stand-in without `measure` counts as drawn."""
    if not hasattr(ctl, "measure"):
        return True
    try:
        f = (ctl.measure("iphone-root.page." + surface) or {}).get("frame") or {}
    except Exception:          # noqa: BLE001 - "no measurement at ...": not drawn yet
        return False
    return abs(f.get("x", 99)) < 1 and f.get("w", 0) > 0


def wait_drawn(ctl, surface, secs=3.0):
    """Reads the mark until the screen is drawn or the time is up; True when drawn. An instant stand-in gets one read per call."""
    end = time.monotonic() + secs
    ok = drawn(ctl, surface)
    while not ok and time.monotonic() < end and not getattr(ctl, "instant", False):
        time.sleep(POLL_S)
        ok = drawn(ctl, surface)
    return ok


def stack_rows(ctl):
    """`rows iphone-root.stack` as text for a failure line (the router's path, the path shown, the stack's last moves)."""
    try:
        return "%r" % (ctl.rows("iphone-root.stack"),)
    except Exception as e:     # noqa: BLE001 - an older build serves none
        return "not served (%s)" % str(e)[:80]
