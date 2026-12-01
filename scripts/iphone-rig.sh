#!/bin/sh
# ONE COPY OF THE IPHONE APP, ON ITS OWN SIMULATOR DEVICE, FOR ONE COMMAND, WITH NO WINDOW. NEVER TWO.
#
#   WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh <built iPhone .app for the simulator> -- <command> [args...]
#   WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh --with-mac <built Mac .app> <built iPhone .app> -- <command> [args...]
#   WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh --with-mac --shared-server <built Mac .app> <built iPhone .app> -- <command> [args...]
#   sh scripts/iphone-rig.sh --selftest
#
# The model is scripts/launch-one.sh (the Mac app's hidden launcher); the owner's rule is the same
# (2026-11-08 16:30: "on all tests, EVER, i want you to stop the preview opening EVER"):
#   · it uses ONLY `xcrun simctl`. It never runs `open`, never starts Simulator.app, never starts Xcode. A booted
#     simulator device has no window unless Simulator.app is open; so this script REFUSES (exit 6, "REFUSED:
#     Simulator.app is open") when a process named Simulator runs, before it starts, after the device booted, and
#     after the command ended (a Simulator that appeared during the run is reported with exit 6 as well);
#   · it needs WHOOSH_RIG_HIDDEN=1 (exit 6 otherwise), and gives the app WHOOSH_RIG_HIDDEN=1 too;
#   · it creates ONE device of its own, named $RIG_DEVICE_NAME, on the runtime $RIG_RUNTIME_ID (default: the installed iOS 27.2 one), and touches no other device
#     (it finds its device by that exact name; the NexusTV devices and every other device are never listed for action);
#   · the phone's system is told, on every run after the install and before the command, that the app may open its own link schemes (xcrun simctl spawn <udid>
#     defaults write com.apple.launchservices.schemeapproval "com.apple.CoreSimulator.CoreSimulatorBridge-->scheme" -string <bundle id>): without it the system
#     shows its own "Open in <app>?" prompt over the app and the app never receives a simctl openurl link. The schemes are read from the bundle's Info.plist
#     (CFBundleURLTypes) and the bundle id from the same file, never typed here; one line per scheme, `link scheme approved: <scheme> -> <id> (exit N)`; an app
#     with no scheme gets no approval and one line saying so; a failing approval is a stated line ("link scheme NOT approved") and the run goes on;
#   · the app gets a private control-socket folder $D. The app (Sources/ControlSocket/ControlServer.swift:7-8,15) binds
#     $WHOOSH_SOCKET_DIR/whoosh.sock, and a simulator app shares the host's file system, so the host reaches the same
#     file. The folder is /tmp/wrig-<pid> (RIG_ROOT, default /tmp): a unix socket path is limited to 104 bytes
#     (ControlServer.swift:26 refuses a longer one, ENAMETOOLONG) and the device's own data folder under
#     ~/Library/Developer/CoreSimulator/Devices/<udid>/data/... is about 150 bytes before the file name;
#   · the test engine by default: the app is launched with `--fixture-core` (Sources/CoreBridge/CoreHost.swift:16,
#     the same flag launch-one.sh passes the Mac copy; RIG_APP_ARGS overrides, even to empty). Nothing leaves this Mac;
#   · one phone rig at a time: a mkdir lock that holds the holder's pid (a dead holder's lock is cleared);
#   · every simctl call runs under a time limit (perl alarm; this Mac has no `timeout`).
#
# The command runs with: D, WHOOSH_SOCKET_DIR, WHOOSH_IPHONE_SOCKET_DIR (all three = the phone's socket folder),
# RIG_UDID, RIG_PID (the app's pid on the host: a simulated process is a host process), WHOOSH_RIG_HIDDEN=1.
# With --with-mac the Mac hidden copy runs first (through scripts/launch-one.sh, unchanged), the phone rig runs inside
# it, and then WHOOSH_SOCKET_DIR stays the Mac copy's folder (launch-one's), WHOOSH_IPHONE_SOCKET_DIR is the phone's, and
# WHOOSH_MAC_SOCKET_DIR (read by journeys/J7.py:61) is the Mac copy's folder too.
# With --shared-server (only with --with-mac; item f3cafb91) BOTH copies run the REAL engine against ONE loopback IMAP and SMTP test server, so an archive or a reply on the
# phone can reach the Mac: the rig starts checks/realcore_mailfake.py (`--serve --act`, 127.0.0.1 only, one seeded account, mail the Mac and the phone both read), launches the
# Mac copy with `--rig-hidden` and the phone without `--fixture-core`, hands both WHOOSH_CORE_PLAIN_LOOPBACK=1 and WHOOSH_CORE_CHECK_SERVERS=<imap>:<smtp> (the engine's
# rig-only seam, core/crates/engine/src/rust_core.rs: loopback ports only), exports WHOOSH_SHARED_SERVER=<imap>:<smtp> to the command, and stops the server by its pid at the end.
# Every other run keeps the test engine. Nothing leaves this Mac: the server has no other address, the copies have no real account, the Keychain items are the rig's own.
# With --with-mac the working folder becomes the repository root (launch-one.sh reads docs/pipeline.env from there).
#
# Exit: the command's exit code, or
#   2   usage, a missing app, runtime or device type            3   boot, install, launch failed, or NO SOCKET
#   4   DIED: the app was gone when the command ended           6   REFUSED (hidden mode not set, or Simulator.app is open)
#   7   REFUSED: the test iPhone's own services (PosterBoard, SpringBoard) crash at start, also after one reset; the command is NOT run
#   75  BUSY: the lock stayed held for RIG_BUSY_WAIT seconds
# A damaged test device (19 Nov: PosterBoard crashed 2 to 3 times at every start and macOS showed a dialog each time, 55 records in one day) is never used:
#   · a marker $RIG_STATE_DIR/wrig.dirty-<udid> (default ~/Library/Caches/io.nexus.whoosh.rig/: a folder a restart of the Mac does not clear, unlike RIG_ROOT=/tmp)
#     is written before the device starts and removed only after a shutdown that has been seen complete (the device reads Shutdown). One marker per device (its udid
#     is in the name): a marker left by one device never resets another. A marker found at the next run means the last run did not end cleanly: the device is
#     erased BEFORE it boots (one line says so);
#   · after the boot, bootstatus and a settle time (RIG_SETTLE, default 5 s) the rig LISTS the file names in RIG_CRASH_DIR (default ~/Library/Logs/DiagnosticReports)
#     that begin PosterBoard or SpringBoard and are newer than the start (names only, a record is never opened). One or more: shutdown, erase, start once more, count
#     again; clean the second time: the run goes on with one line saying a reset was needed; not clean: shutdown and exit 7 with
#     `REFUSED: the test iPhone's own services crash at start (<names>)`, the command is not run. A caller stops its round at that first line;
#   · the crash records are counted once more at the END of the command (newer than the start): one or more print one line, the device is shut down and the marker is
#     LEFT, so the next start resets the device; the command's own exit code is kept;
#   · RIG_RESET=1 erases the device at the start of a run whatever its state (off by default). The app install and the link approval come after the erase, as before.
# The search model's download can be judged on the phone: the app (Sources/Features/Embedding/MeaningModelRig.swift:30) downloads only from a loopback address named in its launch
# environment, WHOOSH_RIG_EMBED_BASE, and reads a small file list from $D/embed-fixture.json. Unless WHOOSH_RIG_EMBED_PORT is set or RIG_EMBED_STUB=0, the rig starts a small
# file server on 127.0.0.1 (a port the system picks) that serves the five small files of the decision-model stub (checks/settingsaimac-check.py LAYA_FILES, 150000 bytes of 'A'
# each), writes that list to $D/embed-fixture.json BEFORE the launch, launches the app with WHOOSH_RIG_EMBED_BASE=http://127.0.0.1:<port>/, and stops the server by its pid when
# the run ends (a line `model stub: ...` says so). WHOOSH_RIG_EMBED_PORT=<digits> (as for scripts/launch-one.sh) means a check starts its own stub on that port: the rig only
# passes WHOOSH_RIG_EMBED_BASE=http://127.0.0.1:<port>/ and starts none. RIG_EMBED_STUB=0: no stub, no variable (the app then refuses the download in words).
# RELAUNCH (a check ends the test copy and starts it again, same container, same WHOOSH_* environment, still hidden):
#   from INSIDE the driven command:  sh scripts/iphone-rig.sh --relaunch        (no other argument; needs WHOOSH_RIG_HIDDEN=1 and $D, which the command already has)
#   exit 0 = the control socket $D/whoosh.sock answers again; the new pid is in $D/app.pid (RIG_PID stays the first launch's); 6 = hidden mode not set; 2 = no $D of a rig run;
#   3 = the app did not come back within the first launch's time limit, ONE line of cause on the last line. The data container is kept (no uninstall, no install, no erase).
# DEVICE KEYCHAIN: WHOOSH_CORE_DEVICE_KEYCHAIN reaches the phone as follows. A caller's value wins (0 and empty pass nothing; 1 on a build without the entitlement prints the "asked" line below).
# Unset: on a shared-server run (the phone on the real engine) the default FOLLOWS THE APP: 1 when the app holds `keychain-access-groups` (line "device Keychain on"), nothing with the line
# "device Keychain off" when it does not (a simulator build without it refuses every write, status -34018; apps/ios/project.yml CODE_SIGNING_ALLOWED[sdk=iphonesimulator*]=NO). Other runs: only a caller's value.
# The hidden Mac copy (--with-mac) is launched before the phone and gets none of this: the value goes only into the phone's SIMCTL_CHILD environment.
# apps/ios/project.yml CODE_SIGNING_ALLOWED[sdk=iphonesimulator*]=NO, and the device Keychain then refuses every write, status -34018). A value of 0 or empty passes nothing asked.
# When it is asked and the app holds no `keychain-access-groups` entitlement, one line at the start says the Keychain will refuse (a build without the Keychain entitlement). Two sources, a read each:
#   1. the executable's own section: `otool -s __TEXT __entitlements <app>/<CFBundleExecutable>` (a simulator build keeps its entitlements THERE, not in the signature: measured by the lead on a signed
#      simulator app, where `codesign -d --entitlements -` printed an empty dict). The hex of the section's own data is decoded and searched for the key, in file order and in 4-byte-word order, so the key
#      must be inside the entitlements section itself, never anywhere else in the binary (a string table or a framework name cannot match);
#      Real format (read by the lead on a signed simulator app): a line `<path>:`, a line `Contents of (__TEXT,__entitlements) section`, then per line an address, a TAB and up to four 4-byte
#      words, each printed with its bytes REVERSED (`6d783f3c` is `<?xm`); the last line can hold fewer words. The self-test's fake prints that shape, its first two lines being the real ones.
#   2. `codesign -d --entitlements - <app>` (a device app keeps them in the signature).
#   The word "adhoc" is not the test: the build without the entitlement is linker-signed ad hoc too.
# Every phone run exports RIG_IPHONE_RELAUNCH to the command: the relaunch command line (`sh <this script> --relaunch`), run it with `sh -c "$RIG_IPHONE_RELAUNCH"`.
# RIG_MAIL_ACCOUNTS=N (1 to 9; a shared-server run serves RIG_MAIL_ACCOUNTS_DEFAULT=5 accounts when it is unset; 1 = the one account, no flag, no RIG_MAIL_ADDRESSES; set without --shared-server: exit 2): the server is started with `--accounts N --accounts-file <f>` (checks/realcore_mailfake.py must serve N distinct accounts and
# write one address per line to <f>; see docs/lanes/rig.md "Several accounts"); the rig exports RIG_MAIL_ADDRESSES (the N addresses, comma-separated, in the file's order) to the command.
# Every run prints:   instances: phone-rig=N simulator-app=N     (N counted after the shutdown)
#
# Config (environment):
#   RIG_DEVICE_NAME  default "Whoosh rig iPhone 17 Pro"      RIG_DEVICE_TYPE  default com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro
#   RIG_RUNTIME_ID   default com.apple.CoreSimulator.SimRuntime.iOS-27-2 (iOS 26.5 was removed on 18 Nov 2026). Matched against the WHOLE id the runtime
#                    list prints (its last word), so ...iOS-27-2 never picks ...iOS-27-2-iPhone19-4. A runtime that is not installed is exit 2 naming it:
#                    the rig never runs on another one (test row IP-rig-4)
#   Rig-only inputs for the app's space (the app's own words are the launch arguments; nothing enters Swift as a number):
#     RIG_SPACE=WxH           --layout-space WxH        the space, in points, the app lays out in (466x678); phone-shots crops each picture to it
#     RIG_BAR_EDGE=leading|trailing   --vertical-bar-edge <edge>   the edge the system's vertical bar sits on (never inferred by the app)
#     RIG_SYSTEM_COLUMN=<1..200>   --system-column <pt>   (only with RIG_BAR_EDGE) the width in points of the system's side column, a real safe-area inset at that edge: the app's box is that much narrower, as on a real Duo (84)
#     RIG_FOLD_BAND=X,Y,WxH   --fold-band X,Y,WxH       the fold band, a rectangle in points inside the space
#     RIG_POSE=closed|half-open|open|<1..179>   --pose <value>     the pose; a number is the hinge angle in degrees
#     RIG_OUTER_EDGE=leading|trailing|top|bottom   --outer-edge <edge>   the edge the outer (cover) screen is on
#   Unset: nothing is passed. A malformed value is exit 2 before any simctl call. They are added AFTER RIG_APP_ARGS, so overriding RIG_APP_ARGS never drops them.
#   RIG_LEAVE_WELCOME=1 (leave the first-launch welcome before the command) · RIG_LAUNCH_TRIES (5) · RIG_LAUNCH_PAUSE (5 s) · the retry installs the app again
#   (a fresh container: the app is uninstalled after the boot and before the install, every run)
#   RIG_SETTLE (5 s: the wait after bootstatus before the crash records are counted; a crash after it is caught by the count at the end of the run)
#   RIG_STATE_DIR (~/Library/Caches/io.nexus.whoosh.rig: where the markers live; the self-test points it at a fake folder) · RIG_CRASH_DIR (~/Library/Logs/DiagnosticReports; the self-test points it at a fake folder)
#   RIG_EMBED_STUB (1; 0 = no model stub) · WHOOSH_RIG_EMBED_PORT (digits: a check's own stub on that loopback port; the rig starts none)
#   RIG_RESET (1: erase the device before the boot, whatever its state) · RIG_SHUTDOWN_WAIT (60 s: how long a shutdown may take to read Shutdown)
#   RIG_ROOT (/tmp) · RIG_APP_ARGS (--fixture-core) · RIG_WAIT (60 s for the socket, stretched by the machine load like every simctl limit) · RIG_BUSY_WAIT (120 s)
#   RIG_LAUNCH_ONE   the Mac launcher (default scripts/launch-one.sh next to this file; the selftest points it at a fake)
#   logs             $RIG_ROOT/wrig-simctl.log (every simctl call and answer) and $RIG_ROOT/wrig-app.log (the app's output); kept
# MUTANTS: broken copy | what it breaks | the selftest case that turns red (a copy of this file; run by hand, results in _captures/rig/rig-mutants.log)
#   default-26-5               the default runtime is the removed iOS 26.5            default-runtime-is-the-installed-iOS-27-2..., and every run case (exit 2)
#   first-ios-runtime          the runtime check takes the first iOS runtime listed    a-runtime-that-is-not-installed-is-exit-2..., default-runtime-... (IP-rig-4)
#   grep-F-id                  the runtime id is grepped, not matched whole            default-runtime-..., a-runtime-id-that-is-only-the-start-of-an-installed-one...
#   space-ignored              RIG_SPACE is not passed as --layout-space               RIG_SPACE-passes---layout-space-466x678..., all-five-inputs-pass-their-arguments...
#   bar-edge-always            --vertical-bar-edge is passed when RIG_BAR_EDGE is unset   unset-space-inputs-pass-nothing, RIG_SPACE-passes...
#   pose-unchecked             RIG_POSE=0 or 180 is accepted                           a-malformed-space-input-is-exit-2-naming-it-before-any-simctl-call
#   devicehub-not-matched      sim_procs matches only Simulator, not DeviceHub (Xcode 27.2's window app)   refusal-when-DeviceHub-process-is-reported..., a-run-with-RIG_SPACE-and-DeviceHub-open-...
#   column-dropped             RIG_SYSTEM_COLUMN is not passed as --system-column     RIG_SYSTEM_COLUMN=84-passes---system-column-84-after-the-bar-edge
#   column-unchecked           any RIG_SYSTEM_COLUMN value is passed                    a-system-column-that-is-not-a-whole-number-from-1-to-200-...
#   column-no-edge-check       RIG_SYSTEM_COLUMN is accepted without RIG_BAR_EDGE       a-system-column-without-RIG_BAR_EDGE-is-exit-2-...
#   simulator-test-removed     the Simulator process test answers 0                    refusal-when-Simulator-process-is-reported, a-run-with-RIG_SPACE-and-Simulator.app-open...
#   fixture-core-dropped       the default launch arguments lose --fixture-core        environment-D-..., without-the-flag-no-server..., unset-space-inputs-pass-nothing
#   open-called                the rig runs `open`                                    no-call-of-open
#   approval-removed           approve_schemes is not called                          link-scheme-is-approved-..., two-schemes-..., a-failing-approval-...
#   scheme-typed               the scheme is typed (whoosh), not read from the Info.plist   a-bundle-with-another-scheme-is-approved-under-its-own-name
#   no-scheme-approves         an app with no scheme is approved anyway                an-app-with-no-link-scheme-...
#   marker-never-read          the unclean-end marker is ignored at the start          a-marker-left-by-an-unclean-end-erases-the-device-before-the-boot
#   marker-in-tmp              the marker is kept under RIG_ROOT, not RIG_STATE_DIR      the-marker-survives-a-wiped-RIG_ROOT-...
#   marker-any-device          a marker of ANY device resets this one                   a-marker-of-another-device-does-not-reset-this-one-and-is-left-alone
#   no-end-count               the records are not counted at the end of the run        a-record-that-appears-during-the-command-leaves-the-marker-...
#   embed-env-dropped          the app is launched without WHOOSH_RIG_EMBED_BASE         the-model-stub-serves-the-five-files-...
#   embed-stub-not-started     the file server is not started (the variable stays)       the-model-stub-serves-the-five-files-...
#   embed-stub-not-stopped     the file server is left running at the end of the run     the-model-stub-is-stopped-with-the-run
#   embed-port-ignored         WHOOSH_RIG_EMBED_PORT is not honoured                     a-check-s-own-stub-port-...
#   relaunch-no-hidden-check   --relaunch runs without WHOOSH_RIG_HIDDEN=1               a-relaunch-outside-the-hidden-mode-is-refused-exit-6-...
#   relaunch-no-wait           --relaunch returns 0 without waiting for the socket       a-relaunch-that-never-answers-ends-non-zero-...
#   relaunch-env-dropped       the relaunch loses the saved launch environment           a-relaunch-keeps-the-container-and-the-whole-launch-environment
#   keychain-default-on        the Keychain flag is on by default again on shared-server runs   the-device-keychain-flag-is-off-by-default-also-on-shared-server-runs
#   keychain-ask-dropped       a caller's 1 is not passed to the app                           the-device-keychain-flag-asked-by-the-caller-reaches-the-app
#   keychain-default-always-on a shared-server run passes 1 whatever the app holds            keychain-default-is-OFF-with-its-line-for-an-app-without-the-group-...
#   keychain-default-never-on  a shared-server run never passes the default                    keychain-default-is-ON-for-an-app-with-the-group-...
#   keychain-caller-0-lost     a caller's 0 is replaced by the app's answer                    a-caller-s-0-or-empty-wins-over-an-app-with-the-group
#   keychain-asked-line-dropped a caller's 1 on an app without the group prints nothing         a-caller-s-1-on-an-app-without-the-group-is-passed-and-keeps-the-asked-line
#   keychain-warning-off      no line for an asked flag on a build without the entitlement   an-asked-keychain-on-a-linker-signed-app-without-the-section-..., ...-when-both-reads-fail-...
#   keychain-warning-always   the line without looking at any entitlement                    an-ad-hoc-simulator-app-with-the-entitlement-in-its-section-prints-no-line
#   keychain-section-unread   only the signature is read (the section is skipped)            an-ad-hoc-simulator-app-with-the-entitlement-in-its-section-prints-no-line
#   keychain-empty-section-ok an empty section (header, no data) counts as the entitlement   an-asked-keychain-on-a-linker-signed-app-without-the-section-prints-the-line
#   always-erase               the device is erased on every run                       no-marker-and-no-record-means-no-erase
#   crash-count-off            the crash records are not counted                       a-PosterBoard-record-after-the-start-..., records-after-both-starts-...
#   old-record-counted         a record older than the start is counted too            a-record-older-than-the-start-is-not-counted
#   refuse-runs-command        the REFUSED exit goes on and runs the command           records-after-both-starts-are-REFUSED-...
#   marker-removed-early       the marker is removed before the shutdown is seen done  the-marker-stays-when-the-shutdown-did-not-complete, ...-is-removed-after-a-completed-shutdown
#   reset-option-ignored       RIG_RESET=1 does nothing                                RIG_RESET-1-erases-the-device-before-the-boot-whatever-its-state
#   crash-file-opened          (guard, not a mutant) the records are listed by name only: the self-test records are unreadable files
set -u

