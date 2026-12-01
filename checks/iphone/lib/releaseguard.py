"""What a Release iPhone build compiles, read in the source (root round 15). Needs no build, no simulator and no device.

A Release iPhone build must hold no test socket, no test engine choice, no test flag and no sample mail; the Mac (any build) and every
Debug build (the phone's test copies) keep them. Each guard is `#if os(macOS) || DEBUG`. This check evaluates every `#if` the way Swift
does for a Release iPhone build (os(macOS) false, os(iOS) true, DEBUG false, any other name false) and fails, naming the place, when:

  socket-start-guarded        RootView.swift `ControlBootstrap.startOnce()` is compiled in a Release iPhone build
  bootstrap-guarded           Verbs.swift `enum ControlBootstrap` is compiled there
  listener-guarded            ControlServer.swift `socketName`, `init?(handle:` or `func start()` is compiled there
  engine-choice-guarded       CoreHost.swift `FixtureCore(` or the `--fixture-core` switch is compiled there
  test-flags-guarded          CorePlace.isRig reads WHOOSH_RIG_HIDDEN or --rig-hidden there, or returns anything but false there
  sample-left-out-of-release  apps/ios/project.yml no longer leaves mac-main-sample.json out of the app's Release build
  guards-name-macos-or-debug  a guard above names anything but os(macOS) and DEBUG
  device-script-tool-path     scripts/build-ios-device.sh puts ~/.cargo/bin on PATH before its first rustup or cargo line, and asks whether
                              rustup exists (command -v) before it reads rustup's targets (round 15d: a rustup missing from PATH was reported
                              as "the target is not installed")
  mine-read-no-test-name      no file of this part or its grants (Sources/ControlSocket/*, RootView, PhoneRegistry, CoreHost, FixtureCore.swift, the 25)
                              compiles a string holding a test name (WHOOSH_*, --fixture-core, --rig-*) into a Release iPhone build
                              (round 15e: the device check refused `--fixture-core` twice, from Verbs.swift and FixtureVerbs.swift)
  guarded-symbols-unreferenced  no line compiled for a Release iPhone references a type or a static member that this part's files declare only
                              under the guard (round 15e: ControlServer.socketEnv put under the guard while Features/Notch/NotchTwitch.swift:18,
                              compiled on iOS, still read it: a Release compile break `swiftc -parse` cannot see)
  device-script-levels        scripts/build-ios-device.sh has the lead's two levels (round 15e): `install` and `check` print every test name with
                              its count under "test names still compiled into this build (none can be switched on from the Home Screen): N" and go
                              on; only `check --strict` refuses on them, and `install` never turns strict on
  device-script-judges-names  scripts/build-ios-device.sh runs checks/iphone/lib/releasenames.py on the built app, keeps its exit code, and
                              refuses `check` (strict or not) when it is not 0: a test name the Release program READS fails the check, a name
                              proven text only is listed and accepted (round 16i, the lead's rule)
  engine-hooks-behind-feature every string of the Rust engine (core/crates/engine/src, build.rs aside) that names a WHOOSH_ test switch sits in an
                              item or statement marked #[cfg(feature = "test-hooks")] (that the off twins compile is `cargo check -p ffi
                              --no-default-features`); engine and ffi declare the feature on by default; gen-swift.sh builds aarch64-apple-ios with
                              --no-default-features (round 15e, the Rust half)
  project-paths-resolve       a file path of apps/ios/project.yml reaches no tracked file from where the generator reads it: a `path:` from
                              apps/ios, a `${WHOOSH_ROOT}/...` from the repo root; or a `path:` names a FILE in apps/ios itself, which xcodegen puts
                              in the project's root group, resolved against the build folder the project is generated into (scripts/build-ios.sh
                              --project), so the copy fails (round 15c: "PrivacyInfo.xcprivacy couldn't be opened ... <build>/project/")

It also lists, as OPEN lines, every place outside this round's grant where Release iPhone code still constructs the test engine, reads a
test flag or names the sample file (the other parts' frozen files); `--strict` makes them failures.

  python3 checks/iphone/lib/releaseguard.py [--root <repo copy>] [--strict]   one line per case, then `releaseguard: N cases, M failed, K open`
  python3 checks/iphone/lib/releaseguard.py --selftest                         green on this copy, each MUTANTS row red on its own case
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DEVICE = "scripts/build-ios-device.sh"
ROOTVIEW, VERBS, SERVER, HOST, YML = ("Sources/App/RootView.swift", "Sources/ControlSocket/Verbs.swift", "Sources/ControlSocket/ControlServer.swift",
                                      "Sources/CoreBridge/CoreHost.swift", "apps/ios/project.yml")
OWNED = [ROOTVIEW, VERBS, SERVER, HOST]
ALLOWED = {"os(macOS) || DEBUG", "os(macOS)", "DEBUG"}
OPEN_RX = re.compile(r'FixtureCore\(|ControlBootstrap\.|socketEnv\]|"mac-main-sample"|"(?:[^"\\]|\\.)*?(?:WHOOSH_[A-Z0-9_]+|--fixture-core|--rig-[a-z-]+)(?:[^"\\]|\\.)*"')
# Round 15e: a test name inside any string literal (the Release program's `strings` shows it), and the files this part owns or holds by grant
# A test name this part's files must keep for now, each with the reason and what removes it (printed, never silent).
WAIVED = {}   # round 16i: socketEnv's waiver left with NotchTwitch's guard (parts.patch of _captures/iphone-root/release-names)
TESTNAME = re.compile(r'"(?:[^"\\]|\\.)*?(WHOOSH_[A-Z0-9_]+|--fixture-core|--rig-[a-z-]+)(?:[^"\\]|\\.)*"')
MINE = ["Sources/App/RootView.swift", "Sources/App/PhoneRegistry.swift", "Sources/CoreBridge/CoreHost.swift", "Sources/CoreBridge/FixtureCore.swift",
        # round 15e: the 25 shared files granted for this one kind of change (lane/integ89 2f90473c3)
        "Sources/App/FeatureModule.swift", "Sources/App/FixtureCorpus.swift", "Sources/App/LaunchClock.swift", "Sources/App/PhoneLinks.swift",
        "Sources/App/PhoneSharedFolder.swift", "Sources/CoreBridge/FixtureFile.swift", "Sources/Design/SendWave/SendWaveCenter.swift",
        "Sources/Design/SendWave/SendWavePerfLog.swift", "Sources/Design/SendWave/SendWaveScheme.swift", "Sources/Features/BackgroundWork/BackgroundWork.swift",
        "Sources/Features/ComposerMac/ComposerModel+AI.swift", "Sources/Features/ComposerMac/ComposerModel+Pictures.swift",
        "Sources/Features/Embedding/GemmaWeights.swift", "Sources/Features/Embedding/MeaningModelRig.swift", "Sources/Features/Embedding/MeaningSearch.swift",
        "Sources/Features/MacShell/MacShellGeometry.swift", "Sources/Features/MessageBody/MessageBodyFeature.swift",
        "Sources/Features/MessageBody/MessageBodyLayout.swift", "Sources/Features/OnDeviceAI/Contract/AppleLabelJudge.swift",
        "Sources/Features/OnDeviceAI/Contract/DecisionModels.swift", "Sources/Features/OnDeviceAI/Core/LabelReaderEngine.swift",
        "Sources/Features/OnDeviceAI/Core/LayaTrace.swift", "Sources/Features/OnDeviceAI/Core/ModelsFolder.swift",
        "Sources/Features/OnDeviceAI/RigFixture.swift", "Sources/Features/QuickReply/QuickReplyModel.swift"]


def truth(cond):
    """A Swift compile condition for a Release iPhone build (unknown names are false, as in Swift)."""
    e = re.sub(r"\btrue\b", " True ", re.sub(r"\bfalse\b", " False ", cond))   # Swift's own literals
    e = re.sub(r"os\(macOS\)", " False ", e)
    e = re.sub(r"os\(iOS\)", " True ", e)
    e = re.sub(r"canImport\([A-Za-z]+\)", " True ", e)
    e = e.replace("&&", " and ").replace("||", " or ").replace("!", " not ")
    e = re.sub(r"\b(?!and\b|or\b|not\b|True\b|False\b)[A-Za-z_][A-Za-z0-9_()]*", " False ", e)
    try:
        return bool(eval(e, {"__builtins__": {}}))
    except Exception:
        return True   # an unreadable condition never counts as a guard


def lines(text):
    """Each line with (compiled in a Release iPhone build?, the conditions of the #if blocks that exclude it)."""
    stack, out = [], []   # stack of [condition, branch_is_on, taken]
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith("#if "):
            c = s[4:].split("//")[0].strip(); v = truth(c); stack.append([c, v, v])
        elif s.startswith("#elseif ") and stack:
            c = s[8:].split("//")[0].strip(); v = (not stack[-1][2]) and truth(c); stack[-1] = [c, v, stack[-1][2] or v]
        elif s.startswith("#else") and stack:
            stack[-1] = ["!(" + stack[-1][0] + ")", not stack[-1][2], True]
        elif s.startswith("#endif") and stack:
            stack.pop()
        on = all(b[1] for b in stack)
        out.append((raw, on, [b[0] for b in stack if not b[1]]))
    return out


def code_yml(text):
    """The spec without its comment lines and trailing comments."""
    return "\n".join(re.sub(r"\s+#.*$", "", l) for l in text.splitlines() if not l.lstrip().startswith("#"))


def code(raw):
    return re.sub(r"//.*$", "", raw)


def compiled_hits(text, pattern):
    """(lines of `pattern` compiled in a Release iPhone build, the guard conditions of the excluded ones)."""
    rx = re.compile(pattern)
    hits, guards = [], []
    for raw, on, excl in lines(text):
        if rx.search(code(raw)):
            (hits if on else guards).append(raw.strip() if on else " / ".join(excl))
    return hits, guards


def tracked(root):
    """The repo's tracked files (git ls-files); a copy that is no git tree: every file under it."""
    r = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        return set(r.stdout.split("\n")) - {""}
    out = set()
    for d, _, fs in os.walk(root):
        for f in fs:
            out.add(os.path.relpath(os.path.join(d, f), root))
    return out


def project_paths(yml, files):
    """[(the path as written, problem or None)] for every file path of the spec."""
    spec_dir = os.path.dirname(YML)
    out = []
    for m in re.finditer(r"^\s*-?\s*path:\s*(\S+)\s*$", yml, re.M):
        raw = m.group(1).strip('"')
        if raw.startswith("${WHOOSH_ROOT}"):
            continue   # the package (the repo itself)
        rel = os.path.normpath(os.path.join(spec_dir, raw))
        is_file = rel in files
        is_dir = any(f.startswith(rel + "/") for f in files)
        if not (is_file or is_dir):
            out.append((raw, "no tracked file or folder at %s" % rel))
        elif is_file and "/" not in raw:
            out.append((raw, "a file in apps/ios itself: the generator puts it in the root group, read from the build folder"))
        else:
            out.append((raw, None))
    for m in re.finditer(r"\$\{WHOOSH_ROOT\}/(\S+)", yml):
        rel = m.group(1).strip('"')
        out.append(("${WHOOSH_ROOT}/" + rel, None if rel in files else "no tracked file at %s" % rel))
    return out


ENGINE_SRC = "core/crates/engine/src"
RUST_HOOK = '#[cfg(feature = "test-hooks")]'
RUST_OFF = '#[cfg(not(feature = "test-hooks"))]'


def rust_spans(text):
    """[(first line, last line)] (1-based) of each item or statement right after a `#[cfg(feature = "test-hooks")]` line: to the brace that
    closes it, or to its own line when it opens no brace."""
    lines = text.split("\n")
    spans = []
    for i, l in enumerate(lines):
        if not (l.strip().startswith(RUST_HOOK) or (l.strip().startswith("#[cfg(all(") and 'feature = "test-hooks"' in l and "not(feature" not in l)):
            continue
        j = i + 1
        while j < len(lines) and lines[j].strip().startswith(("#[", "///", "//")):
            j += 1
        depth, k, opened = 0, j, False
        while k < len(lines):
            code_l = re.sub(r'"(?:[^"\\]|\\.)*"', '""', lines[k].split("//")[0])
            depth += code_l.count("{") - code_l.count("}")
            opened = opened or "{" in code_l
            if depth <= 0 and (opened or code_l.rstrip().endswith((";", ")", "}"))):
                break
            k += 1
        spans.append((j + 1, k + 1))
    return spans


def engine_hooks(src):
    """(problems, how many WHOOSH_ strings were read)"""
    bad, n = [], 0
    for p, text in sorted(src["_rust"].items()):
        spans = rust_spans(text)
        for i, l in enumerate(text.split("\n"), 1):
            c = l.split("//")[0]
            if re.search(r'"[^"]*WHOOSH_[A-Z0-9_]+[^"]*"', c):
                n += 1
                if not any(a <= i <= b for a, b in spans):
                    bad.append("%s:%d" % (p, i))
    cargo = src["_cargo"]
    if 'default = ["test-hooks"]' not in cargo.get("engine", "") or 'test-hooks = ["engine/test-hooks"]' not in cargo.get("ffi", "") \
            or "default-features = false" not in cargo.get("ffi", ""):
        bad.append("Cargo.toml: the feature is not on by default in engine, or ffi does not pass it through with engine's defaults off")
    g = src["_gen"]
    if not re.search(r'aarch64-apple-ios\) hooks="--no-default-features"', g) or "--target \"$t\" $hooks" not in g:
        bad.append("scripts/gen-swift.sh does not build aarch64-apple-ios with --no-default-features")
    return bad, n


def read(root):
    src = {p: open(os.path.join(root, p), encoding="utf-8").read() for p in OWNED + [YML, DEVICE]}
    src["_files"] = tracked(root)
    src["_rust"] = {}
    base = os.path.join(root, ENGINE_SRC)
    for d, _, fs in os.walk(base):
        for f in fs:
            if f.endswith(".rs"):
                src["_rust"][os.path.relpath(os.path.join(d, f), root)] = open(os.path.join(d, f), encoding="utf-8").read()
    src["_cargo"] = {c: open(os.path.join(root, "core/crates/%s/Cargo.toml" % c), encoding="utf-8").read() for c in ("engine", "ffi")
                     if os.path.exists(os.path.join(root, "core/crates/%s/Cargo.toml" % c))}
    gp = os.path.join(root, "scripts/gen-swift.sh")
    src["_gen"] = open(gp, encoding="utf-8").read() if os.path.exists(gp) else ""
    src["_all"] = {}
    base = os.path.join(root, "Sources")
    for d, _, fs in os.walk(base):
        for f in fs:
            if f.endswith(".swift"):
                p = os.path.relpath(os.path.join(d, f), root)
                src["_all"][p] = open(os.path.join(d, f), encoding="utf-8").read()
    return src


def judge(src):
    res, all_guards = [], []

    def case(cid, path, pattern, need_found=True):
        hits, guards = compiled_hits(src[path], pattern)
        all_guards.extend(guards)
        ok = not hits and (guards or not need_found)
        res.append((cid, ok, "%s: compiled in Release iPhone %s; guarded by %s" % (path, hits or "nothing", guards or "nothing found")))
    case("socket-start-guarded", ROOTVIEW, r"ControlBootstrap\.startOnce\(\)")
    case("bootstrap-guarded", VERBS, r"enum ControlBootstrap\b")
    case("listener-guarded", SERVER, r"static let socketName|init\?\(handle:|func start\(\)")
    case("engine-choice-guarded", HOST, r'FixtureCore\(|"--fixture-core"')
    hits, guards = compiled_hits(src[HOST], r'"WHOOSH_RIG_HIDDEN"|"--rig-hidden"')
    all_guards.extend(guards)
    body = re.search(r"public static func isRig\([^\n]*\{\n(.*?)\n    \}", src[HOST], re.S)
    live = [code(r).strip() for r, on, _ in lines(body.group(1))] if body else []
    live = [l for l, (_, on, _) in zip(live, lines(body.group(1)) if body else []) if on and l and not l.startswith("#")]
    res.append(("test-flags-guarded", not hits and bool(guards) and live == ["return false"],
                "isRig in a Release iPhone build: %s; flag reads compiled there %s" % (live or "(no isRig found)", hits or "none")))
    y = src[YML]
    m = re.search(r"\ntargets:\n  Whoosh:\n(.*?)\n  [A-Za-z]+:\n", y, re.S)
    rel = re.search(r"\n      configs:\n        Release:\n((?:          [^\n]*\n)+)", m.group(1) + "\n") if m else None
    res.append(("sample-left-out-of-release", bool(rel) and re.search(r"EXCLUDED_SOURCE_FILE_NAMES:.*mac-main-sample\.json", rel.group(1)) is not None,
                "the Whoosh target's Release settings: %r" % (rel.group(1).strip() if rel else "none")))
    mine = sorted(set(MINE) | {p for p in src["_all"] if p.startswith("Sources/ControlSocket/")})
    left = []
    for p in mine:
        for i, (raw, on, _) in enumerate(lines(src["_all"].get(p, "")), 1):
            if on:
                left += [(p, i, n) for n in TESTNAME.findall(code(raw))]
    waived = ["%s:%d %s (WAIVED: %s)" % (p, i, n, WAIVED[(p, n)]) for p, i, n in left if (p, n) in WAIVED]
    left = ["%s:%d %s" % (p, i, n) for p, i, n in left if (p, n) not in WAIVED]
    res.append(("mine-read-no-test-name", not left, "%d files read; test names compiled for a Release iPhone: %s%s" % (
        len(mine), left or "none", "; " + "; ".join(waived) if waived else "")))
    off_types, off_members, on_decl = set(), set(), set()
    for p in mine:
        owner = None
        for raw, on, _ in lines(src["_all"].get(p, "")):
            c = code(raw)
            m = re.match(r"(?:public |final |@\w+ )*(?:enum|struct|class|protocol)\s+([A-Z]\w*)", c)   # top-level types only (no indent)
            if m:
                owner = m.group(1)
                (on_decl if on else off_types).add(owner)
            m = re.search(r"\bstatic\s+(?:let|var|func)\s+(\w+)", c)
            if m and owner:
                (on_decl if on else off_members).add("%s.%s" % (owner, m.group(1)))
    off_types, off_members = off_types - on_decl, off_members - on_decl   # declared in both branches (#if ... #else): present in the build
    refs = []
    rx = re.compile(r"\b(%s)\b" % "|".join(sorted(re.escape(x) for x in off_types | off_members))) if off_types or off_members else None
    for p, text in sorted(src["_all"].items()):
        if rx is None:
            break
        for i, (raw, on, _) in enumerate(lines(text), 1):
            c = code(raw)
            if on and rx.search(c) and not re.search(r"\b(?:enum|struct|class|protocol|extension)\s+(%s)\b" % "|".join(sorted(off_types)), c):
                refs.append("%s:%d %s" % (p, i, rx.search(c).group(1)))
    res.append(("guarded-symbols-unreferenced", not refs, "%d types and %d static members are guarded out; referenced by compiled lines: %s" % (
        len(off_types), len(off_members), refs or "none")))
    sh = [l.strip() for l in src[DEVICE].splitlines() if l.strip() and not l.strip().startswith("#")]
    first = lambda rx: next((i for i, l in enumerate(sh) if re.search(rx, l)), None)
    at_path = first(r'^export PATH="\$HOME/\.cargo/bin:\$PATH"$')
    at_tool = first(r"(^|[\s;(|&])(rustup|cargo)\s")
    at_need = first(r"^need rustup\b")
    at_list = first(r"rustup target list --installed")
    ok = at_path is not None and at_tool is not None and at_path < at_tool and at_need is not None and at_list is not None and at_need < at_list
    res.append(("device-script-tool-path", ok, "%s: the PATH line at code line %s, the first rustup/cargo line at %s, `need rustup` at %s, the target list at %s" % (
        DEVICE, at_path, at_tool, at_need, at_list)))
    dev = src[DEVICE]
    header = 'echo "test names still compiled into this build (none can be switched on from the Home Screen): $TOTAL"' in dev
    strict_only = re.search(r'if \[ "\$STRICT" = 1 \] && \[ -s "\$NAMES" \]; then\n\s*refuse "a build that leaves this Mac holds no test name', dev) is not None
    other_refusals = [l.strip() for l in dev.splitlines() if l.strip().startswith(("[", "LEFT")) and "refuse" in l and ("NAMES" in l or "LEFT" in l or "test name" in l or "fixture-core" in l or "test socket" in l)]
    install_line = next((l for l in dev.splitlines() if l.strip().startswith("install)")), "")
    set_strict = [l.strip() for l in dev.splitlines() if "STRICT=1" in l and not l.strip().startswith("#")]
    ok = header and strict_only and not other_refusals and "STRICT=1" not in install_line and len(set_strict) == 1 and "--strict" in set_strict[0]
    res.append(("device-script-levels", ok, "header line %s; the names refusal under STRICT only %s; other refusals on names %s; STRICT=1 set by %s; install line %r" % (
        header, strict_only, other_refusals or "none", set_strict, install_line.strip()[:60])))
    run = re.search(r'^python3 "\$ROOT/checks/iphone/lib/releasenames\.py" --app "\$APP" --root "\$ROOT" > "\$JUDGED" 2>&1; JRC=\$\?$', dev, re.M)
    gate = re.search(r'^if \[ "\$MODE" = check \] && \[ "\$JRC" -ne 0 \]; then\n\s*refuse "', dev, re.M)
    order = bool(run and gate) and run.start() < gate.start() < dev.find('echo "check: ok')
    res.append(("device-script-judges-names", order, "the judging line %s; the refusal on its exit code in check mode %s; both before the ok line %s" % (
        bool(run), bool(gate), order)))
    hb, hn = engine_hooks(src)
    res.append(("engine-hooks-behind-feature", hn > 0 and not hb, "%d WHOOSH_ strings in the engine; outside the feature or missing: %s" % (hn, hb or "none")))
    paths = project_paths(code_yml(y), src["_files"])
    badp = ["%s (%s)" % (p, why) for p, why in paths if why]
    res.append(("project-paths-resolve", bool(paths) and not badp,
                "%d paths of apps/ios/project.yml; %s" % (len(paths), "; ".join(badp) if badp else "each reaches a tracked file from where the generator reads it")))
    names = sorted({g for gs in all_guards for g in gs.split(" / ")})
    res.append(("guards-name-macos-or-debug", bool(names) and all(n in ALLOWED for n in names),
                "the guards: %s" % names))
    opened = []
    for p, text in sorted(src["_all"].items()):
        if p in OWNED or "/Generated/" in p:
            continue
        for i, (raw, on, _) in enumerate(lines(text), 1):
            if on and OPEN_RX.search(code(raw)):
                where = "a socket verb, unreachable with no socket" if p.startswith("Sources/ControlSocket/") else "outside this round's grant"
                opened.append("(%s) %s:%d %s" % (where, p, i, code(raw).strip()[:110]))
    return res, opened


def report(results, opened, strict):
    bad = sum(not ok for _, ok, _ in results)
    for cid, ok, why in results:
        print("%s %s: %s" % ("PASS" if ok else "FAIL", cid, why))
    for o in opened:
        print("OPEN %s" % o)
    if strict:
        bad += len(opened)
    print("releaseguard: %d cases, %d failed, %d open" % (len(results), bad, len(opened)))
    print("%d checks, %d failed, 0 not judged" % (len(results), bad))   # the round's totals line (scripts/iphone-round.sh)
    return bad


G = "#if os(macOS) || DEBUG"
MUTANTS = {   # name: ((path, old, new), the case it must turn red)
    "start-unguarded": ((ROOTVIEW, "            %s\n            ControlBootstrap.startOnce()" % G, "            ControlBootstrap.startOnce()\n            %s" % G), "socket-start-guarded"),
    "start-on-iphone": ((ROOTVIEW, "            %s\n            ControlBootstrap" % G, "            #if os(iOS) || DEBUG\n            ControlBootstrap"), "socket-start-guarded"),
    "guard-named-other": ((ROOTVIEW, "            %s\n            ControlBootstrap" % G, "            #if os(macOS) || TESTING\n            ControlBootstrap"), "guards-name-macos-or-debug"),
    "bootstrap-unguarded": ((VERBS, "%s   // root round 15: no socket" % G, "//   // root round 15: no socket"), "bootstrap-guarded"),
    "listener-unguarded": ((SERVER, "    %s\n    public static let socketName" % G, "    public static let socketName"), "listener-guarded"),
    "engine-choice-unguarded": ((HOST, "        %s\n        let wantsFixture" % G, "        let wantsFixture"), "engine-choice-guarded"),
    "flags-read-on-iphone": ((HOST, "        #else\n        return false\n        #endif", "        #else\n        return env[\"WHOOSH_RIG_HIDDEN\"] == \"1\"\n        #endif"), "test-flags-guarded"),
    "privacy-beside-the-spec": ((YML, "      - path: App/PrivacyInfo.xcprivacy\n", "      - path: PrivacyInfo.xcprivacy\n"), "project-paths-resolve"),
    "path-typo": ((YML, "      - path: SettingsBundle/Settings.bundle\n", "      - path: SettingsBundle/Setting.bundle\n"), "project-paths-resolve"),
    "no-cargo-path": ((DEVICE, 'export PATH="$HOME/.cargo/bin:$PATH"\n', ""), "device-script-tool-path"),
    "cargo-path-too-late": ([(DEVICE, 'export PATH="$HOME/.cargo/bin:$PATH"\n', ""),
                             (DEVICE, "TARGETS=$(rustup target list --installed 2>&1); RC=$?\n",
                              'TARGETS=$(rustup target list --installed 2>&1); RC=$?\nexport PATH="$HOME/.cargo/bin:$PATH"\n')], "device-script-tool-path"),
    "rustup-not-asked": ((DEVICE, 'need rustup "it is installed in ~/.cargo/bin by rustup\'s installer"\n', ""), "device-script-tool-path"),
    "click-log-unguarded": (("Sources/ControlSocket/RigClickLog.swift", "        #if os(macOS) || DEBUG   // root round 15e: a Release iPhone build reads no test name\n", "        #if true\n"), "mine-read-no-test-name"),
    "clock-verb-on-iphone": (("Sources/ControlSocket/Verbs.swift", "#if os(macOS) || DEBUG   // root round 15e: the verbs exist only", "#if os(iOS) || DEBUG   // root round 15e: the verbs exist only"), "mine-read-no-test-name"),
    "twitch-read-unguarded": (("Sources/Features/Notch/NotchTwitch.swift", "        #if os(macOS) || DEBUG   // a Release iPhone build reads no test name (the lead's device check, round 16i)\n",
                               "        #if true\n"), "guarded-symbols-unreferenced"),
    "launch-trace-unguarded": (("Sources/App/LaunchClock.swift", "    #if os(macOS) || DEBUG   // root round 15e: no test name in a Release iPhone build\n    private static let tracing", "    #if true\n    private static let tracing"), "mine-read-no-test-name"),
    "install-refuses-names": ((DEVICE, 'if [ "$STRICT" = 1 ] && [ -s "$NAMES" ]; then', 'if [ -s "$NAMES" ]; then'), "device-script-levels"),
    "strict-refuses-nothing": ((DEVICE, '  refuse "a build that leaves this Mac holds no test name;', '  echo "a build that leaves this Mac holds no test name;'), "device-script-levels"),
    "install-is-strict": ((DEVICE, 'install) [ $# -eq 3 ] || usage; DEVICE="$2"; OUT="$3" ;;', 'install) [ $# -eq 3 ] || usage; DEVICE="$2"; OUT="$3"; STRICT=1 ;;'), "device-script-levels"),
    "names-judged-not-refused": ((DEVICE, '  refuse "the Release program reads a test name', '  echo "the Release program reads a test name'), "device-script-judges-names"),
    "names-refused-only-strict": ((DEVICE, 'if [ "$MODE" = check ] && [ "$JRC" -ne 0 ]; then', 'if [ "$STRICT" = 1 ] && [ "$JRC" -ne 0 ]; then'), "device-script-judges-names"),
    "names-exit-code-dropped": ((DEVICE, '> "$JUDGED" 2>&1; JRC=$?', '> "$JUDGED" 2>&1; JRC=0'), "device-script-judges-names"),
    "auto-fetch-switch-always-on": (("core/crates/engine/src/attachment_auto.rs", '#[cfg(feature = "test-hooks")]   // root round 15e (A204): the switch that turns', '//   root round 15e (A204): the switch that turns'), "engine-hooks-behind-feature"),
    "device-slice-keeps-hooks": (("scripts/gen-swift.sh", 'aarch64-apple-ios) hooks="--no-default-features" ;;', 'aarch64-apple-ios) hooks="" ;;'), "engine-hooks-behind-feature"),
    "ffi-takes-engine-defaults": (("core/crates/ffi/Cargo.toml", 'engine = { path = "../engine", default-features = false }', 'engine = { path = "../engine" }'), "engine-hooks-behind-feature"),
    "sample-shipped": ((YML, "          EXCLUDED_SOURCE_FILE_NAMES: mac-main-sample.json\n", "          SWIFT_OPTIMIZATION_LEVEL: -O\n"), "sample-left-out-of-release"),
}


def selftest():
    src = read(ROOT)
    base, _ = judge(src)
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    ok("this copy reads green on every case (red: %s)" % [c for c, g, _ in base if not g], all(g for _, g, _ in base))
    for name, (edits, case) in MUTANTS.items():
        edits = edits if isinstance(edits, list) else [edits]   # a broken copy is one edit, or several applied in order
        broken = dict(src)
        broken["_all"] = dict(src["_all"])   # a Swift file is read from both places: its own key (when a case names it) and the whole tree
        broken["_rust"] = dict(src["_rust"]); broken["_cargo"] = dict(src["_cargo"])
        CARGO = {"core/crates/engine/Cargo.toml": "engine", "core/crates/ffi/Cargo.toml": "ffi"}

        def text_of(p):
            if p in broken: return broken[p]
            if p in broken["_rust"]: return broken["_rust"][p]
            if p in CARGO: return broken["_cargo"].get(CARGO[p], "")
            if p == "scripts/gen-swift.sh": return broken["_gen"]
            return broken["_all"].get(p, "")
        missing = [p for p, old, _ in edits if text_of(p).count(old) < 1]
        if missing:
            ok("mutant %s: its text is in %s" % (name, missing), False)
            continue
        for path, old, new in edits:
            if path in broken:
                broken[path] = broken[path].replace(old, new, 1)
            if path in broken["_all"]:
                broken["_all"][path] = broken["_all"][path].replace(old, new, 1)
            if path in broken["_rust"]:
                broken["_rust"][path] = broken["_rust"][path].replace(old, new, 1)
            if path in CARGO:
                broken["_cargo"][CARGO[path]] = broken["_cargo"][CARGO[path]].replace(old, new, 1)
            if path == "scripts/gen-swift.sh":
                broken["_gen"] = broken["_gen"].replace(old, new, 1)
        red = {c for c, g, _ in judge(broken)[0] if not g}
        ok("mutant %s turns %s red (red: %s)" % (name, case, sorted(red)), case in red)
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    root = sys.argv[sys.argv.index("--root") + 1] if "--root" in sys.argv else ROOT
    results, opened = judge(read(root))
    sys.exit(1 if report(results, opened, "--strict" in sys.argv) else 0)
