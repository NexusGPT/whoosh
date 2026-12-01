#!/bin/sh
# THE HIDDEN PHONE TEST TOOL ON THE IPHONE DUO DEVICE TYPE (layer B), WITH A POSE, AND NO WINDOW.
#
#   WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-duo-rig.sh <built iPhone .app> -- <command> [args...]      (the DEFAULT pose: the one the simulator gives; prints "pose: default pose, no pose command")
#   WHOOSH_RIG_HIDDEN=1 DUO_POSE_CMD='<command with @UDID@ and @ANGLE@>' sh scripts/iphone-duo-rig.sh <built iPhone .app> --pose closed|half-open|open|1..179 -- <command> [args...]
#   sh scripts/iphone-duo-rig.sh --selftest
#
# It is a wrapper: the rig itself is scripts/iphone-rig.sh (the rig part's file, run only, never written here). The wrapper
#   1. refuses (exit 2, naming what is missing) unless ALL of these hold, read before any device is made:
#        a. the Xcode that `xcode-select -p` points at is 27.1 or later (docs/CONSTRAINTS.md, the Duo rule); the version is read with DEVELOPER_DIR set to that Xcode;
#        b. a runtime that accepts the Duo: READ from `simctl list runtimes -j` (never typed): the newest available one whose supportedDeviceTypes hold the Duo's id (on this Mac the general iOS 27.2 image does
#           NOT, the iOS-27-2-iPhone19-4 one does); it is printed ("runtime: ..."); none is exit 2. $DUO_RUNTIME_ID overrides it and must then be installed, matched on the WHOLE id (the last word of the runtime list);
#        c. a device type whose id names "Duo" is installed ($DUO_DEVICE_TYPE overrides the guess; a value that is not listed is exit 2);
#        d. ONLY when a pose is REQUESTED (--pose): a pose command is given ($DUO_POSE_CMD): there is NO simctl command for a fold or a hinge angle (docs/lanes/duo-skill-read.md "A fold without a window");
#           the one read on this Mac is named by the lead and put in DUO_POSE_CMD; none given is exit 2 naming Q5. With no --pose the run needs none: the Duo boots in its default pose and the command runs;
#        e. the pose is closed, half-open, open, or a whole number 1..179 (closed is angle 0, open is 180 for the pose command; half-open without a number is 90).
#   2. exits 6 (REFUSED) when WHOOSH_RIG_HIDDEN=1 is not set or a process named Simulator or DeviceHub (Xcode 27.2's window app) runs (DUO_ALLOW_DEVICEHUB=1, the lead only, lets DeviceHub be) (before the rig, and after the pose);
#   3. runs the rig with its OWN device name, device type and runtime (RIG_DEVICE_TYPE, RIG_RUNTIME_ID, RIG_DEVICE_NAME are set here, the caller's values for them are
#      ignored: the layer-A rig keeps its own runtime and a removed iOS runtime makes THAT rig exit 2 by itself, never a silent run on another one);
#   4. inside the rig (after the app is up, before the command) sets the pose: DUO_POSE_CMD with @UDID@ and @ANGLE@ filled in; it must open no window (the wrapper
#      checks for a Simulator process right after); a pose command that fails is exit 3 and the command is NOT run. The app is also told RIG_POSE (its test input) when a pose is requested; with none, RIG_POSE is unset and the run says "pose: default pose, no pose command".
# It never runs `open`, `lsof`, Simulator.app, `xcrun agent skills export`, or `simctl io ... screenConfig ... power`; the selftest reads its own text for each.
# The picture step of a Duo check reads the display name from `xcrun simctl io <duo> enumerate` (not guessed here; on this Mac `screenshot` with no display answers "Invalid argument", `--display=external` times out).
# DISPLAYS (read by the lead on the real Duo device): `screenshot --display=1` is the OUTER screen (466x678 points at 3x, the app's content when closed), `--display=3` the INNER screen (black when closed);
# no other name gives a file and no --display at all is "Invalid argument". The wrapper exports to the command DUO_DISPLAY (the pose's screen: 1 for closed and for the default pose, 3 for open and every angle),
# DUO_DISPLAY_OUTER=1 and DUO_DISPLAY_INNER=3. A picture tool reads DUO_DISPLAY (never types the number), or runs `sh scripts/iphone-duo-rig.sh --shot <file.png>` inside the command, which does it.
# Exit: the command's exit code, or 2 usage/missing runtime/device type/pose command, 3 pose failed, 6 REFUSED.
#
# MUTANTS (broken copies the selftest makes of this file, and the case each turns red):
#   no-xcode-check   Xcode version not read                 xcode-below-27-1-is-exit-2
#   old-xcode-ok     27.0 accepted                          xcode-below-27-1-is-exit-2
#   default-needs-cmd a run with no --pose also needs a pose command   a-run-with-no-pose-request-runs-in-the-default-pose
#   shot-no-display  --shot passes no --display             the-shot-step-passes-the-display-of-the-pose
#   display-always-1 the inner screen is never chosen       the-shot-step-passes-the-display-of-the-pose
#   no-runtime-check an empty runtime answer accepted       only-the-general-runtime-is-exit-2-with-a-plain-sentence
#   runtime-any      the runtime need not accept the Duo    only-the-general-runtime-is-exit-2-with-a-plain-sentence
#   runtime-prefix   a named runtime matched by prefix      a-named-runtime-that-is-only-the-start-of-an-installed-id-is-exit-2
#   no-duo-check    device type not checked                 no-duo-device-type-is-exit-2
#   no-pose-cmd-check a requested pose with no command accepted   a-requested-pose-with-no-pose-command-is-exit-2-naming-Q5
#   pose-unchecked   pose 0, 180, abc accepted              malformed-pose-is-exit-2-before-any-call
#   caller-runtime   caller's RIG_RUNTIME_ID wins           the-callers-RIG_RUNTIME_ID-and-RIG_DEVICE_TYPE-are-ignored
#   no-hidden-check  WHOOSH_RIG_HIDDEN not required         without-hidden-mode-is-exit-6
#   no-simulator-test Simulator process not tested          simulator-open-is-exit-6
#   pose-after-cmd   pose set after the command             the-pose-is-set-after-the-app-and-before-the-command
#   pose-fail-runs   command runs when the pose failed      a-failing-pose-is-exit-3-and-the-command-is-not-run
#   angle-wrong      half-open without number is not 90     the-pose-command-gets-udid-and-the-angle
#   uses-open        the wrapper runs open                  no-forbidden-command-in-the-text
say() { printf '%s\n' "$*"; }
SELF=$0
HERE=$(cd "$(dirname "$0")" && pwd)
# A window app is open when a process named Simulator runs, or (Xcode 27.2 has no Simulator.app: its window app is DeviceHub) one named DeviceHub runs.
# DUO_ALLOW_DEVICEHUB=1 (the lead only) lets a run start while DeviceHub is open; Simulator is never allowed.
win_open() {
  pgrep -x Simulator >/dev/null 2>&1 && { WIN=Simulator; return 0; }
  [ "${DUO_ALLOW_DEVICEHUB:-}" = 1 ] && return 1
  pgrep -x DeviceHub >/dev/null 2>&1 && { WIN=DeviceHub; return 0; }
  return 1
}

