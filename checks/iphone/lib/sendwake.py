"""The test engine announces a send's end by itself, on the phone only (root round 16k). Needs no running app, no build and no simulator.

The real engine ticks its outbox on a timer and forwards each tick (core/crates/engine/src/outbox_tick.rs). The test engine settled the outbox only
when a command or a read came, so a reply's card stayed on "sending" after its window. FixtureCoreSendWake.swift now wakes once at each waiting
entry's due time and emits what settled. The Mac is frozen: the wake-up is compiled for iOS only. This check fails, naming the place, when:

  wake-under-ios-guard      FixtureCoreSendWake.swift defines `wakeAtDueLocked` and `settleDue` inside `#if os(iOS)` ... `#endif`
  wake-settles-and-emits    `settleDue` calls `settleOutboxLocked()` and then `emit()`
  undoable-send-wakes       FixtureCore.swift `queueSendLocked` calls `wakeAtDueLocked(` inside an `#if os(iOS)` block
  scheduled-send-wakes      FixtureCore.swift `scheduleLocked` calls `wakeAtDueLocked(` inside an `#if os(iOS)` block
  no-wake-on-the-mac        no call of `wakeAtDueLocked` or `settleDue` anywhere under Sources/ outside an `#if os(iOS)` block

It reads source text: it proves the code says these things, not that a built phone emits them (the reply and open mail checks do that).

  python3 checks/iphone/lib/sendwake.py [--root <repo copy>]   one line per case, then the totals line `N checks, F failed, U not judged`
  python3 checks/iphone/lib/sendwake.py --selftest              green on this copy, and each MUTANTS row turns its own case red
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
WAKE = "Sources/CoreBridge/FixtureCoreSendWake.swift"
CORE = "Sources/CoreBridge/FixtureCore.swift"
CASES = ("wake-under-ios-guard", "wake-settles-and-emits", "undoable-send-wakes", "scheduled-send-wakes", "no-wake-on-the-mac")


def code(text):
    return "\n".join(re.sub(r"//.*$", "", l) for l in text.splitlines())


def ios_spans(text):
    """[(start line, end line)] of each `#if os(iOS)` block (no nesting is used in these files)."""
    lines, out, start = text.splitlines(), [], None
    for i, l in enumerate(lines):
        t = l.strip()
        if t.startswith("#if") and "os(iOS)" in t and "macOS" not in t:
            start = i
        elif t.startswith("#endif") and start is not None:
            out.append((start, i))
            start = None
    return out


def inside(spans, i):
    return any(a < i < b for a, b in spans)


def body_of(text, func):
    """The text of a func from its signature to the next top-level-in-type `func` (enough for these short functions)."""
    m = re.search(r"func %s\(" % re.escape(func), text)
    if not m:
        return None
    rest = text[m.start():]
    n = re.search(r"\n    (?:///.*\n    )*(?:public |private |static )*func ", rest[1:])
    return rest[: n.start() + 1] if n else rest


def judge(root):
    rows = []

    def case(cid, ok, detail):
        rows.append((cid, "PASS" if ok else "FAIL", detail))
    try:
        wake = open(os.path.join(root, WAKE), encoding="utf-8").read()
    except OSError:
        wake = ""
    core = open(os.path.join(root, CORE), encoding="utf-8").read()
    wl = code(wake).splitlines()
    ws = ios_spans(code(wake))
    defs = [i for i, l in enumerate(wl) if re.search(r"func (wakeAtDueLocked|settleDue)\(", l)]
    case(CASES[0], len(defs) == 2 and all(inside(ws, i) for i in defs),
         "%s: %d of 2 definitions, inside #if os(iOS): %s" % (WAKE, len(defs), [inside(ws, i) for i in defs]))
    sd = code(body_of(wake, "settleDue") or "")
    a, b = sd.find("settleOutboxLocked()"), sd.find("emit()")
    case(CASES[1], a >= 0 and b > a, "settleDue: settleOutboxLocked at %d, emit at %d" % (a, b))
    cc = code(core)
    cl, cs = cc.splitlines(), ios_spans(cc)
    for cid, func in ((CASES[2], "queueSendLocked"), (CASES[3], "scheduleLocked")):
        body = code(body_of(core, func) or "")
        start = cc.find(body) if body else -1
        first = cc[:start].count("\n") if start >= 0 else 0
        calls = [first + i for i, l in enumerate(body.splitlines()) if "wakeAtDueLocked(" in l]
        case(cid, bool(calls) and all(inside(cs, i) for i in calls), "%s: %d call(s) of wakeAtDueLocked, inside #if os(iOS): %s" % (
            func, len(calls), [inside(cs, i) for i in calls]))
    outside = []
    for dirpath, _, files in os.walk(os.path.join(root, "Sources")):
        for name in files:
            if not name.endswith(".swift"):
                continue
            path = os.path.join(dirpath, name)
            text = code(open(path, encoding="utf-8").read())
            spans = ios_spans(text)
            for i, l in enumerate(text.splitlines()):
                if re.search(r"\b(wakeAtDueLocked|settleDue)\(", l) and not inside(spans, i):
                    outside.append("%s:%d" % (os.path.relpath(path, root), i + 1))
    case(CASES[4], not outside, "uses outside #if os(iOS): %s" % (outside or "none"))
    return rows


def report(rows):
    for cid, v, d in rows:
        print("%s %s: %s" % (v, cid, d))
    failed = sum(v == "FAIL" for _, v, _ in rows)
    print("%d checks, %d failed, 0 not judged" % (len(rows), failed))
    return 1 if failed else 0


MUTANTS = {   # name: (file, text, replacement, the case it must turn red)
    "wake-file-unguarded": (WAKE, "#if os(iOS)\n", "", "wake-under-ios-guard"),
    "no-emit": (WAKE, "        if settled { emit() }\n", "", "wake-settles-and-emits"),
    "send-call-unguarded": (CORE, "        #if os(iOS)\n        wakeAtDueLocked(now + ", "        wakeAtDueLocked(now + ", "no-wake-on-the-mac"),
    "send-call-gone": (CORE, "        wakeAtDueLocked(now + Int64(WhooshConstants.UNDO_SEND_DEFAULT_S) * 1000)", "        _ = 0", "undoable-send-wakes"),
    "scheduled-call-gone": (CORE, "        wakeAtDueLocked(atMs)", "        _ = 0", "scheduled-send-wakes"),
}


def broken_copy(base, rel, old, new):
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix="sendwake-")
    for p in (WAKE, CORE):
        os.makedirs(os.path.join(d, os.path.dirname(p)), exist_ok=True)
        shutil.copy(os.path.join(base, p), os.path.join(d, p))
    path = os.path.join(d, rel)
    text = open(path, encoding="utf-8").read()
    if old not in text:
        raise SystemExit("selftest bug: %r not in %s" % (old[:40], rel))
    open(path, "w", encoding="utf-8").write(text.replace(old, new, 1))
    return d


def selftest():
    import shutil
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    clean = judge(ROOT)
    ok("this copy is green (%s)" % [c for c, v, _ in clean if v != "PASS"], all(v == "PASS" for _, v, _ in clean))
    for mut, (rel, old, new, cid) in MUTANTS.items():
        d = broken_copy(ROOT, rel, old, new)
        try:
            got = {c: v for c, v, _ in judge(d)}
        finally:
            shutil.rmtree(d)
        ok("broken copy %s turns %s red (red: %s)" % (mut, cid, sorted(c for c, v in got.items() if v != "PASS")), got.get(cid) == "FAIL")
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    root = sys.argv[sys.argv.index("--root") + 1] if "--root" in sys.argv else ROOT
    sys.exit(report(judge(root)))
