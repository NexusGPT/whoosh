"""A view never measures itself under what it moves (the lead's find of 20 Nov: the phone hung at 100 % CPU for minutes, every main-thread sample
in `_UIHostingView.layoutSubviews`, 14 of 37 in `ReplyPhoneCapsule.body.getter`: `.onGeometryChange { ... lift = clear }` then `.offset(y: -lift)`.
The measure reads the view's place AFTER the offset its own action sets, so the value flips on every pass and the layout never settles).

THE RULE, for every Swift file of Sources (the phone's one target; measure-loop, 24 Nov: the fixed folder list let a new file escape) and
of a broken copy: in one modifier chain, a geometry report (`.onGeometryChange(...) action: { }`, or
`.onPreferenceChange(...) { }`, the end of a `GeometryReader` preference) whose action WRITES a name must not be followed, later in the same chain,
by an `.offset`, `.padding`, `.frame` or `.position` that READS that name, or a computed property of the same file that reads it (to a fixed
point). The measure must stand outside what it moves. A method the action calls counts by the fields it writes through its type's own
methods, and a mover reads them through the type's computed properties and methods (6a9ce6a1b's fold). And a UIKit view's layout
callback (layoutSubviews, layoutMarginsDidChange, safeAreaInsetsDidChange, updateConstraints) must not add a view in the same call,
through the methods of its own type and of a named type it calls; a block put on the next turn (Task, .async) is not the same call
(8d8b11411's strip).
AND (unit N3 round 3, the closed Duo's hang of s206b: `PhoneOwnFoot` wrote its box, `.task(id: FootFacts.now()) { seen = FootFacts.now() }`
took a copy of facts holding that box, and the row's `.padding(.top, ...)` and `.offset` read the copy through `raisedShift`): a report whose
action writes a name, followed in its chain by a `.task(id:)` whose id (or a method of a type it calls, `T.f(`) reads that name, makes the
names the task writes (its state copy) measured names too; a mover ANYWHERE in the view type that declares the chain (before the report
included: it resizes or moves the measured view) that reads the copy, or a computed property of the file reading it, is the same loop
across the turn a `.task(id:)` adds.

HOW IT READS (source only, no build): line comments are blanked (lines kept); each report's argument group and trailing closures are read with
their braces balanced; the action is the `action:` closure (else a `perform:` argument, else the last closure); the names it writes are the left
sides of `=`, `+=`, `-=` not declared in the action itself, and the field a setter call names (`PhoneFrameState.shared.setFootBox($0)` writes
`footBox`, and every computed property of the scanned files that reads it, e.g. `footLift`, is read as written too); the chain after the report is walked modifier by modifier (`.name(...)`, its trailing
and labelled closures, balanced) until something that is not a modifier.

  python3 checks/iphone/lib/geomloop.py [<Sources folder>]   every place found (file:line, the names, the modifier that reads them)
  python3 checks/iphone/lib/geomloop.py --selftest           each shape of the class red, the shapes that are not it green
"""
import os
import re
import sys

MOVERS = ("offset", "padding", "frame", "position")
REPORTS = re.compile(r"\.(onGeometryChange|onPreferenceChange)\s*\(")
WRITE = re.compile(r"(?<![\w.$])(?:self\.)?([a-z_]\w*)\s*(?:=|\+=|-=)(?!=)")
DECL = re.compile(r"\b(?:let|var)\s+([a-z_]\w*)")
COMPUTED = re.compile(r"\bvar\s+(\w+)\s*:\s*[^={\n]+\{")
SETTER = re.compile(r"\.set([A-Z]\w*)\(")
# the setter's receiver when it names a type: `S.setX(`, `S.shared.setX(` (root-17, 24 Nov): the field is S's, so it grows through S's own
# computed properties and through any property that reads it through S (`S.footBox`, `S.shared.footBox`), never through an unrelated type's
# property that merely holds the same word (PhoneCover.setTarget grew through 236 such names to `top`). A receiver that is no type (an
# instance: `state.setX(`) keeps the wide reading: every scanned property that holds the name.
TYPED_SETTER = re.compile(r"(?<![\w.])([A-Z]\w*)(?:\.shared)?\.set([A-Z]\w*)\(")
TYPE_DECL = re.compile(r"\b(?:class|struct|enum|actor|extension)\s+([A-Z]\w*)[^{\n]*\{")
# measure-loop (24 Nov, the closed Duo's hang of 6a9ce6a1b, WelcomeAddFold.swift 89 to 93): the action CALLS a method of a type
# (`fold.report(name, p)`), the method (through the type's own methods: report, settle, set) writes the type's fields (`pushed`, `push`), and
# the later mover reads them through another method of that type (`.padding(.top, fold.top(name))`). A method's writes and a method's reads
# grow like a computed property's.
FUNC = re.compile(r"\bfunc\s+([a-z_]\w*)\s*(?:<[^>\n]*>)?\s*\(")
SUBSCRIPT_WRITE = re.compile(r"(?<![\w.$])(?:self\.)?([a-z_]\w*)\[[^\]\n]*\]\s*(?:=|\+=|-=)(?!=)")
BARE_CALL = re.compile(r"(?<![\w.$])(?:self\.)?([a-z_]\w*)\s*\(")
TYPED_CALL = re.compile(r"(?<![\w.])([A-Z]\w*)(?:\.shared)?\.([a-z_]\w*)\s*\(")
METHOD_CALL = re.compile(r"(?<![\w.$])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\.([a-z_]\w*)\s*\(")
# measure-loop (24 Nov, the opened Duo's crash of 8d8b11411, PhoneColumnTop.swift): a UIKit view's own layout callback runs, through the
# calls it makes in the same call (`PhoneSystemBlock.pass()` -> `passOnce` -> `PhoneColumnTop.decide` -> `keepStrip`), an `addSubview` /
# `insertSubview`: adding a view raises the layout callbacks again, with no end. A call put on the next turn (`Task {`, `.async {`) is not
# in the same call (584169bfc's repair (c): `askStrip` runs `keepStrip` in a Task).
LAYOUT_CALLBACK = re.compile(r"\boverride\s+func\s+(layoutSubviews|layoutMarginsDidChange|safeAreaInsetsDidChange|updateConstraints)\s*\(\s*\)\s*\{")
ADDS_VIEW = re.compile(r"(?<![\w$])(addSubview|insertSubview)\s*\(")
LATER_TURN = re.compile(r"(?<![\w.])(?:Task(?:\.detached)?|(?:DispatchQueue\.main|RunLoop\.main)?\.(?:async|asyncAfter|perform))\s*(?:\([^(){}]*\))?\s*\{")


