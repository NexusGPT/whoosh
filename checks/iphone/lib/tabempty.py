"""`fixture tab-empty <tab id>`: one inbox tab holds no mail and no count (root round 16ad; drawn frame 14, Needs Reply chosen and empty offline).

SOURCE half (no app): the code says it.
  T1 verb-routes            FixtureVerbs.swift routes `tab-empty <id>` (phone test copies, `#if os(iOS)`) to `f.emptyTab(a[1])`, refuses an unknown id
  T2 tab-holds-nothing      FixtureCore.swift: `belongs` answers false for an emptied tab FIRST (its list is empty), `tabCount` answers 0 unread, 0 waiting
  T3 reset-puts-it-back     FixtureReset.swift empties `emptiedTabs` again
DRIVEN half (the phone test copy, $WHOOSH_SOCKET_DIR), from a `fixture reset`:
  E1 the-tab-empties        `split_tab/needs-reply/count` above 0, then `fixture tab-empty needs-reply`: count 0 and unread 0
  E2 others-keep-their-mail `split_tab/updates/count` and `split_tab/primary/count` the same before and after
  E3 reset-puts-it-back     `fixture reset`: needs-reply's count is its first figure again
  E4 unknown-id-refused     `fixture tab-empty zz-no-tab` is refused in words

  python3 checks/iphone/lib/tabempty.py              both halves; without a socket the driven cases are NOT JUDGED (exit 1)
  python3 checks/iphone/lib/tabempty.py --selftest   the source half on broken copies and the driven half on a stand-in, each red on its mutant
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

VERBS = "Sources/ControlSocket/FixtureVerbs.swift"
CORE = "Sources/CoreBridge/FixtureCore.swift"
RESET = "Sources/CoreBridge/FixtureReset.swift"
TAB = "needs-reply"


def read(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return "\n".join(l.split("//")[0] for l in f.read().splitlines())


def source_cases(root):
    verbs, core, reset = read(root, VERBS), read(root, CORE), read(root, RESET)
    i = verbs.find('case ("tab-empty", 2):')
    gated = 0 <= verbs.rfind("#if os(iOS)", 0, i) and verbs.find("#endif", i) > i
    routes = gated and "guard f.emptyTab(a[1]) else { throw ControlFailure(" in verbs[i:i + 400]
    b = core.find("func belongs(_ id: String, toTab tabId: String) -> Bool {")
    first = core[b:b + 200].split("\n")[1].strip() if b >= 0 else ""
    holds = first == "if emptiedTabs.contains(tabId) { return false }" and \
        "if emptiedTabs.contains(tabId) { return TabCounts(tabId: tabId, unread: 0, waiting: 0) }" in core
    back = "emptiedTabs = []" in reset
    return [("T1 verb-routes", "PASS" if routes else "FAIL", "the phone-only verb calls emptyTab and refuses an unknown id: %s" % routes),
            ("T2 tab-holds-nothing", "PASS" if holds else "FAIL", "belongs answers false first for an emptied tab, tabCount answers zero: %s" % holds),
            ("T3 reset-puts-it-back", "PASS" if back else "FAIL", "fixture reset empties emptiedTabs: %s" % back)]


def driven_cases(ctl):
    def count(tab, what="count"):
        return ctl.core("split_tab/%s/%s" % (tab, what))
    out = []
    ctl.send("fixture", "reset")
    first, upd, pri = count(TAB), count("updates"), count("primary")
    if not first:
        why = "split_tab/%s/count reads %r after a reset: the tab holds no mail to empty" % (TAB, first)
        return [(c, "NOT JUDGED", why) for c in ("E1 the-tab-empties", "E2 others-keep-their-mail", "E3 reset-puts-it-back", "E4 unknown-id-refused")]
    ctl.send("fixture", "tab-empty", TAB)
    n, u = count(TAB), count(TAB, "unread")
    out.append(("E1 the-tab-empties", "PASS" if (n == 0 and not u) else "FAIL", "%s: count %r then %r, unread %r" % (TAB, first, n, u)))
    same = count("updates") == upd and count("primary") == pri
    out.append(("E2 others-keep-their-mail", "PASS" if same else "FAIL", "updates %r -> %r, primary %r -> %r" % (upd, count("updates"), pri, count("primary"))))
    ctl.send("fixture", "reset")
    again = count(TAB)
    out.append(("E3 reset-puts-it-back", "PASS" if again == first else "FAIL", "%s after the reset: %r (first %r)" % (TAB, again, first)))
    try:
        ctl.send("fixture", "tab-empty", "zz-no-tab")
        out.append(("E4 unknown-id-refused", "FAIL", "`fixture tab-empty zz-no-tab` was taken"))
    except Unreadable as e:
        out.append(("E4 unknown-id-refused", "PASS", "refused: %s" % str(e)[:100]))
    return out


def report(rows):
    for cid, verdict, detail in rows:
        print("%s %s: %s" % (verdict, cid, detail))
    failed = sum(v == "FAIL" for _, v, _ in rows)
    nj = sum(v == "NOT JUDGED" for _, v, _ in rows)
    print("%d checks, %d failed, %d not judged" % (len(rows), failed, nj))
    return 1 if failed or nj else 0


class StandIn:
    """The engine's tabs as counts; broken copies say how the verb can fail."""
    BASE = {TAB: 4, "updates": 7, "primary": 20}

    def __init__(self, mut=None):
        self.mut, self.emptied, self.extra = mut, set(), {}

    def send(self, verb, *args):
        if args[0] == "reset":
            if self.mut != "reset-keeps-it":
                self.emptied = set()
            return {}
        if args[0] == "tab-empty":
            if args[1] not in self.BASE:
                if self.mut == "unknown-taken":
                    return {}
                raise Unreadable("no tab %s in the test engine" % args[1])
            if self.mut == "verb-does-nothing":
                return {}
            self.emptied.add(args[1])
            if self.mut == "empties-every-tab":
                self.emptied |= set(self.BASE)
            return {}
        raise Unreadable("not modelled")

    def core(self, path):
        _, tab, what = path.split("/")
        if tab in self.emptied:
            return 0
        return self.BASE[tab] if what == "count" else 1