SELF="$0"
case "$SELF" in /*) ;; *) SELF="$(cd "$(dirname "$0")" && pwd -P)/$(basename "$0")" ;; esac
REPO="$(cd "$(dirname "$SELF")/.." && pwd -P)"

say() { printf '%s\n' "$*"; }

# ---------------------------------------------------------------------------------------------- the selftest
selftest() {
  # a SHORT folder: the fake app binds a unix socket under it (limit 104 bytes), and $TMPDIR here is already about 50
  T_ROOT=$(mktemp -d "${RIG_SELFTEST_ROOT:-/tmp}/wrigst.XXXXXX") || { say "selftest: no temp folder"; return 2; }
  FK="$T_ROOT/fake"; mkdir -p "$FK/bin" "$T_ROOT/root" "$T_ROOT/app/Whoosh.app" "$T_ROOT/mac/Whoosh.app/Contents"
  printf '%s\n' '<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict><key>CFBundleIdentifier</key><string>io.nexus.whoosh</string></dict></plist>' > "$T_ROOT/app/Whoosh.app/Info.plist"
  # fake xcrun: records its arguments; answers like simctl (list runtimes, list devices, create, boot, install, launch, terminate, shutdown)
  cat > "$FK/bin/xcrun" <<'FAKEXCRUN'
#!/bin/sh
echo "xcrun $*" >> "$FAKE_LOG"
[ "$1" = simctl ] || { echo "fake xcrun: not simctl" >&2; exit 9; }
v="$2"; shift 2
case "$v" in
  list)
    case "$1" in
      runtimes) echo "== Runtimes =="; echo "iOS 27.2 (27.2 - 24B91016s) - com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4"
                echo "iOS 27.2 (27.2 - 24B8117) - com.apple.CoreSimulator.SimRuntime.iOS-27-2"; echo "tvOS 26.5 (26.5 - 23L470) - com.apple.CoreSimulator.SimRuntime.tvOS-26-5" ;;
      devices) echo "== Devices =="; echo "-- tvOS 26.5 --"; cat "$FAKE_DIR/devices" ;;
    esac ;;
  create) udid=AAAAAAAA-1111-2222-3333-444444444444; echo "    $1 ($udid) (Shutdown) " >> "$FAKE_DIR/devices"; echo "$udid" ;;
  boot) grep -q "($1)" "$FAKE_DIR/devices" || { echo "no such device" >&2; exit 1; }
        if [ "${FAKE_FAIL:-}" = boot ]; then echo "boot failed" >&2; exit 1; fi
        sed "s/($1) (Shutdown)/($1) (Booted)/" "$FAKE_DIR/devices" > "$FAKE_DIR/d2" && mv "$FAKE_DIR/d2" "$FAKE_DIR/devices"
        # a damaged device: its own service crashes at start and macOS writes a record (FAKE_CRASH=first: the first boot only, a reset cures it; always: every boot)
        b=$(cat "$FAKE_DIR/boots" 2>/dev/null || echo 0); b=$((b+1)); echo "$b" > "$FAKE_DIR/boots"
        if [ "${FAKE_CRASH:-}" = always ] || { [ "${FAKE_CRASH:-}" = first ] && [ "$b" = 1 ]; }; then
          : > "$FAKE_CRASH_DIR/${FAKE_CRASH_NAME:-PosterBoard}-2026-11-19-$b.ips"; chmod 000 "$FAKE_CRASH_DIR/${FAKE_CRASH_NAME:-PosterBoard}-2026-11-19-$b.ips"
        fi ;;
  install) if [ -n "${FAKE_SLOW_ONCE:-}" ] && [ ! -e "$FAKE_DIR/slow-install" ]; then : > "$FAKE_DIR/slow-install"; exit 142; fi
           if [ "${FAKE_FAIL:-}" = install ]; then echo "install failed" >&2; exit 1; fi ;;
  launch)
    if [ -n "${FAKE_LAUNCH_FAIL_ONCE:-}" ] && [ ! -e "$FAKE_DIR/launched-once" ]; then
      : > "$FAKE_DIR/launched-once"; echo 'The request was denied by service delegate (SBMainWorkspace) for reason: NotFound ("Application \"io.nexus.whoosh\" is unknown to FrontBoard").' >&2; exit 1
    fi
    echo "env: $(env | grep '^SIMCTL_CHILD_' | sed 's/=.*//' | sort | tr '\n' ' ')" >> "$FAKE_LOG"
    echo "env-socket: ${SIMCTL_CHILD_WHOOSH_SOCKET_DIR:-}" >> "$FAKE_LOG"
    echo "env-hidden: ${SIMCTL_CHILD_WHOOSH_RIG_HIDDEN:-}" >> "$FAKE_LOG"
    echo "env-embed: ${SIMCTL_CHILD_WHOOSH_RIG_EMBED_BASE:-}" >> "$FAKE_LOG"
    echo "env-servers: ${SIMCTL_CHILD_WHOOSH_CORE_CHECK_SERVERS:-} loopback=${SIMCTL_CHILD_WHOOSH_CORE_PLAIN_LOOPBACK:-}" >> "$FAKE_LOG"
    echo "env-keychain: ${SIMCTL_CHILD_WHOOSH_CORE_DEVICE_KEYCHAIN:-}" >> "$FAKE_LOG"
    [ -e "$FAKE_DIR/nosock" ] || python3 -c 'import socket,sys; s=socket.socket(socket.AF_UNIX); s.bind(sys.argv[1])' "${SIMCTL_CHILD_WHOOSH_SOCKET_DIR}/whoosh.sock" || exit 1
    echo "io.nexus.whoosh: $FAKE_APP_PID" ;;
  spawn) echo "spawn-args: $*" >> "$FAKE_LOG"
         if [ "${FAKE_FAIL:-}" = approve ]; then echo "spawn failed" >&2; exit 1; fi ;;
  terminate) : ;;
  uninstall) : ;;
  bootstatus) : ;;
  shutdown) [ -z "${FAKE_SHUTDOWN_STUCK:-}" ] || exit 0
            sed "s/($1) (Booted)/($1) (Shutdown)/" "$FAKE_DIR/devices" > "$FAKE_DIR/d2" && mv "$FAKE_DIR/d2" "$FAKE_DIR/devices" ;;
  erase) if grep -q "($1) (Booted)" "$FAKE_DIR/devices"; then echo "Unable to erase contents and settings in current state: Booted" >&2; exit 164; fi ;;
  *) echo "fake xcrun: unknown verb $v" >&2; exit 9 ;;
esac
FAKEXCRUN
  printf '%s\n' '#!/bin/sh' 'echo "ps $*" >> "$FAKE_LOG"' 'cat "$FAKE_DIR/ps" 2>&1' > "$FK/bin/ps"
  cat > "$FK/bin/codesign" <<'FAKECS'
#!/bin/sh
echo "codesign $*" >> "$FAKE_LOG"
# (the fake otool below answers the section) FAKE_SIGNED=device: the signature holds the key; FAKE_SIGNED=entitled: ad hoc signed WITH a keychain access group; FAKE_SIGNED=plain: ad hoc, linker-signed, no entitlement (the unsigned simulator build); unset: the tool fails
case "${FAKE_SIGNED:-}" in
  device) echo "Executable=x" >&2; echo "[Dict]"; echo "	[Key] keychain-access-groups"; echo "	[Value]"; echo "		[Array]"; echo "			[String] io.nexus.whoosh.rig"; exit 0 ;;
  entitled) echo "Executable=x" >&2; echo "CodeDirectory v=20400 flags=0x2(adhoc) Signature=adhoc" >&2; echo "[Dict]"; exit 0 ;;   # a signed simulator build: an EMPTY dict
  plain) echo "Executable=x" >&2; echo "CodeDirectory v=20400 flags=0x20002(adhoc,linker-signed)" >&2; exit 0 ;;
  *) echo "$2: code object is not signed at all" >&2; exit 1 ;;
esac
FAKECS
  cat > "$FK/bin/otool" <<'FAKEOT'
#!/bin/sh
echo "otool $*" >> "$FAKE_LOG"
# the section __TEXT,__entitlements of the executable: FAKE_SIGNED=entitled: data holding the key, printed as 4-byte words in host order (little endian: each word reversed), as otool prints them;
# plain: the section header only (an empty section); else: otool fails
case "${FAKE_SIGNED:-}" in
  entitled) echo "$4:"; echo "Contents of (__TEXT,__entitlements) section"
            python3 -I -c '
