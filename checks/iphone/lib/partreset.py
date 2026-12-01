"""R10 (root round 16l): `fixture reset` clears every phone part's own screen state. A SOURCE case of the registry's checks (run.py --routes).

The test engine's reset (FixtureEvents.reset, `whoosh.fixture.reset`) puts its own data back; probes-check proves that for FixtureCore's stored
properties. A part's screen state lives in the part (`<Name>.shared`), and the reset reaches it only when the part registers a hook. Round 18: the inbox
held select mode across the runner's reset ("3 selected" on 7 later pictures) because it had none.

A part is a folder under Sources/Features with a `<Folder>Registration.swift`. It holds screen state when one of its files declares a type with a
`static let shared` instance. Such a part PASSES when one of its files observes the reset:

    NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
        MainActor.assumeIsolated { <State>.shared.fixtureReset() }
    }

(the form of Sources/Features/MailboxesPhone/MailboxesPhoneState.swift:20-21; the literal name "whoosh.fixture.reset" counts too), or when its
registration file carries the marker below. The `leave` closure of `PhoneRegistry.addScreen` is NOT a reset: it runs only when the reset pops the
part's route, and a route the reset keeps (the inbox) or a state set while the route was not pushed stays. A hook on `queue: .main` runs a turn
late, after the next socket command can land (PhoneRouter.swift's reset observer says so), and is red as LATE HOOK. A part that needs no hook says so
in its OWN registration file, on a line of its own:

    // fixture-reset: none, <the reason>

A marker with no reason is refused. The list printed names, per part, the state objects found, its verdict (hook, exempt, LATE HOOK, NO HOOK),
the hook's file and line, and whether its screen is on the reset's own path.
"""
import glob
import os
import re

HOOK = re.compile(r'addObserver\(forName:\s*(?:FixtureEvents\.name\("reset"\)|Notification\.Name\("whoosh\.fixture\.reset"\)),\s*object:\s*[^,]+,\s*queue:\s*([^)]+?)\)')
# The exemption, in the part's OWN registration file: `// fixture-reset: none, <reason>` (a marker with no reason is refused)
MARKER = re.compile(r"^[ \t]*//[ \t]*fixture-reset:[ \t]*none[ \t]*,?([^\n]*)$", re.M)
SHARED = re.compile(r"(?:class|struct|enum|actor)\s+(\w+)[^{]*\{(?:(?!\n(?:final |public |@\w+ )*(?:class|struct|enum|actor) ).)*?static\s+(?:let|var)\s+shared\s*=",
                    re.S)
ADD = re.compile(r'PhoneRegistry\.addScreen\(surface:\s*"([^"]*)"')
# Root round 16p: parts the phone's screens read that register no screen and have no registration file, so the scan by registration file
# cannot find them; each is scanned as a part all the same (its folder, its reason to be here).
UNREGISTERED = {"Spine": "the app's mirror of the core's streams: the thread's cards, the inbox lists and the sync screens read it"}
RESET_PATH = ["iphone-inbox"]   # PhoneRoutes.swift: PhoneNav().path = [.inbox]; the reset keeps it, so its leave never runs



def code(text):
    return "\n".join(re.sub(r"//.*$", "", l) for l in text.splitlines())


def parts(root):
    """[(folder, [state types], has hook, [surfaces], hook file or None)] for every folder with a registration file."""
    out = []
    regs = [r for r in sorted(glob.glob(os.path.join(root, "Sources", "Features", "*", "*Registration.swift")))
            if os.path.basename(r) == os.path.basename(os.path.dirname(r)) + "Registration.swift"]
    regs += [os.path.join(root, "Sources", "Features", f, f + "Registration.swift") for f in sorted(UNREGISTERED)
             if os.path.isdir(os.path.join(root, "Sources", "Features", f))]
    for reg in regs:
        folder_path = os.path.dirname(reg)
        folder = os.path.basename(folder_path)
        states, hook, late, surfaces = [], None, None, []
        for f in sorted(glob.glob(os.path.join(folder_path, "*.swift"))):
            text = code(open(f, encoding="utf-8").read())
            states += [m.group(1) for m in SHARED.finditer(text)]
            for m in HOOK.finditer(text):
                where = "%s:%d" % (os.path.relpath(f, root), text[:m.start()].count("\n") + 1)
                if m.group(1).strip() == "nil":
                    hook = hook or where
                else:
                    late = late or "%s (queue: %s)" % (where, m.group(1).strip())
            surfaces += ADD.findall(text)
        marker = MARKER.search(open(reg, encoding="utf-8").read()) if os.path.exists(reg) else None
        reason = marker.group(1).strip() if marker else None
        out.append((folder, sorted(set(states)), hook, late, surfaces, reason))
    return out


