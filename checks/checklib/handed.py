"""Where the code hands a string: to the interface, or only to a log line or a test row. ONE reading, shared by the checks that ask "is this
an interface word" (the lead's rulings of SM1 and SM3, 1 Dec 2026): checks/seams/iphone-seams.py (IP-seams-lang.catalogue) and
checks/i18n-check.py (the not-a-word rule `log-holder`, --catalogue and --coverage). Never a list of sites typed by hand: a fact of the code.

A string literal sits in a HOLDER: the String property or function whose body it is in (`static var word: String { ... }`,
`static func stallWord(...) -> String { ... }`), or the local `let NAME = "..."` it is bound to. The holder's USES are its references:
`Owner.name` anywhere in Sources, `Self.name` or a bare `name` in its own file (a local `let`: in the next lines of its function). Each use is:
  interface  the name is an argument of Words.*, Text, Label, Button, Toggle, Section, Link, Menu, a view modifier that shows text, or a
             labelled argument that shows text (word:, title:, text:, caption:, subtitle:, message:, prompt:, placeholder:, label:, hint:)
  log        the use line calls a log door: emit(, PhoneActLog.<door>(, FileHandle.standardError.write(, print(, NSLog(
  row        a test row's field: `"key": ... name ...` inside a dictionary literal
  holder     the use is itself in another holder (a String property, function or `let`), or assigned to a stored property: followed
  other      anything else
A holder is "log" when at least one use is a log and every use is a log, a row, or a holder that is "log" (a test row ALONE is no proof: it
often mirrors a word drawn by a path this reading does not follow); "interface" when any use reaches the interface; else "unknown". A check counts a literal as an interface word unless its holder is "log": an unknown stays counted (never read less).

    python3 checks/checklib/handed.py --selftest     a small tree: each kind of holder, then broken copies that must change the verdict
"""
import os
import re

SINK = re.compile(r"(?:(?<![\w.])emit|PhoneActLog\.\w+|FileHandle\.standardError\.write|(?<![\w.])print|NSLog)\s*\(")
SHOWN_CALL = r"(?:\bWords\.\w+|\bText|\bLabel|\bButton|\bToggle|\bSection|\bLink|\bMenu|\bLabeledContent|\.navigationTitle|\.accessibilityLabel|\.accessibilityHint|\.help|\.badge)\("
SHOWN_ARG = r"\b(?:word|title|text|caption|subtitle|message|prompt|placeholder|label|hint):\s*"
TYPE_DECL = re.compile(r"^[ \t]*(?:@\w+(?:\([^)\n]*\))?\s+)*(?:(?:public|private|fileprivate|internal|final|nonisolated)\s+)*"
                       r"(?:enum|struct|class|actor|extension)\s+([A-Za-z_]\w*)", re.M)
# a String property or function declared on a line (its body may open on the same line)
DECL = re.compile(r"^[ \t]*(?:@\w+(?:\([^)\n]*\))?\s+)*(?:(?:public|private|fileprivate|internal|static|class|nonisolated|override|final|mutating)\s+)*"
                  r"(?:var\s+(\w+)\s*:\s*String\??\s*\{|func\s+(\w+)\s*(?:<[^>]*>)?\([^)]*\)\s*->\s*String\??\s*\{)")
LET = re.compile(r"^[ \t]*(?:let|var)\s+(\w+)\s*(?::\s*String\??\s*)?=")
ASSIGN = re.compile(r"^[ \t]*(?:self\.|Self\.)?(\w+)\s*=\s*")


