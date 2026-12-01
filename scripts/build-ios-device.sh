#!/bin/sh
# THE IPHONE APP FOR A REAL IPHONE (root round 15). Release only; never the simulator, never a test copy.
#
#   sh scripts/build-ios-device.sh check <out-dir>                  an UNSIGNED Release compile for a generic iOS device: proves the device
#                                                                   slice and the Release guards compile; needs no account and no iPhone
#   sh scripts/build-ios-device.sh check --strict <out-dir>         the same, for a build that leaves this Mac (TestFlight, the App Store):
#                                                                   it also refuses on any test name still compiled in
#   sh scripts/build-ios-device.sh install <device id> <out-dir>    a SIGNED Release build for that iPhone, then its install by cable
#                                                                   (xcrun devicectl device install app)
#   sh scripts/build-ios-device.sh xcode <out-dir>                  the route through the Xcode APP (when the command line cannot sign): the
#                                                                   project generated as `install` does, its Run action set to Release and
#                                                                   checked free of any test argument or variable, then the person's three
#                                                                   steps printed (open it, choose the iPhone, press Run); it opens nothing
#   sh scripts/build-ios-device.sh selftest <out-dir>               the signing words, the account count and the xcode route, on fakes only
#                                                                   (no account, no iPhone, no build), each case seen red on its broken copy
#
# <device id>: the iPhone's UDID, its CoreDevice identifier or its name, as `xcrun devicectl list devices` shows them.
# Before `install` the owner has: plugged the iPhone in by cable, unlocked it and tapped "Trust"; turned on Developer Mode
# (Settings > Privacy & Security > Developer Mode, then a restart); signed Xcode in with the team's Apple account (Xcode > Settings > Accounts).
# A signed-in Xcode APP is not enough for the command-line route on every Mac (the owner's Mac, 23 Nov 19:55: the app showed the account
# signed in while xcodebuild logged "Failed to load credentials ... missing Xcode-Username" and "No Accounts", and that refused run emptied
# Xcode's on-disk account list, IDE.Identifiers.Prod). `install` says the list's count before the build and again after a refusal; when the
# command line cannot load the account, the refusal names the route that works: `xcode <out-dir>`, then Run in the Xcode app.
#
# What it refuses, each with its words and exit 3: a test variable in its environment (it builds the owner's copy, never a test copy);
# a Rust device slice it cannot build; for `install`, no connected iPhone with that id, Developer Mode off, a signing failure (Xcode's
# own error lines quoted), a build whose sample mail is still inside, an install the phone refused.
# Test names left in the program (round 15e, the lead's rule): two levels. `install` (a development install by cable on the owner's own
# iPhone) and `check` list each one with its count and go on: none can be switched on from the Home Screen. `check --strict` (and any
# later archive or upload command) refuses on any of them: they must be gone before a build leaves this Mac.
# Round 16i (the lead's rule, 19 Nov): each name is judged LIVE (the Release program can read it) or TEXT (proven text only: a line of
# docs/CONSTANTS.md the engine embeds, or a catalogue sentence no compiled line asks for), by checks/iphone/lib/releasenames.py. `check`
# refuses on a LIVE name at both levels; `install` lists the verdicts and goes on.
# It never asks for a password and never prints a secret: Xcode's full log stays in <out-dir>/xcodebuild.log, only its error lines are shown.
# The signing is automatic with the team set once in apps/ios/project.yml (DEVELOPMENT_TEAM); `-allowProvisioningUpdates` lets Xcode
# register the iPhone and make the four profiles (the app and its three extensions, each with the app group).
set -u

usage() { echo "usage: sh scripts/build-ios-device.sh check [--strict] <out-dir> | install <device id> <out-dir> | xcode <out-dir> | selftest <out-dir>" >&2; exit 2; }
refuse() { echo "REFUSED: $*" >&2; exit 3; }

