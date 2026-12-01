#!/usr/bin/env python3
"""i18n check: the String Catalog holds every user-facing string of Sources/Features in 14 languages, and no label is cut off.

Modes (all print their evidence; exit 1 when a check is red or could not be judged):
  --keys         write _captures/i18n/keys.json: the user-facing strings found in Sources/Features, with where each sits
  --build        merge _captures/i18n/translations/<lang>.json into Sources/Resources/Localizable.xcstrings
  --compiled B   the catalogue as Xcode compiled it into app bundle B: every table, every key
  --swift        the Localization sources read the catalogue file in all 14 languages (compiled alone with swiftc)
  --resolver     Words alone with a stub bundle: a stored choice beats the system list, an unknown one follows it
  --mutants      each of the checks above run on a broken copy must go red
  --gap          print, per feature, the hard-coded user strings still in Sources/Features (the migration gap each lane closes)
  --coverage     static, per language: every key the code asks Words.text for has a non-empty value in each of the 14 languages (red names key and language)
  --leaks B      driven: under the rig launched in French, the rows of the main screen, the quick reply and the add-account sheet hold no English catalogue value
  --picked B     driven: system English with whoosh.language=fr, the screens hold no English catalogue value; without the key they do
  --merge-code   add every key the code asks Words.text for and the catalogue lacks, with its 13 translations from _captures/i18n/translations
  --catalogue    static: every key has a translation in every language, placeholders kept, nothing left in English by mistake
  --fit          static: natural width of every short label in every language, at its token size, against its container
  (default)      driven: launch the fixture inbox once per language at 1280x820 under the rig and shoot it.
                 Run: sh scripts/launch-one.sh <bundle> -- --fixture-core sh -c 'WHOOSH_SOCKET_DIR="$D" python3 checks/i18n-check.py'
  --fit-run B    driven: German and French over main, Settings, Search, Welcome at 1280x820 and 960x600, both themes (shots in _captures/i18n/fit)
  --mutant       prove the fit check red: one language given an overlong string for one label (a copy; the catalogue is untouched)
The container of a label would be read with `measure <ax-id>`; the control socket serves no frame for any ax-id yet
(Sources/ControlSocket/Verbs.swift answers "no measurement at <ax-id> yet"), so containers come from docs/CONSTANTS.md.
"""
import json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEAT = os.path.join(ROOT, "Sources", "Features")
CAT = os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings")
CAP = os.path.join(ROOT, "_captures", "i18n")
TRANS = os.path.join(CAP, "translations")
LANGS = [("en", "English"), ("fr", "French"), ("nl", "Dutch"), ("de", "German"), ("es", "Spanish"), ("it", "Italian"),
         ("pt", "Portuguese"), ("pl", "Polish"), ("sv", "Swedish"), ("da", "Danish"), ("nb", "Norwegian Bokmal"),
         ("fi", "Finnish"), ("ja", "Japanese"), ("zh-Hans", "Simplified Chinese")]
LOC = os.path.join(ROOT, "Sources", "Localization")
RIG_ID = "io.nexus.whoosh.rig"
MT_NOTE = "machine-translated, owner review pending"

# ---- the scan: Swift string literals with their calling context -------------------------------------------------
CTX = re.compile(r'(?:\b(?:Text|Button|Label|TextField|SecureField|Toggle|Section|Picker|Menu|LabeledContent|DisclosureGroup|Link|TextEditor)\(\s*$'
                 r'|\.(?:navigationTitle|help|accessibilityLabel|accessibilityHint|accessibilityValue|badge|navigationSubtitle)\(\s*$'
                 r'|\b(?:prompt|placeholder|title|label|hint|subtitle|message|line|text|caption|detail|heading|header|footer|summary|empty|tooltip)\s*:\s*$)')
# Files whose literals are not user-facing: probes, wire formats, model prompts, key names, demo data, brand-new dev messages.
SKIP_FILES = re.compile(r'(Embedding/|LabelReaderLayout\.swift|GlideLayout\.swift|Probe\.swift|MessageBodyDocument|MessageBodyPolicy|MessageBodyPassage|CloudSpeechEngine|FluidAudioEngine|ParakeetCppEngine|Recorders\.swift|'
                        r'DictationController|Spine/|CredentialGuard|ComponentGallery|GalleryWindow|SidebarData|SidebarLabelTree|PhoneAccounts|McpSession|'
                        r'RowFacts|RichHTML|LayaEngine|LayaQuestion|LayaSequence|LayaTokenizer|AskAgents|Shortcuts/|MatryoshkaVector|GemmaWeights|SidebarTargets|'
                        r'MacSystemBridges|SidebarAccountsMenu|NotchSample|NotchRigStage|ComposerModel\+AI|MessageBodyFeature|DictationFeature|OAuthClient\.swift:48)')
SKIP_KEYS = {"%lld", "%@ pt", "%@ · %lld", "%@ %lld", "%lld %lld in %@ %@", "%lld%@%@, %@, to %@", "Label %lld %lld as", " %lld", "Syncing · %@%",
             "trust it from %@ %", "chord %@", "command %@", "Enter", "Escape", "Tab", "Down", "Left", "Right", "Bearer ", "Whoosh", "Models",
             "I can label %lld as %@. Nothing changes until you approve.", "%@ %@ blocked", "Authorization", "Accept", "Selected", "Not selected",
             "Escape", "Work", "Personal", "Clients", "Side", "Provanta", "Billing", "Legal", "Pricing", "Redlines", "Round 2", "RFP 2026", "Whoosh test provider",
             "title: none | text: ", "task: search result | query: ", "Code %@", "Tab for %@"}
# keys the scan cannot read from an interpolation with a nested condition: written out, one per ending
EXTRA_KEYS = [
    ("MessageBody", "Sources/Features/MessageBody/MessageBodyContent.swift", "%lld images blocked"),
    ("MessageBody", "Sources/Features/MessageBody/MessageBodyContent.swift", "1 image blocked"),
    ("InboxList", "Sources/Features/InboxList/InboxListView.swift", "Tab for %@"),
]
# Strings that read the same in a language on purpose (a loanword, a search operator the parser reads in English, a placeholder-only shape).
SAME_ALL = {"%@ (%@)", "%@: %@", "%1$@, %2$@", "%@:%@ · IMAP LOGIN, then LIST", "Microsoft Autodiscover", "J K E H L P"}   # no word in them, or a protocol and a vendor name
# W1 (the lead's ruling of 13:12): "Per account" is Dutch and Italian as it stands ("per" + the app's own nl and it word "account"), "%lld updates"
# is Dutch ("updates" is the Dutch word), "1 file" is Italian ("il file"): each cell judged the same word in that language, not English left in.
SAME_OK = {"nl": {"Per account", "%lld updates", "Account is", "Label %@", "was %@", "was %lld", "· was %lld", "%@ accounts", "1 account", "Open inbox", "Server: %@", "in %@", "%@, in %@", "%lld %@ in %@ %@", "%lld accounts", "%lld mails", "Label · L", "has attachment", "Labels %@", "index %@"},
           "de": {"Label %@", "Server: %@", "%@, in %@", "%lld %@ in %@ %@", "Label · L", "has attachment", "in %@", "Version %@"},
           "it": {"1 file · %@", "1 account", "Server: %@", "%@, in %@", "%lld %@ in %@ %@", "in %@", "Per account", "1 file"},
           "da": {"Server: %@", "%lld mails", "Send, ⌘ Return", "Send (⌘↵)", "Start import", "Version %@"}, "nb": {"Send, ⌘ Return", "Send (⌘↵)"},
           "sv": {"Server: %@", "Version %@", "index %@"}, "fr": {"Version %@", "%@ messages", "%lld conversations", "1 conversation", "%lld messages", "1 message", "Message %@", "has attachment"}}
# Sample rows of a preview or a rule catalogue (a made-up sender, subject or label path), not words of the interface.
SAMPLE_LINE = re.compile(r'\.init\(id: "m\d+"|\.init\(\.(?:rule|model|otherwise)?\w*, "from @|Work › Clients|String\(format: "entry %d|document\.getElementById|"%lld\|%@')
# SM3 (the lead's ruling, 1 Dec): the names kept the same in every language live in ONE list, read by every check that judges "left in English":
# checks/checklib/kept_names.py, each name with the code line that proves it is a product's or a model's own name (BRAND, this file's own set,
# moved there). "J K E H L P" is no name: the Superhuman preset's letters, no word in them (SAME_ALL). And the code's own hand-off of a string,
# shared with the continuity check: checks/checklib/handed.py (the not-a-word rule `log-holder`).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "checklib"))
import handed      # noqa: E402
import kept_names  # noqa: E402


def scan(src):
    i, n, out, line = 0, len(src), [], 1
    while i < n:
        c = src[i]
        if c == "\n": line += 1; i += 1; continue
        if src.startswith("//", i):
            while i < n and src[i] != "\n": i += 1
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2); j = n if j < 0 else j + 2
            line += src.count("\n", i, j); i = j; continue
        if src.startswith('"""', i):
            j = src.find('"""', i + 3); j = n if j < 0 else j + 3
            line += src.count("\n", i, j); i = j; continue
        if c == '"':
            j, depth, buf = i + 1, 0, []
            while j < n:
                d = src[j]
                if d == "\\" and src[j + 1:j + 2] == "(": depth += 1; buf.append("\\("); j += 2; continue
                if depth:
                    if d == "(": depth += 1
                    elif d == ")": depth -= 1
                    buf.append(d); j += 1; continue
                if d == "\\": buf.append(src[j:j + 2]); j += 2; continue
                if d == '"' or d == "\n": break
                buf.append(d); j += 1
            out.append((line, i, "".join(buf))); i = j + 1; continue
        i += 1
    return out


def key_of(lit):
    res, i = [], 0
    while i < len(lit):
        if lit.startswith("\\(", i):
            d, j = 1, i + 2
            while j < len(lit) and d:
                d += (lit[j] == "(") - (lit[j] == ")"); j += 1
            expr = lit[i + 2:j - 1]
            numeric = bool(re.fullmatch(r"(\w+\.)*(count|n|total|unread|waiting|minutes|min|hours|days|index|remaining|seconds|number)", expr.strip())) or expr.strip().endswith(".count")
            res.append("%lld" if numeric else "%@"); i = j
        elif lit[i] == "\\" and i + 1 < len(lit):
            um = re.match(r"\\u\{([0-9A-Fa-f]+)\}", lit[i:])
            if um: res.append(chr(int(um.group(1), 16))); i += len(um.group(0)); continue   # \u{201C} is the character, not text
            res.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\", "'": "'"}.get(lit[i + 1], lit[i + 1])); i += 2
        else:
            res.append(lit[i]); i += 1
    return "".join(res)


NOT_UI_EXACT = {"Add permissions", "Application permissions", "Delegated permissions", "Email, phone, or Skype", "EntraGuide", "Microsoft Graph", "No account? Create one!", "Read and write access to mailboxes via IMAP.", "Request API permissions", "Send emails from mailboxes using SMTP AUTH.", "What type of permissions does your application require?", "Your application needs to access the API as the signed-in user.", "Your application runs as a background service or daemon without a signed-in user.", "‹ All APIs",  # Microsoft Entra's own control names, drawn on the guide's plates as on Microsoft's page (A90)
    " vis=%@ key=%@", "0 armed", " · Esc", " · ⌘I", "%@-%@-%@-%@-%lld", "%@-%lld-%@-%@-%@", "'%@' HH:mm", "EEE HH:mm", "EEEE HH:mm", "d MMM HH:mm", "Laya", "Range", "Sample quote", "before %@",
                "EmbeddingGemma 2 (text, image, audio)", "Qwen2.5 1.5B Instruct (4-bit)", "KnowLine 0.8B", "GLiDE 0.8B", "Fastino Community License", "KnowLine 0.8B Gen1",
                "no cc field yet (contract delta 12)",
                " · ⌘I · Esc", "%@tokens"}   # labels r3: a glyph-only key hint joined to a translated word; a probe row id (LabelGeo)   # the last: a probe reason read by checks (ReaderWords.ccNotServed), never shown to a user   # key hints, date formats, wire fields, model and product names, a search-parser word
NOT_UI_START = ("A quote for 12,000", "January|", "a mailbox read (", "setLabelColour{", "updateSmartFolder{")


def not_ui(k):
    return k in NOT_UI_EXACT or k.startswith(NOT_UI_START) or bool(re.match(r"M-?\d[\d.\s,a-zA-Z-]*$", k) and len(k) > 4)   # the last: an SVG path


def userfacing(k):
    if not_ui(k): return False
    if not re.search(r"[A-Za-z]", k): return False
    if " " in k.strip(): return True
    if re.search(r"[./:_]", k) or re.fullmatch(r"[A-Z0-9]{1,12}", k) and k != "OK" or re.fullmatch(r"Shift\+\w", k) or k.startswith("NS") or "%02x" in k or k[0] in "⌘⇧⌃⌥" or re.fullmatch(r"Whoosh\w+ClientId", k) or "bytes instead of" in k or k.startswith("%@%@%@") or k.startswith("%lld %@ in"): return False
    if re.fullmatch(r"[a-z0-9._:/#@\-]+", k) or re.fullmatch(r"[a-z]+[A-Z][A-Za-z0-9]*", k): return False
    if re.fullmatch(r"[A-Za-z]+[_\-.][A-Za-z0-9_.\-]+", k): return False
    return bool(re.match(r"[A-Z%·…“‘]", k)) or any(ord(ch) > 127 for ch in k)


