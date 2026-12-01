#!/usr/bin/env python3
"""iPhone search (lane search; screens 18 to 22, layout D, look S1): the phone twin of journey J2 (docs/JOURNEYS.md J2.1 to J2.5, J2.8 for the meaning model's line).

  python3 checks/searchphone-check.py            judges the SOURCES of Sources/Features/SearchPhone: no literal text, no network, nothing
                                                 waits, every control has its id and its click, every sentence is in the catalogue, one navigation
                                                 stack, the save sheet drawn in place, a pill only from a tapped offer, colours only from tokens
  python3 checks/searchphone-check.py --live     drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR, docs/CONTROL-SOCKET.md):
                                                 WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/searchphone-check.py --live
  python3 checks/searchphone-check.py --live --column-only
                                                 the closed Duo's launch only (RIG_APP_ARGS with --layout-space <w>x<h> --vertical-bar-edge trailing): the frame draws
                                                 Cancel, Filter and Save in its column and this screen draws none of its own
  python3 checks/searchphone-check.py --selftest the real sources must pass, the live cases must pass against a stand-in of the intended
                                                 screen (a phone, and a closed Duo), and each mutant (a source edit, or a stand-in that breaks one behaviour)
                                                 must go red on the case it breaks

The screens it judges: 18 (recent searches, smart folders and people before any letter), 19 (the offers above the field, the pills, the commands among the
results), 20 (the count line, three parts, the closed line, the foot that rests with the keyboard down), 21 (no match, "Search every account"), 22 (the save sheet).
Expected values come from fixtures/tests-j2.json (the search corpus) and docs/CONSTANTS.md, never from a built screen.
Prints 'N checks, F failed, U not judged'; exit 1 when F > 0 or U > 0 (a check that could not run is not green).
The stand-in in --selftest repeats the intended rules in Python so the cases can be proven able to fail; it is not evidence about the app.
"""
import inspect
import json
import os
import re
import socket
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "checks", "iphone", "lib"))
import composer_doors                                    # noqa: E402  unit M2.10: the new message's doors as a person has them
DIR = "Sources/Features/SearchPhone/"
NOTES = "docs/lanes/search.md"
CATALOGUE = "Sources/Resources/Localizable.xcstrings"
FILES = ["Feature", "Model", "Acts", "Search", "Save", "Rows", "RowsField", "Words", "Filters", "Row", "Results", "Bar", "Cards", "Screen", "Parts", "More", "Domain",
         "Found", "Divider", "Suggest", "Commands", "Idle", "Keys", "Sheet", "Registration", "Edge"]
CORPUS = os.path.join(ROOT, "fixtures", "tests-j2.json")
EXP = json.load(open(CORPUS, encoding="utf-8"))["expect"]
MSGS = json.load(open(CORPUS, encoding="utf-8"))["messages"]
AC = json.load(open(CORPUS, encoding="utf-8"))["attachment_content"]
CONSTANTS = os.path.join(ROOT, "docs", "CONSTANTS.md")
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
QUERY = EXP["meaning_query"]
TYPED_FIRST = "supplier price quote"          # what is on the field before the last word is typed
# Item 3bb3d817 (lane every-word): a match holds EVERY typed word (search-text query.rs; FixtureSearchBook.holdsEvery). No mail holds the four words of
# QUERY, so the two cases built on its one-word matches (the marked words, record 1's paperclip) read the answer of WORDS_QUERY, as journeys/J2.py does:
# msg-01 (record 1) and msg-s05 hold all three words. The sets: _captures/every-word/match-sets-5.out.
WORDS_QUERY = "quote price run"
# and the single filters narrow the answer of FILTER_QUERY: its matches hold every word whatever the model (msg-01 and its thread, msg-s02 after June on the
# same sender and account, msg-s05 with "print" inside printwerk-offer.pdf); QUERY's answer lists no mail after June once a model answers (thr-01 and thr-s05
# are related, msg-s02 is in the rest), so "before June" could not narrow it
FILTER_QUERY = "print run"     # also the grouping case's: msg-01, msg-01a and msg-01b (thr-01) hold both words
WORDS_TINT = {t: sorted({w for w in WORDS_QUERY.split() if re.search(r"\b%s\b" % w, m["subject"].lower())}) for m in MSGS
              for t in [m["thread"]] if t in EXP["meaning_query_must_include_threads"]
              and all(w in " ".join([m["subject"], m["body"], m["from_name"], m["from"]] + list(m.get("attachments") or [])).lower() for w in WORDS_QUERY.split())}
SENDER = EXP["people_chip_value"]
ACCOUNT = EXP["record1_account"]
NEW_SENTENCE = "Search by meaning is off: the search model is not on this iPhone."
LONG = 4000

# every control the screen has; the check taps each one once (docs/CONSTRAINTS.md: "every button and control is clicked once")
# cases whose words are the phone's foot (the way-out key is Cancel or Mailboxes, the field key is Compose, Filter and Save in the count line): on the closed Duo they
# read NOT JUDGED with that reason; the Duo's own cases follow the column (keys_case, duo-keys-reachable-up-and-down)
NOT_FOR = "not-for-this-launch"      # a case that is not for this launch's layout: neither a pass, a fail nor a case that could not be judged
PHONE_ONLY = {"foot-follows-the-keyboard", "foot-compose-opens-the-composer", "foot-mailboxes-leaves-the-search", "open-and-type-keeps-the-keyboard",
              "keyboard-returns-after-the-composer", "count-line-and-no-footer"}
CONTROLS = ["open", "key.way-out", "key.field", "find.clear", "field.submit", "filter", "filter.account", "filter.sender", "filter.date", "filter.attachment",
            "filter.account.clear", "filter.sender.clear", "filter.date.clear", "filter.attachment.clear", "filter.menu.close",
            "filter.account.all", "filter.account.%s" % ACCOUNT, "filter.sender.0", "filter.date.june", "results.0", "recent.0", "folder.0", "person.0",
            "save", "save.confirm", "save.cancel", "meaning.download", "suggest.0", "pill.domain.remove", "pill.sender.remove", "pill.extra.remove", "pill.attachment.remove", "pill.folder.remove",
            "commands.0", "move.0", "move.close", "everywhere", "key.field-key", "skeleton.hold", "skeleton.release"]


def const(name):
    """The first number of a constant's cell in docs/CONSTANTS.md (the Mac journey reads its limits the same way), never typed here."""
    for line in open(CONSTANTS, encoding="utf-8"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
        if len(cells) >= 2 and name in [n.strip().split(" (")[0] for n in re.split(r"[\u00b7/]", cells[0])]:
            return float(re.search(r"\d+(?:\.\d+)?", cells[1]).group(0))
    raise RuntimeError("no constant %s in docs/CONSTANTS.md" % name)


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def strip_comments(text):
    return re.sub(r"//[^\n]*", "", text)


def body_of(text, anchor):
    i = text.find(anchor)
    j = text.find("{", i) if i >= 0 else -1
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(text)):
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        if depth == 0:
            return text[j:k + 1]
    return None


# ---------------------------------------------------------------- the sources
def count_line(matches, related):
    """The count line in the Mac's words (SearchMacModel.countLine(matches:related:), the catalogue keys '%lld matches · %lld related' and kin); with both 0
    the board's screen 21 line, '0 matches · 0 related' (SearchPhoneModel.countLine)."""
    def m(n):
        return "1 match" if n == 1 else "%d matches" % n
    if matches == 0 and related == 0:
        return "0 matches \u00b7 0 related"
    if related == 0:
        return m(matches)
    return ("No match" if matches == 0 else m(matches)) + " \u00b7 " + ("1 related" if related == 1 else "%d related" % related)


def count_is(got, matches, related, meaning):
    """UNIT M1.5 (a moved pin): while the meaning search cannot run (the state row's `meaning` is not "ready"), the count line is the matches' words, then
    " · " and the model's state in words, never a related count ("0 related" for a meaning search that did not run). Ready: the Mac's line as before."""
    if meaning == "ready":
        return got == count_line(matches, related)
    head = "No match" if matches == 0 else ("1 match" if matches == 1 else "%d matches" % matches)
    return isinstance(got, str) and got.startswith(head + " \u00b7 ") and "related" not in got


def read_or_empty(rel):
    """A file this tree may not hold yet (unit SB1's store, red first): its text, or ''."""
    try:
        return read(rel)
    except OSError:
        return ""


def load_sources():
    t = {f: read(DIR + "SearchPhone%s.swift" % f) for f in FILES}
    # unit SB1: the in-place back (the frame's App files and the inbox's overlay), judged by `back-follows-the-finger` only
    t["backswipe"] = read("Sources/App/PhoneBackSwipe.swift")
    t["searchback"] = read_or_empty("Sources/App/PhoneSearchBack.swift")
    # unit Q1: the search's background job (a phone part file outside FILES: no size rule, its own case) and the socket's idle wait
    t["job"] = read_or_empty("Sources/Features/SearchPhone/SearchPhoneJob.swift")
    t["firstrows"] = read_or_empty("Sources/App/PhoneFirstRows.swift")
    # unit M1: the model's store (its phone paths) and the phone's keeper of the download
    t["mstore"] = read_or_empty("Sources/Features/Embedding/MeaningModelStore.swift")
    t["mphone"] = read_or_empty("Sources/Features/Embedding/MeaningModelPhone.swift")
    t["xcstrings"] = read_or_empty("Sources/Resources/Localizable.xcstrings")
    t["inboxscreen"] = read("Sources/Features/InboxPhone/InboxPhoneScreen.swift")
    t["notes"] = read(NOTES)
    t["catalogue"] = read(CATALOGUE)
    t["macrow"] = read(os.path.join(ROOT, "Sources", "Features", "SearchMac", "SearchResultsList.swift"))
    return t