# XCODE'S ON-DISK ACCOUNT LIST: how many account ids `defaults read com.apple.dt.Xcode DVTDeveloperAccountManagerAppleIDLists` holds under
# "IDE.Identifiers.Prod". A COUNT only: no id and no address is ever printed. Reads its text on stdin (the self-test hands it a fake).
count_ids() {
  python3 -I -c '
import re, sys
t = sys.stdin.read()
m = re.search(r"\"?IDE\.Identifiers\.Prod\"?\s*=\s*\((.*?)\)", t, re.S)
print(len([x for x in re.split(r"[,\s]+", m.group(1)) if x.strip("\"")]) if m else 0)'
}
account_count() { defaults read com.apple.dt.Xcode DVTDeveloperAccountManagerAppleIDLists 2>&1 | count_ids; }

# The words a signing refusal adds: <count before> <count after> <Xcode's log>.
signing_words() {
  if [ "$1" -ge 1 ] && [ "$2" -eq 0 ]; then
    echo "this run emptied the on-disk account list (IDE.Identifiers.Prod: $1 before, $2 after); the Xcode app may still hold the account; sign in again there only if the app shows none."
  fi
  if grep -qE "Failed to load credentials|No Accounts" "$3"; then
    echo "The command line could not load the Xcode account on this Mac (\"Failed to load credentials\" or \"No Accounts\" in Xcode's log). The route that works: sh scripts/build-ios-device.sh xcode <out-dir>, then in the Xcode app open the project it names, choose the iPhone, press Run."
  fi
}

# The generated scheme's Run action (LaunchAction) set to Release, and refused when it holds any argument, variable or test name.
scheme_release() {
  python3 -I - "$1" <<'PY'
import re, sys
path = sys.argv[1]
text = open(path).read()
m = re.search(r"<LaunchAction\b(.*?)</LaunchAction>", text, re.S)
if not m:
    print("the scheme %s has no Run action (LaunchAction)" % path); sys.exit(1)
run = m.group(0)
bad = [w for w in ("<CommandLineArguments", "<EnvironmentVariables", "WHOOSH_", "--fixture-core", "--rig-") if w in run]
if bad:
    print("the scheme's Run action holds a test argument or variable: %s" % ", ".join(bad)); sys.exit(1)
new = re.sub(r'(<LaunchAction\b[^>]*?buildConfiguration\s*=\s*")[^"]*(")', r"\1Release\2", run, count=1)
if 'buildConfiguration = "Release"' not in new and 'buildConfiguration="Release"' not in new:
    print("the scheme's Run action names no build configuration to set"); sys.exit(1)
open(path, "w").write(text.replace(run, new))
PY
}

# THE SELF-TEST CASES, on fakes only: one per point of the lead's task 3 (23 Nov). Prints one line per case; exit 1 when one fails.
selftest_cases() {
  D="$1"; F=0
  ok() { if [ "$2" = yes ]; then echo "PASS $1"; else echo "FAIL $1"; F=1; fi; }
  has() { case "$1" in *"$2"*) return 0 ;; esac; return 1; }
  # 1. the account list's count, from a fake answer of `defaults` (one id, two ids, an empty list, no key)
  ONE='{
    "IDE.Identifiers.Prod" =     (
        "00000000-FAKE-ID"
    );
}'
  TWO='{ "IDE.Identifiers.Prod" = ( "a-fake", "b-fake" ); }'
  NONE='{
    "IDE.Identifiers.Prod" =     (
    );
}'
  c1=$(printf '%s' "$ONE" | count_ids); c2=$(printf '%s' "$TWO" | count_ids); c0=$(printf '%s' "$NONE" | count_ids)
  cx=$(printf '%s' 'The domain/default pair of (com.apple.dt.Xcode, DVTDeveloperAccountManagerAppleIDLists) does not exist' | count_ids)
  ok "account-count (one $c1, two $c2, empty $c0, no key $cx)" "$([ "$c1/$c2/$c0/$cx" = 1/2/0/0 ] && echo yes)"
  # 2. the emptied list said in the refusal's words (one before, none after), and not said when it held none before
  : > "$D/plain.log"
  w=$(signing_words 1 0 "$D/plain.log"); w0=$(signing_words 0 0 "$D/plain.log")
  ok "emptied-list-said" "$(has "$w" "this run emptied the on-disk account list" && has "$w" "sign in again there only if the app shows none" && [ -z "$w0" ] && echo yes)"
  # 3. a fake Xcode log with the credentials line names the xcode route; one without names nothing
  printf '%s
