"""The phone's ONE navigation stack (lead's ruling of 18 Nov 2026, docs/lanes/root-round3.md; docs/IPHONE-CONTRACT.md section 1), three cases of
run.py --routes. R5 (source): `NavigationStack(` is opened in Sources/ by Sources/App/PhoneRootStack.swift only. R6 (source): every owner that
registers pages (`PhoneRegistry.addPages(owner: "…"`) is a registered screen. D:settings-pages and D:labels-pages (driven, the app's own
words, no picture): from a reset, a page, Back, Back read the page word, the screen's word, then Mailboxes."""
import glob
import os
import re
import time

ROOT_STACK = "Sources/App/PhoneRootStack.swift"
OPEN = re.compile(r"\bNavigationStack\s*\(")
PAGES = re.compile(r'PhoneRegistry\.addPages\(owner:\s*"([^"]*)"')
DRIVEN = ["D:settings-pages", "D:labels-pages"]
WAIT_S = 5.0     # the ceiling a step waits for the word it wants (docs/CONSTANTS.md IPHONE_WALK_WAIT_S, to add): the app's word follows a tap by 0.1 s
STEP_S = 0.1     # or more under load (red 1 of round 3: Back read at load 340); past the ceiling the step reports the last word read


def code_lines(text):
    """The lines of a Swift file with their // comments cut (a comment may name the stack without opening one)."""
    for i, line in enumerate(text.splitlines(), 1):
        yield i, line.split("//", 1)[0]


def stack_openers(root):
    out = []
    for f in sorted(glob.glob(os.path.join(root, "Sources", "**", "*.swift"), recursive=True)):
        rel = os.path.relpath(f, root)
        with open(f, encoding="utf-8") as h:
            out += ["%s:%d" % (rel, i) for i, code in code_lines(h.read()) if OPEN.search(code)]
    return out


def source_cases(root, screens):
    """[(id, verdict, detail)]; `screens` is routes.registrations()'s list (folder, surface, overlay, doors)."""
    openers = stack_openers(root)
    other = [o for o in openers if not o.startswith(ROOT_STACK + ":")]
    ok5 = len(openers) == 1 and not other
    rows = [("R5", "PASS" if ok5 else "FAIL", "one NavigationStack, in %s" % ROOT_STACK if ok5 else "NavigationStack opened at: %s" % ", ".join(openers or ["nowhere"]))]
    surfaces = {s[1] for s in screens}
    owners = []
    for f in sorted(glob.glob(os.path.join(root, "Sources", "Features", "*", "*Registration.swift"))):
        with open(f, encoding="utf-8") as h:
            owners += PAGES.findall(h.read())
    lost = sorted(o for o in owners if o not in surfaces)
    rows.append(("R6", "FAIL" if lost else "PASS", "page owners that are registered screens: %s" % (", ".join(sorted(owners)) or "none") if not lost
                 else "pages owned by no registered screen: " + ", ".join(lost)))
    return rows


WELCOME = "iphone-welcome"   # every surface of the first-launch flow starts so (journeys/lib/phonestart.py: iphone-welcome-accounts)
REMEDY = ("the app is on its first-launch welcome (surface %s), so the stack is not on screen and its Back words never reach the router; "
          "run it with the welcome left: RIG_LEAVE_WELCOME=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/iphone/run.py --routes")


def welcome_up(ctl):
    """The welcome's surface word when the app is on its first-launch flow at the start of the driven half, else None. Read BEFORE any
    `fixture reset`: a reset writes the stack's word (iphone-inbox) while the welcome stays on screen (round 4)."""
    surface = ctl.uistate().get("surface") or ""
    return surface if surface.startswith(WELCOME) else None


def read_word(ctl, probe):
    """One read: the probe's key (probe = (ax, key)), else the surface."""
    if probe:
        rows = ctl.rows(probe[0])
        return rows[0].get(probe[1]) if rows else None
    return ctl.uistate().get("surface")


def wait_for(ctl, probe, want):
    """Reads until the word is the one the step wants, up to WAIT_S; returns the last word read. A word that only stopped changing proves
    nothing (red 1 of round 3: an old surface read twice passed as settled), so the step never ends on agreement, only on the wanted word."""
    end = time.time() + WAIT_S
    word = read_word(ctl, probe)
    while word != want and time.time() < end:
        time.sleep(STEP_S)
        word = read_word(ctl, probe)
    return word


def _walk(ctl, steps):
    """steps: [(click ax or None, (probe ax, key) or None, wanted word)] -> the words read after each click (the wanted one, or the last read)."""
    got = []
    for click, probe, want in steps:
        if click:
            ctl.click(click)
        got.append(wait_for(ctl, probe, want))
    return got


def driven_cases(ctl):
    """Settings > Sync > Back > Back, and Labels > the first label > Back > Back, each from a reset."""
    out = []
    ctl.send("fixture", "reset")
    nav = ("iphone-settings.nav", "page")
    want = ["iphone-mailboxes", "iphone-settings", "sync", "home", "iphone-mailboxes"]
    clicks = ["iphone-inbox.back", "iphone-mailboxes.settings", "iphone-settings.row.sync", "iphone-settings.back", "iphone-settings.done"]
    try:
        got = _walk(ctl, list(zip(clicks, [None, None, nav, nav, None], want)))
        out.append(("D:settings-pages", "PASS" if got == want else "FAIL", "want %s, read %s" % (want, got)))
    except Exception as e:  # noqa: BLE001 - a refusal is this case's NOT JUDGED, with its words
        out.append(("D:settings-pages", "NOT JUDGED", str(e)))
    try:
        ctl.send("fixture", "reset")
        _walk(ctl, [("iphone-inbox.back", None, "iphone-mailboxes"), ("iphone-mailboxes.labels", None, "iphone-labels-contacts")])
        labels = ctl.rows("iphone-labels-contacts.labels")
        if not labels:
            raise RuntimeError("the sample has no label (iphone-labels-contacts.labels is empty)")
        page = ("iphone-labels-contacts.page", "kind")
        want = ["list", "label", "list", "iphone-mailboxes"]
        got = _walk(ctl, list(zip([None, "iphone-labels-contacts.list.label.%s" % labels[0]["id"], "iphone-labels-contacts.back", "iphone-labels-contacts.back"],
                                  [page, page, page, None], want)))
        out.append(("D:labels-pages", "PASS" if got == want else "FAIL", "want %s, read %s" % (want, got)))
    except Exception as e:  # noqa: BLE001
        out.append(("D:labels-pages", "NOT JUDGED", str(e)))
    return out