def judge_sources(t):
    """(name, ok, why) rows over a {key: text} dict."""
    code = {k: v for k, v in t.items() if k in FILES}
    bare = {k: strip_comments(v) for k, v in code.items()}
    allcode = "\n".join(bare.values())
    rows = []

    def add(name, ok, why):
        rows.append((name, bool(ok), why))

    lit = [(k, m.group(0)) for k, v in bare.items() for m in re.finditer(r'(?<![A-Za-z.])(?:Text|TextField|Button|Label)\("(?!\\\()[^"]*[A-Za-z]', v)]
    add("no-literal-text", not lit, "every user-facing string goes through Words.text; literal: %s" % (lit[:2] or "none"))

    net = re.findall(r"URLSession|URL\(string|https?://|NWConnection|Network\.|WKWebView", allcode)
    add("no-network", not net, "the search reads the local index and the local model; found %s" % (net[:2] or "nothing"))
    priv = re.findall(r"Application Support|SecItem|Keychain|NSHomeDirectory", allcode)
    add("no-private-reads", not priv, "no read of the app's own folder or the Keychain; found %s" % (priv[:2] or "nothing"))

    wait = re.findall(r"Task\.sleep|asyncAfter|usleep|sleep\(|DispatchSemaphore|\.wait\(", allcode)
    add("nothing-waits", not wait, "no timer or wait on the typing path; found %s" % (wait[:2] or "nothing"))

    typed = body_of(bare["Acts"], "func typedChanged()") or ""
    add("typing-never-waits", typed and "refresh(" not in typed and "run(command" not in typed and "build(" not in typed,
        "typedChanged only marks the text dirty; the search runs on the next turn (settle), never inside the key's frame")
    settle = body_of(bare["Acts"], "func settle()") or ""
    add("read-settles-first", "dirty" in settle and "refresh()" in settle, "a read of the screen runs a pending search first")

    ids = sorted(set(re.findall(r'accessibilityIdentifier\("(iphone-search\.[^"]+)"\)', allcode)))
    need = ["iphone-search.save", "iphone-search.save.confirm",
            "iphone-search.save.cancel", "iphone-search.meaning.download", "iphone-search.list", "iphone-search.header", "iphone-search.filter",
            "iphone-search.skeleton", "iphone-search.empty", "iphone-search.filters", "iphone-search.filter.menu", "iphone-search.divider",
            "iphone-search.commands", "iphone-search.move", "iphone-search.move.close", "iphone-search.idle", "iphone-search.everywhere",
            "iphone-search.index", "iphone-search.more", "iphone-search.save.field", "iphone-search.save.sheet"]
    missing = [i for i in need if i not in ids]
    dyn = ['iphone-search.results.\\(i)', 'iphone-search.recent.\\(i)', 'iphone-search.filter.\\(c.kind)', 'iphone-search.filter.\\(c.kind).clear', 'iphone-search.suggest.\\(i)',
           'iphone-search.commands.\\(i)', 'iphone-search.move.\\(i)', 'iphone-search.folder.\\(i)',
           'iphone-search.person.\\(i)']
    missing += [d for d in dyn if d not in allcode]
    add("every-control-has-id", not missing, "each control carries its iphone-search.<part> id; missing %s" % (missing or "none"))

    clicks = bare["Feature"]
    want = ["iphone-search.open", "iphone-search.find.clear", "iphone-search.field.submit", "iphone-search.filter",
            "iphone-search.filter.menu.close", "iphone-search.filter.attachment", "iphone-search.save", "iphone-search.save.confirm", "iphone-search.save.cancel",
            "iphone-search.meaning.download", "iphone-search.filter.account.all", "iphone-search.filter.account.\\(a.id)",
            "iphone-search.filter.sender.\\(i)", "iphone-search.filter.date.\\(month.lowercased())", "iphone-search.results.\\(i)",
            "iphone-search.recent.\\(i)", "iphone-search.filter.\\(m.rawValue)", "iphone-search.filter.\\(k).clear", "iphone-search.pill.\\(p.kind).remove",
            "iphone-search.suggest.\\(i)", "iphone-search.commands.\\(i)", "iphone-search.move.\\(i)", "iphone-search.move.close", "iphone-search.everywhere",
            "iphone-search.folder.\\(i)", "iphone-search.person.\\(i)",
            "iphone-search.skeleton.hold", "iphone-search.skeleton.release", "iphone-search.more"]
    gap = [w for w in want if w not in clicks]
    add("every-control-has-click", not gap, "each control is a socket click target; missing %s" % (gap or "none"))

    sizes = {k: v.count("\n") + 1 for k, v in code.items()}
    big = {k: n for k, n in sizes.items() if n > 200}
    add("file-size", not big, "components stay under 200 lines; over: %s" % (big or "none"))

    edge = re.findall(r"\.border\(|\.strokeBorder\(|Rectangle\(\)\.fill\([^)]*\)\.frame\(width:", allcode)
    add("no-edge-strip", not edge, "no coloured strip or stroke on a row's edge; found %s" % (edge[:2] or "nothing"))

    cat = json.loads(t["catalogue"])["strings"]
    keys = set(re.findall(r'Words\.text\("([^"]+)"', allcode))
    LANGS = {"en", "fr", "es", "pt", "de", "it", "nl", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans"}
    short = sorted(k for k in keys if k not in cat or not LANGS <= set(cat[k].get("localizations", {})))
    # a sentence the catalogue lacks but this part's additions file delivers in all 14 languages awaits the lead's merge: not a fault of this tree
    # the one allowed read of the _captures folder at run time (lead's ruling): the strict judge is the whole-app catalogue check on the merged tree
    try:
        adds = json.load(open(os.path.join(ROOT, "_captures", "searchphone", "catalogue-additions.json"), encoding="utf-8"))
    except (OSError, ValueError):
        adds = {}
    waiting = [k for k in short if k not in cat and LANGS <= set(adds.get(k, {}).get("values", {}))]
    short = [k for k in short if k not in waiting]
    add("strings-in-catalogue", not short, "every sentence is a key of the string catalogue in the 14 languages (a list in the notes no longer counts); missing or short: %s; awaiting the catalogue merge (in catalogue-additions.json with 14 languages): %s" % (short or "none", waiting or "none"))

    consts = re.findall(r"static (?:let|var) (\w+)", "\n".join(re.findall(r"enum SearchPhoneMetrics \{.*?\n\}", bare["Row"], re.S)))
    nolist = [c for c in consts if "`%s`" % c not in t["notes"]]
    add("new-numbers-listed", consts and not nolist, "each number this screen adds is a private constant listed in the notes; unlisted %s" % (nolist or "none"))

    add("meaning-door-is-ai-setup", "AISetupDoors.fix(.meaning)" in bare["Save"] and "AISetupStatus.shared.status(.meaning)" in bare["Save"],
        "the missing-model line reads the AI setup's one status and its door is the AI setup's fix")
    add("domain-offers-are-the-macs", "SearchSuggest.build" in bare["Suggest"] and "DomainRead.domains" in bare["Suggest"] and "PeopleRead.people" in bare["Suggest"],
        "the sender-domain and people offers are the Mac's own reads (SearchSuggest.build on DomainRead.domains, PeopleRead.people), not worked out again on the phone")
    add("related-line-is-the-macs", "SearchResultsList.titles" in bare["Parts"] and "SearchMacModel.countLine" in bare["Parts"],
        "the thin line and the count line come from the Mac's functions (SearchResultsList.titles, SearchMacModel.countLine)")
    add("passage-is-the-engines", "r.found" in bare["Found"] and "r.senderMarks" in bare["Found"] and "wordRanges" not in bare["Found"],
        "the passage, its source and the bold letters are read from the engine's SearchResult (found, senderMarks), never found again by the phone")
    add("hit-mail-is-read", "hitMessageId" in bare["Acts"] and "openedHitMessageId" in bare["Acts"], "opening a result names the mail that holds the passage (the engine's hitMessageId)")
    add("same-search-as-mac", all(x in bare["Search"] for x in [".search(query:", "SearchEngine.fromHits", "SearchEngine.run", "SearchHitSink"]),
        "plain words go to the core's search, filters alone to the Mac's local engine, answers come on the Search stream")
    add("commands-are-the-palettes", "PalettePhoneCatalog.commandPool" in bare["Model"] and "runOutside" in bare["Commands"] and "PalettePhoneModel.shared" in bare["Commands"],
        "the commands listed among the results are the palette's own pool and run with the palette's own act (layout D: the palette folded into the field)")
    add("keys-registered-once-with-the-frame", "PhoneFrameKeys.add(surface: SearchPhoneKeys.surface)" in bare["Registration"] and "PhoneFootFind(" in bare["Keys"]
        and "find: find)" in bare["Keys"] and "return PhoneKeySet(surface: surface, keys: keys" in bare["Keys"] and "TextField(" not in bare["Bar"] and "GlassCircle" not in bare["Bar"],
        "the screen has no field and no foot key of its own: the keys and the typing field are registered once with the frame (PhoneKeySet.find), which draws them above the keyboard and in the closed Duo's column")
    nav = re.findall(r"NavigationStack\(|NavigationSplitView\(", allcode)
    add("one-navigation-stack", not nav, "the phone has one navigation stack, the root's; this part opens none; found %s" % (nav[:2] or "nothing"))
    sheets = re.findall(r"\.sheet\(|\.fullScreenCover\(|\.popover\(|\.confirmationDialog\(", allcode)
    scr = bare["Screen"]
    g_ok = "set: { if s.active { s.fieldFocus($0) } }" in bare["Keys"] and "AppModel.shared.surface == surface" not in bare["Keys"]
    add("focus-write-keyed-on-the-search-being-up", g_ok, "the field's focus write acts while the search is up, never only while AppModel.surface is the search's (with a mail on the right the opened Duo's surface is the mail's and the write was dropped: no keyboard, no caret); found %s" % ("the search's own flag" if g_ok else "the surface word"))
    pas_ok = "passage: SearchPhoneFound.handOver(results[index]" in bare["Acts"] and "ReaderPassage.of(r)" in bare["Found"] and "plainLine(r, terms: terms)" in bare["Found"] and "if let own = ReaderPassage.of(r) { return own }" in bare["Found"]
    add("opened-result-hands-over-its-passage", pas_ok, "a result opened from the search hands the open mail its passage (the Mac's ReaderPassage.of, else the very line and words the row marks: SearchPhoneFound.handOver) so the words are marked there; found %s; the call exists only on lane/openmail 097f9fbe2, join both in one build" % ("the passage" if pas_ok else "no passage"))
    mon_ok = bare["Rows"].count("SearchPhoneFilters.shown(") >= 2 and "Locale(identifier: Words.current)" in bare["Filters"]
    add("month-names-in-the-catalogue-language", mon_ok, "the date picker's months and the date chip read in the catalogue's language (the id stays English for the parser); found %s. The result row's day word is PhoneTime.words, the frame's (en_GB, 'Yesterday')" % ("the localised month" if mon_ok else "English months"))
    tgt_ok = "frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())" in bare["Idle"]
    add("idle-lines-are-44-high", tgt_ok, "each recent search and smart folder line is at least 44 points high to touch (the drawing's 11 + 20.8 + 11 gave 42.8); found %s" % ("a 44 point minimum" if tgt_ok else "42.8"))
    mk_ok = "selected ? WhooshPalette.onAccent.color(scheme).opacity(" in bare["Row"] and ": WhooshPalette.searchMark.color(scheme)" in bare["Row"]
    add("selected-row-mark-stays-readable", mk_ok, "in the solid selected row the found-word mark is a light translucent white, so the white letters read; found %s" % ("the selected mark" if mk_ok else "the yellow mark under white letters"))
    one_ok = "meaningOneLine" in bare["Cards"] and ".lineLimit(1)" in bare["Cards"].split("struct SearchPhoneMeaningCard")[1] and ".accessibilityHint(model.meaningWords)" in bare["Cards"] and 'Words.text("Search by meaning is off")' in bare["Save"]
    add("meaning-notice-is-one-line", one_ok, "while the model is missing the notice is ONE line (a short catalogue sentence and its key on the same line, 44 points at most); the long sentence stays its accessibility hint; found %s" % ("the one line" if one_ok else "the long sentence in the card"))
    rv_ok = "proxy.scrollTo(id)" in bare["Results"] and ".id(rs[i].row.messageId)" in bare["Results"] and "revealNonce += 1" in bare["Acts"] and "scrollTo(id, anchor" not in bare["Results"]
    # ruling R12 (b): the list's own scroll act for the notice is the reveal a tapped result uses, aimed at the notice's id, from the notice's own tap and click
    nt_ok = ('c["iphone-search.meaning"] = { _ in s.revealNotice() }' in bare["Feature"] and "revealRow = SearchPhoneMeaningCard.scrollId; revealNonce += 1" in bare["Acts"]
             and '.background { Color.clear.whooshAx("iphone-search.meaning.box") }\n        .id(Self.scrollId)' in bare["Cards"] and "SearchPhoneMeaningCard(model: model)" in bare["Results"] and ".onTapGesture { PhoneTouchRecord.acted(); _ = model.revealNotice() }" in bare["Cards"])
    add("notice-tap-brings-it-in-whole", nt_ok, "ruling R12: a tap on the meaning notice (click iphone-search.meaning) scrolls the list the least that shows it whole, by the result rows' own reveal (scrollTo its id, no anchor); found %s" % ("it" if nt_ok else "no reveal of the notice"))
    add("tapped-row-scrolls-whole-into-view", rv_ok, "a tap on a result scrolls the list the least that shows the row whole (scrollTo with no anchor, none when it already is), never for a preview the person did not tap (only openResult asks); found %s" % ("it" if rv_ok else "no scroll"))
    pn_ok = "arrangement == PhoneArrangementRule.twoPanes && app.overlay != nil" in bare["Model"] and re.search(r'if !mailBesideTheList \{ app\.overlay = nil \}\s*app\.surface = "iphone-search"', bare["Model"]) is not None
    add("open-keeps-the-mail-on-two-panes", pn_ok, "open() runs at every appear of the screen and leaves the overlay alone on two panes with a mail on top (the mail beside the list is the overlay's own); found %s" % ("the guard" if pn_ok else "a nil written on every appear"))
    cl_ok = re.search(r'if !mailBesideTheList \{ app\.overlay = nil \}\s*app\.surface = "iphone-inbox"', bare["Model"]) is not None
    add("close-keeps-the-mail-on-two-panes", cl_ok, "the search's close writes the overlay away only when no mail stands beside the list (the same guard as open()); every overlay write of the part: Model open and close (guarded), Commands 24 (names another screen, not nil), Acts 152 (sets the thread); found %s" % ("both guarded" if cl_ok else "an unguarded nil"))
    ed_ok = "SearchRestLayout" in bare["Edge"] and "searchRest()" in bare["Idle"] and "searchRest()" in bare["Results"] and "SearchRestLayout(foot:" in bare["Results"] and "SearchRestLayout(foot:" in bare["Idle"] and '"iphone-search.edge"' in bare["Results"]
    add("list-foot-has-one-edge-and-rest-elements-clear-it", ed_ok, "the list's foot has one edge (served as iphone-search.edge); at rest the notice card and the people block begin below it when they would cross it, placed by a Layout from sizes in the layout pass (no state, no measured frame, so it cannot ask for another pass); found %s" % ("it" if ed_ok else "no rule"))
    measured = [f for f in FILES if "onGeometryChange" in bare.get(f, "") or re.search(r"@State[^\n]*\n?", bare.get(f, "")) and "onGeometryChange" in bare.get(f, "")]
    add("no-state-fed-by-a-measured-frame", not measured, "no view of this part writes a state from `onGeometryChange` (a measured frame feeding a state that changes the frame is a loop by construction: the freeze of build 5e40fd54a); found %s" % (measured or "none"))
    one_line_ok = "ViewThatFits(in: .horizontal)" in bare["Cards"] and "fixedSize(horizontal: true, vertical: false)" in bare["Cards"] and "signKey" in bare["Cards"] and "arrow.down.circle" in bare["Cards"]
    add("meaning-sentence-is-never-cut", one_line_ok, "the notice's sentence is drawn whole: when it and the key's word do not fit the width the key becomes its download sign alone (44 points, the word for VoiceOver); found %s" % ("the width rule" if one_line_ok else "a sentence that can truncate"))
    sv_ok = "var canSave: Bool { active && !results.isEmpty && !ruleWords.isEmpty && !showsNoMatch }" in bare["Save"]
    add("save-shows-as-soon-as-rows-are-listed", sv_ok, "Save is offered as soon as rows for the words are listed (a newer answer on its way keeps them), not only in the results phase; found %s" % ("the rows rule" if sv_ok else "the phase rule"))
    wd_ok = "SearchLetters.passage(SearchPhoneWords.passage(r), words: SearchLetters.words(terms))" in bare["Found"] and "SearchPhoneFound.plainLine(result, terms: SearchPhoneModel.shared.handOverTerms)" in bare["Row"] and "windowed" not in bare["Row"] + bare["Found"] and "passageLead" not in bare["Row"]
    add("row-passage-comes-from-the-macs-rule", wd_ok, "the row's one passage line and its marks come from the Mac's own SearchLetters.passage (a little before the first letters, '…' where it goes on), no second rule and no number of this part; found %s" % ("the Mac's function" if wd_ok else "the raw passage cut at the row's end"))
    expr = "SearchPhoneWords.terms(engineQuery(includingSender: true))"
    copies = sum(re.sub(r"\bmodel\.|\bSearchPhoneModel\.shared\.", "", bare[f]).count(expr) for f in FILES)
    ht_ok = copies == 1 and "var rowTerms: [String] { " + expr + " }" in bare["Model"] and "terms: handOverTerms" in bare["Acts"] and "model.rowTerms" in bare["Results"] and "var handOverTerms: [String] { SearchPhoneWords.handOverTerms(engineQuery(includingSender: true)) }" in bare["Model"]
    add("hand-over-terms-have-one-home", ht_ok, "the expression that makes the typed terms stands in exactly one place of this part (SearchPhoneModel.rowTerms; the hand-over's own terms are SearchPhoneModel.handOverTerms); found %d copies" % copies)
    # condition changed by ruling R13 (the lead, 24 Nov, on the device probe s88/s89: chips open, the list ends at the strip's top, list end 208 and chips y 208 on the
    # closed Duo, 436 and 436 on the phone, the edge a 52 band inside the list): the strip is the bar's inset UNDER the list, so the rest layout's foot counts nothing
    # (SearchPhoneModel.listCover); ownFoot stays only for the no-match block's board area (fullArea). Before R13 the case asked for `foot: model.ownFoot`
    own_ok = ("var ownFoot: CGFloat { filtersOpen ? SearchPhoneMetrics.stripRoom : 0 }" in bare["Model"] and "var listCover: CGFloat { 0 }" in bare["Model"]
              and "private var foot: CGFloat { model.listCover }" in bare["Results"] and "SearchRestLayout(foot: model.listCover)" in bare["Idle"]
              and "ownFoot" not in bare["Results"] + bare["Idle"] and "model.ownFoot" in bare["Divider"] and bare["Results"].count("stripRoom") + bare["Idle"].count("stripRoom") == 0)
    add("foot-counts-only-this-parts-strip", own_ok, "ruling R13: the list's foot counts nothing this part draws over the list (SearchPhoneModel.listCover, 0): the chips strip is the bar's inset under the list, which already ends at its top; ownFoot stays the no-match block's board area only; found %s" % ("so" if own_ok else "the strip counted in the rest layout's foot"))
    ph_body = body_of(bare["Words"], "static func handOverTerms(") or ""
    ph_ok = bool(ph_body) and 'joined(separator: " ")' in ph_body and "q.phrase" in ph_body and "map { $0.lowercased() }" in ph_body and ".map { String($0)" not in ph_body
    add("quoted-phrase-is-handed-over-whole", ph_ok, "the hand-over keeps a quoted phrase as ONE term with its words in order and a space inside (\"0.84 eur\"), beside the free words, which stay single, so the open mail marks it only where the words stand in order; found %s" % ("one phrase term" if ph_ok else "the phrase split at white space"))
    gl_ok = "PhoneFramePaneFoot.cover(keys)" in bare["Screen"] and "frameState.keyboardTop" in bare["Screen"]
    add("list-ends-at-the-frames-foot-line", gl_ok, "on a Duo the list (and this part's bar) end at the frame's bar line, the keyboard's top less PhoneFramePaneFoot.cover(keys), a value from the frame and no number of this part; found %s" % ("the frame's line" if gl_ok else "the field's top"))
    cat_fr = {k: cat.get(k, {}).get("localizations", {}).get("fr", {}).get("stringUnit", {}).get("value", "") for k in ("No mail holds \u201c%@\u201d. Check the words.", "No mail holds \u201c%@\u201d. Check the words, or search every account.")}
    fr_ok = len(cat_fr) == 2 and all("e-mail" in v and " mail " not in v for v in cat_fr.values())
    mac_s = cat.get("No mail holds these words, and none is close to them.", {}).get("localizations", {})
    off = []
    for lang_, v_ in mac_s.items():
        opening = " ".join(v_.get("stringUnit", {}).get("value", "").split()[:2])
        if lang_ in ("ja", "zh-Hans", "nb"):      # no spaces between words (ja, zh-Hans), or the Mac's plural against the phone's singular (nb): listed to the lead, not judged
            continue
        for k_ in ("No mail holds \u201c%@\u201d. Check the words.", "No mail holds \u201c%@\u201d. Check the words, or search every account."):
            if not cat.get(k_, {}).get("localizations", {}).get(lang_, {}).get("stringUnit", {}).get("value", "").startswith(opening):
                off.append((lang_, k_[-12:]))
    add("no-result-sentences-name-a-mail-as-the-mac-does", not off, "each of the two no-result sentences opens with the first two words of the Mac's own no-result sentence in that language (ja, zh-Hans and nb are not judged: no spaces, and a plural); off: %s" % (off or "none"))
    add("no-result-french-says-e-mail", fr_ok, "the French of the two no-result sentences names a mail as the app's French does (e-mail, as in 'Tous les autres e-mails'), never ' mail '; found %s" % (list(cat_fr.values()) or "no catalogue read"))
    mc_ok = "SearchPhoneMeaningCard(model: model)" in bare["Results"] and "SearchPhoneMeaningCard" not in bare["Bar"]
    add("meaning-card-scrolls-with-the-results", mc_ok, "the meaning card is the last row of the list's content (not in the fixed bar over it), so opened rows are never squeezed out by it; found %s" % ("in the list" if mc_ok else "in the bar"))
    cmd_ok = "caseInsensitiveCompare(c.title" in bare["Commands"]
    add("command-line-never-repeats-its-word", cmd_ok, "a command row draws its second line only when it differs from its title (a 'Search' command read 'Search' twice on the opened Duo); found %s" % ("the guard" if cmd_ok else "both lines always"))
    card_ok = "fixedSize(horizontal: false, vertical: true)" in bare["Cards"].split("struct SearchPhoneMeaningCard")[1] and ".lineLimit(3)" not in bare["Cards"].split("struct SearchPhoneMeaningCard")[1]
    add("meaning-card-shows-every-line", card_ok, "the meaning card's words wrap in full and grow the card (a half-width pane cut them at three lines under the chips); found %s" % ("whole words" if card_ok else "a line limit"))
    sel_ok = "DuoPanesActs.searchSelected(AppModel.shared) == row.messageId" in bare["Row"] and "WhooshPalette.selection" in bare["Row"] and "onAccent" in bare["Row"]
    add("opened-result-is-drawn-selected", sel_ok, "with the mail beside the list (two panes) the result whose mail stands there is drawn selected as the inbox's current row is (the solid selection, white words), from the panes' served result; found %s" % ("it" if sel_ok else "no selected look"))
    own_cancel = "Cancel" not in bare["Screen"] and "Cancel" not in bare["Bar"] and "Cancel" not in bare["Cards"]
    add("field-has-no-cancel-of-its-own", own_cancel, "the search screen draws no Cancel for its field (the phone's Cancel is the frame's foot key, the closed and opened Duo's the column's); the only Cancel in the part is the save card's; found %s" % ("none in the screen, bar or cards" if own_cancel else "one"))
    edge_ok = "scrollEdgeEffectHidden(true, for: .bottom)" in bare["Results"] and "PhoneGround.list" in scr
    add("chips-line-stands-on-the-pages-ground", edge_ok, "the list's system bottom edge blur is off (it drew a lighter band behind the chips line in dark) and the foot's ground is the palette's PhoneGround.list, the page's own; found %s" % ("both" if edge_ok else "a blur or another ground"))
    inset = re.search(r"VStack\(spacing: 0\) \{ SearchPhoneResults\(model: model\)(?:\.padding\(\.bottom, belowField\))? \}\s*\.frame\([^)]*\)(?:\s*\.onGeometryChange[^\n]*)?\s*\.safeAreaInset\(edge: \.bottom, spacing: 0\) \{\s*SearchPhoneBar\(model: model, app: AppModel\.shared\)\s*\.background \{ PhoneGround\.list", scr)
    add("foot-is-the-lists-inset", bool(inset),
        "the foot (cards, chips, offers, the field) hangs as the bottom inset of a plain container that holds the list (never of the scroll view itself), over a paper ground, not a layer over the lines (integration 12: lines showed through the chips, the card and the field); found: %s" % ("inset over paper" if inset else "no inset"))
    phone_words = re.search(r'x\.reason == "meaning-missing" \{ return Words\.text\("([^"]+)"\)', bare["Save"])
    said = phone_words.group(1) if phone_words else ""
    same = "search model" in said and "meaning model" not in said
    add("model-name-is-the-macs", same, "the missing-model sentence says 'search model' (the name of the row in Settings > Search; owner ruling of integration 14) and never 'meaning model'; phone %r" % said)
    tile = "PhonePersonMark(name: name, people: true)" in bare["Idle"] and "PhoneGround.trackFill" not in bare["Idle"]
    add("idle-people-wear-the-inbox-tile", tile, "the people of the idle list are drawn with the inbox's frame's round initials mark (PhonePersonMark), never a grey disc of my own; found %s" % ("PhonePersonMark" if tile else "a stand-in disc"))
    disc = "Circle().fill(WhooshPalette.accent.opacity(SearchPhoneMetrics.chipTint))" in bare["Divider"] and "foregroundStyle(WhooshPalette.accent)" in bare["Divider"] and "noMatchDisc" in bare["Divider"]
    add("no-match-magnifier-in-an-accent-disc", disc, "frame 21: the no-match magnifier is the accent on a disc of the accent's tint (the board's .empty .big), from tokens; found %s" % ("disc" if disc else "a bare grey magnifier"))
    idle_ok = "idleLineVertical" in bare["Idle"] and "WhooshPalette.separator" in bare["Idle"] and "PhoneMetrics.accountRow" not in bare["Idle"]
    add("idle-lines-are-frame-18s", idle_ok, "the idle list's lines are frame 18's: 11 above and below, the hairline across the foot, not the 56 pt account row; found %s" % ("frame 18's" if idle_ok else "the tall row or no hairline"))
    fr_ok = "submit: { _ = s.submit() }, pills: pills" in bare["Keys"] and "PhoneFootPill(id: \"iphone-search.pill." in bare["Keys"]
    add("return-and-pills-go-to-the-frames-field", fr_ok and "SearchPhonePillView" not in allcode and "pillRow" not in allcode,
        "Return runs the search (the frame's `submit:`) and the pills stand inside the frame's field (`pills:`, each cross removes its filter); none is drawn outside it: %s" % ("so" if fr_ok else "the frame's field is not given them"))
    nil_naming = "guard s.active, !s.naming else { return nil }" in bare["Keys"]
    add("sheet-covers-the-foot", nil_naming, "the frame draws no foot while the save sheet is up (the key set answers nil while naming), so Save can be seen and pressed; found %s" % ("nil while naming" if nil_naming else "the foot over the sheet"))
    offers_ok = "offers: offers)" in bare["Keys"] and 'PhoneFootOffer(id: "iphone-search.suggest.' in bare["Keys"] and "SearchPhoneSuggestions" not in allcode
    add("offers-go-to-the-frames-line", offers_ok, "the offers are handed to the frame's line above the raised field (`offers:`, ids iphone-search.suggest.<i>) and none is drawn in the page: %s" % ("so" if offers_ok else "the frame's line is not given them"))
    rowsrc = bare["Row"]
    row_ok = "chevron" not in rowsrc and "previewLines" not in rowsrc and '"pin"' not in rowsrc and rowsrc.count("lineLimit(1)") >= 4
    add("result-line-is-the-drawn-one", row_ok, "frames 19 and 20: the result line has the time alone at the right (no chevron, no pin, no clip) and ONE line of excerpt; found %s" % ("so" if row_ok else "a chevron, a pin or a multi-line excerpt"))
    ph_tint = "WhooshPalette.searchMark.color(scheme)" in rowsrc and "WhooshPalette.accent.color(scheme)" not in rowsrc
    add("mark-colour-is-the-looks", ph_tint, "the matched words take the accepted mock-up's marker (`--mark`, the design token WhooshPalette.searchMark), not the accent of the Mac's row; found %s" % ("the marker token" if ph_tint else "another colour"))
    frame_line = all(x in rowsrc for x in ("PhoneType.rowSender", "PhoneType.rowSubject", "PhoneType.rowPreview", "PhoneAccountMark(", "PhoneMetrics.rowTop", "PhoneMetrics.rowLineGap")) and "rowLeading" not in rowsrc
    add("result-line-has-the-frames-anatomy", frame_line, "the result line is built as the frame draws a mail line (dot, small mark, sender, time, subject, one excerpt line at the frame's type roles and 80.5 pt), not with a wide left margin of its own; found %s" % ("the frame's anatomy" if frame_line else "a line of its own"))
    sh = bare["Sheet"]
    sheet_ok = all(x in sh for x in ("sheetRadius", "grabberWidth", "nameField", "saveKey", "RoundedRectangle(cornerRadius: SearchPhoneMetrics.sheetRadius")) and "cardRadius" not in sh
    add("save-sheet-is-the-drawn-one", sheet_ok, "frame 22 inside (the container floats on four round corners by the lead's ruling): corners 30, the grabber, a 50 pt name field and a 52 pt Save key across it; found %s" % ("the sheet" if sheet_ok else "a floating card"))
    idle_look = all(x in bare["Idle"] for x in ("idleHeaderSide", "idleLineSide", "people: true")) and "PhoneMetrics.gutter" not in bare["Idle"]
    add("idle-list-keeps-the-boards-margins", idle_look, "frame 18 (kit.css `.sh` 30, `.rec` 18, `.ppl` 18): the idle list's headers and lines take the board's side margins, not the page gutter; found %s" % ("the board's" if idle_look else "the gutter"))
    hdr_src = bare["Results"]
    hdr_ok = "PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)" in hdr_src and 'overlay(alignment: .bottom) { Rectangle().fill(WhooshPalette.separator)' in hdr_src
    add("count-line-is-the-drawn-one", hdr_ok, "frames 19 to 21: the count line is 13 pt in the second ink with the board's hairline under it; found %s" % ("so" if hdr_ok else "the small light line with no hairline"))
    cnt = bare["Results"]
    cnt_ok = "countBlock" in cnt and ".padding(.top, PhoneMetrics.gutter)" not in cnt
    add("list-starts-at-the-boards-top", cnt_ok, "frames 18 to 21: the list's first line stands where the board draws it (the count line's block of 62 pt, no extra gutter above the first header); found %s" % ("so" if cnt_ok else "a gutter above or a taller count line"))
    idl = bare["Idle"]
    n_ok = "folderCount(f.id)" in idl and "smart_folder/" in bare["Save"] and "count" in bare["Save"]
    add("folder-line-shows-its-count", n_ok, "frame 18: a smart folder's line carries the core's own count at the right (`smart_folder/<id>/count`, the figure the Mac reads), 13 pt in the third ink; found %s" % ("the count" if n_ok else "no count"))
    sign_ok = "idleSignBox" in idl and "weight: .medium" in idl
    add("line-signs-are-the-boards", sign_ok, "frame 18 (kit.css `.rec svg`): a 19 box holding a thin sign of about 13 pt in the third ink with a firm stroke; found %s" % ("so" if sign_ok else "a large light sign"))
    cell_ok = "frame(width: PhoneMetrics.personMarkPeople)" in idl and "truncationMode(.tail)" in idl
    add("people-cells-have-one-width", cell_ok, "frame 18: every people cell is as wide as its circle (46), the first name cut to it, so the circles stand 62 apart; found %s" % ("so" if cell_ok else "cells as wide as their names"))
    pitch_ok = "idleLineText" in idl and "idleLineVertical" in idl
    add("idle-line-pitch-is-43", pitch_ok, "frame 18: a line is 11 + 20.8 + 11 + the hairline = 43 pt, not 44.5; found %s" % ("a fixed text height" if pitch_ok else "the body's own line height"))
    blk = re.search(r"static let countBlock: CGFloat = ([0-9.]+)", bare["Row"])
    blk_ok = bool(blk) and abs(float(blk.group(1)) - 43.5) < 0.01
    add("count-block-is-43-5", blk_ok, "frames 19 to 21 measured at local8: the count line's block is 43.5 pt, so its words stand at 104 and the first result starts at 80.5; found %s" % (blk.group(1) if blk else "none"))
    every_ok = "model.filters.accountId != nil" in bare["Divider"] and "filters.accountId != nil" in bare["Words"]
    add("every-account-key-needs-one-account", every_ok, "frame 21: the key 'Search every account' and its sentence belong to a search limited to one account (SearchPhoneDivider.swift: `model.filters.accountId != nil`; SearchPhoneWords.swift noMatchLine); with every account searched there is nothing to widen; found %s" % ("the condition" if every_ok else "no condition"))
    scrim_ok = "ignoresSafeArea" not in bare["Sheet"] and ".background { PhoneFrameDim(id: " in bare["Sheet"] and "SearchPhoneMetrics.scrim" not in bare["Sheet"]
    add("sheet-stays-above-the-keyboard", scrim_ok, "the save sheet's dim is the frame's one dim (PhoneFrameDim) laid as a background, so the sheet stands on the keyboard's top and Save is not behind the keys; found %s" % ("the frame's dim" if scrim_ok else "every region"))
    sk_ok = "containerRelativeFrame(.vertical" in bare["Results"]
    add("skeleton-fills-by-construction", sk_ok, "the skeleton is laid in the pane's whole height (containerRelativeFrame), so it reaches the list's bottom edge whatever the keyboard does; found %s" % ("so" if sk_ok else "a fixed height of six bars"))
    nm = bare["Divider"] + bare["Results"] + bare["More"] + bare["Row"]
    nm_ok = "{ room, _ in top(room) }" in bare["Divider"] and "SearchPhoneMetrics.noMatchTop" in bare["Divider"] and "noMatchLift" not in nm and "model.ownFoot" in bare["Divider"] and "noMatchTop" in nm and "noMatchArea" in nm and "!model.showsNoMatch, let divider" in bare["Results"] and "framed" in bare["More"] and "PhoneGround.trackFill" in bare["Divider"] and "saveKeyRadius" in bare["Divider"]
    nm_ok = nm_ok and "guard let t = s.dividerTitle, !s.showsNoMatch" in bare["Rows"]
    add("no-match-page-keeps-the-drawn-places", nm_ok, "frame 21: a fixed block (154.5 under the count line, no lift constant), the key 52 high on the grouped ground with the accent's words, the closed line 47 high between two hairlines, no caption over it; found %s" % ("so" if nm_ok else "the centred share, a pill or the caption"))
    dv = bare["Divider"]
    anchor_ok = dv.count("iphone-search.everywhere.box") == 1 and dv.index("iphone-search.everywhere.box") < dv.index(".buttonStyle(PressStyle()).padding(.horizontal, SearchPhoneMetrics.sheetSide)")
    add("key-box-is-the-shapes", anchor_ok, "the measuring id of 'Search every account' sits on the grey shape (inside the label, 358 wide), never on the padded row (402 wide, x 0); found %s" % ("on the shape" if anchor_ok else "on the row"))
    ttl_ok = "PhoneType.emptyTitle" in bare["Divider"] and "emptyTitle" not in bare["Row"] and "size: 22" not in bare["Row"] and "noMatchTitleDrop" not in (bare["Divider"] + bare["Row"]) and "PhoneType.title3).foregroundStyle(WhooshPalette.label)" not in bare["Divider"]
    add("no-match-title-is-22-bold", ttl_ok, "frame 21 (kit.css `.empty b`: 700 22px/1.2): the title 'No match' takes the kit's role PhoneType.emptyTitle (22 bold on 1.2), the part defines none of its own and does not use the 20 pt title3; found %s" % ("the kit's role" if ttl_ok else "title3"))
    fit_ok = "{ room, _ in top(room) }" in bare["Divider"] and "@State" not in bare["Divider"] and "onGeometryChange" not in bare["Divider"] and "noMatchBlock" in bare["Divider"] and not re.search(r"\b(466|382|374|678)\b", bare["Divider"])
    add("no-match-block-fits-the-room", fit_ok, "the no-match block reads the room the list gets (its own height) and, when the drawn block does not fit, keeps its order and sizes and shrinks its top gap; no device size is typed; found %s" % ("so" if fit_ok else "a fixed place"))
    # the device's closed Duo, keyboard up (builds 4bb27f9d3, 09eb2d10f, 831090e10): the list's box is y 0 to 208 and the chips line starts at 208, so the room the
    # scroll view gives (containerRelativeFrame) already ends above the chips strip (the bar's inset, under the list). The rule took the strip from it a second time
    # (room 208 read as 156): the area fell to its floor and the closed line stood at 186 to 233, across the chips (no-match-block-is-the-drawn-one RED)
    fits_src = re.search(r"func dropsSign\(_ room: CGFloat\) -> Bool \{(.*?)\n    \}", bare["Divider"], re.S)
    area_src = re.search(r"func area\(_ room: CGFloat\) -> CGFloat \{(.*?)\n    \}", bare["Divider"], re.S)
    twice = [m.group(0)[:40] for m in (fits_src, area_src) if m and re.search(r"room\s*-\s*(?:stripTake|model\.ownFoot|SearchPhoneMetrics\.stripRoom)", m.group(1))]
    once_ok = bool(fits_src and area_src) and not twice
    add("no-match-room-is-the-lists-own", once_ok, "the no-match block's room is the scroll view's own height, which already ends at the chips' top (the strip is the bar's inset under the list), so neither dropsSign nor area takes the strip from it again (the board's shorter block with the chips shown stays in fullArea); found %s" % ("the room taken once" if once_ok else ("the strip taken twice in %r" % twice if twice else "no dropsSign or area rule")))
    cover_ok = "s.fieldFocus($0)" in bare["Keys"] and "coveredAt = Date()" in bare["Suggest"] and "coverGraceSeconds" in bare["Acts"]
    add("sheet-focus-loss-is-not-the-owners", cover_ok, "a focus the frame's field loses while the composer covers the search does not put the model's keyboard down (round local42: Cancel '' and the foot in its keyboard-down form after the composer closed); found %s" % ("the cover guard" if cover_ok else "every loss counted"))
    idle_clear = "padding(.bottom, PhoneMetrics.edgeFade)" in bare["Idle"]
    add("idle-list-clears-the-fade", idle_clear, "the idle list's last line (the people) scrolls clear of the frame's fade above the raised field; found %s" % ("a bottom room of the fade's height" if idle_clear else "no room under the last line"))
    add("sheet-is-drawn-in-place", not sheets and "SearchPhoneSaveSheet(model: model)" in bare["Screen"], "the save sheet is drawn in place over the screen, never a presentation of its own; found %s" % (sheets[:2] or "nothing"))
    grow = [k for k in ("Acts", "Search", "Model", "Parts", "Rows") if "filters.extra.append" in bare[k] or "extra.append" in bare[k]]
    add("pill-only-from-a-tapped-offer", not grow and "filters.extra.append" in bare["Suggest"] and "chooseSuggestion" in bare["Suggest"],
        "a pill is made in one place, a tapped offer (SPEC A142); typing and searching never make one; found elsewhere: %s" % (grow or "nowhere"))
    sized = re.findall(r"\b(?:466|678|951|669|469|402|874)\b", allcode)
    add("no-duo-size-typed", not sized, "no device or Duo size is typed in this part's code; found %s" % (sized[:2] or "none"))
    hand = re.findall(r"Color\(red|Color\.(?:red|blue|green|black|white|gray|orange)\b|0x[0-9A-Fa-f]{6}|#colorLiteral|UIColor\(red", allcode)
    add("colours-are-tokens", not hand, "every colour comes from the design tokens (WhooshPalette, PhoneGround); found %s" % (hand[:2] or "none"))
    back_case(t, add)
    result_tap_case(t, add)
    typed_watch_case(t, add)
    search_fast_case(t, add)
    model_arrives_case(t, add)
    return rows


def outside(text, anchor):
    """`text` with the closure that follows each `anchor` taken out (what runs on the main thread around a job's work)."""
    out = text
    while anchor in out:
        b = body_of(out, anchor)
        if not b:
            break
        i = out.find(anchor)
        out = out[:i] + out[out.find(b, i) + len(b):]
    return out


def search_fast_case(t, add):
    """UNIT Q1 (the lead's order of 27 Nov 11:0x; the owner; his phone while typing: eleven main-thread passes of
    101 to 205 ms): a letter reads no store and no disk on the main thread, an answer's build runs in one background job (a newer letter or answer
    drops an older build), the open draws what is kept and reads after its first frame, the facts and one ui.log line per query at rest, and the
    job is covered by the test copy's delay and the socket's one wait. Red first on 11f8d979b."""
    acts, se, sug, mo, sv, rows_ = (strip_comments(t.get(k, "")) for k in ("Acts", "Search", "Suggest", "Model", "Save", "Rows"))
    job, fr = strip_comments(t.get("job", "")), strip_comments(t.get("firstrows", ""))
    typed = body_of(acts, "func typedChanged()") or ""
    ref = body_of(se, "func refresh()") or ""
    ref_main = ref.replace("app.core.run(command: .search(query: words))", "")
    sug_main = outside(sug, 'SearchPhoneJob.ask("offers")')
    letter = ("core." not in typed and "SearchPhoneJob.letter()" in typed and ".core." not in ref_main
              and "if SearchPhoneJob.modelThere { SearchQueryVector.typed(" in ref and ref.count("SearchQueryVector.typed(") == 1
              and "core: app.core" not in sug_main and ".core." not in sug_main and 'SearchPhoneJob.ask("offers")' in sug
              and "MeaningSearch.queryEncoder" in (body_of(job, "static func lookForModel()") or ""))
    add("letter-reads-no-store", letter, "a letter's turn reads no store and no disk: the offers' reads in the job, the model's files looked for off the main thread"
        if letter else "a store or disk read in a letter's turn")
    build = body_of(se, "func build()") or ""
    make = body_of(se, "nonisolated static func make(") or ""
    off = ('SearchPhoneJob.ask("build")' in build and not any(x in outside(build, 'SearchPhoneJob.ask("build")') for x in ("fromHits", "rowsForMessages", "core.", "corpus.map"))
           and "SearchEngine.fromHits" in make and "core.rowsForMessages(" in make and "core.message(" in make)
    add("build-off-the-main-thread", off, "the hits' rows, the names, the corpus map and the loops run in the job; one landing" if off else "a build on the main thread")
    land = body_of(job, "static func landBuild(") or ""
    drop = ("guard built.gen == gen else { buildsDropped &+= 1; return }" in land and "gen &+= 1" in (body_of(job, "static func letter()") or "")
            and "gen &+= 1" in (body_of(job, "static func answered()") or "") and "SearchPhoneJob.answered()" in (body_of(se, "func receive(") or ""))
    add("older-build-dropped", drop, "a build asked before a newer letter or answer is dropped when it lands" if drop else "an older build lands over a newer one")
    op = body_of(mo, "public func open()") or ""
    opened = ("SearchPhoneJob.openReads(self)" in op and not any(x in op for x in ("app.core.", "everyRow(", "loadIdle()", "reloadRecents()")))
    add("open-reads-after-first-frame", opened, "the open keeps the last corpus and asks the job for the rest" if opened else "a store read before the search's first frame")
    facts = (all('"%s": ' % k in job for k in ("letter_n", "answer_ms", "built_ms", "first_results_ms", "hits", "rows_read", "names_read", "first_id", "builds_dropped"))
             and "row.merge(SearchPhoneJob.facts)" in rows_
             and 'PhoneActLog.searchRest("ui: search letters=\\(letterN) first=\\(firstResultsMs) build=\\(builtMs) hits=\\(hits) matches=\\(c.matched) related=\\(c.related) model=\\(modelWord) stage=' in job
             and "typed" not in (body_of(job, "private static func logAtRest(") or "x typed"))
    add("search-facts-served", facts, "stamps and counts on rows iphone-search.state, one ui.log line per query at rest, no text" if facts else "a fact or the line missing")
    test = ("PhoneRigDelay.wait()" in (body_of(job, "private static func next()") or "") and "func setSearch(busy b: Bool)" in fr
            and "while busy || searchBusy {" in fr and "PhoneJobIdle.shared.setSearch(busy: true)" in job)
    add("search-job-held-and-waited", test, "the test-only delay and the socket's one wait cover the search's job" if test else "a verb may read a search still building")


def ios_of(text):
    """The `#if os(iOS)` branches of a text (up to their #else or #endif)."""
    return "\n".join(re.findall(r"#if os\(iOS\)\n(.*?)(?:#else|#endif)", text or "", re.S))


def model_arrives_case(t, add):
    """UNIT M1 (the lead's order of 27 Nov 11:3x; the owner; his phone: a part of 916.6 MB of 1,489 MB since 24 Nov,
    no marker, every launch "not downloaded", the search "0 related"): on the phone a download the owner did not cancel continues by itself (marker kept,
    a part adopted, spaced tries at the launch, the foreground and the network's return, on Wi-Fi only by itself), the failure's sentence kept, and
    the search never says "0 related" for a meaning search that did not run. Red first on b9bd5caf9."""
    ms, mp = strip_comments(t.get("mstore", "")), strip_comments(t.get("mphone", ""))
    se, pa, sv, wo, job = (strip_comments(t.get(k, "")) for k in ("Search", "Parts", "Save", "Words", "job"))
    ios = ios_of(ms)
    run = body_of(ms, "private func run() async -> MeaningModelState") or ""
    kept = ("if cancelled || ModelDisk.isReady(spec, in: directory) { markWanted(false) }" in ios_of(run)
            and "UIApplication.willEnterForegroundNotification" in mp and "pathUpdateHandler" in mp and "[5, 30, 300]" in mp
            and "MeaningModelPhone.shared.start(self)" in ios_of(body_of(ms, "public func resumeIfInterrupted()") or ""))
    add("model-download-continues", kept, "the marker stays after a failure or a stop; the launch, the foreground and the network continue it, tries spaced"
        if kept else "a download that stopped is never continued")
    adopt = body_of(ms, "func adoptPart()") or ""
    part = ('.part' in adopt and "cancelRecord" in adopt and "markWanted(true)" in adopt and "adoptPart()" in (body_of(ms, "public func continueIfWanted(") or "")
            and "recordCancel(true)" in ios_of(body_of(ms, "public func cancel()") or ""))
    add("model-part-is-wanted", part, "a part with no marker and no recorded Cancel counts as wanted; a Cancel is recorded" if part else "a part on disk is left as it is")
    cont = body_of(ms, "public func continueIfWanted(") or ""
    wifi = ("guard allowed else" in cont and "!p.isExpensive && !p.isConstrained" in mp and "continueIfWanted(allowed: cheap" in mp
            and "store.startInBackground()" not in mp)
    add("model-by-itself-on-wifi-only", wifi, "a try nobody tapped for starts only on a path neither expensive nor constrained" if wifi else "a try by itself on any network")
    keep = ("if let why = keptSentence() {" in ios_of(body_of(ms, "public func refresh() -> MeaningModelState") or "")
            and "keepSentence(why)" in ios_of(body_of(ms, "private func set(_ s: MeaningModelState)") or "") and "clearKept()" in ios_of(run))
    add("model-failure-kept", keep, "the failure's sentence is read again at the next launch, removed at the next try" if keep else "the failure's sentence is lost at a launch")
    cl = body_of(pa, "public var countLine: String") or ""
    key = '"The search model waits for Wi-Fi": {'
    entry = t.get("xcstrings", "")[t.get("xcstrings", "").find(key):][:2500] if key in t.get("xcstrings", "") else ""
    langs = all('"%s": {' % l in entry for l in ("da", "de", "en", "es", "fi", "fr", "it", "ja", "nb", "nl", "pl", "pt", "sv", "zh-Hans"))
    said = ("if let words = meaningNotRun { return" in cl and "meaningNotRun" in (body_of(wo, "static func noMatchLine(") or "")
            and 'Words.text("The search model waits for Wi-Fi")' in sv and "SearchResultsList.indexLine(" in (body_of(sv, "var meaningNotRun: String?") or "") and langs)
    add("search-says-the-models-state", said, "the count line and the No match sentence say the model's or the index's state; the new sentence in 14 languages"
        if said else "the search can print 0 related for a meaning search that did not run")
    facts = (all('"%s": ' % k in mp for k in ("model_state", "model_got", "model_total", "model_wanted", "model_tries", "model_path"))
             and "f.merge(MeaningModelPhone.shared.facts)" in job
             and 'ui: model try=\\(n) got=\\(got) of=\\(of) end=\\(end) path=\\(word)' in mp)
    add("model-facts-served", facts, "the model's facts on rows iphone-search.state and one ui.log line per try's end" if facts else "a fact or the try's line missing")


def typed_watch_case(t, add):
    """UNIT K2 (the lead, 27 Nov; queue 79 run 4 on 42dff1a04: the search had not run for the typed text when the wait for Save ended): the
    model watches AppModel.typed itself while the search is active (SearchTypedWatch: armed at the open, re-armed at each change, the call on
    the next turn, ended at the close), so no view's update is needed; the facts text_unseen, typed_changes, searches_run are served,
    text_unseen computed before the row's settle. Red first on 42dff1a04 (the view's line only)."""
    se, mo, bar, rows_ = (strip_comments(t.get(k, "")) for k in ("Search", "Model", "Bar", "Rows"))
    watch = se[se.find("enum SearchTypedWatch"):]
    needs = {"the model watches the text": "withObservationTracking { _ = s.app.typed } onChange: {" in watch and "DispatchQueue.main.async" in watch,
             "re-armed at each change": "SearchPhoneModel.shared.typedChanged(); arm()" in watch and "if g == gen, SearchPhoneModel.shared.active" in watch,
             "armed at the open, ended at the close": "SearchPhoneKeys.hand(); SearchTypedWatch.arm()" in mo and 'SearchPhoneKeys.hand("close"); SearchTypedWatch.end()' in mo,
             "no view's update needed": ".onChange(of: app.typed)" not in bar,
             "the facts before the settle": "let unseen = s.text != s.seenText || s.dirty; s.settle()" in rows_
                 and 'row["text_unseen"] = unseen' in rows_ and 'row["typed_changes"] = SearchTypedWatch.typedChanges' in rows_
                 and 'row["searches_run"] = SearchTypedWatch.searchesRun' in rows_,
             "the counts written": "SearchTypedWatch.searchesRun &+= 1" in se and "SearchTypedWatch.typedChanges &+= 1" in strip_comments(t.get("Acts", ""))}
    missing = sorted(k for k, v in needs.items() if not v)
    add("search-watches-typed-text", not missing, "the search learns of typed text with no view's update (SearchPhoneSearch.swift, SearchPhoneModel.swift, SearchPhoneRows.swift); missing %s"
        % (missing or "none"))


def result_tap_case(t, add):
    """UNIT SB2 (the lead, 26 Nov; s278 on ec47939e9: a sideways swipe ending on a result opened its mail): the result's line opens only for a
    touch that did not travel beyond the tap's slack (SearchResultTouch.travelled, asked at the action); the press look, the identifier and the
    door stay; the counts are served. Red first on ec47939e9 (the bare button)."""
    res, rows_ = strip_comments(t.get("Results", "")), strip_comments(t.get("Rows", ""))
    needs = {"the open asks the touch's travel": "Button { if SearchResultTouch.travelled() { SearchResultTouch.dropped &+= 1 } else { SearchResultTouch.taps &+= 1; model.openResult(i) } } label: {" in res
                 and "Button { model.openResult(i) }" not in res,
             "the look, the id and the watch": ".buttonStyle(SearchRowPressStyle())" in res and '.accessibilityIdentifier("iphone-search.results.\\(i)")' in res
                 and "SearchResultTouch.install()" in res,
             "the watch takes nothing": "cancelsTouchesInView = false" in rows_ and "state = .failed" in rows_ and "static let slack: CGFloat = 10" in rows_
                 and "travel > slack" in rows_,
             "the door opens itself": 'c["iphone-search.results.\\(i)"] = { _ in s.openResult(i) }' in strip_comments(t.get("Feature", "")),
             "served": 'row["result_taps"] = SearchResultTouch.taps' in rows_ and 'row["result_touches_dropped"] = SearchResultTouch.dropped' in rows_}
    missing = sorted(k for k, v in needs.items() if not v)
    add("result-opens-only-on-a-tap", not missing, "a result opens only for a touch that did not travel (SearchPhoneResults.swift, SearchPhoneRows.swift); missing %s"
        % (missing or "none"))


def back_case(t, add):
    """UNIT SB1 (the lead's design, 26 Nov): the search's in-place back follows the finger. PhoneInPlaceBack's drag has a change handler that
    writes the layer's offset (PhoneSearchBack.follow); the search's drawn layer reads it through its own wrapper (PhoneSearchBackLayer, the
    inbox's overlay); the release line and the Back are today's; no other body reads the offset (the inbox screen, this part's files); the
    record is served on `rows iphone-search.back`. Red first on c143dec80 (the drag acts only when the finger lifts)."""
    bs = strip_comments(t.get("backswipe", ""))
    pib = bs[bs.find("private struct PhoneInPlaceBack"):]
    sb = strip_comments(t.get("searchback", ""))
    inbox = strip_comments(t.get("inboxscreen", ""))
    part = "\n".join(strip_comments(v) for k, v in t.items() if k in FILES)
    needs = {"the change writes the offset": ".onChanged { v in" in pib and "PhoneSearchBack.shared.follow(" in pib,
             "the release is today's": ".onEnded { v in" in pib and "max(moved, thrown) > box.width / 4" in pib and "PhoneRouter.shared.send(.back)" in pib,
             "a touch taken away returns it": "@GestureState private var fingerDown" in pib and "PhoneSearchBack.shared.takenAway(" in pib,
             "the layer reads it in its own wrapper": "struct PhoneSearchBackLayer" in sb and ".offset(x: back.x)" in sb,
             "the search's layer takes the wrapper": "PhoneSearchBackLayer { SearchPhoneScreen(covered: !onTop) }" in inbox,
             "no other body reads it": "PhoneSearchBack.shared.x" not in inbox and "PhoneSearchBack" not in part.replace("PhoneSearchBack.row", "")
                 and "PhoneSearchBack.shared.x" not in pib,
             "served": '"iphone-search.back": { _ in [PhoneSearchBack.row] }' in strip_comments(t.get("Rows", "")),
             # RULING SB1.6 (round 1): the layer moves from its place: the offset is the translation toward the back LESS the first change's
             # (the drag's minimum distance), kept for the drag; the release reads the drag's own translation (the quarter line, unchanged)
             "no jump at the first move": "firstDx = " in pib and "max(0, moved - firstDx)" in pib and '"first_dx":' in sb
                 and "let moved = rtl ? -v.translation.width : v.translation.width" in pib[pib.find(".onEnded { v in"):]}
    missing = sorted(k for k, v in needs.items() if not v)
    add("back-follows-the-finger", not missing, "the in-place back follows the finger (PhoneBackSwipe.swift, PhoneSearchBack.swift, InboxPhoneScreen.swift); missing %s"
        % (missing or "none"))


# ---------------------------------------------------------------- the live driver: the socket
class Socket:
    def __init__(self):
        d = os.environ.get("WHOOSH_SOCKET_DIR", "")
        self.path = os.path.join(d, "whoosh.sock")
        self.s, self.buf = None, b""
        self.tapped = set()
        self.refused = []

    def raw(self, verb, *args):
        if self.s is None:
            if not os.path.exists(self.path):
                raise RuntimeError("no socket at %s (the iPhone app is not running)" % self.path)
            self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.s.settimeout(5)
            self.s.connect(self.path)
        self.s.sendall((json.dumps({"verb": verb, "args": [str(a) for a in args]}) + "\n").encode())
        while b"\n" not in self.buf:
            chunk = self.s.recv(65536)
            if not chunk:
                raise RuntimeError("socket closed")
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return json.loads(line.decode())

    def rows(self, ax):
        r = self.raw("rows", ax)
        if r.get("ok") is not True:
            raise RuntimeError("rows %s: %s" % (ax, r.get("error", r)))
        return r.get("rows", [])

    def row(self, ax):
        rs = self.rows(ax)
        if len(rs) != 1:
            raise RuntimeError("rows %s: %d rows, one expected" % (ax, len(rs)))
        return rs[0]

    def click(self, ax):
        r = self.raw("click", ax)
        if r.get("ok") is not True:
            raise RuntimeError("click %s: %s" % (ax, r.get("error", r)))
        self.tapped.add(ax)

    def tap(self, ax):
        """A click whose refusal is a finding (the control is not wired), not the end of the run."""
        try:
            self.click(ax)
            return True
        except RuntimeError as e:
            self.refused.append(str(e))
            return False

    def type(self, text):
        r = self.raw("type", text)
        if r.get("ok") is not True:
            raise RuntimeError("type: %s" % r.get("error", r))

    def uistate(self):
        r = self.raw("uistate")
        return r.get("state", {})

    def core(self, path):
        return self.raw("core", "state", path).get("value")

    def corpus(self, path):
        r = self.raw("fixture", "corpus", path)
        if r.get("ok") is not True:
            raise RuntimeError("fixture corpus: %s" % r.get("error", r))

    def measure(self, ax):
        """`measure <ax>`: {ms} for an interaction, {frame} for a view. A refusal is a RuntimeError the case records as NOT JUDGED."""
        r = self.raw("measure", ax)
        if r.get("ok") is not True:
            raise RuntimeError("measure %s: %s" % (ax, r.get("error", r)))
        return r

    def settle(self):
        time.sleep(0.3)


# ---------------------------------------------------------------- the Mac journey's steps, one row each (journeys/J2.py)
# Every check call of the Mac journey's steps J2.1, J2.2, J2.3, J2.8, J2.4 and J2.5 (`s.expect`, `expect_le`, `expect_ctx`, `same`, `lt`, `_record`)
# is a key here, with what the phone does with it:
#   same         the phone case checks the same fixture value (the Mac literal and the phone literal are both quoted and both are in the code)
#   substituted  the phone repeats the step on its own control or reading (the reason says how the value differs)
#   not-driven   the phone has the thing but no live case reads it yet (named, so it is not hidden; it is not a pass of that step)
#   excluded     the phone has no such thing (the reason says why)
# A Mac step with no row, a row whose Mac step is gone or whose Mac literal moved, a phone case or literal that is not in cases(), or a row
# with no reason: each is a red row. Mac literals are read from the journey's own text, phone literals from cases() in this file.
MAC_JOURNEY = os.path.join(ROOT, "journeys", "J2.py")
MAC_STEPS = ["J2.1", "J2.2", "J2.3", "J2.8", "J2.4", "J2.5"]
# (Mac step/check, kind, phone case or None, Mac literal, phone literal, reason)
STEP_ROWS = [
    ("J2.1/dropdown-first-row-is-search-all-mail", "excluded", "results-while-typing", '"search"', "no Return pressed", "the Mac dropdown under the bar has no phone twin: the phone lists results as the words are typed"),
    ("J2.1/dropdown-subject-and-attachment-rows", "excluded", "filters-listed", '"attachment"', '"attachment"', "the Mac dropdown rows have no phone twin; the phone offers its Attachment filter as a chip under the field"),
    ("J2.1/first-screen-ms", "excluded", None, "SEARCH_FIRST_SCREEN_MS", None, "Mac only: the interaction probe arms its commit observer and display link on macOS alone (Sources/App/InteractionProbe.swift arm, #if os(macOS)), so the phone serves no mac-main.interaction measure and has no measure id of its own; phone round 6 could not judge it"),
    ("J2.1/skeleton-rows-on-the-same-frame", "substituted", "skeleton-on-the-same-frame", '"loading"', '"loading"', "the Mac reads (loading, launched); the phone reads (loading, state searching) while its own hold keeps the answer back"),
    ("J2.1/skeleton-rows-fill-the-pane", "substituted", "skeleton-fills-the-pane", "LIST_ROW_PX", 'const("LIST_ROW_PX")', "both measure the skeleton's frame against the list's and LIST_ROW_PX; the phone's ids are iphone-search.skeleton and iphone-search.list"),
    ("J2.1/skeleton-gives-way-to-results", "substituted", "results-while-typing", '"loading"', '"results"', "the Mac reads the skeleton's loading flag; the phone reads the state 'results' once its rows have landed"),
    ("J2.1/record1-in-first-screen", "same", "row-names-its-account", 'EXP["record1_thread"]', 'EXP["record1_thread"]', "record 1's thread is in the results"),
    ("J2.1/meaning-match-without-shared-words", "same", "meaning-and-words-found", 'EXP["meaning_query_semantic_only_thread"]', 'EXP["meaning_query_semantic_only_thread"]', "the meaning-only thread is found"),
    ("J2.1/grouped-by-thread", "same", "grouped-by-thread", 'EXP["thread_with_several_matches"]', 'EXP["thread_with_several_matches"]', "each thread is listed once, record 1's thread among them"),
    ("J2.1/results-divider-follows-the-stage", "substituted", "count-line-and-no-footer", "divider_follows_stage", 'EXP["result_sections"]', "the Mac judges one divider by stage; the accepted phone drawing (screen 20) has no 'Top results' or 'All results' title, so the case names the fixture's titles only to say they are not drawn (the divider itself is `related-line-above-related-mail`)"),
    ("J2.1/results-header-counts-exact-and-close", "substituted", "count-line-and-no-footer", "header_counts", "count_line", "the Mac header reads 'N matches, M close in meaning'; the phone's count line reads 'N matches · M related' (screen 20)"),
    ("J2.1/results-footer-line", "substituted", "count-line-and-no-footer", 'EXP["results_footer"]', 'EXP["results_footer"]', "the Mac list ends with the footer sentence; the accepted phone drawing ends with the closed line and the index line, so the case names the sentence only to say it is not drawn"),
    ("J2.1/matched-words-tinted", "same", "matched-words-marked", 'WORDS_TINT', 'WORDS_TINT', "the tinted words per thread, on the words query (item 3bb3d817)"),
    ("J2.1/meaning-only-row-tints-nothing", "same", "meaning-only-row-tints-nothing", "[[]]", "[[]]", "the meaning-only thread's row marks no word"),
    ("J2.1/paperclip-only-where-the-match-is-in-the-attachment", "same", "paperclip-only-where-the-match-is-in-the-attachment", 'EXP["record1_attachment"]', 'EXP["record1_attachment"]', "the row names its attachment only where the match is in it"),
    ("J2.1/account-colour-per-result", "substituted", "row-names-its-account", "colour", "account_name", "the Mac reads the account colour; the phone reads the account name each row carries"),
    ("J2.1/history-written", "substituted", "recent-searches-listed", "search/recent", 'rec[0]["text"] == QUERY', "the Mac reads the core's recent list; the phone reads its own recent rows"),
    ("J2.2/typed-from-makes-no-pill", "substituted", "typed-from-makes-no-pill", "kinds(s)", 'EXP["people_query"]', "the Mac reads the pills of its bar, the phone the pills of its field; both are none after the words are typed"),
    ("J2.2/people-rows-list-both-addresses", "substituted", "picker-opens", "people_addresses", "filter.menu", "the Mac lists the People rows in its dropdown; the phone lists the senders in its sender picker"),
    ("J2.2/dropdown-groups-people-filters-recent-in-order", "substituted", "filters-listed", '"recent"', '["account", "sender", "date", "attachment"]', "the Mac orders its dropdown groups; the phone orders its four filter chips"),
    ("J2.2/people-rows-show-name-and-address", "substituted", "picker-opens", "people_chip_value", "SENDER", "the Mac row shows name and address; the phone's picker line is checked for the name only"),
    ("J2.2/tab-adds-the-person-as-a-chip", "substituted", "offer-tap-makes-a-pill", '"from"', '"From " + SENDER', "the Mac adds the pill with Tab on a People row; the phone adds it by tapping the offer above the field (SPEC A142)"),
    ("J2.2/list-narrows-on-the-chip-without-enter", "substituted", "sender-narrows", "res(s)", "len(got) < len(base)", "both narrow the list at once, no Return"),
    ("J2.2/filter-chips", "substituted", "filters-combine", 'EXP["filter_chip_kinds"]', 'EXP["filter_result_threads_with_meaning_words"]', "the Mac names the chip kinds; the phone checks the threads left by the three chips together"),
    ("J2.2/list-narrows", "substituted", "date-narrows", "BY_ADDR_NARROWED", "Before June", "both narrow on the date chip"),
    ("J2.2/chip-removable", "substituted", "clear-restores", "remove_id", "filter.sender.clear", "both take the chip off by its own control"),
    ("J2.2/chip-removal-widens", "substituted", "clear-restores", "BY_ADDR_NO_BEFORE", "base", "both bring the list back after the chip goes"),
    ("J2.3/bar-shows-only-the-exact-query", "same", "field-shows-only-the-exact-query", 'EXP["exact_query"]', 'EXP["exact_query"]', "the field holds only the exact query"),
    ("J2.3/exact-message-ranks-first", "same", "exact-figure-first", 'EXP["exact_first_message"]', 'EXP["exact_first_message"]', "the quoted figure ranks its message first"),
    ("J2.3/exact-message-is-listed-before-the-divider", "substituted", "exact-figure-first", "matched_in", "got[0]", "the Mac reads where the first row sits; the phone reads that the exact message is the first row"),
    ("J2.3/figure-highlighted", "substituted", "figure-highlighted", "0.84 EUR", '"0.84"', "the Mac reads the figure as one highlight; the phone marks its words (0.84, EUR) one by one"),
    ("J2.3/only-the-exact-figure-highlighted", "substituted", "exact-figure-first", 'EXP["exact_matching_messages"]', 'EXP["exact_must_not_match"]', "the Mac lists the messages that carry the figure; the phone lists that none of the near figures is a result"),
    ("J2.8/bar-holds-exactly-the-query", "same", "photo-query-in-the-field", 'EXP["photo_query"]', 'EXP["photo_query"]', "the field holds exactly the photo query"),
    ("J2.8/photo-message-ranks-first", "same", "photo-message-ranks-first", 'EXP["photo_message"]', 'EXP["photo_message"]', "the message with the photo is first"),
    ("J2.8/photo-attachment-named-in-the-row", "same", "photo-attachment-named-in-the-row", 'EXP["photo_attachment"]', 'EXP["photo_attachment"]', "the row names the photo attachment, found in the attachment"),
    ("J2.8/photo-found-by-what-it-shows", "same", "photo-found-by-what-it-shows", "attachment-content", "attachment-content", "found by what the photo shows"),
    ("J2.8/not-downloaded-row-says-so", "same", "not-downloaded-row-says-so", 'EXP["not_downloaded_note"]', 'EXP["not_downloaded_note"]', "the row says the file is not downloaded"),
    ("J2.8/unreadable-kind-searched-by-name-and-says-so", "same", "unreadable-kind-searched-by-name-and-says-so", "attachment-name", "attachment-name", "found by name only and says so"),
    ("J2.4/one-interaction-budget-ms", "excluded", None, "INTERACTION_COMMIT_MS", None, "Mac only: the interaction probe arms its commit observer and display link on macOS alone (Sources/App/InteractionProbe.swift arm, #if os(macOS)), so the phone serves no mac-main.interaction measure and has no measure id of its own; phone round 6 could not judge it"),
    ("J2.4/thread-subject", "substituted", "opens-a-result", 'EXP["record1_message"]', 'EXP["record1_thread"]', "the Mac reads the reader's subject row; the phone reads that its thread overlay opened the tapped result"),
    ("J2.4/marked-read", "same", "open-marks-read", "/read", "/read", "the core says the opened message is read"),
    ("J2.4/attachment-shown", "substituted", "open-shows-the-attachment", "reader.attachments", "iphone-thread.attachments", "the Mac reads its reader's attachment rows, the phone its thread screen's"),
    ("J2.4/file-on-desktop", "excluded", None, "desktop/files", None, "dragging an attachment out to the desktop is a Mac gesture; the phone has no desktop"),
    ("J2.5/folder-in-sidebar", "substituted", "save-keeps-the-search", "smart-folders", 'sv["saved"]', "the Mac lists the folder in its sidebar; the phone has no sidebar, its save card says the saved name"),
    ("J2.5/folder-lists-same-threads", "same", "save-keeps-the-search", 'EXP["smart_folder_threads_after_save"]', 'EXP["smart_folder_threads_after_save"]', "the saved folder lists the same threads"),
    ("J2.5/smart-folder-in-core", "substituted", "save-keeps-the-search", '"rule"', "/rule", "both read the saved folder's rule in the core; the Mac through its helper, the phone at smart_folder/<id>/rule"),
    ("J2.5/duplicate-name-refused", "substituted", "save-refuses-a-taken-name", "exists already", '"exist"', "a second folder of the same name is refused in words; the phone matches the stem 'exist', the Mac the sentence 'exists already'"),
]
# the journey's check calls: the harness's own (`s.expect`, `s.expect_le`, `s._record`) and J2.py's helpers that record a check (`expect_ctx`, `same`, `lt`,
# and `le`, the at-most budget that prints the phases since hid-search round 16: phone round 9 read J2.4/one-interaction-budget-ms as gone)
_CALL = re.compile(r'(?:\bs\.expect_le\(|\bs\.expect\(|\bs\._record\(|\bexpect_ctx\(s, |\bsame\(s, |\blt\(s, |\ble\(s, )"([a-z0-9][a-z0-9-]*)"')


def mac_steps(text):
    """{'J2.1/name': the text of that call up to the next call} for the steps of MAC_STEPS."""
    out = {}
    for step in MAC_STEPS:
        i = text.index('j.step("%s"' % step)
        j = text.find('j.step("', i + 1)
        k = text.find("# MUTANTS", i)
        end = min(x for x in (j, k, len(text)) if x > i)
        sec = text[i:end]
        hits = list(_CALL.finditer(sec))
        for n, m in enumerate(hits):
            out["%s/%s" % (step, m.group(1))] = sec[m.start(): hits[n + 1].start() if n + 1 < len(hits) else len(sec)]
    return out


def phone_case_text(name):
    """The code that judges one phone case: from the add before it to the add after it."""
    src = inspect.getsource(cases)
    parts = re.split(r"(?m)^    (?=add\()", src)
    for n, part in enumerate(parts):
        if part.startswith('add("%s"' % name):
            return (parts[n - 1] if n else "") + part + (parts[n + 1] if n + 1 < len(parts) else "")
    return None


def judge_steps(text):
    """[(row name, ok, why)]: one row per Mac step call of the journey and one per table row without one."""
    mac = mac_steps(text)
    table = {r[0]: r for r in STEP_ROWS}
    rows = []
    for key, seg in mac.items():
        r = table.get(key)
        if r is None:
            rows.append(("step %s" % key, False, "the Mac journey step has no phone case and no named exclusion"))
            continue
        _k, kind, case, mac_lit, phone_lit, why = r
        if mac_lit not in seg:
            rows.append(("step %s" % key, False, "the Mac step no longer holds %r" % mac_lit))
        elif len(why) < 25:
            rows.append(("step %s" % key, False, "a row needs its reason"))
        elif kind in ("same", "substituted") or case:
            code = phone_case_text(case) if case else None
            if code is None:
                rows.append(("step %s" % key, False, "phone case %s is not in cases()" % case))
            elif phone_lit not in code:
                rows.append(("step %s" % key, False, "phone case %s no longer holds %r" % (case, phone_lit)))
            elif kind == "same" and mac_lit != phone_lit:
                rows.append(("step %s" % key, False, "kind same needs the same literal on both sides: %r and %r" % (mac_lit, phone_lit)))
            else:
                rows.append(("step %s" % key, True, "%s -> %s: %s" % (kind, case, why)))
        else:
            rows.append(("step %s" % key, True, "%s, no phone case: %s" % (kind, why)))
    # a name the journey still declares in its MUTANTS block (one line per check it records) is not gone: the call that records it is one this table does
    # not read yet, said so, so the fix is the call pattern above and never the table row
    declared = set("%s/%s" % m for m in re.findall(r"^# (J2\.\d+)/([a-z0-9][a-z0-9-]*) \|", text, re.M))
    for key in table:
        if key not in mac:
            if key in declared:
                rows.append(("step %s" % key, False, "the Mac journey still declares this step, but records it through a call this table does not read (_CALL)"))
            else:
                rows.append(("step %s" % key, False, "the table row names a Mac step that is not in journeys/J2.py any more"))
    return rows


def journey_text(mutant=None):
    text = open(MAC_JOURNEY, encoding="utf-8").read()
    if mutant == "journey-gains-a-step":
        i = text.index('s = j.step("J2.3"')
        j = text.index("\n", i)
        text = text[: j + 1] + '    s.expect("exact-new-step", lambda: 1, 1)\n' + text[j + 1:]
    elif mutant == "journey-drops-a-step":   # the step's call and its mutant line both gone: a real mismatch with the table
        text = re.sub(r'(?m)^    le\(s, "one-interaction-budget-ms".*\n', "", text, count=1)
        text = re.sub(r"(?m)^# J2\.4/one-interaction-budget-ms \|.*\n", "", text, count=1)
    elif mutant == "journey-hides-a-step":   # recorded through a helper the table does not read: named as such, not as gone
        text = re.sub(r'(?m)^    le\(s, "one-interaction-budget-ms"', '    budget(s, "one-interaction-budget-ms"', text, count=1)
    elif mutant == "journey-moves-a-value":
        assert text.count('EXP["exact_first_message"]') > 1
        text = text.replace('"exact-message-ranks-first", lambda: until(lambda: res(s) and res(s)[0]["id"] == EXP["exact_first_message"]) and res(s)[0]["id"], EXP["exact_first_message"]',
                            '"exact-message-ranks-first", lambda: until(lambda: res(s) and res(s)[0]["id"] == EXP["exact_other"]) and res(s)[0]["id"], EXP["exact_other"]', 1)
    return text


JOURNEY_MUTANTS = {"journey-gains-a-step": "step J2.3/exact-new-step", "journey-moves-a-value": "step J2.3/exact-message-ranks-first",
                   "journey-drops-a-step": "step J2.4/one-interaction-budget-ms", "journey-hides-a-step": "step J2.4/one-interaction-budget-ms"}


# ---------------------------------------------------------------- the live cases, one driver interface (the socket or the stand-in)
BY_ID = {m["id"]: m for m in MSGS}
THREAD_OF = {m["id"]: m["thread"] for m in MSGS}


def norm(ax):
    """The control a tapped id stands for: any result, recent or sender index is the first of its kind."""
    ax = re.sub(r"^(iphone-search\.pill\.)extra\..*\.remove$", r"\1extra.remove", ax)
    return re.sub(r"^iphone-search\.", "", re.sub(r"^((?:iphone-search\.)?(?:results|recent|filter\.sender|suggest|commands|move|folder|person))\.\d+$", r"\1.0", ax))


def leave_composer(d):
    """Ruling M2.8 and M2.10: the new message's Cancel a person has on this arrangement (composer_doors): the column's key on a Duo (unit D4:
    the page's own Cancel is not registered there), else the page's. On a column the frame is read until it holds the new message's keys."""
    return d.tap(composer_doors.door_when_ready(d, "cancel", 3.0, time.time, time.sleep))   # unit CD1: the one shared function (its 3 s, as `until`)


def until(fn, secs=3.0):
    end = time.time() + secs
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.05)
    return fn()