def code_only(text):
    """The Swift text with comments blanked (strings kept; lines and offsets kept)."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"' and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1]); i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", text[i:j])); i = j
        else:
            out.append(text[i]); i += 1
    return "".join(out)


class Code:
    """Every Swift file under <root>/Sources, comments blanked, split in lines; the verdicts asked, kept."""

    def __init__(self, root):
        self.root, self.files, self.memo = root, {}, {}
        for d, _, ns in os.walk(os.path.join(root, "Sources")):
            for n in ns:
                if n.endswith(".swift"):
                    p = os.path.join(d, n)
                    self.files[os.path.relpath(p, root)] = code_only(open(p, encoding="utf-8").read()).split("\n")

    def owner(self, rel, line):
        """The type whose body holds 1-based `line`: the nearest type declaration above it."""
        lines, found = self.files.get(rel, []), None
        for i in range(min(line, len(lines)) - 1, -1, -1):
            m = TYPE_DECL.match(lines[i])
            if m:
                return m.group(1)
        return found

    def holder(self, rel, line):
        """(kind, name, declaration line) of the holder of 1-based `line`: a local let/var on that line, else the nearest String property or
        function above (within 25 lines) whose braces have not closed before `line`; None when there is none."""
        lines = self.files.get(rel, [])
        if not 0 < line <= len(lines):
            return None
        m = LET.match(lines[line - 1])
        if m:
            return ("let", m.group(1), line)
        depth = 0
        for i in range(line - 1, max(-1, line - 26), -1):
            text = lines[i]
            if i < line - 1:
                depth += text.count("}") - text.count("{")
            d = DECL.match(text)
            if d and depth <= 0:
                return ("member", d.group(1) or d.group(2), i + 1)
            if i < line - 1 and depth > 0:
                return None
        return None

    def uses(self, rel, kind, name, decl):
        """[(rel, 1-based line, text)] of the holder's references."""
        out = []
        if kind == "let":
            lines = self.files[rel]
            ref = re.compile(r"(?<![\w.])%s\b" % re.escape(name))
            for i in range(decl, min(len(lines), decl + 12)):
                if ref.search(lines[i]):
                    out.append((rel, i + 1, lines[i]))
            return out
        owner = self.owner(rel, decl)
        far = re.compile(r"\b%s\.%s\b" % (re.escape(owner), re.escape(name))) if owner else None
        near = re.compile(r"(?:(?<![\w.$])|\bSelf\.)%s\b(?!\s*:)" % re.escape(name))
        for r, lines in self.files.items():
            for i, text in enumerate(lines):
                if r == rel and i + 1 == decl:
                    continue
                if (far and far.search(text)) or (r == rel and near.search(text) and not DECL.match(text)):
                    out.append((r, i + 1, text))
        return out

    def kind_of_use(self, rel, line, text, name, cur=None):
        ref = r"(?:[\w.]*\.)?%s\b" % re.escape(name)
        if re.search(SHOWN_CALL + r"[^)\n]*?" + ref, text) or re.search(SHOWN_ARG + ref, text):
            return "interface", None
        if SINK.search(text):
            return "log", None
        a = ASSIGN.match(text)
        if a and a.group(1) != name and re.search(r"=\s*" + ref + r"\s*$", text):
            return "holder", ("member-stored", a.group(1), rel, line)
        h = self.holder(rel, line)
        if h and (rel, h[2]) != cur:   # another holder than the one asked (two holders may share a name: First.word inside Times.word)
            return "holder", (h[0], h[1], rel, h[2])
        if re.search(r'"\w+"\s*:\s*[^,\]\n]*' + ref, text):
            return "row", None
        return "other", None

    def stored_uses(self, rel, name):
        """A stored property's references, in its own file (bare) and as Owner.name elsewhere."""
        return self.uses(rel, "member", name, 0)

    def verdict(self, rel, kind, name, decl, depth=0):
        key = (rel, kind, name, decl)
        if key in self.memo:
            return self.memo[key]
        self.memo[key] = "unknown"   # a cycle reads unknown
        if depth > 5:
            return "unknown"
        us = self.stored_uses(rel, name) if kind == "member-stored" else self.uses(rel, kind, name, decl)
        kinds = []
        writes = re.compile(r"(?:(?<![\w.])|\bself\.|\bSelf\.)%s\s*(?:=(?!=)|\+=)" % re.escape(name))
        declares = re.compile(r"\b(?:var|let)\s+%s\b" % re.escape(name))
        for r, ln, text in us:
            if kind == "member-stored" and (writes.search(text) or declares.search(text)):
                continue   # a write to the stored property, or its declaration, is not a use of its value
            k, nxt = self.kind_of_use(r, ln, text, name, (rel, decl))
            if k == "holder":
                k = self.verdict(nxt[2], nxt[0], nxt[1], nxt[3], depth + 1)
            kinds.append(k)
        if "interface" in kinds:
            v = "interface"
        elif kinds and all(k == "row" for k in kinds):
            v = "row"   # served on test rows only: no interface use found, no log either (alone it proves nothing)
        elif "log" in kinds and all(k in ("log", "row") for k in kinds):
            v = "log"   # a row alone is no proof: a test row often mirrors a word drawn by a path this reading does not follow
        else:
            v = "unknown"
        self.memo[key] = v
        return v

    def literal_verdict(self, rel, line):
        """The verdict of the holder of the literal at 1-based `line` of `rel`: "log", "interface", "row" or "unknown" (no holder: "unknown").
        Only "log" makes a check leave the word out."""
        if rel not in self.files:
            return "unknown"
        text = self.files[rel][line - 1] if 0 < line <= len(self.files[rel]) else ""
        if SINK.search(text):
            return "log"   # the literal is itself handed to a log door on its own line
        h = self.holder(rel, line)
        return self.verdict(rel, h[0], h[1], h[2]) if h else "unknown"


