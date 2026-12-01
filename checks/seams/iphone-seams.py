#!/usr/bin/env python3
"""
iphone-seams: the phone app reads as ONE whole (docs/TEST-PLAN.md IP-seams-brand, IP-seams-lang, IP-seams-same).

    python3 checks/seams/iphone-seams.py --static     the cells that need NO app: read the sources and Localizable.xcstrings
    python3 checks/seams/iphone-seams.py --selftest   no simulator: each static cell on a small clean tree (green), then each MUTANT (red);
                                                      the driven half read from a stand-in that answers as a correct app, then each driven MUTANT
    WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/seams/iphone-seams.py                  screens 9, 16, 20, 23
    WHOOSH_RIG_HIDDEN=1 RIG_SPACE=466x678 RIG_BAR_EDGE=trailing sh scripts/iphone-rig.sh <phone .app> -- python3 checks/seams/iphone-seams.py   C1
    WHOOSH_RIG_HIDDEN=1 RIG_SPACE=951x669 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/seams/iphone-seams.py                        O1
        the driven mode runs the static cells too, then the screens of the launch's space (checks/seams/iphone-seams-same.py says what each reads)

Every red prints as `file:line: what`, so it can be sent on as it is to the part that owns the file. The last line of every mode:
`N checks, F failed, J not judged`; exit 0 only when F and J are 0.

The phone and Duo folders: Sources/Features/*Phone, Sources/Features/PhoneFrame, Sources/Features/Duo* (Sources/Design is the one home of a
colour value or a type size).

Static cells
  IP-seams-brand.colour    a colour typed by hand: Color(red:|white:|hue:), Color(.sRGB, UIColor/NSColor(red:|white:|...), 0xRRGGBB, "#RRGGBB"
  IP-seams-brand.size      a point size typed by hand: `size: <number>` in a font or a TextStyleToken, `ofSize: <number>`, anywhere but a part's
                           tokens file, read by content: a file that declares no view may name sizes, one that declares a view may not
  IP-seams-lang.catalogue  a word the phone asks for (Words.<fn>("key"), a key's or a top act's `word: "key"`) is a catalogue key with a value
                           in each of the 14 languages; a key built from a value (`\\(...)` inside it) can never be one
  IP-seams-lang.outside    a sentence typed in a view (Text("..."), Button("..."), Label("..."), .navigationTitle("...") ...) never passes the
                           picked language: it is English on a French phone (no mixed language)
  IP-seams-lang.english    a phone key whose value in another language is its English text, word for word (a sentence left in English)
  IP-seams-words.one-key   one key keeps one word: keys with the same sign and the same act (the closure's call) carry the same word on every screen
  IP-seams-words.one-word  one word reads one way: two catalogue keys the phone uses with the same English text carry the same text in each language
"""
# MUTANTS: mutant | the case it turns red | the broken copy (made in a temporary tree by --selftest; the real tree is never touched)
# MUT colour-typed       | IP-seams-brand.colour    | `Color(red: 0.2, green: 0.4, blue: 0.9)` typed in one phone file
# MUT hex-typed          | IP-seams-brand.colour    | `0x2F6FED` typed in one Duo file
# MUT size-typed         | IP-seams-brand.size      | `.font(.system(size: 13))` typed in a phone file that declares a view
# MUT tokens-file-view   | IP-seams-brand.size      | a tokens file (sizes, no view) gains a view (`struct X: View`): its sizes turn red
# MUT italian-missing    | IP-seams-lang.catalogue  | one phone key absent from the Italian column
# MUT key-from-value     | IP-seams-lang.catalogue  | Words.text("\(n) mails") in one phone file
# MUT declared-word-missing | IP-seams-lang.catalogue | a property `static var word: String { c ? "Show list" : "Hide list" }` handed to a key's `word:`, its keys not in the catalogue
# MUT sentence-typed     | IP-seams-lang.outside    | Text("Speech model") typed in one phone view
# MUT left-in-english    | IP-seams-lang.english    | the German value of one phone key is its English text
# MUT name-unmarked      | IP-seams-lang.english    | a name kept in English everywhere, neither in the one list of names (checks/checklib/kept_names.py) nor marked `shouldTranslate: false`
# MUT name-off-list      | IP-seams-lang.english    | SM3: 'Inkling 2 Mini' leaves the one list of names (its proof line is gone from SAIPhoneModelWords.swift)
# MUT declared-word-unknown | IP-seams-lang.catalogue | SM3: a property `static var word: String { c ? "a" : "b" }` handed neither to the interface nor only to a log (an unknown use), its keys missing: counted
# MUT two-words-one-key  | IP-seams-words.one-key   | the same sign and act read "Done" on one screen and "Finish" on another
# MUT one-word-two-ways  | IP-seams-words.one-word  | two keys with the English "Archive" read "Archiver" and "Archive" in French
# MUTANTS of the driven half: the MUTANTS dict of checks/seams/iphone-seams-same.py (count-16-other-source, subject-cut-20, emblem-colour-23,
# emblem-letter-C1, label-16, unread-kept-O1, unread-beside-O1, count-tab-9, unread-kept-23), each applied to what a correct app shows and seen red on its cell by --selftest.
import glob
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CAT_REL = "Sources/Resources/Localizable.xcstrings"
LANGS = ["en", "fr", "nl", "de", "es", "it", "pt", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans"]
# SM3 (the lead's ruling, 1 Dec): names kept the same in every language live in ONE list, read by every check that judges "left in English"
# (checks/checklib/kept_names.py, each name with the code line that proves it); the hand list SAME_EVERYWHERE is gone. And the code's own
# hand-off of a string (checks/checklib/handed.py), shared with checks/i18n-check.py.
sys.path.insert(0, os.path.join(ROOT, "checks", "checklib"))
import handed      # noqa: E402
import kept_names  # noqa: E402

# The lead's ruling, 22 Nov (second form): the rule is read from each file's CONTENT, never from a list. A file that declares no view (no type
# conforming to View, UIViewRepresentable, ViewModifier, ButtonStyle or Shape, no `extension View`, no `some View`) is a tokens file and may name
# sizes; a file that declares a view may not.
VIEW = re.compile(r"\b(?:struct|class)\s+\w+(?:<[^>{]*>)?\s*:[^{\n]*\b(?:View|UIViewRepresentable|ViewModifier|ButtonStyle|Shape)\b|\bextension\s+View\b|\bsome\s+View\b")

CASES = []


def case(cid, mutant, words):
    def deco(fn):
        CASES.append((cid, mutant, words, fn))
        return fn
    return deco


# ---- reading the tree -----------------------------------------------------------------------------------------------------------------

def phone_files(root):
    feats = os.path.join(root, "Sources", "Features")
    dirs = sorted(glob.glob(os.path.join(feats, "*Phone")) + [os.path.join(feats, "PhoneFrame")] + glob.glob(os.path.join(feats, "Duo*")))
    out = []
    for d in dirs:
        out += sorted(glob.glob(os.path.join(d, "**", "*.swift"), recursive=True))
    return out


def code_only(text):
    """The Swift text with every comment blanked (strings kept, line breaks kept, so offsets and line numbers hold)."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith('"""', i):
            j = text.find('"""', i + 3)
            j = n if j < 0 else j + 3
            out.append(text[i:j]); i = j
        elif text[i] == '"':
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


class Tree:
    """One read of the tree: the phone and Duo Swift files (comments blanked) and the catalogue."""

    def __init__(self, root):
        self.root = root
        self.files = {}
        for p in phone_files(root):
            self.files[os.path.relpath(p, root)] = code_only(open(p, encoding="utf-8").read())
        self.names = kept_names.names(root)   # SM3: the one list of names, each proven by its code line in THIS tree
        cat_path = os.path.join(root, CAT_REL)
        self.cat_text = open(cat_path, encoding="utf-8").read()
        self.cat = json.loads(self.cat_text).get("strings", {})

    def line(self, rel, offset):
        return self.files[rel].count("\n", 0, offset) + 1

    def cat_line(self, key):
        for form in (json.dumps(key, ensure_ascii=False), json.dumps(key)):
            m = re.search(r"^\s*" + re.escape(form) + r"\s*:\s*\{", self.cat_text, re.M)
            if m:
                return self.cat_text.count("\n", 0, m.start()) + 1
        return 0

    def value(self, key, lang):
        loc = (self.cat.get(key) or {}).get("localizations", {}).get(lang) or {}
        return (loc.get("stringUnit") or {}).get("value") or ""

    def english(self, key):
        return self.value(key, "en") or key

    def one_text(self, key):
        """SM1: the catalogue's own mark for a text never translated (a name): `"shouldTranslate": false` on the key (String Catalog)."""
        return (self.cat.get(key) or {}).get("shouldTranslate") is False


STR = r'"((?:[^"\\\n]|\\.)*)"'


DECLARED = re.compile(r"\b(?:var|let)\s+$")


def used_keys(t, log_words=None):
    """Every catalogue key the phone code asks for, with where: {key: [(file, line)]}; and the keys built from a value. SM1: the third pattern
    (`word: c ? "a" : "b"`) also meets a property DECLARATION (`static var word: String { c ? ... }`). SM3: such a declaration is left out
    only when the code hands its value to a log line or a test row and nowhere else (checks/checklib/handed.py, the reading the i18n check
    shares); any other use keeps it counted. Each one left out is listed in `log_words` as (holder, file, line)."""
    keys, built = {}, []
    pats = [re.compile(r'\bWords\.[A-Za-z]+\(\s*' + STR), re.compile(r'\b(?:PhoneKey|PhoneTopAct)\([^\n]*?\bword:\s*' + STR),
            re.compile(r'\bword:\s*[^\n?]*\?\s*' + STR + r'\s*:\s*' + STR)]
    for rel, text in t.files.items():
        for pi, p in enumerate(pats):
            for m in p.finditer(text):
                if pi == 2 and DECLARED.search(text[text.rfind("\n", 0, m.start()) + 1:m.start()]):
                    line = t.line(rel, m.start())
                    c = handed.code(t.root)
                    if c.literal_verdict(rel, line) == "log":
                        if log_words is not None:
                            h = c.holder(rel, line)
                            log_words.append(("%s.%s" % (c.owner(rel, h[2]) if h else "?", h[1] if h else "?"), rel, line))
                        continue
                for gi in range(1, (m.lastindex or 0) + 1):
                    k = m.group(gi)
                    if k is None:
                        continue
                    where = (rel, t.line(rel, m.start(gi)))
                    if "\\(" in k:
                        built.append((k, where))
                    else:
                        keys.setdefault(k.replace('\\"', '"').replace("\\\\", "\\"), []).append(where)
    return keys, built


# ---- the cells ------------------------------------------------------------------------------------------------------------------------

COLOUR = re.compile(r'\b(?:Color\(\s*(?:red|white|hue)\s*:|Color\(\s*\.sRGB|(?:UIColor|NSColor)\(\s*(?:red|white|hue|displayP3Red|srgbRed|calibratedRed|calibratedWhite|deviceRed)\s*:'
                    r'|0x[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?\b)|"#[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?"')
SIZE = re.compile(r'(?:\b(?:size|ofSize)\s*:\s*-?\d+(?:\.\d+)?\b)')


@case("IP-seams-brand.colour", "colour-typed", "a colour typed by hand in a phone or Duo file (its home is Sources/Design)")
def _(t):
    bad = []
    for rel, text in t.files.items():
        for m in COLOUR.finditer(text):
            bad.append("%s:%d: a colour typed by hand: %s" % (rel, t.line(rel, m.start()), m.group(0)))
    return bad, "no colour typed by hand in %d files" % len(t.files)


@case("IP-seams-brand.size", "size-typed", "a point size typed by hand outside Sources/Design and the parts' declared tokens files")
def _(t):
    bad = []
    for rel, text in t.files.items():
        v = VIEW.search(text)
        if not v:
            continue   # declares no view: a tokens file, its sizes are named once there
        for m in SIZE.finditer(text):
            bad.append("%s:%d: a point size typed in a file that declares a view (%s at line %d): %s" % (rel, t.line(rel, m.start()), v.group(0), t.line(rel, v.start()), m.group(0)))
    return bad, "no point size in a file that declares a view (%d files read)" % len(t.files)


@case("IP-seams-lang.catalogue", "italian-missing", "a phone word is not a catalogue key with a value in each of the 14 languages")
def _(t):
    logs = []
    keys, built = used_keys(t, logs)
    bad = []
    for k, f in built:
        bad.append("%s:%d: a key built from a value, never a catalogue key: %r" % (f[0], f[1], k))
    for k in sorted(keys):
        if k in t.names or t.one_text(k):   # SM3: a name of the one list (SM2: or one the catalogue marks) reads its English text everywhere
            continue
        miss = [l for l in LANGS if not t.value(k, l)]
        if miss:
            f = keys[k][0]
            where = "%s:%d" % (CAT_REL, t.cat_line(k)) if k in t.cat else "%s:%d" % f
            bad.append("%s: %r (asked at %s:%d) has no value in %s" % (where, k, f[0], f[1], ", ".join(miss) if len(miss) < len(LANGS) else "the catalogue (no key)"))
    return bad, "%d phone keys, each with 14 languages; %d property declaration(s) handed only to a log line or a test row, not read as keys: %s" % (
        len(keys), len(logs), ", ".join("%s (%s:%d)" % (ty, rel, ln) for ty, rel, ln in logs) or "none")


OUTSIDE = re.compile(r'(?:\b(?:Text|Button|Label|Toggle|TextField|SecureField|Section|Menu|Link|LabeledContent)\(\s*|'
                     r'\.(?:navigationTitle|accessibilityLabel|accessibilityHint|help|badge)\(\s*)"')


def literal_at(text, i):
    """The Swift string literal opening at text[i] == '"': (its text with every \\(...) interpolation, balanced, cut out; its raw text)."""
    j, n, bare, depth = i + 1, len(text), [], 0
    while j < n and text[j] != "\n":
        ch = text[j]
        if ch == "\\" and text.startswith("\\(", j):
            depth, j = 1, j + 2
            while j < n and depth and text[j] != "\n":
                if text[j] == '"':   # a string inside the interpolation: skip it whole
                    k = j + 1
                    while k < n and text[k] not in '"\n':
                        k += 2 if text[k] == "\\" else 1
                    j = k + 1
                    continue
                depth += {"(": 1, ")": -1}.get(text[j], 0)
                j += 1
            bare.append(" ")
            continue
        if ch == "\\":
            bare.append(text[j:j + 2]); j += 2
            continue
        if ch == '"':
            return "".join(bare), text[i + 1:j]
        bare.append(ch); j += 1
    return "".join(bare), text[i + 1:j]


def has_words(bare):
    return bool(re.search(r"[A-Za-z]{2,}", bare)) and bare.strip() not in NAMES_NOW


NAMES_NOW = set()   # SM3: the one list's names of the tree being read (set by run_static before the cells run)


@case("IP-seams-lang.outside", "sentence-typed", "a sentence typed in a view never passes the picked language (English on a French phone)")
def _(t):
    bad = []
    for rel, text in t.files.items():
        for m in OUTSIDE.finditer(text):
            bare, raw = literal_at(text, m.end() - 1)
            if has_words(bare):
                bad.append("%s:%d: a sentence outside Words (not in the picked language): %r" % (rel, t.line(rel, m.end() - 1), raw))
    return bad, "every sentence in a phone view comes through Words"


@case("IP-seams-lang.english", "left-in-english", "a phone key's value in another language is its English text, word for word")
def _(t):
    keys, _b = used_keys(t)
    bad = []
    for k in sorted(keys):
        en = t.value(k, "en") or k
        words = re.findall(r"[A-Za-z]{3,}", re.sub(r"%(?:\d\$)?[@ld]+|%lld", " ", en))
        if len(words) < 2 or k in t.names or t.one_text(k):   # SM3: the one list of names; SM2: the catalogue's own mark
            continue
        same = [l for l in LANGS[1:] if t.value(k, l) == en]
        if same:
            bad.append("%s:%d: %r is left in English in %s" % (CAT_REL, t.cat_line(k), k, ", ".join(same)))
    return bad, "no phone sentence left in English in another language"


KEY = re.compile(r'\bPhoneKey\((?P<args>[^\n]*?)\)\s*\{(?P<body>[^\n{}]*)\}')
TITLES = {}   # SwipeAction.<act>.title -> its key, read from Sources/Features/SwipesPhone/SwipeAction.swift


def swipe_titles(t):
    rel = os.path.join("Sources", "Features", "SwipesPhone", "SwipeAction.swift")
    text = t.files.get(rel, "")
    m = re.search(r"var title: String \{(.*?)\n    \}", text, re.S)
    out = {}
    for a, k in re.findall(r"case \.(\w+):\s*Words\.text\(" + STR, m.group(1) if m else ""):
        out[a] = k
    return out


def act_of(body):
    b = re.sub(r"^\s*_\s*=\s*", "", body.strip())
    m = re.match(r"([A-Za-z_][\w.]*)\s*\(", b)
    return m.group(1).split(".")[-1] if m else None


@case("IP-seams-words.one-key", "two-words-one-key", "one key (the same sign, the same act) reads two words on two screens")
def _(t):
    titles = swipe_titles(t)
    seen = {}
    for rel, text in t.files.items():
        for m in KEY.finditer(text):
            args, act = m.group("args"), act_of(m.group("body"))
            sym = re.search(r'\bsymbol:\s*' + STR, args)
            word = re.search(r'\bword:\s*' + STR + r'\s*[,)]?', args)
            sw = re.search(r'\bword:\s*SwipeAction\.(\w+)\.title\b', args)
            w = word.group(1) if word and not re.search(r'\bword:\s*[^",]*\?', args) else (titles.get(sw.group(1)) if sw else None)
            if not (sym and act and w) or re.search(r'\bslot:\s*\.field\b', args):
                continue   # the field's word is the prompt of what it finds there, one per screen: not a key's word
            seen.setdefault((sym.group(1), act), {}).setdefault(w, []).append("%s:%d" % (rel, t.line(rel, m.start())))
    bad = []
    for (sym, act), words in sorted(seen.items()):
        if len(words) > 1:
            first = sorted(words.items(), key=lambda kv: -len(kv[1]))
            for w, wh in first[1:]:
                for x in wh:
                    bad.append("%s: the key with sign %r and act %s() reads %r here and %r at %s" % (x, sym, act, w, first[0][0], first[0][1][0]))
    return bad, "%d keys (sign and act), each with one word" % len(seen)


@case("IP-seams-words.one-word", "one-word-two-ways", "two keys with the same English text read two ways in one language")
def _(t):
    keys, _b = used_keys(t)
    by_en = {}
    for k in keys:
        if k in t.cat:
            by_en.setdefault(t.english(k), []).append(k)
    bad = []
    for en, ks in sorted(by_en.items()):
        if len(ks) < 2:
            continue
        for l in LANGS[1:]:
            vals = {k: t.value(k, l) for k in ks}
            if len(set(v for v in vals.values() if v)) > 1:
                ks2 = sorted(ks)
                bad.append("%s:%d: %r reads %s in %s" % (CAT_REL, t.cat_line(ks2[1]), en, " / ".join("%r (key %r)" % (vals[k], k) for k in ks2), l))
    return bad, "every English word the phone uses reads one way in each language"


# ---- running ------------------------------------------------------------------------------------------------------------------------------

def run_static(root):
    global NAMES_NOW
    t = Tree(root)
    NAMES_NOW = t.names   # SM3: the view rule (has_words) reads the same one list
    out = []
    for cid, _m, _w, fn in CASES:
        bad, ok_words = fn(t)
        out.append((cid, bad, ok_words))
    return out


def report(res, cells=()):
    f = 0
    for cid, bad, ok_words in res:
        for line in bad:
            print(line)
        f += 1 if bad else 0
        print("%-26s %-6s %s" % (cid, "FAIL" if bad else "PASS", ("%d red" % len(bad)) if bad else ok_words))
    for cid, v, d in cells:
        print("%-32s %-10s %s" % (cid, v, d))
    f += sum(1 for r in cells if r[1] == "FAIL")
    j = sum(1 for r in cells if r[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(res) + len(cells), f, j))
    return 1 if (f or j) else 0


# ---- the self-test: a small clean tree, then each MUTANT of it ---------------------------------------------------------------------------

CLEAN = {
    "Sources/Features/InboxPhone/InboxPhoneKeys.swift":
        'struct K {\n    let keys = [\n'
        '        PhoneKey(id: "iphone-inbox.key.act", slot: .act, symbol: "checkmark", word: "Done") { state.done(m) },   // Color(red: 1) in a comment\n'
        '        PhoneKey(id: "iphone-inbox.key.way-out", slot: .wayOut, symbol: "tray", word: "Mailboxes") { PhoneRouter.shared.showMailboxes() },\n'
        '    ]\n}\n',
        "Sources/Features/ThreadPhone/ThreadPhoneKeys.swift":
        'struct T {\n    let k = PhoneKey(id: "iphone-thread.key.act", slot: .act, symbol: "checkmark", word: "Done") { _ = state.done(m) }\n'
        '    var body: some View { Text(Words.text("Archive")).font(WhooshTypography.body.font).foregroundStyle(WhooshPalette.label) }\n'
        '    let n = Text("\\(count)")\n    let brand = Text("Whoosh")\n'
        '    let pc = Text("\\(Int((p * 100).rounded()))%")\n    let m = Text("\\(c.name) · \\(c.model ?? "")")\n'
        '    let f1 = PhoneKey(id: "a.key.field", slot: .field, symbol: "magnifyingglass", word: "Archive") { s.beginFind() }\n'
        '    let f2 = PhoneKey(id: "b.key.field", slot: .field, symbol: "magnifyingglass", word: "Done") { s.beginFind() }\n}\n',
        "Sources/Features/DuoPanes/DuoPanesView.swift":
        'struct D { let w = Words.text("Move it here"); let r = PhoneTopAct(id: "duo.act", word: "Archive") { a() } }\n'
        '    let model = Words.text("Inkling 2 Mini")   // SM3: the model name, in the one list (checks/checklib/kept_names.py) by its proof below\n'
        '    let other = Words.text("Marked Model")   // SM2: a name the catalogue itself marks shouldTranslate false\n',
        # SM3: the proof of the name's place in the one list: the code line of the model's own name
        "Sources/Features/SettingsAIPhone/SAIPhoneModelWords.swift":
        'enum SAIPhoneModelWords {\n    static var inkling: String { Words.text("Inkling 2 Mini") }\n}\n',
        # SM3: the app's own name's proof (Text("Whoosh") above is a name typed in a view, kept by the one list)
        "Sources/Features/Components/BrandMark.swift": 'struct BrandMark { var body: some View { Image("AppMark").accessibilityLabel("Whoosh") } }\n',
        "Sources/Features/SwipesPhone/SwipeAction.swift":
        'enum SwipeAction {\n    public var title: String {\n        switch self {\n        case .archive: Words.text("Done")\n        }\n    }\n}\n',
        "Sources/Features/ReplyPhone/ReplyPhoneType.swift": 'enum ReplyPhoneType { static let fold = TextStyleToken(size: 13, lineHeight: 17) }   // a tokens file: no view\n',
        # SM1: a LOG word declared as a property (PhoneFrameRounds.swift:70 of 9766dc6d2): handed to a log line only, never a catalogue key
        "Sources/Features/PhoneFrame/PhoneFrameRounds.swift":
        'enum PhoneFrameRounds {\n    static var word: String { now >= 2 ? " rounds=\\(now)" : "" }\n}\n'
        'enum PhoneActLog {\n    static func stall() { emit("ui: stall ms=\\(ms)" + PhoneFrameRounds.word) }\n}\n',
        "Sources/Design/WhooshPalette.swift": 'let accent = Color(red: 0.18, green: 0.43, blue: 0.93)   // the one home: never read\nlet t = TextStyleToken(size: 13)\n',
}
CLEAN_KEYS = {"Done": "Fait", "Archive": "Archiver", "Mailboxes": "Boîtes", "Move it here": "Le déplacer ici"}


NAME_KEY = "Inkling 2 Mini"   # SM3: a model's name (SAIPhoneModelWords.swift), kept by the one list of names, NOT marked (the lead's ruling)
MARKED_KEY = "Marked Model"   # SM2: a name only the catalogue's own mark keeps (the readers' support for the mark stays in)


def catalogue(keys, name_marked=True):
    strings = {}
    for k, fr in keys.items():
        strings[k] = {"localizations": {l: {"stringUnit": {"state": "translated", "value": (k if l == "en" else fr + "·" + l if l != "fr" else fr)}}
                                        for l in LANGS}}
    strings[NAME_KEY] = {"localizations": {l: {"stringUnit": {"state": "translated", "value": NAME_KEY}} for l in LANGS}}
    strings[MARKED_KEY] = {"localizations": {l: {"stringUnit": {"state": "translated", "value": MARKED_KEY}} for l in LANGS}}
    if name_marked:
        strings[MARKED_KEY]["shouldTranslate"] = False
    return {"sourceLanguage": "en", "strings": strings, "version": "1.0"}


def make_tree(files, cat):
    d = tempfile.mkdtemp(prefix="iphoneseams")
    for rel, text in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(text)
    p = os.path.join(d, CAT_REL)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(json.dumps(cat, ensure_ascii=False, indent=2))
    return d


def mutant(name):
    files, cat = dict(CLEAN), catalogue(CLEAN_KEYS)
    inbox, duo, thread = "Sources/Features/InboxPhone/InboxPhoneKeys.swift", "Sources/Features/DuoPanes/DuoPanesView.swift", "Sources/Features/ThreadPhone/ThreadPhoneKeys.swift"
    if name == "colour-typed":
        files[inbox] += "let c = Color(red: 0.2, green: 0.4, blue: 0.9)\n"
    elif name == "hex-typed":
        files[duo] += "let c = UIColor(hex: 0x2F6FED)\n"
    elif name == "size-typed":
        files[thread] += "let f = Font.system(size: 13)\nlet g = Text(\"\").font(.system(size: 13))\n"
    elif name == "tokens-file-view":
        files["Sources/Features/ReplyPhone/ReplyPhoneType.swift"] += "struct ReplyBadge: View { var body: some View { EmptyView() } }\n"
    elif name == "italian-missing":
        del cat["strings"]["Move it here"]["localizations"]["it"]
    elif name == "declared-word-missing":
        files["Sources/Features/DuoColumn/DuoPanesHook.swift"] = ('enum DuoPanesHook {\n    static var word: String { hidden ? "Show list" : "Hide list" }\n}\n'
                                                                'let k = PhoneKey(id: "duo.key.way-out", slot: .wayOut, symbol: "sidebar.left", word: DuoPanesHook.word) { a() }\n')
    elif name == "key-from-value":
        files[thread] += 'let m = Words.text("\\(n) mails")\n'
    elif name == "sentence-typed":
        files["Sources/Features/ComposerPhone/ComposerPhoneBar.swift"] = 'struct B { var body: some View { Text("Speech model") } }\n'
    elif name == "name-unmarked":
        cat = catalogue(CLEAN_KEYS, name_marked=False)
    elif name == "name-off-list":
        files["Sources/Features/SettingsAIPhone/SAIPhoneModelWords.swift"] = 'enum SAIPhoneModelWords {\n    static var inkling: String { "Inkling 2 Mini" }\n}\n'
    elif name == "declared-word-unknown":
        files["Sources/Features/DuoColumn/DuoOdd.swift"] = ('enum DuoOdd {\n    static var word: String { odd ? "Odd one" : "Odd two" }\n}\n'
                                                           'let z = keep(DuoOdd.word)\n')
    elif name == "left-in-english":
        cat["strings"]["Move it here"]["localizations"]["de"]["stringUnit"]["value"] = "Move it here"
    elif name == "two-words-one-key":
        files[thread] = files[thread].replace('word: "Done") { _ = state.done(m) }', 'word: "Finish") { _ = state.done(m) }')
        cat = catalogue(dict(CLEAN_KEYS, Finish="Finir"))
    elif name == "one-word-two-ways":
        files[duo] = files[duo].replace('word: "Archive"', 'word: "archive.key"')
        cat = catalogue(CLEAN_KEYS)
        cat["strings"]["archive.key"] = json.loads(json.dumps(cat["strings"]["Archive"]))
        cat["strings"]["archive.key"]["localizations"]["fr"]["stringUnit"]["value"] = "Archive"
    else:
        raise SystemExit("no such mutant: %s" % name)
    return files, cat


def mutants_table():
    out = []
    for line in open(os.path.abspath(__file__), encoding="utf-8").read().splitlines():
        m = re.match(r"# MUT (\S+)\s*\|\s*(\S+)\s*\|", line)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def same_module():
    spec = importlib.util.spec_from_file_location("iphone_seams_same", os.path.join(os.path.dirname(os.path.abspath(__file__)), "iphone-seams-same.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TODAY_TAB_UNREAD = 31     # the title line on 9, the device's three runs of 25 Nov (lead-r2/red-run1..3.log.txt:18)
TODAY_ALL_INBOXES = 228   # All inboxes on 16, the same runs (lead-r2/red-run1..3.log.txt:24)


def today_ctl(sm):
    """The stand-in of TODAY's app (the lead's device runs of 25 Nov, build 8b978c6df): the frame row's `foot_handed` says a COVER's card stands
    over the foot (PhoneFrameState.handFoot), so it reads False at rest with no cover; `foot_keys_of` is the screen whose keys the foot holds
    (PhoneFrameKeys.footSurface), `cover_moving` / `cover_closing` the cover's motion (PhoneFrameFeature.swift:87, 141, 155). After each act
    that changes the screen, the screen settles over three frame reads: the first already names the new screen with its keys and no cover moving (a flicker), the second
    shows the foot still holding the last screen's keys, the third on is at rest; the screens' own rows answer only from the third on, so a
    check that reads the frame once (not twice in a row) reads an empty screen. `stuck=True`: a cover moves over the inbox for good (its keys
    on the foot), the screen is never reached; a check that skips `cover_moving` reads an empty screen there."""
    class TodayCtl(sm.FakeCtl):
        def __init__(self, exp, space="", stuck=False, late_phone=False):
            super().__init__(exp, space)
            self.late_phone = late_phone   # SM2: the phone's open marks late too (a rest reached faster than the mark and the refresh)
            self.stuck, self.after, self.prev = stuck, 3, self.surface   # frame reads since the last act (launch: at rest)
            self.read_open = False
            self.mark_reads = None   # SM1: reads of the open row since the opened Duo's row open (None: no such open)

        def marked(self):
            """SM1, TODAY's opened Duo (unit O2.1, a10ead3f8, 27 Nov): the open's mark read runs off the main thread and the list follows by
            the core's event after LIST_REFRESH_COALESCE_MS (ThreadPhoneOpenMark.swift, CoreChanges.swift): the mark lands at the 2nd read of
            the open row after the open (`mark_read_landed_ms`, the core's `read`), the screen's rows follow from the 4th. The phone's push
            gives it that time before the screen is at rest (seams-phone.log of cca1bed9e: 23 green)."""
            n = self.mark_reads
            return (True, True) if n is None else (n >= 2, n >= 4)

        def frame_row(self):
            self.after += 1
            moving = self.stuck
            keys = self.prev if self.after == 2 else self.surface
            return {"surface": self.surface, "foot_handed": False, "input_space": self.space, "foot_keys_of": keys,
                    "cover_moving": moving, "cover_closing": False}

        def rows(self, ax):
            if ax == "iphone-frame.state":
                return [self.frame_row()]
            if self.stuck or self.after < 3:
                return []
            out = [dict(r) for r in super().rows(ax)]
            # the counts the device served (lead-r2/red-run1..3.log.txt lines 18 and 24): the seeded flow mail counted (FixtureFlow.swift:120-141)
            if ax == "iphone-inbox.title":
                out = [dict(r, line="%d unread" % TODAY_TAB_UNREAD) for r in out]
            if ax == "iphone-mailboxes.rows":
                out = [dict(r, count=TODAY_ALL_INBOXES) if r.get("key") == "all-inboxes" else r for r in out]
            # an opened mail is read on every screen from then on (FixtureCore.swift:401-404, called at ThreadPhoneState.swift:144)
            if ax == "iphone-thread.open" and self.mark_reads is not None:
                self.mark_reads += 1
            landed, shown = self.marked()
            if self.read_open and ax in ("iphone-inbox.list", "iphone-search.results", "iphone-thread.open"):
                # the stand-in's base already reads the mail at the open; until the screen follows, its rows keep the fixture's unread
                out = [dict(r, unread=False if shown else self.e["unread"]) if r.get("id", r.get("message")) == sm.MSG else r for r in out]
            if ax == "iphone-thread.open":
                out = [dict(r, mark_read_landed_ms=12.0 if (self.read_open and landed) else -1.0, read=bool(self.read_open and landed)) for r in out]
            return out

        def click(self, ax):
            self.prev = self.surface
            out = super().click(ax)
            if self.surface != self.prev:   # a screen change settles; the opened Duo's row opens the mail beside the list, no screen moves
                self.after = 0
            if ax.startswith("iphone-inbox.list.row."):   # the row's open reads the mail on every arrangement: the phone's push (the device's 20
                self.read_open = True                      # and 23) and the opened Duo's pane (lead-r3/red-o1-run1..3.log.txt:25)
                if self.space == "951x669" or self.late_phone:
                    self.mark_reads = 0                    # SM1: the opened Duo's pane (SM2: or a phone at rest early): the mark and the list follow
            return out
    return TodayCtl


def selftest_today(sm, exp):
    """TODAY's app (today_ctl): each launch's cells all PASS, as many as the oracle's; stuck, the four phone screens NOT JUDGED, each line naming
    the facts it waited for (ruling C8.2). Returns (checks, problems)."""
    n, bad = 0, 0
    TodayCtl = today_ctl(sm)
    for which, space in (("phone", ""), ("C1", "466x678"), ("O1", "951x669")):
        c = TodayCtl(exp, space)
        got, _f = sm.which_launch(c)
        res = sm.judge(sm.observe(c, got, exp), exp, got)
        green = [r for r in res if r[1] == "PASS"]
        n += 1
        ok = got == which and res and len(green) == len(res) and len(res) == sum(len(v) for v in sm.oracle(exp, which).values())
        bad += 0 if ok else 1
        print("today's app %s: %d cells, %d PASS%s" % (which, len(res), len(green), "" if ok else "  NOT GREEN:"))
        for r in res:
            if r[1] != "PASS":
                print("  %s %s %s" % r)
    # SM1 (the lead's device run on cca1bed9e, seams-o1.log lines 32-33): the opened Duo's two read cells read at once after the open
    # (the broken copy `no_mark_wait`, as before) give the device's two FAILs; the clean O1 above waits for the mark and the screen
    c = TodayCtl(exp, "951x669")
    c.no_mark_wait = True
    res = sm.judge(sm.observe(c, "O1", exp), exp, "O1")
    red = sorted(r[0] for r in res if r[1] == "FAIL")
    ok = red == ["IP-seams-same.unread_beside.O1", "IP-seams-same.unread_open.O1"]
    n += 1
    bad += 0 if ok else 1
    print("today's app O1, read at once after the open (broken copy no_mark_wait): %s" % ("the two read cells FAIL, as the device" if ok else "NOT AS WANTED: %s" % red))
    # SM2 (the lead's order: the phone's read cell gets the same wait by fact): a phone whose mark and refresh come after the screen is at
    # rest: with the wait screen 23 passes; its broken copy (`no_mark_wait`, read once at rest as before) reads the fixture's unread
    for broken in (False, True):
        c = TodayCtl(exp, "", late_phone=True)
        c.no_mark_wait = broken
        res = sm.judge(sm.observe(c, "phone", exp), exp, "phone")
        r23 = [r for r in res if r[0] == "IP-seams-same.unread.23"]
        ok = bool(r23) and r23[0][1] == ("FAIL" if broken else "PASS")
        n += 1
        bad += 0 if ok else 1
        print("today's app phone, the mark after the rest%s: %s" % (" (broken copy no_mark_wait)" if broken else "",
              ("unread.23 %s, as wanted" % r23[0][1]) if ok else "NOT AS WANTED: %s" % r23))
    c = TodayCtl(exp, "", stuck=True)
    res = sm.judge(sm.observe(c, "phone", exp), exp, "phone")
    facts = ("surface", "foot_keys_of", "cover_moving", "cover_closing", "s waited")
    want = ["IP-seams-same.%s" % s for s in sm.SCREENS["phone"]]
    ok = [r[0] for r in res] == want and all(r[1] == "NOT JUDGED" and all(f in r[2] for f in facts) for r in res)
    n += 1
    bad += 0 if ok else 1
    print("today's app stuck under a moving cover: %s" % ("the four NOT JUDGED, each naming %s" % ", ".join(facts) if ok else "NOT AS WANTED:"))
    if not ok:
        for r in res:
            print("  %s %s %s" % r)
    return n, bad


def selftest_driven():
    """The driven half on the stand-in (each launch's cells all PASS), then each driven MUTANT red on its cell. Returns (checks, problems)."""
    sm = same_module()
    sm.WAIT_S = 0.3
    exp = sm.expected()
    n, bad = 0, 0
    for which, space in (("phone", ""), ("C1", "466x678"), ("O1", "951x669")):
        c = sm.FakeCtl(exp, space)
        got, _f = sm.which_launch(c)
        res = sm.judge(sm.observe(c, got, exp), exp, got)
        green = [r for r in res if r[1] == "PASS"]
        n += 1
        ok = got == which and res and len(green) == len(res) and len(res) == sum(len(v) for v in sm.oracle(exp, which).values())
        bad += 0 if ok else 1
        print("stand-in %s: %d cells, %d PASS%s" % (which, len(res), len(green), "" if ok else "  NOT GREEN: %s" % [r for r in res if r[1] != "PASS"][:3]))
        oracle_res = sm.judge(sm.oracle(exp, which), exp, which)
        if any(r[1] != "PASS" for r in oracle_res):
            bad += 1
            print("  the oracle of %s is not green: %s" % (which, [r for r in oracle_res if r[1] != "PASS"][:3]))
    tn, tbad = selftest_today(sm, exp)
    n, bad = n + tn, bad + tbad
    print("| driven mutant | case | seen red |")
    print("|---|---|---|")
    for name, (which, what, cid, fn) in sorted(sm.MUTANTS.items()):
        res = sm.judge(fn(sm.oracle(exp, which), exp), exp, which)
        red = [r for r in res if r[1] == "FAIL"]
        ok = [r[0] for r in red] == [cid]
        n += 1
        bad += 0 if ok else 1
        print("| %s | %s | %s |" % (name, cid, ("RED on this case: %s" % red[0][2]) if ok else "NOT RED alone (red: %s)" % [r[0] for r in red]))
    return n, bad


PERF = ["perf/launch-iphone.py", "perf/interaction-iphone.py", "perf/memory-iphone.py"]


def selftest_perf():
    """Each perf script's own --selftest (a stand-in, no app), run in this process; one check each, red unless its own last line is 0 failed."""
    import contextlib
    import io
    n, bad = 0, 0
    for rel in PERF:
        spec = importlib.util.spec_from_file_location(os.path.basename(rel)[:-3].replace("-", "_"), os.path.join(ROOT, rel))
        mod = importlib.util.module_from_spec(spec)
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                spec.loader.exec_module(mod)
                code = mod.selftest()
        except Exception as e:   # noqa: BLE001 - a script that cannot run its own self-test is a red here, with why
            code = 1
            out.write("\n%s: %s" % (type(e).__name__, e))
        last = (out.getvalue().strip().splitlines() or [""])[-1]
        ok = code == 0 and re.match(r"^\d+ checks, 0 failed, 0 not judged$", last)
        n += 1
        bad += 0 if ok else 1
        print("%s --selftest: %s%s" % (rel, last, "" if ok else "  RED:\n" + out.getvalue()[-1500:]))
        if ok and "--verbose" in sys.argv:
            print("    " + out.getvalue().strip().replace("\n", "\n    "))
    return n, bad


JOURNEYS = ["journeys/J4.py", "journeys/J7.py"]


def selftest_journeys():
    """Each owned journey's own --selftest (its stand-in apps, no simulator), in this process; one check each, red unless it exits 0."""
    import contextlib
    import io
    sys.path.insert(0, os.path.join(ROOT, "journeys"))
    n, bad = 0, 0
    for rel in JOURNEYS:
        name = os.path.basename(rel)[:-3]
        spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod     # harness.run_journey finds the journey by its module name
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                spec.loader.exec_module(mod)
                code = mod.selftest()
        except Exception as e:   # noqa: BLE001 - a journey that cannot run its own self-test is a red here, with why
            code = 1
            out.write("\n%s: %s" % (type(e).__name__, e))
        last = (out.getvalue().strip().splitlines() or [""])[-1]
        n += 1
        bad += 0 if code == 0 else 1
        print("%s --selftest: exit %s, %s%s" % (rel, code, last, "" if code == 0 else "  RED:\n" + "\n".join(
            l for l in out.getvalue().splitlines() if "NOT" in l or "NO " in l or "STRAY" in l or "Error" in l)[-3000:]))
        if "--verbose" in sys.argv:
            print("    " + out.getvalue().strip().replace("\n", "\n    "))
    return n, bad


def selftest():
    bad = 0
    d = make_tree(CLEAN, catalogue(CLEAN_KEYS))
    try:
        base = run_static(d)
    finally:
        shutil.rmtree(d)
    for cid, red, _w in base:
        if red:
            bad += 1
            print("  BASE FAIL %s: %s" % (cid, red[:3]))
    print("clean tree: %d checks, %d not green" % (len(base), sum(1 for r in base if r[1])))
    table = mutants_table()
    covered = {c for _m, c in table}
    for cid, *_r in CASES:
        if cid not in covered:
            bad += 1
            print("  case %s has no mutant" % cid)
    print("| mutant | case | seen red |")
    print("|---|---|---|")
    for mut, cid in table:
        files, cat = mutant(mut)
        d = make_tree(files, cat)
        try:
            res = run_static(d)
        finally:
            shutil.rmtree(d)
        red = [c for c, r, _w in res if r]
        ok = cid in red
        bad += 0 if ok else 1
        print("| %s | %s | %s |" % (mut, cid, "RED on this case: %s" % [r for c, r, _w in res if c == cid][0][0] if ok else "NOT RED (red: %s)" % red))
    dn, dbad = selftest_driven()
    bad += dbad
    pn, pbad = selftest_perf()
    dn, bad = dn + pn, bad + pbad
    if "--no-journeys" not in sys.argv:
        jn, jbad = selftest_journeys()
        dn, bad = dn + jn, bad + jbad
    print("selftest: %s" % ("every case seen red on its mutant" if not bad else "%d problem(s)" % bad))
    print("%d checks, %d failed, 0 not judged" % (len(base) + len(table) + dn, bad))
    return 1 if bad else 0


def driven():
    sys.path.insert(0, os.path.join(ROOT, "journeys"))
    from lib.ctl import Ctl, CouldNotDrive   # noqa: E402
    static = run_static(ROOT)
    sm = same_module()
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        sys.stderr.write("not driven: %s\n" % e)
        return report(static, [("IP-seams-same", "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh (%s)" % e)])
    try:
        from lib.phonestart import leave_welcome
        leave_welcome(c)
        which, f = sm.which_launch(c)
        print("launch: %s (space %sx%s, input %r, edge %r)" % (which, f.get("space_w"), f.get("space_h"), f.get("input_space"), f.get("input_edge")))
        exp = sm.expected()
        return report(static, sm.judge(sm.observe(c, which, exp), exp, which))
    finally:
        c.close()


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--static" in argv:
        return report(run_static(ROOT))
    if not argv:
        return driven()
    sys.stderr.write("usage: iphone-seams.py [--static | --selftest]\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