import struct
real = ["6d783f3c 6576206c 6f697372 31223d6e", "2022302e 6f636e65 676e6964 5455223d"]   # the two real lines the lead read (address 1000033ce, 1000033de), words with their bytes reversed
d = b"".join(struct.pack("<I", int(w, 16)) for l in real for w in l.split())
d += b"<key>keychain-access-groups</key><key>com.apple.developer.usernotifications.communication</key>xy"   # 2 bytes over: a short last word
words = [d[i:i+4] for i in range(0, len(d), 4)]
words = ["%08x" % struct.unpack("<I", w)[0] if len(w) == 4 else w[::-1].hex() for w in words]
for i in range(0, len(words), 4):
    print("%016x\t%s " % (0x1000033ce + 16 * (i // 4), " ".join(words[i:i+4])))'; exit 0 ;;
  plain) echo "$2"; echo "Contents of (__TEXT,__entitlements) section"; exit 0 ;;
  *) echo "otool: no such file" >&2; exit 1 ;;
esac
FAKEOT
  printf '%s\n' '#!/bin/sh' 'echo "open $*" >> "$FAKE_LOG"' 'echo "open $*" >> "$FAKE_DIR/open.calls"' > "$FK/bin/open"
  # fake launch-one: same shape (APP_ARGS words, then the command), exports the Mac copy's folder the way launch-one does
  cat > "$FK/launch-one.sh" <<'FAKEL1'
#!/bin/sh
echo "launch-one $*" >> "$FAKE_LOG"
echo "launch-env: ${LAUNCH_ENV:-}" >> "$FAKE_LOG"
bundle="$1"; shift 2
while [ $# -gt 0 ]; do case "$1" in --*) shift ;; *) break ;; esac; done
mkdir -p "$FAKE_DIR/macrun"; WHOOSH_SOCKET_DIR="$FAKE_DIR/macrun"; D="$FAKE_DIR/macrun"; export WHOOSH_SOCKET_DIR D
exec "$@"
FAKEL1
  cat > "$FK/mailfake.py" <<'FAKESRV'
import os, sys, time
a = sys.argv
d = os.environ["FAKE_DIR"]
open(d + "/srv.args", "w").write(" ".join(a[1:]))
if os.environ.get("FAKE_SRV_FAIL"):
    sys.exit(1)
open(d + "/srv.pid", "w").write(str(os.getpid()))
open(a[a.index("--ports-file") + 1], "w").write("4101:4102\n")
if "--accounts-file" in a and not os.environ.get("FAKE_NO_ACCOUNTS"):
    open(a[a.index("--accounts-file") + 1], "w").write("".join("account%d@whoosh-check.invalid\n" % k for k in range(1, int(a[a.index("--accounts") + 1]) + 1)))
time.sleep(600)
FAKESRV
  chmod +x "$FK/bin/otool" "$FK/bin/codesign" "$FK/bin/xcrun" "$FK/bin/ps" "$FK/bin/open" "$FK/launch-one.sh"
  n=0; bad=0
  ok() { n=$((n+1)); if [ "$2" = 1 ]; then say "PASS $1"; else say "FAIL $1"; bad=$((bad+1)); fi; }
  reset() {
    : > "$FK/log"; rm -f "$FK/open.calls" "$FK/cmd.out" "$FK/ps"; : > "$FK/ps"
    printf '%s\n' '-- tvOS 26.5 --' '    NexusTV-1080p (3C0A0020-7494-4149-8764-091FB4E0FB84) (Shutdown) ' > "$FK/devices"
    printf '    a-user-ios (BBBBBBBB-1111-2222-3333-444444444444) (Booted) \n' >> "$FK/devices"
    rm -rf "$T_ROOT/root" "$FK/macrun" "$T_ROOT/crash" "$T_ROOT/state"; mkdir -p "$T_ROOT/root" "$T_ROOT/crash" "$T_ROOT/state"; rm -f "$FK/boots"; MK="$T_ROOT/state/wrig.dirty-AAAAAAAA-1111-2222-3333-444444444444"
  }
  run() {  # run <hidden:1|0> <args...>; output to $FK/out, status to $FK/rc
    _h="$1"; shift
    if [ "$_h" = 1 ]; then _hv=1; else _hv=""; fi
    ( PATH="$FK/bin:$PATH" FAKE_LOG="$FK/log" FAKE_DIR="$FK" FAKE_APP_PID=$$ RIG_ROOT="$T_ROOT/root" RIG_BUSY_WAIT=${T_BUSY:-0} RIG_WAIT=3 \
      FAKE_CRASH_DIR="$T_ROOT/crash" RIG_CRASH_DIR="$T_ROOT/crash" RIG_STATE_DIR="$T_ROOT/state" RIG_SETTLE=0 RIG_SHUTDOWN_WAIT=2 \
      RIG_LAUNCH_ONE="$FK/launch-one.sh" RIG_MAILFAKE="$FK/mailfake.py" WHOOSH_RIG_HIDDEN="$_hv" sh "$SELF" "$@" ) > "$FK/out" 2>&1
    echo $? > "$FK/rc"
  }
  verbs() { grep '^xcrun simctl ' "$FK/log" | awk '{print $3}' | grep -E '^(boot|install|launch|terminate|shutdown)$' | tr '\n' ' '; }
  APP="$T_ROOT/app/Whoosh.app"
  CMDOK='sh -c "echo COMMAND >> \"$FAKE_LOG\"; env | grep -E \"^(D|WHOOSH_SOCKET_DIR|WHOOSH_IPHONE_SOCKET_DIR|RIG_UDID|RIG_PID)=\" | sort > \"$FAKE_DIR/cmd.out\""'

  reset; run 0 "$APP" -- true
  [ "$(cat "$FK/rc")" = 6 ] && ! grep -q 'xcrun' "$FK/log" && grep -q 'WHOOSH_RIG_HIDDEN=1 is required' "$FK/out"; ok "refusal-without-WHOOSH_RIG_HIDDEN (exit 6, no simctl call)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; echo "  501 /Applications/Xcode.app/Contents/Developer/Applications/Simulator.app/Contents/MacOS/Simulator" > "$FK/ps"
  run 1 "$APP" -- true
  [ "$(cat "$FK/rc")" = 6 ] && grep -q 'REFUSED: Simulator.app is open' "$FK/out" && ! grep -q 'simctl boot' "$FK/log"; ok "refusal-when-Simulator-process-is-reported (exit 6, no boot)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; echo "  501 /Applications/Xcode.app/Contents/Applications/DeviceHub.app/Contents/MacOS/DeviceHub" > "$FK/ps"
  run 1 "$APP" -- true
  [ "$(cat "$FK/rc")" = 6 ] && grep -q 'REFUSED: DeviceHub is open' "$FK/out" && ! grep -q 'simctl boot' "$FK/log"; ok "refusal-when-DeviceHub-process-is-reported (exit 6, no boot)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  [ "$(cat "$FK/rc")" = 0 ] && [ "$(verbs)" = "boot install launch terminate shutdown " ] && grep -n '' "$FK/log" | awk -F: '/xcrun simctl launch/{l=$1} /^[0-9]+:COMMAND/{c=$1} /xcrun simctl terminate/{t=$1} END{exit !(l<c && c<t)}'
  ok "order-boot-install-launch-command-terminate-shutdown" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"; exit 7'
  [ "$(cat "$FK/rc")" = 7 ] && [ "$(verbs)" = "boot install launch terminate shutdown " ] && grep -q '(AAAAAAAA-1111-2222-3333-444444444444) (Shutdown)' "$FK/devices"
  ok "device-shut-down-when-the-command-fails (exit 7 kept, device Shutdown)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_FAIL=install; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"' )
  [ "$(cat "$FK/rc")" = 3 ] && ! grep -q '^COMMAND' "$FK/log" && grep -q 'simctl shutdown' "$FK/log" && [ ! -e "$T_ROOT/root/wrig.lock" ]
  ok "device-shut-down-when-install-fails (exit 3, command not run, lock gone)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- true
  [ "$(cat "$FK/rc")" = 0 ] && grep -n '' "$FK/log" | awk -F: '/xcrun simctl bootstatus/{s=$1} /xcrun simctl uninstall/{u=$1} /xcrun simctl install/{i=$1} /xcrun simctl boot /{b=$1} END{exit !(b<s && s<u && u<i)}'
  ok "fresh-container-the-app-is-uninstalled-after-boot-and-bootstatus-and-before-install" $([ $? = 0 ] && echo 1 || echo 0)

  reset; rm -f "$FK/slow-install"; ( export FAKE_SLOW_ONCE=1; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && [ "$(grep -c 'simctl install' "$FK/log")" = 2 ] && grep -q 'install hit its time limit' "$FK/out"
  ok "install-that-hits-its-time-limit-is-asked-again-once-and-the-run-goes-on" $([ $? = 0 ] && echo 1 || echo 0)

  reset; rm -f "$FK/launched-once"; ( export FAKE_LAUNCH_FAIL_ONCE=1 RIG_LAUNCH_PAUSE=0; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && [ "$(grep -c 'simctl launch' "$FK/log")" = 2 ] && [ "$(grep -c 'simctl install' "$FK/log")" = 2 ] && grep -q 'launch try 1' "$FK/out"
  ok "launch-is-retried-once-on-unknown-to-FrontBoard-and-the-run-goes-on" $([ $? = 0 ] && echo 1 || echo 0)

  reset; rm -f "$FK/launched-once"; ( export FAKE_LAUNCH_FAIL_ONCE=1 RIG_LAUNCH_TRIES=1; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 3 ] && grep -q 'LAUNCH FAILED after 1 tries' "$FK/out" && grep -q 'simctl shutdown' "$FK/log"
  ok "launch-failure-after-the-tries-is-exit-3-and-the-device-is-shut-down" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- true; _a=$(grep -c '^leave-welcome:' "$FK/out")
  reset; ( export RIG_LEAVE_WELCOME=1; run 1 "$APP" -- true )
  [ "$_a" = 0 ] && [ "$(cat "$FK/rc")" = 0 ] && grep -q '^leave-welcome: ' "$FK/out"
  ok "leave-welcome-step-runs-only-when-asked (it answers on a socket that serves nothing: not done, and the run goes on)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- true
  [ "$(cat "$FK/rc")" = 0 ] && [ ! -e "$FK/open.calls" ] && ! grep -q '^open ' "$FK/log"
  ok "no-call-of-open" $([ $? = 0 ] && echo 1 || echo 0)

  reset; mkdir -p "$T_ROOT/root/wrig.lock" && echo $$ > "$T_ROOT/root/wrig.lock/pid"
  run 1 "$APP" -- true
  [ "$(cat "$FK/rc")" = 75 ] && grep -q 'BUSY' "$FK/out" && ! grep -q 'simctl boot' "$FK/log"
  ok "lock-held-by-a-live-pid-is-BUSY (exit 75)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; mkdir -p "$T_ROOT/root/wrig.lock" && echo 999999 > "$T_ROOT/root/wrig.lock/pid"
  run 1 "$APP" -- true
  [ "$(cat "$FK/rc")" = 0 ] && grep -q 'stale lock of pid 999999 cleared' "$FK/out" && [ ! -e "$T_ROOT/root/wrig.lock" ]
  ok "stale-lock-is-cleared-and-lock-is-released-after-the-run" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- sh -c 'env | grep -E "^(D|WHOOSH_SOCKET_DIR|WHOOSH_IPHONE_SOCKET_DIR|RIG_UDID|RIG_PID)=" | sort > "$FAKE_DIR/cmd.out"'
  _d=$(sed -n 's/^D=//p' "$FK/cmd.out")
  [ -n "$_d" ] && [ "$(sed -n 's/^WHOOSH_SOCKET_DIR=//p' "$FK/cmd.out")" = "$_d" ] && [ "$(sed -n 's/^WHOOSH_IPHONE_SOCKET_DIR=//p' "$FK/cmd.out")" = "$_d" ] \
    && [ "$(sed -n 's/^RIG_UDID=//p' "$FK/cmd.out")" = AAAAAAAA-1111-2222-3333-444444444444 ] && [ "$(sed -n 's/^RIG_PID=//p' "$FK/cmd.out")" = "$$" ] \
    && grep -q "^env-socket: $_d\$" "$FK/log" && grep -q '^env-hidden: 1$' "$FK/log" && grep -q -- 'simctl launch .* io.nexus.whoosh --fixture-core' "$FK/log" \
    && [ ${#_d} -lt 60 ]
  ok "environment-D-WHOOSH_SOCKET_DIR-WHOOSH_IPHONE_SOCKET_DIR-RIG_UDID-RIG_PID-and-app-gets-socket-folder-and-fixture-core" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- true
  _d=$(sed -n 's/^socket folder: //p' "$FK/out" | head -1)
  [ -n "$_d" ] && [ ! -e "$_d" ] && [ "$(tail -1 "$FK/out")" = "instances: phone-rig=0 simulator-app=0" ] \
    && sed -n 1,4p "$FK/out" | grep -q '^device: AAAAAAAA' && sed -n 1,4p "$FK/out" | grep -q '^runtime: ' && sed -n 1,4p "$FK/out" | grep -q '^bundle id: io.nexus.whoosh' && sed -n 1,5p "$FK/out" | grep -q '^socket folder: '
  ok "first-lines-name-udid-runtime-bundle-id-socket-folder-and-last-line-is-the-count-line-folder-removed" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- true; run 1 "$APP" -- true
  [ "$(grep -c 'simctl create' "$FK/log")" = 1 ] && ! grep -E 'simctl (boot|shutdown|terminate|install|launch) .*(3C0A0020|BBBBBBBB)' "$FK/log" > "$FK/touch.out" 2>&1 && grep -q 'BBBBBBBB-1111-2222-3333-444444444444) (Booted)' "$FK/devices"
  ok "only-its-own-device-is-touched-and-created-once (NexusTV and another device untouched)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- sh -c 'echo "  501 /x/Simulator.app/Contents/MacOS/Simulator" > "$FAKE_DIR/ps"'
  [ "$(cat "$FK/rc")" = 6 ] && grep -q 'REFUSED: Simulator.app is open' "$FK/out" && [ "$(verbs)" = "boot install launch terminate shutdown " ]
  ok "Simulator-appearing-during-the-run-is-exit-6-after-cleanup" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 --with-mac "$T_ROOT/mac/Whoosh.app" "$APP" -- sh -c 'env | grep -E "^(WHOOSH_SOCKET_DIR|WHOOSH_IPHONE_SOCKET_DIR|WHOOSH_MAC_SOCKET_DIR)=" | sort > "$FAKE_DIR/cmd.out"'
  _m=$(sed -n 's/^WHOOSH_SOCKET_DIR=//p' "$FK/cmd.out"); _p=$(sed -n 's/^WHOOSH_IPHONE_SOCKET_DIR=//p' "$FK/cmd.out")
  [ "$(sed -n 's/^WHOOSH_MAC_SOCKET_DIR=//p' "$FK/cmd.out")" = "$_m" ] && [ "$(cat "$FK/rc")" = 0 ] && [ "$_m" = "$FK/macrun" ] && [ -n "$_p" ] && [ "$_p" != "$_m" ] && grep -q 'launch-one .* -- --fixture-core sh ' "$FK/log" && [ "$(verbs)" = "boot install launch terminate shutdown " ] \
    && grep -q "^env-socket: $_p\$" "$FK/log"
  ok "with-mac-nests-the-phone-rig-in-launch-one (WHOOSH_SOCKET_DIR=Mac folder, WHOOSH_IPHONE_SOCKET_DIR=phone folder)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; rm -f "$FK/srv.args" "$FK/srv.pid"; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- sh -c 'env | grep -E "^(WHOOSH_SOCKET_DIR|WHOOSH_IPHONE_SOCKET_DIR|WHOOSH_SHARED_SERVER)=" | sort > "$FAKE_DIR/cmd.out"'
  _sp=$(cat "$FK/srv.pid" 2>&1)
  [ "$(cat "$FK/rc")" = 0 ] && grep -q -- '--serve --act' "$FK/srv.args" && grep -q 'launch-one .* -- --rig-hidden sh ' "$FK/log" && ! grep 'launch-one' "$FK/log" | grep -q -- '--fixture-core' \
    && grep -q 'launch-env: .*WHOOSH_CORE_PLAIN_LOOPBACK=1 WHOOSH_CORE_CHECK_SERVERS=4101:4102' "$FK/log" && grep -q '^env-servers: 4101:4102 loopback=1$' "$FK/log" \
    && ! grep 'simctl launch' "$FK/log" | grep -q -- '--fixture-core' && grep -q 'simctl launch .* io.nexus.whoosh -AppleLanguages' "$FK/log" \
    && [ "$(sed -n 's/^WHOOSH_SHARED_SERVER=//p' "$FK/cmd.out")" = 4101:4102 ] && grep -q '^shared server: IMAP and SMTP ports 4101:4102 on 127.0.0.1 only' "$FK/out" \
    && ! kill -0 "$_sp" > "$FK/kill.out" 2>&1 && [ "$(tail -2 "$FK/out" | head -1)" != "" ] && grep -q '^instances: mail-server=0$' "$FK/out" && [ -z "$(find "$T_ROOT/root" -maxdepth 1 -name 'wrig-srv-*')" ]
  ok "shared-server-both-copies-on-the-real-engine-server-started-before-and-stopped-by-pid-after (no --fixture-core, loopback env for both, WHOOSH_SHARED_SERVER for the command)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; rm -f "$FK/srv.args"; run 1 --with-mac "$T_ROOT/mac/Whoosh.app" "$APP" -- sh -c 'env | grep -E "^WHOOSH_SHARED_SERVER=" > "$FAKE_DIR/cmd.out"; true'
  [ "$(cat "$FK/rc")" = 0 ] && [ ! -e "$FK/srv.args" ] && [ ! -s "$FK/cmd.out" ] && grep -q 'launch-one .* -- --fixture-core sh ' "$FK/log" && grep -q 'simctl launch .* --fixture-core' "$FK/log"
  ok "without-the-flag-no-server-no-variable-and-the-test-engine-stays" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 --shared-server "$APP" -- true
  [ "$(cat "$FK/rc")" = 2 ] && grep -q 'goes after --with-mac' "$FK/out" && ! grep -q 'xcrun' "$FK/log"
  ok "shared-server-without-with-mac-is-refused-exit-2" $([ $? = 0 ] && echo 1 || echo 0)

  reset; rm -f "$FK/srv.args"; ( export FAKE_SRV_FAIL=1; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- true )
  [ "$(cat "$FK/rc")" = 3 ] && grep -q 'NO SHARED SERVER' "$FK/out" && ! grep -q 'launch-one' "$FK/log" && ! grep -q 'xcrun' "$FK/log"
  ok "a-mail-server-that-does-not-start-is-exit-3-and-nothing-is-launched" $([ $? = 0 ] && echo 1 || echo 0)

  # ---- the default runtime and the space inputs (rows IP-rig-1, IP-rig-2, IP-rig-4 and the ix-rig-space cases)
  _launchline() { grep 'xcrun simctl launch' "$FK/log" | head -1; }

  reset; run 1 "$APP" -- true
  [ "$(cat "$FK/rc")" = 0 ] && grep 'xcrun simctl create' "$FK/log" | grep -q 'SimRuntime.iOS-27-2$' && ! grep -q 'iPhone19-4' "$FK/log" && grep -q '^runtime: iOS 27.2 (27.2 - 24B8117) (com.apple.CoreSimulator.SimRuntime.iOS-27-2)$' "$FK/out"
  ok "default-runtime-is-the-installed-iOS-27-2-matched-by-its-whole-id (the iPhone19-4 line listed first is not taken)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_RUNTIME_ID=com.apple.CoreSimulator.SimRuntime.iOS-26-5; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"' )
  [ "$(cat "$FK/rc")" = 2 ] && grep -q 'runtime com.apple.CoreSimulator.SimRuntime.iOS-26-5 is not installed' "$FK/out" && [ "$(verbs)" = "" ] && ! grep -q 'simctl create' "$FK/log" && ! grep -q '^COMMAND' "$FK/log" && [ ! -e "$T_ROOT/root/wrig.lock" ]
  ok "a-runtime-that-is-not-installed-is-exit-2-naming-it-and-no-other-runtime-is-used (IP-rig-4)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_RUNTIME_ID=com.apple.CoreSimulator.SimRuntime.iOS-27; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 2 ] && grep -q 'is not installed' "$FK/out" && ! grep -q 'simctl create' "$FK/log"
  ok "a-runtime-id-that-is-only-the-start-of-an-installed-one-is-not-installed (no prefix match)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- true
  _l=$(_launchline)
  [ "$(cat "$FK/rc")" = 0 ] && ! printf '%s' "$_l" | grep -q -- '--layout-space\|--vertical-bar-edge\|--fold-band\|--pose\|--outer-edge' && printf '%s' "$_l" | grep -q -- '--fixture-core'
  ok "unset-space-inputs-pass-nothing (no --layout-space, --vertical-bar-edge, --fold-band, --pose, --outer-edge)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_SPACE=466x678; run 1 "$APP" -- sh -c 'env | grep "^RIG_SPACE=" > "$FAKE_DIR/cmd.out"' )
  _l=$(_launchline)
  [ "$(cat "$FK/rc")" = 0 ] && printf '%s' "$_l" | grep -q -- 'io.nexus.whoosh --fixture-core .* --layout-space 466x678$' && [ "$(cat "$FK/cmd.out")" = "RIG_SPACE=466x678" ] && ! printf '%s' "$_l" | grep -q -- '--vertical-bar-edge'
  ok "RIG_SPACE-passes---layout-space-466x678-keeps---fixture-core-and-the-command-sees-RIG_SPACE (the crop reads it)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_SPACE=466x678 RIG_APP_ARGS=""; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && _launchline | grep -q -- 'io.nexus.whoosh  *--layout-space 466x678$'
  ok "RIG_SPACE-is-passed-even-when-RIG_APP_ARGS-is-emptied" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_BAR_EDGE=trailing; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && _launchline | grep -q -- '--vertical-bar-edge trailing$' && ! _launchline | grep -q -- '--layout-space'
  ok "RIG_BAR_EDGE=trailing-passes---vertical-bar-edge-trailing-and-nothing-else-of-the-space" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_BAR_EDGE=trailing RIG_SYSTEM_COLUMN=84; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && _launchline | grep -q -- '--vertical-bar-edge trailing --system-column 84$'
  ok "RIG_SYSTEM_COLUMN=84-passes---system-column-84-after-the-bar-edge" $([ $? = 0 ] && echo 1 || echo 0)

  _badok=1
  for _kv in RIG_SYSTEM_COLUMN=0 RIG_SYSTEM_COLUMN=201 RIG_SYSTEM_COLUMN=8x4 RIG_SYSTEM_COLUMN=-3 RIG_SYSTEM_COLUMN=84.5 RIG_SYSTEM_COLUMN=084; do
    reset; ( export RIG_BAR_EDGE=trailing; export "$_kv"; run 1 "$APP" -- true )
    { [ "$(cat "$FK/rc")" = 2 ] && grep -q "REFUSED: ${_kv%%=*}=" "$FK/out" && ! grep -q 'xcrun' "$FK/log"; } || { _badok=0; say "  not refused: $_kv"; }
  done
  ok "a-system-column-that-is-not-a-whole-number-from-1-to-200-is-exit-2-naming-it-before-any-simctl-call (6 values)" $_badok

  reset; ( export RIG_SYSTEM_COLUMN=84; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 2 ] && grep -q 'REFUSED: RIG_SYSTEM_COLUMN=84 needs RIG_BAR_EDGE' "$FK/out" && ! grep -q 'xcrun' "$FK/log"
  ok "a-system-column-without-RIG_BAR_EDGE-is-exit-2-naming-the-edge-before-any-simctl-call" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_SPACE=669x951 RIG_BAR_EDGE=leading RIG_FOLD_BAND=0,470,669x12 RIG_POSE=90 RIG_OUTER_EDGE=trailing; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && _launchline | grep -q -- '--layout-space 669x951 --vertical-bar-edge leading --fold-band 0,470,669x12 --pose 90 --outer-edge trailing$'
  ok "all-five-inputs-pass-their-arguments-in-one-order (space, bar edge, fold band, pose as a hinge angle, outer edge)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_POSE=half-open; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && _launchline | grep -q -- '--pose half-open$'
  ok "RIG_POSE-takes-a-pose-word" $([ $? = 0 ] && echo 1 || echo 0)

  _badok=1
  for _kv in RIG_SPACE=466 RIG_SPACE=466x RIG_SPACE=x678 RIG_SPACE=4a6x678 RIG_SPACE=0x678 RIG_SPACE=466x678x2 RIG_BAR_EDGE=top RIG_BAR_EDGE=sideways RIG_FOLD_BAND=1,2 RIG_FOLD_BAND=1,2,3 RIG_FOLD_BAND=1,2,3x4,5 RIG_POSE=0 RIG_POSE=180 RIG_POSE=-5 RIG_POSE=folded RIG_OUTER_EDGE=middle; do
    reset; ( export "$_kv"; run 1 "$APP" -- true )
    { [ "$(cat "$FK/rc")" = 2 ] && grep -q "REFUSED: ${_kv%%=*}=" "$FK/out" && ! grep -q 'xcrun' "$FK/log"; } || { _badok=0; say "  not refused: $_kv"; }
  done
  ok "a-malformed-space-input-is-exit-2-naming-it-before-any-simctl-call (16 values)" $_badok

  _badok=1
  for _kv in RIG_POSE=1 RIG_POSE=179 RIG_POSE=closed RIG_POSE=open RIG_BAR_EDGE=leading RIG_OUTER_EDGE=top RIG_OUTER_EDGE=bottom RIG_OUTER_EDGE=leading; do
    reset; ( export "$_kv"; run 1 "$APP" -- true )
    [ "$(cat "$FK/rc")" = 0 ] || { _badok=0; say "  refused: $_kv"; }
  done
  ok "the-limits-of-a-good-input-pass (pose 1 and 179, every edge word)" $_badok

  reset; echo "  501 /Applications/Xcode.app/Contents/Developer/Applications/Simulator.app/Contents/MacOS/Simulator" > "$FK/ps"
  ( export RIG_SPACE=466x678 RIG_BAR_EDGE=trailing; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 6 ] && grep -q 'REFUSED: Simulator.app is open' "$FK/out" && ! grep -q 'simctl boot' "$FK/log" && ! grep -q 'simctl launch' "$FK/log" && [ ! -e "$FK/open.calls" ]
  ok "a-run-with-RIG_SPACE-and-Simulator.app-open-is-still-exit-6-before-the-boot-and-no-open" $([ $? = 0 ] && echo 1 || echo 0)

  reset; echo "  501 /Applications/Xcode.app/Contents/Applications/DeviceHub.app/Contents/MacOS/DeviceHub" > "$FK/ps"
  ( export RIG_SPACE=466x678 RIG_BAR_EDGE=trailing; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 6 ] && grep -q 'REFUSED: DeviceHub is open' "$FK/out" && ! grep -q 'simctl boot' "$FK/log" && ! grep -q 'simctl launch' "$FK/log" && [ ! -e "$FK/open.calls" ]
  ok "a-run-with-RIG_SPACE-and-DeviceHub-open-is-still-exit-6-before-the-boot-and-no-open" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_SPACE=466x678; run 1 "$APP" -- sh -c 'echo "  501 /x/Simulator.app/Contents/MacOS/Simulator" > "$FAKE_DIR/ps"' )
  [ "$(cat "$FK/rc")" = 6 ] && [ "$(verbs)" = "boot install launch terminate shutdown " ]
  ok "a-Simulator-that-appears-during-a-RIG_SPACE-run-is-exit-6-after-cleanup" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_SPACE=466x678; run 1 "$APP" -- true; run 1 "$APP" -- true )
  [ "$(grep -c 'simctl create' "$FK/log")" = 1 ] && ! grep -E 'simctl (boot|shutdown|terminate|install|launch|uninstall) .*(3C0A0020|BBBBBBBB)' "$FK/log" > "$FK/touch.out" 2>&1 && grep -q 'BBBBBBBB-1111-2222-3333-444444444444) (Booted)' "$FK/devices"
  ok "a-RIG_SPACE-run-still-creates-and-touches-only-its-own-named-device" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_SPACE=466x678 RIG_POSE=open; run 1 --with-mac "$T_ROOT/mac/Whoosh.app" "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && _launchline | grep -q -- '--layout-space 466x678 --pose open$' && ! grep 'launch-one' "$FK/log" | grep -q -- '--layout-space'
  ok "with-mac-the-phone-gets-the-space-inputs-and-the-Mac-copy-does-not" $([ $? = 0 ] && echo 1 || echo 0)

  # ---- the link scheme approval (19 Nov: the phone's own "Open in <app>?" prompt hid every link from the app)
  _plist() {  # _plist <dir> <scheme...>: a fake .app whose Info.plist declares the schemes (none: no CFBundleURLTypes)
    mkdir -p "$1"; { printf '%s\n' '<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict><key>CFBundleIdentifier</key><string>io.nexus.whoosh</string>'
      if [ $# -gt 1 ]; then shift; printf '%s' '<key>CFBundleURLTypes</key><array><dict><key>CFBundleURLSchemes</key><array>'; for _s in "$@"; do printf '<string>%s</string>' "$_s"; done; printf '%s\n' '</array></dict></array>'; fi
      printf '%s\n' '</dict></plist>'; } > "$1/Info.plist"
  }
  _plist "$T_ROOT/app2/Whoosh.app" whoosh; _plist "$T_ROOT/app3/Whoosh.app" whoosh whoosh-share; _plist "$T_ROOT/app4/Whoosh.app"; _plist "$T_ROOT/app5/Other.app" other
  _spawnline() { grep '^spawn-args: ' "$FK/log"; }

  reset; run 1 "$T_ROOT/app2/Whoosh.app" -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^link scheme approved: whoosh -> io.nexus.whoosh (exit 0)$' "$FK/out" && [ "$(_spawnline | wc -l | tr -d ' ')" = 1 ] \
    && _spawnline | grep -q -- "spawn-args: [0-9A-F-]* defaults write com.apple.launchservices.schemeapproval com.apple.CoreSimulator.CoreSimulatorBridge-->whoosh -string io.nexus.whoosh\$" \
    && grep -n '' "$FK/log" | awk -F: '/xcrun simctl install/{i=$1} /^[0-9]+:spawn-args/{s=$1} /xcrun simctl launch/{l=$1} /^[0-9]+:COMMAND/{c=$1} END{exit !(i<s && s<l && s<c)}'
  ok "link-scheme-is-approved-once-after-the-install-and-before-the-launch-and-the-command (the scheme and the bundle id read from the Info.plist, the exit code in the line)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$T_ROOT/app3/Whoosh.app" -- true
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^link scheme approved: whoosh -> io.nexus.whoosh (exit 0)$' "$FK/out" && grep -q '^link scheme approved: whoosh-share -> io.nexus.whoosh (exit 0)$' "$FK/out" && [ "$(_spawnline | wc -l | tr -d ' ')" = 2 ]
  ok "two-link-schemes-are-two-approvals-and-two-lines" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$T_ROOT/app5/Other.app" -- true
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^link scheme approved: other -> io.nexus.whoosh (exit 0)$' "$FK/out" && _spawnline | grep -q 'CoreSimulatorBridge-->other -string' && ! _spawnline | grep -q 'CoreSimulatorBridge-->whoosh'
  ok "a-bundle-with-another-scheme-is-approved-under-its-own-name (the scheme is read, not typed)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$T_ROOT/app4/Whoosh.app" -- true
  [ "$(cat "$FK/rc")" = 0 ] && [ -z "$(_spawnline)" ] && grep -q '^link scheme: none declared in .*Info.plist' "$FK/out" && ! grep -q 'link scheme approved' "$FK/out"
  ok "an-app-with-no-link-scheme-gets-no-approval-and-one-line-saying-so" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_FAIL=approve; run 1 "$T_ROOT/app2/Whoosh.app" -- sh -c 'echo COMMAND >> "$FAKE_LOG"' )
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^link scheme NOT approved: whoosh -> io.nexus.whoosh (exit 1;' "$FK/out" && ! grep -q 'link scheme approved' "$FK/out" && grep -q '^COMMAND' "$FK/log"
  ok "a-failing-approval-is-a-stated-line-with-its-exit-code-and-the-run-goes-on" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- true
  [ "$(cat "$FK/rc")" = 0 ] && [ -z "$(_spawnline)" ] && grep -q '^link scheme: none declared' "$FK/out"
  ok "the-plain-bundle-without-a-URL-type-gets-no-approval" $([ $? = 0 ] && echo 1 || echo 0)

  reset; echo "  501 /x/Simulator.app/Contents/MacOS/Simulator" > "$FK/ps"; run 1 "$T_ROOT/app2/Whoosh.app" -- true
  [ "$(cat "$FK/rc")" = 6 ] && [ -z "$(_spawnline)" ]
  ok "no-approval-is-sent-when-Simulator.app-is-open-exit-6" $([ $? = 0 ] && echo 1 || echo 0)


  # ---- a test iPhone whose own services crash at start is never used (19 Nov: PosterBoard crashed 2 to 3 times at every start, a macOS dialog each time)
  _ln() { grep -n "$1" "$FK/log" | head -1 | cut -d: -f1; }          # line number of the first log line matching $1
  _lnl() { grep -n "$1" "$FK/log" | tail -1 | cut -d: -f1; }         # ... of the last one

  reset; : > "$MK"; run 1 "$T_ROOT/app2/Whoosh.app" -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  [ "$(cat "$FK/rc")" = 0 ] && [ "$(grep -c 'simctl erase' "$FK/log")" = 1 ] && [ "$(_ln 'simctl erase')" -lt "$(_ln 'simctl boot ')" ] && grep -q '^erasing .*the last run did not end cleanly' "$FK/out" \
    && [ "$(_ln 'simctl boot ')" -lt "$(_ln 'simctl install')" ] && [ "$(_ln 'simctl install')" -lt "$(_ln '^spawn-args')" ] && [ "$(_ln '^spawn-args')" -lt "$(_ln '^COMMAND')" ] && [ ! -e "$MK" ]
  ok "a-marker-left-by-an-unclean-end-erases-the-device-before-the-boot (one line says so; the install and the link approval still follow; the marker is gone after a clean end)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"; [ -e "$RIG_STATE_DIR/wrig.dirty-$RIG_UDID" ] && echo MARKER-DURING-RUN >> "$FAKE_LOG"'
  [ "$(cat "$FK/rc")" = 0 ] && ! grep -q 'simctl erase' "$FK/log" && ! grep -q 'erasing\|reset was needed' "$FK/out" && [ "$(grep -c 'simctl boot ' "$FK/log")" = 1 ] && grep -q '^COMMAND' "$FK/log"
  ok "no-marker-and-no-record-means-no-erase (one boot, the command runs)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_CRASH=first; run 1 "$T_ROOT/app2/Whoosh.app" -- sh -c 'echo COMMAND >> "$FAKE_LOG"' )
  _b1=$(_ln 'simctl boot '); _b2=$(_lnl 'simctl boot ')
  [ "$(cat "$FK/rc")" = 0 ] && [ "$(grep -c 'simctl boot ' "$FK/log")" = 2 ] && [ "$(grep -c 'simctl erase' "$FK/log")" = 1 ] && grep -q '^COMMAND' "$FK/log" && [ "$(grep -c '^COMMAND' "$FK/log")" = 1 ] \
    && [ "$_b1" -lt "$(_ln 'simctl shutdown')" ] && [ "$(_ln 'simctl shutdown')" -lt "$(_ln 'simctl erase')" ] && [ "$(_ln 'simctl erase')" -lt "$_b2" ] \
    && [ "$_b2" -lt "$(_ln 'simctl install')" ] && [ "$(grep -c 'simctl install' "$FK/log")" = 1 ] && [ "$(_ln 'simctl install')" -lt "$(_ln '^spawn-args')" ] && [ "$(_ln '^spawn-args')" -lt "$(_ln 'simctl launch')" ] && [ "$(_ln 'simctl launch')" -lt "$(_ln '^COMMAND')" ] \
    && grep -q '^a reset was needed: .*PosterBoard x1' "$FK/out"
  ok "a-PosterBoard-record-after-the-start-is-shutdown-erase-a-second-start-then-the-install-the-approval-and-the-command (one reset line)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_CRASH=always; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"' )
  [ "$(cat "$FK/rc")" = 7 ] && grep -q "^REFUSED: the test iPhone's own services crash at start (PosterBoard x1)\$" "$FK/out" && ! grep -q '^COMMAND' "$FK/log" && [ "$(grep -c 'simctl boot ' "$FK/log")" = 2 ] && [ "$(grep -c 'simctl erase' "$FK/log")" = 1 ] \
    && ! grep -q 'simctl install' "$FK/log" && grep -q '(AAAAAAAA-1111-2222-3333-444444444444) (Shutdown)' "$FK/devices" && [ ! -e "$T_ROOT/root/wrig.lock" ] && [ ! -e "$MK" ]
  ok "records-after-both-starts-are-REFUSED-exit-7-the-command-never-runs-and-the-device-is-shut-down" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_CRASH=always FAKE_CRASH_NAME=SpringBoard; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"' )
  [ "$(cat "$FK/rc")" = 7 ] && grep -q '^REFUSED: .*(SpringBoard x1)$' "$FK/out" && ! grep -q '^COMMAND' "$FK/log"
  ok "a-SpringBoard-record-counts-like-a-PosterBoard-one" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_CRASH=always FAKE_CRASH_NAME=Safari; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"' )
  [ "$(cat "$FK/rc")" = 0 ] && ! grep -q 'simctl erase' "$FK/log" && grep -q '^COMMAND' "$FK/log"
  ok "a-record-of-another-service-is-not-counted" $([ $? = 0 ] && echo 1 || echo 0)

  reset; : > "$T_ROOT/crash/PosterBoard-2026-11-18-1.ips"; touch -t 200001010000 "$T_ROOT/crash/PosterBoard-2026-11-18-1.ips"
  : > "$T_ROOT/crash/SpringBoard-2026-11-18-1.ips"; touch -t 200001010000 "$T_ROOT/crash/SpringBoard-2026-11-18-1.ips"
  run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  [ "$(cat "$FK/rc")" = 0 ] && ! grep -q 'simctl erase' "$FK/log" && [ "$(grep -c 'simctl boot ' "$FK/log")" = 1 ] && grep -q '^COMMAND' "$FK/log"
  ok "a-record-older-than-the-start-is-not-counted" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"; [ -e "$RIG_STATE_DIR/wrig.dirty-$RIG_UDID" ] && echo MARKER-DURING-RUN >> "$FAKE_LOG"'
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^MARKER-DURING-RUN' "$FK/log" && [ ! -e "$MK" ]
  ok "the-marker-exists-while-the-device-runs-and-is-removed-after-a-completed-shutdown" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_SHUTDOWN_STUCK=1; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && [ -e "$MK" ] && grep -q 'did not read Shutdown' "$FK/out"
  ok "the-marker-stays-when-the-shutdown-did-not-complete (the device still reads Booted)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_RESET=1; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && [ "$(grep -c 'simctl erase' "$FK/log")" = 1 ] && [ "$(_ln 'simctl erase')" -lt "$(_ln 'simctl boot ')" ] && grep -q '^erasing .*RIG_RESET=1' "$FK/out"
  ok "RIG_RESET-1-erases-the-device-before-the-boot-whatever-its-state" $([ $? = 0 ] && echo 1 || echo 0)


  reset; ( export FAKE_SHUTDOWN_STUCK=1; run 1 "$APP" -- true ); rm -rf "$T_ROOT/root"; mkdir -p "$T_ROOT/root"; : > "$FK/log"
  run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  [ "$(cat "$FK/rc")" = 0 ] && [ "$(grep -c 'simctl erase' "$FK/log")" = 1 ] && grep -q '^erasing .*the last run did not end cleanly' "$FK/out" && grep -q '^COMMAND' "$FK/log" && [ "$(find "$T_ROOT/state" -name 'wrig.dirty-*' | wc -l | tr -d ' ')" = 0 ]
  ok "the-marker-survives-a-wiped-RIG_ROOT-(a-restart-empties-/tmp)-and-the-next-start-erases-the-device" $([ $? = 0 ] && echo 1 || echo 0)

  reset; : > "$T_ROOT/state/wrig.dirty-BBBBBBBB-1111-2222-3333-444444444444"; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"'
  [ "$(cat "$FK/rc")" = 0 ] && ! grep -q 'simctl erase' "$FK/log" && grep -q '^COMMAND' "$FK/log" && [ -e "$T_ROOT/state/wrig.dirty-BBBBBBBB-1111-2222-3333-444444444444" ]
  ok "a-marker-of-another-device-does-not-reset-this-one-and-is-left-alone" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"; : > "$FAKE_CRASH_DIR/PosterBoard-2026-11-19-late.ips"; chmod 000 "$FAKE_CRASH_DIR/PosterBoard-2026-11-19-late.ips"; exit 5'
  [ "$(cat "$FK/rc")" = 5 ] && [ -e "$MK" ] && grep -q '^the test iPhone.s own services crashed during the run (PosterBoard x1)' "$FK/out" && grep -q '(AAAAAAAA-1111-2222-3333-444444444444) (Shutdown)' "$FK/devices"
  ok "a-record-that-appears-during-the-command-leaves-the-marker-shuts-the-device-down-and-keeps-the-command-exit-code" $([ $? = 0 ] && echo 1 || echo 0)


  # ---- the loopback model server: the hidden phone copy downloads the search model from it (IP-settingsai-2 read NOT JUDGED without it)
  _embed_probe='import sys, os, re, json, hashlib, urllib.request, urllib.error
log = open(os.environ["FAKE_LOG"]).read()
base = re.findall(r"^env-embed: (\S*)$", log, re.M)[-1]
assert base.startswith("http://127.0.0.1:") and base.endswith("/"), "base %r" % base
body = urllib.request.urlopen(base + "typed-decisions/model.safetensors", timeout=5).read()
assert body == b"A" * 150000, "body %d" % len(body)
assert urllib.request.urlopen(urllib.request.Request(base + "typed-decisions/encoder/config.json", method="HEAD"), timeout=5).headers["Content-Length"] == "150000"
try:
    urllib.request.urlopen(base + "elsewhere.bin", timeout=5); raise SystemExit("served a file outside the five")
except urllib.error.HTTPError as e:
    assert e.code == 404
fx = json.load(open(os.environ["D"] + "/embed-fixture.json"))["files"]
assert len(fx) == 5 and all(f["bytes"] == 150000 and f["sha256"] == hashlib.sha256(b"A" * 150000).hexdigest() for f in fx), fx
open(os.environ["FAKE_DIR"] + "/embed.base", "w").write(base)'
  _gone() { python3 -I -c 'import socket, sys, re
h, p = re.match(r"http://([^:]+):(\d+)/", open(sys.argv[1]).read()).groups()
s = socket.socket(); s.settimeout(2)
try:
    s.connect((h, int(p))); sys.exit(1)
except OSError:
    sys.exit(0)' "$FK/embed.base"; }

  reset; rm -f "$FK/embed.base"; run 1 "$APP" -- python3 -I -c "$_embed_probe"
  [ "$(cat "$FK/rc")" = 0 ] && [ -s "$FK/embed.base" ] && grep -q '^model stub: five small files on 127.0.0.1:' "$FK/out" && grep -q '^env-embed: http://127.0.0.1:[0-9]*/$' "$FK/log"
  ok "the-model-stub-serves-the-five-files-on-127.0.0.1-and-the-app-is-launched-with-WHOOSH_RIG_EMBED_BASE-and-the-list-is-written-before-the-launch (150000 bytes of A, 404 elsewhere, the list read by the command)" $([ $? = 0 ] && echo 1 || echo 0)
  _gone
  ok "the-model-stub-is-stopped-with-the-run (the port refuses a connection after the tool ends)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; rm -f "$FK/embed.base"; ( export WHOOSH_RIG_EMBED_PORT=18793; run 1 "$APP" -- sh -c 'echo "have-fixture: $([ -e "$D/embed-fixture.json" ] && echo yes || echo no)" >> "$FAKE_LOG"' )
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^env-embed: http://127.0.0.1:18793/$' "$FK/log" && grep -q '^have-fixture: no$' "$FK/log" && grep -q "none started here" "$FK/out" && ! grep -q '^model stub: five' "$FK/out"
  ok "a-check-s-own-stub-port-(WHOOSH_RIG_EMBED_PORT)-is-passed-as-the-base-and-the-rig-starts-no-stub" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_EMBED_STUB=0; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^env-embed: $' "$FK/log" && ! grep -q 'model stub' "$FK/out"
  ok "RIG_EMBED_STUB-0-starts-no-stub-and-passes-no-base" $([ $? = 0 ] && echo 1 || echo 0)


  # ---- --relaunch: a check ends the test copy and starts it again, same container, same environment
  reset; rm -f "$FK/nosock"; ( export WHOOSH_CORE_DEVICE_KEYCHAIN=1; run 1 "$APP" -- sh -c 'sh "$0" --relaunch > "$FAKE_DIR/rl.out" 2>&1; echo "RELAUNCH-RC $?" >> "$FAKE_LOG"; test -S "$D/whoosh.sock" && echo SOCK-UP >> "$FAKE_LOG"' "$SELF" )
  _e1=$(grep '^env-' "$FK/log" | sed -n '1,5p' | sort | tr '\n' '|'); _e2=$(grep '^env-' "$FK/log" | sed -n '6,10p' | sort | tr '\n' '|')
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^RELAUNCH-RC 0$' "$FK/log" && grep -q '^SOCK-UP$' "$FK/log" && [ "$(grep -c 'simctl launch' "$FK/log")" = 2 ] && [ "$(grep -c 'simctl install' "$FK/log")" = 1 ] && [ "$(grep -c 'simctl uninstall' "$FK/log")" = 1 ] \
    && [ "$(grep -c 'simctl terminate' "$FK/log")" = 2 ] && [ -n "$_e1" ] && [ "$_e1" = "$_e2" ] && grep -q '^env-keychain: 1$' "$FK/log" && [ "$(grep -c '^env-keychain: 1$' "$FK/log")" = 2 ] && [ "$(grep -c '^env-hidden: 1$' "$FK/log")" = 2 ] && ! grep -q 'DIED' "$FK/out"
  ok "a-relaunch-keeps-the-container-and-the-whole-launch-environment (one install, two launches, the same WHOOSH_* values incl. WHOOSH_CORE_DEVICE_KEYCHAIN, the socket answers, the run is not DIED)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( WHOOSH_RIG_HIDDEN= PATH="$FK/bin:$PATH" FAKE_LOG="$FK/log" FAKE_DIR="$FK" D="$T_ROOT/nod" RIG_ROOT="$T_ROOT/root" sh "$SELF" --relaunch > "$FK/out" 2>&1; echo $? > "$FK/rc" )
  [ "$(cat "$FK/rc")" = 6 ] && grep -q 'WHOOSH_RIG_HIDDEN=1 is required' "$FK/out" && ! grep -q 'xcrun' "$FK/log"
  ok "a-relaunch-outside-the-hidden-mode-is-refused-exit-6-and-no-simctl-call" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( run 1 --relaunch ); ok_rc=$(cat "$FK/rc")
  [ "$ok_rc" = 2 ] && grep -q 'runs only inside a command of the phone rig' "$FK/out" && ! grep -q 'xcrun' "$FK/log"
  ok "a-relaunch-outside-a-rig-run-is-refused-exit-2-and-no-simctl-call" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( run 1 "$APP" -- sh -c ': > "$FAKE_DIR/nosock"; sh "$0" --relaunch > "$FAKE_DIR/rl.out" 2>&1; echo "RELAUNCH-RC $?" >> "$FAKE_LOG"; cp "$FAKE_DIR/rl.out" "$FAKE_DIR/rl.keep"' "$SELF" ); rm -f "$FK/nosock"
  _lastl=$(tail -1 "$FK/rl.keep")
  grep -q '^RELAUNCH-RC 3$' "$FK/log" && printf '%s' "$_lastl" | grep -q '^RELAUNCH FAILED: the app (pid [0-9]*) published no whoosh.sock'
  ok "a-relaunch-that-never-answers-ends-non-zero-with-one-line-of-cause" $([ $? = 0 ] && echo 1 || echo 0)


  # ---- shared-server defaults: the device Keychain flag, the relaunch line, several mail accounts
  _SH='env | grep -E "^(RIG_IPHONE_RELAUNCH|RIG_MAIL_ADDRESSES)=" | sort > "$FAKE_DIR/cmd.out"'
  reset; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- sh -c "$_SH"
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^env-keychain: $' "$FK/log" && ! grep -q 'device Keychain asked' "$FK/out" && grep -q "^RIG_IPHONE_RELAUNCH=sh \"$SELF\" --relaunch\$" "$FK/cmd.out"
  ok "the-device-keychain-flag-is-off-by-default-also-on-shared-server-runs-and-the-command-gets-RIG_IPHONE_RELAUNCH" $([ $? = 0 ] && echo 1 || echo 0)

  reset; run 1 "$APP" -- sh -c "$_SH"
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^env-keychain: $' "$FK/log" && grep -q '^RIG_IPHONE_RELAUNCH=' "$FK/cmd.out"
  ok "the-device-keychain-flag-is-off-for-test-engine-runs" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export WHOOSH_CORE_DEVICE_KEYCHAIN=0; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^env-keychain: 0$' "$FK/log"
  ok "a-caller-s-0-for-the-keychain-flag-wins" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export WHOOSH_CORE_DEVICE_KEYCHAIN=1; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^env-keychain: 1$' "$FK/log"
  ok "the-device-keychain-flag-asked-by-the-caller-reaches-the-app" $([ $? = 0 ] && echo 1 || echo 0)

  _KL='^device Keychain asked on a build without the Keychain entitlement: the Keychain will refuse, status -34018$'
  reset; ( export WHOOSH_CORE_DEVICE_KEYCHAIN=1 FAKE_SIGNED=plain; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && [ "$(grep -c "$_KL" "$FK/out")" = 1 ] && grep -q '^otool -s __TEXT __entitlements ' "$FK/log" && grep -q '^codesign -d --entitlements - ' "$FK/log"
  ok "an-asked-keychain-on-a-linker-signed-app-without-the-section-prints-the-line (once; the section and the signature both read)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export WHOOSH_CORE_DEVICE_KEYCHAIN=1; run 1 "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && [ "$(grep -c "$_KL" "$FK/out")" = 1 ]
  ok "an-asked-keychain-when-both-reads-fail-prints-the-line" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export WHOOSH_CORE_DEVICE_KEYCHAIN=1 FAKE_SIGNED=entitled; run 1 "$APP" -- true ); _w1=$(grep -c "$_KL" "$FK/out"); _w1b=$(grep -c '^codesign ' "$FK/log")
  reset; ( export WHOOSH_CORE_DEVICE_KEYCHAIN=1 FAKE_SIGNED=device; run 1 "$APP" -- true ); _w1c=$(grep -c "$_KL" "$FK/out")
  reset; ( export FAKE_SIGNED=plain; run 1 "$APP" -- true ); _w2=$(grep -c "$_KL" "$FK/out"); _w2b=$(grep -c '^otool ' "$FK/log")
  reset; ( export WHOOSH_CORE_DEVICE_KEYCHAIN=0 FAKE_SIGNED=plain; run 1 "$APP" -- true ); _w3=$(grep -c "$_KL" "$FK/out")
  [ "$_w1" = 0 ] && [ "$_w1b" = 0 ] && [ "$_w1c" = 0 ] && [ "$_w2" = 0 ] && [ "$_w2b" = 0 ] && [ "$_w3" = 0 ]
  ok "an-ad-hoc-simulator-app-with-the-entitlement-in-its-section-prints-no-line (an empty signature dict is not the test; a device app with it in the signature prints none; none when the flag is unset or 0, and nothing is read then)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_MAIL_ACCOUNTS=4; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- sh -c "$_SH" )
  [ "$(cat "$FK/rc")" = 0 ] && grep -q -- '--serve --act .*--accounts 4 --accounts-file ' "$FK/srv.args" && [ "$(sed -n 's/^RIG_MAIL_ADDRESSES=//p' "$FK/cmd.out")" = "account1@whoosh-check.invalid,account2@whoosh-check.invalid,account3@whoosh-check.invalid,account4@whoosh-check.invalid" ]
  ok "RIG_MAIL_ACCOUNTS-4-starts-the-server-with---accounts-4-and-the-command-gets-the-four-addresses" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_MAIL_ACCOUNTS=4 FAKE_NO_ACCOUNTS=1; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- sh -c 'echo COMMAND >> "$FAKE_LOG"' )
  [ "$(cat "$FK/rc")" = 3 ] && grep -q '^NO ACCOUNTS: ' "$FK/out" && ! grep -q '^COMMAND' "$FK/log"
  ok "a-server-that-does-not-serve-the-asked-accounts-is-exit-3-and-the-command-never-runs" $([ $? = 0 ] && echo 1 || echo 0)

  _badok=1
  for _a in 0 10 x 4a; do reset; ( export RIG_MAIL_ACCOUNTS=$_a; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- true ); { [ "$(cat "$FK/rc")" = 2 ] && grep -q 'REFUSED: RIG_MAIL_ACCOUNTS=' "$FK/out" && ! grep -q 'xcrun\|launch-one' "$FK/log"; } || { _badok=0; say "  not refused: $_a"; }; done
  reset; ( export RIG_MAIL_ACCOUNTS=4; run 1 --with-mac "$T_ROOT/mac/Whoosh.app" "$APP" -- true ); { [ "$(cat "$FK/rc")" = 2 ] && grep -q 'goes only with --shared-server' "$FK/out"; } || { _badok=0; say "  not refused without --shared-server"; }
  ok "a-bad-RIG_MAIL_ACCOUNTS-or-one-without---shared-server-is-exit-2-before-anything-starts" $_badok


  reset; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- sh -c "$_SH"
  [ "$(cat "$FK/rc")" = 0 ] && grep -q -- '--accounts 5 --accounts-file ' "$FK/srv.args" && [ "$(sed -n 's/^RIG_MAIL_ADDRESSES=//p' "$FK/cmd.out" | tr ',' '\n' | grep -c '@')" = 5 ]
  ok "RIG_MAIL_ACCOUNTS-unset-on-a-shared-server-run-serves-five-accounts (the default count, the five addresses reach the command)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export RIG_MAIL_ACCOUNTS=1; run 1 --with-mac --shared-server "$T_ROOT/mac/Whoosh.app" "$APP" -- sh -c "$_SH" )
  [ "$(cat "$FK/rc")" = 0 ] && ! grep -q -- '--accounts' "$FK/srv.args" && ! grep -q '^RIG_MAIL_ADDRESSES=' "$FK/cmd.out"
  ok "a-caller-s-RIG_MAIL_ACCOUNTS-1-is-the-one-account (no --accounts, no RIG_MAIL_ADDRESSES)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; rm -f "$FK/srv.args"; run 1 --with-mac "$T_ROOT/mac/Whoosh.app" "$APP" -- sh -c "$_SH"; _x1=$(cat "$FK/rc"); _x2=$(grep -c . "$FK/cmd.out"); _x3=$(grep -c 'RIG_MAIL' "$FK/cmd.out"); run 1 "$APP" -- sh -c "$_SH"
  [ "$_x1" = 0 ] && [ "$_x3" = 0 ] && [ "$(cat "$FK/rc")" = 0 ] && ! grep -q '^RIG_MAIL_ADDRESSES=' "$FK/cmd.out" && [ ! -e "$FK/srv.args" ]
  ok "a-test-engine-run-starts-no-extra-account (no server, no --accounts, no RIG_MAIL_ADDRESSES)" $([ $? = 0 ] && echo 1 || echo 0)

  # ---- the device Keychain default follows the app (shared-server runs): the four combinations
  _KC="$T_ROOT/mac/Whoosh.app"
  reset; ( export FAKE_SIGNED=entitled; run 1 --with-mac --shared-server "$_KC" "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^env-keychain: 1$' "$FK/log" && grep -q '^device Keychain on: the app holds keychain-access-groups$' "$FK/out" && ! grep -q 'Keychain asked\|Keychain off' "$FK/out"
  ok "keychain-default-is-ON-for-an-app-with-the-group-and-no-caller-value (shared-server run)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_SIGNED=plain; run 1 --with-mac --shared-server "$_KC" "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^env-keychain: $' "$FK/log" && grep -q '^device Keychain off: the app holds no keychain-access-groups' "$FK/out"
  ok "keychain-default-is-OFF-with-its-line-for-an-app-without-the-group-and-no-caller-value (shared-server run)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_SIGNED=entitled WHOOSH_CORE_DEVICE_KEYCHAIN=0; run 1 --with-mac --shared-server "$_KC" "$APP" -- true ); _k1=$(grep -c '^env-keychain: 0$' "$FK/log"); _k1b=$(grep -c 'Keychain on\|Keychain off\|Keychain asked' "$FK/out")
  reset; ( export FAKE_SIGNED=entitled WHOOSH_CORE_DEVICE_KEYCHAIN=; run 1 --with-mac --shared-server "$_KC" "$APP" -- true ); _k2=$(grep -c '^env-keychain: $' "$FK/log"); _k2b=$(grep -c 'Keychain on\|Keychain off\|Keychain asked' "$FK/out")
  [ "$_k1" = 1 ] && [ "$_k1b" = 0 ] && [ "$_k2" = 1 ] && [ "$_k2b" = 0 ]
  ok "a-caller-s-0-or-empty-wins-over-an-app-with-the-group (0 is passed as 0, empty passes nothing, no Keychain line)" $([ $? = 0 ] && echo 1 || echo 0)

  reset; ( export FAKE_SIGNED=plain WHOOSH_CORE_DEVICE_KEYCHAIN=1; run 1 --with-mac --shared-server "$_KC" "$APP" -- true )
  [ "$(cat "$FK/rc")" = 0 ] && grep -q '^env-keychain: 1$' "$FK/log" && [ "$(grep -c "$_KL" "$FK/out")" = 1 ] && ! grep -q 'Keychain off' "$FK/out"
  ok "a-caller-s-1-on-an-app-without-the-group-is-passed-and-keeps-the-asked-line" $([ $? = 0 ] && echo 1 || echo 0)

  [ -n "${RIG_SELFTEST_KEEP:-}" ] && say "selftest folder kept: $T_ROOT" || rm -rf "$T_ROOT"
  say "selftest: $n cases, $bad failed"
  say "$n checks, $bad failed, 0 not judged"
  [ $bad -eq 0 ]
}

if [ "${1:-}" = "--selftest" ]; then selftest; exit $?; fi

# ---------------------------------------------------------------------------------------------- the run
if [ "${WHOOSH_RIG_HIDDEN:-}" != "1" ]; then
  say "iphone-rig: REFUSED: WHOOSH_RIG_HIDDEN=1 is required; no test window may open on the owner's screen (owner rule 2026-11-08 16:30)"
  exit 6
fi

MODE=plain; MAC=""; SHARED=0
case "${1:-}" in
  --relaunch) MODE=relaunch; PHONE=x; set -- -- relaunch ;;
  --with-mac)
    MODE=outer; shift
    if [ "${1:-}" = --shared-server ]; then SHARED=1; shift; fi
    MAC="${1:-}"; PHONE="${2:-}"; [ $# -ge 2 ] && shift 2 || shift $# ;;
  --shared-server) say "REFUSED: --shared-server goes after --with-mac (both copies share the server)"; exit 2 ;;
  --inner-mac) MODE=inner; PHONE="${2:-}"; [ $# -ge 2 ] && shift 2 || shift $# ;;
  *) PHONE="${1:-}"; [ $# -ge 1 ] && shift ;;
esac
if [ "${1:-}" != "--" ] || [ $# -lt 2 ] || [ -z "$PHONE" ]; then
  say "usage: iphone-rig.sh <iPhone .app> -- <command> [args...] | --with-mac [--shared-server] <Mac .app> <iPhone .app> -- <command> [args...] | --selftest"; exit 2
fi
shift

: "${RIG_ROOT:=/tmp}"; RIG_ROOT=${RIG_ROOT%/}
: "${RIG_DEVICE_NAME:=Whoosh rig iPhone 17 Pro}"
: "${RIG_DEVICE_TYPE:=com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro}"
: "${RIG_RUNTIME_ID:=com.apple.CoreSimulator.SimRuntime.iOS-27-2}"
: "${RIG_WAIT:=60}"; : "${RIG_BUSY_WAIT:=120}"
# The checks expect English (as the Mac hidden copies, which run with AppleLanguages en): the simulator follows the Mac's own language otherwise
# (first run on this Mac: "Copier" where the check expects "Copy").
if [ "$MODE" = inner ] && [ -n "${RIG_SHARED_PORTS:-}" ]; then
  APP_ARGS=${RIG_APP_ARGS--AppleLanguages (en) -AppleLocale en_US}     # the real engine: no --fixture-core
else
  APP_ARGS=${RIG_APP_ARGS---fixture-core -AppleLanguages (en) -AppleLocale en_US}
fi
# the rig-only space inputs (header): checked first, so a typo is exit 2 with nothing started; added after APP_ARGS
bad_input() { say "REFUSED: $1"; exit 2; }
if [ -n "${RIG_SPACE:-}" ]; then
  case "$RIG_SPACE" in [1-9]*x[1-9]*) ;; *) bad_input "RIG_SPACE=$RIG_SPACE is not <width>x<height> in points" ;; esac
  case "${RIG_SPACE%x*}${RIG_SPACE#*x}" in *[!0-9]*) bad_input "RIG_SPACE=$RIG_SPACE is not <width>x<height> in points" ;; esac
  APP_ARGS="$APP_ARGS --layout-space $RIG_SPACE"
fi
if [ -n "${RIG_BAR_EDGE:-}" ]; then
  case "$RIG_BAR_EDGE" in leading|trailing) APP_ARGS="$APP_ARGS --vertical-bar-edge $RIG_BAR_EDGE" ;; *) bad_input "RIG_BAR_EDGE=$RIG_BAR_EDGE is not leading or trailing" ;; esac
