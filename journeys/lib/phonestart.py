"""A test copy of the iPhone app always starts its FIRST launch (WelcomeTestCopy, PhoneRoot.launchIsDone: the welcome flow is what welcomephone-check judges), so
it opens on `iphone-welcome-accounts` even with the fixture's accounts. A check that is about the inbox leaves the welcome first, through the flow's own
controls (docs/JOURNEYS.md J9: scan, the code, Continue, Not now), and never through a test door.

Whether the phone is on its welcome is read from the welcome's OWN step row (`rows iphone-welcome.step`: `step`, `scans`), never from the screen word
(root part, round 7: on the real engine the Mac's first-start flow wrote "mac-main" over the phone's welcome, and a word-based leave did nothing while the
welcome stayed on screen; owner's rule of 18 Nov: a screen's name never stands for its picture). The word is read only from a build or stand-in that serves
no step row."""
import time

WELCOME = "iphone-welcome-accounts"
STEP = "iphone-welcome.step"
DONE = "done"
# the flow's own steps (WelcomePhoneFlow, the quick start of 19 Nov: the Mac's ten steps on the phone): Skip goes from steps 1 to 5 to screen 6,
# `scan` ("Scan the code from your Mac", drawn on screen 6) moves to the scanning step, the typed `fixture:valid` is the code as if the camera read it
# (a test copy), the accounts arrive, Continue walks the arrival, step 7 (AI) and step 8 (Replies) to 8a (Notifications), whose Skip
# (`iphone-welcome.not-now`) ends the flow
FLOW = [("click", "iphone-welcome.skip"), ("click", "iphone-welcome.add.continue"), ("click", "iphone-welcome.continue"),
        ("click", "iphone-welcome.continue"), ("click", "iphone-welcome.not-now")]
# Round 9 of the quick start: "Scan the code from your Mac" is "Coming soon" and does nothing until the Mac to iPhone transfer exists
# (WelcomeTransfer, SPEC A185), so the leave path no longer scans. Screen 6's Continue with nothing typed goes on to step 7 while the test engine
# lists its sample accounts (WelcomeAddFlow.submit); Continue walks 7 and 8 to 8a, whose Skip (`iphone-welcome.not-now`) ends the flow.
# where in FLOW each welcome step resumes; BEFORE names the tap that brings a side step back to screen 6 first
RESUME = {"first": 0, "search": 0, "swipes": 0, "labels": 0, "privacy": 0, "account": 1, "refused": 1, "empty": 1, "scanning": 1, "arriving": 2,
          "ai": 2, "replies": 3, "notify": 4}
BEFORE = {"refused": [("click", "iphone-welcome.no-mac")], "empty": [("click", "iphone-welcome.add-account")], "scanning": [("click", "iphone-welcome.cancel")]}
# what the app answered to each welcome step it refused in the last leave_welcome (root round 10: the stop line names them, so a refused code is seen)
REFUSED = []
REMEDY = ("the phone's welcome must reach its step 'done' through its own controls (scan, the code, Continue, Not now: journeys/lib/phonestart.py); "
          "the welcome takes the typed code only while the screen word is its own (WelcomePhoneFeature.swift hasFocus): a word left by another door "
          "(mac-main after the phone's Add account closes, AddAccountActions.swift close(); before root round 7 also the Mac's first-start flow) leaves the code "
          "with no taker, and the verb `type` still answers ok")


def welcome_step(ctl):
    """The welcome's own step ('first' ... 'done'), or None when the app serves no step row (a stand-in or an older build)."""
    try:
        rows = ctl.rows(STEP)
    except Exception:          # noqa: BLE001 - a refused row is "no row", the caller then falls back or stops
        return None
    return rows[0].get("step") if rows else None


def welcome_scans(ctl):
    try:
        rows = ctl.rows(STEP)
        return rows[0].get("scans") if rows else None
    except Exception:          # noqa: BLE001
        return None


def _leave_by_word(ctl, secs):
    """The old judge, for a build or stand-in with no step row only: acts when the screen word is the welcome's."""
    surface = ctl.uistate().get("surface")
    if surface != WELCOME:
        return surface
    for kind, what in FLOW:
        (ctl.click if kind == "click" else ctl.type)(what)
    end = time.time() + secs
    while surface == WELCOME and time.time() < end:
        time.sleep(0.1)
        surface = ctl.uistate().get("surface")
    return surface


def leave_welcome(ctl, secs=3.0):
    """No-op when the welcome's step is already 'done'. Else runs the flow's own steps from the one it is on, and waits until the step row says 'done'.
    Returns the surface it ended on (or None when there is no socket or it cannot be read); `welcome_step(ctl)` says whether it left."""
    del REFUSED[:]
    if ctl is None:
        return None
    try:
        step = welcome_step(ctl)
        if step is None:
            return _leave_by_word(ctl, secs)
        if step != DONE:
            for kind, what in BEFORE.get(step, []) + FLOW[RESUME.get(step, 0):]:
                try:
                    before = welcome_scans(ctl) if kind == "type" else None
                    (ctl.click if kind == "click" else ctl.type)(what)
                    if kind == "type" and welcome_scans(ctl) == before:   # `type` answers ok with no taker (Verbs.swift "type", FeatureModule.type): the count says it
                        REFUSED.append("type %s: no taker (scans still %r, screen word %r)" % (what, before, ctl.uistate().get("surface")))
                except Exception as e:   # noqa: BLE001 - a control the step no longer offers; the step row below is the judge, the answer is kept
                    REFUSED.append("%s %s: %s" % (kind, what, str(e)[:120]))
            end = time.time() + secs
            while welcome_step(ctl) != DONE and time.time() < end:
                time.sleep(0.1)
        return ctl.uistate().get("surface")
    except Exception:         # a build or stand-in without the flow: the check's own first read then says where the app is
        return None