def literals():
    """Every user-facing literal in Sources/Features: dicts feature, file, line, key, words (in a *Words file), ctx (a UI call)."""
    rows = []
    for dp, _, fn in os.walk(FEAT):
        for f in sorted(fn):
            if not f.endswith(".swift"): continue
            p = os.path.join(dp, f); rel = os.path.relpath(p, ROOT)
            if SKIP_FILES.search(rel): continue
            src = open(p, encoding="utf-8").read()
            feat = os.path.relpath(p, FEAT).split(os.sep)[0]
            for line, pos, lit in scan(src):
                k = key_of(lit)
                if k in SKIP_KEYS or not userfacing(k): continue
                before = src[max(0, pos - 60):pos].replace("\n", " ")
                ls = src.rfind("\n", 0, pos) + 1
                code = src[ls:src.find("\n", pos)]
                asserty = re.search(r"assert|XCTAssert|print\(|precondition|fatalError|log\(", before + code[:40])
                if asserty or "<" in k and ">" in k or SAMPLE_LINE.search(code): continue
                rows.append({"feature": feat, "file": rel, "line": line, "key": k, "ui": bool(CTX.search(before)),
                             "words": "Words" in f, "wt": "Words.text(" in before, "src": code.strip()[:160]})
    for feat, path, k in EXTRA_KEYS:
        rows.append({"feature": feat, "file": path, "line": 0, "key": k, "ui": False, "words": True, "src": "written out by the i18n lane"})
    return rows


def keys():
    seen = {}
    for r in literals():
        seen.setdefault(r["key"], []).append(r)
    return seen


def load_catalogue():
    return json.load(open(CAT, encoding="utf-8"))


