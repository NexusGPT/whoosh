"""THE ONE LIST of names kept the same in every language (the lead's ruling of SM3, 1 Dec 2026: "A name is a product's or a model's own name,
nothing else"; the catalogue's own mark waits for the lead's trial of Xcode's rewrite). Read by every check that judges "left in English":
checks/seams/iphone-seams.py (IP-seams-lang.catalogue and .english) and checks/i18n-check.py (--catalogue, the English rule).

Each name carries its PROOF: the file and the code line that show it is a product's or a model's own name. A proof the tree no longer holds
takes the name out of the list (the check then judges the key as any sentence), and `broken(root)` names it.

    python3 checks/checklib/kept_names.py --selftest
"""
import os

# (name, the file that proves it, the code line it holds there)
NAMES = [
    ("Inkling 2 Mini", "Sources/Features/SettingsAIPhone/SAIPhoneModelWords.swift", 'static var inkling: String { Words.text("Inkling 2 Mini") }'),
    ("Apple Intelligence", "Sources/Features/SettingsAIPhone/SAIPhoneModelWords.swift", 'static var appleTitle: String { Words.text("Apple Intelligence") }'),
    ("Apple Mail", "Sources/Features/WelcomeMac/ImportWords.swift", 'static var appleMail: String { Words.text("Apple Mail") }'),
    ("Proton Mail", "Sources/Features/WelcomeMac/WelcomeRoutes.swift", 'static let proton = WelcomeRoute(kind: .proton, name: "Proton Mail"'),
    ("Gmail", "Sources/Features/Shortcuts/KeyPreset.swift", 'public static let gmail = KeyPreset(id: "gmail", name: "Gmail"'),
    ("Superhuman", "Sources/Features/WelcomeMac/WelcomeDoors.swift", 'static let presets = ["Superhuman", "GotEmail", "Mail"]'),
    ("GotEmail", "Sources/Features/WelcomeMac/WelcomeDoors.swift", 'static let presets = ["Superhuman", "GotEmail", "Mail"]'),
    ("Claude Desktop", "Sources/Features/McpNotesMac/McpAppIcons.swift", '"Claude Desktop": "com.anthropic.claudefordesktop"'),
    ("Cursor", "Sources/Features/McpNotesMac/McpAppIcons.swift", '"Cursor": "com.todesktop.230313mzl4w4u92"'),
    ("Raycast", "Sources/Features/McpNotesMac/McpAppIcons.swift", '"Raycast": "com.raycast.macos"'),
    ("Notion Calendar", "Sources/Features/McpNotesMac/McpAppIcons.swift", '"Notion Calendar": "com.notion.calendar"'),
    # the app's own name: its mark is labelled so (no catalogue cell asks it today; the continuity check's view rule reads it)
    ("Whoosh", "Sources/Features/Components/BrandMark.swift", '.accessibilityLabel("Whoosh")'),
]


def _holds(root, rel, line):
    p = os.path.join(root, rel)
    return os.path.isfile(p) and line in open(p, encoding="utf-8").read()


def names(root, entries=None):
    """The names whose proof the tree at `root` holds."""
    return {n for n, rel, line in (NAMES if entries is None else entries) if _holds(root, rel, line)}


def broken(root, entries=None):
    """[(name, file)] whose proof the tree no longer holds."""
    return [(n, rel) for n, rel, line in (NAMES if entries is None else entries) if not _holds(root, rel, line)]


def selftest():
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix="keptnames")
    try:
        rel, line = NAMES[0][1], NAMES[0][2]
        os.makedirs(os.path.join(d, os.path.dirname(rel)))
        open(os.path.join(d, rel), "w", encoding="utf-8").write("enum W {\n    " + line + "\n}\n")
        rows = [("a name whose proof the tree holds is in the list", "Inkling 2 Mini" in names(d)),
                ("a name whose proof is gone is out of the list and named", "Apple Mail" not in names(d) and ("Apple Mail", NAMES[2][1]) in broken(d))]
        open(os.path.join(d, rel), "w", encoding="utf-8").write('enum W {\n    static var inkling: String { "Inkling 2 Mini" }\n}\n')
        rows.append(("broken copy: the proof line changed -> the name leaves the list", "Inkling 2 Mini" not in names(d)))
    finally:
        shutil.rmtree(d)
    for what, ok in rows:
        print("%-70s %s" % (what, "ok" if ok else "FAIL"))
    bad = sum(1 for _w, ok in rows if not ok)
    print("%d checks, %d failed, 0 not judged" % (len(rows), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    import sys
    sys.exit(selftest() if "--selftest" in sys.argv else 2)
