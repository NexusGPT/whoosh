"""Which test names a built Release iPhone app READS, and which it only carries as text (the lead's rule, 19 Nov 2026).

scripts/build-ios-device.sh lists every test name the bundle holds (`WHOOSH_*`, `whoosh.sock`, `--fixture-core`). A name is one of two:

  LIVE  the Release program can read it. Either a Swift line compiled for a Release iPhone (every `#if` evaluated as releaseguard.py does:
        os(macOS) false, os(iOS) true, DEBUG false) holds it in a string literal, or a program file of the bundle (a Mach-O) holds it
        anywhere that is not a verbatim line of docs/CONSTANTS.md. A Swift literal of 15 bytes or fewer is kept inside the code, so it never
        shows in the bundle: the source read finds it. Any other kind of bundle file that holds a name (a plist, a JSON file) is LIVE too.
  TEXT  proven text only, by one of two proofs, each named on its line:
        ledger     every copy in a program file lies inside a line of docs/CONSTANTS.md (the Rust crates embed that file with include_str!
                   to read their numbers; its prose names test variables), and no compiled Swift line holds the name;
        catalogue  the name is in a localization table (.strings, .stringsdict) and no compiled Swift line holds it, so no Release code asks
                   for a sentence that carries it.

  python3 checks/iphone/lib/releasenames.py --app <Whoosh.app> [--root <repo copy>]   one line per name, then
                                                                                         `releasenames: N names, L live, T text-only`; exit 1 on a LIVE name
  python3 checks/iphone/lib/releasenames.py --selftest                                 green on a made-up copy, each broken copy red
"""
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)   # the device script may run this with python3 -I, which leaves the script's own folder off the path
import releaseguard as rg  # noqa: E402  (the same #if reading as the source check)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
TOKEN = re.compile(rb"whoosh\.sock|--fixture-core|WHOOSH_[A-Z0-9_]+")   # scripts/build-ios-device.sh's own pattern
LITERAL = re.compile(r'"(?:[^"\\]|\\.)*?(WHOOSH_[A-Z0-9_]+|--fixture-core|--rig-[a-z-]+|whoosh\.sock)(?:[^"\\]|\\.)*"')
SWIFT_DIRS = ("Sources", "apps/ios")   # the WhooshUI package target (Package.swift path "Sources") and the app's own targets
LEDGER = "docs/CONSTANTS.md"
MACHO = (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xfe\xed\xfa\xcf")
TABLES = (".strings", ".stringsdict")


def compiled_literals(root):
    """{name: ["path:line", ...]} for every test name in a string literal of a Swift line compiled for a Release iPhone."""
    out = {}
    for base in SWIFT_DIRS:
        for d, _, fs in os.walk(os.path.join(root, base)):
            for f in sorted(fs):
                if not f.endswith(".swift"):
                    continue
                p = os.path.join(d, f)
                for i, (raw, on, _) in enumerate(rg.lines(open(p, encoding="utf-8").read()), 1):
                    if on:
                        for m in LITERAL.finditer(rg.code(raw)):
                            out.setdefault(m.group(1), []).append("%s:%d" % (os.path.relpath(p, root), i))
    return out


def ledger_lines(root):
    """[(line number, bytes)] of docs/CONSTANTS.md lines holding a test name."""
    p = os.path.join(root, LEDGER)
    if not os.path.exists(p):
        return []
    rows = open(p, "rb").read().split(b"\n")
    return [(i, l) for i, l in enumerate(rows, 1) if TOKEN.search(l)]


def bundle_hits(app):
    """{name: [(relative path, kind, count, data)]}: kind is macho, table or other."""
    out = {}
    for d, _, fs in os.walk(app):
        for f in sorted(fs):
            p = os.path.join(d, f)
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            data = open(p, "rb").read()
            found = {}
            for m in TOKEN.finditer(data):
                found[m.group(0).decode()] = found.get(m.group(0).decode(), 0) + 1
            if not found:
                continue
            kind = "macho" if data[:4] in MACHO else ("table" if f.endswith(TABLES) else "other")
            for n, c in found.items():
                out.setdefault(n, []).append((os.path.relpath(p, app), kind, c, data))
    return out


def judge(app, root):
    """[(verdict, name, words)] sorted by name."""
    lits, ledger, hits = compiled_literals(root), ledger_lines(root), bundle_hits(app)
    res = []
    for n in sorted(set(lits) | set(hits)):
        nb = n.encode()
        live, proofs, tables = [], [], []
        if n in lits:
            live.append("in a string literal of a Swift line compiled for a Release iPhone: %s" % ", ".join(lits[n]))
        for rel, kind, c, data in hits.get(n, []):
            if kind == "table":
                tables.append(c)
            elif kind == "macho":
                rows = [(i, l) for i, l in ledger if nb in TOKEN.findall(l)]
                inside = sum(data.count(l) * TOKEN.findall(l).count(nb) for _, l in rows)
                if inside == c:
                    proofs.append("ledger: %s %d, each inside %s" % (rel, c, ", ".join("%s:%d" % (LEDGER, i) for i, _ in rows)))
                else:
                    live.append("in the program file %s %d time(s), %d of them inside a line of %s" % (rel, c, inside, LEDGER))
            else:
                live.append("in %s %d time(s), a bundle file that is neither a program nor a localization table" % (rel, c))
        if tables:
            proofs.append("catalogue: %d localization tables, %d copies" % (len(tables), sum(tables)))
        if live:
            res.append(("LIVE", n, "; ".join(live)))
        else:
            res.append(("TEXT", n, "; ".join(proofs) + "; no Swift line compiled for a Release iPhone holds it"))
    return res


def report(res):
    for v, n, words in res:
        print("%s %s: %s" % (v, n, words))
    live = sum(v == "LIVE" for v, _, _ in res)
    print("releasenames: %d names, %d live, %d text-only" % (len(res), live, len(res) - live))
    return live


def selftest():
    """A made-up repo copy and app: green as made, each broken copy red on its own name."""
    work = tempfile.mkdtemp(prefix="releasenames-")
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    ledger_line = b"| EMBED_WAIT | 30 | how long a mail waits (a test copy sets WHOOSH_LEDGER_WAIT_S) |"
    good_swift = ('#if os(macOS) || DEBUG\nlet a = env["WHOOSH_GUARDED_READ"]\nlet s = Words.text("Only from a loopback (WHOOSH_CAT_BASE).")\n'
                  '#else\nlet a: String? = nil\n#endif\n// a comment naming "WHOOSH_IN_A_COMMENT"\n')

    def make(tag, swift=good_swift, program=b"", plist=b"<plist/>", table=b'"Only from a loopback (WHOOSH_CAT_BASE)." = "x";'):
        root, app = os.path.join(work, tag, "repo"), os.path.join(work, tag, "Whoosh.app")
        for d in ("Sources/Feature", "docs", "apps/ios/App"):
            os.makedirs(os.path.join(root, d), exist_ok=True)
        os.makedirs(os.path.join(app, "en.lproj"), exist_ok=True)
        open(os.path.join(root, "Sources/Feature/A.swift"), "w").write(swift)
        open(os.path.join(root, "docs/CONSTANTS.md"), "wb").write(b"# ledger\n" + ledger_line + b"\n")
        # the program: the ledger as include_str! embeds it, twice (two crates), plus whatever the case adds
        open(os.path.join(app, "Whoosh"), "wb").write(MACHO[0] + b"\0" * 12 + (b"# ledger\n" + ledger_line + b"\n") * 2 + program)
        open(os.path.join(app, "Info.plist"), "wb").write(plist)
        open(os.path.join(app, "en.lproj/Localizable.strings"), "wb").write(table)
        return app, root

    def verdicts(app, root):
        return {nm: v for v, nm, _ in judge(app, root)}
    base = verdicts(*make("good"))
    ok("the made-up copy: every name text-only %s" % base, base == {"WHOOSH_LEDGER_WAIT_S": "TEXT", "WHOOSH_CAT_BASE": "TEXT"})
    broken = {
        "a guarded read loses its guard": (dict(swift=good_swift.replace("#if os(macOS) || DEBUG", "#if true")), "WHOOSH_GUARDED_READ"),
        "the read is put under os(iOS)": (dict(swift=good_swift.replace("#if os(macOS) || DEBUG", "#if os(iOS) || DEBUG")), "WHOOSH_GUARDED_READ"),
        "a short name read on the phone (no bundle copy)": (dict(swift=good_swift + 'let b = env["WHOOSH_A"]\n'), "WHOOSH_A"),
        "a program literal outside the ledger": (dict(program=b"WHOOSH_SOCKET_DIR\0"), "WHOOSH_SOCKET_DIR"),
        "a ledger name once more outside its line": (dict(program=b"WHOOSH_LEDGER_WAIT_S\0"), "WHOOSH_LEDGER_WAIT_S"),
        "an Info.plist environment entry": (dict(plist=b"<key>LSEnvironment</key><dict><key>WHOOSH_RIG_HIDDEN</key></dict>"), "WHOOSH_RIG_HIDDEN"),
        "the catalogue sentence asked for by compiled code": (dict(swift=good_swift + 'let t = Words.text("Only from a loopback (WHOOSH_CAT_BASE).")\n'),
                                                              "WHOOSH_CAT_BASE"),
        "the socket file name in the program": (dict(program=b"whoosh.sock\0"), "whoosh.sock"),
    }
    for i, (name, (kw, want)) in enumerate(broken.items()):
        got = verdicts(*make("broken%d" % i, **kw))
        ok("broken copy, %s: %s is LIVE (%s)" % (name, want, got), got.get(want) == "LIVE")
    shutil.rmtree(work)
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--app" not in sys.argv:
        print("usage: python3 checks/iphone/lib/releasenames.py --app <Whoosh.app> [--root <repo copy>] | --selftest", file=sys.stderr)
        sys.exit(2)
    app = sys.argv[sys.argv.index("--app") + 1]
    root = sys.argv[sys.argv.index("--root") + 1] if "--root" in sys.argv else ROOT
    if not os.path.isdir(app):
        print("releasenames: no app at %s" % app, file=sys.stderr)
        sys.exit(2)
    sys.exit(1 if report(judge(app, root)) else 0)