def cmd_keys():
    ks = keys()
    out = [{"key": k, "features": sorted({r["feature"] for r in v}), "where": ["%s:%d  %s" % (r["file"], r["line"], r["src"]) for r in v[:2]]}
           for k, v in sorted(ks.items())]
    os.makedirs(CAP, exist_ok=True)
    json.dump(out, open(os.path.join(CAP, "keys.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("%d distinct user-facing strings in Sources/Features" % len(out))
    return 0



# ---- the catalogue ----------------------------------------------------------------------------------------------
def lang_code(code):
    return {"pt": "pt-BR"}.get(code, code)


def translations():
    out = {}
    for code, _ in LANGS[1:]:
        p = os.path.join(TRANS, code if code != "pt" else "pt-BR") + ".json"
        out[code] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    return out


def cmd_build():
    ks = json.load(open(os.path.join(CAP, "keys.json"), encoding="utf-8"))
    tr = translations()
    strings = {}
    for e in ks:
        k = e["key"]
        loc = {"en": {"stringUnit": {"state": "translated", "value": k}}}
        for code, _ in LANGS[1:]:
            if k in tr[code]:
                loc[code] = {"stringUnit": {"state": "translated", "value": tr[code][k]}}
        strings[k] = {"comment": "%s (%s). %s." % (", ".join(e["features"]), e["where"][0].split("  ")[0], MT_NOTE),
                      "extractionState": "extracted_with_value", "localizations": loc}
    os.makedirs(os.path.dirname(CAT), exist_ok=True)
    doc = {"sourceLanguage": "en", "strings": strings, "version": "1.0"}
    open(CAT, "w", encoding="utf-8").write(json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print("wrote %s: %d strings x %d languages" % (os.path.relpath(CAT, ROOT), len(strings), len(LANGS)))
    return 0


PH = re.compile(r"%(?:\d+\$)?(?:@|lld|d)")


def placeholders(t):
    return sorted(re.sub(r"\d+\$", "", m) for m in PH.findall(t))


def is_symbolic(k):
    """A catalogue key that is a name (`entra-guide.s26.say`), not the English sentence itself: its placeholders live in the English value."""
    return " " not in k and NOT_WORD_TEMPLATE.fullmatch(k) is not None


def live_words(rows_by_key=None, rules=None):
    """The keys the catalogue must hold: every user-facing literal of Sources/Features minus the named not-a-word rules (sample data, log lines,
    folder matchers, command names: `drop_non_words`, the same rules `--coverage` uses; each has a case in `--selftest`)."""
    ks = keys() if rows_by_key is None else rows_by_key
    return set(drop_non_words({k: ["%s:%d  %s" % (r["file"], r["line"], r["src"]) for r in rows] for k, rows in ks.items()}, rules)[0])


def one_text(e, marks=True):
    """SM2 (the lead's ruling, 1 Dec): the catalogue's own mark of a name kept in every language, `"shouldTranslate": false` on the key. Its
    cells (kept, or dropped by Xcode's rewrite) read the key's own English text in every language (Words.text falls back to the key)."""
    return marks and e.get("shouldTranslate") is False


def catalogue_findings(cat, live, symbolic=True, same_ok=None, same_all=None, marks=True, names=None):
    """(findings, english, missing): the flags exist so that `--selftest` can switch one allowance off and see its case go red. `names`: the
    one list of names (kept_names, proven in this tree) unless given."""
    names = kept_names.names(ROOT) if names is None else names
    same_ok = SAME_OK if same_ok is None else same_ok
    same_all = SAME_ALL if same_all is None else same_all
    bad, english = [], {}
    missing_keys = sorted(live - set(cat))
    for k, e in cat.items():
        if one_text(e, marks):   # SM2: a marked name: never missing, never left in English; a cell it keeps must still be its text
            for code, name in LANGS:
                v = e.get("localizations", {}).get(code, {}).get("stringUnit", {}).get("value")
                if v is not None and v != k: bad.append("%s: %s reads %r, not the name (it is marked shouldTranslate false)" % (k[:50], name, v[:50]))
            continue
        en = e.get("localizations", {}).get("en", {}).get("stringUnit", {}).get("value")
        want = placeholders(en) if symbolic and en is not None and is_symbolic(k) else placeholders(k)
        for code, name in LANGS:
            v = e.get("localizations", {}).get(code, {}).get("stringUnit", {}).get("value")
            if v is None or not v.strip(): bad.append("%s: no %s translation" % (k[:50], name)); continue
            if placeholders(v) != want: bad.append("%s: %s changes the placeholders (%s)" % (k[:50], name, v[:50]))
            if (v[:1] == " ") != (k[:1] == " ") or (v[-1:] == " ") != (k[-1:] == " "): bad.append("%s: %s changes the edge spaces" % (k[:50], name))
            if code != "en" and v == k and " " in k.strip() and k not in names and k not in same_ok.get(code, ()) and k not in same_all: english.setdefault(code, []).append(k)
    for k in missing_keys: bad.append("%s: found in Sources/Features, not in the catalogue" % k[:60])
    for code, lst in english.items(): bad.extend("%s: still English in %s" % (x[:50], code) for x in lst)
    return bad, english, missing_keys


def cmd_catalogue():
    """Every key in every language, placeholders and edge spaces kept, no sentence left in English."""
    if not os.path.exists(CAT):
        print("RED  no catalogue at %s" % os.path.relpath(CAT, ROOT)); return 1
    cat = load_catalogue()["strings"]
    live = live_words()
    # W1: the words the system reads are judged in its table under its key (system_read): their `%@` forms leave, their system keys stand
    sr = system_read()
    live = (live - system_moved({k: ["%s:%d  %s" % (r["file"], r["line"], r["src"]) for r in rows] for k, rows in keys().items() if k in live}, sr)) | {e[1] for e in sr if e[0] == "Localizable"}
    bad, english, missing_keys = catalogue_findings(cat, live)
    bad = bad + system_red(sr, system_tables(cat))
    stale = sorted(set(cat) - live)
    n = len(cat)
    print("catalogue: %d strings x %d languages = %d cells; %d keys in the code, %d missing, %d no longer in the code" %
          (n, len(LANGS), n * len(LANGS), len(live), len(missing_keys), len(stale)))
    for code, lst in english.items():
        print("  left in English in %s: %s" % (code, "; ".join(x[:40] for x in lst[:6])))
    for b in bad[:40]: print("RED  " + b)
    print("catalogue: %s" % ("GREEN" if not bad else "RED, %d findings" % len(bad)))
    return 1 if bad else 0


# ---- round 2, one language throughout ------------------------------------------------------------------------------
SRC = os.path.join(ROOT, "Sources")


def code_keys():
    """Every key a Words.text(...) call in Sources can ask for: key -> ["file:line  source line"]. The first argument may be a ternary
    (`open ? "Hide the accounts" : "Show one row per account"`): every string literal at the top level of that argument counts."""
    res = {}
    for dp, _, fn in os.walk(SRC):
        for f in sorted(fn):
            if not f.endswith(".swift"): continue
            p = os.path.join(dp, f); rel = os.path.relpath(p, ROOT)
            src = open(p, encoding="utf-8").read()
            lits = scan(src)
            for m in re.finditer(r"Words\.text\(", src):
                start, depth, i, end = m.end(), 1, m.end(), None
                skip = {pos for _, pos, _ in lits}
                while i < len(src) and depth:
                    c = src[i]
                    if c == '"':
                        j = i + 1
                        while j < len(src) and src[j] != '"' and src[j] != "\n": j += 2 if src[j] == "\\" else 1
                        i = j + 1; continue
                    if c in "([{": depth += 1
                    elif c in ")]}": depth -= 1
                    elif c == "," and depth == 1 and end is None: end = i
                    i += 1
                end = end if end is not None else i
                for line, pos, lit in lits:
                    if start <= pos < end and not _nested(src, start, pos):
                        ls = src.rfind("\n", 0, pos) + 1
                        res.setdefault(key_of(lit), []).append("%s:%d  %s" % (rel, line, src[ls:src.find("\n", pos)].strip()[:140]))
    return res


def _nested(src, start, pos):
    """True when the literal at pos sits inside a bracket opened after the call's own '(' (an argument of an inner call)."""
    depth, i = 0, start
    while i < pos:
        c = src[i]
        if c == '"':
            j = i + 1
            while j < len(src) and src[j] != '"' and src[j] != "\n": j += 2 if src[j] == "\\" else 1
            i = j + 1; continue
        if c in "([{": depth += 1
        elif c in ")]}": depth -= 1
        i += 1
    return depth > 0


# Words handed to Words.text by a variable, so no literal in a call shows them: the built-in label names the core serves and the key names a
# KeyCap prints. Each is asked of the catalogue so that the one-line change in its lane (Words.text(name)) finds it in every language.
DYNAMIC_KEYS = {"Mark done": "foot-strip hint for E (macshell r9, passed as data from the preset)", "Pop out": "foot-strip hint for ⇧⌘P (macshell r9)","Needs Reply": "built-in label name served by the core (InboxList tab strip, sidebar, chips)",
                "Promotions": "built-in label name served by the core", "Social": "built-in label name served by the core",
                "Inbox": "mailbox name served by the core",
                **{k: "key name printed by KeyCap (Sources/Features/Components/SmallControls.swift:10), chord spelling of Sources/Features/Shortcuts/ChordKit.swift:18"
                   for k in ("Enter", "Escape", "Space", "Backspace", "Up", "Down", "Left", "Right")}}


# ---- what is NOT a word shown to anyone (tests-r58 round 3): the scan reads every string literal, so it also reads these. Each rule is named, has a selftest
# case and a mutant (`--selftest`); a key is dropped only when EVERY site that asks for it is one of these, so one real Words.text site keeps it red.
NOT_WORD_SITE_FILES = re.compile(r"Fixture[A-Za-z]*\.swift:|RepliesDoors\.swift:|RichTextFixture\.swift:")            # sample data a fixture or a rig serves
NOT_WORD_SITE_LINE = re.compile(r"CalendarLog\.line\(|Refusal\(words: \"(?:fixture |usage: fixture)|HiddenRig\.allowSystemUI|"   # log lines, fixture verbs, rig panels
                                r"setLocalizedDateFormatFromTemplate|holdToDictateKey|\bsentNames\b|^\S+:\d+\s+(?:case|return) \"[^\"]*\"(?:, \"[^\"]*\")*:|"   # a date template, a key name, folder-name matchers
                                r"^\S+:\d+\s+\"[^\"]*\",\s*\"|return \"SetReply|case \.use: return \"SetReplyUseEnabled\"")                                        # command names
NOT_WORD_TEMPLATE = re.compile(r"[a-z][a-z0-9_-]*(\.[A-Za-z0-9_%@-]+)+")      # a catalogue key built at run time: `entra-guide.c%@.title`, `inbox.view.%@.help`
NOT_WORD_PAGE_SCRIPT = re.compile(r"\bdocument\.(?:body|documentElement|scrollingElement|getElementById|querySelector)\b|\b\w+\.(?:style|dataset)\.\w+\s*=")   # JavaScript the app injects in a mail page (MessageBodyFit.script), never shown
NOT_WORD_ALLOW = {"Fn": "the Fn key's name, printed as a key",
                  "d MMM": "a date template", "NSOpenPanel replies folder": "a rig panel's name",
                  "RunVoiceAnalysis": "a core command name", "SetReplySourceEnabled": "a core command name", "SetReplyUseEnabled": "a core command name",
                  "SENT ITEMS": "a folder name matched, not shown", "SENT MESSAGES": "a folder name matched, not shown"}
# the app's log door (the lead's order of 29 Nov 12:20): a string that is an argument of a PhoneActLog log function (`PhoneActLog.<name>("…")`), or of
# PhoneActLog's own `emit("…")` inside PhoneActLog.swift, is a line of ui.log, never a word shown to anyone. Narrow: per site, the key's fixed parts (its
# words around the placeholders) must all stand, in order, inside that call's string argument.
LOG_DOOR_CALL = re.compile(r'PhoneActLog\.\w+\(\s*"|(?<![\w.])emit\(\s*"')


def log_door_args(site):
    """The string arguments of the log door's calls on one site line, each as (text, closed): from the call's opening quote to its closing one, an
    interpolation `\\(…)` read whole (it may hold quotes of its own) and kept as one mark; `closed` False when the site line ends first (the scan keeps
    the head of a long line). `emit` counts only inside PhoneActLog.swift."""
    out = []
    for m in LOG_DOOR_CALL.finditer(site):
        if not m.group(0).startswith("PhoneActLog") and "PhoneActLog.swift:" not in site:
            continue
        i, depth, arg, closed = m.end(), 0, [], False
        while i < len(site):
            c = site[i]
            if depth:
                depth += {"(": 1, ")": -1}.get(c, 0)
                i += 1
            elif c == '"':
                closed = True
                break
            elif c == "\\" and i + 1 < len(site):
                if site[i + 1] == "(":
                    depth, i = 1, i + 2
                    arg.append("\x00")
                else:
                    arg.append(site[i + 1])
                    i += 2
            else:
                arg.append(c)
                i += 1
        out.append(("".join(arg), closed))
    return out


def log_door(k, sites):
    """Every site of the key hands it to the log door: the key, its placeholders as one mark, IS the call's string (or, on a site line the scan cut
    short, begins with all of it that the line shows)."""
    want = re.sub(r"%(?:@|lld|ld|d)", "\x00", k)
    def held(site):
        for arg, closed in log_door_args(site):
            if arg and (want == arg if closed else want.startswith(arg)):
                return True
        return False
    return all(held(x) for x in sites)


def source_lines(rel):
    """The lines of a file of the tree (relative to ROOT), or None."""
    p = os.path.join(ROOT, rel)
    return open(p, encoding="utf-8").read().split("\n") if os.path.isfile(p) else None


def log_door_let(k, sites, read=source_lines, drawn=True):
    """W1 (the lead's order of 29 Nov 13:04): a string bound by `let NAME = "…"` whose every site hands NAME, as the ONLY argument, to the log door
    (`emit(NAME)` inside PhoneActLog.swift, or `PhoneActLog.<name>(NAME)`) within the next 6 lines of its file, and where nothing in those lines draws
    NAME (`Text(`, `Label(`, `Button(`, `.text(`). `drawn` False is the self-test's broken copy (the drawing test left out)."""
    want = re.sub(r"%(?:@|lld|ld|d)", "\x00", k)
    def held(site):
        m = re.match(r"(\S+):(\d+)\s+let (\w+) = (\".*)$", site)
        if not m:
            return False
        rel, line, name = m.group(1), int(m.group(2)), m.group(3)
        args = log_door_args("PhoneActLog.x(" + m.group(4))
        if not args or args[0][0] != want:
            return False
        lines = read(rel)
        if not lines:
            return False
        window = "\n".join(lines[line:line + 6])
        door = re.search(r"(?:(?<![\w.])emit|PhoneActLog\.\w+)\(\s*%s\s*\)" % re.escape(name), window)
        if door and door.group(0).startswith("emit") and not rel.endswith("PhoneActLog.swift"):
            door = None
        shown = re.search(r"(?:\bText|\bLabel|\bButton|\.text)\(\s*%s\b" % re.escape(name), window)
        return bool(door) and not (drawn and shown)
    return all(held(x) for x in sites)


# W1 (the lead's order of 29 Nov 13:04, _captures/words-gap/notes.md): the keys of the coverage's list that are not words a person reads, each named with
# its reason and the files that ask it today (log lines kept in a variable, test ids, the test copy's probe reasons, plist keys, codes, formats, the
# sample mail's own text). Narrow: a key is dropped only while EVERY site that asks it is in one of its named files; a new site elsewhere keeps it red.
W1_NOT_WORDS = {
    " answers=%@ words_ms=%@ ranked_ms=%@ dropped=%@ rows=%@ names=%@ make_ms=%@": ("a log line's text (ui.log, frame.log), never shown to a person", ["Sources/Features/SearchPhone/SearchPhoneTimes.swift"]),
    " frame_values=%@ side_appeared=%@": ("a log line's text (ui.log, frame.log), never shown to a person", ["Sources/Features/PhoneFrame/PhoneFrameBodies.swift"]),
    " safe=%@ safe_source=boxes status=%@ keys_top=%@ source=%@": ("a log line's text (ui.log, frame.log), never shown to a person", ["Sources/Features/PhoneFrame/PhoneSystemBlock.swift"]),
    "%@ frame: regions=%lld occl=%@ div=%@": ("a log line's text (ui.log, frame.log), never shown to a person", ["Sources/Features/PhoneFrame/PhoneSystemBlock.swift"]),
    "%@ ui: suppressed=%@": ("a log line's text (ui.log, frame.log), never shown to a person", ["Sources/Features/PhoneFrame/PhoneActLog.swift"]),
    "%@x%@": ("a size or a cache key built of numbers, no word", ["Sources/Features/PhoneFrame/PhoneFrameFeature.swift"]),
    "%@|%@x%@|%@": ("a size or a cache key built of numbers, no word", ["Sources/Features/PhoneFrame/PhoneFrameStateKeys.swift"]),
    "%lld %": ("a number and the percent sign: no letter (the space before % is the app's own choice for every language)", ["Sources/Features/LabelsPhone/LabelsPhoneWords.swift"]),
    "AUTHENTICATIONFAILED": ("an IMAP response code (RFC 5530) the phone compares, never shown", ["Sources/Features/NoticesPhone/NoticeKinds.swift"]),
    "AUTHORIZATIONFAILED": ("an IMAP response code (RFC 5530) the phone compares, never shown", ["Sources/Features/NoticesPhone/NoticeKinds.swift"]),
    "AppMark": ("an asset name", ["Sources/Features/LiveActivityPhone/SendCountdownMetrics.swift"]),
    "CFBundleDisplayName": ("an Info.plist key the code reads", ["Sources/Features/SettingsPhone/SettingsPhoneGeneralPage.swift"]),
    "CFBundleIconFiles": ("an Info.plist key the code reads", ["Sources/Features/SettingsPhone/SettingsPhoneAppIcon.swift"]),
    "CFBundleIcons": ("an Info.plist key the code reads", ["Sources/Features/SettingsPhone/SettingsPhoneAppIcon.swift"]),
    "CFBundleName": ("an Info.plist key the code reads", ["Sources/Features/SettingsPhone/SettingsPhoneGeneralPage.swift"]),
    "CFBundlePrimaryIcon": ("an Info.plist key the code reads", ["Sources/Features/SettingsPhone/SettingsPhoneAppIcon.swift"]),
    "CFBundleShortVersionString": ("an Info.plist key the code reads", ["Sources/Features/SettingsPhone/SettingsPhoneGeneralPage.swift"]),
    "CFBundleVersion": ("an Info.plist key the code reads", ["Sources/Features/SettingsPhone/SettingsPhoneGeneralPage.swift"]),
    "Communication Notifications": ("Apple's capability name, named in the test copy's picture outcome, never translated by Apple either", ["Sources/Features/NoticesPhone/NoticeSettings.swift"]),
    "Done door": ("the rule sheet's reason, kept for the test copy's probe (LabelsContactsPhoneState+List.swift), never drawn", ["Sources/Features/LabelsPhone/LabelsPhoneChainClicks.swift"]),
    "Fri": ("the English day names the sample data is parsed by (WelcomeSampleFacts.swift:31), never shown", ["Sources/Features/WelcomePhone/WelcomeSampleFacts.swift"]),
    "Hi Assem, as discussed, the unit price at 12,000 is 0.84 EUR, delivery in week 4.": ("the Mac's sample mail's own text (sample data, WelcomeNotifyWall.swift:41-43), the same in every language as a mail is", ["Sources/Features/WelcomePhone/WelcomeNotifyWall.swift"]),
    "Mac": ("a product name matched in a sentence (SettingsAIPhoneWords.swift:118 `d.contains(\"Mac\")`), never shown alone", ["Sources/Features/SettingsAIPhone/SettingsAIPhoneWords.swift"]),
    "Mon": ("the English day names the sample data is parsed by (WelcomeSampleFacts.swift:31), never shown", ["Sources/Features/WelcomePhone/WelcomeSampleFacts.swift"]),
    "PreferenceSpecifiers": ("a Settings.bundle plist key or file name the preview reads", ["Sources/Features/OutsidePreviews/OutsidePreviewsSettings.swift"]),
    "ReplyPhoneScrollToQuote": ("a Notification.Name", ["Sources/Features/ReplyPhone/ReplyPhoneFoot.swift"]),
    "Root": ("a Settings.bundle plist key or file name the preview reads", ["Sources/Features/OutsidePreviews/OutsidePreviewsSettings.swift"]),
    "Sat": ("the English day names the sample data is parsed by (WelcomeSampleFacts.swift:31), never shown", ["Sources/Features/WelcomePhone/WelcomeSampleFacts.swift"]),
    "Sun": ("the English day names the sample data is parsed by (WelcomeSampleFacts.swift:31), never shown", ["Sources/Features/WelcomePhone/WelcomeSampleFacts.swift"]),
    "The person declined the sign-in.": ("the test copy's scripted provider answer (SignInFeature.swift:63, a test door's callback)", ["Sources/Features/SignIn/SignInFeature.swift"]),
    "Thu": ("the English day names the sample data is parsed by (WelcomeSampleFacts.swift:31), never shown", ["Sources/Features/WelcomePhone/WelcomeSampleFacts.swift"]),
    "DefaultValue": ("a Settings.bundle plist key or file name the preview reads (found by the catalogue's scan, not the coverage's)", ["Sources/Features/OutsidePreviews/OutsidePreviewsSettings.swift"]),
    "Title": ("a Settings.bundle plist key or file name the preview reads", ["Sources/Features/OutsidePreviews/OutsidePreviewsSettings.swift"]),
    "Tue": ("the English day names the sample data is parsed by (WelcomeSampleFacts.swift:31), never shown", ["Sources/Features/WelcomePhone/WelcomeSampleFacts.swift"]),
    "Type": ("a Settings.bundle plist key or file name the preview reads", ["Sources/Features/OutsidePreviews/OutsidePreviewsSettings.swift"]),
    "Wed": ("the English day names the sample data is parsed by (WelcomeSampleFacts.swift:31), never shown", ["Sources/Features/WelcomePhone/WelcomeSampleFacts.swift"]),
    "add rule: no line in chain %@": ("the rule sheet's reason, kept for the test copy's probe (LabelsContactsPhoneState+List.swift), never drawn", ["Sources/Features/LabelsPhone/LabelsContactsPhoneState+List.swift"]),
    "asked %.1f": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneScreenScroll.swift"]),
    "closed: %@": ("the rule sheet's reason, kept for the test copy's probe (LabelsContactsPhoneState+List.swift), never drawn", ["Sources/Features/LabelsPhone/LabelsContactsPhoneState+List.swift"]),
    "dismissed by the sheet": ("the rule sheet's reason, kept for the test copy's probe (LabelsContactsPhoneState+List.swift), never drawn", ["Sources/Features/LabelsPhone/LabelsContactsPhoneState+List.swift"]),
    "empty paragraph": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneBody.swift"]),
    "footKey %@ fieldKey %@ more %@ foot.h %@ column.h %@ inner.h %@ edge %@ kb %@": ("the frame's layout reason, kept for the probe (PhoneColumnRoom.why, PhoneFrame, PhoneRegistry.conflicts), never drawn", ["Sources/Features/PhoneFrame/PhoneDuoColumnRoom.swift"]),
    "held by the person": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneFound.swift"]),
    "holds the mail": ("the Duo panes' answer word, kept for the probe (DuoPanesActs.swift:76-80), never drawn", ["Sources/Features/DuoPanes/DuoPanesActs.swift"]),
    "in view": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneFound.swift"]),
    "keyboard done": ("the rule sheet's reason, kept for the test copy's probe (LabelsContactsPhoneState+List.swift), never drawn", ["Sources/Features/LabelsPhone/LabelRuleSheetPhone.swift"]),
    "last reported": ("the frame's layout reason, kept for the probe (PhoneColumnRoom.why, PhoneFrame, PhoneRegistry.conflicts), never drawn", ["Sources/Features/PhoneFrame/PhoneFrameStateKeys.swift"]),
    "late nil dropped: asked %@, appeared %@": ("the rule sheet's reason, kept for the test copy's probe (LabelsContactsPhoneState+List.swift), never drawn", ["Sources/Features/LabelsPhone/LabelsContactsPhoneState+List.swift"]),
    "left: its last copy disappeared": ("the rule sheet's reason, kept for the test copy's probe (LabelsContactsPhoneState+List.swift), never drawn", ["Sources/Features/LabelsPhone/LabelsPhoneRest.swift"]),
    "left: no copy drawn at the close": ("the rule sheet's reason, kept for the test copy's probe (LabelsContactsPhoneState+List.swift), never drawn", ["Sources/Features/LabelsPhone/LabelsContactsPhoneState+List.swift"]),
    "level above": ("the Duo panes' answer word, kept for the probe (DuoPanesActs.swift:76-80), never drawn", ["Sources/Features/DuoPanes/DuoPanesActs.swift"]),
    "list hidden": ("the Duo panes' answer word, kept for the probe (DuoPanesActs.swift:76-80), never drawn", ["Sources/Features/DuoPanes/DuoPanesActs.swift"]),
    "no content box": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneScreenScroll.swift"]),
    "no mark in the page": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhonePaper.swift"]),
    "no mark in the text": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneBody.swift"]),
    "no paper box": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhonePaper.swift"]),
    "no passage": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneFound.swift"]),
    "no passage key": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhonePaper.swift"]),
    "no row box": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneScreenScroll.swift"]),
    "no top": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneFound.swift"]),
    "no visible box": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneFound.swift"]),
    "not drawn": ("the Duo panes' answer word, kept for the probe (DuoPanesActs.swift:76-80), never drawn", ["Sources/Features/DuoPanes/DuoPanesActs.swift"]),
    "not judged: no arrival was delivered yet (fixture deliver)": ("a control-socket answer of the test copy (ControlFailure)", ["Sources/Features/PushClient/PushClientRig.swift"]),
    "not judged: no notice was posted after the last delivered arrival": ("a control-socket answer of the test copy (ControlFailure)", ["Sources/Features/PushClient/PushClientRig.swift"]),
    "not shown": ("the Duo panes' answer word, kept for the probe (DuoPanesActs.swift:76-80), never drawn", ["Sources/Features/DuoPanes/DuoPanesActs.swift"]),
    "open %@": ("the rule sheet's reason, kept for the test copy's probe (LabelsContactsPhoneState+List.swift), never drawn", ["Sources/Features/LabelsPhone/LabelsContactsPhoneState+List.swift"]),
    "own %@ keys %@ surface %@ mode %@": ("the frame's layout reason, kept for the probe (PhoneColumnRoom.why, PhoneFrame, PhoneRegistry.conflicts), never drawn", ["Sources/Features/PhoneFrame/PhoneFrame.swift"]),
    "page not shown": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneFound.swift"]),
    "q.send false, phase %@": ("the reply's send reason, kept for the probe (ReplyPhoneState.lastSend), never drawn", ["Sources/Features/ReplyPhone/ReplyPhoneState.swift"]),
    "q.send true, phase %@, outbox %@, popped %@, top %@": ("the reply's send reason, kept for the probe (ReplyPhoneState.lastSend), never drawn", ["Sources/Features/ReplyPhone/ReplyPhoneState.swift"]),
    "result %@": ("a test id of the quick start's scene boxes (scenePart, sceneNoRoom), served to the checks, never drawn", ["Sources/Features/WelcomePhone/WelcomeTryIt.swift"]),
    "row 1": ("a test id of the quick start's scene boxes (scenePart, sceneNoRoom), served to the checks, never drawn", ["Sources/Features/WelcomePhone/WelcomeStages.swift"]),
    "row 2": ("a test id of the quick start's scene boxes (scenePart, sceneNoRoom), served to the checks, never drawn", ["Sources/Features/WelcomePhone/WelcomeStages.swift"]),
    "row 3": ("a test id of the quick start's scene boxes (scenePart, sceneNoRoom), served to the checks, never drawn", ["Sources/Features/WelcomePhone/WelcomeStages.swift"]),
    "same key": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneFound.swift"]),
    "the panes closed": ("the send wave's interruption reason, kept for the probe (SendWavePhoneStage.interrupt), never drawn", ["Sources/Features/DuoPanes/DuoPanesWave.swift"]),
    "the send left its state": ("the send wave's interruption reason, kept for the probe (SendWavePhoneStage.interrupt), never drawn", ["Sources/Features/DuoPanes/DuoPanesWave.swift"]),
    "the sign-in sheet was closed before the sign-in finished": ("a matcher: the engine's words compared by prefix (AddAccountOAuth.swift:89), the person reads SignInWords.cancelled", ["Sources/Features/AddAccount/AddAccountOAuth.swift"]),
    "tiles line 2": ("a test id of the quick start's scene boxes (scenePart, sceneNoRoom), served to the checks, never drawn", ["Sources/Features/WelcomePhone/WelcomeStages.swift"]),
    "undo source drawn by a sheet and the frame": ("the frame's layout reason, kept for the probe (PhoneColumnRoom.why, PhoneFrame, PhoneRegistry.conflicts), never drawn", ["Sources/Features/PhoneFrame/PhoneCapsule.swift"]),
    "waiting for the marks": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneFound.swift"]),
    "waiting for the page to show": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneBody.swift", "Sources/Features/ThreadPhone/ThreadPhonePaper.swift"]),
    "waiting for the page's marks": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneBody.swift"]),
    "waiting for the paragraph's box": ("the open mail's scroll or found-passage reason, kept for the test copy's probe (ThreadFound.lastMove, ThreadDrawn.rowScroll), never drawn", ["Sources/Features/ThreadPhone/ThreadPhoneBody.swift"]),
    "word:list only": ("a test id of a drawn box (sceneBox), the word itself is WelcomePhoneWords.listOnly", ["Sources/Features/WelcomePhone/WelcomeNotifyWall.swift"]),
    "yyyy-MM-dd HH.mm.ss": ("a date format of a file name (ComposerPhoneCapture.swift:28, en_US_POSIX)", ["Sources/Features/ComposerPhone/ComposerPhoneCapture.swift"]),
}


def log_holder(k, sites, root=ROOT):
    """SM3: every site of the key is a literal whose holder the code hands only to a log line or a test row (checks/checklib/handed.py, the
    reading the continuity check shares): no interface word."""
    if any(f(k, sites) for r, f in NOT_WORD_RULES.items() if r != "log-holder"):
        return False   # every other rule's own keys stay theirs (each rule's broken copy in --selftest still turns its cases red)
    c = handed.code(root)
    def logged(site):
        m = re.match(r"(\S+):(\d+)", site)
        return bool(m) and c.literal_verdict(m.group(1), int(m.group(2))) == "log"
    return bool(sites) and all(logged(x) for x in sites)


NOT_WORD_RULES = {
    "sample-file": lambda k, sites: all(NOT_WORD_SITE_FILES.search(x) for x in sites),
    "log-or-matcher-line": lambda k, sites: all(NOT_WORD_SITE_LINE.search(x) for x in sites),
    "key-template": lambda k, sites: "%@" in k and NOT_WORD_TEMPLATE.fullmatch(k) is not None,
    "allow-list": lambda k, sites: k in NOT_WORD_ALLOW,
    "page-script": lambda k, sites: NOT_WORD_PAGE_SCRIPT.search(k) is not None and not any("Words.text(" in x for x in sites),
    "log-door": log_door,
    "log-door-let": log_door_let,
    "log-holder": log_holder,
    "named-not-word": lambda k, sites: k in W1_NOT_WORDS and all(x.split(":")[0] in W1_NOT_WORDS[k][1] for x in sites),
}


def drop_non_words(ck, rules=None):
    """(kept, {rule: [dropped keys]}) : a key goes at the first rule that holds for it."""
    rules = NOT_WORD_RULES if rules is None else rules
    kept, dropped = {}, {r: [] for r in rules}
    for k, sites in ck.items():
        hit = next((r for r, f in rules.items() if f(k, sites)), None)
        if hit: dropped[hit].append(k)
        else: kept[k] = sites
    return kept, dropped


def universe(skip=True):
    """What the interface can show: every Words.text key, plus every user-facing literal still hard-coded in Sources/Features (each becomes a key when its lane migrates).
    Strings that are not words shown to anyone are dropped by the named rules above (`skip=False` lists them all)."""
    ck = code_keys()
    for k, rows in keys().items():
        ck.setdefault(k, ["%s:%d  %s" % (rows[0]["file"], rows[0]["line"], rows[0]["src"])])
    for k, why in DYNAMIC_KEYS.items(): ck.setdefault(k, ["dynamic  " + why])
    return drop_non_words(ck)[0] if skip else ck


def cell(cat, k, code):
    return cat.get(k, {}).get("localizations", {}).get(code, {}).get("stringUnit", {}).get("value")


def coverage(cat, ck, marks=True):
    """(red lines, per-language count of missing or empty cells). SM2: a key the catalogue marks as a name (one_text) is never missing."""
    red, per = [], {c: 0 for c, _ in LANGS}
    for k in sorted(ck):
        if one_text(cat.get(k, {}), marks):
            continue
        for code, name in LANGS:
            v = cell(cat, k, code)
            if v is None or not v.strip():
                per[code] += 1
                red.append("%s: %s has %s  (%s)" % (repr(k)[:70], name, "no cell" if v is None else "an empty value", ck[k][0].split("  ")[0]))
    return red, per


APPSHORT = os.path.join(ROOT, "Sources", "Resources", "AppShortcuts.xcstrings")
SUMMARY_LIT = re.compile(r'\bSummary\(\s*"((?:[^"\\]|\\.)*)"')
PHRASES = re.compile(r'\bphrases:\s*\[(.*?)\]', re.S)
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')


def system_read(files=None):
    """W1: every string the system reads from a table itself, as (table, system key, the key's `%@` form, "file:line"). `files` {rel: text} is the
    self-test's door; by default every Swift file of Sources/Features."""
    if files is None:
        files = {}
        for dp, _, fn in os.walk(FEAT):
            for f in fn:
                if f.endswith(".swift"):
                    p = os.path.join(dp, f); files[os.path.relpath(p, ROOT)] = open(p, encoding="utf-8").read()
    out = []
    for rel, src in sorted(files.items()):
        line = lambda at: src.count("\n", 0, at) + 1
        for m in SUMMARY_LIT.finditer(src):
            lit = m.group(1)
            out.append(("Localizable", re.sub(r"\\\(\\\.\$(\w+)\)", r"${\1}", lit), re.sub(r"\\\([^)]*\)", "%@", lit), "%s:%d" % (rel, line(m.start(1)))))
        for m in PHRASES.finditer(src):
            for q in LIT.finditer(m.group(1)):
                lit = q.group(1)
                out.append(("AppShortcuts", lit.replace("\\(.applicationName)", "${applicationName}"), re.sub(r"\\\([^)]*\)", "%@", lit),
                            "%s:%d" % (rel, line(m.start(1) + q.start(1)))))
    return out


def system_red(entries, tables, langs=None):
    """The red lines of the system-read words: each missing table, missing entry, missing or empty cell, and cell that lost a `${…}` of its key."""
    red = []
    for table, key, _, site in entries:
        cat = tables.get(table)
        for code, name in (langs or LANGS):
            v = None if cat is None else cell(cat, key, code)
            if v is None or not v.strip():
                red.append("%s: %s (%s) missing in %s, read by the system from %s.xcstrings (%s)" % (key, code, name, "no table" if cat is None else "its entry", table, site))
            elif any(t not in v for t in re.findall(r"\$\{\w+\}", key)):
                red.append("%s: %s (%s) lost a ${…} of its key: %r (%s)" % (key, code, name, v, site))
    return red


def system_tables(cat):
    return {"Localizable": cat, "AppShortcuts": json.load(open(APPSHORT, encoding="utf-8"))["strings"] if os.path.isfile(APPSHORT) else None}


def system_moved(ck, entries):
    """The `%@` forms of ck whose every site is a system-read site: judged in their table instead, never counted as not-words."""
    at = {e[3] for e in entries}
    return {k for k, sites in ck.items() if sites and all(x.split("  ")[0] in at for x in sites)}


def cmd_coverage(cat_path=None):
    cat = json.load(open(cat_path or CAT, encoding="utf-8"))["strings"]
    ck = universe()
    sr = system_read(); moved = system_moved(ck, sr)
    ck = {k: v for k, v in ck.items() if k not in moved}
    red, per = coverage(cat, ck)
    sred = system_red(sr, system_tables(cat))
    print("system-read: %d strings judged in the table the system reads (%d App Shortcut phrases, %d summaries); %d asked forms moved there; %d red" %
          (len(sr), sum(1 for e in sr if e[0] == "AppShortcuts"), sum(1 for e in sr if e[0] == "Localizable"), len(moved), len(sred)))
    for r in sred[:25]: print("RED  " + r)
    red = red + sred
    print("coverage: %d keys asked of Words.text in Sources, %d in the catalogue, %d languages = %d cells to hold" % (len(ck), sum(1 for k in ck if k in cat), len(LANGS), len(ck) * len(LANGS)))
    for code, name in LANGS: print("  %-8s %-18s %3d missing or empty" % (code, name, per[code]))
    for r in red[:25]: print("RED  " + r)
    if len(red) > 25: print("  ... and %d more" % (len(red) - 25))
    print("coverage: %s" % ("GREEN" if not red else "RED, %d cells (%d keys)" % (len(red), len({r.split(":")[0] for r in red}))))
    return 1 if red else 0


def cmd_merge_code():
    doc = load_catalogue(); cat = doc["strings"]; ck = universe(); tr = translations(); added = 0; unmet = []
    for k in sorted(ck):
        if k in cat: continue
        loc = {"en": {"stringUnit": {"state": "translated", "value": k}}}
        for code, _ in LANGS[1:]:
            if k in tr[code]: loc[code] = {"stringUnit": {"state": "translated", "value": tr[code][k]}}
            else: unmet.append((k, code))
        cat[k] = {"comment": "%s. %s." % (ck[k][0].split("  ")[0], MT_NOTE), "extractionState": "extracted_with_value", "localizations": loc}
        added += 1
    open(CAT, "w", encoding="utf-8").write(json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print("merged: %d keys added (%d now); %d cells had no translation file entry" % (added, len(cat), len(unmet)))
    for k, c in unmet[:10]: print("  no %s for %r" % (c, k))
    return 1 if unmet else 0


# ---- the leaks probe: French under the rig, no English catalogue value on the main screen, the quick reply, the add-account sheet ----------
# mac-main.sidebar.mailboxes is not read: its `name` is the mailbox's logical English id (slug, count key); the screen draws it through Words.text (shot: Boîtes aux lettres, Brouillons, Corbeille).
# The word-bearing fields of each region (a sender, a subject, an address or a signature is mail data, not interface words).
LEAK_REGIONS = [("main", "mac-main.tabs", ("title",)), ("main", "mac-main.status", ("text",)), ("main", "mac-main.sidebar.labels", ("name", "title", "label")),
                ("main", "mac-main.sidebar.smart-folders", ("name",)), ("main", "mac-main.list", ("chips",)),
                ("quick reply", "mac-main.quickreply.field", ("placeholder",)), ("quick reply", "mac-main.undo.bar", ("text",)),
                ("add account", "mac-add-account.controls", ("title", "tooltip")), ("add account", "mac-add-account.step", ("text",)),
                ("add account", "mac-add-account.detection.step", ("text",))]


def english_patterns(cat, code):
    """(regex, key) for each catalogue key whose `code` value differs from its English text: a screen showing the English text in that language is a leak."""
    out = []
    for k, e in cat.items():
        v = cell(cat, k, code)
        if v is None or v == k or not re.search(r"[A-Za-z]{2}", re.sub(r"%(?:\d+\$)?(?:@|lld)", "", k)) or len(k.strip()) < 3: continue
        rx = "".join(".+" if m else re.escape(t) for t, m in re.findall(r"(%(?:\d+\$)?(?:@|lld)|[^%]+|%)", k) and [(t, t.startswith("%") and len(t) > 1) for t in re.findall(r"(%(?:\d+\$)?(?:@|lld)|[^%]+|%)", k)])
        out.append((re.compile("^" + rx + "$"), k))
    return out


def strings_of(v):
    if isinstance(v, str): yield v
    elif isinstance(v, list):
        for x in v: yield from strings_of(x)


def leaks_in(rows_by_region, pats):
    found = []
    for (surface, ax), rows in rows_by_region.items():
        for r in rows:
            for f in dict(LEAK_REGIONS_BY_AX).get(ax, ()):
                for t in strings_of(r.get(f)):
                    for rx, k in pats:
                        if rx.match(t.strip()): found.append((surface, ax, f, t, k)); break
    return found


LEAK_REGIONS_BY_AX = [(ax, fields) for _, ax, fields in LEAK_REGIONS]


def cmd_leaks_inner(code):
    """Inside the rig, language `code`: read the word-bearing rows of three screens, print one JSON line {surface/ax: rows}."""
    sys.path.insert(0, os.path.join(ROOT, "journeys"))
    from lib.ctl import Ctl, Unreadable
    c = Ctl().connect(); got = {}; why = []; shots = {}
    def shoot(surface):
        try:
            src = c.shot("i18n-leaks-%s-%s" % (code, surface.replace(" ", "-"))).get("path", "")
            dest = os.path.join(CAP, "r2"); os.makedirs(dest, exist_ok=True)
            if src and os.path.exists(src): shutil.copy(src, os.path.join(dest, "leaks-%s-%s.png" % (code, surface.replace(" ", "-")))); shots[surface] = "leaks-%s-%s.png" % (code, surface.replace(" ", "-"))
        except Unreadable as e: why.append("shot %s: %s" % (surface, str(e)[:80]))
    def read(surface):
        shoot(surface)
        for s, ax, _ in LEAK_REGIONS:
            if s != surface: continue
            try: got["%s|%s" % (s, ax)] = c.rows(ax)
            except Unreadable as e: why.append("%s: %s" % (ax, str(e)[:80]))
    try:
        read("main")
        c.key("Enter"); c.key("R"); read("quick reply"); c.key("Escape")
        c.click("mac-add-account.open"); read("add account")
    except Unreadable as e:
        why.append("drive: " + str(e)[:120])
    print("LEAKS " + json.dumps({"code": code, "rows": got, "unread": why, "shots": shots}, ensure_ascii=False))
    return 0


def leak_list(bundle, code="fr", cat_path=None, pick=None, system=None):
    """(found, unread, counts) for one launch of `bundle` in `code`; found = [(surface, ax, field, text, key)], or None when nothing was read."""
    cat = json.load(open(cat_path or CAT, encoding="utf-8"))["strings"]
    subprocess.run(["defaults", "write", RIG_ID, "AppleLanguages", "-array", lang_code(system or code)], check=True)
    cmd = ["sh", os.path.join(ROOT, "scripts", "launch-one.sh"), bundle, "--", "--fixture-core",
           "sh", "-c", 'WHOOSH_SOCKET_DIR="$D" python3 %s --leaks-inner %s' % (os.path.abspath(__file__), code)]
    # A stored choice left in the rig domain by an earlier check (par-settingsgeneralmac saves languages through the picker and does not delete the key)
    # beats the system list, so a run that means "system French" would read English. Start every launch from no stored choice.
    subprocess.run(["defaults", "delete", RIG_ID, "whoosh.language"], capture_output=True)
    if pick: subprocess.run(["defaults", "write", RIG_ID, "whoosh.language", pick], check=True)
    try: r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    finally:
        subprocess.run(["defaults", "delete", RIG_ID, "AppleLanguages"], capture_output=True)
        if pick: subprocess.run(["defaults", "delete", RIG_ID, "whoosh.language"], capture_output=True)
    line = next((l for l in r.stdout.splitlines() if l.startswith("LEAKS ")), None)
    if not line: print("NOT JUDGED  launch gave no rows (rc %d): %s" % (r.returncode, (r.stdout + r.stderr).strip()[-300:])); return None
    data = json.loads(line[6:])
    rows = {tuple(k.split("|")): v for k, v in data["rows"].items()}
    counts = {}
    for k, v in data["rows"].items(): counts[k.split("|")[0]] = counts.get(k.split("|")[0], 0) + len(v)
    return leaks_in(rows, english_patterns(cat, code)), data["unread"], counts


def cmd_leaks(bundle, code="fr"):
    res = leak_list(bundle, code)
    if res is None: return 2
    found, unread, counts = res
    print("leaks (%s): %s rows read; %d English catalogue values on screen" % (code, ", ".join("%s %d" % kv for kv in sorted(counts.items())), len(found)))
    for s, ax, f, t, k in found[:30]: print("RED  %s %s.%s shows English %r (catalogue key %r)" % (s, ax, f, t[:60], k[:50]))
    for w in unread: print("NOT READ  " + w)
    print("leaks: %s" % ("GREEN" if not found and not unread else "RED, %d leaks, %d regions not read" % (len(found), len(unread))))
    return 1 if found or unread else 0


def cmd_picked(bundle):
    """The stored choice drives the app. System list English: with `whoosh.language` = fr the tab strip, the quick reply and the add-account
    sheet hold no English catalogue value; without the key the same screens do (so the key is what changed them). The key is deleted after."""
    with_key, without = leak_list(bundle, "fr", system="en", pick="fr"), leak_list(bundle, "fr", system="en")
    if with_key is None or without is None: return 2
    bad = [x for x in with_key[0] if x[1] != "mac-main.sidebar.labels"]
    print("picked: system en. Without the key %d English values on screen; with whoosh.language=fr %d (%d outside the sidebar labels, a sidebar finding)" % (len(without[0]), len(with_key[0]), len(bad)))
    for s, ax, f, t_, k in bad[:10]: print("RED  %s %s.%s still English: %r" % (s, ax, f, t_[:50]))
    ok = not bad and len(without[0]) > len(with_key[0])
    print("picked: %s" % ("GREEN" if ok else "RED"))
    return 0 if ok else 1


def cmd_leaks_mutant(bundle):
    """A copy of the bundle whose French table holds the English words for 'Needs Reply': the tab strip must then show a leak the real bundle does not."""
    d = tempfile.mkdtemp(prefix="i18n-leak-")
    mb = os.path.join(d, "Whoosh.app"); shutil.copytree(bundle, mb, symlinks=True)
    f = os.path.join(mb, "Contents", "Resources", "Whoosh_WhooshUI.bundle", "Contents", "Resources", "fr.lproj", "Localizable.strings")
    t = json.loads(subprocess.run(["plutil", "-convert", "json", "-o", "-", f], capture_output=True, text=True).stdout)
    t["Needs Reply"] = "Needs Reply"
    j = os.path.join(d, "fr.json"); json.dump(t, open(j, "w")); subprocess.run(["plutil", "-convert", "xml1", "-o", f, j])
    subprocess.run(["codesign", "--force", "--deep", "-s", "-", mb], capture_output=True)
    base, mut = leak_list(bundle), leak_list(mb)
    shutil.rmtree(d)
    if base is None or mut is None: print("NOT JUDGED"); return False
    new = [x for x in mut[0] if x not in base[0] and x[1] == "mac-main.tabs"]
    print("MUTANT leaks: French table of a copy holds 'Needs Reply' in English: %d leaks beside the real bundle's %d, on the tab strip: %s" % (len(mut[0]), len(base[0]), [x[3] for x in new]))
    return bool(new)


# ---- the fit: natural width of a short label against the width of the row it sits in -----------------------------
SWIFT_MEASURE = """import AppKit
import Foundation
let data = FileManager.default.contents(atPath: CommandLine.arguments[1])!
let items = try! JSONSerialization.jsonObject(with: data) as! [[String: Any]]
var out: [[String: Any]] = []
for it in items {
    let size = CGFloat((it["size"] as! NSNumber).doubleValue)
    let font = NSFont.systemFont(ofSize: size, weight: .semibold)
    let w = (it["text"] as! NSString).size(withAttributes: [.font: font]).width
    out.append(["id": it["id"]!, "w": Double(w)])
}
FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: out))
"""
# Where a short label sits: the feature, the ramp step its text uses, the container constant, and what the row spends elsewhere.
CONTAINERS = {"Sidebar": ("SIDEBAR_W_PX", "body", ("inset", 2)),
              "InboxList": ("LIST_W_PX", "subhead", ("leading", 1), ("inset", 2))}


def constant(name):
    m = re.search(r"\|\s*%s\s*\|\s*(\d+)" % name, open(os.path.join(ROOT, "docs", "CONSTANTS.md"), encoding="utf-8").read())
    if not m: raise SystemExit("docs/CONSTANTS.md has no %s" % name)
    return int(m.group(1))


def ramp(step):
    m = re.search(r"static let %s = TextStyleToken\(size: (\d+)" % step, open(os.path.join(ROOT, "Sources/Design/WhooshTypography.swift"), encoding="utf-8").read())
    return int(m.group(1))


def metric(name):
    m = re.search(r"%s: CGFloat = (\d+)" % name, open(os.path.join(ROOT, "Sources/Design/WhooshSpacing.swift"), encoding="utf-8").read())
    return int(m.group(1))


def is_short_label(k):
    """One line by nature: no sentence punctuation, few words. Longer text wraps and is not cut off."""
    return not re.search(r"[.!?:]|\bto\b.*\bto\b", k) and len(k.split()) <= 4


def measure_all(items):
    d = tempfile.mkdtemp(prefix="i18n-fit-")
    src, exe, inp = [os.path.join(d, n) for n in ("m.swift", "m", "in.json")]
    open(src, "w").write(SWIFT_MEASURE); json.dump(items, open(inp, "w"))
    r = subprocess.run(["swiftc", "-O", src, "-o", exe], capture_output=True, text=True)
    if r.returncode: print("could not compile the measuring tool:\n" + r.stderr[-800:]); return None
    r = subprocess.run([exe, inp], capture_output=True, text=True)
    if r.returncode: print("measuring tool failed:\n" + r.stderr[-800:]); return None
    return {x["id"]: x["w"] for x in json.loads(r.stdout)}


def fit_cells(cat, only_lang=None):
    ks = keys(); cells = []; unmeasured = 0
    for k, rows in sorted(ks.items()):
        if not is_short_label(k) or k not in cat: continue
        for f in sorted({r["feature"] for r in rows}):
            if f not in CONTAINERS:
                unmeasured += 1; continue
            spec = CONTAINERS[f]
            width = constant(spec[0]) - sum(n * metric({"inset": "listRowInset", "leading": "listRowLeading"}[w]) for w, n in spec[2:])
            for code, _ in LANGS:
                if only_lang and code != only_lang: continue
                v = cat[k]["localizations"].get(code, {}).get("stringUnit", {}).get("value", k)
                cells.append({"id": "%s|%s|%s" % (f, k, code), "feature": f, "key": k, "lang": code, "text": v, "size": ramp(spec[1]), "container": width})
    return cells, unmeasured


def cmd_fit(mutant=False):
    cat = load_catalogue()["strings"]
    if mutant:
        probe = next(k for k, rows in sorted(keys().items()) if is_short_label(k) and any(r["feature"] == "Sidebar" for r in rows))
        cat = json.loads(json.dumps(cat))
        cat[probe]["localizations"]["de"]["stringUnit"]["value"] = "Eingehende Nachrichten aller verbundenen Konten nach Absender gruppiert anzeigen und sortieren"
        print("MUTANT: de given an overlong string for the Sidebar label \"%s\"" % probe)
    cells, unmeasured = fit_cells(cat)
    w = measure_all([{"id": c["id"], "text": c["text"], "size": c["size"]} for c in cells])
    if w is None: return 1
    red = [(c, w[c["id"]]) for c in cells if w[c["id"]] > c["container"]]
    langs = len({c["lang"] for c in cells})
    print("fit: %d labels x %d languages = %d cells measured against the width of their row; %d labels sit in a container the control socket cannot measure yet (no frame for any ax-id)" %
          (len({(c["feature"], c["key"]) for c in cells}), langs, len(cells), unmeasured))
    widest = {}
    for c in cells: widest[c["lang"]] = max(widest.get(c["lang"], 0), w[c["id"]])
    print("  widest label per language, pt: " + ", ".join("%s %.0f" % (k, v) for k, v in widest.items()))
    for c, x in red[:20]:
        print("RED  %s \"%s\" in %s: %.0f pt wide, the row is %d pt (%s)" % (c["feature"], c["key"], c["lang"], x, c["container"], c["text"][:60]))
    print("fit: %s" % ("GREEN" if not red else "RED, %d cells" % len(red)))
    return 1 if red else 0


def cmd_mutant():
    rc = cmd_fit(mutant=True)
    print("mutant: %s" % ("seen RED, the check catches an overlong string" if rc else "NOT SEEN RED: the fit check cannot fail"))
    return 0 if rc else 1


# ---- the Swift reading path: the same catalogue file read by Sources/Localization, one language at a time ----------------
SWIFT_READ = """import Foundation
let cat = WordsCatalogue(data: FileManager.default.contents(atPath: CommandLine.arguments[1])!)!
var out: [[String: Any]] = []
for lang in cat.languages {
    let chosen = cat.language(preferring: [lang])
    for k in cat.keys { out.append(["lang": lang, "chosen": chosen, "key": k, "text": cat.value(k, language: chosen) ?? "", "filled": WordsFormat.fill(cat.value(k, language: chosen) ?? "", ["ARG1", "7", "ARG3"])]) }
}
let cases: [(String, [String])] = [("%@ of %lld accounts synced", ["Work", "4"]), ("%2$@ / %1$lld", ["3", "x"]), ("100%% of %@", ["a"]), ("%@ and %@", ["only"]), ("50% off %@", ["z"])]
for (f, a) in cases { out.append(["lang": "fmt", "key": f, "filled": WordsFormat.fill(f, a)]) }
FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: out))
"""


def cmd_swift():
    d = tempfile.mkdtemp(prefix="i18n-swift-")
    main = os.path.join(d, "main.swift"); exe = os.path.join(d, "r")
    open(main, "w").write(SWIFT_READ)
    loc = LOC
    r = subprocess.run(["swiftc", "-O", main, os.path.join(loc, "WordsCatalogue.swift"), os.path.join(loc, "WordsFormat.swift"), "-o", exe], capture_output=True, text=True)
    if r.returncode: print("RED  the Localization sources do not compile on their own:\n" + r.stderr[-800:]); return 1
    r = subprocess.run([exe, CAT], capture_output=True, text=True)
    if r.returncode: print("RED  the reader failed:\n" + r.stderr[-600:]); return 1
    rows = json.loads(r.stdout); cat = load_catalogue()["strings"]; bad = []
    want = {"%@ of %lld accounts synced": "Work of 4 accounts synced", "%2$@ / %1$lld": "x / 3", "100%% of %@": "100% of a", "%@ and %@": "only and ", "50% off %@": "50% off z"}
    n = 0; langs = set()
    for x in rows:
        if x["lang"] == "fmt":
            if x["filled"] != want[x["key"]]: bad.append("format %r gave %r, wanted %r" % (x["key"], x["filled"], want[x["key"]]))
            continue
        langs.add(x["lang"]); n += 1
        if x["chosen"] != x["lang"]: bad.append("preference %s chose %s" % (x["lang"], x["chosen"]))
        exp = cat[x["key"]]["localizations"][x["lang"]]["stringUnit"]["value"]
        if x["text"] != exp: bad.append("%s / %s read %r, the file says %r" % (x["lang"], x["key"][:40], x["text"], exp))
        if "%" in re.sub(r"%%", "", x["filled"]) and PH.search(x["filled"]): bad.append("%s / %s kept a placeholder: %r" % (x["lang"], x["key"][:40], x["filled"]))
    print("swift reader: %d languages, %d strings read through WordsCatalogue and filled through WordsFormat, 5 format cases" % (len(langs), n))
    for b in bad[:20]: print("RED  " + b)
    print("swift reader: %s" % ("GREEN" if not bad else "RED, %d" % len(bad)))
    return 1 if bad else 0


RESOLVER_MAIN = """import Foundation
extension Bundle { static var module: Bundle { Bundle(path: CommandLine.arguments[1])! } }
let out: [String: String] = ["current": Words.current, "selected": Words.selected, "from": Words.text("From"),
    "reply": Words.text("Reply to %@…", "Ana"), "absent": Words.text("zz no such key zz"), "dflt": Words.text("zz no such key zz", default: "kept")]
FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: out))
"""


def cmd_resolver():
    """Words answers in the stored choice when there is one (above the system list), else the system's; one language for every string."""
    d = tempfile.mkdtemp(prefix="i18n-resolver-"); res = os.path.join(d, "res"); os.makedirs(res)
    shutil.copy(CAT, os.path.join(res, "Localizable.xcstrings"))
    main = os.path.join(d, "main.swift"); exe = os.path.join(d, "w"); open(main, "w").write(RESOLVER_MAIN)
    r = subprocess.run(["swiftc", main] + [os.path.join(LOC, f) for f in ("Words.swift", "WordsCatalogue.swift", "WordsFormat.swift")] + ["-o", exe], capture_output=True, text=True)
    if r.returncode: print("RED  Words does not compile on its own:\n" + r.stderr[-900:]); return 1
    cat = load_catalogue()["strings"]; bad = []; n = 0
    def run(system, pick=None):
        args = [exe, res, "-AppleLanguages", "(%s)" % system] + (["-whoosh.language", pick] if pick else [])
        o = subprocess.run(args, capture_output=True, text=True)
        return json.loads(o.stdout) if o.returncode == 0 and o.stdout else {"err": o.stderr[-200:]}
    def want(label, got, key_lang, system, pick=None):
        nonlocal n; n += 1
        exp = {"current": key_lang, "from": cell(cat, "From", key_lang), "reply": cell(cat, "Reply to %@…", key_lang).replace("%@", "Ana"), "absent": "zz no such key zz", "dflt": "kept"}
        for k, v in exp.items():
            if got.get(k) != v: bad.append("system %s, pick %s: %s was %r, wanted %r" % (system, pick, k, got.get(k), v))
    for system in ("fr", "en", "ja"):                      # system alone: the system's language
        want("system", run(system), {"fr": "fr", "en": "en", "ja": "ja"}[system], system)
    for code, _ in LANGS:                                  # a stored choice beats the system list, whichever it is
        want("pick", run("fr" if code != "fr" else "de", code), code, "fr" if code != "fr" else "de", code)
    want("bogus", run("fr", "xx"), "fr", "fr", "xx")      # an unknown stored value follows the system
    want("system word", run("de", "system"), "de", "de", "system")
    print("resolver: %d launches of Words with a stub resource bundle (system list x stored choice), 5 answers each" % n)
    for b in bad[:20]: print("RED  " + b)
    print("resolver: %s" % ("GREEN" if not bad else "RED, %d" % len(bad)))
    return 1 if bad else 0


def broken_copy(name, text, old, new):
    """The text of a broken copy: `old` must occur once in `text`, else the mutant would be a no-op and the check could never be seen red (a source that moved on):
    the run stops with the file's name instead of printing a mutant that was never applied."""
    n = text.count(old)
    if n != 1:
        raise SystemExit("MUTANT TARGET: %r occurs %d times in %s (it must occur once); the mutant would not change the file" % (old, n, os.path.basename(name)))
    return text.replace(old, new)


def cmd_mutants(bundle=None):
    """Each check, run on a broken COPY, must go red; the files in the tree are never touched."""
    global CAT, LOC
    real_cat, real_loc = CAT, LOC
    d = tempfile.mkdtemp(prefix="i18n-mut-")
    doc = json.load(open(real_cat, encoding="utf-8"))
    out = {}
    # 1. a language loses one cell, another gets a changed placeholder
    m = json.loads(json.dumps(doc))
    del m["strings"]["Archive"]["localizations"]["pl"]
    m["strings"]["%lld selected"]["localizations"]["de"]["stringUnit"]["value"] = "ausgewaehlt"
    cm = os.path.join(d, "cat.xcstrings"); json.dump(m, open(cm, "w", encoding="utf-8"), ensure_ascii=False)
    CAT = cm
    print("MUTANT catalogue: pl loses 'Archive', de drops the number of '%lld selected'")
    out["catalogue"] = cmd_catalogue() != 0
    # 1b. a whole key is removed from the catalogue (a string the code asks for is no longer there)
    m = json.loads(json.dumps(doc)); del m["strings"]["Apply"]
    cm = os.path.join(d, "cat-nokey.xcstrings"); json.dump(m, open(cm, "w", encoding="utf-8"), ensure_ascii=False)
    CAT = cm
    print("MUTANT catalogue key: the key 'Apply' is removed from the catalogue")
    out["catalogue key"] = cmd_catalogue() != 0
    CAT = real_cat
    # 2. the formatter ignores the position of a placeholder
    shutil.copytree(real_loc, os.path.join(d, "loc")); LOC = os.path.join(d, "loc"); CAT = real_cat
    f = os.path.join(LOC, "WordsFormat.swift"); t = open(f).read()
    open(f, "w").write(broken_copy(f, t, 'position = Int(digits); j += 1', 'position = nil; j += 1'))
    print("MUTANT swift reader: WordsFormat ignores the position in %2$@")
    out["swift reader"] = cmd_swift() != 0
    CAT, LOC = real_cat, real_loc
    # 3. coverage: one French value removed, one Japanese value emptied, one key gone from every language
    m = json.loads(json.dumps(doc))
    del m["strings"]["Archive"]["localizations"]["fr"]
    m["strings"]["Reply all"]["localizations"]["ja"]["stringUnit"]["value"] = ""
    del m["strings"]["Trash"]
    cm = os.path.join(d, "cat-cover.xcstrings"); json.dump(m, open(cm, "w", encoding="utf-8"), ensure_ascii=False)
    print("MUTANT coverage: fr loses 'Archive', ja empties 'Reply all', 'Trash' is gone")
    out["coverage"] = cmd_coverage(cm) != 0
    # 4. the resolver ignores the stored choice (the bug of the owner's screenshot: the system list wins)
    shutil.copytree(real_loc, os.path.join(d, "loc2")); LOC = os.path.join(d, "loc2")
    f = os.path.join(LOC, "Words.swift"); t = open(f).read()
    open(f, "w").write(broken_copy(f, t, "let pick = UserDefaults.standard.string(forKey: languageKey) ?? system\n        return codes", "let pick = system\n        return codes"))
    print("MUTANT resolver: Words.text ignores the stored choice and follows the system list")
    out["resolver"] = cmd_resolver() != 0
    LOC = real_loc
    if bundle:
        res = os.path.join(bundle, "Contents", "Resources", "Whoosh_WhooshUI.bundle", "Contents", "Resources")
        mb = os.path.join(d, "app"); shutil.copytree(res, os.path.join(mb, "Contents", "Resources", "Whoosh_WhooshUI.bundle", "Contents", "Resources"))
        f = os.path.join(mb, "Contents", "Resources", "Whoosh_WhooshUI.bundle", "Contents", "Resources", "fr.lproj", "Localizable.strings")
        t = json.loads(subprocess.run(["plutil", "-convert", "json", "-o", "-", f], capture_output=True, text=True).stdout)
        t["Archive"] = "Archive"
        j = os.path.join(d, "fr.json"); json.dump(t, open(j, "w")); subprocess.run(["plutil", "-convert", "xml1", "-o", f, j])
        print("MUTANT compiled: the French table of a copy of the app bundle holds the English word for 'Archive'")
        out["compiled"] = cmd_compiled(mb) != 0
    if bundle: out["leaks"] = cmd_leaks_mutant(bundle)
    out["fit"] = cmd_fit(mutant=True) != 0
    shutil.rmtree(d)
    for k, v in out.items(): print("mutant %-13s %s" % (k, "seen RED" if v else "NOT SEEN RED"))
    return 0 if all(out.values()) else 1


def cmd_compiled(bundle):
    """The catalogue as Xcode compiled it into the app: every language table, every key, the same words and placeholders."""
    res = os.path.join(bundle, "Contents", "Resources", "Whoosh_WhooshUI.bundle", "Contents", "Resources")
    cat = load_catalogue()["strings"]; bad = []; n = 0
    for code, name in LANGS:
        f = os.path.join(res, code + ".lproj", "Localizable.strings")
        if not os.path.exists(f): bad.append("%s: no %s.lproj in the app bundle" % (name, code)); continue
        r = subprocess.run(["plutil", "-convert", "json", "-o", "-", f], capture_output=True, text=True)
        if r.returncode: bad.append("%s: table unreadable: %s" % (name, r.stderr.strip()[:80])); continue
        tbl = json.loads(r.stdout)
        for k, e in cat.items():
            want = e["localizations"][code]["stringUnit"]["value"]; got = tbl.get(k); n += 1
            if got != want: bad.append("%s / %s: compiled %r, catalogue %r" % (name, k[:40], (got or "")[:40], want[:40]))
    print("compiled: %d cells read from the app bundle's %d language tables" % (n, len(LANGS)))
    for b in bad[:20]: print("RED  " + b)
    print("compiled: %s" % ("GREEN" if not bad else "RED, %d" % len(bad)))
    return 1 if bad else 0


# ---- the gap: hard-coded user strings each lane still has to move into the catalogue -------------------------------
def cmd_gap():
    cat = load_catalogue()["strings"] if os.path.exists(CAT) else {}
    per = {}; where = {}
    for r in literals():
        if r["line"] == 0: continue
        if "Words.text(" in r.get("src", "") or r.get("wt"): continue   # already in the catalogue: the literal is the key, not a hard-coded string (lead fix)
        per.setdefault(r["feature"], set()).add((r["file"], r["line"]))
        where.setdefault(r["feature"], []).append("%s:%d  %s" % (r["file"], r["line"], r["src"][:110]))
    total = 0
    print("migration gap: hard-coded user strings still in Sources/Features, per feature (each lane moves its own into Words.text)")
    for f, s in sorted(per.items(), key=lambda kv: -len(kv[1])):
        print("  %-22s %3d" % (f, len(s))); total += len(s)
    print("  %-22s %3d  (in %d features; %d distinct strings, all in the catalogue)" % ("TOTAL", total, len(per), len(keys())))
    if "--list" in sys.argv:
        out = ["# Remaining hard-coded user strings, per feature (file:line  source line)\n"]
        for f, s in sorted(per.items(), key=lambda kv: kv[0]):
            out.append("\n## %s (%d)\n" % (f, len(s)) + "\n".join("- " + w for w in sorted(set(where[f]))))
        open(os.path.join(CAP, "gap.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
        print("wrote _captures/i18n/gap.md")
    return 0


# ---- the driven run: one launch per language -----------------------------------------------------------------------
def cmd_inner(code):
    sys.path.insert(0, os.path.join(ROOT, "journeys"))
    from lib.ctl import Ctl, Unreadable
    c = Ctl().connect(); bad = []
    try:
        st = c.uistate()
        rows = c.rows("mac-main.list")
        import time
        win = None
        for _ in range(50):                       # the shell sizes its window after the first paint
            fr = c.winframes()
            win = max(fr, key=lambda f: f["w"] * f["h"]) if fr else None
            if win and (round(win["w"]), round(win["h"])) == (1280, 820): break
            time.sleep(0.1)
        shot = c.shot("i18n-" + code)
    except Unreadable as e:
        print("NOT JUDGED  %s: %s" % (code, e)); return 2
    if st.get("surface") != "mac-main": bad.append("surface is %r, not mac-main" % st.get("surface"))
    if not rows: bad.append("the fixture inbox shows no rows")
    if not win or (round(win["w"]), round(win["h"])) != (1280, 820): bad.append("window is %s, not 1280x820" % (win and "%dx%d" % (round(win["w"]), round(win["h"]))))
    dest = os.path.join(CAP, "shots"); os.makedirs(dest, exist_ok=True)
    src = shot.get("path", "")
    if src and os.path.exists(src):
        import shutil; shutil.copy(src, os.path.join(dest, "%s.png" % code))
    else: bad.append("no screenshot at %r" % src)
    print("%s: surface=%s rows=%d window=%s %s" % (code, st.get("surface"), len(rows), win and "%dx%d" % (round(win["w"]), round(win["h"])), "OK" if not bad else "RED " + "; ".join(bad)))
    return 1 if bad else 0


def cmd_all(bundle):
    rc = 0
    for code, name in LANGS:
        al = lang_code(code)
        # The language is the rig copy's own preference (its test identity, never the owner's app): launch-one.sh passes only
        # leading "--" words to the app, and a "-AppleLanguages" argument kept the app from publishing its socket.
        subprocess.run(["defaults", "write", RIG_ID, "AppleLanguages", "-array", al], check=True)
        cmd = ["sh", os.path.join(ROOT, "scripts", "launch-one.sh"), bundle, "--", "--fixture-core",
               "sh", "-c", 'WHOOSH_SOCKET_DIR="$D" python3 %s --inner %s' % (os.path.abspath(__file__), code)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        finally:
            subprocess.run(["defaults", "delete", RIG_ID, "AppleLanguages"], capture_output=True)
        line = next((l for l in r.stdout.splitlines() if l.startswith(code + ":") or "NOT JUDGED" in l), None)
        print(line or "%s: launch failed (rc %d): %s" % (code, r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:] ))
        rc = rc or (1 if r.returncode else 0)
    print("driven: %s" % ("GREEN, 14 launches" if not rc else "RED"))
    return rc


# ---- the driven fit run: two long languages, two window sizes, two themes, four surfaces ---------------------------------
FIT_LANGS = ["de", "fr"]
FIT_SIZES = [(1280, 820), (960, 600)]
FIT_SURFACES = ["mac-main", "mac-settings-general", "mac-search", "mac-welcome-accounts"]


def blank(path):
    """True when the PNG holds one colour only (a window nothing was drawn into)."""
    r = subprocess.run(["python3", "-c", "import sys,zlib\nd=open(sys.argv[1],'rb').read()\nprint(len(set(d[i:i+64] for i in range(200,len(d)-64,997))))", path], capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip().isdigit() and int(r.stdout.strip()) < 4


def cmd_fit_inner(code):
    sys.path.insert(0, os.path.join(ROOT, "journeys"))
    from lib.ctl import Ctl, Unreadable
    import time
    c = Ctl().connect(); dest = os.path.join(CAP, "fit"); os.makedirs(dest, exist_ok=True); bad = []; n = 0
    def keep(src, name):
        if src and os.path.exists(src):
            shutil.copy(src, os.path.join(dest, name + ".png"))
            if blank(src): bad.append("%s is a blank image" % name)
        else: bad.append("no shot for %s" % name)
    try:
        for theme in ("light", "dark"):
            c.send("theme", theme)
            for (w, h) in FIT_SIZES:
                c.send("resize", w, h); time.sleep(0.4)
                for s in FIT_SURFACES:
                    r = c.send("capture", "shot", s); n += 1
                    fr = c.winframes(); big = max(fr, key=lambda f: f["w"] * f["h"]) if fr else {"w": 0, "h": 0}
                    keep(r.get("path", ""), "%s-%s-%dx%d-%s" % (code, s, w, h, theme))
                    print("  %s %s %dx%d %s: window %dx%d" % (code, s, w, h, theme, round(big["w"]), round(big["h"])))
    except Unreadable as e:
        print("NOT JUDGED  %s: %s" % (code, e)); return 2
    print("%s: %d shots %s" % (code, n, "OK" if not bad else "RED " + "; ".join(bad[:6])))
    return 1 if bad else 0


def cmd_fit_run(bundle):
    rc = 0
    for code in FIT_LANGS:
        subprocess.run(["defaults", "write", RIG_ID, "AppleLanguages", "-array", lang_code(code)], check=True)
        cmd = ["sh", os.path.join(ROOT, "scripts", "launch-one.sh"), bundle, "--", "--fixture-core",
               "sh", "-c", 'WHOOSH_SOCKET_DIR="$D" python3 %s --fit-inner %s' % (os.path.abspath(__file__), code)]
        try: r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        finally: subprocess.run(["defaults", "delete", RIG_ID, "AppleLanguages"], capture_output=True)
        print(r.stdout.strip() or ("%s: launch failed rc %d: %s" % (code, r.returncode, r.stderr.strip()[-300:])))
        rc = rc or r.returncode
    print("fit run: %s" % ("shots taken" if not rc else "RED or not judged"))
    return rc


def selftest_skip():
    """One case per skip rule (a key that rule must drop), a positive control per rule (a key it must keep), and a mutant per rule (the rule removed: its case goes red)."""
    F, L = "Sources/Features/SettingsCalendarsMac/FixtureCalendarAccess.swift:68  ev(\"ev-2\", ...)", 'Sources/Features/SettingsCalendarsMac/CalendarsModel.swift:72  CalendarLog.line("calendar access: \\(x)")'
    REAL = "Sources/Features/SettingsAIMac/AIWords.swift:28  static var addKeyAbove: String { Words.text(\"Add a key above\") }"
    # the app's log door (the lead's order of 29 Nov 12:20): a string handed to PhoneActLog's log functions, and PhoneActLog's own emit
    LD = 'Sources/Features/NoticesPhone/NoticeBadge.swift:42  PhoneActLog.searchRest("ui: badge n=\\(n) basis=\\(basis.rawValue)")'
    LD2 = 'Sources/Features/PhoneFrame/PhoneActLog.swift:174  static func backLate(outcome: String, surface: String) { emit("touch: back=late outcome=\\(outcome) surface=\\(surface)") }'
    LW = "Sources/Features/PhoneFrame/PhoneActLog.swift:12  Text(Words.text(\"Done\"))"
    # W1: a `let` string handed to the log door a few lines on (the real PhoneActLog.swift:93), and one also drawn (a made-up file read by the rule's reader)
    LET = 'Sources/Features/PhoneFrame/PhoneActLog.swift:93  let line = "ui: act=\\(a.name) from=\\(a.from) to=\\(to) ms=\\(ms)"'
    SHOWN = 'Sources/Features/Made/MadeView.swift:2  let line = "Sent at \\(t)"'
    ND = 'Sources/Features/LabelsPhone/LabelsPhoneChainClicks.swift:40  c["\\(r).sheet.done"] = { _ in cState.closeRuleSheet("Done door"); return true }'
    ND2 = 'Sources/Features/LabelsPhone/LabelsPhoneSheet.swift:9  Text(Words.text("Done door"))'
    made = {"Sources/Features/Made/MadeView.swift": ["struct V {", '    let line = "Sent at \\(t)"', "    var body: some View { Text(line) }", "    func f() { PhoneActLog.searchRest(line) }"]}
    PS = 'Sources/Features/MessageBody/MessageBodyFit.swift:53  return page + "b.style.transform=\'\';b.style.transformOrigin=\'\';delete b.dataset.ws;"'
    M = 'Sources/Features/WelcomeMac/RepliesStepModel.swift:94  case "SENT", "SENT ITEMS": return'
    M2 = 'Sources/Features/WelcomeMac/RepliesStepModel.swift:95  "gesendet", "gesendete objekte", "gesendete elemente", "verzonden"'
    cases = [("sample-file", "Appel fournisseur", [F]), ("log-or-matcher-line", "calendar access: %@", [L]), ("log-or-matcher-line", "SENT", [M]), ("log-or-matcher-line", "gesendete objekte", [M2]),
             ("key-template", "entra-guide.c%@.title", [REAL]), ("allow-list", "Fn", [REAL]),
             ("page-script", "var b=document.body,r=document.documentElement;", [PS]), ("page-script", "b.style.transform='';b.style.transformOrigin='';delete b.dataset.ws;r.style.overflowY='';", [PS]),
             ("page-script", "b.style.transformOrigin='0 0';b.style.transform='scale(%@)';b.dataset.ws='%@';r.style.overflowY='hidden';", [PS]),
             ("log-door", "ui: badge n=%lld basis=%@", [LD]), ("log-door", "touch: back=late outcome=%@ surface=%@", [LD2]),
             # SM3: a log fragment in a String property of the real tree, handed only to the log door (checks/checklib/handed.py)
             ("log-holder", " first_rows=%@ rest_ms=%@", ['Sources/Features/SearchPhone/SearchPhoneFirst.swift:22      static var word: String { letter == SearchPhoneJob.letterN ? " first_rows=\\(firstRows) rest_ms=\\(restMs)" : " first_rows=-1 rest_ms=-1" }']),
             ("log-door-let", "ui: act=%@ from=%@ to=%@ ms=%@", [LET]), ("named-not-word", "Done door", [ND])]
    keeps = [("a real key, one real site", "Add a key above", [REAL]), ("a sample key that ALSO has a real site", "Appel fournisseur", [F, REAL]),
             ("a sentence with %@ is not a template", "Hold %@ in a draft and speak.", [REAL]), ("a near-miss of the allow list", "Fnord", [REAL]),
             ("a sentence about the document is not a page script", "Open the document body and style it", [REAL]), ("a page script with a real Words.text site", "var b=document.body;", [PS, REAL]),
             ("an interface word in PhoneActLog.swift itself is still a key", "Done", [LW]),
             ("a log line's words also asked at a real site are still a key", "ui: badge n=%lld basis=%@", [LD, REAL]),
             ("a named not-word asked in another file is still a key", "Done door", [ND, ND2])]
    let_kept = "Sent at %@" in drop_non_words({"Sent at %@": [SHOWN]}, {**NOT_WORD_RULES, "log-door-let": lambda k, sites: log_door_let(k, sites, read=made.get)})[0]
    bad = 0
    def show(name, ok, extra=""):
        nonlocal bad; bad += not ok
        print("%-72s %s%s" % (name, "ok" if ok else "FAIL", "" if ok else "  " + extra))
    for rule, k, sites in cases:
        kept, dropped = drop_non_words({k: sites})
        show("rule %-20s drops %r" % (rule, k), k in sum(dropped.values(), []) and k not in kept, "dropped=%r" % dropped)
    for name, k, sites in keeps:
        kept, _ = drop_non_words({k: sites})
        show("kept: " + name, k in kept)
    for rule in NOT_WORD_RULES:
        rules = {r: f for r, f in NOT_WORD_RULES.items() if r != rule}
        red = [k for r, k, sites in cases if r == rule and k in drop_non_words({k: sites}, rules)[0]]
        show("mutant: rule %s removed -> its keys stay in the universe (red)" % rule, bool(red), "no case went red")
    # the `--catalogue` rules (settle-the-catalogue round): each case on a made-up catalogue, its allowance switched off in the mutant
    def ent(**v): return {"localizations": {c: {"stringUnit": {"value": v.get(c, "[%s] %s" % (c, v["en"]))}} for c, _ in LANGS}}   # a language not given holds a marked copy of the English
    def row(f, line, src): return {"file": f, "line": line, "src": src}
    sym = {"entra-guide.s26.say": ent(en="Click Yes (%@).", fr="Cliquez sur Yes (%@).")}
    show("catalogue: a symbolic key takes its placeholders from the English value", not catalogue_findings(sym, set())[0], "%r" % catalogue_findings(sym, set())[0])
    show("mutant: symbolic rule off -> the same cell is red", bool(catalogue_findings(sym, set(), symbolic=False)[0]), "stayed green")
    lost = {"entra-guide.s26.say": ent(en="Click Yes (%@).", fr="Cliquez sur Yes.")}
    show("kept: a symbolic key whose French drops the %@ is still red", bool(catalogue_findings(lost, set())[0]), "went green")
    ver = {"Version %@": ent(en="Version %@", fr="Version %@"), "%1$@, %2$@": ent(en="%1$@, %2$@", fr="%1$@, %2$@", ja="%1$@, %2$@")}
    show("catalogue: Version in French and a placeholder-only shape are not left in English", not catalogue_findings(ver, set())[1], "%r" % catalogue_findings(ver, set())[1])
    show("mutant: both allowances off -> both are red", len(catalogue_findings(ver, set(), same_ok={}, same_all=set())[1].get("fr", [])) == 2, "not both red")
    eng = {"Open the folder": ent(en="Open the folder", fr="Open the folder")}
    show("kept: a real English sentence in French is still red", bool(catalogue_findings(eng, set())[1]), "went green")
    # SM2 (the lead's ruling, 1 Dec: the catalogue's own mark "shouldTranslate": false is the one place that says a text is a name kept in every
    # language): a marked name is never left in English and never missing, its cells kept or dropped by Xcode's rewrite; unmarked it is red
    name = "Inkling 2 Mini"
    kept_cells = {name: dict(ent(**{c: name for c, _ in LANGS}), shouldTranslate=False)}
    no_cells = {name: {"shouldTranslate": False}}
    show("catalogue: a name the catalogue marks, its English text in every language, is not left in English", not catalogue_findings(kept_cells, set())[1], "%r" % catalogue_findings(kept_cells, set())[1])
    show("catalogue: a marked name whose cells Xcode dropped has no missing translation", not catalogue_findings(no_cells, set())[0], "%r" % catalogue_findings(no_cells, set())[0][:2])
    show("coverage: a marked name whose cells Xcode dropped is not counted missing", coverage(no_cells, {name: ["Sources/Features/SettingsAIPhone/SAIPhoneModelWords.swift:24  x"]})[0] == [],
         "%r" % coverage(no_cells, {name: ["x:1  y"]})[0][:2])
    plain = {name: ent(**{c: name for c, _ in LANGS})}
    # SM3: the mark's own rows read the mark alone (names=set(): the one list of names left out), as they did before the list existed
    show("kept: the same name WITHOUT the mark is still left in English", bool(catalogue_findings(plain, set(), names=set())[1]), "went green")
    show("mutant: the mark not read -> the marked name is left in English and missing (red)",
         bool(catalogue_findings(kept_cells, set(), marks=False, names=set())[1]) and bool(catalogue_findings(no_cells, set(), marks=False, names=set())[0]) and bool(coverage(no_cells, {name: ["x:1  y"]}, marks=False)[0]), "stayed green")
    other = {name: dict(ent(**dict({c: name for c, _ in LANGS}, fr="Inkling 2 Mini (fr)")), shouldTranslate=False)}
    show("kept: a marked name whose French cell is another text is red", bool(catalogue_findings(other, set())[0]), "went green")
    # SM3 (the lead's order, 1 Dec 07:4x): names in ONE list (checks/checklib/kept_names.py, each with its code line), read here as in the
    # continuity check: a listed name is not left in English; the same name off the list is
    show("catalogue: a name in the one list of names, its English text in every language, is not left in English", not catalogue_findings(plain, set())[1],
         "%r" % catalogue_findings(plain, set())[1])
    # SM3: a log fragment is no interface word, by the code's own hand-off (checks/checklib/handed.py, shared with the continuity check)
    import tempfile as _tf
    holder_tree = _tf.mkdtemp(prefix="i18nhanded")
    def put(rel, text):
        p = os.path.join(holder_tree, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w", encoding="utf-8").write(text)
    put("Sources/Features/A/Tail.swift", 'enum Times {\n    static func word(n: Int) -> String {\n        return " answers=\\(n) rows=\\(n)"\n    }\n}\n'
        'func run() { PhoneActLog.searchRest("ui: search" + Times.word(n: 1)) }\n')
    put("Sources/Features/A/Shown.swift", 'enum Hook {\n    static var word: String { hidden ? "Show the list" : "Hide the list" }\n}\nlet k = PhoneKey(id: "x", word: Hook.word) { a() }\n')
    rule = NOT_WORD_RULES.get("log-holder")
    tail = [" answers=%@ rows=%@", ["Sources/Features/A/Tail.swift:3          return \" answers=\\(n) rows=\\(n)\""]]
    shown = ["Show the list", ["Sources/Features/A/Shown.swift:2      static var word: String { hidden ? \"Show the list\" : \"Hide the list\" }"]]
    show("rule log-holder drops a log fragment handed to the log door only (the shared reading)", rule is not None and rule(tail[0], tail[1], root=holder_tree), "kept or no rule")
    show("kept: a word handed to a key's word: stays a key", rule is not None and not rule(shown[0], shown[1], root=holder_tree), "dropped or no rule")
    show("mutant: a name off the one list -> left in English (red)", bool(catalogue_findings(plain, set(), names=set())[1]), "stayed green")
    put("Sources/Features/A/Tail.swift", open(os.path.join(holder_tree, "Sources/Features/A/Tail.swift")).read().replace("PhoneActLog.searchRest(", "Text("))
    handed._CODES.pop(holder_tree, None)
    show("mutant: the same fragment drawn by Text -> it stays a key (red for the catalogue)", rule is not None and not rule(tail[0], tail[1], root=holder_tree), "dropped")
    shutil.rmtree(holder_tree, ignore_errors=True)
    fx = {"Appel fournisseur": [row("Sources/Features/SettingsCalendarsMac/FixtureCalendarAccess.swift", 68, 'ev("ev-2", "cal-work", "Appel fournisseur")')]}
    show("catalogue: a fixture's sample title is not a key the catalogue must hold", "Appel fournisseur" not in live_words(fx), "kept")
    show("mutant: the not-a-word rules off -> it is a missing key", "Appel fournisseur" in live_words(fx, rules={}), "dropped anyway")
    fx["Appel fournisseur"].append(row("Sources/Features/AIWords.swift", 3, 'static var x: String { "Appel fournisseur" }'))
    show("kept: the same text at one real site is still a key", "Appel fournisseur" in live_words(fx), "dropped")
    # the log door's broken copy: the rule widened to the whole file (any site in PhoneActLog.swift) drops the interface word beside the log lines
    wide = dict(NOT_WORD_RULES); wide["log-door"] = lambda k, sites: all("PhoneActLog.swift:" in x or log_door(k, [x]) for x in sites)
    show("mutant: the log door widened to the whole file -> the interface word in it leaves the universe (red)", "Done" not in drop_non_words({"Done": [LW]}, wide)[0], "kept")
    show("kept: a let string handed to the log door and also drawn (Text) stays a key", let_kept, "dropped")
    loose = {**NOT_WORD_RULES, "log-door-let": lambda k, sites: log_door_let(k, sites, read=made.get, drawn=False)}
    show("mutant: the log door's let without its drawing test -> the drawn string leaves the universe (red)", "Sent at %@" not in drop_non_words({"Sent at %@": [SHOWN]}, loose)[0], "kept")
    # W1: the words the system reads, judged in its table (a made-up file and two made-up tables)
    swift = {"Sources/Features/Made/MadeIntents.swift": 'struct S: AppShortcutsProvider {\n  static var appShortcuts: [AppShortcut] {\n    AppShortcut(intent: I(),\n'
             '      phrases: ["Find in \\(.applicationName)"], shortTitle: "Find")\n  }\n}\nstruct I {\n  static var parameterSummary: some ParameterSummary { Summary("Find \\(\\.$words)") }\n}\n'}
    found = system_read(swift)
    show("system-read: a phrase and a summary are found under the system's keys", sorted((e[0], e[1], e[2], e[3]) for e in found) == [
         ("AppShortcuts", "Find in ${applicationName}", "Find in %@", "Sources/Features/Made/MadeIntents.swift:4"),
         ("Localizable", "Find ${words}", "Find %@", "Sources/Features/Made/MadeIntents.swift:8")], repr(found))
    full = lambda key, bad=None: {key: {"localizations": {c: {"stringUnit": {"state": "translated", "value": key}} for c, _ in LANGS if c != bad}}}
    tables = {"AppShortcuts": full("Find in ${applicationName}"), "Localizable": full("Find ${words}")}
    show("system-read: both full in their tables -> green", system_red(found, tables) == [], repr(system_red(found, tables)[:2]))
    show("system-read: one language missing in AppShortcuts.xcstrings -> red", len(system_red(found, {**tables, "AppShortcuts": full("Find in ${applicationName}", "fi")})) == 1)
    show("system-read: no AppShortcuts.xcstrings -> every language red", len(system_red(found, {**tables, "AppShortcuts": None})) == len(LANGS))
    lost = full("Find in ${applicationName}"); lost["Find in ${applicationName}"]["localizations"]["fr"]["stringUnit"]["value"] = "Chercher"
    show("system-read: a cell without ${applicationName} -> red", len(system_red(found, {**tables, "AppShortcuts": lost})) == 1)
    show("system-read: the %@ key's cells do not count (the table under %@ only -> red)", len(system_red(found, {"AppShortcuts": full("Find in %@"), "Localizable": full("Find %@")})) == 2 * len(LANGS))
    show("system-read: a %@ form also asked at a drawn site stays counted", system_moved({"Find %@": ["Sources/Features/Made/MadeIntents.swift:8  x", REAL]}, found) == set())
    show("system-read: a %@ form asked only there moves to its table", system_moved({"Find %@": ["Sources/Features/Made/MadeIntents.swift:8  x"]}, found) == {"Find %@"})
    show("system-read: never a not-word rule", not any("system" in r or "shortcut" in r for r in NOT_WORD_RULES))
    real = universe(skip=False); kept, dropped = drop_non_words(real)
    show("the real tree: every dropped key has a site the rule names (count %d)" % sum(len(v) for v in dropped.values()), sum(len(v) for v in dropped.values()) > 0)
    print("%d problems" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--keys" in a: sys.exit(cmd_keys())
    if "--build" in a: sys.exit(cmd_build())
    if "--selftest" in a: sys.exit(selftest_skip())
    if "--coverage" in a: sys.exit(cmd_coverage())
    if "--leaks-inner" in a: sys.exit(cmd_leaks_inner(a[a.index("--leaks-inner") + 1]))
    if "--picked" in a: sys.exit(cmd_picked(a[a.index("--picked") + 1]))
    if "--leaks" in a:
        i = a.index("--leaks")
        if i + 1 >= len(a) or a[i + 1].startswith("--"):
            print("usage: i18n-check.py --leaks <path/to/Whoosh.app>   (the bundle to drive; none given)"); sys.exit(2)
        sys.exit(cmd_leaks(a[i + 1]))
    if "--merge-code" in a: sys.exit(cmd_merge_code())
    if "--catalogue" in a: sys.exit(cmd_catalogue())
    if "--fit" in a: sys.exit(cmd_fit())
    if "--mutant" in a: sys.exit(cmd_mutant())
    if "--mutants" in a: sys.exit(cmd_mutants(a[a.index("--mutants") + 1] if len(a) > a.index("--mutants") + 1 else None))
    if "--swift" in a: sys.exit(cmd_swift())
    if "--resolver" in a: sys.exit(cmd_resolver())
    if "--compiled" in a: sys.exit(cmd_compiled(a[a.index("--compiled") + 1]))
    if "--gap" in a: sys.exit(cmd_gap())
    if "--inner" in a: sys.exit(cmd_inner(a[a.index("--inner") + 1]))
    if "--fit-inner" in a: sys.exit(cmd_fit_inner(a[a.index("--fit-inner") + 1]))
    if "--fit-run" in a: sys.exit(cmd_fit_run(a[a.index("--fit-run") + 1]))
    if "--all" in a: sys.exit(cmd_all(a[a.index("--all") + 1]))
    print(__doc__); sys.exit(2)
