#!/usr/bin/env python3
"""Which controls no check clicks (the owner, 8 Nov 2026; standing bar: every control on a
screen is clicked once by a driven check).

The app answers a click only for an id a feature registers (FeatureModule.clickTargets). From main211 it lists them (socket verb `targets`:
the id and the feature that answers it) and, on a test copy launched with WHOOSH_CLICK_LOG=<file>, appends every id a check clicks to that file
(Sources/ControlSocket/RigClickLog.swift). So the bar is a count: the listed ids minus the clicked ids.

  python3 checks/control-coverage.py --list <out.json>          INSIDE scripts/launch-one.sh (fixture core): reads `targets` at launch and after
                                                                each screen of SCREENS is drawn (`shot <surface>`), writes the union
  python3 checks/control-coverage.py --judge <targets.json> <clicks.log> [--allow <file>]
                                                                prints, per feature, how many ids are listed, how many were clicked, and every
                                                                id nobody clicked; exit 1 when one is left that the allow file does not name
  python3 checks/control-coverage.py --selftest

An id that names one mail, one account or one row (a number, a long hex word, `thr-01`, an address) is compared by its SHAPE: that part
becomes `*`, so `mac-main.list.row.thr-07.archive` is covered by a click on any row's archive.
The allow file: one id shape per line, then ` | ` and the reason it is not clicked by a check (it leaves this Mac, it ends the copy...).
A shape with no reason is refused. The last line is `N controls, C clicked, U not clicked, A allowed`."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))

# the surfaces drawn before a read of `targets` (a table built from the state lists more once its screen is up); an unknown one is skipped
SCREENS = ["mac-main", "mac-reader", "mac-composer", "mac-quickreply", "mac-search", "mac-palette", "mac-labels", "mac-shortcuts", "mac-trainer",
           "mac-notch", "mac-add-account", "mac-first-start", "mac-welcome-accounts", "mac-entra-guide", "mac-ondeviceai", "mac-components",
           "mac-settings-general", "mac-settings-accounts", "mac-settings-ai", "mac-settings-decisions", "mac-settings-replies",
           "mac-settings-calendars", "mac-settings-mcp"]
INSTANCE = re.compile(r"^(\d+|[0-9a-f]{8,}|[0-9a-f]{8}-[0-9a-f-]{20,}|(thr|msg|acc|lbl|att|draft|evt|cal|agent|label|account|message|thread|rule|view|tab)[-_][\w-]+|[^.]*@[^.]*)$", re.I)


def shape(ax):
    """The id with every part that names one instance replaced by `*`. An id is cut at its dots, so of an address only the part that holds
    the `@` becomes `*` (the rest of its domain stays as written): ids are built from account ids, not from addresses."""
    return ".".join("*" if INSTANCE.match(p) else p for p in ax.split("."))


def listed(out):
    from lib.ctl import Ctl, Unreadable  # noqa: E402
    c = Ctl().connect()
    seen, states = {}, []

    def read(state):
        try:
            rows = c.send("targets").get("targets") or []
        except Unreadable as e:
            states.append({"state": state, "error": str(e)[:160]}); return
        new = 0
        for r in rows:
            if r.get("ax") not in seen:
                seen[r["ax"]] = {"ax": r["ax"], "feature": r.get("feature"), "state": state}; new += 1
        states.append({"state": state, "ids": len(rows), "new": new})
    read("launch")
    for s in SCREENS:
        try:
            c.send("shot", s)
        except Unreadable as e:
            states.append({"state": s, "skipped": str(e)[:120]}); continue
        read(s)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"targets": sorted(seen.values(), key=lambda r: r["ax"]), "states": states}, f, indent=1)
    print("control-coverage: %d ids listed over %d states (%d skipped or unread), written to %s" % (
        len(seen), len(states), sum(1 for s in states if "skipped" in s or "error" in s), out))
    for s in states:
        print("  %s" % s)
    return 0 if seen else 1


def allowed(path):
    out, bad = {}, []
    if not path:
        return out, bad
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        ax, _, why = line.partition(" | ")
        if not why.strip():
            bad.append("line %d: %r has no reason" % (n, ax))
        else:
            out[shape(ax.strip())] = why.strip()
    return out, bad


def judge(targets, clicks, allow):
    """-> (rows per feature, the unclicked shapes with their feature, counts)."""
    clicked = {shape(x) for x in clicks if x}
    shapes = {}
    for t in targets:
        shapes.setdefault(shape(t["ax"]), t.get("feature") or "?")
    per, left, ok = {}, [], 0
    for sh, feat in sorted(shapes.items()):
        row = per.setdefault(feat, {"listed": 0, "clicked": 0, "allowed": 0, "left": []})
        row["listed"] += 1
        if sh in clicked:
            row["clicked"] += 1; ok += 1
        elif sh in allow:
            row["allowed"] += 1
        else:
            row["left"].append(sh); left.append((feat, sh))
    return per, left, {"controls": len(shapes), "clicked": ok, "left": len(left), "allowed": sum(r["allowed"] for r in per.values()),
                       "clicked_not_listed": sorted(clicked - set(shapes))}


def report(per, left, n):
    for feat, r in sorted(per.items(), key=lambda kv: (-len(kv[1]["left"]), kv[0])):
        print("%-22s listed %3d  clicked %3d  allowed %2d  not clicked %3d" % (feat, r["listed"], r["clicked"], r["allowed"], len(r["left"])))
        for sh in r["left"]:
            print("    not clicked: %s" % sh)
    if n["clicked_not_listed"]:
        print("clicked by a check and not in the list (drawn only in a state this list did not reach): %d, e.g. %s" % (len(n["clicked_not_listed"]), n["clicked_not_listed"][:8]))
    print("%d controls, %d clicked, %d not clicked, %d allowed" % (n["controls"], n["clicked"], n["left"], n["allowed"]))
    return 1 if n["left"] else 0


def selftest():
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        ok = got == want
        bad += 0 if ok else 1
        print("%s  %s%s" % ("ok " if ok else "BAD", what, "" if ok else ": got %r, wanted %r" % (got, want)))
    expect("a row's id is compared by its shape", shape("mac-main.list.row.thr-07.archive"), "mac-main.list.row.*.archive")
    expect("the part that holds an @ is an instance", shape("mac-settings-accounts.row.owner@whoosh-check.remove"), "mac-settings-accounts.row.*.remove")
    expect("a number is an instance", shape("mac-settings-replies.sources.account.acc-1.folder.3"), "mac-settings-replies.sources.account.*.folder.*")
    expect("a plain id stays", shape("mac-settings-ai.meaning.cancel"), "mac-settings-ai.meaning.cancel")
    t = [{"ax": "a.one", "feature": "F"}, {"ax": "a.row.thr-01.open", "feature": "F"}, {"ax": "a.row.thr-02.open", "feature": "F"}, {"ax": "b.quit", "feature": "G"}, {"ax": "b.go", "feature": "G"}]
    per, left, n = judge(t, ["a.one", "a.row.thr-09.open", "b.go"], {"b.quit": "ends the copy"})
    expect("all clicked or allowed: nothing left", (n["controls"], n["clicked"], n["left"], n["allowed"]), (4, 3, 0, 1))
    per, left, n = judge(t, ["a.one", "b.go"], {"b.quit": "ends the copy"})
    expect("broken: no check clicks a row's open", left, [("F", "a.row.*.open")])
    per, left, n = judge(t, ["a.one", "a.row.thr-09.open", "b.go"], {})
    expect("broken: the allow line is gone", left, [("G", "b.quit")])
    per, left, n = judge(t, ["a.one", "a.row.thr-09.open", "b.go", "c.unknown"], {"b.quit": "x"})
    expect("a click on an id the list does not hold is named, not counted", (n["left"], n["clicked_not_listed"]), (0, ["c.unknown"]))
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("# comment\nb.quit | ends the copy\nb.other\n")
    al, errs = allowed(f.name)
    os.remove(f.name)
    expect("an allow line with no reason is refused", (sorted(al), len(errs)), (["b.quit"], 1))
    print("selftest: %d wrong" % bad)
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--list" in argv:
        return listed(argv[argv.index("--list") + 1])
    if "--judge" in argv:
        i = argv.index("--judge")
        targets = json.load(open(argv[i + 1], encoding="utf-8"))["targets"]
        clicks = [l.strip() for l in open(argv[i + 2], encoding="utf-8", errors="replace")] if os.path.exists(argv[i + 2]) else []
        allow, errs = allowed(argv[argv.index("--allow") + 1] if "--allow" in argv else None)
        for e in errs:
            print("allow file: %s" % e)
        per, left, n = judge(targets, clicks, allow)
        return max(report(per, left, n), 1 if errs else 0)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