# ---------------------------------------------------------------- the picture step (runs inside the command, under the rig)
if [ "${1:-}" = "--shot" ]; then
  [ -n "${2:-}" ] || { say "usage: iphone-duo-rig.sh --shot <file.png>"; exit 2; }
  [ -n "${RIG_UDID:-}" ] && [ -n "${DUO_DISPLAY:-}" ] || { say "REFUSED: --shot runs only inside a run of this wrapper (no RIG_UDID or DUO_DISPLAY)"; exit 2; }
  xcrun simctl io "$RIG_UDID" screenshot --display="$DUO_DISPLAY" "$2"; exit $?
fi

# ---------------------------------------------------------------- the inner step (runs inside the rig, after the app is up)
if [ "${1:-}" = "--inner" ]; then
  ANGLE=$2; shift 2
  UDID=${RIG_UDID:-}
  if [ "$ANGLE" = default ]; then say "pose: default pose, no pose command"; exec "$@"; fi
  [ -n "$UDID" ] || { say "REFUSED: the pose step runs only inside the rig (no RIG_UDID)"; exit 2; }
  CMD=$(printf '%s' "$DUO_POSE_CMD" | sed -e "s/@UDID@/$UDID/g" -e "s/@ANGLE@/$ANGLE/g")
  say "pose: angle $ANGLE on $UDID"
  sh -c "$CMD"; prc=$?
  if [ "$prc" != 0 ]; then say "POSE FAILED: the pose command ended $prc; the command is not run"; exit 3; fi
  if win_open; then say "REFUSED: $WIN is open after the pose (a test window must never show on the owner's screen)"; exit 6; fi
  exec "$@"
fi