' 'DVTDeveloperAccountManager: Failed to load credentials for FAKE: Invalid credentials in keychain, missing Xcode-Username' \
    'error: No Accounts: Add a new account in Accounts settings. (in target Whoosh)' > "$D/creds.log"
  printf '%s
' "error: Signing for \"Whoosh\" requires a development team." > "$D/team.log"
  r=$(signing_words 1 1 "$D/creds.log"); r0=$(signing_words 1 1 "$D/team.log")
  ok "credentials-name-the-xcode-route" "$(has "$r" "build-ios-device.sh xcode <out-dir>" && has "$r" "choose the iPhone, press Run" && [ -z "$r0" ] && echo yes)"
  # 4. the xcode route: a fake generated scheme's Run action set to Release; a scheme with a test argument refused
  printf '%s
' '<Scheme>' '   <LaunchAction' '      buildConfiguration = "Debug"' '      launchStyle = "0">' '   </LaunchAction>' '</Scheme>' > "$D/clean.xcscheme"
  printf '%s
' '<Scheme>' '   <LaunchAction' '      buildConfiguration = "Debug">' '      <CommandLineArguments>' '         <CommandLineArgument argument = "--fixture-core"/>' \
    '      </CommandLineArguments>' '   </LaunchAction>' '</Scheme>' > "$D/test.xcscheme"
  scheme_release "$D/clean.xcscheme" > "$D/clean.out" 2>&1; e1=$?
  scheme_release "$D/test.xcscheme" > "$D/test.out" 2>&1; e2=$?
  ok "xcode-route-release-no-test-argument (clean exit $e1, test exit $e2)" "$([ "$e1" -eq 0 ] && [ "$e2" -ne 0 ] && grep -q 'buildConfiguration = "Release"' "$D/clean.xcscheme" && echo yes)"
  # 5. the header says a signed-in Xcode app is not enough for the command-line route on every Mac
  ok "header-says-app-not-enough" "$(grep -q '^# A signed-in Xcode APP is not enough for the command-line route on every Mac' "$0" && echo yes)"
  return $F
}

# THE SELF-TEST: the cases on this copy (all green), then each broken copy (its own case red). Writes only in <out-dir>.
selftest() {
  D="$1"; mkdir -p "$D/clean" || refuse "cannot make $D"
  sh "$0" selftest-cases "$D/clean" > "$D/clean.txt" 2>&1; CE=$?
  cat "$D/clean.txt"; FAILS=0
  [ "$CE" -eq 0 ] || FAILS=1
  # name | the case it must turn red | the text replaced | its replacement
  python3 -I - "$0" "$D" > "$D/copies.txt" <<'PY'
import os, sys
src, d = sys.argv[1], sys.argv[2]
text = open(src).read()
copies = [
    ("count-always-one", "account-count", 'print(len([x for x in re.split(r"[,\\s]+", m.group(1)) if x.strip("\\"")]) if m else 0)', "print(1)"),
    ("emptied-never-said", "emptied-list-said", '  if [ "$1" -ge 1 ] && [ "$2" -eq 0 ]; then', '  if false; then'),
    ("route-never-named", "credentials-name-the-xcode-route", '  if grep -qE "Failed to load credentials|No Accounts" "$3"; then', '  if grep -qE "requires a development team" "$3"; then'),
    ("scheme-left-debug", "xcode-route-release-no-test-argument", 'r"\\1Release\\2"', 'r"\\1Debug\\2"'),
    ("scheme-test-argument-kept", "xcode-route-release-no-test-argument", 'bad = [w for w in', 'bad = [] and [w for w in'),
    ("header-fact-missing", "header-says-app-not-enough", "# A signed-in Xcode APP is not enough for the command-line route on every Mac", "# Signing needs the app"),
]
for name, case, old, new in copies:
    if old not in text:
        print("%s|%s|ANCHOR" % (name, case)); continue
    os.makedirs(os.path.join(d, name), exist_ok=True)
    path = os.path.join(d, name, "build-ios-device.sh")
    open(path, "w").write(text.replace(old, new, 1))
    print("%s|%s|%s" % (name, case, path))
PY
  while IFS='|' read -r name case path; do
    if [ "$path" = ANCHOR ]; then echo "FAIL broken copy $name: its text is not in this script"; FAILS=1; continue; fi
    sh "$path" selftest-cases "$(dirname "$path")" > "$(dirname "$path")/out.txt" 2>&1
    if grep -q "^FAIL $case" "$(dirname "$path")/out.txt"; then echo "PASS broken copy $name turns $case red"
    else echo "FAIL broken copy $name leaves $case green"; FAILS=1; fi
  done < "$D/copies.txt"
  N=$(( $(grep -c '' "$D/copies.txt") + $(grep -c '' "$D/clean.txt") ))
  echo "selftest: $N cases, $([ "$FAILS" -eq 0 ] && echo 0 || echo 'at least 1') failed"
  exit "$FAILS"
}