_BLANK = {}


def blank_comments(text):
    if text in _BLANK:
        return _BLANK[text]
    out = _BLANK[text] = "\n".join(l.split("//")[0] for l in text.split("\n"))
    return out


def group_end(t, i):
    """`t[i]` opens ( { or [: the index after its matching closer, string literals skipped."""
    pairs, close = {"(": ")", "{": "}", "[": "]"}, []
    j = i
    while j < len(t):
        c = t[j]
        if c == '"':
            j += 1
            while j < len(t) and t[j] != '"':
                j += 2 if t[j] == "\\" else 1
        elif c in pairs:
            close.append(pairs[c])
        elif close and c == close[-1]:
            close.pop()
            if not close:
                return j + 1
        j += 1
    return len(t)


def skip_ws(t, i):
    while i < len(t) and t[i] in " \t\n\r":
        i += 1
    return i


def trailing(t, i):
    """The closures after a call: plain `{...}` and labelled `label: {...}`. Returns ([(label, text)], end)."""
    out = []
    while True:
        j = skip_ws(t, i)
        if j < len(t) and t[j] == "{":
            e = group_end(t, j)
            out.append(("", t[j:e]))
            i = e
            continue
        m = re.match(r"([a-zA-Z_]\w*)\s*:\s*\{", t[j:])
        if m:
            s = j + m.end() - 1
            e = group_end(t, s)
            out.append((m.group(1), t[s:e]))
            i = e
            continue
        return out, i


def chain_after(t, i):
    """The modifiers that follow `i` in the same chain: [(name, text)]."""
    out = []
    while True:
        j = skip_ws(t, i)
        m = re.match(r"\.([a-zA-Z_]\w*)", t[j:]) if j < len(t) else None
        if not m:
            return out
        k = j + m.end()
        text = ""
        if k < len(t) and t[k] == "(":
            e = group_end(t, k)
            text, k = t[k:e], e
        closures, k = trailing(t, k)
        out.append((m.group(1), text + "".join(c for _, c in closures)))
        i = k


_COMPUTED = {}


def computed(text):
    """[(name, body)] of every computed property of a text (kept per text: framelook's self-test scans the tree once per broken copy)."""
    if text in _COMPUTED:
        return _COMPUTED[text]
    out = _COMPUTED[text] = []
    for m in COMPUTED.finditer(text):
        s = m.end() - 1
        out.append((m.group(1), text[s:group_end(text, s)]))
    return out


_OWNED = {}


def owned(text):
    """[(type, name, body)]: each computed property of a text with the type that declares it (the innermost class, struct, enum, actor or
    extension around it; None outside every type)."""
    if text in _OWNED:
        return _OWNED[text]
    decls = []
    for m in TYPE_DECL.finditer(text):
        s = m.end() - 1
        decls.append((s, group_end(text, s), m.group(1)))
    out = _OWNED[text] = []
    for m in COMPUTED.finditer(text):
        s = m.end() - 1
        around = [d for d in decls if d[0] < m.start() < d[1]]
        owner = max(around)[2] if around else None
        out.append((owner, m.group(1), text[s:group_end(text, s)]))
    return out


_FUNCS = {}


def funcs(text):
    """[(type, name, body)]: each method of a text with a body, and the type that declares it (as `owned`). A requirement with no body (a
    protocol's) is skipped: between its parameters and the next `{` stands a new declaration or a `}`."""
    if text in _FUNCS:
        return _FUNCS[text]
    decls = []
    for m in TYPE_DECL.finditer(text):
        s = m.end() - 1
        decls.append((s, group_end(text, s), m.group(1)))
    out = _FUNCS[text] = []
    for m in FUNC.finditer(text):
        p = m.end() - 1
        e = group_end(text, p)
        b = text.find("{", e)
        if b < 0:
            continue
        between = text[e:b]
        if "}" in between or ";" in between or re.search(r"\b(?:func|var|let|case|init)\b", between):
            continue
        around = [d for d in decls if d[0] < m.start() < d[1]]
        owner = max(around)[2] if around else None
        out.append((owner, m.group(1), text[b:group_end(text, b)]))
    return out


def body_writes(body):
    """The names a body writes (`=`, `+=`, `-=`, a subscript's `=`), its own `let` / `var` and closure parameters left out."""
    declared = set(DECL.findall(body)) | set(re.findall(r"\{\s*([a-z_]\w*)\s+in\b", body))
    return {n for n in WRITE.findall(body) + SUBSCRIPT_WRITE.findall(body) if n not in declared}