_CODES = {}


def code(root):
    if root not in _CODES:
        _CODES[root] = Code(root)
    return _CODES[root]


def selftest():
    import shutil
    import tempfile
    files = {
        "Sources/Features/A/Rounds.swift": 'enum Rounds {\n    static var word: String { n >= 2 ? " rounds=\\(n)" : "" }\n}\n',
        "Sources/Features/A/Log.swift": 'enum Log {\n    static func act() {\n        let line = "ui: act=1" + Rounds.word\n        last = line\n        emit(line)\n    }\n'
                                       '    static var fields: [String: Any] { ["last": last] }\n}\n',
        "Sources/Features/A/Shown.swift": 'enum Hook {\n    static var word: String { hidden ? "Show list" : "Hide list" }\n}\n'
                                         'let k = PhoneKey(id: "x", word: Hook.word) { a() }\n',
        "Sources/Features/A/Tail.swift": 'enum Times {\n    static func word(n: Int) -> String {\n        return " answers=\\(n)" + First.word\n    }\n}\n'
                                        'enum First {\n    static var word: String { " first_rows=\\(r)" }\n}\n'
                                        'func run() { PhoneActLog.searchRest("ui: search" + Times.word(n: 1)) }\n',
        "Sources/Features/A/Unused.swift": 'enum Lone {\n    static var word: String { "Alone here" }\n}\n',
        "Sources/Features/A/Watch.swift": 'enum Watch {\n    static func say() {\n        let line = "duo: place writes=\\(w)"\n        FileHandle.standardError.write(Data(line.utf8))\n    }\n}\n',
        "Sources/Features/A/Probe.swift": 'enum PickWords {\n    static var manual: String { Words.text("Manual setup") }\n}\n'
                                          'enum Probe {\n    static var row: [String: Any] { ["text": PickWords.manual] }\n}\n',
    }
    def tree(fs):
        d = tempfile.mkdtemp(prefix="handed")
        for rel, t in fs.items():
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w", encoding="utf-8").write(t)
        return d
    rows = []
    d = tree(files)
    try:
        c = Code(d)
        want = [("Rounds.word, appended to a log line kept and emitted", "Sources/Features/A/Rounds.swift", 2, "log"),
                ("Hook.word, handed to a key's word:", "Sources/Features/A/Shown.swift", 2, "interface"),
                ("First.word, inside Times.word, handed to a log door", "Sources/Features/A/Tail.swift", 7, "log"),
                ("Times.word's own literal", "Sources/Features/A/Tail.swift", 3, "log"),
                ("a holder no code uses", "Sources/Features/A/Unused.swift", 2, "unknown"),
                ("a let written to the standard error", "Sources/Features/A/Watch.swift", 3, "log"),
                ("a word served on a test row only: row, never log (a check keeps it a word)", "Sources/Features/A/Probe.swift", 2, "row")]
        for what, rel, line, v in want:
            got = c.literal_verdict(rel, line)
            rows.append((what, got == v, "%s (wanted %s)" % (got, v)))
    finally:
        shutil.rmtree(d)
    broken = dict(files)
    broken["Sources/Features/A/Log.swift"] = broken["Sources/Features/A/Log.swift"].replace("emit(line)", "Text(line)")
    d = tree(broken)
    try:
        got = Code(d).literal_verdict("Sources/Features/A/Rounds.swift", 2)
        rows.append(("broken copy: the same line drawn by Text: the word is an interface word", got == "interface", got))
    finally:
        shutil.rmtree(d)
    broken = dict(files)
    broken["Sources/Features/A/Shown.swift"] += 'func log() { emit("x" + Hook.word) }\n'
    d = tree(broken)
    try:
        got = Code(d).literal_verdict("Sources/Features/A/Shown.swift", 2)
        rows.append(("broken copy: a key's word also logged stays an interface word", got == "interface", got))
    finally:
        shutil.rmtree(d)
    for what, ok, detail in rows:
        print("%-72s %s  %s" % (what, "ok" if ok else "FAIL", detail))
    bad = sum(1 for _w, ok, _d in rows if not ok)
    print("%d checks, %d failed, 0 not judged" % (len(rows), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    import sys
    sys.exit(selftest() if "--selftest" in sys.argv else 2)