MODE="${1:-}"
case "$MODE" in
  selftest-cases) [ $# -eq 2 ] || usage; selftest_cases "$2"; exit $? ;;
  selftest) [ $# -eq 2 ] || usage; mkdir -p "$2" || refuse "cannot make $2"; selftest "$(cd "$2" && pwd -P)" ;;
esac
STRICT=0   # 1: a build that leaves this Mac refuses on any test name (check --strict); `install` never sets it
case "$MODE" in
  check) if [ "${2:-}" = --strict ]; then STRICT=1; [ $# -eq 3 ] || usage; OUT="$3"; else [ $# -eq 2 ] || usage; OUT="$2"; fi; DEVICE="" ;;
  install) [ $# -eq 3 ] || usage; DEVICE="$2"; OUT="$3" ;;
  xcode) [ $# -eq 2 ] || usage; DEVICE=""; OUT="$2" ;;
  *) usage ;;
esac

# The owner's copy only: no variable that makes a test copy, a test engine or a socket may reach this build.
for v in WHOOSH_SOCKET_DIR WHOOSH_IPHONE_SOCKET_DIR WHOOSH_MAC_SOCKET_DIR WHOOSH_FIXTURE_CORE WHOOSH_FIXTURE_PATH WHOOSH_RIG_HIDDEN WHOOSH_SHARED_SERVER RIG_APP_ARGS; do
  eval "val=\${$v:-}"
  [ -z "$val" ] || refuse "the test variable $v is set. A build for a real iPhone runs under no test variable: unset $v and run again."
done

ROOT=$(cd "$(dirname "$0")/.." && pwd -P)
# Round 15d: the tools, each found the way the other build scripts find it, and checked before its first use, so a missing tool is said as
# such and never read as something else (a rustup that was not on PATH was reported as "the target is not installed").
#   rustup, cargo   ~/.cargo/bin, put first on PATH here as scripts/gen-swift.sh does (its line 20); gen-swift.sh runs cargo
#   xcodegen        /opt/homebrew/bin/xcodegen, the absolute path scripts/build-ios.sh uses
#   xcodebuild, xcrun, lipo, codesign, plutil, python3   the system's own, on the PATH (/usr/bin; Xcode's through xcode-select)
export PATH="$HOME/.cargo/bin:$PATH"
XCODEGEN=/opt/homebrew/bin/xcodegen
need() { command -v "$1" > /dev/null 2>&1 || refuse "$1 was not found ($2). PATH is: $PATH"; }
need rustup "it is installed in ~/.cargo/bin by rustup's installer"
need xcodebuild "it comes with Xcode; xcode-select -p names the Xcode in use"
need xcrun "it comes with Xcode"
need lipo "it comes with Xcode's command line tools"
need codesign "it comes with macOS"
need plutil "it comes with macOS"
need python3 "it comes with Xcode's command line tools"
[ -x "$XCODEGEN" ] || refuse "xcodegen was not found at $XCODEGEN (the path scripts/build-ios.sh uses). Install it: brew install xcodegen"
cd "$ROOT" || refuse "cannot enter $ROOT"
mkdir -p "$OUT" || refuse "cannot make $OUT"
OUT=$(cd "$OUT" && pwd -P)
LOG="$OUT/xcodebuild.log"
APP="$OUT/Build/Products/Release-iphoneos/Whoosh.app"
VERSION=$(sed -n 's/^ *MARKETING_VERSION: *"\(.*\)"$/\1/p' apps/ios/project.yml | head -1)
[ -n "$VERSION" ] || refuse "apps/ios/project.yml holds no MARKETING_VERSION"