MUTANTS = {"verb-does-nothing": "E1 the-tab-empties", "empties-every-tab": "E2 others-keep-their-mail", "reset-keeps-it": "E3 reset-puts-it-back",
           "unknown-taken": "E4 unknown-id-refused"}
SOURCE_MUTANTS = {
    "verb-on-the-mac": (VERBS, "        #if os(iOS)\n        case (\"tab-empty\", 2):", "        case (\"tab-empty\", 2):", "T1 verb-routes"),
    "belongs-ignores-it": (CORE, "        if emptiedTabs.contains(tabId) { return false }", "", "T2 tab-holds-nothing"),
    "count-stays": (CORE, "            if emptiedTabs.contains(tabId) { return TabCounts(tabId: tabId, unread: 0, waiting: 0) }", "", "T2 tab-holds-nothing"),
    "reset-forgets-it": (RESET, "; emptiedTabs = []", "", "T3 reset-puts-it-back"),
}


def selftest():
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    src = source_cases(ROOT)
    ok("the source half is green on this tree (%s)" % [d for _, v, d in src if v != "PASS"], all(v == "PASS" for _, v, _ in src))
    for mut, (rel, old, new, cid) in SOURCE_MUTANTS.items():
        d = tempfile.mkdtemp(prefix="tabempty-")
        try:
            for r in (VERBS, CORE, RESET):
                os.makedirs(os.path.dirname(os.path.join(d, r)), exist_ok=True)
                shutil.copy(os.path.join(ROOT, r), os.path.join(d, r))
            p = os.path.join(d, rel)
            text = open(p, encoding="utf-8").read()
            assert old in text, "selftest bug: %s: its text moved" % mut
            open(p, "w", encoding="utf-8").write(text.replace(old, new, 1))
            got = {c: v for c, v, _ in source_cases(d)}
        finally:
            shutil.rmtree(d)
        ok("broken copy %s turns %s red" % (mut, cid), got.get(cid) == "FAIL")
    clean = driven_cases(StandIn())
    ok("the stand-in is green on every driven case (%s)" % [(c, d) for c, v, d in clean if v != "PASS"], all(v == "PASS" for _, v, _ in clean))
    for mut, cid in MUTANTS.items():
        got = {c: v for c, v, _ in driven_cases(StandIn(mut))}
        ok("stand-in broken copy %s turns %s red" % (mut, cid), got.get(cid) == "FAIL")
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    rows = source_cases(ROOT)
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        sys.exit(report(rows + [(cid, "NOT JUDGED", str(e)) for cid in ("E1 the-tab-empties", "E2 others-keep-their-mail", "E3 reset-puts-it-back",
                                                                            "E4 unknown-id-refused")]))
    try:
        sys.exit(report(rows + driven_cases(c)))
    finally:
        c.close()