HEAD_OF = {}
for _m in MSGS:
    if _m["thread"] not in HEAD_OF or _m["date"] > HEAD_OF[_m["thread"]]["date"]:
        HEAD_OF[_m["thread"]] = _m          # the mail a conversation's row stands for: its newest
PASSAGE_WORDS = ["iban", "warehouse", "estimator"]   # a word held by ONE mail of the corpus, in its body, in an attachment's name, in an earlier mail of a thread
LETTERS = SENDER.split()[0].lower()                  # the first letters of the sender the people chip names
DOMAIN = EXP["sender_address"].split("@")[1]         # the domain those letters start


def holder(word):
    """(the one mail whose body or attachment name holds the word, its conversation's head mail), read from the corpus."""
    hits = [m for m in MSGS if word in m["body"].lower() or any(word in a.lower() for a in m["attachments"])]
    assert len(hits) == 1, "%r must be held by one mail, got %r" % (word, [m["id"] for m in hits])
    return hits[0], HEAD_OF[hits[0]["thread"]]


def keys_case(d, add, state, res):
    """The keys follow the frame (docs/IPHONE-CONTRACT.md section 3): on the closed Duo, where the frame draws its column, Cancel, Filter and Save are the frame's
    keys and this screen draws none of its own; on a phone the frame draws none and this screen draws its own. The case reads the frame's state row and the
    screen's own, on whichever launch it runs on (the phone's, or a Duo's); `--live` on the Duo launches is the lead's command (the report)."""
    S = "iphone-search."
    fs = d.row("iphone-frame.state")
    head = (d.rows(S + "header") or [{}])[0]
    fld = d.row(S + "field")
    if state()["column"]:
        ok = (fs["mode"] == "column" and fs["keys"][:2] == [S + "key.way-out", S + "key.tools.0"] and head.get("filter") == "" and head.get("save") == "" and fld["cancel"] == "" and fld["foot"] == [])
        why = "closed Duo: the frame draws Cancel and Filter (and Save) in its column and the screen draws none of its own: frame %r %r, header %r, field %r" % (fs["mode"], fs["keys"], head, (fld["cancel"], fld["foot"]))
    else:
        ok = fs["mode"] in ("none", "foot") and fs["keys"] == [] and head.get("filter") == S + "filter"
        why = "phone: the frame draws no key for the search, the screen draws its own Filter: frame %r %r, header %r" % (fs["mode"], fs["keys"], head)
    add("keys-follow-the-frame", ok, why)
    if state()["column"]:
        # the real closed Duo's column holds two keys with the keyboard up: Save then stands at the field's trailing end (the frame's field accessory) under its own id
        # and act, so no key is a dead function; the click answers ok. With the keyboard down it is a column key
        acc = S + "key.tools.1" if S + "key.tools.1" in fs["keys"] else ""      # Save is a column key whenever results are listed (drawings O3 and C4), keyboard up or down
        click_ok = bool(acc) and d.raw("click", acc).get("ok") is True
        if (d.rows(S + "save") or [{}])[0].get("open") is True:
            d.tap(S + "save.cancel")          # the press opened the name card: shut it, or the screen's keys leave the frame and every later case reads a screen with no keys (local: dev-606c181d6)
        add("save-reachable-with-the-keyboard-up", acc == S + "key.tools.1" and click_ok,
            "closed Duo, keyboard %s, results listed: the Save key is a column key %r (column keys %r) and its click answers ok: %s" % ("up" if state()["keyboard"] else "down", acc, fs["keys"], click_ok))