# The Rust engine for the device: both iOS slices (the shared xcframework keeps serving the simulator builds), and a missing slice is refused.
# The installed targets, read from rustup's own answer: a failing rustup is one sentence, a missing target another.
TARGETS=$(rustup target list --installed 2>&1); RC=$?
[ "$RC" -eq 0 ] || refuse "rustup could not list its installed targets (exit $RC): $(printf '%s' "$TARGETS" | head -2 | tr '\n' ' ')"
printf '%s\n' "$TARGETS" | grep -qx aarch64-apple-ios || refuse "the Rust target aarch64-apple-ios is not installed (rustup lists: $(printf '%s' "$TARGETS" | tr '\n' ' ')). Install it: rustup target add aarch64-apple-ios"
WHOOSH_SLICES=ios WHOOSH_REQUIRE_SLICES=1 sh scripts/gen-swift.sh || refuse "the Rust engine for the iPhone did not build (scripts/gen-swift.sh above)"
ls core/target/WhooshFFI.xcframework | grep -E '^ios-arm64' | grep -qv simulator || refuse "core/target/WhooshFFI.xcframework holds no ios-arm64 slice: $(ls core/target/WhooshFFI.xcframework | tr '\n' ' ')"

# The Xcode project is generated into the build folder, never into the worktree (as scripts/build-ios.sh does).
mkdir -p "$OUT/project"
WHOOSH_ROOT="$ROOT"; export WHOOSH_ROOT
"$XCODEGEN" generate --quiet --spec apps/ios/project.yml --project "$OUT/project" || refuse "xcodegen could not generate the project from apps/ios/project.yml"

# Xcode's own error lines, never the whole log.
xcode_errors() {
  grep -E "error:|Signing|provisioning profile|No Account|requires a development team|Developer Mode" "$LOG" | sort -u | head -20 >&2
}

if [ "$MODE" = xcode ]; then
  SCHEMEFILE="$OUT/project/Whoosh.xcodeproj/xcshareddata/xcschemes/Whoosh.xcscheme"
  [ -f "$SCHEMEFILE" ] || refuse "xcodegen made no shared scheme at $SCHEMEFILE"
  WHY=$(scheme_release "$SCHEMEFILE") || refuse "$WHY ($SCHEMEFILE)"
  echo "xcode: ok, the project is generated with its Run action in Release and no test argument or variable: $OUT/project/Whoosh.xcodeproj"
  echo "  1. open it in the Xcode app: open -a Xcode \"$OUT/project/Whoosh.xcodeproj\""
  echo "  2. choose the iPhone (by its name) as the run destination at the top of the window"
  echo "  3. press Run (the triangle, or Command R): Xcode signs with the account it holds, builds Release and installs on the iPhone"
  exit 0
fi

if [ "$MODE" = check ]; then
  xcodebuild -jobs "${WHOOSH_JOBS:-2}" -skipMacroValidation -project "$OUT/project/Whoosh.xcodeproj" -scheme Whoosh -configuration Release \
    -destination 'generic/platform=iOS' -derivedDataPath "$OUT" CODE_SIGNING_ALLOWED=NO build > "$LOG" 2>&1 \
    || { xcode_errors; refuse "the unsigned Release compile for a generic iPhone failed (Xcode's lines above; the whole log: $LOG)"; }