# ---------------------------------------------------------------- the checks before anything starts
preflight() {
  APP=$1; POSE=$2
  [ "${WHOOSH_RIG_HIDDEN:-}" = 1 ] || { say "REFUSED: WHOOSH_RIG_HIDDEN=1 is not set"; return 6; }
  if win_open; then say "REFUSED: $WIN is open: quit it, then run again (a test window must never show on the owner's screen)"; return 6; fi
  case "$POSE" in
    "") [ "$POSESET" = 1 ] && { say "REFUSED: --pose is empty"; return 2; }; ANGLE=default ;;
    closed) ANGLE=0 ;; open) ANGLE=180 ;; half-open) ANGLE=90 ;;
    [1-9]|[1-9][0-9]|1[0-6][0-9]|17[0-9]) ANGLE=$POSE ;;
    *) say "REFUSED: pose '$POSE' is not closed, half-open, open or a whole number from 1 to 179"; return 2 ;;
  esac
  [ "$ANGLE" = default ] || [ -n "${DUO_POSE_CMD:-}" ] || { say "REFUSED: no pose command (DUO_POSE_CMD): simctl has none for a fold or a hinge angle; the lead reads the one on this Mac (Q5)"; return 2; }
  XDIR=$(xcode-select -p) || { say "REFUSED: xcode-select -p failed"; return 2; }
  XV=$(DEVELOPER_DIR=$XDIR xcodebuild -version | sed -n '1s/^Xcode //p')
  case "$XV" in
    ''|*[!0-9.]*) say "REFUSED: could not read the Xcode version at $XDIR"; return 2 ;;
  esac
  XMAJ=${XV%%.*}; XREST=${XV#*.}; XMIN=${XREST%%.*}
  if [ "$XMAJ" -lt 27 ] || { [ "$XMAJ" = 27 ] && [ "${XMIN:-0}" -lt 1 ]; }; then
    say "REFUSED: the Duo runs only on Xcode 27.1 or later; xcode-select points at $XDIR (Xcode $XV)"; return 2
  fi
  DEVELOPER_DIR=$XDIR xcrun simctl list devicetypes > "$TMPW/dt" || { say "REFUSED: simctl list devicetypes failed"; return 2; }
  if [ -z "${DUO_DEVICE_TYPE:-}" ]; then
    DUO_DEVICE_TYPE=$(sed -n 's/.*(\(com\.apple\.CoreSimulator\.SimDeviceType\.[^)]*\)).*/\1/p' "$TMPW/dt" | grep -i duo | head -1)
  fi
  [ -n "$DUO_DEVICE_TYPE" ] && grep -q "($DUO_DEVICE_TYPE)" "$TMPW/dt" || { say "REFUSED: no iPhone Duo device type is installed (xcrun simctl list devicetypes names none${DUO_DEVICE_TYPE:+, and '$DUO_DEVICE_TYPE' is not listed})"; return 2; }
  if [ -n "${DUO_RUNTIME_ID:-}" ]; then
    # the caller names the runtime: it must be installed, matched on the WHOLE id
    DEVELOPER_DIR=$XDIR xcrun simctl list runtimes > "$TMPW/rt" || { say "REFUSED: simctl list runtimes failed"; return 2; }
    awk -v id="$DUO_RUNTIME_ID" '$NF == id' "$TMPW/rt" | grep -q . || { say "REFUSED: runtime $DUO_RUNTIME_ID is not installed on this Mac"; return 2; }
  else
    # the runtime is READ: the newest installed one whose supported device types hold the Duo's identifier (the general iOS 27.2 image does not)
    DEVELOPER_DIR=$XDIR xcrun simctl list runtimes -j > "$TMPW/rtj" || { say "REFUSED: simctl list runtimes -j failed"; return 2; }
    DUO_RUNTIME_ID=$(python3 -I -c 'import json,sys
d=json.load(open(sys.argv[1]))
c=[r for r in d.get("runtimes",[]) if r.get("isAvailable",True) and any(x.get("identifier")==sys.argv[2] for x in r.get("supportedDeviceTypes",[]))]
c.sort(key=lambda r:[int(x) for x in str(r.get("version","0")).split(".") if x.isdigit()])
print(c[-1]["identifier"] if c else "")' "$TMPW/rtj" "$DUO_DEVICE_TYPE") || { say "REFUSED: the runtime list could not be read"; return 2; }
    [ -n "$DUO_RUNTIME_ID" ] || { say "REFUSED: no installed iOS runtime accepts the iPhone Duo device type; the Duo needs its own system image (xcrun simctl list runtimes -j), download it first"; return 2; }
  fi
  say "runtime: $DUO_RUNTIME_ID (chosen: its supported device types hold $DUO_DEVICE_TYPE)"
  return 0
}

run_wrapper() {
  APP=; POSE=; POSESET=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --pose) [ $# -ge 2 ] || { say "usage: --pose needs a value"; return 2; }; POSE=$2; POSESET=1; shift 2 ;;
      --) shift; break ;;
      *) [ -z "$APP" ] && APP=$1 || { say "usage: iphone-duo-rig.sh <iPhone .app> [--pose P] -- <command>"; return 2; }; shift ;;
    esac
  done
  [ -n "$APP" ] && [ $# -gt 0 ] || { say "usage: iphone-duo-rig.sh <iPhone .app> [--pose P] -- <command> [args...]"; return 2; }
  TMPW=$(mktemp -d "${TMPDIR:-/tmp}/duorig.XXXXXX") || return 2
  preflight "$APP" "$POSE"; rc=$?
  if [ "$rc" != 0 ]; then rm -rf "$TMPW"; return $rc; fi
  RIGSH=${DUO_RIG:-$HERE/iphone-rig.sh}
  [ -f "$RIGSH" ] || { say "REFUSED: no rig at $RIGSH"; rm -rf "$TMPW"; return 2; }
  rm -rf "$TMPW"
  export DUO_POSE_CMD
  DUO_DISPLAY_OUTER=1; DUO_DISPLAY_INNER=3
  case "$ANGLE" in default|0) DUO_DISPLAY=$DUO_DISPLAY_OUTER ;; *) DUO_DISPLAY=$DUO_DISPLAY_INNER ;; esac
  export DUO_DISPLAY DUO_DISPLAY_OUTER DUO_DISPLAY_INNER
  if [ -n "$POSE" ]; then export RIG_POSE=$POSE; else unset RIG_POSE; fi
  RIG_DEVICE_NAME="Whoosh rig iPhone Duo" RIG_DEVICE_TYPE=$DUO_DEVICE_TYPE RIG_RUNTIME_ID=$DUO_RUNTIME_ID \
    sh "$RIGSH" "$APP" -- sh "$SELF" --inner "$ANGLE" "$@"
}