def method_writes(owner, name, by_owner, seen=None):
    """{(type, field)} a method writes, through the methods of its own type it calls (bare or `self.`) and those of a type it names
    (`T.f(`, `T.shared.f(`), to a fixed point."""
    seen = set() if seen is None else seen
    if (owner, name) in seen:
        return set()
    seen.add((owner, name))
    out = set()
    for body in by_owner.get(owner, {}).get(name, []):
        out |= {(owner, n) for n in body_writes(body)}
        for c in BARE_CALL.findall(body):
            if c in by_owner.get(owner, {}):
                out |= method_writes(owner, c, by_owner, seen)
        for ty, c in TYPED_CALL.findall(body):
            if c in by_owner.get(ty, {}):
                out |= method_writes(ty, c, by_owner, seen)
    return out


def by_owner_of(owned_funcs):
    """{type: {method: [bodies]}} of methods declared in a type."""
    out = {}
    for owner, name, body in owned_funcs:
        if owner is not None:
            out.setdefault(owner, {}).setdefault(name, []).append(body)
    return out


_READS = {}


def reads_of(body):
    """(the bare names a body reads, the (type, name) it reads through a type: `T.name`, `T.shared.name`), kept per body."""
    if body in _READS:
        return _READS[body]
    bare = set(re.findall(r"(?<![\w.])([A-Za-z_]\w*)", body))
    through = set(re.findall(r"(?<![\w.])([A-Z]\w*)(?:\.shared)?\.([A-Za-z_]\w*)", body))
    out = _READS[body] = (bare, through)
    return out


def grow_held(pairs, owned_members):
    """[(type, name)] pairs, plus every member (computed property or method) that reads one: a member of the same type reading the bare
    name, or any member reading it through the type (`T.name`, `T.shared.name`), to a fixed point."""
    names = set(pairs)
    of_type = {}
    for t, n in names:
        of_type.setdefault(t, set()).add(n)
    members = [(o, n, reads_of(b)) for o, n, b in owned_members if o is not None]
    grown = True
    while grown:
        grown = False
        for owner, name, (bare, through) in members:
            if (owner, name) in names:
                continue
            if (owner in of_type and not bare.isdisjoint(of_type[owner])) or not through.isdisjoint(names):
                names.add((owner, name))
                of_type.setdefault(owner, set()).add(name)
                grown = True
    return names


def later_blanked(body):
    """The body with every block put on a later turn (`Task {`, `.async {`, ...) blanked (its lines kept)."""
    out = body
    for m in reversed(list(LATER_TURN.finditer(body))):
        s = m.end() - 1
        e = group_end(body, s)
        out = out[:s] + re.sub(r"[^\n]", " ", out[s:e]) + out[e:]
    return out


def adds_in_call(owner, body, by_owner, path, seen):
    """The call path to the first `addSubview` / `insertSubview` a body runs in the same call, or None. Followed: a method of its own type
    (bare or `self.`) and a method of a named type (`T.f(`, `T.shared.f(`); a call on an instance is not followed."""
    b = later_blanked(body)
    m = ADDS_VIEW.search(b)
    if m:
        return path + [m.group(1)]
    calls = [(owner, c) for c in BARE_CALL.findall(b) if c in by_owner.get(owner, {})]
    calls += [(ty, c) for ty, c in TYPED_CALL.findall(b) if c in by_owner.get(ty, {})]
    for ty, c in calls:
        if (ty, c) in seen:
            continue
        seen.add((ty, c))
        for sub in by_owner[ty][c]:
            got = adds_in_call(ty, sub, by_owner, path + ["%s.%s" % (ty, c)], seen)
            if got:
                return got
    return None


def layout_adds(text, owned_funcs=None):
    """[(line, callback, call path, adder, text)]: a UIKit view's layout callback that adds a view in the same call.
    `owned_funcs`: [(type, name, body)] of the scanned files (`funcs`); None: this text's own."""
    t = blank_comments(text)
    by_owner = by_owner_of(funcs(t) if owned_funcs is None else owned_funcs)
    decls = [(m.end() - 1, group_end(t, m.end() - 1), m.group(1)) for m in TYPE_DECL.finditer(t)]
    out = []
    for m in LAYOUT_CALLBACK.finditer(t):
        s = m.end() - 1
        body = t[s:group_end(t, s)]
        around = [d for d in decls if d[0] < m.start() < d[1]]
        owner = max(around)[2] if around else None
        got = adds_in_call(owner, body, by_owner, [m.group(1)], set())
        if got:
            out.append((t.count("\n", 0, m.start()) + 1, m.group(1), got[:-1], got[-1], " ".join(body.split())[:80]))
    return out


def watched_typed(fields, owned_props):
    """A typed setter's fields {name: type}, plus every computed property that reads one of them: a property of the same type reading the
    bare name, or any property reading it through the type (`Type.name`, `Type.shared.name`), to a fixed point. [(type, name)] pairs."""
    names = {(t, n) for n, t in fields.items()}
    grown = True
    while grown:
        grown = False
        for owner, name, body in owned_props:
            if owner is None or (owner, name) in names:
                continue
            for t, n in list(names):
                own = owner == t and re.search(r"(?<![\w.])%s\b" % re.escape(n), body)
                through = re.search(r"(?<![\w.])%s(?:\.shared)?\.%s\b" % (re.escape(t), re.escape(n)), body)
                if own or through:
                    names.add((owner, name))
                    grown = True
                    break
    return names


def watched(text, names, shared=()):
    """The names, plus every computed property (of the file, and `shared`: the scanned files') that reads one of them, to a fixed point."""
    names = set(names)
    props = computed(text) + list(shared)
    grown = True
    while grown:
        grown = False
        for name, body in props:
            if name not in names and any(n in body and re.search(r"(?<![\w.])%s\b" % re.escape(n), body) for n in names):
                names.add(name)
                grown = True
    return names