def cases(d):
    """Each case: (name, ok, why). A driver exception is not judged (the caller counts it)."""
    if getattr(d, "m", "") == "silent-return":
        return []                 # the broken copy of a driven half that ends without a line
    out = []

    seen_stage = {"v": "not read"}
    unranked = {"names": {}}          # case -> the reason it cannot be judged: the engine's final stage brought no related mail (no model usable), or never came
    def add(name, ok, why):
        if name in unranked["names"]:
            out.append((name, None, "NOT JUDGED: " + unranked["names"][name] + ": " + name))
            return
        if name in PHONE_ONLY and is_column():
            out.append((name, NOT_FOR, "NOT FOR THIS LAUNCH: phone-only case, on the closed Duo the foot's keys are the column's (the way-out key is always Cancel, Filter and Save are column keys or the field's accessory): " + name))
            return
        out.append((name, ok if ok is NOT_FOR else None if str(why).startswith("NOT JUDGED") else bool(ok), why))

    def is_column():
        try:
            return bool(d.row("iphone-search.state").get("column"))
        except (RuntimeError, KeyError, IndexError):
            return False

    FILTER = lambda: S + ("key.tools.0" if is_column() else "filter")
    SAVE = lambda: S + ("key.tools.1" if is_column() else "save")

    def settle_after_act(secs=3.0, step=0.1):
        """After a scroll act: reads the content's top (`list.content`) and the notice's top until two reads in a row are equal (to 0.05), at most `secs`; returns
        how many reads it took. A refused read counts as None, so two refusals in a row also end it (the judge then reads the boxes it needs itself)."""
        end, last, n = time.time() + secs, ("start",), 0
        while True:
            cb, _e1 = reading(S + "list.content", "frame")
            nb, _e2 = reading(S + "meaning.box", "frame")
            cur = (round(cb["y"] * 20) if cb else None, round(nb["y"] * 20) if nb else None)
            n += 1
            if cur == last or time.time() >= end:
                return n
            last = cur
            if not hasattr(d, "m"):
                time.sleep(step)

    def reading(ax, key):
        """(value, None) or (None, the refusal): a measure the app cannot answer makes the case NOT JUDGED, never a pass or a fail."""
        try:
            return d.measure(ax)[key], None
        except RuntimeError as e:
            return None, str(e)

    S = "iphone-search."
    FINAL_NO_MODEL = ("no_model", "model_failed", "failed")       # the engine's final stages with no meaning order (core/crates/engine/src/search_cmd.rs: stage table)
    def settled(fn=None, secs=4.0):
        """The rows once the app serves the answer's FINAL stage: any stage but "words" (the first send, the vector still to come), read from the results header,
        never a sleep and never a name guessed ('ranked' with a model, 'no_model' or 'model_failed' without a usable one). Returns (rows, stage); the stage is
        "words" when the bound passed with the vector still to come."""
        fn = fn or res
        def stage_now():
            h = d.rows(S + "header")
            return h[0].get("stage") if h else None
        until(lambda: stage_now() not in (None, "", "words"), secs=secs)
        seen_stage["v"] = stage_now()
        return fn(), seen_stage["v"]
    def related_gate(stage, names_need_related, names_match_only):
        """The cases that need related mail are NOT JUDGED when no model is usable (the model is the reason); all of them when the stage never settled."""
        if stage == "ranked" or (stage not in FINAL_NO_MODEL and stage not in (None, "", "words")):
            return {}
        if stage in FINAL_NO_MODEL:
            return {n: "no model is usable here (the engine's final stage is %r): no meaning order, so no related mail is listed" % stage for n in names_need_related}
        return {n: "the engine never left the stage 'words' within the bound (the header's stage read %r last), so the related mail is not listed yet" % stage for n in names_need_related + names_match_only}
    state = lambda: d.row(S + "state")
    res = lambda: d.rows(S + "results")
    threads = lambda: [r["thread"] for r in res()]
    chip = lambda kind: [c for c in d.rows(S + "filters") if c["kind"] == kind][0]

    def clear():
        """The clear sign is drawn only while the field holds text: a field with none has no control to tap."""
        if state()["text"]:
            d.tap(S + "find.clear")

    def strip():
        """The Filter control opens the strip of the four filters over the field (screen 20); the filter controls exist while it is open."""
        if not state()["strip"]:
            d.tap(FILTER())
    def keyboard_row():
        """The frame's state row once the keyboard's own box and the device's height have been published (up to 3 s, one wait, no retry of any measure): the
        keyboard's notice reaches the frame a layout pass BEFORE the page is shortened and the device height is published a moment later (round 5: `open` read
        keyboard_h 0 and device_h 0 at once after the door; the frame's K20 read on the notice and saw the page not yet shortened)."""
        def row():
            try:
                return (d.rows("iphone-frame.state") or [{}])[0]
            except RuntimeError as e:
                return {"error": str(e)}
        if hasattr(d, "m"):               # the stand-in publishes at once: no wait
            return row()
        until(lambda: (row().get("keyboard_h") or 0) > 0 and (row().get("device_h") or 0) > 0, secs=3.0)
        time.sleep(0.25)                  # the page follows the notice by a layout pass: read after it
        return row()

    def above(name, label, need_offers=True):
        """The field's bottom edge against the KEYBOARD'S OWN top, served by the frame's state row (`keyboard_y` or `keyboard_top`; the frame's helper adds it).
        Until that key is served the case is NOT JUDGED in words, with every number printed: the page's bottom edge is not the screen's (a page shortened by the
        keyboard ends at the keyboard's top and a field standing on it is above the keys), so no verdict is drawn from the page. The field's place depends on the
        run (the frame's helper has the cause): this case may read green in one run and red in another; it does not retry."""
        frs = keyboard_row()
        box, why_b = reading(S + "foot.field", "frame")
        page, why_g = reading(S + "screen", "frame")
        if why_b or why_g:
            add(name, False, "NOT JUDGED: the field's frame or the page's frame is not served: %s" % (why_b or why_g))
            return
        foot0, _w = reading(S + "foot.box", "frame")
        list0, _w2 = reading(S + "list", "frame")
        gnd, _w3 = reading(S + "ground", "frame")
        fr = lambda f: "y %.0f h %.0f" % (f["y"], f["h"]) if f else "not served"
        offers = d.rows(S + "suggest")
        o_ok = all(o.get("frame") is None or (o["frame"]["y"] + o["frame"]["h"]) <= box["y"] + 1 for o in offers)
        fkeys = sorted(k for k in frs if k.startswith(("find_", "ground_", "keyboard", "device")))
        fstate = ", ".join("%s %s" % (k, frs[k]) for k in fkeys) or "no find/keyboard keys served"
        field_bottom = box["y"] + box["h"]
        numbers = "state %s; field %s (bottom %.0f), foot %s, list %s, page mark %s (bottom %.0f), ground %s; %d offers listed, offers over the field: %s; frame state row: %s; list rows %d" % (
            label, fr(box), field_bottom, fr(foot0), fr(list0), fr(page), page["y"] + page["h"], fr(gnd), len(offers), o_ok, fstate, len(res()))
        top = next((frs[k] for k in ("keyboard_y", "keyboard_top") if isinstance(frs.get(k), (int, float)) and frs[k] > 0), None)
        if top is None or frs.get("keyboard_h") == 0:
            add(name, False, "NOT JUDGED: no keyboard box was seen in the frame's state row (keyboard_y / keyboard_top served: %s, keyboard_h %s); %s" % (top is not None, frs.get("keyboard_h", "not served"), numbers))
            return
        add(name, field_bottom <= top + 1 and o_ok and (bool(offers) or not need_offers or label.startswith("command")),
            "the field's bottom edge (%.0f) is %s the keyboard's own top (%.0f); %s" % (field_bottom, "above" if field_bottom <= top + 1 else "BEHIND", top, numbers))

    d.corpus(CORPUS)
    welcome = d.uistate().get("surface", "")
    if welcome.startswith("iphone-welcome"):     # a test copy starts on the welcome; a check run with it up cannot open the search (docs/IPHONE-DIGEST.md)
        why = "NOT JUDGED: the welcome screen %r is up, so this driven case did not run; run with RIG_LEAVE_WELCOME=1 (the round sets it for this check)" % welcome
        add("leaves-the-welcome", False, why)
        for name in driven_names():       # every driven case says it did not run, so a count of 0 failed can never be read as a pass
            add(name, False, why)
        return out
    d.tap(S + "open")
    d.settle()
    add("opens-on-its-surface", d.uistate().get("surface") == "iphone-search", "the open control lands on iphone-search, got %r" % d.uistate().get("surface"))
    add("idle-before-typing", state()["state"] == "idle" and res() == [] and state()["text"] == "", "an empty field lists no result: %r" % state()["state"])
    # frame 18: with the keyboard up and nothing typed, the field stands above the keyboard (sheet-002 of the third trial: no field above the keys at the first focus)
    above("field-above-the-keyboard-at-open", "open (nothing typed, keyboard up)", need_offers=False)
    # the field takes the focus at every open (the first after a start included): the screen's flag and the frame's focus, served, then again after a close and a reopen
    def focus_now():
        fr = keyboard_row()
        return state()["keyboard"] is True and fr.get("find_focus") is True, fr
    f_ok, f_row = focus_now()
    d.tap(S + "key.way-out")
    d.tap(S + "open")
    d.settle()
    f2_ok, f2_row = focus_now()
    add("open-takes-the-focus", f_ok and f2_ok, "at the first open the screen's keyboard flag is %s and the frame's find_focus %s; after a close and a reopen %s and %s" % (
        True if f_ok else state()["keyboard"], f_row.get("find_focus"), state()["keyboard"] if f2_ok else "not up", f2_row.get("find_focus")))
    # nothing of the list shows between the field and the keyboard: the list's box ends at the frame's typing field top while the keyboard is up (closed Duo picture dev-9a7fc0349)
    frk0 = keyboard_row()
    lst0, e_l0 = reading(S + "list", "frame")
    fy0 = frk0.get("find_field_y") or 0
    if e_l0 or (frk0.get("keyboard_h") or 0) <= 0 or fy0 <= 0:
        add("list-ends-at-the-field-top", False, "NOT JUDGED: the list's frame or the keyboard's and the field's boxes are not served: %s" % (e_l0 or "keyboard_h %r, find_field_y %r" % (frk0.get("keyboard_h"), fy0)))
    else:
        add("list-ends-at-the-field-top", lst0["y"] + lst0["h"] <= fy0 + 1, "with the keyboard up the list's box ends at y %.0f and the frame's field starts at y %.0f (keyboard top %s): the list %s under the field" % (
            lst0["y"] + lst0["h"], fy0, frk0.get("keyboard_y"), "does not reach" if lst0["y"] + lst0["h"] <= fy0 + 1 else "REACHES, so it shows in the gap below the field"))
    # the bar (chips, cards) ends at the field's top as the list does: nothing of it stands under the frame's raised field
    bar0, e_b0 = reading(S + "foot.box", "frame")
    if e_b0 or (frk0.get("keyboard_h") or 0) <= 0 or fy0 <= 0:
        add("bar-ends-above-the-field", False, "NOT JUDGED: the bar's frame or the keyboard's and the field's boxes are not served: %s" % (e_b0 or "keyboard_h %r, find_field_y %r" % (frk0.get("keyboard_h"), fy0)))
    else:
        add("bar-ends-above-the-field", bar0["h"] == 0 or bar0["y"] + bar0["h"] <= fy0 + 1, "the bar (chips and cards) ends at y %.0f and the frame's field starts at y %.0f" % (bar0["y"] + bar0["h"], fy0))
    edg0, e_ed0 = reading(S + "edge", "frame")
    pp0, e_pp0 = reading(S + "idle.people.box", "frame")
    if e_ed0:
        add("idle-people-clear-of-the-edge", False, "NOT JUDGED: the foot's edge is not served: %s" % e_ed0)
    elif e_pp0:
        add("idle-people-clear-of-the-edge", True, "no people block is drawn (%s): nothing can cross the edge" % e_pp0)
    else:
        add("idle-people-clear-of-the-edge", not (pp0["y"] < edg0["y"] - 1 and pp0["y"] + pp0["h"] > edg0["y"] + 1), "at rest the people block (y %.0f to %.0f) does not cross the foot edge at y %.0f" % (pp0["y"], pp0["y"] + pp0["h"], edg0["y"]))
    # screen 18: before any letter the list holds the recent searches, the smart folders and the people
    idle = d.rows(S + "idle")
    n_folders = d.core("smart_folder/count") or 0
    add("idle-lists-recent-folders-people", len(idle) == 1 and idle[0]["folders"] == n_folders and idle[0]["people"] >= 1 and idle[0]["recent"] == len(d.rows(S + "recent"))
        and len(d.rows(S + "person")) == idle[0]["people"] and len(d.rows(S + "folder")) == n_folders,
        "screen 18: the idle list holds the recent searches, the smart folders (%d in the core) and the people before any letter: %r" % (n_folders, idle))

    # J2.1: the first answer. The screen's own hold keeps it unlisted, so the skeleton and its frame can be read (the Mac's `mac-search.skeleton.hold`)
    d.tap(S + "skeleton.hold")
    d.type(TYPED_FIRST)
    # first-screen-ms and open-commits-within-the-budget are Mac only (STEP_ROWS J2.1/first-screen-ms, J2.4/one-interaction-budget-ms say why)
    sk = d.rows(S + "skeleton")
    add("skeleton-on-the-same-frame", len(sk) == 1 and (sk[0]["loading"], state()["state"]) == (True, "searching") and res() == [],
        "held: the skeleton is loading and no row is listed: %r, state %r" % (sk, state()["state"]))
    frame, why_f = reading(S + "skeleton", "frame")
    lst, why_l = reading(S + "list", "frame")
    add("skeleton-fills-the-pane", frame is not None and lst is not None and frame["h"] >= const("LIST_ROW_PX") and frame["y"] >= lst["y"] and frame["y"] < lst["y"] + lst["h"]
        and min(frame["y"] + frame["h"], lst["y"] + lst["h"]) - frame["y"] >= const("LIST_ROW_PX") and frame["y"] + frame["h"] >= lst["y"] + lst["h"] - 1,
        "NOT JUDGED: %s" % (why_f or why_l) if (why_f or why_l) else "the skeleton starts inside the list, shows at least LIST_ROW_PX (%.0f) of itself and fills down to the list's bottom edge (it may run longer: the list scrolls and the keyboard shortens it): skeleton %r, list %r" % (const("LIST_ROW_PX"), frame, lst))
    d.tap(S + "skeleton.release")
    clear()

    # J2.1: results appear as the words are typed, with no Return
    d.type(TYPED_FIRST)
    first = until(res)
    add("results-while-typing", len(first) > 0 and state()["state"] == "results", "%d rows after typing %r, state %r, no Return pressed" % (len(first), TYPED_FIRST, state()["state"]))
    d.type(" spring")
    until(res)
    rows, stg = settled()             # related mail and the meaning-only thread come with the meaning order, not with the first answer
    unranked["names"] = related_gate(stg, ["meaning-and-words-found", "meaning-only-row-tints-nothing", "related-line-above-related-mail"], ["count-line-and-no-footer", "matches-related-and-the-closed-line"])
    th = [r["thread"] for r in rows]
    add("meaning-and-words-found", all(t in th for t in EXP["meaning_query_must_include_threads"] + [EXP["meaning_query_semantic_only_thread"]]),
        "record 1, the spring offer and the meaning-only thread are in %r" % th)
    add("meaning-only-row-tints-nothing", [r["highlights"] for r in rows if r["thread"] == EXP["meaning_query_semantic_only_thread"]] == [[]],
        "the meaning-only thread %s has no marked word: %r" % (EXP["meaning_query_semantic_only_thread"], [r["highlights"] for r in rows if r["thread"] == EXP["meaning_query_semantic_only_thread"]]))
    rel = d.rows(S + "divider")
    add("related-line-above-related-mail", (len(rel) == 1 and rel[0]["title"] == "Related" and rel[0]["before"] == len([r for r in rows if r.get("part") == "match"])) if any(r.get("part") == "related" for r in rows) else rel == [],
        "the thin line 'Related' stands after the %d matches when related mail is listed, and is absent when none is: %r" % (len([r for r in rows if r.get("part") == "match"]), rel))
    head = d.rows(S + "header")
    n_match, n_rel = len([r for r in rows if r.get("part") == "match"]), len([r for r in rows if r.get("part") == "related"])
    upper = n_match + n_rel
    # screen 20: the count line stands over the rows, with no "Top results" / "All results" titles (EXP["result_sections"]) and no footer sentence (EXP["results_footer"])
    add("count-line-and-no-footer", bool(head) and count_is(head[0]["count"], n_match, n_rel, state().get("meaning")) and head[0]["filter"] == S + "filter",
        "the count line reads %r over the rows, Filter beside it; the Mac's section titles %r and footer %r are not drawn: header %r" % (count_line(n_match, n_rel), EXP["result_sections"], EXP["results_footer"], head))
    # SPEC A150 on the phone: the list is the matches, then the related mail; the rest waits behind the closed line "All other mail", which opens and closes by a tap
    more = d.rows(S + "more")
    rest = head[0].get("rest", 0) if head else 0
    parts_ok = (head and head[0].get("matches") == n_match and head[0].get("related") == n_rel and len(rows) == upper and [r.get("part") for r in rows] == ["match"] * n_match + ["related"] * n_rel
                and bool(more) == (rest > 0) and (not more or (more[0]["count"] == rest and more[0]["open"] is False and more[0]["listed"] == 0)))
    opened = shut = True
    if more and parts_ok:
        d.tap(S + "more")
        opened = d.rows(S + "more")[0]["open"] is True and len(d.rows(S + "results")) == upper + rest and count_is(d.rows(S + "header")[0]["count"], n_match, n_rel, state().get("meaning"))
        d.tap(S + "more")
        shut = d.rows(S + "more")[0]["open"] is False and len(d.rows(S + "results")) == upper
    add("matches-related-and-the-closed-line", bool(parts_ok and opened and shut),
        "matches %d, related %d, rest %d behind the closed line (open adds them, a second tap closes): listed %d rows, closed line %r; parts in order %r, opened %r, closed again %r, parts %r"
        % (n_match, n_rel, rest, len(rows), more, bool(parts_ok), opened, shut, [r.get("part") for r in rows]))
    add("row-names-its-account", all(r["account_name"] and r["sender"] and r["subject"] for r in rows) and
        [r["account"] for r in rows if r["thread"] == EXP["record1_thread"]] == [EXP["record1_account"]], "each row names sender, subject and account; record 1 on %s" % EXP["record1_account"])
    # item 3bb3d817: the two cases that read the matches, on the words query (record 1 and msg-s05 hold every word); then QUERY again for the steps after
    clear()
    d.type(WORDS_QUERY)
    wrows = until(lambda: [r for r in res() if r.get("part") == "match"] and res())
    marks = {r["thread"]: [w.lower() for w in r["highlights"]] for r in wrows}
    add("matched-words-marked", all(w in marks.get(t, []) for t, ws in WORDS_TINT.items() for w in ws), "marked words per thread: %r" % marks)
    add("paperclip-only-where-the-match-is-in-the-attachment", {r["thread"]: r["attachment"] for r in wrows if r["thread"] in (EXP["record1_thread"], "thr-s05")} ==
        {EXP["record1_thread"]: EXP["record1_attachment"], "thr-s05": None}, "the row names an attachment only where the match is in it: %r" % {r["thread"]: r["attachment"] for r in wrows if r["thread"] in (EXP["record1_thread"], "thr-s05")})
    clear()
    d.type(QUERY)
    until(res)
    d.tap(S + "field.submit")                                   # QUERY is the newest recent search (J2.1/history-written below)
    clear()
    d.type(FILTER_QUERY)                                        # item 3bb3d817: the single filters narrow this answer (FILTER_QUERY above)
    th = [r["thread"] for r in until(res)]
    add("grouped-by-thread", len(th) == len(set(th)) and EXP["thread_with_several_matches"] in th, "one row per thread, record 1's thread once: %r" % th)
    base = sorted(threads())

    # J2.2: filters narrow, each shows as a chip, each can be taken off
    strip()
    add("filters-listed", state()["strip"] is True and [c["kind"] for c in d.rows(S + "filters")] == ["account", "sender", "date", "attachment"], "the Filter control opens the strip: four chips over the field")
    d.tap(S + "filter.sender")
    menu = d.rows(S + "filter.menu")
    add("picker-opens", state()["menu"] == "sender" and SENDER in [o["title"] for o in menu], "the sender picker lists %r" % [o["title"] for o in menu])
    pick = [o for o in menu if o["title"] == SENDER]
    if pick:
        d.tap(S + "filter.sender.%s" % pick[0]["id"])
    got = res()
    add("sender-narrows", got and all(SENDER.lower() in r["sender"].lower() for r in got) and len(got) < len(base), "%d of %d rows, all from %s" % (len(got), len(base), SENDER))
    add("chip-shows-its-value", chip("sender")["on"] is True and chip("sender")["label"] == "From " + SENDER and state()["menu"] == "", "chip %r" % chip("sender"))
    d.tap(S + "filter.sender.clear")
    add("clear-restores", sorted(threads()) == base and chip("sender")["on"] is False, "taking the sender off brings back the %d threads" % len(base))
    d.tap(S + "filter.account")
    d.tap(S + "filter.account.%s" % ACCOUNT)
    got = res()
    add("account-narrows", got and all(r["account"] == ACCOUNT for r in got) and len(got) < len(base), "%d of %d rows, all on %s" % (len(got), len(base), ACCOUNT))
    d.tap(S + "filter.account.clear")
    d.tap(S + "filter.account")
    d.tap(S + "filter.account.all")
    add("account-all-restores", sorted(threads()) == base, "All accounts brings back the %d threads" % len(base))
    d.tap(S + "filter.date")
    d.tap(S + "filter.date.june")
    got = res()
    add("date-narrows", got and len(got) < len(base) and chip("date")["label"] == "Before June", "%d of %d rows before June" % (len(got), len(base)))
    d.tap(S + "filter.date.clear")
    d.tap(S + "filter.attachment")
    got = res()
    # the switch keeps exactly the threads that hold a mail with an attachment (main97: every thread of this query holds one, so "fewer than before" could not hold)
    with_att = sorted(t for t in base if any(m["attachments"] for m in MSGS if m["thread"] == t))
    add("attachment-narrows", got and sorted(threads()) == with_att and chip("attachment")["on"] is True and (len(got) < len(base) or with_att == base),
        "%d of %d rows with an attachment; the threads holding one: %r" % (len(got), len(base), with_att))
    d.tap(S + "filter.attachment.clear")
    d.tap(S + "filter.date")
    d.tap(S + "filter.menu.close")
    add("picker-closes-without-a-pick", state()["menu"] == "" and chip("date")["on"] is False and sorted(threads()) == base, "the picker closes, no filter was set")
    clear()
    d.type(QUERY)                                               # the three filters together and the save run on QUERY, as before item 3bb3d817
    until(res)
    d.tap(S + "filter.sender")
    o = [o for o in d.rows(S + "filter.menu") if o["title"] == SENDER]
    if o:
        d.tap(S + "filter.sender.%s" % o[0]["id"])
    d.tap(S + "filter.date")
    d.tap(S + "filter.date.june")
    d.tap(S + "filter.attachment")
    add("filters-combine", sorted(threads()) == EXP["filter_result_threads_with_meaning_words"], "sender, June and attachment together leave %r, expected %r" % (threads(), EXP["filter_result_threads_with_meaning_words"]))

    # J2.5: keep the search as a smart folder
    rule = d.row(S + "save")["rule"]
    before = d.core("smart_folder/count") or 0
    d.tap(SAVE())
    add("save-opens-the-name", d.row(S + "save")["open"] is True, "Save opens the name card")
    # frame 22: the sheet covers the foot; Save stands on the screen above the keyboard and no foot key's box crosses the sheet (round 22c: the page's foot was drawn over it)
    frs_s = keyboard_row()           # the sheet rises with the keyboard: read both boxes after it has
    top_s = next((frs_s[k] for k in ("keyboard_y", "keyboard_top") if isinstance(frs_s.get(k), (int, float)) and frs_s[k] > 0), None)
    sh_box, e_sh = reading(S + "save.sheet.box", "frame")
    cf_box, e_cf = reading(S + "save.confirm.box", "frame")
    if e_sh or e_cf:
        add("save-sheet-covers-the-foot", False, "NOT JUDGED: the sheet's or Save's frame is not served: %s" % (e_sh or e_cf))
    else:
        cross, srcs = [], []
        for ax in ("foot.field", "key.way-out", "key.field-key"):
            fb, _e = reading(S + ax, "frame")          # not drawn (no frame) is the wanted answer
            if fb:
                try:
                    src = d.measure(S + ax).get("source", "not served")
                except RuntimeError as e_m:
                    src = "refused: %s" % e_m
                fr_now = d.row("iphone-frame.state")
                srcs.append((ax, src, fr_now.get("find_fields_drawn", "not served"), fr_now.get("find_field_y", "not served")))
            # the closed Duo's way-out stands in the column beside the page: at the sheet's height, but not over it; a box crosses only when it overlaps on both axes
            if fb and fb["y"] < sh_box["y"] + sh_box["h"] and fb["y"] + fb["h"] > sh_box["y"] and fb["x"] < sh_box["x"] + sh_box["w"] and fb["x"] + fb["w"] > sh_box["x"]:
                cross.append((ax, "y %.0f h %.0f" % (fb["y"], fb["h"])))
        inside = cf_box["y"] >= sh_box["y"] - 1 and cf_box["y"] + cf_box["h"] <= sh_box["y"] + sh_box["h"] + 1
        facts = "sheet y %.0f h %.0f, Save y %.0f h %.0f (Save inside the sheet: %s); foot boxes crossing the sheet: %s; keyboard top %s, keyboard_h %s" % (
            sh_box["y"], sh_box["h"], cf_box["y"], cf_box["h"], inside, cross or "none", "not served" if top_s is None else "%.0f" % top_s, frs_s.get("keyboard_h", "not served"))
        stale = [x for x in srcs if x[2] == 0 and x[0] == "foot.field"]      # find_fields_drawn counts the typing field only
        try:
            facts += "; at this read the screen's naming flag is %s and the frame's keys are %r (mic %r, mode %r): the screen gives the frame NO key set while naming (SearchPhoneKeys.swift `guard s.active, !s.naming`), so a drawn field then is the frame's" % (
                state()["naming"], frs_s.get("keys"), frs_s.get("mic"), frs_s.get("mode"))
        except (RuntimeError, KeyError, IndexError):
            pass
        if stale:
            facts += "; a foot box is measured while the frame says 0 find fields are drawn (a stale measure, a wrong answer of the test tool; ax, source, find_fields_drawn, find_field_y): %r" % (stale,)
        elif srcs:
            facts += "; measured foot boxes (ax, source, find_fields_drawn, find_field_y): %r" % (srcs,)
        if stale:
            add("save-sheet-covers-the-foot", False, "STALE MEASURE: " + facts)
        elif top_s is None or frs_s.get("keyboard_h") == 0:
            add("save-sheet-covers-the-foot", False, "NOT JUDGED: no keyboard box was seen in the frame's state row; " + facts)
        elif not inside:
            add("save-sheet-covers-the-foot", False, "the sheet's box and Save's box disagree (Save is not inside the sheet): " + facts)
        else:
            add("save-sheet-covers-the-foot", not cross and cf_box["y"] + cf_box["h"] <= top_s + 1,
                "Save %s the keyboard's top; %s" % ("above" if cf_box["y"] + cf_box["h"] <= top_s + 1 else "BEHIND", facts))
    # the dim is the frame's one dim over the whole screen (the column included): served `dim_on`, `dim_box` against the screen's space
    dm = keyboard_row() if False else d.row("iphone-frame.state")
    dbox = dm.get("dim_box")
    scr = [dm.get(k) for k in ("screen_x", "screen_y", "screen_w", "screen_h")]
    if not isinstance(dbox, list) or len(dbox) != 4 or not all(isinstance(v, (int, float)) for v in scr) or "dim_on" not in dm:
        add("save-sheet-dim-is-the-frames", False, "NOT JUDGED: the frame's state row does not serve dim_on, dim_box and the screen's box (dim_on %r, dim_box %r, screen %r)" % (dm.get("dim_on"), dbox, scr))
    else:
        dim_ok = dm["dim_on"] is True and all(abs(a - b) <= 1 for a, b in zip(dbox, scr))
        add("save-sheet-dim-is-the-frames", dim_ok, "while the save sheet is up the frame's dim_on is %s and its dim_box is %r against the screen's box %r (within 1 pt)" % (dm["dim_on"], [round(v) for v in dbox], [round(v) for v in scr]))
    d.tap(S + "save.confirm")
    add("save-asks-for-a-name", d.row(S + "save")["open"] is True and d.row(S + "save")["says"] != "", "an empty name stays open and says why: %r" % d.row(S + "save")["says"])
    d.type(EXP["smart_folder_name"])
    add("name-goes-to-the-name", d.row(S + "save")["text"] == EXP["smart_folder_name"] and state()["text"] == QUERY, "typed text lands in the name, the search keeps %r" % state()["text"])
    d.tap(S + "save.confirm")
    after = d.core("smart_folder/count") or 0
    fid = "sf-%d" % after
    sv = d.row(S + "save")
    add("save-keeps-the-search", after == before + 1 and sv["open"] is False and sv["saved"] == EXP["smart_folder_name"] and d.core("smart_folder/%s/rule" % fid) == rule
        and sorted({THREAD_OF.get(i, i) for i in (d.core("smart_folder/%s/threads" % fid) or [])}) == EXP["smart_folder_threads_after_save"],
        "folder %s holds the rule %r and lists %r" % (fid, rule, d.core("smart_folder/%s/threads" % fid)))
    d.tap(SAVE())
    d.type(EXP["smart_folder_name"])
    d.tap(S + "save.confirm")
    sv = d.row(S + "save")
    add("save-refuses-a-taken-name", (d.core("smart_folder/count") or 0) == after and sv["open"] is True and "exist" in sv["says"].lower(), "a second folder of that name is refused in words: %r" % sv["says"])
    d.tap(S + "save.cancel")
    add("cancel-closes-the-name", d.row(S + "save")["open"] is False and (d.core("smart_folder/count") or 0) == after, "Cancel closes the card and saves nothing")

    # J2.4: a result opens its thread
    for k in ("sender", "date", "attachment"):
        d.tap(S + "filter.%s.clear" % k)
    rows = until(res)
    i = [n for n, r in enumerate(rows) if r["thread"] == EXP["record1_thread"]]
    if i:
        d.tap(S + "results.%d" % i[0])
    st, ui = state(), d.uistate()
    add("opens-a-result", bool(i) and ui.get("overlay") == "iphone-thread" and st["opened"] == rows[i[0]]["id"] if i else False,
        "the result opens its thread: overlay %r, opened %r" % (ui.get("overlay"), st["opened"]))
    # unit O2.1: the open's mark read lands after the tap's turn (off the main thread): the read waits for it, as every later word does (O2.5)
    add("open-marks-read", until(lambda: d.core("message/%s/read" % EXP["record1_message"]) is True) is True and st["opened"] == EXP["record1_message"], "message/%s/read is true and the state names it: %r" % (EXP["record1_message"], st["opened"]))
    shown = [r["name"] for r in d.rows("iphone-thread.attachments")]
    add("open-shows-the-attachment", shown == [EXP["record1_attachment"]], "the opened thread lists %r (iphone-thread.attachments)" % shown)
    # Back from the thread, as a person does: the search's own controls are under the thread until then (phone round 7: the close tapped
    # through the thread left it on top, surface 'iphone-thread'). J2.4 opens the thread from the search; nothing in the journeys closes both at once.
    d.tap("iphone-thread.back")
    add("text-kept-after-open", st["text"] == QUERY and len(res()) == len(rows) and d.uistate().get("surface") == "iphone-search",
        "closing the thread lands on the same search: %r, %d rows, surface %r" % (st["text"], len(res()), d.uistate().get("surface")))

    # two panes: the mail beside the list is the overlay's own; the search's open() runs at every appear and must not write it away (type a letter over an open mail)
    arr = d.row("iphone-frame.state").get("arrangement") if hasattr(d, "row") else None
    if arr != "two-panes":
        add("open-keeps-the-mail-beside-the-list", NOT_FOR, "NOT FOR THIS LAUNCH: this layout is %r, not two panes: there is no mail beside the list to keep" % arr)
        add("close-keeps-the-mail-beside-the-list", NOT_FOR, "NOT FOR THIS LAUNCH: this layout is %r, not two panes: there is no mail beside the list to keep" % arr)
    else:
        rs0 = until(res)
        if rs0:
            d.tap(S + "results.0")
            ov_before = d.uistate().get("overlay")
            d.type("x"); d.settle()
            ov_after = d.uistate().get("overlay")
            add("open-keeps-the-mail-beside-the-list", ov_before is not None and ov_after == ov_before, "on two panes with a mail open, a letter typed (the screen appears again) leaves the overlay at %r (was %r)" % (ov_after, ov_before))
            # leaving the search by its key must leave the overlay on the mail: only the list half goes back to the list
            d.tap(S + "key.field")             # the keyboard up, so the way-out key is Cancel (the search's close), not Mailboxes
            d.tap(S + "key.way-out")
            ov_close = d.uistate().get("overlay")
            closed_now = d.row(S + "state").get("active") is False
            add("close-keeps-the-mail-beside-the-list", ov_before is not None and closed_now and ov_close == ov_before, "on two panes with a mail open, leaving the search by its key (search closed: %s) leaves the overlay at %r (was %r)" % (closed_now, ov_close, ov_before))
            d.tap("iphone-thread.back")
            d.tap(S + "open")
            clear()
        else:
            add("open-keeps-the-mail-beside-the-list", False, "NOT JUDGED: no result to open a mail from")
            add("close-keeps-the-mail-beside-the-list", False, "NOT JUDGED: no result to open a mail from")
    # recent searches and Return
    clear()
    add("clear-empties-the-field", state()["text"] == "" and state()["state"] == "idle" and res() == [], "the clear control empties the field and the rows go")
    rec = d.rows(S + "recent")
    add("recent-searches-listed", rec and rec[0]["text"] == QUERY, "the search just opened is the newest recent: %r" % rec[:1])
    # screen 18: a smart folder runs its rule, a person makes the sender pill
    fl = d.rows(S + "folder")
    if fl:
        d.tap(fl[0]["ax"])
    folder_id = fl[0]["id"] if fl else None
    listed = sorted({r["thread"] for r in res()})
    core_ids = d.core("smart_folder/%s/threads" % folder_id) if folder_id else None
    core_threads = sorted({THREAD_OF.get(i, i) for i in (core_ids or [])})
    fpill = [p for p in d.rows(S + "pill") if p["kind"] == "folder"]
    add("idle-folder-lists-its-own-rows", len(fl) >= 1 and core_ids is not None and listed == core_threads and len(listed) > 0,
        "the smart folder %r (count %s on its line) lists %d threads %r; the core's own list for it holds %r" % (fl[:1], d.core("smart_folder/%s/count" % folder_id) if folder_id else None, len(listed), listed, core_threads))
    add("idle-folder-shows-its-name-as-a-token", len(fl) >= 1 and len(fpill) == 1 and fpill[0]["label"] == fl[0]["title"] and state()["text"] == "",
        "the folder's name %r stands as a token in the field and the field's text is %r, never the rule sentence %r" % (fl[:1] and fl[0]["title"], state()["text"], fl[:1] and fl[0]["rule"]))
    if fpill:
        d.tap(S + "pill.folder.remove")
    add("folder-token-removal-goes-idle", state()["state"] == "idle" and [p for p in d.rows(S + "pill") if p["kind"] == "folder"] == [],
        "removing the folder's token goes back to the idle search: state %r" % state()["state"])
    clear()
    pe = d.rows(S + "person")
    if pe:
        d.tap(pe[0]["ax"])
    sp = [p for p in d.rows(S + "pill") if p["kind"] == "sender"]
    add("idle-person-makes-the-sender-pill", bool(pe) and len(sp) == 1 and sp[0]["label"] == "From " + pe[0]["title"] and state()["text"] == "", "a person of the idle list makes the pill 'From <name>': %r from %r" % (sp, pe[:1]))
    d.tap(S + "pill.sender.remove")
    d.tap(S + "recent.0")
    add("recent-searches-fill-the-field", state()["text"] == QUERY and len(until(res)) > 0, "tapping a recent search fills the field and runs it")
    clear()
    d.type(EXP["exact_query"])
    got = until(res)
    add("exact-figure-first", got and got[0]["id"] == EXP["exact_first_message"] and [r["id"] for r in got if r["id"] in EXP["exact_must_not_match"]] == [],
        "the quoted figure ranks %s first: %r" % (EXP["exact_first_message"], [r["id"] for r in got]))
    add("field-shows-only-the-exact-query", d.row(S + "field")["text"] == EXP["exact_query"], "after the field was cleared the exact query is all it holds: %r" % d.row(S + "field")["text"])
    add("figure-highlighted", bool(got) and {"0.84", "eur"} <= {h.lower() for h in got[0]["highlights"]}, "the figure's words are marked in the first row: %r" % (got[0]["highlights"] if got else None))
    d.tap(S + "field.submit")
    add("submit-keeps-a-recent", (d.rows(S + "recent") or [{}])[0].get("text") == EXP["exact_query"], "Return keeps the typed words as the newest recent")

    # SPEC A149, A152, A153 on the phone: the passage line and where it is from, the typed letters in bold, the sender-domain filter
    clear()
    d.type(EXP["people_query"])
    add("typed-from-makes-no-pill", d.rows(S + "pill") == [] and state()["text"] == EXP["people_query"],
        "typing %r makes no pill, the words stay words: pills %r" % (EXP["people_query"], d.rows(S + "pill")))
    seen = {}
    for word in PASSAGE_WORDS:
        clear()
        d.type(word)
        hit, head = holder(word)
        got = until(lambda: [x for x in res() if x["thread"] == head["thread"]])
        seen[word] = (got[0] if got else None, hit, head)

    def source_ok(word):
        r, hit, head = seen[word]
        want = "attachment" if any(word in a.lower() for a in hit["attachments"]) else "text" if hit["id"] == head["id"] else "thread"
        lead = {"attachment": [a for a in hit["attachments"] if word in a.lower()][:1] or [""], "thread": [hit["from_name"]], "text": [""]}[want][0]
        return r is not None and r["found"] == want and r["hit_message"] == hit["id"] and r["found_line"].startswith(lead) and (want != "text" or word in r["found_line"].lower())
    add("passage-line-names-its-source", all(source_ok(w) for w in PASSAGE_WORDS),
        "each result shows its passage and where it is from: %r" % {w: (seen[w][0] and (seen[w][0]["found"], seen[w][0]["hit_message"], seen[w][0]["found_line"][:30])) for w in PASSAGE_WORDS})
    shown = until(res)
    j = [n for n, x in enumerate(shown) if x["thread"] == seen[PASSAGE_WORDS[-1]][2]["thread"]]
    if j:
        d.tap(S + "results.%d" % j[0])
    add("opens-the-mail-with-the-passage", bool(j) and state()["opened_hit"] == seen[PASSAGE_WORDS[-1]][1]["id"] != state()["opened"],
        "the result opens on its row %r and names the mail that holds the passage: %r" % (state()["opened"], state()["opened_hit"]))
    d.tap("iphone-thread.back")
    clear()
    d.type(LETTERS)
    until(res)
    got, stg2 = settled()
    want = [r for r in got if r.get("part") == "match" and LETTERS in (BY_ID[r["id"]]["from_name"] + " " + BY_ID[r["id"]]["subject"]).lower()]
    unranked["names"] = related_gate(stg2, [], ["typed-letters-are-bold-on-a-match"])
    add("typed-letters-are-bold-on-a-match", bool(want) and all(LETTERS in [b.lower() for b in r["bold"]] for r in want) and all(r["bold"] == [] for r in got if r.get("part") == "related"),
        "%d matches hold %r and show it in bold, a related mail shows none: %r" % (len(want), LETTERS, [r["bold"] for r in got][:3]))
    # SPEC A149: a typed word also matches inside a longer word of a sender's name or address, and the row shows the letters
    infix = LETTERS[1:]
    clear()
    d.type(infix)
    got = until(res)
    inner = [r for r in got if r.get("part") == "match" and infix in (BY_ID[r["id"]]["from_name"] + " " + BY_ID[r["id"]]["from"]).lower()]
    add("typed-word-matches-inside-a-longer-word", bool(inner) and all(infix in [b.lower() for b in r["bold"]] or infix in r["found_line"].lower() for r in inner),
        "%r typed inside %r finds %d matches and each shows the letters (bold or the line of text): %r" % (infix, LETTERS, len(inner), [(r["bold"], r["found_line"][:30]) for r in inner][:2]))
    clear()
    d.type(LETTERS)
    offers = until(lambda: d.rows(S + "domain"))
    people = len({m["from"].lower() for m in MSGS if m["from"].lower().endswith("@" + DOMAIN)})
    add("domain-offered-with-its-people", len(offers) >= 1 and offers[0]["domain"] == DOMAIN and offers[0]["title"] == "From domain" and offers[0]["people"] == ("1 person" if people == 1 else "%d people" % people),
        "typing %r offers 'From domain %s' with %d people: %r" % (LETTERS, DOMAIN, people, offers[:1]))
    d.tap(S + "key.field")                  # the offers stand above the field while the keyboard is up (a Return put it away earlier)
    dom = [x for x in d.rows(S + "suggest") if x["kind"] == "domain"]
    if dom:
        d.tap(dom[0]["ax"])
    pill = [c for c in d.rows(S + "pill") if c["kind"] == "domain"]
    got = until(res)
    add("domain-pill-keeps-only-that-domain", len(pill) == 1 and pill[0]["label"] == "From @" + DOMAIN and state()["text"] == "" and bool(got) and all(BY_ID[r["id"]]["from"].lower().endswith("@" + DOMAIN) for r in got),
        "the pill reads %r, the field is empty and every row is from %s: %r" % (pill[:1], DOMAIN, [r["id"] for r in got]))
    d.tap(S + "pill.domain.remove")
    add("domain-pill-comes-off", [c for c in d.rows(S + "pill") if c["kind"] == "domain"] == [] and state()["state"] == "idle", "taking the pill off leaves no pill and the search at rest")
    # SPEC A142 on screen 19: the offers above the field; a tapped offer makes the pill and takes the word it stood for out of the text, typing alone never does
    clear()
    d.type(LETTERS)
    d.tap(S + "key.field")
    sugs = until(lambda: [x for x in d.rows(S + "suggest") if x["kind"] == "sender"] and d.rows(S + "suggest"))
    kinds = [x["kind"] for x in sugs]
    add("offers-above-the-field", {"sender", "domain", "file", "year", "message"} <= set(kinds) and d.rows(S + "pill") == [],
        "typing %r offers a sender, a domain, a file, the year and a new message, and makes no pill by itself: %r" % (LETTERS, kinds))
    snd = [x for x in sugs if x["kind"] == "sender"]
    # the offer is pressed from the frame's line: its box lies inside the line's box (`iphone-search.find.offers`), crisp above the raised field
    if snd:
        line_b, e_l = reading(S + "find.offers", "frame")
        chip_b, e_c = reading(snd[0]["ax"], "frame")
        if e_l or e_c:
            add("offer-is-pressed-from-the-frames-line", False, "NOT JUDGED: the line's or the chip's frame is not served: %s" % (e_l or e_c))
        else:
            inside = chip_b["x"] >= line_b["x"] - 1 and chip_b["y"] >= line_b["y"] - 1 and chip_b["y"] + chip_b["h"] <= line_b["y"] + line_b["h"] + 1
            add("offer-is-pressed-from-the-frames-line", inside, "the offer %r (y %.0f h %.0f) lies inside the frame's offers line %s (y %.0f h %.0f), then a tap on it makes the pill" % (snd[0]["ax"], chip_b["y"], chip_b["h"], S + "find.offers", line_b["y"], line_b["h"]))
    if snd:
        d.tap(snd[0]["ax"])
    pills = d.rows(S + "pill")
    add("offer-tap-makes-a-pill", len(pills) == 1 and pills[0]["label"] == "From " + SENDER and state()["text"] == "" and pills[0]["kind"].startswith("extra."),
        "tapping the sender offer makes the pill 'From %s' and takes the typed letters out of the field: pills %r, text %r" % (SENDER, pills, state()["text"]))
    if pills:
        d.tap(S + "pill.%s.remove" % pills[0]["kind"])
    clear()
    d.type(FILTER_QUERY)
    until(res)
    file_o = [x for x in d.rows(S + "suggest") if x["kind"] == "file"]
    year_o = [x for x in d.rows(S + "suggest") if x["kind"] == "year"]
    if file_o:
        d.tap(file_o[0]["ax"])
    got = res()
    add("file-offer-narrows", bool(file_o) and [p["label"] for p in d.rows(S + "pill") if p["kind"] == "attachment"] == ["Has a file"] and sorted(threads()) == with_att and state()["text"] == FILTER_QUERY,
        "the 'Has a file' offer makes the pill and keeps the threads that hold a file %r; the words stay: %r" % (with_att, state()["text"]))
    d.tap(S + "pill.attachment.remove")
    year_o = [x for x in d.rows(S + "suggest") if x["kind"] == "year"]
    if year_o:
        d.tap(year_o[0]["ax"])
    yp = [p for p in d.rows(S + "pill") if p["label"] == "This year"]
    add("year-offer-makes-a-pill", len(year_o) == 1 and len(yp) == 1 and state()["text"] == FILTER_QUERY, "the 'This year' offer makes its pill and keeps the words: %r" % d.rows(S + "pill"))
    if yp:
        d.tap(S + "pill.%s.remove" % yp[0]["kind"])
    # J2.8: the words inside an attachment
    clear()
    d.type(EXP["photo_query"])
    got = until(lambda: res() and res()[0]["id"] == EXP["photo_message"] and res())
    add("photo-query-in-the-field", d.row(S + "field")["text"] == EXP["photo_query"], "the field holds exactly %r" % EXP["photo_query"])
    add("photo-message-ranks-first", bool(got) and got[0]["id"] == EXP["photo_message"], "the message with the photo is first: %r" % [r["id"] for r in (got or res())][:3])
    r = (got or [{}])[0]
    add("photo-attachment-named-in-the-row", (r.get("attachment"), str(r.get("matched_in")).startswith("attachment")) == (EXP["photo_attachment"], True), "the row names %r, found in %r" % (r.get("attachment"), r.get("matched_in")))
    clear()
    d.type(EXP["photo_content_query"])
    got = until(lambda: res() and res()[0]["id"] == EXP["photo_message"] and res())
    add("photo-found-by-what-it-shows", bool(got) and (got[0]["id"], got[0]["matched_in"], got[0]["attachment"], d.row(S + "field")["text"]) == (EXP["photo_message"], "attachment-content", EXP["photo_attachment"], EXP["photo_content_query"]),
        "found by what the photo shows: %r" % [(x["id"], x["matched_in"], x["attachment"]) for x in (got or res())][:1])
    clear()
    d.type(EXP["not_downloaded_query"])
    r = (until(lambda: [x for x in res() if x["id"] == EXP["not_downloaded_message"]]) or [{}])[0]
    add("not-downloaded-row-says-so", (r.get("attachment"), r.get("attachment_says")) == (EXP["not_downloaded_attachment"], EXP["not_downloaded_note"]), "the row says %r" % ((r.get("attachment"), r.get("attachment_says")),))
    clear()
    d.type(EXP["unreadable_query"])
    r = (until(lambda: [x for x in res() if x["id"] == EXP["unreadable_message"]]) or [{}])[0]
    add("unreadable-kind-searched-by-name-and-says-so", (r.get("attachment"), EXP["unreadable_note_words"] in (r.get("attachment_says") or ""), r.get("matched_in")) == (EXP["unreadable_attachment"], True, "attachment-name"),
        "found by its name only, and says so: %r" % ((r.get("attachment"), r.get("attachment_says"), r.get("matched_in")),))

    # no result, a long query
    clear()
    d.type("supplier " * 40 + "x" * LONG)
    add("long-query-answers", state()["state"] in ("results", "none", "searching"), "a %d character query is answered: %r" % (LONG, state()["state"]))
    clear()
    d.type("zzqxv wlkrt")
    until(lambda: d.rows(S + "empty"))
    # SPEC A150: with no match and nothing related the list says "No match" and still offers the closed line over every other mail, so the screen's state
    # is "results" when other mail stands behind that line (main97), "none" only when no mail is there at all
    add("no-result-says-so", (state()["state"] == "none" or (state()["state"] == "results" and len(d.rows(S + "more")) == 1)) and res() == []
        and len(d.rows(S + "empty")) == 1 and d.rows(S + "empty")[0]["title"] == "No match"
        and "zzqxv wlkrt" in d.rows(S + "empty")[0]["line"] and count_is((d.rows(S + "header") or [{}])[0].get("count"), 0, 0, state().get("meaning")),
        "screen 21: the count line reads %r, the title is the Mac's 'No match' and its sentence names the typed words: state %r, empty rows %r" % (count_line(0, 0), state()["state"], d.rows(S + "empty")))
    # screen 21 draws no Save: the picture read "Save" on the no-match screen (phone-shots no-match, light and dark); the key is neither drawn nor an act
    nm_head = (d.rows(S + "header") or [{}])[0]
    nm_click = d.raw("click", SAVE()).get("ok") is True
    add("no-match-has-no-save", nm_head.get("save") == "" and not nm_click and (d.rows(S + "save") or [{}])[0].get("open") is not True,
        "on the no-match screen the count line draws no Save (header save %r) and the act is refused (click answered ok: %s); the Save sheet is shut" % (nm_head.get("save"), nm_click))
    # screen 21: with one account picked the button takes it off and searches every account
    strip()
    d.tap(S + "filter.account")
    d.tap(S + "filter.account.%s" % ACCOUNT)
    until(lambda: d.rows(S + "empty") and d.rows(S + "empty")[0].get("everywhere"))
    had = (d.rows(S + "empty") or [{}])[0].get("everywhere") == S + "everywhere"
    circ, e1 = reading(S + "empty.circle", "frame")
    keyb, e2 = reading(S + "everywhere.box", "frame")
    moreb, e3 = reading(S + "more.box", "frame")
    capt = d.rows(S + "divider")
    chipb, e4 = reading(S + "filters.box", "frame")
    sgn, e_sg = reading(S + "empty.sign", "frame")
    sign_dropped = is_column() and not e_sg and sgn["h"] < 1       # a short room takes the round glyph away first (SearchPhoneDivider `dropsSign`): its block is then 0 high
    if (e1 and not sign_dropped) or e2 or e3:
        add("no-match-block-is-the-drawn-one", False, "NOT JUDGED: a frame is not served: %s" % (e1 or e2 or e3))
    else:
        if sign_dropped:
            circ = {"y": keyb["y"] - 318, "h": 72}      # no glyph: nothing of the circle is judged (its size and place only exist with it)
        cy = circ["y"] + circ["h"] / 2
        # The places are distances from the board's own numbers, never absolute points taken from a message: the key's top is the block's area less the circle's top
        # and half its disc under the circle's centre (508.5 - 154.5 - 36 = 318), and an open chips line takes its room (44 + 8) from the block; the circle's own height is
        # the board's 72 (kit.css `.empty .big`)
        chips_up = e4 is None                     # the chips line is shown: the block is shortened by its room
        want_gap = 318 - (52 if chips_up else 0)
        # On the closed Duo the page is the frame's content box (`content_w`, 382 wide on the real device), not frame 21's 402: the key stands 22 in from both sides
        # (so its width is the page's less 44) and the room above the keyboard is the Duo's own. The Duo boards (iphone-duo-s1 C4) draw the search with results only,
        # no no-match page, so the distance under the circle is NOT JUDGED there: the sizes, the 22 side and the closed line's 10 and 47 are the kit's and judged
        page = (d.row("iphone-frame.state") or {}).get("content_w") if is_column() else None
        if is_column():
            if not isinstance(page, (int, float)) or page <= 0:
                add("no-match-block-is-the-drawn-one", False, "NOT JUDGED: the closed Duo's page width (content_w) is not served by the frame's state row")
                page = None
            key_w, dist_ok, dist_words = (page - 44 if page else 358), True, "the distance under the circle is not judged on the closed Duo (its boards draw no no-match page)"
        else:
            key_w, dist_ok, dist_words = 358, abs((keyb["y"] - cy) - want_gap) <= 1, "the board gives 318, less 52 with the chips line shown: %s" % chips_up
        ok5 = abs(circ["h"] - 72) <= 1 and dist_ok
        ok6 = abs(keyb["h"] - 52) <= 1 and abs(keyb["x"] - 22) <= 1 and abs(keyb["w"] - key_w) <= 2 and abs(moreb["y"] - (keyb["y"] + keyb["h"] + 10)) <= 2
        # The list is a scroll view whose visible end is the chips line (the foot's inset). On the phone the block fits, so the closed line must end above the chips. On the
        # closed Duo with the keyboard up the room is smaller than the block: the closed line then lies wholly below the visible end (scrolled out, not drawn over the
        # chips), which is right; a line that begins above that end and ends below it would be cut or drawn over the chips and is red
        lstb, _e5 = reading(S + "list", "frame")
        scrolled_out = is_column() and e4 is None and lstb is not None and lstb["y"] + lstb["h"] <= chipb["y"] + 1 and moreb["y"] >= lstb["y"] + lstb["h"] - 1
        above_chips = e4 is not None or moreb["y"] + moreb["h"] <= chipb["y"] + 1 or scrolled_out
        ok7 = capt == [] and abs(moreb["h"] - 47) <= 1 and above_chips
        # the KEY is never cut: its box lies whole inside the visible page, whose end is the chips line while it is shown and the field's top with the keyboard up
        # (served facts: `filters.box`, the frame row's `find_field_y`); the closed line may follow it below the end
        frk = d.row("iphone-frame.state")
        ends = ([chipb["y"]] if e4 is None else []) + ([frk["find_field_y"]] if (frk.get("keyboard_h") or 0) > 0 and (frk.get("find_field_y") or 0) > 0 else [])
        key_whole = not ends or keyb["y"] + keyb["h"] <= min(ends) + 1
        ok6 = ok6 and key_whole
        if not (is_column() and page is None):
            red = [w for w, g in (("the circle's height or the key's distance under it", ok5), ("the key's size, side or the closed line's gap under it", ok6),
                                  ("a caption row is served over the closed line (rows %r) where the page draws none" % (capt,), capt == []), ("the key 'Search every account' is cut: its box (y %.0f to %.0f) runs past the visible page's end %s" % (keyb["y"], keyb["y"] + keyb["h"], min(ends) if ends else "none"), key_whole), ("the closed line is not 47 high", abs(moreb["h"] - 47) <= 1), ("the closed line stands over the chips line (it neither ends above them nor lies wholly below the list's visible end)", above_chips)) if not g]
            add("no-match-block-is-the-drawn-one", ok5 and ok6 and ok7,
                ("RED: " + "; ".join(red) + ". " if red else "") + "%s: the circle is %.0f high (drawn 72) and its centre %.0f; the key is x %.0f w %.0f y %.0f h %.0f (drawn 22, %.0f, 52 high) and stands %.0f under the circle's centre (%s); the closed line stands %.0f under it (drawn 10) and %.0f high (drawn 47); the caption over the closed line is absent: %s; the closed line ends above the chips line (%s)" % (
                    "closed Duo" if is_column() else "frame 21", circ["h"], cy, keyb["x"], keyb["w"], keyb["y"], keyb["h"], key_w, keyb["y"] - cy, dist_words, moreb["y"] - keyb["y"] - keyb["h"], moreb["h"], capt == [], "chips line not shown" if e4 else "chips y %.0f" % chipb["y"]))
    d.tap(S + "everywhere")
    add("search-every-account", had and [p for p in d.rows(S + "pill") if p["kind"] == "account"] == [] and state()["state"] != "idle",
        "with %s picked the no-match screen offers the button; it takes the account off and the same words are asked of every account: pills %r" % (ACCOUNT, d.rows(S + "pill")))

    # J2.8 / J5.4: the meaning model is not on the phone
    d.click("ai-setup.preview.meaning.missing")
    line = d.rows(S + "meaning")
    add("meaning-line-says-missing", len(line) == 1 and line[0]["state"] == "missing" and state()["meaning_missing"] is True, "the line shows while the model is missing: %r" % line)
    mbx, e_mb = reading(S + "meaning.box", "frame")
    lbx, e_lb = reading(S + "list", "frame")
    if e_mb or e_lb:
        add("meaning-notice-stands-whole", False, "NOT JUDGED: the notice's or the list's frame is not served: %s" % (e_mb or e_lb))
    else:
        # condition changed by ruling R12 (the lead, 24 Nov): the notice is the last line of the results, so on a short room it may stand below the visible end at rest.
        # It passes when it is one line (44.5 at most) AND (a) lies inside the list's visible box at rest, or (b) begins at or below the visible end at rest AND, after the
        # list's own scroll act (a tap on the notice, `iphone-search.meaning`: the reveal a tapped result uses), stands whole inside the visible box. ACROSS the end at
        # rest is FAIL; below the end with no scroll that brings it in whole is FAIL. Before R12 the case read only (a)
        l_end = lbx["y"] + lbx["h"]
        one_line = mbx["h"] <= 44.5
        rest_in = mbx["y"] >= lbx["y"] - 1 and mbx["y"] + mbx["h"] <= l_end + 1
        rest_below = mbx["y"] >= l_end - 1
        if one_line and not rest_in and rest_below:
            tapped_in = d.tap(S + "meaning")
            # round 4 (the lead's probe s90 read the notice IN after reading again; the case read once, at once, and saw it unmoved): wait until the list's offset
            # stands, two equal reads of the content's and the notice's top in a row, inside the check's 3 s bound, then judge; still unmoved then is FAIL
            settle_reads = settle_after_act()
            mb2, e_mb2 = reading(S + "meaning.box", "frame")
            lb2, e_lb2 = reading(S + "list", "frame")
            if e_mb2 or e_lb2:
                add("meaning-notice-stands-whole", False, "NOT JUDGED: after the list's scroll act the notice's or the list's frame is not served: %s" % (e_mb2 or e_lb2))
            else:
                in_after = tapped_in and mb2["h"] <= 44.5 and mb2["y"] >= lb2["y"] - 1 and mb2["y"] + mb2["h"] <= lb2["y"] + lb2["h"] + 1
                add("meaning-notice-stands-whole", in_after,
                    "ruling R12 (b): at rest the notice (y %.0f, %.0f high) begins at or below the list's visible end (y %.0f to %.0f); after the list's scroll act (tap answered %s) it stands at y %.0f to %.0f against the visible box y %.0f to %.0f: %s" % (
                        mbx["y"], mbx["h"], lbx["y"], l_end, tapped_in, mb2["y"], mb2["y"] + mb2["h"], lb2["y"], lb2["y"] + lb2["h"], "whole inside" if in_after else "NOT brought in whole") + " (read %d times until the offset stood)" % settle_reads)
        else:
            add("meaning-notice-stands-whole", one_line and rest_in,
                "ruling R12 (a): the notice's box (y %.0f, %.0f high; one line is 44 at most) lies inside the list's visible box (y %.0f to %.0f) at rest: %s" % (
                    mbx["y"], mbx["h"], lbx["y"], l_end, "so" if one_line and rest_in else ("taller than one line" if not one_line else "ACROSS the visible end")))
    edg, e_ed = reading(S + "edge", "frame")
    # ruling R13 (device probe s88/s89): with the chips open the list ends at the strip's top, so the foot edge is the list's own end, never a band inside the list
    if e_ed or e_lb:
        add("edge-is-the-lists-end", False, "NOT JUDGED: the edge's or the list's frame is not served: %s" % (e_ed or e_lb))
    else:
        add("edge-is-the-lists-end", edg["y"] >= lbx["y"] + lbx["h"] - 1.5,
            "ruling R13: the foot edge (y %.0f, %.0f high) stands at the list's end (y %.0f), no band counted inside the list for a strip that lies under it (strip open: %s)" % (
                edg["y"], edg["h"], lbx["y"] + lbx["h"], state()["strip"]))
    if e_ed or e_mb:
        add("notice-clear-of-the-edge", False, "NOT JUDGED: the edge's or the notice's frame is not served: %s" % (e_ed or e_mb))
    else:
        add("notice-clear-of-the-edge", not (mbx["y"] < edg["y"] - 1 and mbx["y"] + mbx["h"] > edg["y"] + 1), "at rest the notice (y %.0f to %.0f) does not cross the list's foot edge at y %.0f: it stands whole above it or begins below it" % (mbx["y"], mbx["y"] + mbx["h"], edg["y"]))
    # the notice against the frame's own foot: the list's visible end is the keyboard's top less `foot_cover` (PhoneFramePaneFoot.cover: the raised bar, its offers line when
    # offers stand, and the 8 above the keyboard; 0 with the keyboard down), less this part's own strip while it is open. The notice stands whole above that line or begins below it
    d.tap(S + "key.field")
    frc = keyboard_row()
    duo_like = is_column() or frc.get("arrangement") == "two-panes"
    ktop = next((frc[k] for k in ("keyboard_y", "keyboard_top") if isinstance(frc.get(k), (int, float)) and frc[k] > 0), None)
    if not duo_like:
        add("notice-stands-clear-of-the-frames-foot", NOT_FOR, "NOT FOR THIS LAUNCH: arrangement %r is not a Duo: the foot cover is a Duo's pane bar" % frc.get("arrangement"))
    elif e_mb:
        add("notice-stands-clear-of-the-frames-foot", NOT_FOR, "NOT FOR THIS LAUNCH: the notice is not shown (%s)" % e_mb)
    elif ktop is None or (frc.get("keyboard_h") or 0) <= 0 or not isinstance(frc.get("foot_cover"), (int, float)):
        add("notice-stands-clear-of-the-frames-foot", False, "the frame does not serve what the case needs with the keyboard up: keyboard_top %r, keyboard_h %r, foot_cover %r" % (ktop, frc.get("keyboard_h"), frc.get("foot_cover")))
    else:
        # ruling R13: this part's strip takes its served chips box (44, the device's s88), not the edge (now the list's end, 1 high) nor the 52 with the gap
        chp, e_chp = reading(S + "filters.box", "frame")
        own = (chp["h"] if (not e_chp and state()["strip"]) else 0)
        end_y = ktop - frc["foot_cover"] - own
        top_b, bot_b = mbx["y"], mbx["y"] + mbx["h"]
        add("notice-stands-clear-of-the-frames-foot", bot_b <= end_y + 1 or top_b >= end_y - 1,
            "keyboard top %.0f less the foot cover %.0f%s is the visible end y %.0f; the notice stands at y %.0f to %.0f: %s (a blank band under a short list is not judged: it is the page's own room)" % (
                ktop, frc["foot_cover"], (" and this part's strip %.0f" % own) if own else "", end_y, top_b, bot_b, "whole above it" if bot_b <= end_y + 1 else "below it" if top_b >= end_y - 1 else "CROSSING it"))
    add("meaning-line-words", len(line) == 1 and line[0]["text"] == NEW_SENTENCE and "Mac" not in line[0]["text"], "the line says it plainly for the phone: %r" % (line[:1] and line[0]["text"]))
    d.tap(S + "meaning.download")
    after_door = d.rows(S + "meaning")
    add("door-pressed", len(after_door) == 1 and after_door[0]["taps"] == 1, "the door was pressed once: %r" % (after_door[:1] and after_door[0]["taps"]))
    d.click("ai-setup.preview.meaning.ready")
    add("meaning-line-gone-when-ready", d.rows(S + "meaning") == [], "no line once the model is on the phone")
    d.click("ai-setup.preview.meaning.clear")

    # layout D, "the field searches, asks and runs commands": a command whose name holds the typed words is listed first among the results, and a tap runs it.
    # "Move to another account" opens the account list; a pick moves the focused mail and the search closes (the result meets the inbox)
    clear()
    d.type("move")
    cmds = until(lambda: d.rows(S + "commands"))
    first = (d.rows("iphone-inbox.list") or [{}])[0].get("id")
    add("commands-among-results", [c["title"] for c in cmds][:1] == ["Move to another account"], "typing 'move' lists the command 'Move to another account' among the results: %r" % [c["title"] for c in cmds])
    if cmds:
        d.tap(cmds[0]["ax"])
    moving = state()["moving"]
    accs = d.rows(S + "move")
    if accs:
        d.tap(S + "move.close")
        d.tap(cmds[0]["ax"])
        d.tap(accs[-1]["ax"])
    add("command-opens-the-account-list-and-moves", bool(moving) and len(accs) >= 2 and d.core("message/%s/account" % first) == accs[-1]["id"] and d.uistate().get("surface") == "iphone-inbox",
        "the line opens the account list (%d accounts), a pick moves the focused mail %s there and the search closes: account %r, surface %r" % (len(accs), first, d.core("message/%s/account" % first), d.uistate().get("surface")))
    # a new message to the person an offer names opens the composer over the search
    d.tap(S + "open")
    d.type(LETTERS)
    # the picture states "offers" and "pill" (phone-shots) do exactly this: open, type, no tap in the field. The keyboard is up, so Cancel stands and the
    # offers are drawn; the picture of the round at 3c33a3474 showed neither
    kb = until(lambda: d.rows(S + "suggest") and d.row(S + "field"))
    kbf = d.row(S + "field")
    add("open-and-type-keeps-the-keyboard", bool(kb) and kbf["cancel"] == S + "key.way-out" and kbf["foot"] == [] and bool(d.rows(S + "suggest")),
        "opening the search and typing %r with no tap in the field: Cancel %r, foot keys %r, offers %d" % (LETTERS, kbf["cancel"], kbf["foot"], len(d.rows(S + "suggest"))))
    # the field stays on screen above the keyboard (screen 19: one field at the foot, the offers over it). The frame of the field is read against the frame of
    # the whole screen: with the keyboard up the field's bottom edge stands at or above the keyboard's own top. The int12 picture had the
    # field at the bottom edge, under the keys, and no case saw it
    above("field-and-offers-above-the-keyboard", "offers (open, type %r; a short list)" % LETTERS)
    # the same read with a long list: the failure has shown only where the results do not fill the screen (offers, pill), never with many rows (command, idle)
    clear()
    d.type("move")
    until(lambda: d.rows(S + "commands"))
    above("field-above-the-keyboard-with-a-long-list", "command (type 'move'; a long list)")
    clear()
    d.type(LETTERS)
    until(lambda: d.rows(S + "suggest"))
    # round 5: this case FAILED with the list 60 pt below the foot on builds 4bb27f9d3 and e8f0c3e1b and passed with 0 on 09eb2d10f, 831090e10 and 306678704; this
    # part's files were the same on 4bb27f9d3, 09eb2d10f and 831090e10, so the 60 is not a steady place of these files. The offers have just appeared here and the
    # frame's foot cover grows with its offers line: the case read the two boxes once, at once. It now reads until the list's end and the foot's top stand (two equal
    # reads in a row, inside the check's 3 s bound), judges then, and prints the state it judged in. A list still under the foot then is FAIL
    n_reads, last, end_t = 0, ("start",), time.time() + 3.0
    while True:
        lst, why_l = reading(S + "list", "frame")
        foot, why_f = reading(S + "foot.box", "frame")
        n_reads += 1
        cur = (round((lst["y"] + lst["h"]) * 20) if lst else None, round(foot["y"] * 20) if foot else None)
        if cur == last or time.time() >= end_t:
            break
        last = cur
        if not hasattr(d, "m"):
            time.sleep(0.1)
    st_f = state()
    fr_f = (d.rows("iphone-frame.state") or [{}])[0]
    seen = "state %r, keyboard %r, chips strip %r, card: menu %r, moving %r, offers listed %d, the frame's find_raised %r, foot_cover %r; read %d times until both stood" % (
        st_f.get("state"), st_f.get("keyboard"), st_f.get("strip"), st_f.get("menu"), st_f.get("moving"), len(d.rows(S + "suggest")), fr_f.get("find_raised"), fr_f.get("foot_cover"), n_reads)
    if why_l or why_f:
        add("list-ends-above-the-foot", False, "NOT JUDGED: the list's or the foot's frame is not served: %s; %s" % (why_l or why_f, seen))
    else:
        over = (lst["y"] + lst["h"]) - foot["y"]
        add("list-ends-above-the-foot", over <= 1, "no result line stands under the chips, the cards or the field: the list (end %.0f) ends %.0f pt %s the foot's top edge (%.0f); %s" % (
            lst["y"] + lst["h"], abs(over), "below" if over > 0 else "above", foot["y"], seen))
    msg = until(lambda: [x for x in d.rows(S + "suggest") if x["kind"] == "message"])
    if msg:
        d.tap(msg[0]["ax"])
    add("new-message-offer-opens-the-composer", bool(msg) and msg[0]["title"] == "New message to " + SENDER and d.uistate().get("surface") == "iphone-composer",
        "the offer %r opens the composer: surface %r" % (msg[:1] and msg[0]["title"], d.uistate().get("surface")))
    leave_composer(d)
    # the composer took the field's focus; with the search on top again the keyboard comes back, Cancel stands and the foot keys are away
    back = until(lambda: d.row(S + "field").get("cancel") == S + "key.way-out" and d.row(S + "field"))
    seen = d.row(S + "field")
    add("keyboard-returns-after-the-composer", bool(back) and seen["foot"] == [],
        "after the composer closes the search's keyboard is up again: Cancel %r, foot keys %r, surface %r" % (seen["cancel"], seen["foot"], d.uistate().get("surface")))

    # screens 19 and 20: with the keyboard up the field carries Cancel; Return puts the keyboard away and the foot shows Mailboxes, the field and Compose
    clear()
    d.type(QUERY)
    until(res)
    up = d.row(S + "field")
    frs_up = keyboard_row()                                         # the keyboard's own box while it is up
    box_up, why_u = reading(S + "foot.field", "frame")
    kb_up = next((frs_up[k] for k in ("keyboard_y", "keyboard_top") if isinstance(frs_up.get(k), (int, float)) and frs_up[k] > 0), None)
    d.tap(S + "field.submit")
    box_dn, why_d = reading(S + "foot.field", "frame")
    down = d.row(S + "field")
    if why_u or why_d:
        add("field-rides-the-keyboard", False, "NOT JUDGED: the field's frame is not served: %s" % (why_u or why_d))
    elif kb_up is None or frs_up.get("keyboard_h") == 0:
        add("field-rides-the-keyboard", False, "NOT JUDGED: no keyboard box was seen in the frame's state row while the keyboard was up (keyboard_h %s); up: y %.0f h %.0f, down: y %.0f h %.0f" % (frs_up.get("keyboard_h", "not served"), box_up["y"], box_up["h"], box_dn["y"], box_dn["h"]))
    else:
        up_b, dn_b = box_up["y"] + box_up["h"], box_dn["y"] + box_dn["h"]
        add("field-rides-the-keyboard", up_b <= kb_up + 1 and dn_b > kb_up,
            "state results (type %r): with the keyboard up the field's bottom edge (%.0f) is %s the keyboard's own top (%.0f); with it down the field's bottom edge (%.0f) is %s it; up: y %.0f h %.0f, down: y %.0f h %.0f" % (
                QUERY, up_b, "above" if up_b <= kb_up + 1 else "BEHIND", kb_up, dn_b, "below" if dn_b > kb_up else "NOT below", box_up["y"], box_up["h"], box_dn["y"], box_dn["h"]))
    d.tap(S + "key.field")
    again = d.row(S + "field")
    add("foot-follows-the-keyboard", (up["cancel"], up["foot"], up["way_out"], down["cancel"], down["foot"], down["way_out"], again["cancel"]) == (S + "key.way-out", [], "Cancel", "", [S + "key.way-out", S + "key.field-key"], "Mailboxes", S + "key.way-out"),
        "the frame's foot keys: keyboard up: the way-out key is Cancel and no field key; down: the way-out key is Mailboxes and the field key Compose; back up: Cancel again: %r" % [(up["cancel"], up["foot"], up["way_out"]), (down["cancel"], down["foot"], down["way_out"]), again["cancel"]])
    keys_case(d, add, state, res)
    d.tap(S + "field.submit")
    d.tap(S + "key.field-key")
    add("foot-compose-opens-the-composer", d.uistate().get("surface") == "iphone-composer", "the pencil key opens the composer: surface %r" % d.uistate().get("surface"))
    if d.uistate().get("surface") == "iphone-composer":          # on the closed Duo the foot has no Compose key: no composer is open, and Cancel would be a click on nothing
        leave_composer(d)

    # every control tapped once, then close
    d.tap(S + "key.field")
    d.tap(S + "key.way-out")
    closed = (d.uistate().get("surface"), state()["state"], state()["text"])   # each value printed: phone rounds 5 and 6 failed with none of them shown
    add("close-returns-to-inbox", closed == ("iphone-inbox", "idle", ""), "the close control lands on the inbox with an empty field: surface %r, state %r, text %r" % closed)
    d.tap(S + "open")
    d.type(QUERY)
    until(res)
    d.tap(S + "field.submit")
    d.tap(S + "key.way-out")
    try:
        fr_now = (d.rows("iphone-frame.state") or [{}])[0]
        where = {k: fr_now.get(k) for k in ("surface", "keys", "find_raised", "find_focus", "find_flag", "keyboard_h")}
    except RuntimeError as e:
        where = {"refused": str(e)}
    add("foot-mailboxes-leaves-the-search", d.uistate().get("surface") == "iphone-mailboxes", "the tray key leaves the search for Mailboxes: surface %r; the screen's own row %r; the frame's state row %r; refusals so far %r" % (d.uistate().get("surface"), d.row(S + "field"), where, d.refused[-2:]))
    # `fixture reset` with a pill, typed words and the save card open: the very next command reads the search clean (the hook runs on the posting turn)
    d.tap(S + "open")
    d.type(LETTERS)
    snd = until(lambda: [x for x in d.rows(S + "suggest") if x["kind"] == "sender"])
    if snd:
        d.tap(snd[0]["ax"])
    d.type("print")
    until(res)
    if state()["state"] == "results":      # the setup's own step: no Save is drawn before the words have results
        d.tap(SAVE())
    before = ([p["kind"] for p in d.rows(S + "pill")], state()["text"], d.row(S + "save")["open"])
    d.raw("fixture", "reset")
    after = (d.uistate().get("surface"), [p["kind"] for p in d.rows(S + "pill")], state()["text"], d.row(S + "save")["open"], state()["state"])
    if not (before[0] and before[1] and before[2]):
        add("reset-clears-the-search-at-once", False, "NOT JUDGED: the setup did not reach a pill, typed words and the save card: %r" % (before,))
    else:
        add("reset-clears-the-search-at-once", after == ("iphone-inbox", [], "", False, "idle"),
            "before the reset: pills %r, text %r, save card open %s; the next commands after it read surface %r, pills %r, text %r, save card open %s, state %r" % (before + after))
    if is_column():
        # the closed Duo's own cases: every key of this screen reachable with the keyboard up and with it down (Save wherever the frame's design puts it), the field
        # above the keyboard (the three keyboard cases above), and the offers line not cut by the column
        d.tap(S + "open")
        d.type(QUERY)
        until(res)
        keyboard_row()                    # the field's focus arrives a layout pass after the door: a Return before it is undone by it
        up = d.row("iphone-frame.state")
        up_ok = up.get("keys", [])[:2] == [S + "key.way-out", S + "key.tools.0"] and S + "key.tools.1" in up.get("keys", []) and not up.get("mic")
        # Return is repeated until the SCREEN says the keyboard is down (its own flag, never a time), then the column is read once it lists Save; a screen that
        # keeps the keyboard up after three Returns is named in the line, not read as a column fault
        returns = 0
        while returns < 3 and state()["keyboard"] is not False:
            d.tap(S + "field.submit"); returns += 1
            until(lambda: state()["keyboard"] is False, secs=4.0)
        until(lambda: S + "key.tools.1" in d.row("iphone-frame.state").get("keys", []), secs=4.0)
        kb_after_return = state()["keyboard"]       # the column follows the act by a layout pass
        dn = d.row("iphone-frame.state")
        dn_ok = kb_after_return is False and S + "key.tools.1" in dn.get("keys", []) and not dn.get("mic")
        d.tap(SAVE()); sav = d.row(S + "save")["open"]
        d.tap(S + "save.cancel")
        add("duo-keys-reachable-up-and-down", up_ok and dn_ok and sav is True,
            "closed Duo (after %d Return(s) the screen's keyboard flag read %s): keyboard up, the column holds %r and Save is the column's third key (accessory %r); keyboard down (the screen says keyboard %s), the column holds %r (accessory %r); a press on Save opens the name card: %s" % (returns, kb_after_return, up.get("keys"), up.get("mic"), state()["keyboard"], dn.get("keys"), dn.get("mic"), sav))
        # a search limited to one account is reachable on the Duo too: the filter key is the column's `key.tools.0` (the phone's `iphone-search.filter` is not drawn there),
        # it opens the strip, and the Account chip opens its picker
        d.tap(S + "field.submit")
        had_strip = state()["strip"]
        d.tap(FILTER())
        opened = state()["strip"]
        d.tap(S + "filter.account")
        picker = state()["menu"] == "account"
        d.tap(S + "filter.menu.close")
        if opened and not had_strip:
            d.tap(FILTER())
        add("duo-filter-key-reaches-the-account-limit", opened and picker,
            "closed Duo: the column's filter key %r opens the strip (%s) and the Account chip opens its picker (%s); the phone's id %r is not drawn here" % (S + "key.tools.0", opened, picker, S + "filter"))
        # the closed Duo's room (about 374 above the keyboard, the page 382 wide): the empty block must stand whole above the keyboard's top, its title and, with one
        # account picked, the key; no Duo size is typed here: the room is read from the frame's keyboard box
        clear(); d.tap(S + "key.field"); d.type("zxqv")       # the keyboard was put down by the cases before: a tap in the field brings it up, the frame then serves its box
        until(lambda: d.rows(S + "empty"))
        ttl, e_t = reading(S + "empty.title", "frame")
        frd = keyboard_row()              # the keyboard's box is served once it is up
        ktop = next((frd[k] for k in ("keyboard_y", "keyboard_top") if isinstance(frd.get(k), (int, float)) and frd[k] > 0), None)
        if e_t or ktop is None:
            st_e = state()
            add("duo-empty-block-above-the-keyboard", False, "NOT JUDGED: the title's frame or the keyboard's box is not served: %s; at that read the screen was: surface %r, state %r, keyboard %r, text %r, empty rows %d (round 3: says whether the no-match page was reached)" % (
                e_t or "no keyboard box", d.uistate().get("surface"), st_e.get("state"), st_e.get("keyboard"), st_e.get("text"), len(d.rows(S + "empty"))))
        else:
            add("duo-empty-block-above-the-keyboard", ttl["y"] >= 0 and ttl["y"] + ttl["h"] <= ktop + 1,
                "closed Duo: the title 'No match' (y %.0f h %.0f) stands whole above the keyboard's top (%.0f)" % (ttl["y"], ttl["h"], ktop))
        clear(); d.tap(S + "key.field"); d.type(LETTERS)
        until(lambda: d.rows(S + "suggest"))
        line_b, e_l = reading(S + "find.offers", "frame")
        fr2 = d.row("iphone-frame.state")
        if e_l or not isinstance(fr2.get("column_x"), (int, float)):
            st_o = state()
            add("offers-line-not-cut-by-the-column", False, "NOT JUDGED: the offers line's frame or the column's box is not served: %s; at that read the screen was: surface %r, state %r, keyboard %r, text %r, offers listed %d, the frame's find_raised %r (round 3: says whether the offers line was up)" % (
                e_l or "column_x %r" % fr2.get("column_x"), d.uistate().get("surface"), st_o.get("state"), st_o.get("keyboard"), st_o.get("text"), len(d.rows(S + "suggest")), fr2.get("find_raised")))
        else:
            # the frame's `column_x/w` is the key layer, which spans the whole screen; the keys' strip is what lies outside the page's own box (`content_x/w`),
            # so the offers line is clear of the column when it stands inside that box
            if isinstance(fr2.get("content_x"), (int, float)) and (fr2.get("content_w") or 0) > 0:
                px, pw = fr2["content_x"], fr2["content_w"]
                clear_of = line_b["x"] >= px - 1 and line_b["x"] + line_b["w"] <= px + pw + 1
                add("offers-line-not-cut-by-the-column", clear_of, "the offers line (x %.0f w %.0f) stands inside the page's box (x %.0f w %.0f), so it does not cross the column outside it" % (line_b["x"], line_b["w"], px, pw))
            else:
                cx, cw = fr2["column_x"], fr2.get("column_w") or 0
                clear_of = line_b["x"] + line_b["w"] <= cx + 1 or line_b["x"] >= cx + cw - 1
                add("offers-line-not-cut-by-the-column", clear_of, "the offers line (x %.0f w %.0f) does not cross the column (x %.0f w %.0f)" % (line_b["x"], line_b["w"], cx, cw))
    tapped = {norm(a) for a in d.tapped}
    col = is_column()
    controls = [("key.tools.0" if c == "filter" else "key.tools.1" if c == "save" else c) for c in CONTROLS if not (col and c in ("key.field-key",))] if col else list(CONTROLS)
    miss = [c for c in controls if c not in tapped]
    refused = [r for r in d.refused if not (col and ("key.field-key" in r or ".foot." in r))]
    add("every-control-tapped", not miss and not refused, "%scontrols not tapped: %s; refused: %s" % ("closed Duo (the column's keys): " if col else "", miss or "none", refused[:2] or "none"))
    return out