# ---------------------------------------------------------------- the selftest: fakes for xcode-select, xcodebuild, xcrun, pgrep and the rig
selftest() {
  FILE=${DUO_SELFTEST_FILE:-$SELF}; QUIET=${DUO_SELFTEST_QUIET:-0}
  W=$(mktemp -d "${TMPDIR:-/tmp}/duoself.XXXXXX") || exit 2
  FB=$W/bin; mkdir -p "$FB"
  cat > "$FB/xcode-select" <<'F'
#!/bin/sh
echo "$FAKE_XDIR"
F
  cat > "$FB/xcodebuild" <<'F'
#!/bin/sh
echo "xcodebuild DEVELOPER_DIR=$DEVELOPER_DIR" >> "$FAKE_LOG"
printf 'Xcode %s\nBuild version 27B52\n' "$FAKE_XV"
F
  cat > "$FB/xcrun" <<'F'
#!/bin/sh
echo "xcrun $*" >> "$FAKE_LOG"
case "$*" in
  "simctl list runtimes") printf '== Runtimes ==\niOS 26.5 (26.5 - 23F1) - com.apple.CoreSimulator.SimRuntime.iOS-26-5\n'
    case "$FAKE_RTS" in general|both) printf 'iOS 27.2 (27.2 - 24B8117) - com.apple.CoreSimulator.SimRuntime.iOS-27-2\n' ;; esac
    case "$FAKE_RTS" in duo|both) printf 'iOS 27.2 (27.2 - 24B91016s) - com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4\n' ;; esac ;;
  "simctl list runtimes -j") g='{"identifier":"com.apple.CoreSimulator.SimRuntime.iOS-27-2","version":"27.2","isAvailable":true,"supportedDeviceTypes":[{"identifier":"com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro"}]}'
    d='{"identifier":"com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4","version":"27.2","isAvailable":true,"supportedDeviceTypes":[{"identifier":"com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro"},{"identifier":"%s"}]}'
    case "$FAKE_RTS" in general) printf '{"runtimes":[%s]}\n' "$g" ;; duo) printf '{"runtimes":['"$d"']}\n' "$FAKE_DUO" ;; both) printf '{"runtimes":[%s,'"$d"']}\n' "$g" "$FAKE_DUO" ;; *) printf '{"runtimes":[]}\n' ;; esac ;;
  "simctl io "*" screenshot "*) case "$*" in *"--display="*) echo "SHOT $*" >> "$FAKE_LOG"; for last; do :; done; : > "$last" ;; *) echo "Invalid argument" >&2; exit 1 ;; esac ;;
  "simctl list devicetypes") printf '== Device Types ==\niPhone 17 Pro (com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro)\n'; [ -z "$FAKE_DUO" ] || printf 'iPhone Duo (%s)\n' "$FAKE_DUO" ;;
  *) echo "unexpected: $*" >> "$FAKE_LOG"; exit 9 ;;
esac
F
  cat > "$FB/pgrep" <<'F'
#!/bin/sh
for last; do :; done
[ "$last" = DeviceHub ] && { [ -f "$FAKE_SIM.dh" ] && exit 0; [ -f "$FAKE_SIM.dhafter" ] && [ -f "$FAKE_POSED" ] && exit 0; exit 1; }
[ -f "$FAKE_SIM" ] && { [ ! -f "$FAKE_SIM.after" ] || [ -f "$FAKE_POSED" ]; } && exit 0
[ -f "$FAKE_SIM" ] && [ ! -f "$FAKE_SIM.after" ] && exit 0
exit 1
F
  cat > "$W/rig.sh" <<'F'
#!/bin/sh
echo "RIG name=$RIG_DEVICE_NAME type=$RIG_DEVICE_TYPE runtime=$RIG_RUNTIME_ID pose=$RIG_POSE args=$*" >> "$FAKE_LOG"
RIG_UDID=FAKE-UDID; export RIG_UDID
shift 2   # <app> --
"$@"
F
  cat > "$W/pose.sh" <<'F'