fi
if [ -n "${RIG_SYSTEM_COLUMN:-}" ]; then
  [ -n "${RIG_BAR_EDGE:-}" ] || bad_input "RIG_SYSTEM_COLUMN=$RIG_SYSTEM_COLUMN needs RIG_BAR_EDGE (the column stands at that edge)"
  case "$RIG_SYSTEM_COLUMN" in ''|0*|*[!0-9]*) bad_input "RIG_SYSTEM_COLUMN=$RIG_SYSTEM_COLUMN is not a whole number of points from 1 to 200" ;; esac
  [ "$RIG_SYSTEM_COLUMN" -le 200 ] || bad_input "RIG_SYSTEM_COLUMN=$RIG_SYSTEM_COLUMN is not a whole number of points from 1 to 200"
  APP_ARGS="$APP_ARGS --system-column $RIG_SYSTEM_COLUMN"
fi
if [ -n "${RIG_FOLD_BAND:-}" ]; then
  case "$RIG_FOLD_BAND" in *[!0-9,x]*|*,*,*,*|*x*x*|[,x]*|*[,x]|"") bad_input "RIG_FOLD_BAND=$RIG_FOLD_BAND is not X,Y,WxH in points" ;; esac
  case "$RIG_FOLD_BAND" in [0-9]*,[0-9]*,[0-9]*x[0-9]*) APP_ARGS="$APP_ARGS --fold-band $RIG_FOLD_BAND" ;; *) bad_input "RIG_FOLD_BAND=$RIG_FOLD_BAND is not X,Y,WxH in points" ;; esac
