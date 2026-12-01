"""The name a file keeps when it is added to a draft, read in the source (root round 14). Needs no running app, no build and no simulator.

The real engine keeps and serves an added file's name in the composed form (NFC): core/crates/engine/src/draft_files.rs `add`
(`let file_name = parse::nfc(&file_name);`, proved by core/crates/engine/tests/engine_attach_nfc.rs). The Swift test engine kept the name as it
came, so a file picked or shared with a decomposed name (a letter, then U+0301) showed on the test phone's tile in the other Unicode form and the
share part's IP-share-1 and IP-share-2 read red. This check reads the places that must agree and fails, naming the place, when one is not so:

  test-engine-add-composes   FixtureCore.swift's `.addDraftAttachment` returns through `composeAttachmentNameLocked(...)` around `addDraftAttachmentLocked`
  test-engine-uses-nfc       FixtureCoreAttachNames.swift `composedFileName` is `precomposedStringWithCanonicalMapping` (NFC; not NFKC, not NFD)
  test-engine-keeps-it       `composeAttachmentNameLocked` composes the name on a local copy of the draft's rows and writes the rows back once
  no-overlapping-access      no line both writes `draftFileRows` and reads it on its right side (Swift's exclusivity rule: the phone compile of
                             round 14, FixtureCoreAttachNames.swift:14, "overlapping accesses to 'draftFileRows'")
  engine-still-composes      draft_files.rs still makes the name NFC before it builds the row
  nfc-is-the-shared-form     the share check's accented name, decomposed, composes to the form IP-share-1 expects (Python's unicodedata NFC)

It reads source text: it proves the code says these things, not that a built app does them (the share part's IP-share-1 and IP-share-2 on the
test phone do that).

  python3 checks/iphone/lib/attachnfc.py [--root <repo copy>]   one line per case, then `attachnfc: N cases, M failed`; exit 1 on any FAIL
  python3 checks/iphone/lib/attachnfc.py --selftest              green on this copy, and each MUTANTS row turns its own case red
"""
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CORE = "Sources/CoreBridge/FixtureCore.swift"
NAMES = "Sources/CoreBridge/FixtureCoreAttachNames.swift"
ENGINE = "core/crates/engine/src/draft_files.rs"
PATHS = [CORE, NAMES, ENGINE]
SHARED_NAME = "Devis Mérel d’octobre.pdf"   # checks/sharephone-check.py NAME1 (docs/TEST-PLAN.md IP-share-1)


def read(root):
    src = {}
    for p in PATHS:
        full = os.path.join(root, p)
        src[p] = open(full, encoding="utf-8").read() if os.path.exists(full) else ""
    return src


def code(text):
    """The text without `//` comments, so a case is never satisfied by a sentence about the code."""
    return "\n".join(re.sub(r"//.*$", "", line) for line in text.splitlines())


def judge(src):
    core, names, engine = code(src[CORE]), code(src[NAMES]), src[ENGINE]
    out = []
    m = re.search(r"case \.addDraftAttachment\(let draftId, let source\):\s*\n?\s*return ([^\n]+)", core)
    ret = m.group(1).strip() if m else ""
    out.append(("test-engine-add-composes", re.fullmatch(r"composeAttachmentNameLocked\(draftId, try addDraftAttachmentLocked\(draftId, source\)\)", ret) is not None,
                "the add returns %r" % (ret or "(no return found)")))
    f = re.search(r"static func composedFileName\(_ name: String\) -> String \{\s*name\.(\w+)\s*\}", names)
    out.append(("test-engine-uses-nfc", bool(f) and f.group(1) == "precomposedStringWithCanonicalMapping",
                "composedFileName uses %s" % (f.group(1) if f else "(no composedFileName found)")))
    keeps = (re.search(r"\brows\[i\]\.fileName = Self\.composedFileName\(rows\[i\]\.fileName\)", names) is not None
             and re.search(r"^\s*draftFileRows\[draftId\] = rows\s*$", names, re.M) is not None)
    out.append(("test-engine-keeps-it", keeps, "the composed name %s written back on the row" % ("is" if keeps else "is NOT")))
    overlap = []   # a statement that WRITES into draftFileRows (it starts the line) and reads draftFileRows again after its `=`
    for l in names.splitlines():
        m = re.match(r"\s*draftFileRows\[[^\]]*\][^=]*?=(?!=)(.*)$", l)
        if m and "draftFileRows" in m.group(1):
            overlap.append(l.strip())
    out.append(("no-overlapping-access", not overlap, "lines that write draftFileRows and read it on the right: %s" % (overlap or "none")))
    i, j = engine.find("let file_name = parse::nfc(&file_name);"), engine.find("let row = OutgoingAttachment {")
    out.append(("engine-still-composes", 0 <= i < j, "draft_files.rs: nfc at %d, the row at %d" % (i, j)))
    decomposed = unicodedata.normalize("NFD", SHARED_NAME)
    ok = decomposed != SHARED_NAME and unicodedata.normalize("NFC", decomposed) == SHARED_NAME
    out.append(("nfc-is-the-shared-form", ok, "NFD has %d code points, NFC gives back the share check's %d" % (len(decomposed), len(SHARED_NAME))))
    return out


def report(results):
    bad = 0
    for case, ok, why in results:
        bad += not ok
        print("%s %s: %s" % ("PASS" if ok else "FAIL", case, why))
    print("attachnfc: %d cases, %d failed" % (len(results), bad))
    print("%d checks, %d failed, 0 not judged" % (len(results), bad))   # the round's totals line (scripts/iphone-round.sh)
    return bad


# Each broken copy: (path, old text, new text) applied in memory, and the case it must turn red.
MUTANTS = {
    "add-skips-the-step": ((CORE, "return composeAttachmentNameLocked(draftId, try addDraftAttachmentLocked(draftId, source))", "return try addDraftAttachmentLocked(draftId, source)"),
                           "test-engine-add-composes"),
    "decomposes": ((NAMES, "name.precomposedStringWithCanonicalMapping", "name.decomposedStringWithCanonicalMapping"), "test-engine-uses-nfc"),
    "compatibility-form": ((NAMES, "name.precomposedStringWithCanonicalMapping", "name.precomposedStringWithCompatibilityMapping"), "test-engine-uses-nfc"),
    "name-as-it-came": ((NAMES, "name.precomposedStringWithCanonicalMapping", "name"), "test-engine-uses-nfc"),
    "composed-not-kept": ((NAMES, "        draftFileRows[draftId] = rows\n", "        _ = rows\n"), "test-engine-keeps-it"),
    "only-a-comment-says-so": ((NAMES, "        draftFileRows[draftId] = rows\n", "        // draftFileRows[draftId] = rows\n"), "test-engine-keeps-it"),
    "overlapping-access-back": ((NAMES, "        rows[i].fileName = Self.composedFileName(rows[i].fileName)\n        draftFileRows[draftId] = rows\n",
                                 "        draftFileRows[draftId]?[i].fileName = Self.composedFileName(draftFileRows[draftId]?[i].fileName ?? \"\")\n"),
                                "no-overlapping-access"),
    "engine-drops-nfc": ((ENGINE, "let file_name = parse::nfc(&file_name);", "let file_name = file_name;"), "engine-still-composes"),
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
