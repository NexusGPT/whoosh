"""How a send ends, read in the source (root round 11). Needs no running app, no build and no simulator.

The composer used to end a send by looking for the entry's DRAFT id among the Sent rows (`wentOut`); the real engine names its sent copy
`sent-<outbox id>`, so every real send went back to "editing", and the test engine, which named its Sent rows by the draft id, hid it.
This check reads the four places that must agree and fails, naming the place, when one of them is back to the old way:

  composer-asks-the-engine       ComposerModel+Send.swift `reconcile` reads the engine's `outbox/<id>/send_state` by the entry's id
  composer-maps-the-end-states   "sent" ends on expire, "cancelled" goes back to editing, any other answer keeps counting (no third phase set)
  composer-compares-no-row-ids   no `messageId ==` and no `entryDraftId` in the send code (the old Sent-row comparison)
  test-engine-names-like-engine  FixtureLabels.swift Sent rows are `sent-<outbox id>`, the name outbox_tick.rs `join_sent` writes
  test-engine-serves-send-state  FixtureCore.swift serves `outbox/<id>/send_state` with the words sent and cancelled
  engine-still-names-so          core/crates/engine/src/outbox_tick.rs still writes `sent-{outbox_id}` and `send_state` still says sent and cancelled

It reads source text: it proves the code says these things, not that a built app does them (the lead's Mac run and the shared-drive run do that).

  python3 checks/iphone/lib/sendend.py [--root <repo copy>]   one line per case, then `sendend: N cases, M failed`; exit 1 on any FAIL
  python3 checks/iphone/lib/sendend.py --selftest              green on this copy, and each MUTANTS row turns its own case red
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SEND = "Sources/Features/ComposerMac/ComposerModel+Send.swift"
LABELS = "Sources/CoreBridge/FixtureLabels.swift"
FIXTURE = "Sources/CoreBridge/FixtureCore.swift"
ENGINE = "core/crates/engine/src/outbox_tick.rs"
CASES = ["composer-asks-the-engine", "composer-maps-the-end-states", "composer-compares-no-row-ids", "test-engine-names-like-engine",
         "test-engine-serves-send-state", "engine-still-names-so"]


def body(text, start):
    """The text of the Swift or Rust function that starts at the first match of `start`, up to its closing brace at the same indent."""
    i = text.find(start)
    if i < 0:
        return ""
    line_start = text.rfind("\n", 0, i) + 1
    indent = re.match(r"[ \t]*", text[line_start:]).group(0)
    end = text.find("\n" + indent + "}\n", i)
    return text[i:end + len(indent) + 3] if end >= 0 else text[i:]


def judge(src):
    """src: {path: text}. Returns [(case, ok, why)] in CASES order."""
    send, labels, fixture, engine = (src.get(p, "") for p in (SEND, LABELS, FIXTURE, ENGINE))
    rec = body(send, "public func reconcile(")
    ask = body(send, "static func endState(")
    out = []
    asks = "Self.endState(of: id" in rec and '"outbox/\\(id)/send_state"' in ask
    out.append((CASES[0], asks, "reconcile %s Self.endState(of: id, ...); endState %s outbox/\\(id)/send_state" % (
        "calls" if "Self.endState(of: id" in rec else "does not call", "reads" if '"outbox/\\(id)/send_state"' in ask else "does not read")))
    sent = re.search(r'case "sent":\s*expire\(m\)', rec) is not None
    cancelled = re.search(r'case "cancelled":\s*phase = \.editing', rec) is not None
    default = re.search(r"default:\s*return", rec) is not None
    phases = re.findall(r"phase = \.(\w+)", rec)
    out.append((CASES[1], sent and cancelled and default and phases == ["editing"],
                "sent->expire %s, cancelled->editing %s, default keeps counting %s, phases set in reconcile %s" % (sent, cancelled, default, phases)))
    olds = [w for w in ("messageId ==", "entryDraftId", "wentOut") if w in send]
    out.append((CASES[2], not olds, "old Sent-row comparison words in the send code: %s" % (olds or "none")))
    sent_case = re.search(r"case \.sent: return entryRows\(([^\n]*)\)\n", labels)
    named = bool(sent_case) and "sentCopy: true" in sent_case.group(1) and 'sentCopy ? "sent-\\($0.id)"' in labels
    out.append((CASES[3], named, "FixtureLabels Sent rows: %s" % (sent_case.group(0).strip() if sent_case else "no `case .sent: return entryRows(...)` line")))
    served = body(fixture, "func sendStateServed(")
    serves = '"outbox/"' in served and '"/send_state"' in served and 'state = "sent"' in served and 'state = "cancelled"' in served \
        and "sendStateServed(path)" in fixture
    out.append((CASES[4], serves, "FixtureCore sendStateServed %s, wired into state(path:) %s" % (
        "present" if served else "absent", "sendStateServed(path)" in fixture)))
    ss = body(engine, "pub fn send_state(")
    eng = 'format!("sent-{outbox_id}")' in engine and '=> ("sent"' in ss and '=> ("cancelled"' in ss
    out.append((CASES[5], eng, "engine sent copy named sent-{outbox_id} %s; send_state says sent %s, cancelled %s" % (
        'format!("sent-{outbox_id}")' in engine, '=> ("sent"' in ss, '=> ("cancelled"' in ss)))
    return out


def read(root):
    src = {}
    for p in (SEND, LABELS, FIXTURE, ENGINE):
        with open(os.path.join(root, p), encoding="utf-8") as f:
            src[p] = f.read()
    return src


def report(results):
    bad = 0
    for case, ok, why in results:
        bad += not ok
        print("%s %s: %s" % ("PASS" if ok else "FAIL", case, why))
    print("sendend: %d cases, %d failed" % (len(results), bad))
    print("%d checks, %d failed, 0 not judged" % (len(results), bad))   # the round's totals line (scripts/iphone-round.sh)
    return bad


# Each broken copy: (path, old text, new text) applied in memory, and the case it must turn red.
MUTANTS = {
    "composer-looks-in-sent": ((SEND, "switch Self.endState(of: id, m.core) {", "switch Optional(\"x\") { case _ where messageId == entryDraftId: break"),
                               "composer-asks-the-engine"),
    "silence-read-as-cancel": ((SEND, "        default: return\n        }\n    }", "        default: phase = .editing\n        }\n    }"), "composer-maps-the-end-states"),
    "sent-read-as-cancel": ((SEND, 'case "sent": expire(m)', 'case "sent": phase = .editing'), "composer-maps-the-end-states"),
    "row-id-compare-back": ((SEND, "    static func endState(", "    private func wentOut(_ m: AppModel) -> Bool { false }\n\n    static func endState("),
                            "composer-compares-no-row-ids"),
    "kind-test-engine": ((LABELS, 'sentCopy ? "sent-\\($0.id)" : $0.draft.id', "$0.draft.id"), "test-engine-names-like-engine"),
    "send-state-unwired": ((FIXTURE, "        if let served = sendStateServed(path) { return served.value }", ""), "test-engine-serves-send-state"),
    "engine-renames-copy": ((ENGINE, 'format!("sent-{outbox_id}")', 'format!("copy-{outbox_id}")'), "engine-still-names-so"),
}


def selftest():
    src = read(ROOT)
    base = judge(src)
    n = bad = 0
    def ok(name, cond):
        nonlocal n, bad
        n += 1; bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    ok("this copy reads green on every case (%s)" % ", ".join(c for c, g, _ in base if not g), all(g for _, g, _ in base))
    for name, ((path, old, new), case) in MUTANTS.items():
        if src[path].count(old) != 1:
            ok("mutant %s: its text is in %s once" % (name, path), False)
            continue
        broken = dict(src)
        broken[path] = src[path].replace(old, new)
        red = {c for c, g, _ in judge(broken) if not g}
        ok("mutant %s turns %s red (red: %s)" % (name, case, sorted(red)), case in red)
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    root = sys.argv[sys.argv.index("--root") + 1] if "--root" in sys.argv else ROOT
    sys.exit(1 if report(judge(read(root))) else 0)