fi
if [ -n "${RIG_POSE:-}" ]; then
  case "$RIG_POSE" in
    closed|half-open|open) APP_ARGS="$APP_ARGS --pose $RIG_POSE" ;;
    ''|*[!0-9]*) bad_input "RIG_POSE=$RIG_POSE is not closed, half-open, open or a hinge angle from 1 to 179" ;;
    *) if [ "$RIG_POSE" -ge 1 ] && [ "$RIG_POSE" -le 179 ]; then APP_ARGS="$APP_ARGS --pose $RIG_POSE"; else bad_input "RIG_POSE=$RIG_POSE is not closed, half-open, open or a hinge angle from 1 to 179"; fi ;;
  esac
fi
if [ -n "${RIG_OUTER_EDGE:-}" ]; then
  case "$RIG_OUTER_EDGE" in leading|trailing|top|bottom) APP_ARGS="$APP_ARGS --outer-edge $RIG_OUTER_EDGE" ;; *) bad_input "RIG_OUTER_EDGE=$RIG_OUTER_EDGE is not leading, trailing, top or bottom" ;; esac
fi
LAUNCH_ONE=${RIG_LAUNCH_ONE:-$REPO/scripts/launch-one.sh}

# a process named exactly Simulator (the Simulator.app executable); "pid" per line
sim_procs() { ps -axo pid=,comm= | awk '{ p = $2; for (i = 3; i <= NF; i++) p = p " " $i; n = split(p, a, "/"); if (a[n] == "Simulator") print $1, "Simulator.app"; else if (a[n] == "DeviceHub") print $1, "DeviceHub" }'; }
sim_count() { sim_procs | wc -l | tr -d ' '; }
refuse_sim() { _p=$(sim_procs | head -1); say "REFUSED: ${_p#* } is open (pid ${_p%% *}); a booted device would show in its window. Quit it, then run again."; }