def source_cases(root):
    """[("R10", verdict, detail)] and the printed list (one line per part holding state)."""
    rows, missing, late_only, bad_marker, listing = parts(root), [], [], [], []
    for folder, states, hook, late, surfaces, reason in rows:
        if reason is not None and not reason:
            bad_marker.append(folder)
        if not states:
            continue
        on_path = [s for s in surfaces if s in RESET_PATH]
        if hook:
            verdict, where = "hook", hook
        elif reason:
            verdict, where = "exempt: " + reason, None
        elif late:
            verdict, where = "LATE HOOK", late
        else:
            verdict, where = "NO HOOK", None
        listing.append("R10 list: %s | %s | state %s | screens %s%s" % (
            folder, verdict, ", ".join(states), ", ".join(surfaces) or "none (no screen registered)",
            " | on the reset's path: %s" % ", ".join(on_path) if on_path else "") + (" | %s" % where if where else ""))
        if not hook and not reason:
            (late_only if late else missing).append(folder)
    ok = not missing and not late_only and not bad_marker
    parts_bad = []
    if missing:
        parts_bad.append("no reset hook and no marker: " + ", ".join(missing))
    if late_only:
        parts_bad.append("a hook with a queue (it runs a turn late, after the next socket command can land; use queue: nil): " + ", ".join(late_only))
    if bad_marker:
        parts_bad.append("`// fixture-reset: none` with no reason: " + ", ".join(bad_marker))
    detail = ("every part holding screen state observes the reset at once or is exempt with a reason (%d parts)" % len(listing) if ok else "; ".join(parts_bad))
    return [("R10", "PASS" if ok else "FAIL", detail)], listing


def selftest():
    """A stand-in tree: one part with a state and a hook, one with a state and none, one exempt, one with no state."""
    import shutil
    import tempfile
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)

    def tree(files):
        d = tempfile.mkdtemp(prefix="partreset-")
        for rel, text in files.items():
            p = os.path.join(d, "Sources", "Features", rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w", encoding="utf-8").write(text)
        return d
    reg = 'enum %sRegistration { static func register() { PhoneRegistry.addScreen(surface: "iphone-%s", overlay: nil, door: []) { _ in X() } } }\n'
    state = "@MainActor @Observable\nfinal class %sState {\n    static let shared = %sState()\n    var selecting = false\n}\n"
    hook = ('enum %sHook { static func arm() { NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) '
            '{ _ in MainActor.assumeIsolated { %sState.shared.selecting = false } } } }\n')
    files = {"AaPhone/AaPhoneRegistration.swift": reg % ("AaPhone", "aa"), "AaPhone/AaPhoneState.swift": state % ("Aa", "Aa"),
             "AaPhone/AaHook.swift": hook % ("Aa", "Aa"),
             "BbPhone/BbPhoneRegistration.swift": reg % ("BbPhone", "bb"), "BbPhone/BbPhoneState.swift": state % ("Bb", "Bb"),
             "CcPhone/CcPhoneRegistration.swift": reg % ("CcPhone", "cc")}
    d = tree(files)
    try:
        cases, listing = source_cases(d)
        ok("a part with state and no hook is red, named (%s)" % cases[0][2], cases[0][1] == "FAIL" and "BbPhone" in cases[0][2] and "AaPhone" not in cases[0][2])
        ok("the list names each part holding state, with its verdict (%d lines)" % len(listing),
           any("AaPhone | hook | state AaState" in l for l in listing) and any("BbPhone | NO HOOK | state BbState" in l for l in listing)
           and not any("CcPhone" in l for l in listing))
        marked = dict(files)
        marked["BbPhone/BbPhoneRegistration.swift"] = "// fixture-reset: none, its state is rebuilt from the core on every appearance\n" + reg % ("BbPhone", "bb")
        d3 = tree(marked)
        try:
            cases, listing = source_cases(d3)
        finally:
            shutil.rmtree(d3)
        ok("a marker with its reason in the part's own registration turns the case green", cases[0][1] == "PASS" and any("BbPhone | exempt:" in l for l in listing))
        marked["BbPhone/BbPhoneRegistration.swift"] = "// fixture-reset: none\n" + reg % ("BbPhone", "bb")
        d3 = tree(marked)
        try:
            cases, _ = source_cases(d3)
        finally:
            shutil.rmtree(d3)
        ok("a marker without a reason is refused", cases[0][1] == "FAIL" and "with no reason: BbPhone" in cases[0][2])
        late = dict(files)
        late["BbPhone/BbHook.swift"] = (hook % ("Bb", "Bb")).replace("queue: nil", "queue: .main")
        d3 = tree(late)
        try:
            cases, listing = source_cases(d3)
        finally:
            shutil.rmtree(d3)
        ok("a hook on queue .main is late and red, named", cases[0][1] == "FAIL" and "use queue: nil): BbPhone" in cases[0][2]
           and any("BbPhone | LATE HOOK" in l for l in listing))
        files["AaPhone/AaHook.swift"] = "// " + hook % ("Aa", "Aa")
        d2 = tree(files)
        try:
            cases, _ = source_cases(d2)
            ok("a hook left in a comment is no hook", cases[0][1] == "FAIL" and "AaPhone" in cases[0][2])
        finally:
            shutil.rmtree(d2)
    finally:
        shutil.rmtree(d)
    print("partreset selftest: %d cases, %d failed" % (n, bad))
    return bad


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv:
        sys.exit(1 if selftest() else 0)
    root = sys.argv[sys.argv.index("--root") + 1] if "--root" in sys.argv else os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    cases, listing = source_cases(root)
    print("\n".join(listing))
    for c, v, d in cases:
        print("%s %s: %s" % (v, c, d))
    print("%d checks, %d failed, 0 not judged" % (len(cases), sum(v == "FAIL" for _, v, _ in cases)))
    sys.exit(1 if any(v == "FAIL" for _, v, _ in cases) else 0)
