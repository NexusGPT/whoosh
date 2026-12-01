"""The open thread's folded mails serve their first words on the phone (root, 20 Nov; drawn frame 23 `.fold`; the Mac stays frozen at "").

SOURCE half (no app):
  P1 file-read          FixtureFile.ThreadMessage decodes `first_line`
  P2 served-on-phone    the open-thread branch of `message(messageId:)` serves `openThreadPreviewLocked(tm)`, which is `tm.first_line ?? ""` under
                        `#if os(iOS)` and "" on the Mac (FixtureCoreThreadPreview.swift)
  P3 one-source         the state path `message/<id>/preview` (phone only) reads the same function, `servedPreviewLocked`
DRIVEN half (the phone test copy, $WHOOSH_SOCKET_DIR), after a `fixture reset`:
  D1 first-words        `message/thr-01-m1/preview` is the sample's first line of thr-01-m1 (docs/design/fixtures/mac-main-sample.json open_thread)
  D2 both-folded-mails  the same for thr-01-m2

  python3 checks/iphone/lib/threadpreview.py              both halves; without a socket the driven cases are NOT JUDGED (exit 1)
  python3 checks/iphone/lib/threadpreview.py --selftest   the source half on broken copies and the driven half on a stand-in, each red on its mutant
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

FILE = "Sources/CoreBridge/FixtureFile.swift"
CORE = "Sources/CoreBridge/FixtureCore.swift"
PREV = "Sources/CoreBridge/FixtureCoreThreadPreview.swift"
SAMPLE = os.path.join(ROOT, "docs", "design", "fixtures", "mac-main-sample.json")
DRIVEN = ("D1 first-words", "D2 both-folded-mails")


def read(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return "\n".join(l.split("//")[0] for l in f.read().splitlines())


def first_lines():
    with open(SAMPLE, encoding="utf-8") as f:
        t = json.load(f)["open_thread"]
    return {m["id"]: m["first_line"] for m in t["messages"] if m.get("folded") and m.get("first_line")}


def source_cases(root):
    file_, core, prev = read(root, FILE), read(root, CORE), read(root, PREV)
    p1 = "var first_line: String? = nil" in file_
    i = prev.find("func openThreadPreviewLocked(")
    body = prev[i:i + 260] if i >= 0 else ""
    p2 = ("preview: openThreadPreviewLocked(tm)" in core and "#if os(iOS)\n        return tm.first_line ?? \"\"\n        #else\n        return \"\"" in body)
    p3 = 'case "preview": return servedPreviewLocked(p[1])' in core and "return openThreadPreviewLocked(tm)" in prev
    return [("P1 file-read", "PASS" if p1 else "FAIL", "ThreadMessage decodes first_line: %s" % p1),
            ("P2 served-on-phone", "PASS" if p2 else "FAIL", "message(messageId:) serves the first line on the phone, \"\" on the Mac: %s" % p2),
            ("P3 one-source", "PASS" if p3 else "FAIL", "message/<id>/preview reads the same function: %s" % p3)]


def driven_cases(ctl):
    want = first_lines()
    ctl.send("fixture", "reset")
    out = []
    for cid, mid in zip(DRIVEN, ("thr-01-m1", "thr-01-m2")):
        got = ctl.core("message/%s/preview" % mid)
        out.append((cid, "PASS" if got == want.get(mid) else "FAIL", "%s: preview %r (the sample's first line %r)" % (mid, got, want.get(mid))))
    return out


def report(rows):
    for cid, verdict, detail in rows:
        print("%s %s: %s" % (verdict, cid, detail))
    failed = sum(v == "FAIL" for _, v, _ in rows)
    nj = sum(v == "NOT JUDGED" for _, v, _ in rows)
    print("%d checks, %d failed, %d not judged" % (len(rows), failed, nj))
    return 1 if failed or nj else 0


class StandIn:
    def __init__(self, mut=None):
        self.mut = mut

    def send(self, verb, *args):
        return {}

    def core(self, path):
        mid = path.split("/")[1]
        if self.mut == "serves-empty":
            return ""
        if self.mut == "second-missed" and mid == "thr-01-m2":
            return ""
        return first_lines().get(mid)


MUTANTS = {"serves-empty": "D1 first-words", "second-missed": "D2 both-folded-mails"}
SOURCE_MUTANTS = {
    "not-decoded": (FILE, "        var first_line: String? = nil }", "        }", "P1 file-read"),
    "served-empty": (PREV, "        return tm.first_line ?? \"\"\n", "        return \"\"\n", "P2 served-on-phone"),
    "mac-too": (PREV, "        #if os(iOS)\n        return tm.first_line ?? \"\"\n        #else\n        return \"\"\n        #endif\n",
                "        return tm.first_line ?? \"\"\n", "P2 served-on-phone"),
    "path-elsewhere": (CORE, 'case "preview": return servedPreviewLocked(p[1])', 'case "preview": return ""', "P3 one-source"),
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
    ok("the sample holds both first lines (%s)" % sorted(first_lines()), sorted(first_lines()) == ["thr-01-m1", "thr-01-m2"])
    for mut, (rel, old, new, cid) in SOURCE_MUTANTS.items():
        d = tempfile.mkdtemp(prefix="threadpreview-")
        try:
            for r in (FILE, CORE, PREV):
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
        sys.exit(report(rows + [(cid, "NOT JUDGED", str(e)) for cid in DRIVEN]))
    try:
        sys.exit(report(rows + driven_cases(c)))
    finally:
        c.close()