if [ "$MODE" = outer ]; then
  [ -f "$MAC/Contents/Info.plist" ] || [ -n "${RIG_LAUNCH_ONE:-}" ] || { say "REFUSED: no Mac bundle at $MAC"; exit 2; }
  [ -x "$LAUNCH_ONE" ] || [ -f "$LAUNCH_ONE" ] || { say "REFUSED: no launcher at $LAUNCH_ONE"; exit 2; }
  if [ "$SHARED" != 1 ]; then
    [ -z "${RIG_MAIL_ACCOUNTS:-}" ] || { say "REFUSED: RIG_MAIL_ACCOUNTS goes only with --shared-server"; exit 2; }
    unset RIG_SHARED_PORTS RIG_MAIL_ADDRESSES
    cd "$REPO" && exec sh "$LAUNCH_ONE" "$MAC" -- --fixture-core sh "$SELF" --inner-mac "$PHONE" -- "$@"
  fi
  RIG_MAIL_ACCOUNTS_DEFAULT=5   # accounts a shared-server run serves when the caller names no count (the mailboxes part's + key case needs several)
  MAIL_N=${RIG_MAIL_ACCOUNTS:-$RIG_MAIL_ACCOUNTS_DEFAULT}
  case "$MAIL_N" in [1-9]) ;; *) say "REFUSED: RIG_MAIL_ACCOUNTS=$MAIL_N is not a number from 1 to 9"; exit 2 ;; esac
  MAILFAKE="${RIG_MAILFAKE:-$REPO/checks/realcore_mailfake.py}"
  [ -f "$MAILFAKE" ] || { say "REFUSED: no mail server script at $MAILFAKE"; exit 2; }
  mkdir -p "$RIG_ROOT" || exit 2
  SRVLOG="$RIG_ROOT/wrig-server.log"; SRVD="$RIG_ROOT/wrig-srv-$$"
  rm -rf "$SRVD"; mkdir "$SRVD" || exit 2
  ACC=""; [ "$MAIL_N" = 1 ] || ACC="--accounts $MAIL_N --accounts-file $SRVD/accounts"
  # shellcheck disable=SC2086
  python3 "$MAILFAKE" --serve --act --messages "${RIG_SHARED_MESSAGES:-6}" --ports-file "$SRVD/ports" $ACC > "$SRVLOG" 2>&1 &
  SRV=$!
  stop_srv() { kill "$SRV" >> "$SRVLOG" 2>&1; wait "$SRV" >> "$SRVLOG" 2>&1; rm -rf "$SRVD"; }
  trap 'stop_srv; exit 130' INT TERM
  i=0
  while [ ! -s "$SRVD/ports" ] && [ $i -lt 40 ]; do kill -0 "$SRV" >> "$SRVLOG" 2>&1 || break; sleep 0.5; i=$((i+1)); done
  RIG_SHARED_PORTS=$(tr -d '\n' < "$SRVD/ports" 2>&1)
  case "$RIG_SHARED_PORTS" in
    [0-9]*:[0-9]*) case "$RIG_SHARED_PORTS" in *[!0-9:]*) RIG_SHARED_PORTS="" ;; esac ;;
    *) RIG_SHARED_PORTS="" ;;
  esac
  if [ -z "$RIG_SHARED_PORTS" ]; then
    say "NO SHARED SERVER: the mail server did not publish its ports within 20s (see $SRVLOG)"; tail -5 "$SRVLOG"; stop_srv; exit 3
  fi
  export RIG_SHARED_PORTS
  unset RIG_MAIL_ADDRESSES
  if [ "$MAIL_N" != 1 ]; then
    RIG_MAIL_ADDRESSES=$(sed '/^$/d' "$SRVD/accounts" 2>&1 | tr '\n' ',' | sed 's/,$//')
    _na=$(printf '%s' "$RIG_MAIL_ADDRESSES" | tr ',' '\n' | grep -c '@')
    if [ "$_na" != "$MAIL_N" ]; then say "NO ACCOUNTS: the mail server serves $_na addresses, $MAIL_N were asked for (see $SRVLOG; checks/realcore_mailfake.py needs --accounts)"; stop_srv; exit 3; fi
    export RIG_MAIL_ADDRESSES; say "shared server accounts: $RIG_MAIL_ADDRESSES"
  fi
  say "shared server: IMAP and SMTP ports $RIG_SHARED_PORTS on 127.0.0.1 only (pid $SRV, log $SRVLOG)"
  LAUNCH_ENV="${LAUNCH_ENV:-} WHOOSH_CORE_PLAIN_LOOPBACK=1 WHOOSH_CORE_CHECK_SERVERS=$RIG_SHARED_PORTS"; export LAUNCH_ENV
  cd "$REPO" && sh "$LAUNCH_ONE" "$MAC" -- --rig-hidden sh "$SELF" --inner-mac "$PHONE" -- "$@"
  rc=$?
  stop_srv
  kill -0 "$SRV" >> "$SRVLOG" 2>&1 && alive=1 || alive=0
  say "instances: mail-server=$alive"
  exit $rc