MOVER_AT = re.compile(r"\.(%s)\s*\(" % "|".join(MOVERS))


def state_copies(t, at, end, written, owned_funcs):
    """[(mover, its text)] of the state-copy shape (unit N3 round 3): after the report at `at` (its action ending at `end`), a `.task(id:)` of
    the same chain whose id, or a method `T.f(` it calls (its body in `owned_funcs`), reads a written name; the names the task writes, grown
    through this text's computed properties; every mover of the enclosing type that reads one of them."""
    out = []
    for name, mtext in chain_after(t, end):
        if name != "task" or not re.search(r"\bid\s*:", mtext):
            continue
        reads = mtext
        for ty, fn in TYPED_CALL.findall(mtext):
            reads += "".join(body for owner, fname, body in owned_funcs if owner == ty and fname == fn)
        if not any(re.search(r"(?<![\w])%s\b" % re.escape(n), reads) for n in written):
            continue
        copied = watched(t, set(WRITE.findall(mtext)))
        if not copied:
            continue
        decls = [(s, group_end(t, s)) for s in (mm.end() - 1 for mm in TYPE_DECL.finditer(t))]
        around = [d for d in decls if d[0] < at < d[1]]
        s0, s1 = max(around) if around else (0, len(t))
        body = t[s0:s1]
        for mm in MOVER_AT.finditer(body):
            g = mm.end() - 1
            mt = body[g:group_end(body, g)]
            if any(re.search(r"(?<![\w.])%s\b" % re.escape(n), mt) for n in copied):
                out.append((mm.group(1), " ".join(mt.split())[:80]))
    return out


def loops(text, shared=(), owned_props=None, owned_funcs=None):
    """[(line, kind, written names, mover, its text)]: a report whose action writes a name a LATER mover of its chain reads.
    `owned_props`: [(type, name, body)] of the scanned files (`owned`), for a setter called on a type; None: this text's own.
    `owned_funcs`: [(type, name, body)] of the scanned files' methods (`funcs`), for a method the action calls; None: this text's own."""
    t = blank_comments(text)
    if owned_props is None:
        owned_props = owned(t)
    if owned_funcs is None:
        owned_funcs = funcs(t)
    by_owner = by_owner_of(owned_funcs)
    out = []
    for m in REPORTS.finditer(t):
        p = m.end() - 1
        e = group_end(t, p)
        args = t[p:e]
        closures, end = trailing(t, e)
        action = next((c for label, c in closures if label == "action"), None)
        if action is None:
            pm = re.search(r"perform\s*:\s*\{", args)
            action = args[pm.end() - 1:group_end(args, pm.end() - 1)] if pm else (closures[-1][1] if closures else "")
        declared = set(DECL.findall(action)) | set(re.findall(r"\{\s*([a-z_]\w*)\s+in\b", action))
        local = {n for n in WRITE.findall(action) if n not in declared}
        typed = {n[0].lower() + n[1:]: ty for ty, n in TYPED_SETTER.findall(action)}
        fields = {n[0].lower() + n[1:] for n in SETTER.findall(action)} - set(typed)
        # a method the action calls on a type (`T.f(`, `T.shared.f(`: that type's) or on an instance (`fold.report(`: every scanned type
        # declaring it): the fields it writes, through its type's own methods (a setter `setX(` keeps its reading above)
        called = set()
        for recv, c in METHOD_CALL.findall(action):
            if re.match(r"set[A-Z]", c):
                continue
            ty = re.match(r"^([A-Z]\w*)(?:\.shared)?$", recv)
            for owner in ([ty.group(1)] if ty else [o for o, ms in by_owner.items() if c in ms]):
                called |= method_writes(owner, c, by_owner)
        written = local | fields | set(typed) | {n for _o, n in called}
        if not written:
            continue
        line = t.count("\n", 0, m.start()) + 1
        out += [(line, m.group(1), sorted(written), mover, text) for mover, text in state_copies(t, m.start(), end, written, owned_funcs)]
        # a local name grows through this file's computed properties; a shared state's field through the scanned files' own (a property of
        # the same name in an unrelated file is never confused with a local one)
        movers = [(name, mtext) for name, mtext in chain_after(t, end) if name in MOVERS]
        if not movers:
            continue
        mine = watched(t, local)
        theirs = watched("", fields, shared) if fields else set()   # read through the state, so `S.shared.footLift` counts
        held = watched_typed(typed, owned_props) if typed else set()   # a typed setter: through its own type only
        # a called method's fields: through its type's computed properties AND its methods (`fold.top(name)` reads `pushed`, `push`)
        held |= grow_held(called, list(owned_props) + list(owned_funcs)) if called else set()
        # a read of a member is `<expression>.name` (`S.shared.footLift`, `state.footLift`); `.top` after `(`, `,` or a space is an
        # implicit-member literal (an Edge, an alignment), never a read of a property (root-17: `.padding(.top, ...)` read as `top`)
        for name, mtext in movers:
            if name in MOVERS and (any(re.search(r"(?<![\w.])%s\b" % re.escape(n), mtext) for n in mine)
                                   or any(re.search(r"(?<=[\w)\]?!])\.%s\b" % re.escape(n), mtext) for n in theirs)
                                   or any(re.search(r"(?<=[\w)\]?!])\.%s\b" % re.escape(n), mtext) for _ty, n in held)):
                out.append((t.count("\n", 0, m.start()) + 1, m.group(1), sorted(written), name, " ".join(mtext.split())[:80]))
    return out