else
  # The iPhone: connected, paired, Developer Mode on. devicectl's own list, read as JSON (no password, no secret in it).
  LIST="$OUT/devices.json"
  xcrun devicectl list devices --json-output "$LIST" > "$OUT/devicectl-list.log" 2>&1 || refuse "xcrun devicectl could not list the devices (log: $OUT/devicectl-list.log)"
  FOUND=$(python3 -I - "$LIST" "$DEVICE" <<'PY'
import json, sys
path, want = sys.argv[1], sys.argv[2]
devs = (json.load(open(path)).get("result") or {}).get("devices") or []
for d in devs:
    hw, dp, cp = d.get("hardwareProperties") or {}, d.get("deviceProperties") or {}, d.get("connectionProperties") or {}
    if want not in (hw.get("udid"), d.get("identifier"), dp.get("name")):
        continue
    if hw.get("platform") != "iOS" or hw.get("reality") == "virtual":
        print("NOTPHONE"); sys.exit(0)
    print("%s %s %s %s" % (hw.get("udid") or "", cp.get("pairingState") or "unknown", cp.get("tunnelState") or cp.get("transportType") or "unknown",
                           dp.get("developerModeStatus") or "unknown"))
    sys.exit(0)
print("NONE")
PY
)
  set -- $FOUND
  case "${1:-NONE}" in
    NONE) refuse "no iPhone with the id '$DEVICE' is known to this Mac. Plug it in by cable, unlock it, tap Trust, then: xcrun devicectl list devices" ;;
    NOTPHONE) refuse "'$DEVICE' is not a real iPhone (a simulator or another device). This script installs on a real iPhone only." ;;
  esac
  UDID="$1"; PAIRING="${2:-unknown}"; LINK="${3:-unknown}"; DEVMODE="${4:-unknown}"
  [ "$PAIRING" = paired ] || refuse "the iPhone $DEVICE is not paired with this Mac (pairing: $PAIRING). Unlock it and tap Trust on its screen."
  [ "$LINK" != unavailable ] && [ "$LINK" != disconnected ] || refuse "the iPhone $DEVICE is not connected (connection: $LINK). Plug it in by cable and unlock it."
  [ "$DEVMODE" != disabled ] || refuse "Developer Mode is off on the iPhone $DEVICE. Turn it on: Settings > Privacy & Security > Developer Mode, then restart the iPhone."
  [ "$DEVMODE" = enabled ] || echo "note: devicectl does not say whether Developer Mode is on (read: $DEVMODE); the install below says it if it is off" >&2
  BEFORE=$(account_count)
  echo "Xcode's on-disk account list (IDE.Identifiers.Prod) holds $BEFORE account id(s) before the signed build (a count only)" >&2
  xcodebuild -jobs "${WHOOSH_JOBS:-2}" -skipMacroValidation -project "$OUT/project/Whoosh.xcodeproj" -scheme Whoosh -configuration Release \
    -destination "id=$UDID" -derivedDataPath "$OUT" -allowProvisioningUpdates build > "$LOG" 2>&1 \
    || { xcode_errors; AFTER=$(account_count); echo "Xcode's on-disk account list after the refusal: $AFTER account id(s)" >&2
         refuse "the signed Release build for the iPhone failed (Xcode's lines above; the whole log: $LOG). $(signing_words "$BEFORE" "$AFTER" "$LOG" | tr '\n' ' ')"; }
fi

# What the build holds, read from the bundle itself: a device binary, no test socket, no test engine's switch, no sample mail, the privacy manifest, the version.
[ -d "$APP" ] || refuse "no app at $APP after the build"
ARCHS=$(lipo -archs "$APP/Whoosh" 2>&1) || refuse "lipo could not read $APP/Whoosh: $ARCHS"
[ "$ARCHS" = arm64 ] || refuse "the app binary's architectures are '$ARCHS', not arm64"
xcrun vtool -show-build "$APP/Whoosh" 2>&1 | grep -q "platform IOS$" || refuse "the app binary is not built for iOS (xcrun vtool -show-build $APP/Whoosh)"
# Round 15e: every test name the bundle still holds, per file, with its count (as `strings` shows it). Two levels (the lead's rule): listed
# and accepted for `install` and `check`; refused by `check --strict`, the level of a build that leaves this Mac.
NAMES="$OUT/test-names.txt"
: > "$NAMES"
grep -r -l -a -E 'whoosh\.sock|--fixture-core|WHOOSH_[A-Z0-9_]+' "$APP" | while IFS= read -r f; do
  grep -a -o -E 'whoosh\.sock|--fixture-core|WHOOSH_[A-Z0-9_]+' "$f" | sort | uniq -c | while read -r n w; do
    echo "${f#"$APP"/} $w $n" >> "$NAMES"
  done