fi

[ "$MODE" = relaunch ] || [ -f "$PHONE/Info.plist" ] || { say "REFUSED: no iPhone bundle at $PHONE (build it with scripts/build-ios.sh; the .app is under <out>/Build/Products/Debug-iphonesimulator/)"; exit 2; }
[ "$MODE" = relaunch ] || BUNDLE_ID=$(plutil -extract CFBundleIdentifier raw -o - "$PHONE/Info.plist" 2>&1) || { say "REFUSED: no CFBundleIdentifier in $PHONE/Info.plist: $BUNDLE_ID"; exit 2; }

if [ "$(sim_count)" != 0 ]; then refuse_sim; say "instances: phone-rig=0 simulator-app=$(sim_count)"; exit 6; fi

LOG="$RIG_ROOT/wrig-simctl.log"; APPLOG="$RIG_ROOT/wrig-app.log"
mkdir -p "$RIG_ROOT" || exit 2
if [ "$MODE" = relaunch ]; then LOG="${RIG_ROOT}/wrig-simctl.log"; else : > "$LOG"; : > "$APPLOG"; fi

# every simctl call: a time limit (seconds), its line and its answer in the log
# a busy Mac makes every simctl call slow, not wrong (phone9: boot, install and launch hit their limit at load 15 to 30, exit 142): the limit is multiplied by
# 1 + the one-minute load per core, rounded down, at most 4 (RIG_LOAD_SCALE=0 turns it off); the factor is printed in the log with each call
load_factor() {
  [ "${RIG_LOAD_SCALE:-1}" = 0 ] && { echo 1; return; }
  _l=$(sysctl -n vm.loadavg 2>&1 | tr -d '{}' | awk '{print $1}'); _c=$(sysctl -n hw.ncpu 2>&1)
  awk -v l="$_l" -v c="$_c" 'BEGIN { f = 1; if (l ~ /^[0-9.]+$/ && c ~ /^[0-9]+$/ && c > 0) f = 1 + int(l / c); if (f > 4) f = 4; print f }'
}
sim() {  # sim <seconds> <simctl args...>
  _t="$1"; shift
  _f=$(load_factor); _t=$((_t * _f))
  [ "$_f" -gt 1 ] && printf '== (time limit x%s for the machine load)\n' "$_f" >> "$LOG"
  printf '== xcrun simctl %s\n' "$*" >> "$LOG"
  perl -e 'alarm shift @ARGV; exec @ARGV' "$_t" xcrun simctl "$@" > "$LOG.out" 2>&1
  _r=$?
  cat "$LOG.out" >> "$LOG"; printf '== exit %s\n' "$_r" >> "$LOG"
  return $_r
}

# ---- --relaunch: from inside the driven command; the rig run's lock, device and folder belong to the outer process and stay as they are
if [ "$MODE" = relaunch ]; then
  [ -n "${D:-}" ] && [ -f "$D/relaunch.env" ] || { say "REFUSED: --relaunch runs only inside a command of the phone rig (no \$D with relaunch.env)"; exit 2; }
  . "$D/relaunch.env"; LOG="$R_LOG"
  say "relaunch: ending the app and starting it again on $R_UDID"
  sim 30 terminate "$R_UDID" "$R_BUNDLE" || say "NOTE: terminate answered $? (see $LOG)"
  rm -f "$D/whoosh.sock"
  # shellcheck disable=SC2086
  sim 60 launch --terminate-running-process "--stdout=$R_APPLOG" "--stderr=$R_APPLOG" "$R_UDID" "$R_BUNDLE" $R_APPARGS || { say "RELAUNCH FAILED: simctl launch answered $? (see $LOG)"; exit 3; }
  _np=$(tail -1 "$LOG.out" | sed -n 's/^.*: \([0-9][0-9]*\) *$/\1/p')
  [ -n "$_np" ] || { say "RELAUNCH FAILED: simctl launch printed no pid (see $LOG)"; exit 3; }
  echo "$_np" > "$D/app.pid"
  i=0
  while [ ! -S "$D/whoosh.sock" ] && [ $i -lt "$R_WAIT_N" ]; do kill -0 "$_np" >> "$LOG" 2>&1 || break; sleep 0.5; i=$((i+1)); done
  [ -S "$D/whoosh.sock" ] || { say "RELAUNCH FAILED: the app (pid $_np) published no whoosh.sock in $((i/2))s"; exit 3; }
  say "relaunched: app pid $_np, socket $D/whoosh.sock"
  exit 0
fi

# ---- the lock: one phone rig at a time
LOCK="$RIG_ROOT/wrig.lock"; w=0
while :; do
  if mkdir "$LOCK" >> "$LOG" 2>&1; then break; fi
  hp=$(cat "$LOCK/pid" 2>&1); case "$hp" in ''|*[!0-9]*) hp="" ;; esac
  if [ -n "$hp" ] && ! kill -0 "$hp" >> "$LOG" 2>&1; then say "stale lock of pid $hp cleared"; rm -rf "$LOCK"; continue; fi
  if [ -z "$hp" ] && [ $w -ge 4 ]; then say "a lock with no holder pid cleared"; rm -rf "$LOCK"; continue; fi
  if [ $w -ge "$RIG_BUSY_WAIT" ]; then say "BUSY: another phone rig holds $LOCK (pid ${hp:-unknown}) after ${w}s"; exit 75; fi
  sleep 2; w=$((w+2))
done
echo $$ > "$LOCK/pid"

D="$RIG_ROOT/wrig-$$"; UDID=""; BOOTED=0; LAUNCHED=0; APP=""; DONE=0
: "${RIG_SETTLE:=5}"; : "${RIG_STATE_DIR:=$HOME/Library/Caches/io.nexus.whoosh.rig}"; : "${RIG_SHUTDOWN_WAIT:=60}"; : "${RIG_CRASH_DIR:=$HOME/Library/Logs/DiagnosticReports}"
STUBPID=""; LEAVE_MARKER=0   # 1: a record appeared during the command: the marker stays, the next start resets the device

# the shutdown is finished when the device READS Shutdown (a shutdown call can answer before it, or fail on a device that is already down)
wait_shutdown() {
  _w=0
  while :; do
    _s=$(find_dev | awk '{print $2}')
    [ "$_s" = Shutdown ] && return 0
    [ $_w -ge "$RIG_SHUTDOWN_WAIT" ] && return 1
    sleep 1; _w=$((_w+1))
  done
}
shut_down() {  # the end of a started device: shutdown, wait until it reads Shutdown, THEN remove the marker
  sim 60 shutdown "$UDID" || say "NOTE: shutdown answered $? (see $LOG)"
  if wait_shutdown; then [ "$LEAVE_MARKER" = 1 ] || rm -f "$MARKER"
  else say "NOTE: $RIG_DEVICE_NAME did not read Shutdown within ${RIG_SHUTDOWN_WAIT}s; the marker $MARKER stays and the next run erases the device"; fi
}
finish() {  # terminate the app, shut the device down, remove the folder, release the lock; once
  [ $DONE -eq 0 ] || return 0
  DONE=1
  if [ $LAUNCHED -eq 1 ]; then sim 30 terminate "$UDID" "$BUNDLE_ID" || say "NOTE: terminate answered $? (see $LOG)"; fi
  if [ -n "$STUBPID" ]; then kill "$STUBPID" >> "$LOG" 2>&1; wait "$STUBPID" >> "$LOG" 2>&1; STUBPID=""; fi
  if [ $BOOTED -eq 1 ]; then shut_down; fi
  rm -rf "$D"
  rm -rf "$LOCK"
}
trap 'finish' EXIT
trap 'finish; exit 130' INT TERM

# ---- scrub anything in the environment that simctl would pass to the app, then the runtime and the device
for v in $(env | awk -F= 'index($1, "SIMCTL_CHILD_") == 1 { print $1 }'); do unset "$v"; done

sim 30 list runtimes || { say "REFUSED: simctl list runtimes failed (see $LOG)"; exit 2; }
# the id is the LAST word of the line: ...iOS-27-2 is not ...iOS-27-2-iPhone19-4 (a grep of the id would take whichever line comes first)
RT=$(awk -v id="$RIG_RUNTIME_ID" '$NF == id' "$LOG.out" | head -1)
[ -n "$RT" ] || { say "REFUSED: runtime $RIG_RUNTIME_ID is not installed (see $LOG)"; exit 2; }
RT_NAME=$(printf '%s' "$RT" | sed 's/ - com\.apple.*//')

find_dev() {  # prints "<udid> <state>" of the device with exactly our name
  sim 30 list devices || return 1
  sed -n "s/^ *$RIG_DEVICE_NAME (\([0-9A-F-]\{36\}\)) (\([A-Za-z ]*\)) *\$/\1 \2/p" "$LOG.out" | head -1
}
DEV=$(find_dev) || { say "REFUSED: simctl list devices failed (see $LOG)"; exit 2; }
if [ -z "$DEV" ]; then
  sim 60 create "$RIG_DEVICE_NAME" "$RIG_DEVICE_TYPE" "$RIG_RUNTIME_ID" || { say "REFUSED: could not create device $RIG_DEVICE_NAME (see $LOG)"; exit 2; }
  UDID=$(tail -1 "$LOG.out" | tr -d ' ')
  STATE=Shutdown
else
  UDID=${DEV%% *}; STATE=${DEV#* }
fi
case "$UDID" in ????????-????-????-????-????????????) ;; *) say "REFUSED: no device id (see $LOG)"; exit 2 ;; esac

mkdir -p "$D" "$RIG_STATE_DIR" || exit 2
MARKER="$RIG_STATE_DIR/wrig.dirty-$UDID"   # written before the device starts, removed only after a shutdown seen complete: found at the start = the last run ended unclean
say "device: $UDID ($RIG_DEVICE_NAME, $STATE)"
say "runtime: $RT_NAME ($RIG_RUNTIME_ID)"
say "bundle id: $BUNDLE_ID"
# does the app hold the Keychain entitlement? (header: the section first, then the signature)
keychain_entitled() {
  _exe=$(plutil -extract CFBundleExecutable raw -o - "$PHONE/Info.plist" 2>&1) || _exe=$(basename "$PHONE" .app)
  _ot=$(otool -s __TEXT __entitlements "$PHONE/$_exe" 2>&1); _otrc=$?
  _has=0
  if [ $_otrc = 0 ]; then
    printf '%s\n' "$_ot" | python3 -I -c '
import re, sys
key = b"keychain-access-groups"
raw, seen = b"", False
for line in sys.stdin:
    t = line.split()
    if line.startswith("Contents of"):
        seen = True
    elif seen and len(t) > 1 and re.fullmatch(r"[0-9a-fA-F]+", t[0]) and all(re.fullmatch(r"[0-9a-fA-F]+", x) for x in t[1:]):
        raw += bytes.fromhex("".join(x if len(x) % 2 == 0 else "0" + x for x in t[1:]))
swapped = b"".join(raw[i:i + 4][::-1] for i in range(0, len(raw), 4))
sys.exit(0 if key in raw or key in swapped else 1)' && _has=1
  fi
  if [ $_has = 0 ]; then
    _cs=$(codesign -d --entitlements - "$PHONE" 2>&1) && printf '%s' "$_cs" | grep -q 'keychain-access-groups' && _has=1
  fi
  [ $_has = 1 ]
}
KC_PASS=""   # the value the app is launched with (empty: nothing is passed)
if [ "${WHOOSH_CORE_DEVICE_KEYCHAIN+set}" = set ]; then
  KC_PASS=${WHOOSH_CORE_DEVICE_KEYCHAIN}   # the caller's value wins, 0 and empty included
  if [ -n "$KC_PASS" ] && [ "$KC_PASS" != 0 ]; then
    keychain_entitled || say "device Keychain asked on a build without the Keychain entitlement: the Keychain will refuse, status -34018"
  fi
elif [ "$MODE" = inner ] && [ -n "${RIG_SHARED_PORTS:-}" ]; then   # the phone on the real engine: the default follows the app
  if keychain_entitled; then KC_PASS=1; say "device Keychain on: the app holds keychain-access-groups"
  else say "device Keychain off: the app holds no keychain-access-groups; asked, it would refuse (status -34018)"; fi
fi
say "socket folder: $D"
say "simctl log: $LOG; app log: $APPLOG"

# a leftover boot of OUR device (a run that was killed) is shut down first; no other device is ever named
if [ "$STATE" = Booted ]; then say "leftover boot of $RIG_DEVICE_NAME: shutting it down first"; sim 60 shutdown "$UDID"; wait_shutdown || say "NOTE: $RIG_DEVICE_NAME still reads Booted after ${RIG_SHUTDOWN_WAIT}s"; fi