def files(src, extra=()):
    """Every Swift file under Sources/ (measure-loop, 24 Nov: the phone app builds the one target WhooshUI, `path: "Sources"` in
    Package.swift, with no exclude: every file of it is the phone's; the fixed list of phone and Duo folders let a new file escape, root-17),
    and every Swift file of each `extra` folder laid out as Sources (a broken copy's new file). Absolute paths under `src`, sorted."""
    out = set()
    for root in [src] + [e for e in extra if e]:
        for d, _, ns in os.walk(root):
            out |= {os.path.join(src, os.path.relpath(os.path.join(d, n), root)) for n in ns if n.endswith(".swift")}
    return sorted(out)


def scan(src, read=None, extra=()):
    """[(path relative to Sources, line, kind, names, mover, text)], and the number of files read. `read(rel)` reads a file (a broken copy's
    reader); `extra`: folders whose Swift files are read too (see `files`). Two shapes: a geometry report under a mover that reads what it
    writes (`loops`), and a UIKit layout callback that adds a view in the same call (`layout_adds`)."""
    found = []
    fs = files(src, extra)
    texts = {f: (read(os.path.relpath(f, src)) if read else open(f, encoding="utf-8").read()) or "" for f in fs}
    blanks = {f: blank_comments(t) for f, t in texts.items()}
    shared = [p for t in blanks.values() for p in computed(t)]
    props = [p for t in blanks.values() for p in owned(t)]
    fns = [p for t in blanks.values() for p in funcs(t)]
    for f in fs:
        if ".onGeometryChange" in texts[f] or ".onPreferenceChange" in texts[f]:
            for row in loops(texts[f], shared, props, fns):
                found.append((os.path.relpath(f, src),) + row)
        if "override" in texts[f] and LAYOUT_CALLBACK.search(blanks[f]):
            for row in layout_adds(texts[f], fns):
                found.append((os.path.relpath(f, src),) + row)
    return found, len(fs)


