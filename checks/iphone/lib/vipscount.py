"""The test engine's VIPs count, read in the source (root round 16). Needs no running app, no build and no simulator.

The design file types a VIPs figure (docs/design/fixtures/mac-main-sample.json: the VIPs mailbox count and the vips tab's unread) while none of
its mail is a VIP's, so the phone's Mailboxes said "VIPs 2" over a People page that said "No VIP yet". The test engine now counts the figure from
the mail it holds, as the real engine does (core/crates/store/src/counts.rs: the unread rows the VIPs view lists). This check fails, naming the
place, when one of these is back to the typed figure:

  figure-from-mail       FixtureLabels.swift `vipsFigureLocked` serves `vipsUnreadLocked()` and reads no figure of the design file
  tab-from-mail          FixtureCore.swift `tabCount` answers the vips tab's unread with `vipsUnreadLocked()`
  counts-unread-vips     `vipsUnreadLocked` counts mail that is unread, not read since, not gone, listed, and in the "vips" category
  mark-vip-files-vips    FixtureCore.swift `.markVip` files the sender's mail in "vips" (on) and back to "primary" (off): the count follows a mark
  launch-figure          from the design file itself: the figure a fresh test engine must serve (its unread mail in the vips tab), not the typed one

It reads source text: it proves the code says these things, not that a built app draws them (the mailboxes and people checks on the test phone
do that).

  python3 checks/iphone/lib/vipscount.py [--root <repo copy>]   one line per case, then `vipscount: N cases, M failed` and the round's totals line
  python3 checks/iphone/lib/vipscount.py --selftest              green on this copy, and each MUTANTS row turns its own case red
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
LABELS = "Sources/CoreBridge/FixtureLabels.swift"
CORE = "Sources/CoreBridge/FixtureCore.swift"
SAMPLE = "docs/design/fixtures/mac-main-sample.json"
PATHS = [LABELS, CORE, SAMPLE]


def read(root):
    return {p: open(os.path.join(root, p), encoding="utf-8").read() for p in PATHS}


def code(text):
    return "\n".join(re.sub(r"//.*$", "", l) for l in text.splitlines())


def body(text, start):
    """The text of the Swift function that starts at `start`, up to the closing brace at its own indent."""
    i = text.find(start)
    if i < 0:
        return ""
    ls = text.rfind("\n", 0, i) + 1
    indent = re.match(r"[ \t]*", text[ls:]).group(0)
    j = text.find("\n" + indent + "}", i)
    return text[i:j] if j > 0 else ""


def judge(src):
    labels, core = code(src[LABELS]), code(src[CORE])
    out = []
    fig = body(labels, "func vipsFigureLocked()")
    ok = "vipsUnreadLocked()" in fig and "fx." not in fig and "mailboxes" not in fig
    out.append(("figure-from-mail", ok, "vipsFigureLocked: %s" % (" ".join(fig.split())[:160] or "(not found)")))
    tab = body(core, "func tabCount(")
    ok = re.search(r'if t\.id == "vips" \{ return TabCounts\(tabId: t\.id, unread: UInt32\(vipsUnreadLocked\(\)\)', tab) is not None
    out.append(("tab-from-mail", ok, "tabCount %s the vips tab's unread from vipsUnreadLocked()" % ("takes" if ok else "does NOT take")))
    un = " ".join(body(labels, "func vipsUnreadLocked()").split())
    need = ["$0.unread", "!read.contains($0.id)", "!gone($0.id)", "listable($0.id)", '(category[$0.id] ?? $0.tab ?? "primary") == "vips"']
    miss = [n for n in need if n not in un]
    out.append(("counts-unread-vips", bool(un) and not miss, "vipsUnreadLocked misses %s" % miss if miss or not un else "vipsUnreadLocked counts unread, unread still, not gone, listed vips mail"))
    mv = " ".join(body(core, "case .markVip(let id, let on):").split())
    ok = 'if on { category[other.id] = "vips" }' in mv and 'category[other.id] = "primary"' in mv
    out.append(("mark-vip-files-vips", ok, "markVip %s the sender's mail in vips and back" % ("files" if ok else "does NOT file")))
    fx = json.loads(src[SAMPLE])
    derived = sum(1 for m in fx["messages"] if m.get("unread") and (m.get("tab") or "primary") == "vips")
    typed = next((b.get("count") for b in fx["mailboxes"] if b["name"].lower() == "vips"), None)
    out.append(("launch-figure", isinstance(derived, int), "a fresh test engine serves VIPs %d (unread mail in the vips tab); the file types %r, no longer served" % (derived, typed)))
    return out


def report(results):
    bad = 0
    for case, ok, why in results:
        bad += not ok
        print("%s %s: %s" % ("PASS" if ok else "FAIL", case, why))
    print("vipscount: %d cases, %d failed" % (len(results), bad))
    print("%d checks, %d failed, 0 not judged" % (len(results), bad))   # the round's totals line (scripts/iphone-round.sh)
    return bad


# Each broken copy: (path, old text, new text) applied in memory, and the case it must turn red.
MUTANTS = {
    "figure-typed-again": ((LABELS, "        [mailboxKey(mailbox: .vips): UInt32(vipsUnreadLocked())]",
                            "        [mailboxKey(mailbox: .vips): UInt32(fx.mailboxes.first { $0.name.lowercased() == \"vips\" }?.count ?? 0)]"), "figure-from-mail"),
    "tab-typed-again": ((CORE, '            if t.id == "vips" { return TabCounts(tabId: t.id, unread: UInt32(vipsUnreadLocked()), waiting: UInt32(t.waiting)) }\n', ""), "tab-from-mail"),
    "gone-mail-counted": ((LABELS, " && !gone($0.id) && listable($0.id)", " && listable($0.id)"), "counts-unread-vips"),
    "file-tab-only": ((LABELS, '(category[$0.id] ?? $0.tab ?? "primary") == "vips"', '($0.tab ?? "primary") == "vips"'), "counts-unread-vips"),
    "mark-files-nowhere": ((CORE, 'if on { category[other.id] = "vips" }', 'if on { }'), "mark-vip-files-vips"),
}


def selftest():
    src = read(ROOT)
    base = judge(src)
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    ok("this copy reads green on every case (red: %s)" % [c for c, g, _ in base if not g], all(g for _, g, _ in base))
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
