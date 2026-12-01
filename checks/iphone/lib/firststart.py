"""The Mac's first-start flow never runs on the phone (root part, round 7; lead-tools/audit/j7-shared/dossier-cause-review-j7.md).

R8 (source, in run.py --routes): the limit is one line, `FirstStartModel.runsHere` (true on macOS only, Sources/Features/FirstStart/FirstStartModel.swift),
`open()` returns first while it is false, and every door of FirstStartFeature (its overlay view, keys, clicks, typed words, palette command) reads it.
D:first-start-closed (driven, run.py --first-start, a shared launch: the real engine, the phone at first launch with no account): the flow's own state row
says not active, the screen word is the welcome's, and the welcome's own step row says its first step.
R9 (source, round 10): the AI setup's test controls (`ai-setup.preview.<need>.<state>`, clicked by settingsphone and searchphone) keep a registration on the phone:
the phone side of FirstStartFeature.clickTargets (after `runsHere ? ... :`) is `AISetupRows.clickTargets()`, or a phone file (Sources/App/Phone*,
Sources/Features/*Phone*/) calls it. Round 7 answered `[:]` there and the two checks lost the controls (lead-tools/audit/reds/root-round10)."""
import os
import re

MODEL = "Sources/Features/FirstStart/FirstStartModel.swift"
FEATURE = "Sources/Features/FirstStart/FirstStartFeature.swift"
LIMIT = re.compile(r"static let runsHere: Bool = \{\s*#if os\(macOS\)\s*return true\s*#else\s*return false\s*#endif\s*\}\(\)")
OPEN = re.compile(r"func open\(\) \{\s*guard Self\.runsHere else")
AI_CLICKS = "AISetupRows.clickTargets()"
PHONE_SIDE = re.compile(r"func clickTargets\(\)[^\n]*runsHere \? [^:\n]+ : AISetupRows\.clickTargets\(\)")
DOORS = {"view": r"func view\(for slot[^\n]*\n[^\n]*runsHere", "keys": r"func keyBindings\(\)[^\n]*\n\s*guard FirstStartModel\.runsHere",
         "typed words": r"func typeText\([^\n]*runsHere", "clicks": r"func clickTargets\(\)[^\n]*runsHere", "palette": r"func paletteCommands\(\)[^\n]*runsHere"}


def source_cases(root):
    def read(rel):
        p = os.path.join(root, rel)
        return open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    model, feature = read(MODEL), read(FEATURE)
    if not model and not feature:
        return [("R8", "PASS", "no first-start flow in this tree")]
    miss = ([] if LIMIT.search(model) else ["the limit line runsHere (macOS only)"]) + ([] if OPEN.search(model) else ["open() guarded by runsHere"])
    miss += ["the %s door reads runsHere" % k for k, rx in DOORS.items() if not re.search(rx, feature)]
    return [("R8", "FAIL" if miss else "PASS", "the Mac's first-start flow is closed on the phone at %s (runsHere) and every door of %s" % (MODEL, FEATURE)
             if not miss else "missing: " + "; ".join(miss)), ai_clicks_case(root, feature)]


def phone_files(root):
    """The phone's own Swift files: Sources/App/Phone*.swift and every Sources/Features/*Phone*/ folder."""
    out = []
    app = os.path.join(root, "Sources", "App")
    if os.path.isdir(app):
        out += [os.path.join(app, f) for f in os.listdir(app) if f.startswith("Phone") and f.endswith(".swift")]
    feats = os.path.join(root, "Sources", "Features")
    if os.path.isdir(feats):
        for d in os.listdir(feats):
            if "Phone" in d:
                for base, _, files in os.walk(os.path.join(feats, d)):
                    out += [os.path.join(base, f) for f in files if f.endswith(".swift")]
    return sorted(out)


def ai_clicks_case(root, feature):
    """R9: the AI setup's click targets are registered on the phone (round 10)."""
    if PHONE_SIDE.search(feature):
        return ("R9", "PASS", "the phone side of %s clickTargets registers %s" % (FEATURE, AI_CLICKS))
    hits = [os.path.relpath(p, root) for p in phone_files(root) if AI_CLICKS in open(p, encoding="utf-8").read()]
    if hits:
        return ("R9", "PASS", "a phone file registers %s: %s" % (AI_CLICKS, ", ".join(hits)))
    return ("R9", "FAIL", "no registration of %s on the phone: the phone side of %s clickTargets does not name it and no phone file calls it, so "
            "ai-setup.preview.<need>.<state> has nothing to click (settingsphone, searchphone)" % (AI_CLICKS, FEATURE))


def driven_cases(phone):
    """The phone at first launch on the real engine: the Mac's flow not active, the welcome's word, the welcome's first step."""
    import onestack
    try:
        state = (phone.rows("mac-first-start.state") or [{}])[0].get("active")
        word = onestack.wait_for(phone, None, "iphone-welcome-accounts")
        step = onestack.wait_for(phone, ("iphone-welcome.step", "step"), "first")
    except Exception as e:  # noqa: BLE001 - a refusal is this case's NOT JUDGED, with its words
        return [("D:first-start-closed", "NOT JUDGED", str(e))]
    ok = not state and word == "iphone-welcome-accounts" and step == "first"
    return [("D:first-start-closed", "PASS" if ok else "FAIL", "Mac first-start active %r, screen word %r, welcome step %r (want False/absent, "
             "'iphone-welcome-accounts', 'first')" % (state, word, step))]


def run_mode(root):
    """run.py --first-start: R8, then the driven case on the PHONE's socket (WHOOSH_IPHONE_SOCKET_DIR in a shared launch, else WHOOSH_SOCKET_DIR)."""
    import addsheet   # R10, round 10c: the Add account sheet leaves the phone's word as it found it
    rows = source_cases(root) + addsheet.source_cases(root)
    d = os.environ.get("WHOOSH_IPHONE_SOCKET_DIR") or os.environ.get("WHOOSH_SOCKET_DIR", "")
    if not d or not os.path.exists(os.path.join(d, "whoosh.sock")):
        return rows + [("D:first-start-closed", "NOT JUDGED", "no phone app socket: run in a shared launch (kind s) with the welcome NOT left")]
    import sys
    sys.path.insert(0, os.path.join(root, "journeys"))
    from lib.ctl import Ctl  # noqa: E402 - journeys/lib, the socket client every check uses
    phone = Ctl(d).connect()
    try:
        return rows + driven_cases(phone)
    finally:
        phone.close()