# ---- the self-test: each shape of the class, and the shapes that are not it ---------------------------------------------------------------
# The reply's lines as they stood on 20 Nov (lane/outside2, ReplyPhoneCapsule.swift 38 to 44), verbatim: the hang.
REPLY_HANG = """struct ZZReplyHang: View {
    @State private var lift: CGFloat = 0
    var body: some View {
        Color.clear
            .phoneUndoSides()
            // The frame's foot bar covers the foot of the open mail: the capsule stands above it, as the inbox's does (InboxPhoneScreen.footClearance).
            .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxY } action: { bottom in
                let bar = PhoneFrameState.shared.ground
                let clear = bar.height > 0 ? max(0, bottom - bar.minY + WhooshSpacing.s8) : 0
                if abs(clear - lift) > 0.5 { lift = clear }
            }
            .offset(y: -lift)
            .accessibilityElement(children: .contain)
    }
}
"""
# The add card's fold as it stood at 6a9ce6a1b (lane/quickstart, Sources/Features/WelcomePhone/WelcomeAddFold.swift 7 to 95), verbatim: the
# closed Duo stopped inside the fold's own measure (repaired by 5c1844592 and 310c134a0).
FOLD_HANG = '@MainActor @Observable\nfinal class WelcomeAddFold {\n    static let shared = WelcomeAddFold()\n\n    /// where each part stands in the scroll\'s content (`content`) and in the window (`window`), by its name\n    struct Place: Equatable { var content: CGRect = .zero; var window: CGRect = .zero }\n    private(set) var places: [String: Place] = [:]\n    /// the scroll\'s visible height (its content at rest: 0 to this) and its visible end in the window\n    private(set) var visible: CGFloat = 0\n    private(set) var visibleEnd: CGFloat = 0\n    /// the one part pushed under the visible end, and by how much\n    private(set) var pushed: String?\n    private(set) var push: CGFloat = 0\n    private var on = true\n\n    func report(_ name: String, _ p: Place) {\n        guard places[name] != p else { return }\n        places[name] = p\n        settle()\n    }\n\n    /// a part no longer drawn (Password in ruling M1\'s state, Manual setup\'s fields closed)\n    func leave(_ name: String) {\n        guard places[name] != nil else { return }\n        places[name] = nil\n        if pushed == name { set(nil, 0) }\n        settle()\n    }\n\n    func room(_ height: CGFloat, end: CGFloat) {\n        guard height != visible || end != visibleEnd else { return }\n        visible = height; visibleEnd = end\n        settle()\n    }\n\n    /// false while a field holds the keyboard: nothing pushed\n    func active(_ a: Bool) {\n        guard a != on else { return }\n        on = a\n        settle()\n    }\n\n    /// the push of one part (0 for every part but the pushed one)\n    func top(_ name: String) -> CGFloat { pushed == name ? push : 0 }\n\n    /// A part\'s place without its own push (the push is outside the measured content): the first part crossing the visible end is pushed to\n    /// start at it; a pushed part that would now stand whole above the end, or wholly under it, is let go.\n    private func settle() {\n        guard on, visible > 0 else { set(nil, 0); return }\n        if let p = pushed, let r = places[p]?.content {\n            let natural = r.minY - push\n            if natural + r.height <= visible + 0.5 || natural >= visible - 0.5 { set(nil, 0) } else { set(p, visible - natural); return }\n        }\n        let crossing = places.filter { $0.value.content.minY < visible - 0.5 && $0.value.content.maxY > visible + 0.5 }\n            .min { $0.value.content.minY < $1.value.content.minY }\n        if let c = crossing { set(c.key, visible - c.value.content.minY) } else { set(nil, 0) }\n    }\n\n    private func set(_ p: String?, _ v: CGFloat) {\n        if pushed != p { pushed = p }\n        if push != v { push = v }\n    }\n\n    /// served on the add row: the visible end and each part\'s box in the window, top to bottom (the check reads that none crosses the end)\n    var served: [ControlRow] {\n        places.sorted { $0.value.window.minY < $1.value.window.minY }.map { k, v in\n            ["name": k, "y": Double(v.window.minY), "h": Double(v.window.height), "pushed": pushed == k] as ControlRow\n        }\n    }\n}\n\n/// The name of the scroll\'s content space (a constant outside the actor: read in a geometry transform).\nenum WelcomeAddFoldSpace {\n    static let name = "iphone-welcome.add.scroll"\n}\n\nstruct WelcomeAddFoldPart: ViewModifier {\n    let name: String\n    private var fold: WelcomeAddFold { .shared }\n\n    func body(content: Content) -> some View {\n        content\n            .onGeometryChange(for: WelcomeAddFold.Place.self, of: { g in\n                WelcomeAddFold.Place(content: g.frame(in: .named(WelcomeAddFoldSpace.name)), window: g.frame(in: .global))\n            }) { p in fold.report(name, p) }\n            .onDisappear { fold.leave(name) }\n            .padding(.top, fold.top(name))\n    }\n}\n'
# The opened Duo's crash of 8d8b11411 (lane/column-top), verbatim lines of 584169bfc^ (the same placement line as 8d8b11411:75):
# PhoneSystemBlock.swift 49 to 53 (pass), PhoneColumnTop.swift 54 to 56 and 74 to 77 (decide), 107 to 126 (keepStrip), 148 to 155 (the strip).
COLUMN_CRASH = "enum PhoneSystemBlock {\n    /// One pass: read, and when a value changed and the system was read, hand one line to the log.\n    static func pass() {\n        var now = read()\n        passes += 1\n        PhoneColumnTop.decide(&now)   // the rule (K1.2): the top, its source, the closed top kept; the keys moved when it changed\n    }\n}\nfinal class PhoneColumnTop {\n    /// One reading decided: the end (the system's or the injected one), the top, its source; the closed top kept; the keys moved on a change.\n    static func decide(_ r: inout PhoneSystemBlock.Reading) {\n        let s = PhoneFrameState.shared, ctx = s.context\n        #if os(iOS)\n        if let edge = ctx.columnEdge, let window = PhoneWindowAnchor.window { keepStrip(in: window, trailing: edge == .trailing) }\n        #endif\n    }\n    #if os(iOS)\n    private static weak var strip: PhoneBlockStrip?\n    /// f: the strip in the window at the column's side, as wide as the column, the window's height; it follows the window's bounds by its\n    /// autoresizing (no reader of ours). Under the app's root view, no touch, nothing drawn.\n    static func keepStrip(in window: UIWindow, trailing: Bool) {\n        if let old = strip, old.window !== window { old.removeFromSuperview(); strip = nil }\n        let v: PhoneBlockStrip\n        if let s = strip { v = s } else {\n            v = PhoneBlockStrip()\n            v.isUserInteractionEnabled = false; v.isAccessibilityElement = false; v.backgroundColor = .clear\n            window.insertSubview(v, at: 0)\n            strip = v\n        }\n        let w = PhoneMetrics.columnWidth\n        let frame = CGRect(x: trailing ? window.bounds.maxX - w : window.bounds.minX, y: window.bounds.minY, width: w, height: window.bounds.height)\n        if v.frame != frame { v.frame = frame }\n        let mask: UIView.AutoresizingMask = trailing ? [.flexibleLeftMargin, .flexibleHeight] : [.flexibleRightMargin, .flexibleHeight]\n        if v.autoresizingMask != mask { v.autoresizingMask = mask }\n    }\n    #endif\n}\n#if os(iOS)\n/// f: the plain view in the column's strip whose own layout re-reads the system's block, whatever the app's content does.\nfinal class PhoneBlockStrip: UIView {\n    override func layoutSubviews() { super.layoutSubviews(); PhoneSystemBlock.pass() }\n    override func layoutMarginsDidChange() { super.layoutMarginsDidChange(); PhoneSystemBlock.pass() }\n    override func didMoveToWindow() { super.didMoveToWindow(); if window != nil { setNeedsLayout() } }\n}\n#endif\n"
# Its repair (584169bfc (c), the tree at c2848e364): decide asks; askStrip places in a Task, on the main actor's next turn.
COLUMN_REPAIRED = "enum PhoneSystemBlock {\n    /// One pass: read, and when a value changed and the system was read, hand one line to the log.\n    static func pass() {\n        var now = read()\n        passes += 1\n        PhoneColumnTop.decide(&now)   // the rule (K1.2): the top, its source, the closed top kept; the keys moved when it changed\n    }\n}\nfinal class PhoneColumnTop {\n    /// One reading decided: the end (the system's or the injected one), the top, its source; the closed top kept; the keys moved on a change.\n    static func decide(_ r: inout PhoneSystemBlock.Reading) {\n        let s = PhoneFrameState.shared, ctx = s.context\n        #if os(iOS)\n        if ctx.columnEdge != nil { askStrip() }   // K1.4 (c): never placed inside a read; on the main actor's next turn\n        #endif\n    }\n    static func askStrip() {\n        guard !stripAsked else { return }\n        stripAsked = true\n        Task { @MainActor in\n            defer { stripAsked = false }\n            if let edge = PhoneFrameState.shared.context.columnEdge, let window = PhoneWindowAnchor.window { keepStrip(in: window, trailing: edge == .trailing) }\n        }\n    }\n    #if os(iOS)\n    private static weak var strip: PhoneBlockStrip?\n    /// f: the strip in the window at the column's side, as wide as the column, the window's height; it follows the window's bounds by its\n    /// autoresizing (no reader of ours). Under the app's root view, no touch, nothing drawn.\n    static func keepStrip(in window: UIWindow, trailing: Bool) {\n        if let old = strip, old.window !== window { old.removeFromSuperview(); strip = nil }\n        let v: PhoneBlockStrip\n        if let s = strip { v = s } else {\n            v = PhoneBlockStrip()\n            v.isUserInteractionEnabled = false; v.isAccessibilityElement = false; v.backgroundColor = .clear\n            window.insertSubview(v, at: 0)\n            strip = v\n        }\n        let w = PhoneMetrics.columnWidth\n        let frame = CGRect(x: trailing ? window.bounds.maxX - w : window.bounds.minX, y: window.bounds.minY, width: w, height: window.bounds.height)\n        if v.frame != frame { v.frame = frame }\n        let mask: UIView.AutoresizingMask = trailing ? [.flexibleLeftMargin, .flexibleHeight] : [.flexibleRightMargin, .flexibleHeight]\n        if v.autoresizingMask != mask { v.autoresizingMask = mask }\n    }\n    #endif\n}\n#if os(iOS)\n/// f: the plain view in the column's strip whose own layout re-reads the system's block, whatever the app's content does.\nfinal class PhoneBlockStrip: UIView {\n    override func layoutSubviews() { super.layoutSubviews(); PhoneSystemBlock.pass() }\n    override func layoutMarginsDidChange() { super.layoutMarginsDidChange(); PhoneSystemBlock.pass() }\n    override func didMoveToWindow() { super.didMoveToWindow(); if window != nil { setNeedsLayout() } }\n}\n#endif\n"
# The closed Duo's foot as it stood at cbac25971 (PhoneOwnFoot.swift, the lift's lines), cut to the shape: the box written, a copy of facts
# holding it taken by `.task(id:)`, the copy read by the row's padding and offset through a computed property (the hang of s206b).
FOOT_COPY = """struct ZZFoot: View {
    @State private var seen = Facts()
    private var shift: CGFloat { seen.box.maxY - seen.top }
    var body: some View {
        Color.clear
            .offset(y: shift)
            .padding(.top, max(0, -shift))
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { S.shared.setBox($0) }
            .task(id: Facts.now()) { seen = Facts.now() }
    }
}
struct Facts: Equatable {
    var box: CGRect = .zero
    var top: CGFloat = 0
    @MainActor static func now() -> Facts { let s = S.shared; return Facts(box: s.box, top: s.top) }
}
final class S { static let shared = S()
    var box: CGRect = .zero
    var top: CGFloat = 0
    func setBox(_ b: CGRect) { box = b } }
"""
SHAPES = [
    ("the foot's state copy (a .task(id:) copy of the measured box read by the row's padding)", FOOT_COPY, 1),
    ("its twin: the copy holds only inputs the lift does not move (the keyboard's top, an outside bottom)",
     FOOT_COPY.replace("    var box: CGRect = .zero\n    var top: CGFloat = 0\n    @MainActor",
                       "    var host: CGFloat = 0\n    var top: CGFloat = 0\n    var box: CGRect { CGRect(x: 0, y: host, width: 0, height: 0) }\n    @MainActor")
              .replace("Facts(box: s.box, top: s.top)", "Facts(host: s.host, top: s.top)")
              .replace("    var top: CGFloat = 0\n    func setBox", "    var top: CGFloat = 0\n    var host: CGFloat = 0\n    func setBox"), 0),
    ("the reply's hang (measure, then its own offset)", REPLY_HANG, 1),
    ("a computed property reading the measure", "struct A: View { @State var h: CGFloat = 0\n var room: CGFloat { h + 12 }\n var body: some View { X()\n"
     " .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { h = $0 }\n .padding(.bottom, room) } }", 1),
    ("a shared state's field through its setter", "struct B: View { var body: some View { X()\n .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } "
     "action: { S.shared.setFootBox($0) }\n .offset(y: -S.shared.footLift) } }\nfinal class S { var footBox = CGRect.zero\n"
     " var footLift: CGFloat { footBox.maxY } }", 1),
    ("a preference's perform closure", "struct C: View { @State var w: CGFloat = 0\n var body: some View { X()\n .onPreferenceChange(K.self, perform: { w = $0 })\n"
     " .frame(width: w) } }", 1),
    ("the offset BEFORE the measure (the measure stands outside it)", "struct D: View { @State var h: CGFloat = 0\n var body: some View { X()\n"
     " .offset(y: -h)\n .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { h = $0 } } }", 0),
    ("the moved thing a child of the measured box (PhoneUndoHost)", "struct E: View { @State var b: CGFloat = 0\n var body: some View { ZStack {"
     " Y().padding(.bottom, b) }\n .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxY } action: { b = $0 } } }", 0),
    ("a later mover that reads another name", "struct F: View { @State var w: CGFloat = 0\n var body: some View { X()\n"
     " .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { w = $0 }\n .padding(.leading, 12) } }", 0),
    # root-17 (24 Nov): the two false reads of ReplyPhoneEditor.swift:29 at the join 23c4ecfa3, each green, each with a true twin that stays red
    ("a typed setter's word held by an unrelated type (PhoneCover.setTarget)",
     "struct G1: View { var body: some View { X()\n .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { P.setTarget(1, $0) }\n"
     " .padding(.leading, L.top) } }\nenum P { static var targets: [Int: CGRect] = [:]\n static func setTarget(_ t: Int, _ b: CGRect) { targets[t] = b } }\n"
     "struct Q { let target: Int\n var top: Int { target } }\nenum L { static var top: CGFloat { 16 } }", 0),
    ("its twin: the setter's own type's property read by the padding",
     "struct T1: View { var body: some View { X()\n .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { P.setTarget(1, $0) }\n"
     " .padding(.leading, P.lead) } }\nenum P { static var target: CGRect = .zero\n static var lead: CGFloat { target.minX }\n"
     " static func setTarget(_ t: Int, _ b: CGRect) { target = b } }", 1),
    ("its twin: another type's property reading the field through the setter's type",
     "struct T1b: View { var body: some View { X()\n .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { P.shared.setTarget($0) }\n"
     " .padding(.leading, M.inset) } }\nfinal class P { static let shared = P()\n var target: CGRect = .zero\n func setTarget(_ b: CGRect) { target = b } }\n"
     "enum M { static var inset: CGFloat { P.shared.target.minX } }", 1),
    ("an implicit-member literal `.top` after ( and after , (an Edge, an alignment)",
     "struct G2: View { var body: some View { X()\n .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { S.shared.setBox($0) }\n"
     " .padding(.top, 14).frame(width: 10, alignment: .top) } }\nfinal class S { static let shared = S()\n var box: CGRect = .zero\n var top: CGFloat { box.minY } }", 0),
    ("its twin: the padding reads the state's own `top`",
     "struct T2: View { var body: some View { X()\n .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { S.shared.setBox($0) }\n"
     " .padding(.top, S.shared.top) } }\nfinal class S { static let shared = S()\n var box: CGRect = .zero\n var top: CGFloat { box.minY } }", 1),
    ("a setter on an instance: the wide reading kept (any property holding the name)",
     "struct H: View { let state = S()\n var body: some View { X()\n .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { state.setFootBox($0) }\n"
     " .offset(y: -state.footLift) } }\nfinal class S { var footBox = CGRect.zero\n var footLift: CGFloat { footBox.maxY } }", 1),
    # the reply's placeholder at the join 23c4ecfa3 (ReplyPhoneEditor.swift 26 to 33, verbatim), the cover's store, and a stack whose `top`
    # holds the word `target` (PhoneRootStack's shape): no loop
    ("the reply's placeholder reporting where its words land (ReplyPhoneEditor.swift:29)",
     "struct ZZReplyEditorWords: View {\n    var body: some View {\n        ZStack {\n"
     "                if q.draft.isEmpty {\n"
     "                    Text(q.context.placeholder).phoneText(PhoneType.replyBody).foregroundStyle(WhooshPalette.tertiaryLabel)\n"
     "                        .phoneReplyBodyWords()   // the frame's hook, on the text itself (before the paddings): it keeps where this first line stands and hides it while the card moves\n"
     "                        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneCover.setTarget(.words, $0, style: PhoneType.replyBody, ink: WhooshPalette.tertiaryLabel) }   // where the field's words land (GLOBAL box, the text's own)\n"
     "                        .onDisappear { PhoneCover.setTarget(.words, nil) }\n"
     "                        .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s14).allowsHitTesting(false)\n"
     "                        .opacity(PhoneCover.wordsArrived ? 1 : 0)      // the placeholder shows only once the moving words have arrived (it keeps its place, so its box is always served)\n"
     "                }\n        }\n    }\n}\n"
     "extension PhoneCover {\n    @MainActor private(set) static var targets: [Target: TargetBox] = [:]\n"
     "    @MainActor static func setTarget(_ target: Target, _ box: CGRect?, style: TextStyleToken? = nil, ink: ThemeColor? = nil) {\n"
     "        if let box { targets[target] = TargetBox(box: box, style: style, ink: ink) } else { targets[target] = nil }\n    }\n"
     "    @MainActor static var wordsArrived: Bool { true }\n}\n"
     "struct ZZStackPath { let target = 1\n    var path: [Int] { [target] }\n    var top: Int? { path.last }\n}\n", 0),
    # measure-loop (24 Nov): the two shapes FL84 missed, each red from its real lines, each with its repaired twin green
    ("the add card's fold: a method call writes the fields a method of the mover reads (6a9ce6a1b)", FOLD_HANG, 1),
    ("the fold's twin: the report writes, no mover reads the type", FOLD_HANG.replace(".padding(.top, fold.top(name))", ".padding(.top, 0)"), 0),
    ("the column's strip: a layout callback adds a view in the same call (8d8b11411)", COLUMN_CRASH, 1),
    ("its repair: the placement asked on the next turn, in a Task (584169bfc)", COLUMN_REPAIRED, 0),
    ("a layout callback calling an instance's method (not followed)",
     "final class V: UIView {\n let other = W()\n override func layoutSubviews() { super.layoutSubviews(); other.place() }\n}\n"
     "final class W { func place() { UIView().addSubview(UIView()) } }\n", 0),
    ("a layout callback adding a view itself", "final class V2: UIView {\n override func layoutSubviews() { super.layoutSubviews(); addSubview(UIView()) }\n}\n", 1),
]


def selftest():
    bad = 0
    for name, text, want in SHAPES:
        shared = [q for q in computed(blank_comments(text))]
        got = len(loops(text, shared)) + len(layout_adds(text))
        ok = (got > 0) == (want > 0)
        bad += 0 if ok else 1
        print("%-64s %s (found %d, %s)" % (name, "as expected" if ok else "NOT as expected", got, "a loop" if want else "none"))
    print("%d checks, %d failed, 0 not judged" % (len(SHAPES), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "Sources")
    found, n = scan(src)
    for f, line, kind, names, mover, text in found:
        print("%s:%d  %s writes %s; a later .%s reads it: %s" % (f, line, kind, ",".join(names), mover, text))
    print("%d files read, %d places" % (n, len(found)))
    sys.exit(1 if found else 0)