# ---------------------------------------------------------------- the stand-in: the intended screen, in Python, for --selftest
def stem(w):
    for suf in ("iers", "ier", "ies", "ing", "es", "ed", "s", "y"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[:-len(suf)]
    return w


class Model(Socket):
    """The intended behaviour of the phone search over the J2 corpus. A mutant breaks exactly one thing."""

    STOP = {"the", "in", "a", "an", "of", "what", "my"}      # the small words of a question never decide a match while a content word is typed

    PEOPLE_OWN = "Assem Chammah"       # the owner is not a person the offers name
    ACCOUNTS = ["acc-01", "acc-02", "acc-03"]   # the accounts of the account list (the fixture's first three)

    def __init__(self, mutant="", column=False):
        self.m = mutant
        self.column = column                 # the closed Duo: the frame draws the column and this screen draws none of the three keys
        self.tapped, self.refused = set(), []
        self.surface, self.overlay = "iphone-inbox", None
        self.active, self.text, self.submitted = False, "", False
        self.strip, self.keyboard, self.moving, self.says_cmd = False, True, False, ""
        self.inbox = [m["id"] for m in MSGS][:3]
        self.account_of = {}
        self._reset_filters()
        self.menu, self.naming, self.name, self.says, self.saved = "", False, "", "", None
        self.recents, self.folders = [], []
        self.folder = None                   # an opened smart folder (its own rows under its token), never its rule as typed words
        self.meaning, self.taps, self.opened, self.hit, self.hold = "ready", 0, None, None, False
        self.noticed = False                 # the list's scroll act brought the notice in (ruling R12 (b))
        self.read = set()
        self.hitmsg = {}

    def _reset_filters(self):
        self.f = {"account": None, "sender": None, "date": None, "attachment": False, "domain": None, "extra": []}

    # ---- the search
    def _terms(self):
        low = self.text.lower()
        phrase = re.findall(r'"([^"]+)"', low)
        words = [w for w in re.findall(r"[a-z0-9]+", re.sub(r'"[^"]*"', " ", low)) if len(w) > 1]
        content = [w for w in words if w not in self.STOP]
        return (content or words), phrase

    def _att_text(self, name):
        a = AC.get(name)
        return a["text"] if a and a.get("state") == "indexed" and self.m != "attachment-content-not-read" else ""

    def _hay(self, m):
        if self.m == "attachment-not-searched":
            return m["subject"] + " " + m["body"] + " " + m["from_name"]
        return (m["subject"] + " " + m["body"] + " " + " ".join(m["attachments"]) + " " + " ".join(self._att_text(a) for a in m["attachments"]) + " " + m["from_name"])

    def _hit_in(self, m, words):
        toks = re.findall(r"[a-z0-9.,]+", self._hay(m).lower())
        return [w for w in words if any(t.startswith(stem(w)) for t in toks)]

    def _infix(self, m, words):
        """SPEC A149: a typed word of 4 letters or more also matches inside a longer word of the sender's name or address ("consultant" in "brightconsultants.example")."""
        if self.m == "whole-word-only":
            return []
        return [w for w in words if len(w) >= 4 and (w in m["from_name"].lower() or w in m["from"].lower())]

    def _covers(self, m, words):
        return set(self._hit_in(m, words)) | set(self._infix(m, words)) == set(words)

    def _name_hit(self, m, words):
        for a in m["attachments"]:
            if self.m == "unreadable-dropped" and AC.get(a, {}).get("state") == "unreadable":
                continue
            toks = re.findall(r"[a-z0-9.,]+", a.lower())
            if any(t.startswith(stem(w)) for w in words for t in toks):
                return a
        return None

    def _content_hit(self, m, words):
        for a in m["attachments"]:
            toks = re.findall(r"[a-z0-9.,]+", self._att_text(a).lower())
            if any(t.startswith(stem(w)) for w in words for t in toks):
                return a
        return None

    def _rows(self):
        if self.folder is not None:
            ids = self.folders[self.folder]["threads"]
            msgs = [m for m in MSGS if m["id"] in ids]
            seen_t, own = set(), []
            for m in msgs:
                if m["thread"] not in seen_t:
                    seen_t.add(m["thread"]); own.append(m)
            return own, own
        if self.text.strip() == "" and not any(self.f.values()):
            return [], []
        words, phrase = self._terms()
        hit = []
        for m in MSGS:
            ok = True
            if phrase:
                ok = all(re.search(r"(?<![a-z0-9.,/-])" + re.escape(p) + r"(?![a-z0-9])", (m["subject"] + " " + m["body"]).lower()) for p in phrase)
            elif words:
                ok = self._covers(m, words)   # every typed word (item 3bb3d817), a word also inside a longer word of the sender (SPEC A149)
            if ok:
                hit.append(m)
        if self.text == QUERY and self.m != "meaning-missing-hits":
            keep = set(EXP["meaning_query_must_include_threads"] + [EXP["meaning_query_semantic_only_thread"]])
            hit += [next(m for m in MSGS if m["thread"] == t) for t in sorted(keep) if t not in {h["thread"] for h in hit}]
        seen, rows, self.hitmsg = set(), [], {}
        for m in hit:
            if self.m == "one-row-per-message":
                rows.append(m)
                continue
            if m["thread"] in seen:
                continue
            seen.add(m["thread"])
            head = HEAD_OF[m["thread"]]
            self.hitmsg[m["thread"]] = head["id"] if head in hit else m["id"]
            rows.append(head)
        words_only = words if not phrase else []
        def key(m):
            hm = BY_ID[self.hitmsg.get(m["thread"], m["id"])]
            hits = self._hit_in(hm, words_only) if words_only else [None]
            score = len(hits) + (2 if self._name_hit(m, words_only) else 0)
            return (0 if hits else 1, -score)
        rows = sorted(rows, key=key) if words_only else rows
        cand = [m for m in rows if not self.f["account"] or m["account"] == self.f["account"]] if self.m != "account-filter-dead" else rows
        if self.f["date"] and self.m != "date-filter-dead":
            lim = "2026-%02d-01" % (MONTHS.index(self.f["date"]) + 1)
            cand = [m for m in cand if m["date"][:10] < lim]
        if self.f["attachment"] and self.m != "attachment-filter-dead":
            cand = [m for m in cand if m["attachments"]]
        if self.f["domain"] and self.m != "domain-filter-dead":
            cand = [m for m in cand if m["from"].lower().endswith("@" + self.f["domain"])]
        out = [m for m in cand if not self.f["sender"] or self.f["sender"].lower() in m["from_name"].lower()] if self.m != "sender-filter-dead" else cand
        for x in self.f["extra"]:
            if x["kind"] == "from":
                out = [m for m in out if m["from"].lower() == x["addr"]]
        if self.m == "waits-for-return" and not self.submitted:
            out = []
        return cand, out

    def _idle(self):
        return self.folder is None and self.text.strip() == "" and not any(self.f.values())

    def _state(self):
        cand, out = self._rows()
        if self.m == "idle-lists-results" and self._idle():
            return "idle", MSGS[:2]
        if self._idle():
            return "idle", []
        if self.hold and self.m != "skeleton-never-held":
            return "searching", []
        if self.m == "waits-for-return" and not self.submitted:
            return "searching", []
        if not out:
            return ("results", []) if self.m == "no-result-state-missing" else ("none", [])
        return "results", out

    def _info(self, m):
        """What one row says about why it is listed: part, where the passage is from, the bold letters, the attachment."""
        words, phrase = self._terms()
        w = words if not phrase else []
        hm = BY_ID[self.hitmsg.get(m["thread"], m["id"])]
        part = "match" if (phrase or self._covers(hm, w) or not w or m["id"] in getattr(self, "_force_match", ())) else "related"   # every typed word (item 3bb3d817)
        name, content = self._name_hit(m, w), self._content_hit(m, w)
        att = name or content
        if self.m == "paperclip-everywhere" and m["attachments"]:
            att = m["attachments"][0]
        if self.m == "row-names-no-attachment":
            att = None
        says = None
        if name and AC.get(name, {}).get("state") == "not-downloaded":
            says = None if self.m == "not-downloaded-silent" else EXP["not_downloaded_note"]
        elif name and AC.get(name, {}).get("state") == "unreadable":
            says = "name only, this kind of file cannot be read"
        elif content and not name:
            says = "in the attachment"
        matched = "attachment-name" if name else "attachment-content" if content else "subject" if self._hit_in({**m, "body": "", "attachments": [], "from_name": ""}, w) else "body" if part == "match" else "meaning"
        found, line = "", ""
        if part == "related":
            found, line = "text", "\u201c" + hm["body"][:60] + "\u201d"
        elif w and not self._hit_in({**m, "body": "", "attachments": [], "from_name": ""}, w) and not self._hit_in({**m, "subject": "", "body": "", "attachments": []}, w):
            if att:
                found, line = "attachment", att + ((" " + self._att_text(att)) if content and not name else "")
            elif hm["id"] == m["id"]:
                found, line = "text", hm["body"][:90]
            else:
                found, line = "thread", "%s \u00b7 %s %s" % (hm["from_name"], hm["date"][:10], hm["body"][:60])
        if self.m == "found-missing":
            found, line = "", ""
        bold = []
        if part == "match" and w and self.m != "no-bold":
            for src in (m["from_name"], m["subject"]):
                bold += [mm.group(0) for x in w for mm in re.finditer(re.escape(stem(x)) + r"[A-Za-z0-9]*", src, re.I) if mm.start() == 0 or not src[mm.start() - 1].isalnum()]
        if part == "match" and w and self.m != "no-bold":
            bold += [x for x in self._infix(m, w) if x not in [b.lower() for b in bold]]
        return {"part": part, "attachment": att, "attachment_says": says, "matched_in": matched, "found": found, "found_line": line, "bold": bold, "hit": hm["id"]}

    def _marks(self, m):
        if self.m == "no-marks":
            return []
        words, phrase = self._terms()
        if phrase:
            return [x for p in phrase for part in p.split() for x in re.findall(re.escape(part), m["subject"] + " " + m["body"], re.I)] if self.m != "figure-not-highlighted" else []
        toks = re.findall(r"[A-Za-z0-9]+", m["subject"] + " " + m["body"])
        got = [t for t in toks if any(t.lower().startswith(stem(w)) for w in words)]
        if self.m == "meaning-row-tinted" and not got:
            return ["print"]
        return got

    def _rule(self):
        parts = []
        if self.f["sender"]:
            parts.append('from:"%s"' % self.f["sender"])
        if self.f["domain"]:
            parts.append("from:@%s" % self.f["domain"])
        if self.f["date"]:
            parts.append("before %s" % self.f["date"].capitalize())
        if self.f["attachment"]:
            parts.append("has attachment")
        parts += [("from:\"%s\"" % x["addr"]) if x["kind"] == "from" else "after:2026-01-01" for x in self.f["extra"]]
        return " ".join(parts + ([self.text.strip()] if self.text.strip() else []))

    def _line_visible(self):
        if self.m == "meaning-line-never":
            return False
        return self.active and not self._idle() and (self.meaning != "ready" or self.m == "line-stays-when-ready")

    def _offers(self):
        """'From domain <domain>' for the word being typed: the domains of the corpus's senders that start with it, most mail first."""
        words = self.text.split()
        if self.m == "domain-offer-missing" or not words or self.text[-1:].isspace():
            return []
        letters = words[-1].lstrip("@").lower()
        if not letters:
            return []
        people, mails = {}, {}
        for m in MSGS:
            a = m["from"].lower()
            if m["from_name"] == "Assem Chammah" or not a.split("@")[1].startswith(letters):
                continue
            people.setdefault(a.split("@")[1], set()).add(a)
            mails[a.split("@")[1]] = mails.get(a.split("@")[1], 0) + 1
        return [(d, len(people[d])) for d in sorted(mails, key=lambda x: (-mails[x], x))[:2]]

    def _people(self, letters):
        """The people the typed letters start (PeopleRead): a word of their name starts with them, the owner left out, two at most."""
        seen, out = set(), []
        for m in MSGS:
            if m["from_name"] == self.PEOPLE_OWN or m["from"].lower() in seen:
                continue
            if any(w.lower().startswith(letters) for w in m["from_name"].split()):
                seen.add(m["from"].lower())
                out.append((m["from_name"], m["from"].lower()))
        return out[:2]

    def _suggestions(self):
        """The offers above the field: a sender, a domain, a file, the year, a new message to the first person (SearchPhoneSuggest)."""
        plain = self.text.strip()
        if not plain or self.naming:
            return []
        out, msg = [], []
        words = self.text.split()
        if not self.text[-1:].isspace() and words:
            last = words[-1].lstrip("@").lower()
            people = self._people(last) if last else []
            if self.m != "offers-missing":
                for name, addr in people:
                    out.append({"id": "sender." + addr, "kind": "sender", "title": "From " + name, "detail": addr, "replaces": words[-1], "value": addr, "name": name})
            if self.m != "domain-offer-missing":
                for dm, n in self._offers():
                    out.append({"id": "domain." + dm, "kind": "domain", "title": "From domain " + dm, "detail": "1 person" if n == 1 else "%d people" % n, "replaces": words[-1], "value": dm})
            if people:
                msg.append({"id": "message." + people[0][1], "kind": "message", "title": "New message to " + people[0][0], "detail": people[0][1], "replaces": "", "value": people[0][1]})
        if self.m != "offers-missing":
            if not self.f["attachment"]:
                out.append({"id": "file", "kind": "file", "title": "Has a file", "detail": "", "replaces": "", "value": ""})
            if not any(x["kind"] == "year" for x in self.f["extra"]):
                out.append({"id": "year", "kind": "year", "title": "This year", "detail": "", "replaces": "", "value": ""})
        return out + msg

    def _pills(self):
        f, out = self.f, []
        if self.folder is not None:
            out.append({"kind": "folder", "label": self.folders[self.folder]["name"]})
        if f["account"]:
            out.append({"kind": "account", "label": f["account"]})
        if f["sender"]:
            out.append({"kind": "sender", "label": "From %s" % f["sender"]})
        if f["domain"]:
            out.append({"kind": "domain", "label": "From @%s" % f["domain"]})
        if f["date"]:
            out.append({"kind": "date", "label": "Before %s" % f["date"].capitalize()})
        if f["attachment"]:
            out.append({"kind": "attachment", "label": "Has a file"})
        out += [{"kind": x["id"], "label": x["label"]} for x in f["extra"]]
        if self.m == "typed-from-makes-a-pill" and self.text.lower().startswith("from "):
            out.append({"kind": "sender", "label": "From c"})
        return out

    def _commands(self):
        q = self.text.strip().lower()
        if len(q) < 2 or self.m == "commands-left-out":
            return []
        return [{"id": "command:move", "title": "Move to another account", "detail": "Mail"}] if q in "move to another account" else []

    def _senders_idle(self):
        seen, out = set(), []
        for m in sorted(MSGS, key=lambda x: x["date"], reverse=True):
            if m["from_name"] and m["from_name"] not in seen:
                seen.add(m["from_name"])
                out.append(m["from_name"])
        return out[:5]

    # ---- the socket
    def _apply_reset(self):
        self.active, self.surface, self.overlay, self.text, self.submitted = False, "iphone-inbox", None, "", False
        self.naming, self.name, self.says, self.menu = False, "", "", ""
        self.strip, self.keyboard, self.moving, self.says_cmd = False, True, False, ""
        self._reset_filters()

    def raw(self, verb, *a):
        pending, self._late = getattr(self, "_late", False), False
        out = self._raw(verb, *a)
        if pending:
            self._apply_reset()      # the broken copy: the reset hook ran a turn late, after the command that followed it had been answered
        return out

    def _raw(self, verb, *a):
        a = [str(x) for x in a]
        if verb == "fixture":
            if a[:1] == ["reset"]:
                if self.m == "reset-late":
                    self._late = True
                else:
                    self._apply_reset()
            return {"ok": True}
        if verb == "type":
            if self.naming:
                self.name += a[0]
            else:
                self.text += a[0]
                if self.m in ("foot-60-late", "foot-60-steady"):      # the case's own step: LETTERS typed right after the 'move' list
                    self._foot_late = (1 if self.m == "foot-60-late" else 10 ** 6) if (a[0] == LETTERS and getattr(self, "_last_typed", "") == "move") else 0
                    self._last_typed = a[0]
                if self.m in ("nil-overlay-on-panes",) and self.overlay == "iphone-thread":
                    self.overlay = None      # the broken copy: open() at the next appear writes the overlay away
            return {"ok": True}
        if verb == "uistate":
            if self.m == "welcome-up":
                return {"ok": True, "state": {"surface": "iphone-welcome-accounts", "overlay": None}}      # the broken start: the app stands on its welcome
            return {"ok": True, "state": {"surface": self.surface, "overlay": self.overlay}}
        if verb == "measure":
            if self.m == "measure-refused":
                return {"ok": False, "error": "not judged: no frame within INTERACTION_MEASURE_WAIT_S"}
            if a[0] == "iphone-search.empty.sign":
                return {"ok": True, "frame": {"x": 0, "y": 200, "w": 402, "h": 86}}
            if a[0] == "iphone-search.edge":
                if self.m == "edge-band-device":      # the device probe s88 on today's files: list y 0 to 208, the edge a 52 band from 156
                    return {"ok": True, "frame": {"x": 0, "y": 156, "w": 382, "h": 52}}
                return {"ok": True, "frame": {"x": 0, "y": 479, "w": 402, "h": 1}}      # ruling R13: the edge is the list's end (list y 100 to 480)
            if a[0] == "iphone-search.idle.people.box":
                return {"ok": True, "frame": {"x": 0, "y": 420 if self.m == "people-over-edge" else 200, "w": 402, "h": 120 if self.m == "people-over-edge" else 100}}
            if a[0] == "iphone-search.meaning.box":
                if not self._line_visible():
                    return {"ok": False, "error": "no frame: the notice is not shown"}
                if self.m == "notice-unmoved-263":      # the device run of build 306678704 (lead-r2 log line 222): list y 0 to 208, the notice at 263 before and after the act
                    return {"ok": True, "frame": {"x": 12, "y": 263, "w": 358, "h": 44}}
                if self.m == "notice-late":      # the device probe s90: the notice comes in, but a read at once after the act still sees it at rest
                    if self.noticed:
                        self._late_reads = getattr(self, "_late_reads", 0) + 1
                    return {"ok": True, "frame": {"x": 12, "y": 420 if self.noticed and self._late_reads > 1 else 500, "w": 378, "h": 44}}
                if self.m in ("notice-across-end", "notice-below-scrolled-in", "notice-unreachable"):      # ruling R12: the list's visible box is y 100 to 480
                    y = 460 if self.m == "notice-across-end" else (420 if self.noticed else 500)
                    return {"ok": True, "frame": {"x": 12, "y": y, "w": 378, "h": 44}}
                return {"ok": True, "frame": {"x": 12, "y": 460 if self.m == "meaning-three-lines" else (460 if self.m == "card-over-edge" else (430 if self.m == "card-over-foot" else (222 if self.m == "notice-under-bar" else 300))), "w": 378, "h": 120 if self.m == "meaning-three-lines" else 44}}
            if a[0] == "iphone-search.list":
                if self.m in ("notice-unmoved-263", "edge-band-device"):
                    return {"ok": True, "frame": {"x": 0, "y": 0, "w": 382, "h": 208}}
                return {"ok": True, "frame": {"x": 0, "y": 100, "w": 402, "h": 700 if self.m == "list-under-field" else 380}}
            if a[0] in ("iphone-search.ground", "iphone-search.screen"):
                return {"ok": True, "frame": {"x": 0, "y": 0, "w": 402, "h": 874}}
            if a[0] == "iphone-search.foot.box":
                if self.m in ("foot-60-late", "foot-60-steady") and getattr(self, "_foot_late", 0) > 0:      # round 5: the device's 60 (list end 480, foot 420)
                    if self.m == "foot-60-late":
                        self._foot_late -= 1      # one read late, then the place stands
                    return {"ok": True, "frame": {"x": 0, "y": 420, "w": 402, "h": 0}}
                return {"ok": True, "frame": {"x": 0, "y": 300 if self.m == "foot-over-list" else (600 if self.m == "bar-under-field" else 480), "w": 402, "h": 300}}      # the broken copy: the foot lies over the list
            if a[0] == "iphone-search.empty.title":
                return {"ok": True, "frame": {"x": 40, "y": 600 if self.m == "empty-under-keyboard" else 200, "w": 200, "h": 26}}
            if a[0] == "iphone-search.empty.circle":
                return {"ok": True, "frame": {"x": 165, "y": 260 if self.m != "empty-block-high" else 190, "w": 72, "h": 72}}
            if a[0] == "iphone-search.everywhere.box":
                return {"ok": True, "frame": {"x": 22, "y": (614 if self.m == "key-not-lifted" else (740 if self.m == "key-cut" else 614 - (52 if self.strip else 0))), "w": (358 if self.m == "duo-key-phone-wide" or not self.column else (200 if self.m == "offers-under-column" else 318) - 44), "h": 52}}
            if a[0] == "iphone-search.more.box":
                return {"ok": True, "frame": {"x": 0, "y": 750 if self.m == "line-under-chips" else (470 if self.m == "duo-line-straddles" else (676 - (52 if self.strip else 0))), "w": 402, "h": 47}}
            if a[0] == "iphone-search.filters.box":
                if not self.strip:
                    return {"ok": False, "error": "no frame: the chips line is not shown"}
                return {"ok": True, "frame": {"x": 0, "y": 764, "w": 402, "h": 44}}
            if a[0] == "iphone-search.find.offers":
                return {"ok": True, "frame": {"x": 0, "y": 470, "w": 318 if self.column else 402, "h": 44}}
            if a[0].startswith("iphone-search.suggest."):
                return {"ok": True, "frame": {"x": 12, "y": 300 if self.m == "offers-in-page" else 474, "w": 120, "h": 36}}      # the broken copy: the chip stands in the page
            if a[0] == "iphone-search.save.sheet.box":
                return {"ok": True, "frame": {"x": 8, "y": 280, "w": 386, "h": 250}}
            if a[0] == "iphone-search.save.confirm.box":
                return {"ok": True, "frame": {"x": 200, "y": 470, "w": 180, "h": 44}}
            if self.naming and self.column and a[0] == "iphone-search.key.way-out" and self.m != "duo-foot-over-sheet":
                return {"ok": True, "frame": {"x": 402, "y": 300, "w": 69, "h": 69}}      # the closed Duo's way-out stands in the column beside the page, at the sheet's height, not over it
            if self.naming and a[0] in ("iphone-search.foot.field", "iphone-search.key.way-out", "iphone-search.key.field-key"):
                if self.m in ("foot-over-sheet", "duo-foot-over-sheet"):
                    return {"ok": True, "frame": {"x": 12, "y": 480, "w": 378, "h": 56}}     # the broken copy: the page's foot drawn over the sheet
                return {"ok": False, "error": "no frame: the foot is not drawn while the sheet is up"}
            if a[0] == "iphone-search.foot.field":
                bottom = 874 - (34 if self.m == "field-under-keyboard" or not self.keyboard else 336)      # the broken copy: the stack as tall as the screen, the field under the keys
                return {"ok": True, "frame": {"x": 12, "y": bottom - 56, "w": 378, "h": 56}}
            if a[0] == "iphone-search.skeleton":
                return {"ok": True, "frame": {"x": 0, "y": 120, "w": 402, "h": 20 if self.m == "skeleton-too-small" else 456}}
            return {"ok": False, "error": "no measurement at %s" % a[0]}
        if verb == "core":
            p = a[1].split("/")
            if p == ["smart_folder", "count"]:
                return {"ok": True, "value": len(self.folders)}
            if len(p) == 3 and p[0] == "message" and p[2] == "read":
                return {"ok": True, "value": p[1] in self.read}
            if len(p) == 3 and p[0] == "message" and p[2] == "account":
                return {"ok": True, "value": self.account_of.get(p[1])}
            f = {x["id"]: x for x in self.folders}.get(p[1] if len(p) > 1 else "")
            if f and p[2] == "rule":
                return {"ok": True, "value": f["rule"]}
            if f and p[2] == "threads":
                return {"ok": True, "value": f["threads"]}
            return {"ok": True, "value": None}
        if verb == "click":
            return self._click(a[0])
        if verb == "rows":
            return {"ok": True, "rows": self._read(a[0])}
        return {"ok": False, "error": "no verb %s" % verb}

    def _click(self, ax):
        k = ax.replace("iphone-search.", "")
        ok = {"ok": True}
        no = {"ok": False, "error": "no click target %s" % ax}
        self._via_key = False
        # the frame's foot (SearchPhoneKeys.set): its keys carry the frame's ids; the stand-in keeps its own names for the acts behind them
        if self.naming and k in ("key.field", "key.way-out", "key.tools.0", "key.tools.1"):
            return no            # as the app: with the name card open the screen gives the frame no keys (SearchPhoneKeys.set is nil), so no key door answers
        if k == "key.field":
            k = "field"
        elif k == "find.clear":
            k = "field.clear"
        elif k == "key.way-out":
            if self.column:
                k = "close"; self._via_key = True      # in the column the way-out key is Cancel whatever the keyboard does
            else:
                k = "close" if self.keyboard else "foot.mailboxes"
        elif k == "key.tools.0":
            if not self.column or self.m == "duo-filter-dead":
                return no
            k = "filter"; self._via_key = True
        elif k == "key.tools.1":
            k = "save"
            self._via_key = True
        elif k == "key.field-key":
            k = "foot.compose"
        elif k in ("close", "field", "field.clear", "foot.mailboxes", "foot.compose"):
            return no            # the old ids of the screen's own field and keys: no longer drawn, no longer acts
        if self.m == "control-missing" and k == "filter.attachment.clear":
            return no
        if ax == "iphone-composer.key.way-out":      # unit D4: the new message's Cancel in the closed Duo's column (ComposerPhoneKeys.swift:65)
            if self.overlay != "iphone-composer" or not self.column:
                return no
            self.overlay, self.surface = None, "iphone-search" if self.active else "iphone-inbox"
            return ok
        if ax == "iphone-composer.cancel":
            if self.overlay != "iphone-composer" or self.column:
                return no          # a click on nothing: no composer stands, or on a Duo the page's Cancel is not registered (ComposerPhoneFeature.swift:90)
            if self.overlay == "iphone-composer":
                self.overlay, self.surface = None, "iphone-search" if self.active else "iphone-inbox"
                if self.m == "keyboard-stays-down-after-composer":
                    self.keyboard = False       # the field lost its focus under the sheet and nothing gave it back
            return ok
        # every act has its drawn control: the strip's controls exist while it is open, Cancel while the keyboard is up, the foot's keys while it is down
        if re.fullmatch(r"filter\.(account|sender|date|attachment)(\.clear)?", k) and not self.strip:
            return no
        if k == "close" and ((not self.keyboard and not self.column) or (self.column and not self._via_key)):      # the closed Duo's Cancel is always there; the phone's only while the keyboard is up
            return no
        if k in ("save.confirm", "save.cancel") and not self.naming:
            return no
        if k == "field.clear" and not self.text:
            return no
        if ax.startswith("ai-setup.preview.meaning."):
            self.meaning = ax.rsplit(".", 1)[1] if ax.rsplit(".", 1)[1] != "clear" else "ready"
            return ok
        if k == "open":
            self.active, self.surface, self.text, self.overlay, self.hold = True, "iphone-search", "", None, False
            self.folder = None
            self.strip, self.keyboard, self.moving, self.says_cmd = False, self.m != "open-drops-keyboard", False, ""
            self._reset_filters()
            return ok
        if k == "field":
            self.keyboard = True
            return ok
        if k == "filter":
            if self._state()[0] in ("results", "none") and (not self.column or self._via_key):
                if self.m != "filter-dead":
                    self.strip = not self.strip
                    self.menu = "" if not self.strip else self.menu
                return ok
            return no
        if k in ("foot.mailboxes", "foot.compose"):
            if self.keyboard or self.column:
                return no
            if k == "foot.mailboxes":
                self.active, self.surface, self.text, self.hold = False, "iphone-mailboxes", "", False
            else:
                self.overlay, self.surface = "iphone-composer", "iphone-composer"
            return ok
        if k.startswith("suggest."):
            sugs = self._suggestions()
            i = int(k.rsplit(".", 1)[1])
            if not self.keyboard or self.menu or self.moving or i >= len(sugs):
                return no
            s = sugs[i]
            if s["kind"] == "message":
                self.overlay, self.surface = "iphone-composer", "iphone-composer"
                return ok
            if self.m != "offer-tap-no-pill" and not (s["kind"] == "file" and self.m == "file-offer-no-filter"):
                if s["kind"] == "domain":
                    self.f["domain"] = s["value"]
                elif s["kind"] == "file":
                    self.f["attachment"] = True
                elif s["kind"] == "year":
                    self.f["extra"].append({"id": "extra.year", "label": "This year", "kind": "year"})
                else:
                    self.f["extra"].append({"id": "extra.from." + re.sub(r"[^a-z0-9]", "-", s["value"]), "label": s["title"], "kind": "from", "addr": s["value"]})
                if s["replaces"] and self.text.rstrip().endswith(s["replaces"]):
                    self.text = self.text.rstrip()[: -len(s["replaces"])].rstrip()
            return ok
        if k.startswith("commands."):
            i = int(k.rsplit(".", 1)[1])
            cmds = self._commands()
            if i >= len(cmds):
                return no
            if self.m != "move-list-dead":
                self.moving, self.says_cmd = True, ""
            return ok
        if k == "move.close":
            if not self.moving:
                return no
            self.moving = False
            return ok
        if k.startswith("move."):
            i = int(k.rsplit(".", 1)[1])
            if not self.moving or i >= len(self.ACCOUNTS):
                return no
            if self.m != "move-list-dead" and self.inbox:
                self.account_of[self.inbox[0]] = self.ACCOUNTS[i]
            self.moving = False
            self.active, self.surface, self.text, self.hold = False, "iphone-inbox", "", False
            self._reset_filters()
            return ok
        if k == "everywhere":
            if not (self._state()[0] in ("none", "results") and self.f["account"]):
                return no
            if self.m != "everywhere-dead":
                self.f["account"] = None
            return ok
        if k.startswith("folder."):
            i = int(k.rsplit(".", 1)[1])
            if self._state()[0] != "idle" or i >= len(self.folders):
                return no
            if self.m == "folder-as-words":
                self.text = self.folders[i]["rule"]       # the broken copy: the rule sentence typed as words (today's reading)
            else:
                self.folder, self.text = i, ""
            return ok
        if k.startswith("person."):
            names = self._senders_idle()
            i = int(k.rsplit(".", 1)[1])
            if self._state()[0] != "idle" or i >= len(names):
                return no
            self.f["sender"] = names[i]
            return ok
        mm = re.fullmatch(r"pill\.(.+)\.remove", k)
        if mm:
            kind = mm.group(1)
            if kind not in [p["kind"] for p in self._pills()]:
                return no
            if kind == "folder":
                self.folder = None
            elif kind.startswith("extra."):
                self.f["extra"] = [x for x in self.f["extra"] if x["id"] != kind]
            elif not (kind == "domain" and self.m == "domain-pill-stays"):
                self.f[kind] = False if kind == "attachment" else None
            return ok
        if k == "close":
            if self.m != "close-stays":
                # as the app: the search closes under an open thread and the surface is the screen on top (PhoneNav.surfaceName)
                on_top = "iphone-thread" if self.overlay == "iphone-thread" else "iphone-inbox"
                self.active, self.surface, self.text, self.hold = False, on_top, "", False
                if self.m == "nil-overlay-at-close":
                    self.overlay = None      # the broken copy: the close writes the overlay away
                self.folder = None
                self._reset_filters()
            return ok
        if ax == "iphone-thread.back":
            if self.m != "thread-back-dead" and self.overlay == "iphone-thread":
                self.overlay, self.surface = None, "iphone-search" if self.active else "iphone-inbox"
            return ok
        if k == "skeleton.hold":
            self.hold = True
            return ok
        if k == "skeleton.release":
            self.hold = False
            return ok
        if k == "field.clear":
            if self.m != "field-clear-keeps-text":
                self.text = ""
            return ok
        if k == "field.submit":
            if self.text.strip():
                if self.m != "recent-not-kept":
                    self.recents = [self.text] + [r for r in self.recents if r != self.text]
                self.submitted = True
                if self.m not in ("foot-never-rests", "return-keeps-keyboard"):
                    self.keyboard = False
            return ok
        if k in ("filter.account", "filter.sender", "filter.date"):
            kind = k.split(".")[1]
            if self.m != "menu-never-opens":
                self.menu = "" if self.menu == kind else kind
            return ok
        if k == "filter.attachment":
            if self.m != "attachment-filter-dead":
                self.f["attachment"] = not self.f["attachment"]
            return ok
        if re.fullmatch(r"filter\.(account|sender|date|attachment|domain)\.clear", k):
            kind = k.split(".")[1]
            if self.m != "clear-does-not-widen" and not (kind == "domain" and self.m == "domain-pill-stays"):
                self.f[kind] = False if kind == "attachment" else None
            self.menu = ""
            return ok
        if k == "filter.menu.close":
            self.menu = ""
            return ok
        if k.startswith("filter.account."):
            self.f["account"] = None if k.endswith(".all") else k.split(".", 2)[2]
            self.menu = ""
            return ok
        if k.startswith("filter.sender."):
            senders = self._senders()
            i = int(k.rsplit(".", 1)[1])
            if i < len(senders):
                self.f["sender"] = senders[i]
            self.menu = ""
            return ok
        if k.startswith("filter.date."):
            self.f["date"] = k.rsplit(".", 1)[1]
            self.menu = ""
            return ok
        if k.startswith("results."):
            st, out = self._state()
            i = int(k.split(".")[1])
            if i < len(out) and self.m != "open-does-nothing":
                self.overlay, self.surface, self.opened = "iphone-thread", "iphone-thread", out[i]["id"]
                self.keyboard = False      # rule N4.1 (unit N4): a result opened puts the keyboard down until a tap on the field
                self.hit = self._info(out[i])["hit"] if self.m != "opened-hit-missing" else out[i]["id"]
                if self.m != "open-does-not-mark-read":
                    self.read.add(out[i]["id"])
                self.recents = [self.text] + [r for r in self.recents if r != self.text]
                if self.m == "text-lost-on-open":
                    self.text = ""
            return ok
        if k.startswith("recent."):
            i = int(k.split(".")[1])
            if i < len(self.recents):
                self.text = self.recents[i]
            return ok
        if k == "save":
            st = self._state()[0]
            if not (st == "results" or (st == "none" and self.m == "no-match-keeps-save")) or (self.column and not getattr(self, "_via_key", False)):
                return no           # no match: no Save is drawn (the drawing's screen 21), so there is no act either
            if self._rule() and self.m != "save-dead":
                self.naming, self.name, self.says, self.saved = True, "", "", None
            return ok
        if k == "save.cancel":
            self.naming, self.name, self.says = False, "", ""
            return ok
        if k == "save.confirm":
            n = self.name.strip()
            if not n:
                self.says = "Give the folder a name"
            elif any(x["name"].lower() == n.lower() for x in self.folders) and self.m != "save-duplicate-allowed":
                self.says = "the name exists already"
            else:
                st, out = self._state()
                self.folders.append({"id": "sf-%d" % (len(self.folders) + 1), "name": n, "rule": self._rule(), "threads": [m["id"] for m in out]})
                self.naming, self.name, self.says, self.saved = False, "", "", n
            return ok
        if k == "meaning.download":
            if self._line_visible() and self.m != "door-dead":
                self.taps += 1
            return ok
        if k == "meaning":
            if not self._line_visible():
                return no
            self.noticed = self.m != "notice-unreachable"      # the broken copy: the tap answers but the list does not move
            return ok
        return no

    def _senders(self):
        cand, out = self._rows()
        seen = []
        for m in cand:
            if m["from_name"] not in seen:
                seen.append(m["from_name"])
        return seen

    def _read(self, ax):
        S = "iphone-search."
        st, out = self._state()
        # the real engine's two answers: the first read of a new text lists the word matches only (stage "words", no related mail), the next reads are "ranked"
        if ax in (S + "results", S + "header"):
            if self.text != getattr(self, "_t", None):
                self._t, self._n = self.text, 0
            self._n += 1
        words_stage = getattr(self, "_n", 2) == 1 and ax in (S + "results", S + "header") and self.m != "ranked-at-once" and bool(self.text.strip())
        if self.m == "no-model" and not words_stage:
            out = [m for m in out if self._info(m)["part"] == "match"]      # no model: the first send is the answer, nothing is marked related
        if self.m == "ranked-never" and ax in (S + "results", S + "header") and self.text.strip():
            words_stage = True
        self._force_match = set()
        if words_stage:
            keep = [m for m in out if self._info(m)["part"] == "match"]
            if not keep:                  # a first answer is never empty while the words hit something: the best word hit stands as a match until the ranking comes
                keep = out[:1]
                self._force_match = {m["id"] for m in keep}
            out = keep
        infos = [self._info(m) for m in out]
        n_match = len([i for i in infos if i["part"] == "match"])
        n_rel = len(infos) - n_match
        if ax == S + "state":
            return [{"state": st, "active": self.active, "text": self.text, "count": len(out), "meaning": self.meaning,
                     "meaning_missing": self._line_visible(), "naming": self.naming, "menu": self.menu, "opened": self.opened, "opened_hit": self.hit,
                     "strip": self.strip, "keyboard": self.keyboard, "moving": self.moving, "column": self.column, "pills": len(self._pills()),
                     "suggestions": len(self._suggestions()), "commands": len(self._commands())}]
        if ax == S + "field":
            resting = not self.keyboard and not self.column
            cancel = S + "key.way-out" if self.keyboard and not self.column else ""
            if self.m == "duo-keys-twice" and self.column:
                cancel = S + "key.way-out"
            return [{"text": self.text, "placeholder": "Search or type a command", "cancel": cancel,
                     "way_out": "" if self.column else "Cancel" if self.keyboard else "Mailboxes",
                     "foot": [S + "key.way-out", S + "key.field-key"] if resting else []}]
        if ax == "iphone-frame.state" and self.column and self.overlay == "iphone-composer":
            # unit D4: the new message over the search hands its Cancel and Send to the column; the screen under it gives the frame no key
            return [{"mode": "column", "arrangement": "own", "keys": ["iphone-composer.key.way-out", "iphone-composer.key.act"], "foot_cover": 0, "dim_on": False,
                     "screen_x": 0, "screen_y": 0, "screen_w": 402, "screen_h": 874, "content_x": 0, "content_w": 318, "keyboard_h": 0}]
        if ax == "iphone-frame.state":
            keys = [S + "key.way-out", S + "key.tools.0"] + ([S + "key.tools.1"] if st == "results" and self.m not in ("save-dropped", "save-down-dropped") and not (self.m == "save-keyboard-up-dropped" and self.keyboard) else []) if self.column else []
            acc = ""
            return [{"mode": "column" if self.column else "none", "arrangement": "own" if self.column else "two-panes", "keys": keys, "mic": acc, "foot_cover": (246 if self.m == "notice-under-bar" else 62) if self.keyboard else 0, "dim_on": bool(self.naming), "dim_box": [0, 0, 402, 874] if self.m != "own-dim" else [0, 0, 318, 874], "screen_x": 0, "screen_y": 0, "screen_w": 402, "screen_h": 874, "find_fields_drawn": 0 if (self.naming or self.m == "duo-foot-over-sheet") else 1, "column_x": 0, "column_w": 402, "content_x": 0, "content_w": 318 if self.m != "offers-under-column" else 200, "find_field_y": 788, "find_field_h": 52, "find_raised": True, "find_focus": self.keyboard,
                     "find_flag": self.keyboard, "ground_y": 62, "ground_h": 476,
                     **({} if self.m == "frame-row-lacks-keyboard" else {"keyboard_y": 538, "keyboard_top": 538, "keyboard_h": 336 if (self.keyboard or self.naming) else 0, "device_h": 874})}]
        if ax == "iphone-inbox.list":
            return [{"id": i} for i in self.inbox]
        if ax == S + "pill":
            return [{"kind": p["kind"], "label": p["label"]} for p in self._pills()]
        if ax == S + "suggest":
            return [{"ax": S + "suggest.%d" % i, **{k: v for k, v in s.items() if k != "name"}} for i, s in enumerate(self._suggestions())]
        if ax == S + "commands":
            return [{"ax": S + "commands.%d" % i, **c, "says": ""} for i, c in enumerate(self._commands())]
        if ax == S + "move":
            return [{"ax": S + "move.%d" % i, "id": a, "title": a} for i, a in enumerate(self.ACCOUNTS)] if self.moving else []
        if ax == S + "folder":
            return [{"ax": S + "folder.%d" % i, "id": f["id"], "title": f["name"], "rule": f["rule"]} for i, f in enumerate(self.folders)]
        if ax == S + "person":
            return [{"ax": S + "person.%d" % i, "title": n} for i, n in enumerate(self._senders_idle())]
        if ax == S + "idle":
            if st != "idle" or self.m == "idle-lists-nothing":
                return []
            return [{"recent": len(self.recents), "folders": len(self.folders), "people": len(self._senders_idle())}]
        if ax == S + "filters":
            labels = {"account": self.f["account"], "sender": self.f["sender"], "date": self.f["date"], "attachment": self.f["attachment"]}
            rows = []
            for kind, v in labels.items():
                on = bool(v)
                label = {"sender": "From %s" % v, "date": "Before %s" % str(v or "").capitalize(), "attachment": "Has a file", "account": str(v)}[kind] if on else kind.capitalize()
                if self.m == "chip-not-shown":
                    on = False
                rows.append({"kind": kind, "on": on, "label": label})
            if self.f["domain"]:
                rows.insert(2, {"kind": "domain", "on": True, "label": "From @%s" % self.f["domain"]})
            return rows
        if ax == S + "filter.menu":
            if self.menu == "sender":
                return [{"id": str(i), "title": n} for i, n in enumerate(self._senders())]
            return []
        if ax == S + "results":
            res = []
            for m, i in zip(out, infos):
                row = {"id": m["id"], "thread": m["thread"], "account": m["account"], "account_name": m["account"], "sender": m["from_name"],
                       "subject": m["subject"], "highlights": self._marks(BY_ID[i["hit"]] if i["found"] else m), "attachment": i["attachment"], "attachment_says": i["attachment_says"],
                       "matched_in": i["matched_in"], "found": i["found"], "found_line": i["found_line"], "bold": i["bold"], "hit_message": i["hit"]}
                if self.m != "part-missing":
                    row["part"] = i["part"]
                res.append(row)
            return res
        if ax == S + "header":
            line = "1 conversation" if len(out) == 1 else "%d conversations" % len(out)   # a mutant: the old line that counted every row
            if self.m != "count-line-counts-conversations":
                line = count_line(n_match, n_rel) if self.meaning == "ready" else ("No match" if n_match == 0 else "1 match" if n_match == 1 else "%d matches" % n_match) + " \u00b7 " + "Search by meaning is off"
            own = not self.column or self.m == "duo-keys-twice"      # the broken copy: the screen draws its own keys while the frame draws them in the column
            return [{"count": line, "stage": "words" if words_stage else ("no_model" if self.m == "no-model" else "ranked"), "matches": n_match, "related": n_rel, "rest": 0, "filter": S + "filter" if own else "",
                     "save": S + "save" if (st == "results" or (st == "none" and self.m == "no-match-keeps-save")) and own else ""}] if st in ("results", "none") else []
        if ax == S + "divider":
            if self.m == "caption-row-on-no-match" and st in ("results", "none") and n_match == 0 and n_rel == 0:
                return [{"title": "Other mails, by date", "before": 0}]      # the broken copy: a row for a caption the no-match page does not draw
            return [{"title": "Related", "before": n_match}] if n_rel and self.m != "related-line-missing" else []
        if ax == S + "domain":
            if self.m == "domain-offer-missing":
                return []
            return [{"domain": dm, "title": "From domain", "people": "1 person" if n == 1 else "%d people" % n, "chip": "From @%s" % dm} for dm, n in self._offers()]
        if ax == S + "skeleton":
            return [{"loading": st == "searching" and not out and self.m != "skeleton-never"}]
        if ax == "iphone-thread.attachments":
            if self.overlay != "iphone-thread" or self.m == "thread-no-attachments":
                return []
            return [{"ax": "iphone-thread.attachments.%d" % i, "name": n} for i, n in enumerate(BY_ID[self.opened]["attachments"])]
        if ax == S + "empty":
            if st != "none":
                return []
            line = "No mail holds \u201c%s\u201d. Check the words%s." % (self.text.strip(), ", or search every account" if self.f["account"] else "")
            return [{"title": "Nothing matches" if self.m == "no-result-title-old" else "No match", "line": line,
                     "everywhere": S + "everywhere" if self.f["account"] else ""}]
        if ax == S + "recent":
            return [{"text": r} for r in self.recents]
        if ax == S + "meaning":
            if not self._line_visible():
                return []
            words = NEW_SENTENCE if self.m != "meaning-line-for-mac" else NEW_SENTENCE.replace("iPhone", "Mac")
            return [{"state": self.meaning if self.meaning != "ready" else "missing", "text": words, "taps": self.taps}]
        if ax == S + "save":
            return [{"open": self.naming, "text": self.name, "says": self.says, "saved": self.saved, "rule": self._rule()}]
        return []

    def settle(self):
        pass


# ---------------------------------------------------------------- selftest
MODEL_MUTANTS = {          # mutant -> the case that must go red
    "notice-under-bar": "notice-stands-clear-of-the-frames-foot",
    "card-over-foot": "notice-stands-clear-of-the-frames-foot",
    "card-over-edge": "notice-clear-of-the-edge", "people-over-edge": "idle-people-clear-of-the-edge",
    "nil-overlay-at-close": "close-keeps-the-mail-beside-the-list",
    "nil-overlay-on-panes": "open-keeps-the-mail-beside-the-list",
    "meaning-three-lines": "meaning-notice-stands-whole", "notice-across-end": "meaning-notice-stands-whole", "notice-unreachable": "meaning-notice-stands-whole", "notice-unmoved-263": "meaning-notice-stands-whole", "edge-band-device": "edge-is-the-lists-end", "foot-60-steady": "list-ends-above-the-foot",
    "folder-as-words": ("idle-folder-lists-its-own-rows", "idle-folder-shows-its-name-as-a-token"),
    "waits-for-return": "results-while-typing", "one-row-per-message": "grouped-by-thread", "no-marks": "matched-words-marked",
    "open-does-nothing": "opens-a-result", "text-lost-on-open": "text-kept-after-open", "thread-back-dead": "text-kept-after-open", "sender-filter-dead": "sender-narrows",
    "account-filter-dead": "account-narrows", "date-filter-dead": "date-narrows", "attachment-filter-dead": "attachment-narrows",
    "clear-does-not-widen": "clear-restores", "no-result-state-missing": "no-result-says-so", "meaning-line-never": "meaning-line-says-missing",
    "meaning-line-for-mac": "meaning-line-words", "door-dead": "door-pressed", "line-stays-when-ready": "meaning-line-gone-when-ready",
    "save-dead": "save-opens-the-name", "save-duplicate-allowed": "save-refuses-a-taken-name", "close-stays": "close-returns-to-inbox",
    "idle-lists-results": "idle-before-typing", "recent-not-kept": "submit-keeps-a-recent", "chip-not-shown": "chip-shows-its-value",
    "menu-never-opens": "picker-opens", "control-missing": "every-control-tapped", "count-line-counts-conversations": "count-line-and-no-footer",
    "part-missing": "matches-related-and-the-closed-line",
    "skeleton-never": "skeleton-on-the-same-frame", "skeleton-too-small": "skeleton-fills-the-pane",
    "meaning-row-tinted": "meaning-only-row-tints-nothing", "paperclip-everywhere": "paperclip-only-where-the-match-is-in-the-attachment",
    "typed-from-makes-a-pill": "typed-from-makes-no-pill", "field-clear-keeps-text": ("field-shows-only-the-exact-query", "photo-query-in-the-field"),
    "figure-not-highlighted": "figure-highlighted", "attachment-not-searched": "photo-message-ranks-first", "row-names-no-attachment": "photo-attachment-named-in-the-row",
    "attachment-content-not-read": "photo-found-by-what-it-shows", "not-downloaded-silent": "not-downloaded-row-says-so",
    "unreadable-dropped": "unreadable-kind-searched-by-name-and-says-so",
    "open-does-not-mark-read": "open-marks-read", "thread-no-attachments": "open-shows-the-attachment", "related-line-missing": "related-line-above-related-mail",
    "found-missing": "passage-line-names-its-source", "opened-hit-missing": "opens-the-mail-with-the-passage", "no-bold": "typed-letters-are-bold-on-a-match",
    "whole-word-only": "typed-word-matches-inside-a-longer-word", "domain-offer-missing": "domain-offered-with-its-people", "domain-filter-dead": "domain-pill-keeps-only-that-domain", "domain-pill-stays": "domain-pill-comes-off",
    "no-result-title-old": "no-result-says-so",
    "idle-lists-nothing": "idle-lists-recent-folders-people", "filter-dead": "filters-listed", "offers-missing": "offers-above-the-field",
    "offer-tap-no-pill": "offer-tap-makes-a-pill", "file-offer-no-filter": "file-offer-narrows", "commands-left-out": "commands-among-results",
    "move-list-dead": "command-opens-the-account-list-and-moves", "everywhere-dead": "search-every-account", "foot-never-rests": "foot-follows-the-keyboard",
    "no-match-keeps-save": "no-match-has-no-save", "empty-block-high": "no-match-block-is-the-drawn-one", "caption-row-on-no-match": "no-match-block-is-the-drawn-one", "line-under-chips": "no-match-block-is-the-drawn-one", "key-not-lifted": "no-match-block-is-the-drawn-one", "offers-in-page": "offer-is-pressed-from-the-frames-line", "foot-over-sheet": "save-sheet-covers-the-foot", "reset-late": "reset-clears-the-search-at-once", "field-under-keyboard": ("field-above-the-keyboard-at-open", "field-and-offers-above-the-keyboard", "field-above-the-keyboard-with-a-long-list", "field-rides-the-keyboard"), "foot-over-list": "list-ends-above-the-foot", "open-drops-keyboard": ("open-and-type-keeps-the-keyboard", "open-takes-the-focus"),
    "keyboard-stays-down-after-composer": ("keyboard-returns-after-the-composer", "foot-follows-the-keyboard"),
}
COLUMN_MUTANTS = {"empty-under-keyboard": "duo-empty-block-above-the-keyboard", "duo-keys-twice": "keys-follow-the-frame", "save-dropped": "save-reachable-with-the-keyboard-up", "save-down-dropped": "duo-keys-reachable-up-and-down", "save-keyboard-up-dropped": "save-reachable-with-the-keyboard-up", "bar-under-field": "bar-ends-above-the-field", "own-dim": "save-sheet-dim-is-the-frames", "list-under-field": "list-ends-at-the-field-top", "key-cut": "no-match-block-is-the-drawn-one", "duo-line-straddles": "no-match-block-is-the-drawn-one", "return-keeps-keyboard": "duo-keys-reachable-up-and-down", "duo-key-phone-wide": "no-match-block-is-the-drawn-one", "duo-foot-over-sheet": "save-sheet-covers-the-foot", "offers-under-column": "offers-line-not-cut-by-the-column", "duo-filter-dead": "duo-filter-key-reaches-the-account-limit"}       # judged on the closed Duo's stand-in (the frame draws the column)
NOT_JUDGED_MUTANTS = {"no-model": ("meaning-and-words-found", "meaning-only-row-tints-nothing", "related-line-above-related-mail"),
                      "ranked-never": ("meaning-and-words-found", "related-line-above-related-mail", "matches-related-and-the-closed-line", "typed-letters-are-bold-on-a-match"),
                      "frame-row-lacks-keyboard": ("field-rides-the-keyboard", "field-and-offers-above-the-keyboard", "field-above-the-keyboard-with-a-long-list", "field-above-the-keyboard-at-open"),
                      "measure-refused": ("skeleton-fills-the-pane", "field-and-offers-above-the-keyboard", "list-ends-above-the-foot", "field-rides-the-keyboard", "field-above-the-keyboard-with-a-long-list", "field-above-the-keyboard-at-open")}   # a refused measure is NOT JUDGED, never a pass or a fail
SOURCE_MUTANTS = [          # (name, file key, regex, replacement, the check that must go red)
    ("model-marker-dropped", "mstore", r"if cancelled \|\| ModelDisk\.isReady\(spec, in: directory\) \{ markWanted\(false\) \}", "markWanted(false)", "model-download-continues"),
    ("model-part-ignored", "mstore", r"        adoptPart\(\)\n", "", "model-part-is-wanted"),
    ("model-on-any-network", "mphone", r"!p\.isExpensive && !p\.isConstrained", "true", "model-by-itself-on-wifi-only"),
    ("model-failure-forgotten", "mstore", r"if let why = keptSentence\(\) \{", "if let why = Optional<String>.none {", "model-failure-kept"),
    ("zero-related-again", "Parts", r"        if let words = meaningNotRun \{ return[^\n]*\n", "", "search-says-the-models-state"),
    ("model-try-unlogged", "mphone", r"ui: model try=", "ui: model ", "model-facts-served"),
    ("letter-reads-store", "Acts", r"(func typedChanged\(\) \{\n\s*guard active else \{ return \}\n)", r'\1        _ = app.core.state(path: "search/recent")\n', "letter-reads-no-store"),
    ("build-on-main", "Search", r'SearchPhoneJob\.ask\("build"\) \{ let b = Self\.make\(input, core: core\); return \{ SearchPhoneJob\.landBuild\(b\) \} \}',
     "SearchPhoneJob.landBuild(Self.make(input, core: core))", "build-off-the-main-thread"),
    ("older-build-lands", "job", r"        guard built\.gen == gen else \{ buildsDropped &\+= 1; return \}\n", "", "older-build-dropped"),
    ("open-reads-store", "Model", r"(public func open\(\) -> Bool \{\n)", r"\1        corpus = SearchMacModel.everyRow(app)\n", "open-reads-after-first-frame"),
    ("search-line-missing", "job", r"PhoneActLog\.searchRest\(", "_ = (", "search-facts-served"),
    ("search-job-not-waited", "firstrows", r"while busy \|\| searchBusy \{", "while busy {", "search-job-held-and-waited"),
    ("literal-text", "Results", r"SearchPhoneHeader\(model: model, line: model.countLine\)", 'Text("Results found"); SearchPhoneHeader(model: model, line: model.countLine)', "no-literal-text"),
    ("network-call", "Search", r"func subscribe\(\) \{", 'func subscribe() { _ = URLSession.shared', "no-network"),
    ("reads-app-folder", "Acts", r"func reloadRecents\(\) \{", 'func reloadRecents() { _ = "Application Support"', "no-private-reads"),
    ("sleeps-on-typing", "Acts", r"await Task\.yield\(\)", "try? await Task.sleep(for: .milliseconds(80))", "nothing-waits"),
    ("search-in-the-key", "Acts", r"(func typedChanged\(\) \{\n\s*guard active else \{ return \}\n)", r"\1        refresh()\n", "typing-never-waits"),
    ("read-skips-settle", "Acts", r"(func settle\(\) \{\n)(.*?)(        refresh\(\)\n)", r"\1\2        _ = 0\n", "read-settles-first"),
    ("id-dropped", "Sheet", r'\.accessibilityIdentifier\("iphone-search\.save\.cancel"\)', "", "every-control-has-id"),
    ("click-dropped", "Feature", r'"iphone-search\.field\.submit": \{ _ in s\.active && s\.submit\(\) \},\n', "", "every-control-has-click"),
    ("file-too-long", "Row", r"\Z", "\n" * 220, "file-size"),
    ("edge-strip", "Row", r"\.background \{ ZStack \{\n            PhoneGround\.list", ".border(Color.red).background { ZStack {\n            PhoneGround.list", "no-edge-strip"),
    ("unknown-sentence", "Sheet", r'Words\.text\("Name the smart folder"\)', 'Words.text("Name this folder please")', "strings-in-catalogue"),
    ("unlisted-number", "Row", r"static let skeletonBarHeight: CGFloat = 9", "static let skeletonBarHeight: CGFloat = 9\n    static let zzNew: CGFloat = 3", "new-numbers-listed"),
    ("door-is-own", "Save", r"AISetupDoors\.fix\(\.meaning\)", "()", "meaning-door-is-ai-setup"),
    ("own-search", "Search", r"SearchEngine\.fromHits", "SearchEngineX.fromHits", "same-search-as-mac"),
    ("own-domain-offers", "Suggest", r"SearchSuggest\.build\(draft", "OwnSuggest.build(draft", "domain-offers-are-the-macs"),
    ("own-related-line", "Parts", r"SearchResultsList\.titles\(related", "OwnTitles.titles(related", "related-line-is-the-macs"),
    ("own-passage", "Found", r"r\.senderMarks\.map", "SearchEngine.wordRanges(r.row.senderName).map", "passage-is-the-engines"),
    ("commands-own-run", "Commands", r"PalettePhoneModel\.shared\.runOutside", "OwnRun.run", "commands-are-the-palettes"),
    ("offers-in-page", "Keys", r"pills: pills, offers: offers\)", "pills: pills)", "offers-go-to-the-frames-line"),
    ("no-submit", "Keys", r"submit: \{ _ = s\.submit\(\) \}, pills: pills", "pills: pills", "return-and-pills-go-to-the-frames-field"),
    ("pills-outside", "Keys", r"submit: \{ _ = s\.submit\(\) \}, pills: pills", "submit: { _ = s.submit() }, pills: []", "return-and-pills-go-to-the-frames-field"),
    ("no-frame-field", "Keys", r"keys: keys, find: find\)", "keys: keys)", "keys-registered-once-with-the-frame"),
    ("own-field", "Bar", r"VStack\(spacing: PhoneMetrics\.barGap\) \{\n", "VStack(spacing: PhoneMetrics.barGap) {\n            TextField(\"x\", text: $app.typed)\n", "keys-registered-once-with-the-frame"),
    ("inner-stack", "Screen", r"ZStack\(alignment: \.bottom\) \{", "NavigationStack(root: 0) { Color.clear }; ZStack(alignment: .bottom) {", "one-navigation-stack"),
    ("focus-guard-on-surface", "Keys", r"set: \{ if s\.active \{ s\.fieldFocus\(\$0\) \} \}", "set: { if AppModel.shared.surface == surface { s.fieldFocus($0) } }", "focus-write-keyed-on-the-search-being-up"),
    ("hand-over-no-fallback", "Found", r"if let own = ReaderPassage\.of\(r\) \{ return own \}\n        guard r\.found == nil, r\.attachmentName == nil, let p = plainLine\(r, terms: terms\), !p\.marks\.isEmpty else \{ return nil \}", "return ReaderPassage.of(r)\n        let p: (line: String, marks: [Range<String.Index>]) = (\"\", [])", "opened-result-hands-over-its-passage"),
    ("terms-copied", "Acts", r"terms: handOverTerms\)", "terms: SearchPhoneWords.terms(engineQuery(includingSender: true)))", "hand-over-terms-have-one-home"),
    ("chips-counted-twice", "Model", r"var ownFoot: CGFloat \{ filtersOpen \? SearchPhoneMetrics\.stripRoom : 0 \}", "var ownFoot: CGFloat { (filtersOpen ? SearchPhoneMetrics.stripRoom : 0) + PhoneMetrics.roundButton }", "foot-counts-only-this-parts-strip"),
    ("strip-not-counted", "Model", r"var ownFoot: CGFloat \{ filtersOpen \? SearchPhoneMetrics\.stripRoom : 0 \}", "var ownFoot: CGFloat { 0 }", "foot-counts-only-this-parts-strip"),
    ("phrase-split", "Words", r'\.joined\(separator: " "\)\.lowercased\(\)\)\.map \{ \[\$0\] \} \?\? \[\]', '.map { String($0).lowercased() }) ?? []', "quoted-phrase-is-handed-over-whole"),
    ("line-at-the-field-top", "Screen", r"PhoneFramePaneFoot\.cover\(keys\) \* frameState\.scale", "0", "list-ends-at-the-frames-foot-line"),
    ("no-passage", "Acts", r"passage: SearchPhoneFound\.handOver\(results\[index\], terms: handOverTerms\), ", "", "opened-result-hands-over-its-passage"),
    ("english-months", "Rows", r'Words\.text\("Before %@", SearchPhoneFilters\.shown\(\$0\)\)', 'Words.text("Before %@", $0)', "month-names-in-the-catalogue-language"),
    ("idle-line-short", "Idle", r"\.frame\(minHeight: PhoneMetrics\.roundButton\)\.contentShape\(Rectangle\(\)\)", ".contentShape(Rectangle())", "idle-lines-are-44-high"),
    ("selected-mark-yellow", "Row", r"selected \? WhooshPalette\.onAccent\.color\(scheme\)\.opacity\(SearchPhoneMetrics\.chipTint\) : ", "", "selected-row-mark-stays-readable"),
    ("notice-three-lines", "Cards", r"\.lineLimit\(1\)\.fixedSize\(horizontal: true, vertical: false\)", "", "meaning-notice-is-one-line"),
    ("row-stays-cut", "Results", r"proxy\.scrollTo\(id\)", "_ = id", "tapped-row-scrolls-whole-into-view"),
    ("nil-overlay-on-panes", "Model", r"if !mailBesideTheList \{ app\.overlay = nil \}(\n        app\.surface = \"iphone-search\")", r"app.overlay = nil\1", "open-keeps-the-mail-on-two-panes"),
    ("nil-overlay-at-close", "Model", r"if !mailBesideTheList \{ app\.overlay = nil \}(      // two panes[^\n]*\n        app\.surface = \"iphone-inbox\")", r"app.overlay = nil\1", "close-keeps-the-mail-on-two-panes"),
    ("sentence-can-cut", "Cards", r"ViewThatFits\(in: \.horizontal\)", "Group", "meaning-sentence-is-never-cut"),
    ("save-needs-the-phase", "Save", r"!results\.isEmpty && !ruleWords", "phase == .results && !ruleWords", "save-shows-as-soon-as-rows-are-listed"),
    ("passage-not-windowed", "Row", r"SearchPhoneFound\.plainLine\(result, terms: SearchPhoneModel\.shared\.handOverTerms\)\.map \{ \(\$0\.line, \$0\.marks\) \} \?\? ", "", "row-passage-comes-from-the-macs-rule"),
    ("no-rest-edge", "Results", r"SearchPhoneMeaningCard\(model: model\)\.padding\(\.top, WhooshSpacing\.s8\)\.transition\(\.opacity\)\.searchRest\(\)", "SearchPhoneMeaningCard(model: model)", "list-foot-has-one-edge-and-rest-elements-clear-it"),
    ("measured-state", "Results", r"\.scrollIndicators\(\.hidden\)", ".onGeometryChange(for: CGFloat.self) { $0.size.height } action: { _ = $0 }.scrollIndicators(.hidden)", "no-state-fed-by-a-measured-frame"),
    ("meaning-card-in-bar", "Results", r"if model\.meaningLineVisible \{ SearchPhoneMeaningCard\(model: model\)\.padding\(\.top, WhooshSpacing\.s8\)\.transition\(\.opacity\)\.searchRest\(\) \}", "", "meaning-card-scrolls-with-the-results"),
    ("old-french-mail", "catalogue", r"Aucun e-mail ne contient « %@ ». Vérifiez les mots\.", "Aucun mail ne contient « %@ ». Vérifiez les mots.", "no-result-french-says-e-mail"),
    ("old-german-mail", "catalogue", r"Keine Mail enthält „%@“\. Prüfen Sie die Wörter\.", "Keine E-Mail enthält „%@“. Prüfen Sie die Wörter.", "no-result-sentences-name-a-mail-as-the-mac-does"),
    ("command-detail-repeats", "Commands", r"if !c\.detail\.isEmpty, c\.detail\.trimmingCharacters\(in: \.whitespaces\)\.caseInsensitiveCompare\(c\.title\.trimmingCharacters\(in: \.whitespaces\)\) != \.orderedSame", "if !c.detail.isEmpty", "command-line-never-repeats-its-word"),
    ("meaning-card-cut", "Cards", r"\.foregroundStyle\(WhooshPalette\.label\)\.fixedSize\(horizontal: false, vertical: true\)", ".foregroundStyle(WhooshPalette.label).lineLimit(3)", "meaning-card-shows-every-line"),
    ("opened-not-selected", "Row", r"DuoPanesActs\.searchSelected\(AppModel\.shared\) == row\.messageId", "SearchPhoneModel.shared.openedMessageId == row.messageId", "opened-result-is-drawn-selected"),
    ("edge-blur-on", "Results", r"scrollEdgeEffectHidden\(true, for: \.bottom\)", "scrollEdgeEffectHidden(false, for: .bottom)", "chips-line-stands-on-the-pages-ground"),
    ("inset-on-the-scroll-view", "Screen", r"VStack\(spacing: 0\) \{ SearchPhoneResults\(model: model\)(?:\.padding\(\.bottom, belowField\))? \}\s*\.frame\([^)]*\)(?:\s*\.onGeometryChange[^\n]*)?", "SearchPhoneResults(model: model)", "foot-is-the-lists-inset"),
    ("foot-over-the-list", "Screen", r"\.safeAreaInset\(edge: \.bottom, spacing: 0\) \{", ".overlay(alignment: .bottom) {", "foot-is-the-lists-inset"),
    ("model-renamed", "Save", r"the search model is not on this iPhone", "the meaning model is not on this iPhone", "model-name-is-the-macs"),
    ("initials-disc", "Idle", r"PhonePersonMark\(name: name, people: true\)", "Circle().fill(PhoneGround.trackFill).frame(account: PhoneAccounts.of(", "idle-people-wear-the-inbox-tile"),
    ("sentence-one-language-short", "catalogue", r'("Name the smart folder": \{.*?)"zh-Hans"', r'\1"zh-Hans-gone"', "strings-in-catalogue"),
    ("notice-id-dropped", "Cards", r"\n        \.id\(Self\.scrollId\)", "", "notice-tap-brings-it-in-whole"),
    ("strip-taken-twice", "Divider", r"let pageRoom = room\b", "let pageRoom = room - stripTake", "no-match-room-is-the-lists-own"),
    ("bare-magnifier", "Divider", r"\.background\(Circle\(\)\.fill\(WhooshPalette\.accent\.opacity\(SearchPhoneMetrics\.chipTint\)\)\)", "", "no-match-magnifier-in-an-accent-disc"),
    ("idle-tall-line", "Idle", r"\.padding\(\.vertical, SearchPhoneMetrics\.idleLineVertical\)", ".frame(minHeight: PhoneMetrics.accountRow)", "idle-lines-are-frame-18s"),
    ("foot-stays-over-sheet", "Keys", r"guard s\.active, !s\.naming else \{ return nil \}", "guard s.active else { return nil }", "sheet-covers-the-foot"),
    ("row-chevron", "Row", r"Text\(PhoneTime\.words\(row\.receivedAtMs\)\)\.phoneText\(PhoneType\.footnote\)", 'Image(systemName: "chevron.right"); Text(PhoneTime.words(row.receivedAtMs)).phoneText(PhoneType.footnote)', "result-line-is-the-drawn-one"),
    ("own-margin", "Row", r"\.padding\(\.leading, WhooshSpacing\.s10\)\.padding\(\.trailing, PhoneMetrics\.gutter\)", ".padding(.leading, PhoneMetrics.rowLeading).padding(.trailing, PhoneMetrics.gutter)", "result-line-has-the-frames-anatomy"),
    ("floating-card", "Sheet", r"RoundedRectangle\(cornerRadius: SearchPhoneMetrics\.sheetRadius", "RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius", "save-sheet-is-the-drawn-one"),
    ("idle-gutter", "Idle", r"\.padding\(\.horizontal, SearchPhoneMetrics\.idleHeaderSide\)", ".padding(.horizontal, PhoneMetrics.gutter)", "idle-list-keeps-the-boards-margins"),
    ("count-line-small", "Results", r"Text\(line\)\.phoneText\(PhoneType\.footnote\)\.foregroundStyle\(WhooshPalette\.secondaryLabel\)", "Text(line).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.tertiaryLabel)", "count-line-is-the-drawn-one"),
    ("gutter-above", "Results", r"countBlock", "roundButton", "list-starts-at-the-boards-top"),
    ("no-folder-count", "Idle", r", trailing: model\.folderCount\(f\.id\)", ", trailing: nil", "folder-line-shows-its-count"),
    ("large-sign", "Idle", r"weight: \.medium", "weight: .ultraLight", "line-signs-are-the-boards"),
    ("name-wide-cells", "Idle", r"\.frame\(width: PhoneMetrics\.personMarkPeople\)", "", "people-cells-have-one-width"),
    ("tall-line", "Idle", r"\.frame\(height: SearchPhoneMetrics\.idleLineText\)", "", "idle-line-pitch-is-43"),
    ("tall-count-block", "Row", r"countBlock: CGFloat = 43\.5", "countBlock: CGFloat = 62", "count-block-is-43-5"),
    ("everywhere-always", "Divider", r"if model\.filters\.accountId != nil", "if true", "every-account-key-needs-one-account"),
    ("scrim-over-the-keyboard", "Sheet", r"\.background \{ PhoneFrameDim\(id: \"iphone-search\.save\.dim\"\) \{ _ = model\.cancelNaming\(\) \} \}", ".background { Rectangle().ignoresSafeArea() }", "sheet-stays-above-the-keyboard"),
    ("short-skeleton", "Results", r"\.containerRelativeFrame\(\.vertical, alignment: \.top\)", "", "skeleton-fills-by-construction"),
    ("no-match-centred", "Divider", r"Color\.clear\.containerRelativeFrame\(\.vertical, alignment: \.top\) \{ room, _ in top\(room\) \}", "", "no-match-page-keeps-the-drawn-places"),
    ("caption-row-on-no-match", "Rows", r"guard let t = s\.dividerTitle, !s\.showsNoMatch", "guard let t = s.dividerTitle", "no-match-page-keeps-the-drawn-places"),
    ("caption-on-no-match", "Results", r"!model\.showsNoMatch, let divider", "let divider", "no-match-page-keeps-the-drawn-places"),
    ("lift-back", "Divider", r"Color\.clear\.containerRelativeFrame\(\.vertical, alignment: \.top\) \{ room, _ in top\(room\) \}", "Color.clear.frame(height: top(0)).padding(.top, -SearchPhoneMetrics.noMatchLift)", "no-match-page-keeps-the-drawn-places"),
    ("block-under-chips", "Divider", r"model\.ownFoot", "0", "no-match-page-keeps-the-drawn-places"),
    ("key-box-on-the-row", "Divider", r"\.buttonStyle\(PressStyle\(\)\)\.padding\(\.horizontal, SearchPhoneMetrics\.sheetSide\)", '.buttonStyle(PressStyle()).padding(.horizontal, SearchPhoneMetrics.sheetSide).background { Color.clear.whooshAx("iphone-search.everywhere.box") }', "key-box-is-the-shapes"),
    ("title-nudge", "Divider", r"Text\(Words\.text\(\"No match\"\)\)\.phoneText\(PhoneType\.emptyTitle\)\.foregroundStyle\(WhooshPalette\.label\)", 'Text(Words.text("No match")).phoneText(PhoneType.emptyTitle).foregroundStyle(WhooshPalette.label).offset(y: SearchPhoneMetrics.noMatchTitleDrop)', "no-match-title-is-22-bold"),
    ("own-title-role", "Row", r"enum SearchPhoneMetrics \{", "enum SearchPhoneMetrics {\n    static let emptyTitle = TextStyleToken(size: 22, lineHeight: 26.4, weight: .bold, emphasis: .bold, tracking: 0, monospaced: false)", "no-match-title-is-22-bold"),
    ("title3-title", "Divider", r"phoneText\(PhoneType\.emptyTitle\)\.foregroundStyle\(WhooshPalette\.label\)", "phoneText(PhoneType.title3).foregroundStyle(WhooshPalette.label)", "no-match-title-is-22-bold"),
    ("fixed-place", "Divider", r"Color\.clear\.containerRelativeFrame\(\.vertical, alignment: \.top\) \{ room, _ in top\(room\) \}", "Color.clear.frame(height: SearchPhoneMetrics.noMatchTop)", "no-match-block-fits-the-room"),
    ("loss-always-counts", "Keys", r"s\.fieldFocus\(\$0\)", "s.keyboard($0)", "sheet-focus-loss-is-not-the-owners"),
    ("accent-mark", "Row", r"WhooshPalette\.searchMark\.color\(scheme\)", "WhooshPalette.accent.color(scheme)", "mark-colour-is-the-looks"),
    ("idle-under-fade", "Idle", r"\.padding\(\.bottom, PhoneMetrics\.edgeFade\)", "", "idle-list-clears-the-fade"),
    ("sheet-presented", "Screen", r"if model\.naming \{ SearchPhoneSaveSheet\(model: model\)\.transition\(\.opacity\) \}", ".sheet(isPresented: .constant(true)) { SearchPhoneSaveSheet(model: model) }", "sheet-is-drawn-in-place"),
    ("typing-makes-a-pill", "Search", r"func refresh\(\) \{\n", 'func refresh() {\n        filters.extra.append(SearchPhonePill(id: "x", label: "x", words: "x"))\n', "pill-only-from-a-tapped-offer"),
    ("duo-size-typed", "Keys", r'static let surface = "iphone-search"', 'static let surface = "iphone-search"\n    static let duo = 466', "no-duo-size-typed"),
    ("hand-colour", "Sheet", r"WhooshPalette\.selection", "Color.red", "colours-are-tokens"),
    ("typed-no-watch", "Model", r"SearchPhoneKeys\.hand\(\); SearchTypedWatch\.arm\(\)", "SearchPhoneKeys.hand()", "search-watches-typed-text"),
    ("typed-watch-once", "Search", r"SearchPhoneModel\.shared\.typedChanged\(\); arm\(\)", "SearchPhoneModel.shared.typedChanged()", "search-watches-typed-text"),
    ("result-bare-button", "Results", r"Button \{ if SearchResultTouch\.travelled\(\) \{ SearchResultTouch\.dropped &\+= 1 \} else \{ SearchResultTouch\.taps &\+= 1; model\.openResult\(i\) \} \} label: \{",
     "Button { model.openResult(i) } label: {", "result-opens-only-on-a-tap"),
    ("back-lift-alone", "backswipe", r"PhoneSearchBack\.shared\.follow\(", "_ = abs(", "back-follows-the-finger"),
    ("back-jumps-at-start", "backswipe", r"max\(0, moved - firstDx\)", "max(0, moved)", "back-follows-the-finger"),
    ("back-offset-in-inbox", "inboxscreen", r"(    public var body: some View \{\n)", r"\1        let _ = PhoneSearchBack.shared.x\n", "back-follows-the-finger"),
    ("hit-not-read", "Acts", r"r\.hitMessageId\.isEmpty \? r\.row\.messageId : r\.hitMessageId", "r.row.messageId", "hit-mail-is-read"),
]


def driven_names():
    """The names of every driven case, read from the stand-in's clean run (the same list `cases` prints on a healthy start)."""
    return [r[0] for r in cases(Model())]


def column_rows(d):
    """The closed Duo's launch: the frame draws Cancel, Filter and Save in its column, so this screen draws none of the three (`keys_case`)."""
    out = []

    def add(name, ok, why):
        out.append((name, None if str(why).startswith("NOT JUDGED") else bool(ok), why))
    S = "iphone-search."
    d.corpus(CORPUS)
    welcome = d.uistate().get("surface", "")
    if welcome.startswith("iphone-welcome"):
        add("leaves-the-welcome", False, "NOT JUDGED: the welcome screen %r is up; run with RIG_LEAVE_WELCOME=1" % welcome)
        return out
    d.tap(S + "open")
    d.type(QUERY)
    until(lambda: d.rows(S + "results"))
    keys_case(d, add, lambda: d.row(S + "state"), None)
    return out


def run_rows(rows):
    """Prints one line per case; returns (cases, failed, not judged). A row whose verdict is None could not be judged (its measure was refused)."""
    failed = unjudged = 0
    for name, ok, why in rows:
        print("%s %-32s %s" % ("NOT FOR THIS LAUNCH" if ok is NOT_FOR else "NOT JUDGED" if ok is None else "ok  " if ok else "FAIL", name, why))
        failed += 1 if ok is False else 0
        unjudged += 1 if ok is None else 0
    return len(rows), failed, unjudged


def selftest():
    n = f = u = 0
    base = load_sources()
    for rows in (judge_sources(base), judge_steps(journey_text()), cases(Model()), column_rows(Model(column=True))):
        a, b, c = run_rows(rows)
        n, f, u = n + a, f + b, u + c
    # the whole check on the closed Duo's stand-in: no case fails; the phone-only cases read NOT JUDGED with their reason (not counted as unjudged here: expected)
    duo = cases(Model(column=True))
    duo_bad = [c[0] for c in duo if c[1] is False]
    duo_nj = [c[0] for c in duo if c[1] is None or c[1] is NOT_FOR]
    ok = not duo_bad and set(duo_nj) <= (PHONE_ONLY | {"reset-clears-the-search-at-once", "open-keeps-the-mail-beside-the-list", "close-keeps-the-mail-beside-the-list", "notice-stands-clear-of-the-frames-foot"}) and {"duo-keys-reachable-up-and-down", "offers-line-not-cut-by-the-column", "duo-filter-key-reaches-the-account-limit", "duo-empty-block-above-the-keyboard"} <= {c[0] for c in duo if c[1] is True}
    print("%s %-24s fail: %s; not judged (phone-only): %s; duo cases pass" % ("ok  " if ok else "FAIL", "duo:whole-check", duo_bad or "none", duo_nj))
    n += 1
    f += 0 if ok else 1
    # round 5 green: the list's end comes to the foot's top one read late (the device's 60 at the first read); the case passes once both stand
    f60 = cases(Model("foot-60-late"))
    f60_row = [c for c in f60 if c[0] == "list-ends-above-the-foot"]
    f60_bad = [c[0] for c in f60 if c[1] is False]
    ok = len(f60_row) == 1 and f60_row[0][1] is True and "read 3 times" in f60_row[0][2] and not f60_bad
    print("%s %-24s %s; fail: %s" % ("ok  " if ok else "FAIL", "model:r5-foot-60-late", f60_row[0][2] if f60_row else "no row", f60_bad or "none"))
    n += 1
    f += 0 if ok else 1
    # round 4 green: a notice the act brings in a read late passes once the case waits for the offset to stand
    late = cases(Model("notice-late"))
    late_row = [c for c in late if c[0] == "meaning-notice-stands-whole"]
    late_bad = [c[0] for c in late if c[1] is False]
    ok = len(late_row) == 1 and late_row[0][1] is True and not late_bad
    print("%s %-24s %s; fail: %s" % ("ok  " if ok else "FAIL", "model:r4-notice-late", late_row[0][2] if late_row else "no row", late_bad or "none"))
    n += 1
    f += 0 if ok else 1
    # ruling R12 (b) green: a notice below the visible end at rest that the list's scroll act brings in whole passes, and nothing else turns red
    r12 = cases(Model("notice-below-scrolled-in"))
    r12_row = [c for c in r12 if c[0] == "meaning-notice-stands-whole"]
    r12_bad = [c[0] for c in r12 if c[1] is False]
    ok = len(r12_row) == 1 and r12_row[0][1] is True and "R12 (b)" in r12_row[0][2] and not r12_bad
    print("%s %-24s %s; fail: %s" % ("ok  " if ok else "FAIL", "model:r12-below-scrolled-in", r12_row[0][2] if r12_row else "no row", r12_bad or "none"))
    n += 1
    f += 0 if ok else 1
    print("\nMUTANTS (each must turn its own check red)")
    missed = 0
    for name, key, pat, rep, check in SOURCE_MUTANTS:
        mutated, count = re.subn(pat, rep, base[key], count=1, flags=re.S)
        if not count:
            print("NOT APPLIED  %-24s pattern not found in %s" % (name, key))
            missed += 1
            continue
        t = dict(base)
        t[key] = mutated
        red = {r[0] for r in judge_sources(t) if r[1] is False}
        ok = check in red
        print("%s %-24s red: %s" % ("red " if ok else "MISSED", name, ", ".join(sorted(red)) or "none"))
        missed += 0 if ok else 1
    # the broken start: the app stands on its welcome; every driven case must read NOT JUDGED (none passes, none fails) and the count says so
    start = cases(Model("welcome-up"))
    want = set(driven_names()) | {"leaves-the-welcome"}
    got = {c[0] for c in start if c[1] is None}
    ok = got == want and all(c[1] is None for c in start)
    print("%s %-24s not judged: %d of %d driven cases" % ("nj  " if ok else "MISSED", "start:welcome-up", len(got & want), len(want)))
    missed += 0 if ok else 1
    n += 1
    # a driven half that ends without a line, in a run that has an app, is refused; a healthy run and a source-only run without an app are not
    silent = cases(Model("silent-return"))
    healthy = cases(Model())
    refused = [driven_refusal(True, True, len(silent)), driven_refusal(False, True, 0)]
    clear_run = [driven_refusal(True, True, len(healthy)), driven_refusal(False, False, 0)]
    ok = all(refused) and not any(clear_run)
    print("%s %-24s refused: %s; a healthy run and an app-less source run: %s" % ("red " if ok else "MISSED", "driven:silent-return", [bool(x) for x in refused], [bool(x) for x in clear_run]))
    missed += 0 if ok else 1
    n += 1
    for mutant, check in COLUMN_MUTANTS.items():
        red = {c[0] for c in cases(Model(mutant, column=True)) if c[1] is False}
        ok = check in red
        print("%s %-24s red: %s" % ("red " if ok else "MISSED", "duo:" + mutant, ", ".join(sorted(red)) or "none"))
        missed += 0 if ok else 1
    for mutant, check in MODEL_MUTANTS.items():
        try:
            red = {c[0] for c in cases(Model(mutant)) if c[1] is False}
        except (RuntimeError, KeyError, IndexError) as e:
            red = {"<stopped: %s>" % e}
        ok = all(c in red for c in ((check,) if isinstance(check, str) else check))
        print("%s %-24s red: %s" % ("red " if ok else "MISSED", "model:" + mutant, ", ".join(sorted(red)) or "none"))
        missed += 0 if ok else 1
    for mutant, names in NOT_JUDGED_MUTANTS.items():
        rows = cases(Model(mutant))
        nj = {c[0] for c in rows if c[1] is None}
        wrongly = {c[0] for c in rows if c[1] is False and c[0] in names}
        ok = set(names) <= nj and not wrongly
        print("%s %-24s not judged: %s%s" % ("nj  " if ok else "MISSED", "model:" + mutant, ", ".join(sorted(nj)) or "none", ("; recorded as FAIL: %s" % sorted(wrongly)) if wrongly else ""))
        missed += 0 if ok else 1
    for mutant, row in JOURNEY_MUTANTS.items():
        red = {r[0] for r in judge_steps(journey_text(mutant)) if r[1] is False}
        ok = row in red
        print("%s %-24s red: %s" % ("red " if ok else "MISSED", "journey:" + mutant, ", ".join(sorted(red)) or "none"))
        missed += 0 if ok else 1
    n += len(SOURCE_MUTANTS) + len(MODEL_MUTANTS) + len(NOT_JUDGED_MUTANTS) + len(JOURNEY_MUTANTS) + len(COLUMN_MUTANTS)
    f += missed
    print("\n%d checks, %d failed, %d not judged" % (n, f, u))
    return 1 if f or u else 0


def driven_refusal(live, has_app, driven):
    """The words that refuse a total line, or None. A run that has an app must drive it: a total made only of source reads and the journey map is a run
    that did not happen (trial of merge 21: 78 checks, 0 failed, 87 driven cases absent, read as a pass)."""
    if has_app and not live:
        return "driven half not run: an app is up (WHOOSH_SOCKET_DIR is set) and the check was started without --live"
    if live and driven == 0:
        return "driven half not run: --live was given and not one driven case printed a line"
    return None


def main(argv):
    if "--selftest" in argv:
        return selftest()
    rows = judge_sources(load_sources()) + judge_steps(journey_text())
    unjudged = 0
    live = "--live" in argv
    driven = 0
    if live:
        try:
            more = column_rows(Socket()) if "--column-only" in argv else cases(Socket())
            driven = len(more)
            rows += more
        except (RuntimeError, OSError, ValueError, KeyError, IndexError) as e:
            print("NOT JUDGED live cases: %s" % e)
            unjudged += 1
    n, f, u = run_rows(rows)
    unjudged += u
    nf = len([r for r in rows if r[1] is NOT_FOR])
    if nf:
        print("\n%d case(s) are not for this launch's layout (counted in the total, neither a pass nor a fail)" % nf)
    print("\n%d checks, %d failed, %d not judged" % (n, f, unjudged))
    if unjudged:
        print("NOT A PASS: %d case(s) could not be judged; the driven cases that did not run are printed above as NOT JUDGED" % unjudged)
    why = driven_refusal(live, bool(os.environ.get("WHOOSH_SOCKET_DIR")), driven) if not live or driven == 0 else None
    if why:
        print("NOT A PASS: %s" % why)
    return 1 if f or unjudged or why else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