#!/bin/sh
echo "POSE $*" >> "$FAKE_LOG"; [ -z "$FAKE_SIM_AFTER" ] || touch "$FAKE_POSED"; exit "${FAKE_POSE_RC:-0}"
F
  chmod +x "$FB"/* "$W/rig.sh" "$W/pose.sh"
  N=0; F=0; FAILED=""
  ok() { N=$((N+1)); if [ "$2" = 1 ]; then [ "$QUIET" = 1 ] || say "PASS $1"; else F=$((F+1)); FAILED="$FAILED $1"; [ "$QUIET" = 1 ] || say "FAIL $1"; fi; }
  go() {   # runs the wrapper from FILE under the fakes; args are the wrapper's
    : > "$W/log"
    ( export PATH="$FB:$PATH" FAKE_LOG="$W/log" FAKE_XDIR=/fake/Xcode.app FAKE_XV=${XV_:-27.2} FAKE_RTS=${RT_-both} \
        FAKE_DUO=${DUO_-com.apple.CoreSimulator.SimDeviceType.iPhone-Duo} FAKE_SIM="$W/sim" FAKE_POSED="$W/posed" FAKE_SIM_AFTER=${SIMAFTER_:-} FAKE_POSE_RC=${PRC_:-0} \
        DUO_RIG="$W/rig.sh" WHOOSH_RIG_HIDDEN=${HID_-1} DUO_POSE_CMD=${POSECMD_-"sh $W/pose.sh @UDID@ @ANGLE@"}
      unset DUO_RUNTIME_ID DUO_DEVICE_TYPE; [ -z "$OVR_" ] || export DUO_RUNTIME_ID=$OVR_
      sh "$FILE" "$@" > "$W/out" 2>&1 ) ; echo $? > "$W/rc"
  }
  reset_() { rm -f "$W/sim" "$W/sim.after" "$W/sim.dh" "$W/sim.dhafter" "$W/posed"; XV_=; RT_=both; OVR_=; DUO_=com.apple.CoreSimulator.SimDeviceType.iPhone-Duo; HID_=1; SIMAFTER_=; PRC_=0; POSECMD_="sh $W/pose.sh @UDID@ @ANGLE@"; : > "$W/log"; }
  rc() { cat "$W/rc"; }
  t() { [ "$1" = 1 ] && echo 1 || echo 0; }
  APP=/fake/Whoosh.app

  reset_; go "$APP" --pose closed -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  r=0; [ "$(rc)" = 0 ] && grep -q '^RIG name=Whoosh rig iPhone Duo type=com.apple.CoreSimulator.SimDeviceType.iPhone-Duo runtime=com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4 pose=closed' "$W/log" && grep -q '^COMMAND' "$W/log" && r=1
  ok "a-good-run-uses-the-duo-device-type-the-runtime-the-duo-accepts-and-its-own-device-name" $r

  reset_; XV_=27.0; go "$APP" -- true
  r=0; [ "$(rc)" = 2 ] && grep -q 'Xcode 27.1 or later' "$W/out" && ! grep -q '^RIG' "$W/log" && r=1; ok "xcode-below-27-1-is-exit-2" $r
  reset_; XV_=26.9; go "$APP" -- true
  r=0; [ "$(rc)" = 2 ] && ! grep -q '^RIG' "$W/log" && r=1; ok "xcode-26-is-exit-2" $r
  reset_; XV_=27.1; go "$APP" -- true
  r=0; [ "$(rc)" = 0 ] && r=1; ok "xcode-27-1-is-accepted" $r
  reset_; go "$APP" -- true
  r=0; grep -q 'xcodebuild DEVELOPER_DIR=/fake/Xcode.app' "$W/log" && r=1; ok "the-version-is-read-from-the-xcode-xcode-select-points-at" $r

  reset_; RT_=none; go "$APP" -- true
  r=0; [ "$(rc)" = 2 ] && grep -q 'no installed iOS runtime accepts the iPhone Duo' "$W/out" && ! grep -q '^RIG' "$W/log" && r=1; ok "no-runtime-at-all-is-exit-2-with-a-plain-sentence" $r
  reset_; RT_=general; go "$APP" -- true
  r=0; [ "$(rc)" = 2 ] && grep -q 'no installed iOS runtime accepts the iPhone Duo' "$W/out" && ! grep -q '^RIG' "$W/log" && r=1; ok "only-the-general-runtime-is-exit-2-with-a-plain-sentence" $r
  reset_; RT_=both; go "$APP" -- true
  r=0; [ "$(rc)" = 0 ] && grep -q "runtime=com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4" "$W/log" && grep -q '^runtime: com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4 (chosen' "$W/out" && r=1; ok "both-runtimes-the-duos-is-chosen-and-printed" $r
  reset_; RT_=duo; go "$APP" -- true
  r=0; [ "$(rc)" = 0 ] && grep -q "runtime=com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4" "$W/log" && r=1; ok "only-the-duos-runtime-is-chosen" $r
  reset_; RT_=both; OVR_=com.apple.CoreSimulator.SimRuntime.iOS-27-2; go "$APP" -- true
  r=0; [ "$(rc)" = 0 ] && grep -q 'runtime=com.apple.CoreSimulator.SimRuntime.iOS-27-2 pose' "$W/log" && r=1; ok "a-named-runtime-DUO_RUNTIME_ID-is-used-when-installed" $r
  reset_; RT_=duo; OVR_=com.apple.CoreSimulator.SimRuntime.iOS-27-2; go "$APP" -- true
  r=0; [ "$(rc)" = 2 ] && grep -q 'not installed' "$W/out" && ! grep -q '^RIG' "$W/log" && r=1; ok "a-named-runtime-that-is-only-the-start-of-an-installed-id-is-exit-2" $r
  reset_; DUO_=; go "$APP" -- true
  r=0; [ "$(rc)" = 2 ] && grep -q 'no iPhone Duo device type' "$W/out" && ! grep -q '^RIG' "$W/log" && r=1; ok "no-duo-device-type-is-exit-2" $r
  reset_; POSECMD_=; go "$APP" --pose half-open -- true
  r=0; [ "$(rc)" = 2 ] && grep -q 'Q5' "$W/out" && ! grep -q '^RIG' "$W/log" && r=1; ok "a-requested-pose-with-no-pose-command-is-exit-2-naming-Q5" $r
  reset_; POSECMD_=; go "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  r=0; [ "$(rc)" = 0 ] && grep -q '^COMMAND' "$W/log" && grep -q 'pose: default pose, no pose command' "$W/out" && grep -q 'type=com.apple.CoreSimulator.SimDeviceType.iPhone-Duo' "$W/log" && grep -q 'pose= args' "$W/log" && r=1
  ok "a-run-with-no-pose-request-runs-in-the-default-pose-with-no-pose-command" $r
  reset_; go "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  r=0; [ "$(rc)" = 0 ] && ! grep -q '^POSE' "$W/log" && grep -q '^COMMAND' "$W/log" && r=1
  ok "with-no-pose-request-the-pose-command-is-not-run-even-when-given" $r

  r=1; for p in 0 180 abc 1x -3 ""; do reset_; go "$APP" --pose "$p" -- true; [ "$(rc)" = 2 ] && ! grep -q 'xcrun\|xcodebuild\|^RIG' "$W/log" || r=0; done; ok "malformed-pose-is-exit-2-before-any-call" $r
  r=1; for p in 1 30 90 150 179 closed open half-open; do reset_; go "$APP" --pose "$p" -- true; [ "$(rc)" = 0 ] || r=0; done; ok "every-good-pose-is-accepted-1-to-179-closed-half-open-open" $r

  reset_; go "$APP" --pose 150 -- true
  r=0; grep -q '^POSE FAKE-UDID 150' "$W/log" && r=1; ok "the-pose-command-gets-udid-and-the-angle (150)" $r
  reset_; go "$APP" --pose half-open -- true; a=$(grep '^POSE' "$W/log")
  go "$APP" --pose closed -- true; b=$(grep '^POSE' "$W/log"); go "$APP" --pose open -- true; c=$(grep '^POSE' "$W/log")
  r=0; [ "$a" = "POSE FAKE-UDID 90" ] && [ "$b" = "POSE FAKE-UDID 0" ] && [ "$c" = "POSE FAKE-UDID 180" ] && r=1; ok "the-named-poses-are-angles-90-0-180" $r

  reset_; go "$APP" --pose 30 -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  r=0; ln() { grep -n "^$1" "$W/log" | head -1 | cut -d: -f1; }
  [ -n "$(ln POSE)" ] && [ -n "$(ln COMMAND)" ] && [ "$(ln POSE)" -lt "$(ln COMMAND)" ] && [ "$(ln RIG)" -lt "$(ln POSE)" ] && r=1
  ok "the-pose-is-set-after-the-app-and-before-the-command" $r
  reset_; PRC_=5; go "$APP" --pose 30 -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  r=0; [ "$(rc)" = 3 ] && ! grep -q '^COMMAND' "$W/log" && grep -q 'POSE FAILED' "$W/out" && r=1; ok "a-failing-pose-is-exit-3-and-the-command-is-not-run" $r
  reset_; go "$APP" -- sh -c 'exit 7'
  r=0; [ "$(rc)" = 7 ] && r=1; ok "the-commands-exit-code-is-kept" $r

  reset_; go "$APP" --pose closed -- sh "$FILE" --shot "$W/p.png"
  r=0; [ "$(rc)" = 0 ] && grep -q '^SHOT simctl io FAKE-UDID screenshot --display=1 ' "$W/log" && r=1
  ok "the-shot-step-passes-the-display-of-the-pose (closed: 1)" $r
  reset_; go "$APP" -- sh "$FILE" --shot "$W/p.png"
  r=0; [ "$(rc)" = 0 ] && grep -q -- '--display=1 ' "$W/log" && r=1; ok "the-shot-step-with-the-default-pose-passes-display-1" $r
  reset_; go "$APP" --pose open -- sh "$FILE" --shot "$W/p.png"
  r=0; [ "$(rc)" = 0 ] && grep -q -- '--display=3 ' "$W/log" && r=1; ok "the-shot-step-passes-the-display-of-the-pose (open: 3)" $r
  reset_; go "$APP" --pose 90 -- sh -c 'echo "D=$DUO_DISPLAY O=$DUO_DISPLAY_OUTER I=$DUO_DISPLAY_INNER" >> "$FAKE_LOG"'
  r=0; grep -q '^D=3 O=1 I=3$' "$W/log" && r=1; ok "the-display-variables-reach-the-command (DUO_DISPLAY, DUO_DISPLAY_OUTER, DUO_DISPLAY_INNER)" $r

  reset_; : > "$W/sim.dh"; go "$APP" -- true
  r=0; [ "$(rc)" = 6 ] && grep -q 'DeviceHub is open' "$W/out" && ! grep -q '^RIG\|^POSE' "$W/log" && r=1; ok "device-hub-open-is-exit-6-with-a-plain-sentence" $r
  reset_; : > "$W/sim.dh"; ( DUO_ALLOW_DEVICEHUB=1; export DUO_ALLOW_DEVICEHUB; go "$APP" -- true )
  r=0; [ "$(rc)" = 0 ] && grep -q '^RIG' "$W/log" && r=1; ok "device-hub-open-with-the-leads-override-runs" $r
  reset_; : > "$W/sim"; ( DUO_ALLOW_DEVICEHUB=1; export DUO_ALLOW_DEVICEHUB; go "$APP" -- true )
  r=0; [ "$(rc)" = 6 ] && r=1; ok "the-override-never-lets-Simulator-run" $r
  reset_; : > "$W/sim.dhafter"; SIMAFTER_=1; go "$APP" --pose 30 -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  r=0; [ "$(rc)" = 6 ] && ! grep -q '^COMMAND' "$W/log" && grep -q 'DeviceHub is open after the pose' "$W/out" && r=1; ok "device-hub-that-appears-with-the-pose-is-exit-6-and-the-command-is-not-run" $r

  reset_; HID_=; go "$APP" -- true
  r=0; [ "$(rc)" = 6 ] && ! grep -q '^RIG\|xcrun' "$W/log" && r=1; ok "without-hidden-mode-is-exit-6" $r
  reset_; : > "$W/sim"; go "$APP" -- true
  r=0; [ "$(rc)" = 6 ] && ! grep -q '^RIG\|^POSE' "$W/log" && r=1; ok "simulator-open-is-exit-6" $r
  reset_; : > "$W/sim"; : > "$W/sim.after"; SIMAFTER_=1; go "$APP" --pose 30 -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  r=0; [ "$(rc)" = 6 ] && ! grep -q '^COMMAND' "$W/log" && grep -q 'after the pose' "$W/out" && r=1; ok "a-simulator-that-appears-with-the-pose-is-exit-6-and-the-command-is-not-run" $r

  reset_; ( RIG_RUNTIME_ID=com.apple.CoreSimulator.SimRuntime.iOS-26-5 RIG_DEVICE_TYPE=com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro RIG_DEVICE_NAME=Other; export RIG_RUNTIME_ID RIG_DEVICE_TYPE RIG_DEVICE_NAME; go "$APP" -- true )
  r=0; grep -q 'name=Whoosh rig iPhone Duo type=com.apple.CoreSimulator.SimDeviceType.iPhone-Duo runtime=com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4' "$W/log" && r=1; ok "the-callers-RIG_RUNTIME_ID-and-RIG_DEVICE_TYPE-are-ignored" $r

  r=1
  sed -n '/^# -*  *the inner step/,/^# -*  *the selftest/p' "$FILE" | sed -e 's/#.*$//' | grep -E '(^|[;&|(:])[[:space:]]*(open|lsof)[[:space:]]|screenConfig|agent skills export' > /dev/null && r=0
  ok "no-forbidden-command-in-the-text (open, lsof, screenConfig, agent skills export)" $r

  rm -rf "$W"
  if [ "$QUIET" = 1 ]; then echo "$N $F$FAILED"; return; fi
  # the mutants: each broken copy must turn its named case red
  M=$(mktemp -d "${TMPDIR:-/tmp}/duomut.XXXXXX"); MN=0; MF=0
  mutant() {   # name, sed expression, case that must fail
    MN=$((MN+1)); sed -e "$2" "$SELF" > "$M/$1.sh"
    if cmp -s "$M/$1.sh" "$SELF"; then say "PROBLEM: mutant $1 changes nothing"; MF=$((MF+1)); return; fi
    res=$(DUO_SELFTEST_FILE="$M/$1.sh" DUO_SELFTEST_QUIET=1 sh "$SELF" --selftest)
    case "$res" in *"$3"*) say "RED: $1 -> $3" ;; *) say "PROBLEM: mutant $1 not red on $3 (read: $res)"; MF=$((MF+1)) ;; esac
  }
  mutant no-xcode-check 's/^  if \[ "\$XMAJ" -lt 27 \].*$/  if false; then/' xcode-below-27-1-is-exit-2
  mutant old-xcode-ok 's/\[ "\${XMIN:-0}" -lt 1 \]/[ "${XMIN:-0}" -lt 0 ]/' xcode-below-27-1-is-exit-2
  mutant no-runtime-check 's/^    \[ -n "\$DUO_RUNTIME_ID" \] || { say "REFUSED: no installed.*$/    true/' only-the-general-runtime-is-exit-2-with-a-plain-sentence
  mutant runtime-any 's/ and any(x.get("identifier")==sys.argv\[2\] for x in r.get("supportedDeviceTypes",\[\]))//; s/if r.get("isAvailable",True) and any(x.get("identifier")==sys.argv\[2\] for x in r.get("supportedDeviceTypes",\[\]))\]/if r.get("isAvailable",True)]/' only-the-general-runtime-is-exit-2-with-a-plain-sentence
  mutant runtime-prefix "s/awk -v id=\"\\\$DUO_RUNTIME_ID\" '\\\$NF == id'/awk -v id=\"\$DUO_RUNTIME_ID\" 'index(\$NF, id) == 1'/" a-named-runtime-that-is-only-the-start-of-an-installed-id-is-exit-2
  mutant shot-no-display 's/screenshot --display="\$DUO_DISPLAY" "\$2"/screenshot "$2"/' the-shot-step-passes-the-display-of-the-pose
  mutant display-always-1 's/\*) DUO_DISPLAY=\$DUO_DISPLAY_INNER ;;/*) DUO_DISPLAY=$DUO_DISPLAY_OUTER ;;/' the-shot-step-passes-the-display-of-the-pose
  mutant no-duo-check 's/^  \[ -n "\$DUO_DEVICE_TYPE" \] && grep.*$/  true/' no-duo-device-type-is-exit-2
  mutant no-pose-cmd-check 's/^  \[ "\$ANGLE" = default \] || \[ -n "\${DUO_POSE_CMD:-}" \] ||.*$/  true/' a-requested-pose-with-no-pose-command-is-exit-2-naming-Q5
  mutant default-needs-cmd 's/^  \[ "\$ANGLE" = default \] || \[ -n "\${DUO_POSE_CMD:-}" \] ||/  [ -n "${DUO_POSE_CMD:-}" ] ||/' a-run-with-no-pose-request-runs-in-the-default-pose-with-no-pose-command
  mutant default-runs-pose 's/^  if \[ "\$ANGLE" = default \]; then say "pose: default pose, no pose command"; exec "\$@"; fi$/  true/' with-no-pose-request-the-pose-command-is-not-run-even-when-given
  mutant pose-unchecked 's/^    \*) say "REFUSED: pose.*$/    *) ANGLE=0 ;;/' malformed-pose-is-exit-2-before-any-call
  mutant caller-runtime 's/RIG_RUNTIME_ID=\$DUO_RUNTIME_ID //' the-callers-RIG_RUNTIME_ID-and-RIG_DEVICE_TYPE-are-ignored
  mutant no-hidden-check 's/^  \[ "\${WHOOSH_RIG_HIDDEN:-}" = 1 \] ||.*$/  true/' without-hidden-mode-is-exit-6
  mutant no-simulator-test 's/^  if win_open; then say "REFUSED: \$WIN is open: quit.*$/  true/' simulator-open-is-exit-6
  mutant no-devicehub-test 's/pgrep -x DeviceHub/pgrep -x Nothing/' device-hub-open-is-exit-6-with-a-plain-sentence
  mutant override-skips-simulator 's/^  pgrep -x Simulator >\/dev\/null 2>&1 \&\& { WIN=Simulator; return 0; }$/  [ "${DUO_ALLOW_DEVICEHUB:-}" = 1 ] \&\& return 1; pgrep -x Simulator >\/dev\/null 2>\&1 \&\& { WIN=Simulator; return 0; }/' the-override-never-lets-Simulator-run
  mutant override-ignored 's/^  \[ "\${DUO_ALLOW_DEVICEHUB:-}" = 1 \] \&\& return 1$/  true/' device-hub-open-with-the-leads-override-runs
  mutant pose-after-cmd 's/^  sh -c "\$CMD"; prc=\$?$/  "$@" ; sh -c "$CMD"; prc=$?/' the-pose-is-set-after-the-app-and-before-the-command
  mutant pose-fail-runs 's/if \[ "\$prc" != 0 \]; then say "POSE FAILED.*$/if [ "$prc" != 0 ]; then say "POSE FAILED: x"; fi/' a-failing-pose-is-exit-3-and-the-command-is-not-run
  mutant angle-wrong 's/half-open) ANGLE=90/half-open) ANGLE=45/' the-named-poses-are-angles-90-0-180
  mutant no-after-pose-sim 's/^  if win_open; then say "REFUSED: \$WIN is open after the pose.*$/  true/' a-simulator-that-appears-with-the-pose-is-exit-6-and-the-command-is-not-run
  mutant uses-open 's/^  say "pose: angle \$ANGLE on \$UDID"$/  \: open -a Simulator; say "pose: angle $ANGLE on $UDID"/' no-forbidden-command-in-the-text
  rm -rf "$M"
  say "MUTANTS: $MN broken copies, $MF not red"
  TOTAL=$((N + MN)); BAD=$((F + MF))
  say "$TOTAL checks, $BAD failed, 0 not judged"
  [ "$BAD" = 0 ]
}

case "${1:-}" in
  --selftest) selftest; exit $? ;;
esac
run_wrapper "$@"
exit $?