# the device's own data is damaged by an unclean end (19 Nov: PosterBoard crashed at every start): a marker left by the last run, or RIG_RESET=1, erases it BEFORE it boots.
# The app is installed and the link schemes approved further down, after this, as on every run (an erase removes both).
erase_device() {  # erase_device <why>
  say "erasing $RIG_DEVICE_NAME ($1)"
  sim 120 erase "$UDID" || { say "ERASE FAILED (see $LOG)"; tail -5 "$LOG"; exit 3; }
  rm -f "$MARKER"
}
if [ -e "$MARKER" ]; then erase_device "the last run did not end cleanly: marker $MARKER found"
elif [ "${RIG_RESET:-}" = 1 ]; then erase_device "RIG_RESET=1"; fi

# the crash records of the device's own services, newer than the start: file NAMES only (a record is never opened); one "<Service> x<N>" per service
crash_names() {
  _o=$(python3 -I -c '
import os, sys
d, stamp = sys.argv[1], sys.argv[2]
t = os.stat(stamp).st_mtime_ns
c = {}
try:
    ents = list(os.scandir(d))
except FileNotFoundError:
    ents = []
for e in ents:
    for p in ("PosterBoard", "SpringBoard"):
        if e.name.startswith(p) and e.stat().st_mtime_ns > t:
            c[p] = c.get(p, 0) + 1
for p in sorted(c):
    print("%s x%d" % (p, c[p]))
' "$RIG_CRASH_DIR" "$D/start-stamp" 2>&1) || { say "NOTE: the crash records could not be listed in $RIG_CRASH_DIR ($_o)" >&2; return 0; }
  printf '%s\n' "$_o" | sed '/^$/d' | tr '\n' ',' | sed 's/,$//; s/,/, /g'
}

boot_up() {  # marker, start stamp, boot, bootstatus, settle: the device is up
  printf '%s\n' "$UDID" > "$MARKER"; touch "$D/start-stamp"
  BOOTED=1
  sim 120 boot "$UDID"; brc=$?
  if [ $brc != 0 ]; then
    if [ $brc = 142 ]; then say "boot hit its time limit; asking again once"; sim 120 boot "$UDID" || { say "BOOT FAILED (see $LOG)"; tail -5 "$LOG"; exit 3; }
    else say "BOOT FAILED (see $LOG)"; tail -5 "$LOG"; exit 3; fi
  fi
  if [ "$(sim_count)" != 0 ]; then refuse_sim; exit 6; fi
  # `simctl boot` returns before the home screen is up; the install and the launch need it (phone5: labelscontactsphone and J4, "unknown to FrontBoard" on all 4 tries)
  sim 240 bootstatus "$UDID" || say "NOTE: bootstatus answered $? (see $LOG)"
  sleep "$RIG_SETTLE"   # the device's own services crash soon after the home screen is up: count after this
}
boot_up
CRASHED=$(crash_names)
if [ -n "$CRASHED" ]; then
  say "the test iPhone's own services crashed at start ($CRASHED): resetting it once"
  sim 60 shutdown "$UDID"; wait_shutdown || say "NOTE: $RIG_DEVICE_NAME still reads Booted after ${RIG_SHUTDOWN_WAIT}s"
  erase_device "its own services crashed at start"
  boot_up
  CRASHED2=$(crash_names)
  if [ -n "$CRASHED2" ]; then say "REFUSED: the test iPhone's own services crash at start ($CRASHED2)"; exit 7; fi
  say "a reset was needed: the first start crashed its own services ($CRASHED); after the erase the second start is clean"
fi
# a FRESH container every run: the device is reused, so the app's data (a downloaded model, its settings) is removed first; a missing app answers an error, which is not one
sim 60 uninstall "$UDID" "$BUNDLE_ID" || say "NOTE: uninstall answered $? (nothing to remove on a first run; see $LOG)"
sim 120 install "$UDID" "$PHONE"; irc=$?
if [ $irc != 0 ]; then
  if [ $irc = 142 ]; then say "install hit its time limit; asking again once"; sim 120 install "$UDID" "$PHONE" || { say "INSTALL FAILED (see $LOG)"; tail -5 "$LOG"; exit 3; }
  else say "INSTALL FAILED (see $LOG)"; tail -5 "$LOG"; exit 3; fi
fi

# the phone's system asks "Open in <app>?" over the app for a link that `simctl openurl` sends, and the app never gets the link (19 Nov, phone build 59c4ea380).
# One command tells the system the app may open its own link schemes. The schemes are READ from the bundle's Info.plist (CFBundleURLTypes), the bundle id is
# the one read above: nothing is typed here. One line per scheme with the command's exit code; a failing approval is a stated line and the run goes on.
approve_schemes() {
  _i=0; _n=0
  while _ty=$(plutil -type "CFBundleURLTypes.$_i" "$PHONE/Info.plist" 2>&1); do
    _j=0
    while _sc=$(plutil -extract "CFBundleURLTypes.$_i.CFBundleURLSchemes.$_j" raw -o - "$PHONE/Info.plist" 2>&1); do
      _n=$((_n+1))
      sim 30 spawn "$UDID" defaults write com.apple.launchservices.schemeapproval "com.apple.CoreSimulator.CoreSimulatorBridge-->$_sc" -string "$BUNDLE_ID"; _ar=$?
      if [ $_ar = 0 ]; then say "link scheme approved: $_sc -> $BUNDLE_ID (exit $_ar)"
      else say "link scheme NOT approved: $_sc -> $BUNDLE_ID (exit $_ar; a link to this app may show the system's own prompt; see $LOG)"; tail -3 "$LOG"; fi
      _j=$((_j+1))
    done
    _i=$((_i+1))
  done
  [ $_n -gt 0 ] || say "link scheme: none declared in $PHONE/Info.plist (CFBundleURLTypes); nothing approved"
}
approve_schemes

# the loopback model server (header): a check's own stub on WHOOSH_RIG_EMBED_PORT, else the rig's, else none
EMBED_BASE=""
case "${WHOOSH_RIG_EMBED_PORT:-}" in
  ''|*[!0-9]*)
    if [ "${RIG_EMBED_STUB:-1}" != 0 ]; then
      STUB_PY=$(cat <<'STUBPY'
import hashlib, http.server, json, os, sys
d, portfile = sys.argv[1], sys.argv[2]
FILES = ["typed-decisions/rl_agent_config.json", "typed-decisions/encoder/config.json", "typed-decisions/tokenizer/tokenizer.json",
         "typed-decisions/tokenizer/tokenizer_config.json", "typed-decisions/model.safetensors"]
SIZE = 150000
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (self.command, self.path)); sys.stderr.flush()
    def _file(self, head):
        if self.path.lstrip("/") not in FILES:
            self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Length", str(SIZE)); self.end_headers()
        if not head:
            try:
                self.wfile.write(b"A" * SIZE)
            except (BrokenPipeError, ConnectionResetError):
                pass
    def do_HEAD(self): self._file(True)
    def do_GET(self): self._file(False)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
sha = hashlib.sha256(b"A" * SIZE).hexdigest()
with open(os.path.join(d, "embed-fixture.json"), "w") as f:
    json.dump({"files": [{"path": p, "bytes": SIZE, "sha256": sha} for p in FILES]}, f)
with open(portfile + ".t", "w") as f:
    f.write(str(srv.server_address[1]))
os.rename(portfile + ".t", portfile)
srv.serve_forever()
STUBPY
)
      python3 -I -c "$STUB_PY" "$D" "$D/embed.port" > "$D/embed-stub.log" 2>&1 &
      STUBPID=$!
      i=0
      while [ ! -s "$D/embed.port" ] && [ $i -lt 20 ]; do kill -0 "$STUBPID" >> "$LOG" 2>&1 || break; sleep 0.25; i=$((i+1)); done
      EP=$(cat "$D/embed.port" 2>&1)
      case "$EP" in
        ''|*[!0-9]*) say "NOTE: the model stub did not start (the search model download will be refused by the app): $(tail -3 "$D/embed-stub.log" | tr '\n' ' ')"; kill "$STUBPID" >> "$LOG" 2>&1; STUBPID="" ;;
        *) EMBED_BASE="http://127.0.0.1:$EP/"; say "model stub: five small files on 127.0.0.1:$EP (pid $STUBPID), list in $D/embed-fixture.json" ;;
      esac
    fi ;;
  *) EMBED_BASE="http://127.0.0.1:$WHOOSH_RIG_EMBED_PORT/"; say "model stub: a check's own, on 127.0.0.1:$WHOOSH_RIG_EMBED_PORT; none started here" ;;
esac
export SIMCTL_CHILD_WHOOSH_SOCKET_DIR="$D" SIMCTL_CHILD_WHOOSH_RIG_HIDDEN=1
if [ -n "$EMBED_BASE" ]; then export SIMCTL_CHILD_WHOOSH_RIG_EMBED_BASE="$EMBED_BASE"; fi
# the device Keychain: only a caller that asks for it (an unsigned simulator build refuses it, see the header)
if [ -n "$KC_PASS" ]; then export "SIMCTL_CHILD_WHOOSH_CORE_DEVICE_KEYCHAIN=$KC_PASS"; fi   # the phone's password store check (relaunch case)
if [ "$MODE" = inner ] && [ -n "${RIG_SHARED_PORTS:-}" ]; then
  export SIMCTL_CHILD_WHOOSH_CORE_PLAIN_LOOPBACK=1 "SIMCTL_CHILD_WHOOSH_CORE_CHECK_SERVERS=$RIG_SHARED_PORTS"
  say "shared server: the phone runs the real engine against 127.0.0.1 ports $RIG_SHARED_PORTS"
fi
# shellcheck disable=SC2086
# the install is not always known to the home screen at once ("Application ... is unknown to FrontBoard", NotFound: phone4 threadphone, exit 3 with
# no totals): that answer, and only that one, is retried (RIG_LAUNCH_TRIES, default 5, RIG_LAUNCH_PAUSE seconds apart, default 5, with a new install before each try)
tries=0
while :; do
  tries=$((tries+1))
  sim 60 launch --terminate-running-process "--stdout=$APPLOG" "--stderr=$APPLOG" "$UDID" "$BUNDLE_ID" $APP_ARGS && break
  lrc=$?
  if [ $tries -lt "${RIG_LAUNCH_TRIES:-5}" ] && { [ $lrc = 142 ] || grep -q "unknown to FrontBoard\|reason: NotFound" "$LOG.out"; }; then
    say "launch try $tries: the app is not known to the home screen yet; installing it again, then again in ${RIG_LAUNCH_PAUSE:-5}s"; sleep "${RIG_LAUNCH_PAUSE:-5}"
    sim 120 install "$UDID" "$PHONE" || { say "INSTALL FAILED (see $LOG)"; tail -5 "$LOG"; exit 3; }
    continue
  fi
  say "LAUNCH FAILED after $tries tries (see $LOG)"; tail -5 "$LOG"; exit 3
done
LAUNCHED=1
# what --relaunch needs to start the same copy again (shell-quoted words, read back with `.`)
q() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"; }
{ printf 'R_UDID=%s\nR_BUNDLE=%s\nR_APPARGS=%s\nR_APPLOG=%s\nR_LOG=%s\nR_WAIT_N=%s\n' "$(q "$UDID")" "$(q "$BUNDLE_ID")" "$(q "$APP_ARGS")" "$(q "$APPLOG")" "$(q "$LOG")" "$(q "$((RIG_WAIT * 2 * $(load_factor)))")"
  for _v in $(env | awk -F= 'index($1, "SIMCTL_CHILD_") == 1 { print $1 }'); do eval "_x=\${$_v}"; printf 'export %s=%s\n' "$_v" "$(q "$_x")"; done; } > "$D/relaunch.env"
unset SIMCTL_CHILD_WHOOSH_CORE_DEVICE_KEYCHAIN SIMCTL_CHILD_WHOOSH_SOCKET_DIR SIMCTL_CHILD_WHOOSH_RIG_HIDDEN SIMCTL_CHILD_WHOOSH_RIG_EMBED_BASE SIMCTL_CHILD_WHOOSH_CORE_PLAIN_LOOPBACK SIMCTL_CHILD_WHOOSH_CORE_CHECK_SERVERS
APP=$(tail -1 "$LOG.out" | sed -n 's/^.*: \([0-9][0-9]*\) *$/\1/p')
[ -n "$APP" ] || { say "NO INSTANCE: simctl launch printed no pid (see $LOG)"; exit 3; }
echo "$APP" > "$D/app.pid"

i=0
# the wait counts the machine load like every simctl limit (one picture or one call takes seconds on a busy Mac)
RIG_WAIT_N=$((RIG_WAIT * 2 * $(load_factor)))
while [ ! -S "$D/whoosh.sock" ] && [ $i -lt "$RIG_WAIT_N" ]; do kill -0 "$APP" >> "$LOG" 2>&1 || break; sleep 0.5; i=$((i+1)); done
if [ ! -S "$D/whoosh.sock" ]; then
  if kill -0 "$APP" >> "$LOG" 2>&1; then say "NO SOCKET: the app (pid $APP) published no whoosh.sock in $((i/2))s"; else say "NO INSTANCE: the app (pid $APP) exited before it published whoosh.sock"; fi
  tail -5 "$APPLOG"; exit 3
fi
say "app pid $APP, socket $D/whoosh.sock"

# RIG_LEAVE_WELCOME=1: a test copy of the iPhone app starts its FIRST launch, on iphone-welcome-accounts (journeys/lib/phonestart.py); a check about the
# inbox, a thread, a sheet or a setting leaves it first, through the welcome flow's own controls (scan, the typed fixture code, Continue, Not now): the same
# function the checks use, so a check that does not call it yet still starts on the inbox. Never set for the checks that judge the welcome flow.
if [ "${RIG_LEAVE_WELCOME:-}" = 1 ] && [ -n "${RIG_SHARED_PORTS:-}" ] && [ "$MODE" = inner ]; then
  say "leave-welcome: not done here: on the real engine the phone has no account yet, the check adds it first and then leaves the welcome (journeys/lib/sharedserver.py)"
elif [ "${RIG_LEAVE_WELCOME:-}" = 1 ]; then
  lw=$(python3 -I -c "
import sys
sys.path.insert(0, sys.argv[1])
from lib.ctl import Ctl
from lib import phonestart
try:
    c = Ctl(sys.argv[2]).connect()
    print('leave-welcome: the app is on', phonestart.leave_welcome(c))
except Exception as e:
    print('leave-welcome: not done (%s)' % e)
" "$REPO/journeys" "$D" 2>&1)
  say "$lw"
fi

export D RIG_UDID="$UDID" RIG_PID="$APP"
export RIG_IPHONE_RELAUNCH="sh \"$SELF\" --relaunch"
if [ "$MODE" = inner ]; then
  export WHOOSH_IPHONE_SOCKET_DIR="$D"          # WHOOSH_SOCKET_DIR stays the Mac copy's folder (launch-one.sh exported it)
  export WHOOSH_MAC_SOCKET_DIR="${WHOOSH_SOCKET_DIR:-}"   # journeys/J7.py:61 reads the Mac copy under this name
  if [ -n "${RIG_SHARED_PORTS:-}" ]; then export WHOOSH_SHARED_SERVER="$RIG_SHARED_PORTS"; else unset WHOOSH_SHARED_SERVER; fi
else
  export WHOOSH_SOCKET_DIR="$D" WHOOSH_IPHONE_SOCKET_DIR="$D"
  unset WHOOSH_SHARED_SERVER
fi
"$@"; rc=$?

# a service that crashed during the command: the device's data is suspect, the next start resets it (the marker stays); the command's exit code is kept
LATE=$(crash_names)
if [ -n "$LATE" ]; then LEAVE_MARKER=1; say "the test iPhone's own services crashed during the run ($LATE): the device is shut down and the next start resets it"; fi
[ -s "$D/app.pid" ] && APP=$(cat "$D/app.pid")   # a relaunch changed it
died=0; kill -0 "$APP" >> "$LOG" 2>&1 || died=1
finish
sims=$(sim_count)
if [ "$sims" != 0 ]; then refuse_sim; rc=6
elif [ $died -eq 1 ] && [ $rc -eq 0 ]; then say "DIED: the app was gone before the command ended; a pass over a dead app is not a pass"; rc=4; fi
left=$(find_dev | awk '$2 == "Booted"' | wc -l | tr -d ' ')
say "instances: phone-rig=$left simulator-app=$sims"
exit $rc