done
TOTAL=$(awk '{ n += $3 } END { print n + 0 }' "$NAMES")
echo "test names still compiled into this build (none can be switched on from the Home Screen): $TOTAL" >&2
sed 's/^/  /' "$NAMES" >&2
JUDGED="$OUT/test-names-judged.txt"
python3 "$ROOT/checks/iphone/lib/releasenames.py" --app "$APP" --root "$ROOT" > "$JUDGED" 2>&1; JRC=$?
echo "each test name, read by the program (LIVE) or proven text only (TEXT):" >&2
sed 's/^/  /' "$JUDGED" >&2
if [ "$MODE" = check ] && [ "$JRC" -ne 0 ]; then
  refuse "the Release program reads a test name, or the names could not be judged (exit $JRC; the LIVE lines above; the list: $JUDGED)"
fi
if [ "$STRICT" = 1 ] && [ -s "$NAMES" ]; then
  refuse "a build that leaves this Mac holds no test name; this one holds $TOTAL: $(awk '{ printf "%s %s %s; ", $1, $2, $3 }' "$NAMES")"
fi
[ ! -e "$APP/mac-main-sample.json" ] || refuse "the Release build still bundles the sample mail (Whoosh.app/mac-main-sample.json)"
[ -f "$APP/PrivacyInfo.xcprivacy" ] || refuse "the Release build has no PrivacyInfo.xcprivacy"
GOT=$(plutil -extract CFBundleShortVersionString raw "$APP/Info.plist" 2>&1)
[ "$GOT" = "$VERSION" ] || refuse "the app says version '$GOT', apps/ios/project.yml says '$VERSION'"
for x in "$APP"/PlugIns/*.appex; do
  [ -e "$x" ] || continue
  XV=$(plutil -extract CFBundleShortVersionString raw "$x/Info.plist" 2>&1)
  [ "$XV" = "$VERSION" ] || refuse "the extension $(basename "$x") says version '$XV', the app '$VERSION'"
done
BUILD=$(plutil -extract CFBundleVersion raw "$APP/Info.plist" 2>&1)
# The app's link scheme (whoosh://, declared once in apps/ios/project.yml info.properties CFBundleURLTypes, written into the built Info.plist by
# xcodegen): the provider sign-in's return and every notice link need it.
SCHEME=$(plutil -extract CFBundleURLTypes.0.CFBundleURLSchemes.0 raw "$APP/Info.plist" 2>&1)
[ "$SCHEME" = whoosh ] || refuse "the built app declares no whoosh:// link scheme (CFBundleURLTypes read: '$SCHEME')"

if [ "$MODE" = check ]; then
  echo "check: ok$([ "$STRICT" = 1 ] && echo ' (strict)'), an unsigned Release Whoosh.app for iOS arm64, version $VERSION ($BUILD), $TOTAL test names left (listed above), none read by the program, no sample mail, privacy manifest in, link scheme whoosh ($APP)"
  exit 0
fi

# Signed: every bundle's signature holds, and the app group is in each one's entitlements (names only, no secret).
codesign --verify --deep --strict "$APP" > "$OUT/codesign.log" 2>&1 || { cat "$OUT/codesign.log" >&2; refuse "the app's signature does not verify"; }
for b in "$APP" "$APP"/PlugIns/*.appex; do
  [ -e "$b" ] || continue
  codesign -d --entitlements - --xml "$b" 2>&1 | grep -q "group.io.nexus.whoosh" || refuse "$(basename "$b") is signed without the app group group.io.nexus.whoosh"
done
xcrun devicectl device install app --device "$UDID" "$APP" > "$OUT/install.log" 2>&1 || {
  grep -iE "error|developer mode|denied|untrusted|failed" "$OUT/install.log" | head -10 >&2
  refuse "the iPhone refused the install (its lines above; the whole log: $OUT/install.log)"
}
echo "install: ok, Whoosh $VERSION ($BUILD) installed on the iPhone $DEVICE ($UDID), $TOTAL test names left (listed above, none can be switched on from the Home Screen). Open it from the Home Screen; the first open asks to trust the developer in Settings > General > VPN & Device Management if the iPhone has never run an app of this team."
