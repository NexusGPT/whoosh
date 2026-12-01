#!/usr/bin/env python3
"""The cyber send wave on the iPhone and the Duo (owner, 20 Nov 2026;
design: docs/design/boards/sendwave-cyber-r1/wave_ref.py; code: Sources/Design/SendWave/).

Drives the RUNNING iPhone app over the control socket and reads the DEVICE's own picture (`xcrun simctl io $RIG_UDID screenshot`, no window opened):
  click iphone-sendwave.hold.<15|30|45|55|70>   the wave stands still at that share of its run (a test copy only), `.hold.off` lets it run in time
  click iphone-sendwave.fire                    the wave from the inbox's foot key, as a send starts it (no mail is sent)
  rows mac-main.sendwave                        the wave's own meter: state, frames, dropped frames, the longest frame, the busy turns
  rows iphone-frame.state                       the space and its scale
Cases (IP-sendwave-*):
  runs      a wave from the foot key runs once over ONE window and ends (state done), kind send, with a picture of the screen under it
  bend      held at 30 % (the front crosses the screen), a straight hairline of the list (the separator above row 1) is displaced by at least BEND_MIN_PT somewhere along the front
  pulse-only  held at 55 %, a hairline moves inside the band at the front and by 0 behind it and ahead of it (the reveal: no ringing, no old picture displaced behind the front)
  budget    run in time, the longest frame is within FRAME_MS and no frame dropped
  rest      after the wave the hairline is back where it was (the glass leaves nothing behind)
A copy that only tints leaves the hairline straight and reads red on bend. The phone launch only: with RIG_SPACE the picture's scale differs, so the check says NOT JUDGED.
Self-test: python3 checks/sendwavephone-check.py --selftest   (a stand-in phone drawing the reference field on a synthetic hairline; clean is green, each broken copy turns its case red)
Last line: 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
"""
import math
import os
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
sys.path.insert(0, os.path.join(ROOT, "checks"))
FOLDER = os.path.join(ROOT, "Sources", "Design", "SendWave")
REGION, FRAME = "mac-main.sendwave", "iphone-frame.state"
PANE = "iphone-probe"
MATCH_MAX = 8.0     # set from the broken copies on the device's own pictures (build 5fbfb572e): the faithful app reads 9.4, amplitude 2x 20.7, band 2x 26.2, origin moved 40 pt 18.5 to 19.9, tint only 22.9
BEND_MIN_PT, RING_MIN_PT = 8.0, 4.0          # the owner's bar: a hairline displaced by at least 8 points; ringing at least 4 points behind the front
WAIT_S, STEP_S = 5.0, 0.1
REMEDY_SPACE = "the launch carries RIG_SPACE: the picture's scale differs from the app's points; run the phone launch alone (no RIG_SPACE)"

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead)
# MUT tint-only            | IP-sendwave-bend      | the shader's push, bulge and slices are zero: the front only tints (SendWaveTuning.cyberAmp*, cyberBulge, cyberSlipPt = 0)
# MUT amplitude-6          | IP-sendwave-matches-design | the push is the Mac's old lens of 6 points (cyberAmpMinPt = cyberAmpMaxPt = 6, bulge 0)
# MUT shift-behind         | IP-sendwave-pulse-only | the old picture stays displaced behind the front (wave-w4 fault 2, about 45 pt)
# MUT glass-stays          | IP-sendwave-rest      | the glass is not removed at the end of the run (finish() leaves it shown)
# MUT frames-heavy         | IP-sendwave-budget    | a frame takes 40 ms (a heavier field: the longest frame over FRAME_MS)
# MUT field-3x             | IP-sendwave-matches-design | every length of the field 3 times too strong (points taken as pixels: a displacement over the design's most)
# MUT not-warmed           | IP-sendwave-budget    | the pipeline and the glass are not made ready before the first send: its first frame takes 435 ms
# MUT amp-2x               | IP-sendwave-matches-design | the push twice the design's (SENDWAVE_CYBER_AMP_* doubled)
# MUT band-2x              | IP-sendwave-matches-design | the band twice the design's (SENDWAVE_CYBER_BAND doubled)
# MUT origin-moved         | IP-sendwave-matches-design | the wave starts 40 points from the send key
# GREEN layout-shift       | all driven cases       | the layout shifts 131 pt after the first wave (wave-m4): every picture pair is taken in one layout, so bend, ringing, matches-design and rest judge the wave alone
# MUT duo-one-half         | IP-sendwave-duo-both-halves | on pane iphone-duo only one half of the window bends (a picture of one pane)
# MUT src-aurora-blue      | IP-sendwave-src.blue-from-accent | the blue form's rings are the aurora scheme's colours
# MUT src-hue-twice       | IP-sendwave-src.one-hue-enum | the SendWaveHue enum declared twice in the folder (a doubled type parses, the compile refuses it)
# MUT record-no-reach      | IP-sendwave-record-serves-reach | the run's row serves no reach and no area
# MUT origin-corner        | IP-sendwave-origin-is-the-key | the key is gone when the wave begins: the ring starts at the corner and the key's box is 0 (the real opened Duo, 21 Nov)
# MUT picture-shrunk       | IP-sendwave-picture-is-not-shrunk | the app is drawn at 0.64 when the picture is taken (the frame's scale on the real Duo)
# MUT src-key-at-begin     | IP-sendwave-src.key-frame-at-the-call | the key's frame read again in begin, a display frame after the send
# MUT picture-late         | IP-sendwave-picture-in-the-turn | the picture is taken a display frame after the send (the screen already changing)
# MUT picture-slow         | IP-sendwave-picture-in-the-turn | the picture costs 22 ms on the send's turn
# MUT src-picture-in-begin | IP-sendwave-src.picture-in-the-send-turn | the picture taken in begin again
# MUT src-no-kept          | IP-sendwave-src.origin-order | the kept key frame left out of the origin order
# MUT src-picture-stays      | IP-sendwave-src.mask-is-a-hole | the picture's alpha stays 1 inside the ring (the first film: the old picture inside the growing ring)
# MUT src-ringing-back     | IP-sendwave-src.zero-displacement-behind-the-band | a sine ringing behind the front put back in the shader
# MUT src-fade-back        | IP-sendwave-src.no-fade-at-the-end | the old fade over the last 20 % put back (a cross-fade at the end)
# MUT src-origin-any       | IP-sendwave-src.origin-outside-bounds-refused | the bounds test removed from the origin's sources
# MUT src-glass-late       | IP-sendwave-src.glass-up-in-the-turn | the glass raised on the meter's first tick again, a frame after the send
# MUT src-keyboard-white   | IP-sendwave-src.keyboard-not-white | the keyboard's rectangle no longer cleared
# MUT rest-bitmap          | IP-sendwave-ahead-is-sharp | the rest of the screen ahead of the front is the upscaled small bitmap: soft text edges (the soft pop at the press)
# MUT src-rest-bitmap      | IP-sendwave-src.rest-is-the-system-snapshot | the rest layer built from the bitmap again (a UIImageView)
# MUT src-band-covers      | IP-sendwave-src.band-layer-alpha-0-ahead | the shader's layer covers the screen ahead of the band again
# MUT src-no-rest-ms       | IP-sendwave-src.cost-fields-served | the record leaves rest_ms out
# MUT src-scaled-twice     | IP-sendwave-src.places-scaled-once | the stage multiplies a probe frame by the frame's scale again (live_x 154.9 where 366.5 is true, at scale 0.42271)
# MUT front-too-fast       | IP-sendwave-front-pace | the front eases out fast (an ease-out quad): the first quarter of the reach in 80 ms, most of the screen in two frames
# MUT host-zero            | IP-sendwave-glass-laid-out | the glass's host layer is zero-size (nothing drawn on a path that built the glass lazily)
# MUT src-quad-pace        | IP-sendwave-src.pace-is-even | the old ease-out quad put back in the cyber function
# MUT src-autoresizing     | IP-sendwave-src.glass-pinned-and-sized | the host placed by autoresizing again
# MUT src-rest-window-only | IP-sendwave-src.rest-is-the-system-snapshot | the rest layer is our window's own snapshot again (PF1: the keyboard's window not in it)
# MUT src-rest-unclipped   | IP-sendwave-src.glass-pinned-and-sized | the rest container no longer clips (PF1: the screen's picture would show outside our window)
# MUT src-nearest          | IP-sendwave-src.band-bitmap-read-smooth | the band's half-scale bitmap read without smoothing (.interpolation(.none)): square blocks at the key and stripes in bent text (wave-w6)
# MUT blocky               | IP-sendwave-band-smooth | in the band the picture is built of 4 px blocks (a plain upscale of the half-scale bitmap): runs of identical pixels where the screen has detail
# MUT not-rehearsed        | IP-sendwave-first-run-as-fast | the first run pays the glass's first draw and the first pipeline pass on its own frames: its front reaches a quarter of the reach 186 ms after the second run's
# MUT rehearse-at-appearing | IP-sendwave-rehearsal-in-a-frame | the rehearsal runs whole in the turn the pane appears: 52 ms on the main thread in one turn, begun 0 ms after the appearing
# MUT src-rehearse-no-rest-gate | IP-sendwave-src.rehearsal-waits-for-rest | the rehearsal no longer waits for the frame's cover to stand still (PhoneFrameState.coverMoving, coverClosing)
# MUT src-rehearse-timer   | IP-sendwave-src.rehearsal-waits-for-rest | a timer of its own choice (asyncAfter) in the rehearsal's file
# MUT first-frame-late     | IP-sendwave-first-frame-in-the-turn | the wave's first frame 241 ms after the call (the send's own work holds the main thread: the glass is committed only at the end of the turn)
# MUT src-no-flush         | IP-sendwave-src.glass-committed-in-the-turn | `begin` no longer commits the glass at once (CATransaction.flush)
# MUT clock-from-prime     | IP-sendwave-travel-after-the-work | the travel's clock runs from the prime: with a send's work of 300 ms between prime and fire the wave draws 9 frames, one gap of 300 ms, and the front jumps
# MUT src-clock-runs       | IP-sendwave-src.travel-clock-held-until-fire | the prime no longer holds the travel's clock (`model.held`): it runs through the send's work
# MUT first-frame-off-key  | IP-sendwave-first-frame-centred-on-the-key | the first frame's centre stands 144 pt above the pressed key (the film's closed Duo, build 05:34)
# MUT first-frame-host-half | IP-sendwave-first-frame-centred-on-the-key | the host view is half the window's size when the first frame is committed
# MUT content-avoids-keyboard | IP-sendwave-first-frame-centred-on-the-key | with the keyboard up (a bottom inset of 300) the glass's content is centred in the area above it: drawn 150 pt above where it should stand (the film's ring 133 to 152 pt above the key)
# MUT src-container-avoids-keyboard | IP-sendwave-src.first-frame-anchored | the hosting controller applies the keyboard's safe area again (safeAreaRegions = .all): content centred above the keyboard
# MUT src-centered         | IP-sendwave-src.first-frame-anchored | the glass's content is centred in its host again (a host that is not at its final size shifts the picture)
# MUT src-no-calm          | IP-sendwave-src.travel-waits-for-calm | the travel starts at the first tick after fire, not after three calm ticks (the new page's update stalls it mid-way)
# MUT src-end-while-held   | IP-sendwave-src.travel-waits-for-calm | a held wave can end by time before its travel began
# MUT src-no-adopt         | IP-sendwave-src.wave-starts-at-the-prime | `fire` no longer adopts the wave the press started (a second picture, a restarted clock)
# MUT src-prime-lingers    | IP-sendwave-src.wave-starts-at-the-prime | a primed wave that gets no `fire` is not ended after the window
# MUT prime-restarts       | IP-sendwave-prime-then-fire | `fire` after a prime starts a second wave with its own clock (another run, started_at "fire")
# MUT prime-lingers        | IP-sendwave-prime-no-fire | a press that sent nothing leaves its wave running
# MUT fire-needs-prime     | IP-sendwave-fire-without-prime | a `fire` with no prime before it starts no wave
# MUT press-slow           | IP-sendwave-press-to-first-frame | the press's own begin costs 120 ms (the snapshot and the commit)
# MUT src-no-refused-box   | IP-sendwave-src.refused-box-served | the record no longer names the refused key box
# MUT hole-late            | IP-sendwave-hole-under-the-opaque-band | the rest layer's hole edge stands 0.1 band behind the front (the film's left-behind letters): one frame late shows the old page behind the band
# MUT src-hole-behind      | IP-sendwave-src.hole-under-the-opaque-band | `updateMask` cuts the hole at front - 0.1 band again
# MUT src-no-rehearse      | IP-sendwave-src.first-run-rehearsed | `prepare` no longer starts the rehearsal (the glass drawn once, a snapshot taken once, away from any press)
# MUT rows-stale-first     | IP-sendwave-latest-row-first | the region's rows sorted by pane: an older pane's run (the opened Duo's) stands first, a reader of the first row reads the wrong send (wave-w6, the closed Duo)
# MUT src-rows-by-pane     | IP-sendwave-src.latest-row-first | the rows sorted by pane name again, with no `latest` mark
# MUT origin-outside-stage | IP-sendwave-origin-in-stage | the origin lies outside the stage the send happened on (900 on a 402 wide stage: another arrangement's key box)
# MUT src-stage-is-window  | IP-sendwave-src.origin-in-the-stage | the stage is a part of the window (466 x 374 of 466 x 678) while the corner fallback stays at the window's foot: the film's closed Duo
# MUT src-slabs-back       | IP-sendwave-src.slips-are-smooth | the slip is one hard-edged slab per 8 pt slice again (the film's square blocks and stripes)
# MUT never-runs           | IP-sendwave-runs      | WHOOSH_MUTANT_SENDWAVE=never: the wave does not start
# MUT src-no-cyber-fn      | IP-sendwave-src.shader | the overlay and the phone glass call the old `sendWave` function, not `sendWaveCyber`
# MUT src-hit-testing      | IP-sendwave-src.glass-takes-no-touch | the glass window answers hit tests (the wave takes a touch)
# MUT src-number-typed    | IP-sendwave-src.numbers-named | a cyber number typed in SendWaveTuning (cyberBulge = 0.045) instead of read from WhooshConstants
# MUT src-sleep            | IP-sendwave-src.nothing-waits | a `Thread.sleep` in the phone stage (the wave waits on the main thread)


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class Run:
    def __init__(self, ctl, clock, shoot, load=None):
        self.ctl, self.clock, self.shoot, self.cases = ctl, clock, shoot, []
        self.load = load or (lambda: os.getloadavg()[0])

    def case(self, cid, fn):
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def wait_for(self, read, want):
        end, got = self.clock.now() + WAIT_S, read()
        while got != want and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def wave(self):
        rows = [x for x in self.ctl.rows(REGION) if x.get("pane") == PANE]
        return rows[0] if rows else {}


# ---------------------------------------------------------------- reading a hairline in a picture (numpy luma arrays, rows = y)
STEP_ROWS_PER_COLUMN = 0.5       # how far the one line may move between two neighbour columns, as a share of a row: a line is continuous, a word is not


def displacement(base, wave, y0, k, half_pt=None, columns=None):
    """The hairline's vertical displacement in points, per column, following ONE line: in each picture the line is TRACKED across the columns (dynamic programming: the darkest-against-neighbours
    row per column, a continuity penalty between columns), so a word beside it cannot be mistaken for it. Where the line is lost (no clear contrast) the column is left out.
    Returns (displacement per column, mask of columns read). The search window is half_pt either side of y0 (default: the bound of the bend + 8 pt)."""
    import numpy as np
    half = int((half_pt if half_pt is not None else window_pt()) * k)

    def track(img):
        lo, hi = max(0, y0 - half), min(img.shape[0], y0 + half + 1)
        band = img[lo:hi].astype(float)
        dev = band - 0.5 * (np.roll(band, 3, axis=0) + np.roll(band, -3, axis=0))     # a line is darker or lighter than the rows 3 px either side
        cost = -np.abs(dev)
        H, W = cost.shape
        step = max(1, int(STEP_ROWS_PER_COLUMN * 2))
        acc = np.zeros((H, W)); back = np.zeros((H, W), dtype=int)
        acc[:, 0] = cost[:, 0]
        idx = np.arange(H)
        for x in range(1, W):
            best, arg = np.full(H, 1e18), np.zeros(H, dtype=int)
            for dy in range(-step, step + 1):
                src = np.clip(idx + dy, 0, H - 1)
                v = acc[src, x - 1] + 0.5 * abs(dy)
                m = v < best
                best[m] = v[m]; arg[m] = src[m]
            acc[:, x] = best + cost[:, x]; back[:, x] = arg
        y = np.zeros(W, dtype=int); y[-1] = int(np.argmin(acc[:, -1]))
        for x in range(W - 1, 0, -1):
            y[x - 1] = back[y[x], x]
        strength = -cost[y, np.arange(W)]
        return y + lo, strength

    ry, rs = track(base)
    wy, ws = track(wave)
    good = (rs > 8) & (ws > 8)
    if columns is not None:
        good &= columns
    return np.where(good, (wy - ry) / k, 0.0), good


def led(name):
    for line in open(os.path.join(ROOT, "docs", "CONSTANTS.md"), encoding="utf-8"):
        m = re.match(r"\|\s*%s\s*\|\s*([0-9.]+)" % re.escape(name), line)
        if m:
            return float(m.group(1))
    raise RuntimeError("%s not found in docs/CONSTANTS.md" % name)


def bend_max_pt(reach_pt):
    """The most a hairline can move in the reveal: the push at the clamp's top (the crest's peak is 1.0 of the amplitude), the slice's slip, and 4 pt of the fringe and the tracker's own grain.
    The ringing and the swell of the earlier field are gone: nothing moves outside the band."""
    return led("SENDWAVE_CYBER_AMP_MAX_PT") + led("SENDWAVE_CYBER_SLIP_PT") + 4.0


def window_pt():
    return bend_max_pt(1000.0) + 8.0


def luma_of(path):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(path).convert("L"))


# ---------------------------------------------------------------- the driven cases
def hairline_y(ctl, row=1):
    """The separator above an inbox row, in points: the top edge of its published card frame."""
    f = ctl.measure("iphone-inbox.list.row.%d.card" % row)["frame"]
    return float(f["y"])


def smooth_abs(d, good, win=7):
    """|d| with a running median over `win` columns, 0 where the line was lost: one column where a tracker slipped does not count, a displacement that holds over a stretch does."""
    import numpy as np
    a = np.where(good, np.abs(d), 0.0)
    h = win // 2
    return np.array([np.median(a[max(0, i - h): i + h + 1]) for i in range(len(a))])


def band_shift(d, g, y_pt, k, origin, reach, pct, lo_col=0, hi_col=None):
    """The most a tracked line moves INSIDE the band at the front (columns within 1.5 bands of the front for the held share of the run), read on columns lo..hi: the band crosses a row only
    over part of it; behind and ahead of it the pulse case judges the line to be still."""
    import numpy as np
    wd = led("SENDWAVE_CYBER_BAND") * reach
    front = (pct / 100.0) * (reach + 2.5 * wd)
    xs = np.arange(len(d)) / k
    dist = np.hypot(xs - origin[0], y_pt - origin[1])
    cols = np.zeros(len(d), dtype=bool)
    cols[lo_col: (hi_col if hi_col is not None else len(d))] = True
    inband = g & cols & (abs(dist - front) < 1.5 * wd)
    sm = smooth_abs(d, g)
    return float(sm[inband].max()) if inband.any() else 0.0


def sign_changes(d, good, floor):
    """How many times the displacement along the hairline crosses zero by more than `floor` points (a smooth swell never does; a ringing surface does)."""
    last, n = 0, 0
    for v, g in zip(d, good):
        if not g or abs(v) < floor:
            continue
        sg = 1 if v > 0 else -1
        if last and sg != last:
            n += 1
        last = sg
    return n


WATCH_REGIONS = ("iphone-frame.state", "iphone-inbox.list", "iphone-inbox.undo", "iphone-inbox.banner", "iphone-inbox.state", "iphone-inbox.title", "iphone-swipe-row.state",
                 "iphone-welcome.state", "iphone-quickstart.state", "iphone-notices.state", "iphone-frame.undo", "iphone-sendwave.state")


def snapshot(ctl):
    """What the app says about itself at this moment, flattened to {key: value}: the screen word, the overlay, the tab, and every row of the watched regions (a region the build does not serve is skipped).
    Used only to NAME what moved when a line moved between two pictures (the 131 pt of wave-m4)."""
    out = {}
    try:
        for k, v in ctl.uistate().items():
            out["uistate.%s" % k] = v
    except Exception:
        pass
    for reg in WATCH_REGIONS:
        try:
            rows = ctl.rows(reg)
        except Exception:
            continue
        out["%s.count" % reg] = len(rows)
        for i, row in enumerate(rows[:12]):
            for k, v in row.items():
                if isinstance(v, (str, int, float, bool)) and k not in ("elapsed_ms", "frames", "max_frame_ms", "snapshot_ms", "first_frame_ms", "run", "nominal_frame_ms", "turns", "max_busy_ms"):
                    out["%s[%d].%s" % (reg, i, k)] = v
    return out


def what_moved(a, b, limit=14):
    keys = sorted(set(a) | set(b))
    ch = ["%s: %r to %r" % (k, a.get(k), b.get(k)) for k in keys if a.get(k) != b.get(k)]
    return "; ".join(ch[:limit]) + (" (+%d more)" % (len(ch) - limit) if len(ch) > limit else "") if ch else "the watched rows did not change"


def tops(ctl):
    """The top of the first three rows' cards, in points (the layout's own boxes)."""
    out = []
    for i in range(3):
        try:
            out.append(round(hairline_y(ctl, i), 1))
        except Exception:
            out.append(None)
    return out


def source_cases(r, folder):
    def read(n):
        p = os.path.join(folder, n)
        return open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    def code(t):
        return "\n".join(l.split("//")[0] for l in t.splitlines())
    stage, overlay = code(read("SendWavePhoneStage.swift")), code(read("SendWaveOverlay.swift"))
    fn = "SendWaveShader.cyber(" in stage and "SendWaveShader.cyber(" in overlay and "static let cyberFunction" in read("SendWaveShaderSource.swift")
    r.case("IP-sendwave-src.shader", lambda: (fn, "the Mac's overlay and the phone's glass both draw the cyber field (sendWaveCyber)" if fn else "a wave still draws the old function"))
    touch = "override func hitTest" in stage and "-> UIView? { nil }" in stage and "allowsHitTesting(false)" in stage
    r.case("IP-sendwave-src.glass-takes-no-touch", lambda: (touch, "the glass window answers no hit test: every touch goes to the app" if touch else "the glass can take a touch"))
    wait = [n for n in ("SendWavePhoneStage.swift", "SendWaveShader.swift", "SendWaveShaderSource.swift") if re.search(r"Thread\.sleep|usleep\(|DispatchQueue\.main\.sync", code(read(n)))]
    r.case("IP-sendwave-src.nothing-waits", lambda: (not wait, "no sleep or sync wait in the phone's wave path" if not wait else "a wait in %s" % wait))
    tuning = code(read("SendWaveTuning.swift"))
    cy = [l for l in tuning.splitlines() if "static let cyber" in l]
    typed = [l.strip()[:70] for l in cy if re.search(r"=\s*-?\d|,\s*cyber\w+ = -?\d|Double\(-?\d", l)]
    ledger = len(re.findall(r"K\.SENDWAVE_CYBER_\w+", tuning))
    r.case("IP-sendwave-src.numbers-named", lambda: (not typed and ledger >= 21, "every number of the field is read from the ledger (%d SENDWAVE_CYBER_* reads), none typed" % ledger if not typed and ledger >= 21 else "typed or missing ledger reads (%d reads): %s" % (ledger, typed)))
    rm = "accessibilityReduceMotion" in read("SendWave.swift") and "reduceMotion" in stage
    scheme = read("SendWaveScheme.swift")
    blue = re.search(r"case \.blue: return (.*)", code(scheme))
    from_accent = bool(blue) and "WhooshPalette.accent" in blue.group(1) and "blueSteps" in blue.group(1) and "aurora" not in blue.group(1) and not re.search(r"0x[0-9A-Fa-f]{6}", blue.group(1))
    steps = re.search(r"blueSteps: \[Double\] = \[([^\]]*)\]", code(read("SendWaveTuning.swift")))
    ordered = bool(steps) and [float(x) for x in steps.group(1).split(",")] == sorted(float(x) for x in steps.group(1).split(",")) and float(steps.group(1).split(",")[0]) == 0
    r.case("IP-sendwave-src.blue-from-accent", lambda: (from_accent and ordered, "the blue form's rings are the palette's accent (the leading ring) and lighter steps of it, no colour typed (WhooshPalette.accent, blueSteps %s)" % (steps.group(1) if steps else "?") if from_accent and ordered else "the blue form's rings are not derived from WhooshPalette.accent with ordered steps"))
    duo = 'pane == "iphone-duo" ? SendWaveHue.duo' in stage and "static let duo: SendWaveHue = .blue" in code(scheme) and "static let phone: SendWaveHue = .scheme" in code(scheme) and "static let mac: SendWaveHue = .scheme" in code(scheme)
    r.case("IP-sendwave-src.hue-switch", lambda: (duo, "one place names each form: SendWaveHue.phone, .duo (blue), .mac; the stage picks .duo for pane iphone-duo" if duo else "the Duo's blue is not chosen through SendWaveHue.duo, or one of the three lines is missing"))
    dup = sum(len(re.findall(r"\benum SendWaveHue\b", code(read(n)))) for n in sorted(os.listdir(folder)) if n.endswith(".swift"))
    badrgba = [n for n in sorted(os.listdir(folder)) if n.endswith(".swift") and re.search(r"RGBA\(red:", code(read(n)))]
    r.case("IP-sendwave-src.one-hue-enum", lambda: (dup == 1 and not badrgba, "exactly one `enum SendWaveHue` in the folder, and no RGBA(red:...) (that init does not exist: RGBA takes hex or Int channels)" if dup == 1 and not badrgba else "%d declarations of SendWaveHue (wanted 1); RGBA(red:) in %s (a doubled type parses, only a compile sees it)" % (dup, badrgba)))
    st_src = stage
    at_call = "start = Self.resolve(probe: FrameProbe.frame(button), kept: PhoneFrameState.shared.keptKeyFrame(button), passed: keyFrame, bounds: bounds)" in st_src and "self.begin()" in st_src and "begin(button" not in st_src and "FrameProbe.frame" not in st_src.split("private func begin()")[1].split("private func showGlass")[0]
    r.case("IP-sendwave-src.key-frame-at-the-call", lambda: (at_call, "the key's frame is read in `fire` (the send's own turn) and `begin` only uses it; a caller may pass `keyFrame:`" if at_call else "the key's frame is still read in `begin`, a display frame after the send, when the key may be gone"))
    res_body = st_src.split("private static func resolve(")[1].split("private static func from(")[0] if "private static func resolve(" in st_src else ""
    order = [res_body.find(x) for x in ('"key at fire"', '"key kept"', '"passed"', '"corner"')]
    r.case("IP-sendwave-src.origin-order", lambda: (all(i >= 0 for i in order) and order == sorted(order), "the origin is the probe at the call, then the key's kept frame, then a passed frame, then the corner" if all(i >= 0 for i in order) and order == sorted(order) else "the origin order is not probe, kept, passed, corner"))
    fire_body = st_src.split("func fire(")[1].split("func prepare()")[0] if "func fire(" in st_src else ""
    begin_body = st_src.split("private func begin()")[1].split("private func showGlass")[0] if "private func begin()" in st_src else ""
    in_turn = "Self.snapshot(window, scale: SendWaveTuning.turnSnapshotScale)" in fire_body and "Self.snapshot(" not in begin_body and "afterScreenUpdates: false" in st_src
    r.case("IP-sendwave-src.picture-in-the-send-turn", lambda: (in_turn, "the picture is taken in `fire` (the screen as it stood at the press), at SendWaveTuning.turnSnapshotScale, and `begin` only uses it" if in_turn else "the picture is taken in `begin`, a display frame after the send: the page is already changing"))
    shader = code(read("SendWaveShaderSource.swift"))
    cy = shader.split("sendWaveCyber(")[1] if "sendWaveCyber(" in shader else ""
    hole_mask = "float picA = smoothstep(-0.7, 0.0, x)" in cy and "col.rgb * half(picA)" in cy
    r.case("IP-sendwave-src.mask-is-a-hole", lambda: (hole_mask, "behind the front the picture's alpha is 0 (a hole from the origin: smoothstep(-0.7, 0, x)), the live screen shows" if hole_mask else "the picture is not masked by a hole that grows from the origin"))
    zero_behind = "float win = 1.0 - smoothstep(1.5, 2.5, abs(x));" in cy and "float crest = 2.33 * x * exp(-x * x) * win;" in cy and "env" not in cy and "sin(" not in cy and "inner" not in cy
    r.case("IP-sendwave-src.zero-displacement-behind-the-band", lambda: (zero_behind, "the push is windowed to the band (no ringing, no swell): zero displacement behind and ahead of it" if zero_behind else "the push is not confined to the band (a ringing or a swell remains)"))
    no_fade = not re.search(r"\bfade", cy) and "float travel = reach + 2.5 * wd;" in cy and "smoothstep(p2.w" not in cy
    r.case("IP-sendwave-src.no-fade-at-the-end", lambda: (no_fade, "no fade: the band leaves the farthest corner wholly (travel = reach + 2.5 bands) and the layer is empty" if no_fade else "the wave fades or dissolves at its end"))
    refuse = "outside the bounds" in res_body and "bounds.insetBy(dx: -1, dy: -1).contains" in res_body
    r.case("IP-sendwave-src.origin-outside-bounds-refused", lambda: (refuse, "a key frame whose origin lies outside the stage's bounds is refused and the next source is tried" if refuse else "an origin outside the stage's bounds is not refused"))
    from_fire = "begin()" in fire_body and "model.shotAt" in st_src and "showGlass(over: window)" in begin_body and "onTick: { [weak self] in self?.updateMask() }" in fire_body
    r.case("IP-sendwave-src.glass-up-in-the-turn", lambda: (from_fire, "the glass is up from the send's own turn (fire calls begin), so the screen the send changes is never seen ahead of the front" if from_fire else "the glass comes up a display frame after the send"))
    kb = "contains(\"Keyboard\")" in st_src and "ctx.cgContext.clear(k)" in st_src and "f.opaque = false" in st_src
    r.case("IP-sendwave-src.keyboard-not-white", lambda: (kb, "the keyboard's rectangle is transparent in the picture (its window is not captured), never a white block" if kb else "the keyboard's area is left blank white in the picture"))
    stage_all = st_src
    rest_sys = "window.screen.snapshotView(afterScreenUpdates: false)" in stage_all and "restContainer.addSubview(rest)" in stage_all and "UIImageView(image" not in stage_all and "restContainer.layer.mask = restMask" in stage_all
    r.case("IP-sendwave-src.rest-is-the-system-snapshot", lambda: (rest_sys, "ahead of the front the screen is the screen's own snapshot view taken at the press (device scale, no bitmap copy) under a growing hole" if rest_sys else "the rest of the screen is not the system's snapshot view (an upscaled bitmap would be soft)"))
    alpha0 = "float picA = smoothstep(-0.7, 0.0, x) * (p5.z > 0.5 ? 1.0 - smoothstep(1.5, 2.5, x) : 1.0);" in cy and "restLayer ? 1 : 0" in code(read("SendWaveShader.swift")) and "restLayer: true" in stage_all
    r.case("IP-sendwave-src.band-layer-alpha-0-ahead", lambda: (alpha0, "with the rest layer the shader's alpha is 0 ahead of the band as well as behind it" if alpha0 else "the shader's layer still covers the screen ahead of the band"))
    served = all(x in read("SendWaveCenter.swift") for x in ('"rest_layer"', '"rest_scale"', '"band_scale"', '"rest_ms"')) and all(x in stage_all for x in ("r.restLayer =", "r.restScale =", "r.bandScale =", "r.restMs ="))
    r.case("IP-sendwave-src.cost-fields-served", lambda: (served, "the record serves rest_layer, rest_scale, band_scale and rest_ms beside snapshot_ms" if served else "the record does not serve the rest layer's and the band's costs"))
    bandsmall = re.search(r"turnSnapshotScale = ([0-9.]+)", code(read("SendWaveTuning.swift")))
    r.case("IP-sendwave-src.band-bitmap-is-small", lambda: (bool(bandsmall) and float(bandsmall.group(1)) <= 0.5, "the band's bitmap is at %s px per point (half scale or less: it moves and bends, the rest is the system's)" % (bandsmall.group(1) if bandsmall else "?") if bandsmall and float(bandsmall.group(1)) <= 0.5 else "the band's bitmap is larger than half scale"))
    from_body = st_src.split("private static func from(")[1].split("private static func place(")[0] if "private static func from(" in st_src else ""
    once = bool(from_body) and "PhoneFrameState" not in from_body and not re.search(r"\*\s*k\b|\.scale", code(from_body))
    r.case("IP-sendwave-src.places-scaled-once", lambda: (once, "the probe's frames are used as they stand (already in the window's points): the record's origin and live box are scaled once" if once else "the stage scales a probe frame that is already scaled (the record reads twice-scaled on a shrunk stand-in)"))
    pace = "float spread = t;" in cy and "float spread = 1.0 - (1.0 - t)" not in cy and "let front = t * (Double(model.reach) + 2.5 * wd)" in stage_all
    r.case("IP-sendwave-src.pace-is-even", lambda: (pace, "the front moves at an even pace in the shader and in the rest layer's mask (spread = t)" if pace else "the front still eases out fast (an ease-out quad) in the shader or in the mask"))
    pinned = "NSLayoutConstraint.activate([host.view.leadingAnchor" in stage_all and "host.view.autoresizingMask" not in stage_all and "restContainer.frame = window.bounds" in stage_all and "restContainer.clipsToBounds = true" in stage_all and "let o = window.convert(CGPoint.zero, to: window.screen.coordinateSpace)" in stage_all and "rest.frame = CGRect(x: -o.x, y: -o.y," in stage_all and "glass?.layoutIfNeeded()" in stage_all
    r.case("IP-sendwave-src.glass-pinned-and-sized", lambda: (pinned, "the glass's host is pinned by constraints; the rest container is the window's own bounds and clips, the screen's picture placed by the window's origin on the screen (nothing outside our window shows)" if pinned else "the glass's layers are placed by autoresizing or from a root that may not be laid out (zero-size on a path that builds the glass lazily)"))
    keep = "func fire(pane: String, button: String, reduceMotion: Bool, hue: SendWaveHue? = nil, keyFrame: CGRect? = nil)" in st_src
    r.case("IP-sendwave-src.fire-keeps-old-calls", lambda: (keep, "`fire` keeps the three- and four-argument calls (every new parameter has a default)" if keep else "`fire` changed its parameters without defaults: the old callers stop compiling"))
    rec = all(x in read("SendWaveCenter.swift") for x in ('"origin_source"', '"frame_scale"', '"shot_w"', '"picture_shrunk"')) and all(x in st_src for x in ('"key at fire"', '"passed"', '"corner"'))
    r.case("IP-sendwave-src.record-names-origin-and-scale", lambda: (rec, "the record serves origin_source (key at fire, passed, corner) and the picture's own scale check" if rec else "the record does not serve origin_source and the picture's scale check"))
    img_body = st_src.split("Image(uiImage: shot)")[1].split(".layerEffect(")[0] if "Image(uiImage: shot)" in st_src else ""
    smooth = ".interpolation(.high)" in img_body and ".resizable()" in img_body
    r.case("IP-sendwave-src.band-bitmap-read-smooth", lambda: (smooth, "the band's half-scale bitmap is read smoothly (.interpolation(.high) on the resizable image): no square blocks at the key, no stripes in bent text" if smooth else "the band's bitmap is upscaled without smoothing: blocks and stripes in the band"))
    prep_body = st_src.split("func prepare()")[1].split("func interrupt(")[0] if "func prepare()" in st_src else ""
    rh = code(read("SendWaveRehearsal.swift"))
    reh = "startRehearsal()" in prep_body and all(x in rh for x in ("SendWaveShader.warm()", "glass.isHidden = false", "layoutIfNeeded()", "snapshotView(afterScreenUpdates: false)", "Self.snapshot($0, scale: 0.25)")) and all(x in read("SendWaveFeature.swift") for x in ('"rehearsed"', '"rehearse_ms"', '"rehearse_at_ms"', '"rehearse_max_turn_ms"'))
    r.case("IP-sendwave-src.first-run-rehearsed", lambda: (reh, "`prepare` starts a rehearsal (SendWaveRehearsal.swift): the pipeline, the glass drawn once, one system snapshot and one quarter scale bitmap, each dropped at once; the state row serves rehearsed, rehearse_ms, rehearse_max_turn_ms and rehearse_at_ms" if reh else "nothing pays the first run's first-time costs before the press, or the state row does not serve what it cost"))
    rest = all(x in rh for x in ("f.coverMoving || f.coverClosing", "f.keyboardTop", "f.keyboardHeight", "still < 2", "CADisplayLink", "stage.meter == nil", "switch step")) and rh.count("step += 1") == 1 and not re.search(r"Timer|asyncAfter|Task\.sleep|Thread\.sleep|usleep\(|DispatchQueue", rh) and "addSubview" not in rh
    r.case("IP-sendwave-src.rehearsal-waits-for-rest", lambda: (rest, "a rehearsal step runs only on a display tick, one step per tick, while the frame's cover is not moving and the keyboard's top and height held for two ticks; a send that begins stops it (the first-send path as before); no timer; the snapshot is never added to a view" if rest else "the rehearsal can run while the cover moves or the keyboard travels, or in one turn, or on a timer of its own"))
    room = "stage = bounds" in st_src and "passed: keyFrame, bounds: bounds)" in st_src and "stageRoom" not in st_src and "(CGPoint(x: window.bounds.maxX - 36, y: window.bounds.maxY - 64)" in st_src and 'r.stageX = Double(stage.minX)' in st_src
    r.case("IP-sendwave-src.origin-in-the-stage", lambda: (room, "the stage is the key window's bounds (the closed Duo's whole screen with its column): a key frame is tested against it, the corner fallback is computed from the same bounds, and the record serves the stage" if room else "the stage and the corner fallback are not the same window's bounds (the film's closed Duo: stage 466 x 374, corner at y 614)"))
    smooth_slip = "smoothstep(p5.x, p5.x + 0.3, abs(g))" in cy and "hash1((sli + 1.0) * 13.7 + st * 71.3)" in cy and "slf * slf * (3.0 - 2.0 * slf)" in cy and "floor(pos.y / p3.x)" not in cy
    r.case("IP-sendwave-src.slips-are-smooth", lambda: (smooth_slip, "a row's sideways slip is smooth in y (two hashes blended by a smoothstep, a soft threshold): no hard-edged 8 pt slab, so the key's round picture is never stepped into blocks nor text torn into stripes" if smooth_slip else "the slips are hard-edged slabs one slice high: a round picture steps into square blocks, text tears into stripes"))
    begin_code = st_src.split("private func begin()")[1].split("private func installRest")[0] if "private func begin()" in st_src else ""
    flush = "CATransaction.flush()" in begin_code and begin_code.find("showGlass(over: window)") < begin_code.find("CATransaction.flush()") and "r.flushMs = flushMs" in begin_code and '"flush_ms"' in read("SendWaveCenter.swift") and '"begin_ms"' in read("SendWaveCenter.swift")
    r.case("IP-sendwave-src.glass-committed-in-the-turn", lambda: (flush, "`begin` commits the glass and its picture of the old screen at once (CATransaction.flush, served as flush_ms), so the send's later work in the same turn does not delay the wave's first frame; begin_ms is served" if flush else "the glass is committed only at the end of the turn: the first frame waits on all the send's work"))
    adopt = "if let p = primed, meter != nil, p.button == button, p.pane == pane {" in st_src and 'startedAt: "prime"' in st_src and 'startedAt: "fire"' in st_src and "func prime(button: String, keyFrame: CGRect? = nil, pane: String? = nil)" in st_src
    expire = "static let primeWindowS = 0.4" in st_src and "CACurrentMediaTime() - p.at > Self.primeWindowS" in st_src and 'finish("no send")' in st_src
    served_p = all(x in read("SendWaveCenter.swift") for x in ('"started_at"', '"press_to_first_frame_ms"', '"fire_after_start_ms"')) and '"iphone-sendwave.prime"' in read("SendWaveFeature.swift")
    r.case("IP-sendwave-src.wave-starts-at-the-prime", lambda: (adopt and expire and served_p, "`prime` (the press of a send key) starts the wave there (picture, glass, clock); `fire` for the same key and pane adopts it; with no `fire` within 0.4 s the wave ends at once, reason \"no send\"; started_at, press_to_first_frame_ms and fire_after_start_ms are served" if adopt and expire and served_p else "the wave does not start at the press, or a press that sent nothing leaves it running, or its record does not say where it started"))
    held = 'model.held = (startedAt == "prime")' in st_src and "travelPending = true" in st_src and "if travelPending {" in st_src and "startTravel(reason:" in st_src and "model.start = Date(); model.shotAt = now; model.held = false" in st_src and "meter?.restart()" in st_src and "model.held ? 0 :" in st_src and "r.frames = 0" in st_src and "func restart()" in read("SendWaveMeter.swift") and "skipInterval" in read("SendWaveMeter.swift") and '"travel_started_after_press_ms"' in read("SendWaveCenter.swift")
    r.case("IP-sendwave-src.travel-clock-held-until-fire", lambda: (held, "a primed wave shows its first frame with the travel's clock held at 0; `fire` adopting it arms the travel, whose clock, counters and end start at the first display tick after (the send's work is behind it); the wait is served as travel_started_after_press_ms" if held else "the travel's clock runs through the send's work: the front is skipped, not drawn"))
    prep_code = st_src.split("func prepare()")[1].split("func interrupt(")[0] if "func prepare()" in st_src else ""
    anch = "alignment: .topLeading)" in st_src and "host.safeAreaRegions = []" in prep_code and "onGeometryChange(for: CGRect.self)" in st_src and '"first_frame_content_x"' in read("SendWaveCenter.swift") and "hostView?.setNeedsLayout(); hostView?.layoutIfNeeded()" in begin_code and begin_code.find("hostView?.layoutIfNeeded()") < begin_code.find("CATransaction.flush()") and all(x in read("SendWaveCenter.swift") for x in ('"first_frame_centre_x"', '"first_frame_host_w"'))
    r.case("IP-sendwave-src.first-frame-anchored", lambda: (anch, "the hosting controller takes no safe area (safeAreaRegions = [], the keyboard's included), the content is anchored at the window's top left (not centred) and the host is laid out before the first commit; the first frame's centre, host size and content box are served" if anch else "the glass's content is centred in a host whose size may not be final at the first commit: the picture can be shifted"))
    mt = code(read("SendWaveMeter.swift"))
    calm_ok = "calm >= 3 || tickAt - adoptedAt > 1.0" in st_src and '"travel_start_reason"' in read("SendWaveCenter.swift") and "gap <= 2 * SendWaveTuning.frameMs" in st_src and "m.holding = (startedAt == \"prime\")" in st_src and "if !holding, l.timestamp - started >= duration" in mt and "holding = false" in mt
    r.case("IP-sendwave-src.travel-waits-for-calm", lambda: (calm_ok, "the travel starts after `fire` once three display ticks in a row come at normal pace (the new page's update is then behind it), or a second after `fire`; a held wave does not end by time" if calm_ok else "the travel can start while the send's work is still stalling the main thread, or a held wave can end by time"))
    box = '"origin_refused_box"' in read("SendWaveCenter.swift") and "r.originRefusedBox" in st_src and "refusedBox: box" in st_src
    r.case("IP-sendwave-src.refused-box-served", lambda: (box, "a refused key frame is served whole (origin_refused_box: x, y, w, h), so a film names the box the frame gave" if box else "the record names that a key frame was refused but not which"))
    hole = "let radius = front + 0.75 * wd" in st_src and "noteHole(radius - front)" in st_src and '"hole_minus_front_min_pt"' in read("SendWaveCenter.swift") and "float picA = smoothstep(-0.7, 0.0, x) *" in cy
    r.case("IP-sendwave-src.hole-under-the-opaque-band", lambda: (hole, "the rest layer's hole edge is 0.75 band ahead of the front, under the band's opaque part (picA is 1 from x = 0 to 1.5), and the margin is served" if hole else "the hole's edge is not under the band's opaque part: a frame late shows the old page behind the band"))
    cen = read("SendWaveCenter.swift")
    latest = "sorted { $0.started > $1.started }" in cen and '"latest": i == 0' in cen and '"stage_x"' in cen
    r.case("IP-sendwave-src.latest-row-first", lambda: (latest, "the region's rows stand newest run first, the first marked `latest`, and every row serves its stage" if latest else "the rows are not sorted newest first: a reader of the first row can read an older pane's send"))
    r.case("IP-sendwave-src.reduce-motion", lambda: (rm, "Reduce Motion reaches the phone stage (SendWaveCenter.start answers nil)" if rm else "Reduce Motion does not reach the phone stage"))


def driven_cases(r):
    st = r.ctl.rows(FRAME)[0]
    if float(st.get("scale", 1)) != 1.0 or st.get("input_space"):
        r.cases.append(("IP-sendwave-driven", "NOT JUDGED", REMEDY_SPACE))
        return
    k0 = None
    y_pt = hairline_y(r.ctl)
    base = r.shoot()
    snap0, tops0 = snapshot(r.ctl), tops(r.ctl)
    k = base.shape[1] / float(st["space_w"])
    y0 = int(round(y_pt * k))
    r.ctl.click("iphone-sendwave.hold.off")
    r.ctl.click("iphone-sendwave.warm")                       # what the first open of a reply or a new message does: the pipeline and the glass are made ready
    r.wait_for(lambda: (r.ctl.rows("iphone-sendwave.state") or [{}])[0].get("warm"), True)
    r.wait_for(lambda: (r.ctl.rows("iphone-sendwave.state") or [{}])[0].get("rehearsed"), True)      # the rehearsal `prepare` starts: the glass drawn once, a snapshot taken once
    load = r.load()
    r.ctl.click("iphone-sendwave.fire")
    row = r.wait_for(lambda: r.wave().get("state"), "done") and r.wave()
    r.case("IP-sendwave-runs", lambda: (r.wave().get("state") == "done" and r.wave().get("kind") == "send" and r.wave().get("windows") == 1 and float(r.wave().get("snapshot_ms", 0)) > 0,
           "wave state %r kind %r over %s window with a picture taken in %.0f ms (wanted done, send, 1 window)" % (r.wave().get("state"), r.wave().get("kind"), r.wave().get("windows"), float(r.wave().get("snapshot_ms", 0)))))
    w = r.wave()
    first = dict(w)
    rows_now = r.ctl.rows(REGION)
    def latest_case():
        ago = [float(x.get("started_ago_ms", -1)) for x in rows_now]
        ok = bool(rows_now) and rows_now[0].get("pane") == PANE and rows_now[0].get("latest") is True and ago == sorted(ago) and all(x.get("latest") is False for x in rows_now[1:])
        return ok, "the region serves %d row(s), panes %s, started ago %s ms, the first marked latest: %s (wanted the send just made first, then older panes, only the first marked latest)" % (len(rows_now), [x.get("pane") for x in rows_now], [round(a) for a in ago], rows_now[0].get("latest") if rows_now else None)
    r.case("IP-sendwave-latest-row-first", latest_case)
    def stage_case():
        sx, sy, sw, sh = (float(w.get(k_, 0)) for k_ in ("stage_x", "stage_y", "stage_w", "stage_h"))
        ox_, oy_ = float(w.get("origin_x", -1)), float(w.get("origin_y", -1))
        ok = sw > 0 and sh > 0 and sx - 1 <= ox_ <= sx + sw + 1 and sy - 1 <= oy_ <= sy + sh + 1
        return ok, "the origin %.1f, %.1f pt lies %s the stage the send happened on (%.0f, %.0f, %.0f x %.0f pt); the origin came from %r, refused: %r (wanted inside: a key box from another arrangement is refused)" % (ox_, oy_, "inside" if ok else "OUTSIDE", sx, sy, sw, sh, w.get("origin_source"), w.get("origin_refused"))
    r.case("IP-sendwave-origin-in-stage", stage_case)
    def origin_case():
        src = w.get("origin_source")
        live = float(w.get("live_w", 0)) > 0 and float(w.get("live_h", 0)) > 0
        return src in ("key at fire", "passed") and live, "origin_source %r, the key's box %.0f x %.0f pt at %.0f, %.0f (wanted the key at fire or passed, and a box above 0: the corner is the last resort)" % (src, float(w.get("live_w", 0)), float(w.get("live_h", 0)), float(w.get("live_x", 0)), float(w.get("live_y", 0)))
    r.case("IP-sendwave-origin-is-the-key", origin_case)
    def turn_case():
        ms, at, sc = float(w.get("snapshot_ms", 0)), w.get("snapshot_at"), float(w.get("shot_scale", 0))
        ok = at == "fire" and ms <= 16.0
        if at == "fire" and ms > 16.0 and r.load() > led("PERF_LOAD_MAX"):
            return None, "the picture was taken in the send's turn in %.1f ms at scale %.1f; over 16 ms under load %.1f (over PERF_LOAD_MAX): NOT JUDGED" % (ms, sc, r.load())
        return ok, "the picture is taken at %r, in %.1f ms at %.1f px per point (wanted in the send's own turn and at most 16 ms)" % (at, ms, sc)
    r.case("IP-sendwave-picture-in-the-turn", turn_case)
    def rest_case():
        rl, rs, bs, rms = w.get("rest_layer"), float(w.get("rest_scale", 0)), float(w.get("band_scale", 0)), float(w.get("rest_ms", 0))
        ok = rl == "system snapshot" and rs >= 2.0 and 0 < bs <= 1.0 and rms <= 16.0
        return ok, "rest layer %r at %.1f px per point (%.1f ms), band bitmap at %.1f (wanted the system snapshot at device scale in at most 16 ms, and a band bitmap of half scale or less)" % (rl, rs, rms, bs)
    r.case("IP-sendwave-rest-layer", rest_case)
    def pace_case():
        rc, ms_total = float(w.get("reach", 0)), led("SENDWAVE_MS")
        wd = led("SENDWAVE_CYBER_BAND") * rc
        got = [float(w.get("front_at_ms_%d" % p, 0)) for p in (25, 50, 75, 100)]
        want = [sh * rc / (rc + 2.5 * wd) * ms_total for sh in (0.25, 0.5, 0.75, 1.0)]
        ok = all(g > 0 and wnt - 25 <= g <= wnt * 1.25 + 90 for g, wnt in zip(got, want)) and got[0] >= 100.0 and got == sorted(got)
        return ok, "the front stood at 25, 50, 75 and 100 %% of the reach at %s ms (an even pace wants %s ms, within 25 ms early or 25 %% and 90 ms late; the first not before 100 ms: never most of the way in the first two frames)" % ([round(g) for g in got], [round(x) for x in want])
    r.case("IP-sendwave-front-pace", pace_case)
    def laid_out_case():
        aw = float(w.get("area_w", 0))
        sizes = [float(w.get(k_, 0)) for k_ in ("glass_w", "host_w", "rest_container_w")]
        return aw > 0 and all(abs(x - aw) < 1.0 for x in sizes), "the glass is %.0f, its host %.0f and the rest container %.0f pt wide against the window's %.0f (wanted all equal: a zero-size layer draws no wave)" % (sizes[0], sizes[1], sizes[2], aw)
    r.case("IP-sendwave-glass-laid-out", laid_out_case)
    def scale_case():
        fs = float(w.get("frame_scale", 0))
        sw, sh = float(w.get("shot_w", 0)), float(w.get("shot_h", 0))
        ok = abs(sw - float(w.get("area_w", -1))) < 1.0 and abs(sh - float(w.get("area_h", -1))) < 1.0 and fs >= 0.99 and not w.get("picture_shrunk")
        return ok, "the picture is %.0f x %.0f pt at scale %.1f against the window %.0f x %.0f; the frame's scale at the call is %.3f, shrunk: %s (wanted the same size and a frame scale of 1)" % (sw, sh, float(w.get("shot_scale", 0)), float(w.get("area_w", 0)), float(w.get("area_h", 0)), fs, w.get("picture_shrunk"))
    r.case("IP-sendwave-picture-is-not-shrunk", scale_case)
    r.case("IP-sendwave-record-serves-reach", lambda: (float(w.get("reach", 0)) > 0 and float(w.get("area_w", 0)) > 0 and float(w.get("area_h", 0)) > 0,
           "the run's row serves reach %.0f pt and the picture's area %.0f x %.0f pt (wanted all three above 0)" % (float(w.get("reach", 0)), float(w.get("area_w", 0)), float(w.get("area_h", 0)))))
    frame_ms = float(os.environ.get("FRAME_MS", "16.7")) if False else None
    from_ledger = None
    def budget():
        ok = float(w.get("max_frame_ms", 0)) <= budget_ms() and int(w.get("dropped", 0)) == 0 and int(w.get("over_busy", 0)) == 0
        d = "the first wave after the warm-up: longest frame %.1f ms (budget %.1f), %s dropped, %s busy turns over the budget, %s frames, first frame %.0f ms after the key (picture %.0f ms), load %.1f" % (
            float(w.get("max_frame_ms", 0)), budget_ms(), w.get("dropped"), w.get("over_busy"), w.get("frames"), float(w.get("first_frame_ms", 0)), float(w.get("snapshot_ms", 0)), load)
        if not ok and load > led("PERF_LOAD_MAX"):
            return None, d + " (NOT JUDGED: the load is over PERF_LOAD_MAX %.0f, a frame that long proves nothing)" % led("PERF_LOAD_MAX")
        return ok, d
    r.case("IP-sendwave-budget", budget)
    def held(pct, row=1):
        """One held frame, measured against a rest picture taken RIGHT BEFORE it, with the glass away and the layout as it stands now (a layout the scenario itself shifted, as the
        131 pt of wave-m4, is then in both pictures and never read as the wave); the hairline is read where the app's own box says it stands at that moment."""
        r.ctl.click("iphone-sendwave.hold.off")
        r.wait_for(lambda: r.wave().get("state") != "running", True)
        r.clock.sleep(0.3)
        pre = r.shoot()
        y_now = hairline_y(r.ctl, row)
        r.moved = ("" if abs(tops(r.ctl)[1] - tops0[1]) < 1.0 else " | THE LAYOUT MOVED since the first picture: row tops %s to %s; %s" % (tops0, tops(r.ctl), what_moved(snap0, snapshot(r.ctl))))
        r.ctl.click("iphone-sendwave.hold.%d" % pct)
        r.ctl.click("iphone-sendwave.fire")
        r.wait_for(lambda: r.wave().get("state"), "running")
        r.clock.sleep(0.5)                                   # the glass is up and standing still
        shot = r.shoot()
        r.last_shot, r.last_pre, r.last_y = shot, pre, y_now
        return displacement(pre, shot, int(round(y_now * k)), k)
    d30, g30 = held(30)
    first_shot, first_pre = r.last_shot, r.last_pre
    moved30 = getattr(r, 'moved', '')
    origin_pt, reach_pt = (float(w.get("origin_x", 0)), float(w.get("origin_y", 0))), float(w.get("reach", 0))
    mx = band_shift(d30, g30, r.last_y, k, origin_pt, reach_pt, 30)
    shown_pct = 30
    # The picture is visible only AHEAD of the front (behind it the live screen shows): a row shows the bend where some of its columns lie just beyond the front. When the first row does not
    # (a layout that moved, a row too near the origin), the next rows and a later moment are tried; the line names the moment that read.
    for pct, extra_row in ((30, 2), (30, 3), (30, 4), (20, 1), (20, 2), (20, 3), (45, 1), (45, 2), (45, 3), (45, 4), (10, 1), (10, 2), (60, 1), (60, 2)):
        if mx >= BEND_MIN_PT:
            break
        dx, gx = held(pct, extra_row)
        got = band_shift(dx, gx, r.last_y, k, origin_pt, reach_pt, pct)
        if got > mx:
            mx, shown_pct = got, pct
    top = bend_max_pt(float(st.get("space_h", 874)) * 1.15)
    r.case("IP-sendwave-bend", lambda: (BEND_MIN_PT <= mx <= top, "held at %d %%: the most a hairline moves inside the band at the front is %.1f pt (the first row at y %.0f pt; wanted from %.0f pt up to %.0f: the push at the clamp's top, the slip and a margin; %d columns read)%s" % (shown_pct, mx, y_pt, BEND_MIN_PT, top, int(g30.sum()), moved30)))
    held30_shot = first_shot
    r.last_pre30 = first_pre
    def matches_design():
        """The app's held frame against the DESIGN's own maths (checks/sendwave_ref.py, copied from wave_ref.py, numbers from the ledger) rendered on the app's own rest picture at the same
        share of the run from the wave's own origin: the mean luma difference inside the band (1.5 bands either side of the front) stays under MATCH_MAX (0..255)."""
        import numpy as np
        import sendwave_ref as ref
        shot = held30_shot
        ox, oy = float(w.get("origin_x", 0)), float(w.get("origin_y", 0))
        h, wd_px = shot.shape
        P = ref.preset()
        rest_rgb = np.repeat((r.last_pre30.astype(float) / 255.0)[..., None], 3, axis=2)
        f, m = ref.frame(rest_rgb, 0.30, (ox, oy), (wd_px / k, h / k), False, P)
        ys, xs = np.mgrid[0:h, 0:wd_px]
        dist = np.hypot(xs / k - ox, ys / k - oy)
        mask = np.abs(dist - m["front"]) < 1.5 * P["band"] * m["reach"]
        diff = float(np.abs((f * np.array([0.299, 0.587, 0.114])).sum(-1) * 255 - shot)[mask].mean())
        return diff <= MATCH_MAX, "held at 30 %%: the app's frame against the design's maths on its own rest picture (origin %.0f, %.0f pt, front %.0f pt): mean difference %.1f in the band (wanted at most %.0f)" % (ox, oy, m["front"], diff, MATCH_MAX)
    r.case("IP-sendwave-matches-design", matches_design)
    def ahead_sharp():
        """Ahead of the front the screen is as sharp as the live one: in the held frame at 30 %, at most 0.05 % of the pixels more than 2.6 bands beyond the front differ from the rest picture (the live screen) by more than 20 levels: a soft picture puts its edges there."""
        import numpy as np
        shot, pre = first_shot.astype(float), first_pre.astype(float)
        h, wpx = shot.shape
        ox, oy, rc = float(w.get("origin_x", 0)), float(w.get("origin_y", 0)), float(w.get("reach", 0))
        wd = led("SENDWAVE_CYBER_BAND") * rc
        front = 0.30 * (rc + 2.5 * wd)
        ys, xs = np.mgrid[0:h, 0:wpx]
        dist = np.hypot(xs / k - ox, ys / k - oy)
        mask = dist > front + 2.6 * wd
        if not mask.any():
            return None, "no pixel lies ahead of the front at 30 %"
        ad = np.abs(shot - pre)[mask]
        share = float((ad > 20).mean())
        return share <= 0.0005, "ahead of the front (%d pixels) %.3f %% of the pixels differ from the live screen by more than 20 levels, %.2f on average (wanted at most 0.05 %%: text edges as sharp as the live screen's)" % (int(mask.sum()), 100 * share, float(ad.mean()))
    r.case("IP-sendwave-ahead-is-sharp", ahead_sharp)
    def band_smooth():
        """The band is read smoothly: in the held frame at 30 %, inside the band (one band either side of the front) count the PLATEAUS (a run of equal values, between two jumps of more than
        6 levels, as long as one texel of the band's bitmap up to three: device pixels per point over the bitmap's scale) in the frame and, for the same pixels, in the design's own frame (checks/sendwave_ref.py on the live screen taken just
        before, at full resolution). Displacing content moves its plateaus about and keeps their number; an upscale without smoothing builds the band of square blocks and makes many more (a blob with stepped
        edges at the key, stripes in bent text). Wanted: at most 1.35 times the live screen's count plus 20."""
        import numpy as np
        shot, pre = first_shot.astype(float), first_pre.astype(float)
        h, wpx = shot.shape
        ox, oy, rc = float(w.get("origin_x", 0)), float(w.get("origin_y", 0)), float(w.get("reach", 0))
        wd = led("SENDWAVE_CYBER_BAND") * rc
        front = 0.30 * (rc + 2.5 * wd)
        ys, xs = np.mgrid[0:h, 0:wpx]
        band = np.abs(np.hypot(xs / k - ox, ys / k - oy) - front) < wd
        texel = max(2, int(round(k / (float(w.get("band_scale", 0.5)) or 0.5))))
        def plateaus(img):
            big, n, jumps = np.abs(np.diff(img, axis=1)) > 6, 0, 0
            for y in np.flatnonzero(band.any(axis=1)):
                idx = np.flatnonzero(big[y])
                jumps += int(band[y, idx].sum())
                if len(idx) > 1:
                    ln = np.diff(idx)
                    st = idx[:-1][(ln >= texel) & (ln <= 3 * texel)]
                    n += int(band[y, st + 1].sum())
            return n, jumps
        import sendwave_ref as ref
        rest_rgb = np.repeat((pre / 255.0)[..., None], 3, axis=2)
        f, _m = ref.frame(rest_rgb, 0.30, (ox, oy), (wpx / k, h / k), False, ref.preset())
        smooth_ref = (f * np.array([0.299, 0.587, 0.114])).sum(-1) * 255          # the design's own frame, drawn at full resolution: the band's dots and light are in it, no texel is
        n_pre, j_pre = plateaus(smooth_ref)
        n_shot, _j = plateaus(shot)
        if j_pre < 400:
            return None, "only %d jumps of more than 6 levels in the band of the design's frame at 30 %% (wanted 400): NOT JUDGED" % j_pre
        return n_shot <= 1.35 * n_pre + 20, "inside the band at 30 %% the frame holds %d plateaus %d to %d pixels long (one texel of the band's bitmap, at %.1f px per point and a bitmap at %.1f, up to three), the design's own full resolution frame %d over the same pixels (wanted at most %.0f)" % (n_shot, texel, 3 * texel, k, float(w.get("band_scale", 0.5)), n_pre, 1.35 * n_pre + 20)
    r.case("IP-sendwave-band-smooth", band_smooth)
    # The opened Duo (pane "iphone-duo", the blue form): the picture is the whole window, so BOTH halves bend. Measured on the most line-like rows of each half against the rest picture taken just before.
    def duo_halves():
        import numpy as np
        wrow = r.wave()
        origin_pt, reach_pt = (float(wrow.get("origin_x", 0)), float(wrow.get("origin_y", 0))), float(wrow.get("reach", 0))
        r.ctl.click("iphone-sendwave.hold.off")
        r.wait_for(lambda: r.wave().get("state") != "running", True)
        r.clock.sleep(0.3)
        pre = r.shoot()
        W = pre.shape[1]
        best_by = {"left": 0.0, "right": 0.0}
        for pct in (30, 20, 45, 10, 60):
            r.ctl.click("iphone-sendwave.hold.%d" % pct)
            r.ctl.click("iphone-sendwave.fire-duo")
            r.wait_for(lambda: r.wave().get("state"), "running")
            r.clock.sleep(0.5)
            shot = r.shoot()
            r.ctl.click("iphone-sendwave.hold.off")
            r.wait_for(lambda: r.wave().get("state") != "running", True)
            for name, lo, hi in (("left", 0, W // 2), ("right", W // 2, W)):
                for row in (1, 2, 3, 4):
                    y_row = hairline_y(r.ctl, row)
                    d, g = displacement(pre, shot, int(round(y_row * k)), k)
                    best_by[name] = max(best_by[name], band_shift(d, g, y_row, k, origin_pt, reach_pt, pct, lo, hi))
            if all(v >= BEND_MIN_PT for v in best_by.values()):
                break
        out = [("left", best_by["left"]), ("right", best_by["right"])]
        return out
    dh = duo_halves()
    r.case("IP-sendwave-duo-both-halves", lambda: (all(BEND_MIN_PT <= v <= top for _, v in dh), "pane iphone-duo held at 30, 20, 45, 10 and 60 %% in turn: the most a line moves inside the band is %s (wanted %.0f to %.0f pt on each half)" % (", ".join("%s %.1f pt" % x for x in dh), BEND_MIN_PT, top)))
    # THE REVEAL is a pulse: at 55 % a hairline moves only inside the band at the front, and by zero (under 1 pt) BEHIND it (where the live screen shows) and AHEAD of it (the picture at rest).
    # Read per column against its distance from the origin the record serves; a row is tried until one has columns in the band.
    def band_geometry():
        ox, oy, rc = float(w.get("origin_x", 0)), float(w.get("origin_y", 0)), float(w.get("reach", 0))
        return ox, oy, led("SENDWAVE_CYBER_BAND") * rc, rc
    ox, oy, wd, rc = band_geometry()
    tried, band_max, behind_max, ahead_max = [], 0.0, 0.0, 0.0
    import numpy as np
    seen_behind = seen_ahead = False
    for pct, row in ((30, 1), (30, 2), (30, 3), (45, 1), (45, 2), (45, 3), (45, 4), (60, 1), (60, 2), (60, 3), (60, 4), (20, 3), (20, 4), (70, 1), (70, 2)):
        front = (pct / 100.0) * (rc + 2.5 * wd)
        d55, g55 = held(pct, row)
        sm = smooth_abs(d55, g55)
        xs = np.arange(len(d55)) / k
        dist = np.hypot(xs - ox, r.last_y - oy)
        inband, behind, ahead = g55 & (abs(dist - front) < 1.5 * wd), g55 & (dist < front - 2.6 * wd), g55 & (dist > front + 2.6 * wd)
        bm = float(sm[inband].max()) if inband.any() else 0.0
        hm = float(sm[behind].max()) if behind.any() else 0.0
        am = float(sm[ahead].max()) if ahead.any() else 0.0
        tried.append((pct, row, round(bm, 1), round(hm, 1), round(am, 1), int(inband.sum()), int(behind.sum()), int(ahead.sum())))
        band_max, behind_max, ahead_max = max(band_max, bm), max(behind_max, hm), max(ahead_max, am)
        seen_behind, seen_ahead = seen_behind or bool(behind.any()), seen_ahead or bool(ahead.any())
        if band_max >= RING_MIN_PT and seen_behind and seen_ahead:
            break
    last_row = tried[-1][1]
    ok_pulse = band_max >= RING_MIN_PT and behind_max < 1.0 and ahead_max < 1.0 and band_max <= top
    r.case("IP-sendwave-pulse-only", lambda: (ok_pulse, "held at 55 %%: a hairline moves %.1f pt in the band, %.1f pt behind the front and %.1f pt ahead of it (wanted at least %.0f in the band and under 1 pt on both sides; held (percent, row, band, behind, ahead, columns): %s)" % (band_max, behind_max, ahead_max, RING_MIN_PT, tried)))
    served = float(w.get("max_shift_behind_front_pt", 99))
    r.case("IP-sendwave-record-shift-behind", lambda: (served < 1.0 and abs(served - behind_max) < 1.0 and float(w.get("band_width_pt", 0)) > 0, "the record serves max_shift_behind_front_pt %.1f and band_width_pt %.0f pt; the device's picture read %.1f pt behind the front (wanted the two to agree, under 1 pt)" % (served, float(w.get("band_width_pt", 0)), behind_max)))
    r.ctl.click("iphone-sendwave.hold.off")
    r.wait_for(lambda: r.wave().get("state"), "done")
    r.clock.sleep(0.3)
    after = r.shoot()
    da, ga = displacement(r.last_pre, after, int(round(r.last_y * k)), k)       # against the rest picture of the last held run, at the line's own box then; the layout shift the scenario caused is in both
    ma = float(abs(da).max()) if ga.any() else 0.0
    shift_now = hairline_y(r.ctl, last_row) - r.last_y
    shown = bool((r.ctl.rows("iphone-sendwave.state") or [{}])[0].get("glass_shown"))
    r.ctl.click("iphone-sendwave.hold.off")
    r.ctl.click("iphone-sendwave.fire")
    r.wait_for(lambda: r.wave().get("state"), "running")
    second = r.wave() if r.wait_for(lambda: r.wave().get("state"), "done") else {}
    def first_run():
        f1, f2 = float(first.get("front_at_ms_25", 0)), float(second.get("front_at_ms_25", 0))
        frame = float(first.get("nominal_frame_ms", 0)) or 16.7
        reh = (r.ctl.rows("iphone-sendwave.state") or [{}])[0].get("rehearsed")
        return f1 > 0 and f2 > 0 and abs(f1 - f2) <= frame and bool(reh), "the first run's front stood at a quarter of the reach after %.1f ms, the second run's after %.1f ms (a difference of %.1f ms; wanted at most one frame, %.1f ms; the rehearsal done: %s)" % (f1, f2, f1 - f2, frame, reh)
    r.case("IP-sendwave-first-run-as-fast", first_run)
    def first_frame():
        ff, bm, fl = float(first.get("first_frame_ms", 0)), float(first.get("begin_ms", -1)), float(first.get("flush_ms", -1))
        if ff > 50.0 and r.load() > led("PERF_LOAD_MAX"):
            return None, "the first frame came %.0f ms after the call; over 50 ms under load %.1f (over PERF_LOAD_MAX): NOT JUDGED" % (ff, r.load())
        return 0 < ff <= 50.0 and bm >= 0 and fl >= 0, "the wave's first display frame came %.1f ms after the call (wanted at most 50 ms on a quiet machine); begin took %.1f ms of it, the commit %.1f ms; the wave started at %r" % (ff, bm, fl, first.get("started_at"))
    r.case("IP-sendwave-first-frame-in-the-turn", first_frame)
    def hole_margin():
        wd_ = float(first.get("band_width_pt", 0)); rc_ = float(first.get("reach", 0))
        lo, hi = float(first.get("hole_minus_front_min_pt", 0)), float(first.get("hole_minus_front_max_pt", 0))
        frame_pt = (rc_ + 2.5 * wd_) / (led("SENDWAVE_MS") / 16.7)
        ok = wd_ > 0 and lo - 2 * frame_pt >= 0.0 and hi + 2 * frame_pt <= 1.5 * wd_
        return ok, "the rest layer's hole edge stood %.1f to %.1f pt ahead of the band's front over the run; a display frame is %.1f pt of travel, so two frames early or late it stands %.1f to %.1f pt ahead (wanted from 0 to 1.5 bands = %.1f pt: under the part of the band whose own picture is fully opaque)" % (lo, hi, frame_pt, lo - 2 * frame_pt, hi + 2 * frame_pt, 1.5 * wd_)
    r.case("IP-sendwave-hole-under-the-opaque-band", hole_margin)
    def rehearsal_cost():
        row_ = (r.ctl.rows("iphone-sendwave.state") or [{}])[0]
        frame = float(first.get("nominal_frame_ms", 0)) or 16.7
        turn, total, at = float(row_.get("rehearse_max_turn_ms", 0)), float(row_.get("rehearse_ms", 0)), float(row_.get("rehearse_at_ms", 0))
        steps = [float(x) for x in row_.get("rehearse_step_ms", [])]
        return turn <= frame and total > 0 and at > 0 and len(steps) >= 5 and max(steps) <= frame, "the rehearsal took %.1f ms on the main thread in all, %.1f ms in its longest single turn (wanted at most one frame, %.1f ms), in %d steps %s, and began %.0f ms after the pane appeared (wanted above 0: not in the appearing's own turn; wanted five steps)" % (total, turn, frame, len(steps), [round(x, 1) for x in steps], at)
    r.case("IP-sendwave-rehearsal-in-a-frame", rehearsal_cost)
    r.case("IP-sendwave-fire-without-prime", lambda: (first.get("state") == "done" and first.get("started_at") == "fire", "a send with no prime before it started its wave at %r and the wave ran to state %r (wanted \"fire\" and done: the Mac and older callers keep their path)" % (first.get("started_at"), first.get("state"))))
    pf = {}
    def prime_then_fire():
        r.ctl.click("iphone-sendwave.hold.off")
        r.ctl.click("iphone-sendwave.prime")
        a_ = r.wait_for(lambda: r.wave().get("state"), "running") and r.wave()
        r.ctl.click("iphone-sendwave.fire")
        r.wait_for(lambda: r.wave().get("state"), "done")
        b_ = r.wave(); pf.update(b_)
        ok = bool(a_) and a_.get("run") == b_.get("run") and b_.get("started_at") == "prime" and float(b_.get("fire_after_start_ms", 0)) > 0 and b_.get("state") == "done" and not b_.get("reason")
        return ok, "a prime then a fire: run %s then %s (wanted one run), started at %r (wanted \"prime\"), the fire came %.0f ms after the start (wanted above 0), state %r, reason %r (wanted done and empty: one wave, one clock)" % (a_.get("run") if a_ else None, b_.get("run"), b_.get("started_at"), float(b_.get("fire_after_start_ms", 0)), b_.get("state"), b_.get("reason"))
    r.case("IP-sendwave-prime-then-fire", prime_then_fire)
    def press_first():
        ms = float(pf.get("press_to_first_frame_ms", 0)); ff = float(pf.get("first_frame_ms", 0))
        if ms > 50.0 and r.load() > led("PERF_LOAD_MAX"):
            return None, "the press's begin took %.1f ms; over 50 ms under load %.1f (over PERF_LOAD_MAX): NOT JUDGED" % (ms, r.load())
        return 0 < ms <= 50.0, "from the press to the glass committed %.1f ms (wanted at most 50 ms on a quiet machine); the first display frame came %.1f ms after the press" % (ms, ff)
    r.case("IP-sendwave-press-to-first-frame", press_first)
    def first_centre():
        cx, cy = float(pf.get("first_frame_centre_x", -1)), float(pf.get("first_frame_centre_y", -1))
        lx, ly, lw, lh = (float(pf.get(k_, 0)) for k_ in ("live_x", "live_y", "live_w", "live_h"))
        kx, ky = lx + lw - lh / 2.0, ly + lh / 2.0
        hw, hh, aw, ah = (float(pf.get(k_, 0)) for k_ in ("first_frame_host_w", "first_frame_host_h", "area_w", "area_h"))
        cx, cy = cx + float(pf.get("first_frame_content_x", 0)), cy + float(pf.get("first_frame_content_y", 0))       # where the ring is DRAWN: the shader's centre plus the content's own place on the screen
        ok = lw > 0 and abs(cx - kx) <= 4.0 and abs(cy - ky) <= 4.0 and aw > 0 and abs(hw - aw) <= 1.0 and abs(hh - ah) <= 1.0
        return ok, "the first frame's ring is drawn at %.1f, %.1f pt (the shader's centre plus the content box's origin, %.1f, %.1f), the pressed key's own centre %.1f, %.1f (wanted within 4 pt on both); the host view at the first commit is %.0f x %.0f pt against the window's %.0f x %.0f (wanted equal)" % (cx, cy, float(pf.get("first_frame_content_x", 0)), float(pf.get("first_frame_content_y", 0)), kx, ky, hw, hh, aw, ah)
    r.case("IP-sendwave-first-frame-centred-on-the-key", first_centre)
    def content_with_keyboard():
        kb = float(pf.get("keyboard_height", 0))
        if kb < 100.0:
            return None, "the keyboard was down at the first frame (%.0f pt): this case is judged only with the keyboard UP (the content box shifts by half its height); raise the keyboard (focus a field) and run again" % kb
        cx_, cy_, cw_, ch_ = (float(pf.get("first_frame_content_%s" % k_, 99999)) for k_ in ("x", "y", "w", "h"))
        aw, ah = float(pf.get("area_w", 0)), float(pf.get("area_h", 0))
        ok = abs(cx_) <= 1.0 and abs(cy_) <= 1.0 and abs(cw_ - aw) <= 1.0 and abs(ch_ - ah) <= 1.0
        return ok, "with the keyboard up (%.0f pt) the drawn content's box is at %.1f, %.1f and %.0f x %.0f pt (wanted 0, 0 and the window's %.0f x %.0f: the content does not follow the keyboard)" % (kb, cx_, cy_, cw_, ch_, aw, ah)
    r.case("IP-sendwave-content-box-with-keyboard", content_with_keyboard)
    def ring_in_key():
        rx, ry = float(pf.get("first_ring_x", -1)), float(pf.get("first_ring_y", -1))
        lx, ly, lw, lh = (float(pf.get(k_, 0)) for k_ in ("live_x", "live_y", "live_w", "live_h"))
        ok = lw > 0 and lx <= rx <= lx + lw and ly <= ry <= ly + lh
        return ok, "the first frame's ring is drawn at %.1f, %.1f pt in screen points; the key's box is %.0f, %.0f, %.0f x %.0f (wanted the ring's centre inside it)" % (rx, ry, lx, ly, lw, lh)
    r.case("IP-sendwave-ring-inside-the-key-box", ring_in_key)
    def prime_no_fire():
        r.ctl.click("iphone-sendwave.prime")
        r.wait_for(lambda: r.wave().get("state"), "running")
        end = r.wait_for(lambda: r.wave().get("state") != "running", True)
        b_ = r.wave()
        ok = end is True and b_.get("state") == "interrupted" and b_.get("reason") == "no send" and float(b_.get("elapsed_ms", 9e9)) <= 500.0
        return ok, "a press that sent nothing: the wave's state %r, reason %r, ran %.0f ms (wanted interrupted, \"no send\", at most 500 ms: no wave left running)" % (b_.get("state"), b_.get("reason"), float(b_.get("elapsed_ms", -1)))
    r.case("IP-sendwave-prime-no-fire", prime_no_fire)
    def travel_after_work():
        r.ctl.click("iphone-sendwave.hold.off")
        r.ctl.click("iphone-sendwave.prime-work-fire")
        r.wait_for(lambda: r.wave().get("state"), "done")
        b_ = r.wave()
        nominal = float(b_.get("nominal_frame_ms", 0)) or 16.7
        frames, gap, waited = int(b_.get("frames", 0)), float(b_.get("max_frame_ms", 9e9)), float(b_.get("travel_started_after_press_ms", 0))
        ok_frames = frames >= 25 and waited >= 250.0 and b_.get("started_at") == "prime"
        ok_gap = gap <= 2 * nominal
        if ok_frames and not ok_gap and r.load() > led("PERF_LOAD_MAX"):
            return None, "the travel drew %d frames, longest gap %.1f ms (over 2 frames of %.1f) under load %.1f (over PERF_LOAD_MAX): NOT JUDGED" % (frames, gap, nominal, r.load())
        return ok_frames and ok_gap, "with a send's work of 300 ms between the press and the send, the first frame waited %.0f ms and the travel then drew %d frames (wanted at least 25) with a longest gap of %.1f ms (wanted at most 2 nominal frames, %.1f ms); started at %r" % (waited, frames, gap, 2 * nominal, b_.get("started_at"))
    r.case("IP-sendwave-travel-after-the-work", travel_after_work)
    r.case("IP-sendwave-rest", lambda: (ma < 1.0 and abs(shift_now) < 1.0 and not shown, "after the run the hairline is %.1f pt from where it stood before the last held run, and its box moved %.1f pt in between (wanted under 1 pt each; the scenario's own layout shift since the first picture was %.1f pt); glass still shown: %s (wanted no)%s" % (ma, shift_now, hairline_y(r.ctl, 1) - y_pt, shown, ("" if abs(tops(r.ctl)[1] - tops0[1]) < 1.0 else " | THE LAYOUT MOVED since the first picture: row tops %s to %s; %s" % (tops0, tops(r.ctl), what_moved(snap0, snapshot(r.ctl)))))))


def budget_ms():
    """FRAME_MS, the wave's own meter budget (docs/CONSTANTS.md), read here: no number typed."""
    for line in open(os.path.join(ROOT, "docs", "CONSTANTS.md"), encoding="utf-8"):
        m = re.match(r"\|\s*FRAME_MS\s*\|\s*([0-9.]+)", line)
        if m:
            return float(m.group(1))
    raise RuntimeError("FRAME_MS not found in docs/CONSTANTS.md")


def judge(ctl, clock, shoot, folder=FOLDER, load=None):
    r = Run(ctl, clock, shoot, load)
    source_cases(r, folder)
    if ctl is None:
        r.cases.append(("IP-sendwave-driven", "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh (WHOOSH_SOCKET_DIR)"))
        return r.cases
    try:
        driven_cases(r)
    except Exception as e:
        r.cases.append(("IP-sendwave-driven", "NOT JUDGED", "%s: %s (a door or row the app does not serve: this part's code is not in the build)" % (type(e).__name__, e)))
    return r.cases


def report(cases):
    f = sum(1 for c in cases if c[1] == "FAIL")
    u = sum(1 for c in cases if c[1] == "NOT JUDGED")
    for cid, v, d in cases:
        print("%-34s %-10s %s" % (cid, v, d))
    print("%d checks, %d failed, %d not judged" % (len(cases), f, u))
    return 1 if f or u else 0


# ---------------------------------------------------------------- the selftest: a stand-in phone drawing the reference field (wave_ref.py maths) on a synthetic hairline
class FakeClock:
    t = 1000.0

    def now(self):
        return self.t

    def sleep(self, d):
        self.t += d


class StandIn:
    W, H, K = 402.0, 874.0, 2.0
    HAIR_PT = [201.0, 282.0, 363.0, 444.0, 525.0]
    ORIGIN = (366.0, 810.0)                        # the foot key's centre

    def __init__(self, mut):
        self.mut, self.hold, self.state, self.runs, self.warm, self.rehearsed = set(mut), None, "idle", 0, False, False
        self.work_ran = False
        self.run_id, self.primed, self.primed_at, self.started_at, self.fire_after, self.reason, self.clock = 0, False, 0.0, "fire", 0.0, "", None

    def has(self, m):
        return m in self.mut

    _rest = None
    TEXTURE = True                  # strokes one pixel wide in the blocks (the phone check's band-smooth reads them); the Mac's bend selftest draws plain blocks, as before
    BLOCKS = 250                    # the synthetic screen's text blocks (the Mac's bend selftest draws none: a plain page with hairlines)

    def layout_shift_pt(self):
        return 131.0 if self.has("layout-shift") and self.runs > 0 else 0.0

    def front_ms(self):
        """When the front first stands at 25, 50, 75 and 100 % of the reach: an even pace, or (the broken copy) the earlier ease-out quad."""
        reach = 889.0
        travel = reach + 2.5 * 0.085 * reach
        out = []
        late = 186.0 if (self.has("not-rehearsed") and self.runs <= 1) else 0.0
        for sh in (0.25, 0.5, 0.75, 1.0):
            t = sh * reach / travel
            if self.has("front-too-fast"):
                t = 1 - math.sqrt(max(0.0, 1 - t))
            out.append(t * 720.0 + (late if sh <= 0.5 else 0.0))
        return out

    def rest(self):
        """A synthetic screen: a grey page, a hairline every 81 pt, and blocks of 'text' (fixed seed), as an RGB float image at 2 px per point."""
        import numpy as np
        if StandIn._rest is None:
            rng = np.random.RandomState(7)
            img = np.full((int(self.H * self.K), int(self.W * self.K), 3), 0.96)
            for hy in self.HAIR_PT:
                img[int(hy * self.K), :, :] = 0.16
            for _ in range(StandIn.BLOCKS):
                y, x = rng.randint(40, int(self.H * self.K) - 40), rng.randint(20, int(self.W * self.K) - 120)
                ww = rng.randint(30, 100)
                img[y:y + 8, x:x + ww, :] = 0.25
                if StandIn.TEXTURE:
                    img[y:y + 8, x:x + ww:2, :] = 0.55          # detail: strokes one pixel wide, as text has
            StandIn._rest = img
        sh = int(self.layout_shift_pt() * self.K)
        return np.roll(StandIn._rest, sh, axis=0) if sh else StandIn._rest

    def params(self):
        """The preset `cyber` (the ledger's numbers) as the mutants break it, and the origin the app draws from."""
        import sendwave_ref as ref
        P = ref.preset()
        origin = self.ORIGIN
        if self.has("tint-only"):
            P.update(amp=(0, 0, 0), bulge=0.0, ring=0.0, slices=0.0)
        if self.has("amplitude-6"):
            P.update(amp=(0, 6, 6), bulge=0.0, ring=0.0, slices=0.0)
        if self.has("shift-behind"):
            P["behind_shift"] = 45.0
            P["picture_behind"] = True            # the old picture stays visible inside the ring AND displaced (wave-w4 faults 1 and 2)
        if self.has("field-3x"):
            P.update(amp=tuple(3 * v for v in P["amp"]), bulge=P["bulge"] * 3)
        if self.has("amp-2x"):
            P["amp"] = tuple(2 * v for v in P["amp"])
        if self.has("band-2x"):
            P["band"] = P["band"] * 2
        if self.has("origin-moved"):
            origin = (origin[0] - 40, origin[1])
        return P, origin

    def draw(self, t):
        """The picture of the app at share t of its run: the reference maths (wave_ref.py) on the synthetic screen, luma 0..255."""
        import numpy as np
        import sendwave_ref as ref
        P, origin = self.params()
        if t <= 0.0:
            f = self.rest()
        else:
            f, _m = ref.frame(self.rest(), t, origin, (self.W, self.H), False, P)
        out = (f * np.array([0.299, 0.587, 0.114])).sum(-1) * 255
        if self.has("rest-bitmap") and t > 0:
            soft = (out + np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) / 5.0     # the upscaled small bitmap: text edges soft ahead of the front
            ox, oy = self.ORIGIN
            ys, xs = np.mgrid[0:out.shape[0], 0:out.shape[1]]
            reach = max(math.hypot(cx - ox, cy - oy) for cx in (0, self.W) for cy in (0, self.H))
            front = t * (reach + 2.5 * 0.085 * reach)
            out = np.where(np.hypot(xs / self.K - ox, ys / self.K - oy) > front + 2.6 * 0.085 * reach, soft, out)
        if self.has("blocky") and t > 0:
            ox, oy = self.ORIGIN
            reach = max(math.hypot(cx - ox, cy - oy) for cx in (0, self.W) for cy in (0, self.H))
            front = t * (reach + 2.5 * 0.085 * reach)
            ys, xs = np.mgrid[0:out.shape[0], 0:out.shape[1]]
            band = np.abs(np.hypot(xs / self.K - ox, ys / self.K - oy) - front) < 0.085 * reach
            blk = np.repeat(np.repeat(out[::4, ::4], 4, 0), 4, 1)[:out.shape[0], :out.shape[1]]
            out = np.where(band, blk, out)
        if self.has("duo-one-half") and t > 0:
            rest = (self.rest() * np.array([0.299, 0.587, 0.114])).sum(-1) * 255
            out[:, out.shape[1] // 2:] = rest[:, out.shape[1] // 2:]          # only the leading half is drawn: the far half stays still
        return out

    # the socket
    def click(self, ax):
        if ax.startswith("iphone-sendwave.hold."):
            tail = ax.rsplit(".", 1)[1]
            self.hold = None if tail == "off" else int(tail) / 100.0
            if tail == "off" and self.state == "running":
                self.state = "done"
        elif ax == "iphone-sendwave.fire-duo":
            self.runs += 1
            self.state = "idle" if self.has("never-runs") else ("running" if self.hold is not None else "done")
        elif ax == "iphone-sendwave.warm":
            self.warm = not self.has("not-warmed")
            self.rehearsed = self.warm and not self.has("not-rehearsed")
        elif ax == "iphone-sendwave.prime":
            self.runs += 1; self.run_id += 1; self.state = "running"; self.primed = True; self.primed_at = self.clock.now() if self.clock else 0.0
            self.started_at, self.fire_after, self.reason = "prime", 0.0, ""
        elif ax == "iphone-sendwave.prime-work-fire":
            self.runs += 1; self.run_id += 1; self.state = "done"; self.started_at, self.fire_after, self.reason, self.primed, self.work_ran = "prime", 300.0, "", False, True
        elif ax == "iphone-sendwave.fire":
            if self.primed and not self.has("prime-restarts"):
                self.primed, self.fire_after = False, 120.0
                self.state = "running" if self.hold is not None else "done"
            else:
                self.runs += 1; self.run_id += 1; self.primed = False; self.started_at, self.fire_after, self.reason = "fire", 0.0, ""
                self.state = "idle" if (self.has("never-runs") or (self.has("fire-needs-prime") and self.runs <= 1)) else ("running" if self.hold is not None else "done")
        return {"ok": True}

    def rows(self, ax):
        if ax == "iphone-inbox.banner":
            return [{"text": "Provanta RFP needs a new sign-in", "shown": True}] if self.layout_shift_pt() else []
        if ax == "iphone-sendwave.state":
            return [{"warm": self.warm, "glass_ready": self.warm, "rehearsed": self.rehearsed, "rehearse_ms": 12.0 if self.has("rehearse-at-appearing") is False else 52.0, "rehearse_max_turn_ms": 52.0 if self.has("rehearse-at-appearing") else 6.0, "rehearse_step_ms": [52.0] if self.has("rehearse-at-appearing") else [3.0, 2.0, 6.0, 4.0, 1.0], "rehearse_at_ms": 0.0 if self.has("rehearse-at-appearing") else 420.0, "glass_shown": bool(self.has("glass-stays") and self.state == "done" and self.runs)}]
        if ax == FRAME:
            return [{"space_w": self.W, "space_h": self.H, "scale": 1.0, "input_space": ""}]
        if ax == REGION:
            if self.primed and self.clock and self.clock.now() - self.primed_at > 0.4 and not self.has("prime-lingers"):
                self.state, self.reason, self.primed = "interrupted", "no send", False
            if self.state == "idle" and self.runs == 0:
                return []
            frame = 435.0 if (self.has("not-warmed") and not self.warm) else (40.0 if self.has("frames-heavy") else 8.3)
            row = {"pane": PANE, "state": self.state, "kind": "send", "windows": 1, "snapshot_ms": 22.0 if self.has("picture-slow") else 9.0, "max_frame_ms": 300.0 if (self.has("clock-from-prime") and self.work_ran) else frame, "dropped": 1 if frame > 20 else 0, "over_busy": 1 if frame > 20 else 0,
                     "frames": 9 if (self.has("clock-from-prime") and self.work_ran) else 43, "travel_started_after_press_ms": 0.0 if (self.has("clock-from-prime") or not self.work_ran) else 310.0, "first_frame_ms": 241.0 if self.has("first-frame-late") else 17.0, "begin_ms": 14.0, "hole_minus_front_min_pt": -7.6 if self.has("hole-late") else 56.7, "hole_minus_front_max_pt": -7.6 if self.has("hole-late") else 56.7, "flush_ms": 3.0, "run": self.run_id, "started_at": self.started_at, "press_to_first_frame_ms": 120.0 if self.has("press-slow") else 30.0, "fire_after_start_ms": self.fire_after, "reason": self.reason, "elapsed_ms": 420.0 if self.reason == "no send" else 700.0, "origin_refused_box": [0.0, 0.0, 0.0, 0.0], **({} if self.has("record-no-reach") else {"reach": 889.0, "area_w": self.W, "area_h": self.H}), "origin_source": "corner" if self.has("origin-corner") else "key at fire", "glass_w": self.W, "host_w": 0.0 if self.has("host-zero") else self.W, "rest_container_w": self.W, **({"front_at_ms_%d" % p_: v_ for p_, v_ in zip((25, 50, 75, 100), self.front_ms())}), "rest_layer": "bitmap" if self.has("rest-bitmap") else "system snapshot", "rest_scale": 2.0 if self.has("rest-bitmap") else 3.0, "band_scale": 0.5, "rest_ms": 3.0, "origin_x": 900.7 if self.has("origin-outside-stage") else self.ORIGIN[0], "origin_y": self.ORIGIN[1], "max_shift_behind_front_pt": 0.0, "band_width_pt": 0.085 * 889.0, "overlay_removed_at_ms": 720.0, "snapshot_at": "begin" if self.has("picture-late") else "fire", "live_x": 338.0, "live_y": 782.0, "first_frame_centre_x": 900.7 if self.has("origin-outside-stage") else self.ORIGIN[0], "first_frame_centre_y": self.ORIGIN[1] - 144.0 if self.has("first-frame-off-key") else self.ORIGIN[1], "first_frame_host_w": self.W / 2 if self.has("first-frame-host-half") else self.W, "first_frame_host_h": self.H, "keyboard_height": 300.0, "first_tick_target_ms": 20.0, "first_ring_x": (900.7 if self.has("origin-outside-stage") else self.ORIGIN[0]) + 0.0, "first_ring_y": self.ORIGIN[1] - (150.0 if self.has("content-avoids-keyboard") else 0.0) - (144.0 if self.has("first-frame-off-key") else 0.0), "first_frame_content_x": 0.0, "first_frame_content_y": -150.0 if self.has("content-avoids-keyboard") else 0.0, "first_frame_content_w": self.W, "first_frame_content_h": self.H, "live_w": 0.0 if self.has("origin-corner") else 56.0, "live_h": 0.0 if self.has("origin-corner") else 56.0, "frame_scale": 0.64 if self.has("picture-shrunk") else 1.0, "picture_shrunk": self.has("picture-shrunk"), "shot_w": self.W, "shot_h": self.H, "shot_scale": 2.0, "stage_x": 0.0, "stage_y": 0.0, "stage_w": self.W, "stage_h": self.H, "latest": True, "started_ago_ms": 150.0}
            stale = {"pane": "iphone-duo", "state": "done", "latest": False, "started_ago_ms": 60000.0}
            return [stale, {**row, "latest": False}] if self.has("rows-stale-first") else [row, stale]

        raise RuntimeError("not modelled: " + ax)

    def measure(self, ax):
        m = re.match(r"iphone-inbox\.list\.row\.(\d+)\.card", ax)
        if not m:
            raise RuntimeError("not modelled: " + ax)
        return {"frame": {"x": 0.0, "y": self.HAIR_PT[int(m.group(1))] + self.layout_shift_pt(), "w": self.W, "h": 80.0}}

    def shoot(self):
        if self.state == "running" and self.hold is not None:
            return self.draw(self.hold)
        if self.state == "done" and self.has("glass-stays") and self.runs:
            return self.draw(0.30)
        return self.draw(0.0)                         # a finished run draws nothing: the rest picture


def standin_run(mut=(), folder=FOLDER):
    phone = StandIn(mut)
    clock = FakeClock()
    phone.clock = clock
    out = {}
    for cid, verdict, _d in judge(phone, clock, phone.shoot, folder, load=lambda: 1.0):      # a quiet Mac: the stand-in's budget verdict never depends on this machine's load
        out.setdefault(cid, []).append(verdict)
    return out


SRC_MUTANTS = {
    "src-no-cyber-fn": ("SendWavePhoneStage.swift", "SendWaveShader.cyber(", "SendWaveShader.make("),
    "src-hit-testing": ("SendWavePhoneStage.swift", "override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? { nil }", "override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? { super.hitTest(point, with: event) }"),
    "src-number-typed": ("SendWaveTuning.swift", "static let cyberBulge = K.SENDWAVE_CYBER_BULGE", "static let cyberBulge = 0.045"),
    "src-aurora-blue": ("SendWaveScheme.swift", "case .blue: return SendWaveTuning.blueSteps.map { SendWaveHue.lighter(WhooshPalette.accent, by: $0) }", "case .blue: return SendWaveScheme.aurora.rings"),
    "src-hue-twice": ("SendWaveScheme.swift", None, "\npublic enum SendWaveHue: Sendable, Equatable { case scheme }\n"),
    "src-key-at-begin": ("SendWavePhoneStage.swift", "private func begin() {", "private func begin() {\n        let late = FrameProbe.frame(\"x\")"),
    "src-picture-in-begin": ("SendWavePhoneStage.swift", "        let shot = taken.image\n", "        let shot = taken.image\n        _ = Self.snapshot(window, scale: 1)\n"),
    "src-no-kept": ("SendWavePhoneStage.swift", '(kept, "key kept"), ', ''),
    "src-picture-stays": ("SendWaveShaderSource.swift", "float picA = smoothstep(-0.7, 0.0, x) *", "float picA = 1.0 *"),
    "src-ringing-back": ("SendWaveShaderSource.swift", "float2 off = -dir * (amp * crest);", "float2 off = -dir * (amp * crest + amp * 0.5 * sin(6.28 * (front - dist) / wd));"),
    "src-fade-back": ("SendWaveShaderSource.swift", "float travel = reach + 2.5 * wd;", "float travel = reach + 2.5 * wd; float fade = 1.0 - smoothstep(p2.w, 1.0, t);"),
    "src-origin-any": ("SendWavePhoneStage.swift", "bounds.insetBy(dx: -1, dy: -1).contains($0)", "true"),
    "src-keyboard-white": ("SendWavePhoneStage.swift", "for k in keyboard where !k.isEmpty { ctx.cgContext.clear(k) }", ""),
    "src-rest-bitmap": ("SendWavePhoneStage.swift", "restContainer.addSubview(rest)", "restContainer.addSubview(UIImageView(image: nil))"),
    "src-band-covers": ("SendWaveShaderSource.swift", "(p5.z > 0.5 ? 1.0 - smoothstep(1.5, 2.5, x) : 1.0)", "1.0"),
    "src-no-rest-ms": ("SendWaveCenter.swift", '"rest_ms": r.restMs,', ""),
    "src-glass-late": ("SendWavePhoneStage.swift", "onTick: { [weak self] in self?.updateMask() }", "onTick: { [weak self] in self?.begin() }"),
    "src-scaled-twice": ("SendWavePhoneStage.swift", "        let r = b\n", "        let k = PhoneFrameState.shared.scale\n        let r = CGRect(x: b.minX * k, y: b.minY * k, width: b.width * k, height: b.height * k)\n"),
    "src-quad-pace": ("SendWaveShaderSource.swift", "float spread = t;", "float spread = 1.0 - (1.0 - t) * (1.0 - t);"),
    "src-autoresizing": ("SendWavePhoneStage.swift", "        host.didMove(toParent: root)", "        host.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]\n        host.didMove(toParent: root)"),
    "src-rest-window-only": ("SendWavePhoneStage.swift", "restView = window.screen.snapshotView(afterScreenUpdates: false)", "restView = window.snapshotView(afterScreenUpdates: false)"),
    "src-rest-unclipped": ("SendWavePhoneStage.swift", "restContainer.clipsToBounds = true", "restContainer.clipsToBounds = false"),
    "src-nearest": ("SendWavePhoneStage.swift", ".interpolation(.high)", ".interpolation(.none)"),
    "src-hole-behind": ("SendWavePhoneStage.swift", "let radius = front + 0.75 * wd", "let radius = max(front - 0.1 * wd, 0)"),
    "src-clock-runs": ("SendWavePhoneStage.swift", 'model.held = (startedAt == "prime")', "model.held = false"),
    "src-container-avoids-keyboard": ("SendWavePhoneStage.swift", "host.safeAreaRegions = []", "host.safeAreaRegions = .all"),
    "src-centered": ("SendWavePhoneStage.swift", "            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)", ""),
    "src-no-calm": ("SendWavePhoneStage.swift", "calm >= 3 || tickAt", "true || tickAt"),
    "src-end-while-held": ("SendWaveMeter.swift", "if !holding, l.timestamp", "if l.timestamp"),
    "src-no-adopt": ("SendWavePhoneStage.swift", "p.button == button, p.pane == pane {", "p.button == button, p.pane == pane + \"x\" {"),
    "src-prime-lingers": ("SendWavePhoneStage.swift", "CACurrentMediaTime() - p.at > Self.primeWindowS", "CACurrentMediaTime() - p.at > 1000"),
    "src-no-flush": ("SendWavePhoneStage.swift", "        CATransaction.flush()\n", "\n"),
    "src-no-prime": ("SendWavePhoneStage.swift", "if !reuse { capture(button: button, keyFrame: keyFrame) }", "capture(button: button, keyFrame: keyFrame)"),
    "src-no-refused-box": ("SendWaveCenter.swift", '"origin_refused_box": r.originRefusedBox, ', ""),
    "src-no-rehearse": ("SendWavePhoneStage.swift", "        startRehearsal()", "        "),
    "src-rehearse-no-rest-gate": ("SendWaveRehearsal.swift", "f.coverMoving || f.coverClosing || moved", "false || moved"),
    "src-rehearse-timer": ("SendWaveRehearsal.swift", None, "\nfunc later() { DispatchQueue.main.asyncAfter(deadline: .now() + 0.1) {} }\n"),
    "src-rows-by-pane": ("SendWaveCenter.swift", "sorted { $0.started > $1.started }", "sorted { $0.pane < $1.pane }"),
    "src-stage-is-window": ("SendWavePhoneStage.swift", "        stage = bounds ", "        stage = CGRect(x: 0, y: 0, width: bounds.width, height: bounds.height * 0.55) "),
    "src-slabs-back": ("SendWaveShaderSource.swift", "slf * slf * (3.0 - 2.0 * slf)", "0.0"),
    "src-sleep": ("SendWavePhoneStage.swift", None, "\nfunc waitHere() { Thread.sleep(forTimeInterval: 0.05) }\n"),
}


def mutated_folder(name):
    import shutil
    fname, old, new = SRC_MUTANTS[name]
    d = tempfile.mkdtemp(prefix="sendwave-mutant-")
    for f in os.listdir(FOLDER):
        if f.endswith(".swift"):
            shutil.copy(os.path.join(FOLDER, f), d)
    p = os.path.join(d, fname)
    text = open(p, encoding="utf-8").read()
    if old is None:
        text += new
    else:
        if old not in text:
            raise RuntimeError("mutant %s: %r not found in %s" % (name, old, fname))
        text = text.replace(old, new)
    open(p, "w", encoding="utf-8").write(text)
    return d


def selftest():
    import shutil
    table = [[p.strip() for p in l[len("# MUT "):].split("|")] for l in open(os.path.abspath(__file__), encoding="utf-8") if l.startswith("# MUT ")]
    clean = standin_run()
    bad = {c: v for c, v in clean.items() if any(x != "PASS" for x in v)}
    for cid, v in sorted(clean.items()):
        print("clean  %-34s %s" % (cid, ",".join(v)))
    print("| mutant | case it turns red | seen red |")
    print("|---|---|---|")
    missed = []
    for name, case, _how in table:
        folder = mutated_folder(name) if name in SRC_MUTANTS else FOLDER
        try:
            res = standin_run((name,), folder)
        finally:
            if folder != FOLDER:
                shutil.rmtree(folder, ignore_errors=True)
        red = "FAIL" in res.get(case, [])
        print("| %s | %s | %s |" % (name, case, "RED on this case" if red else "NOT RED"))
        if not red:
            missed.append(name)
    shifted = standin_run(("layout-shift",))
    ph_named = StandIn(("layout-shift",))
    named = [c for c in judge(ph_named, FakeClock(), ph_named.shoot, load=lambda: 1.0) if c[0] == "IP-sendwave-bend"]
    names_it = bool(named) and "THE LAYOUT MOVED" in named[0][2] and "iphone-inbox.banner" in named[0][2]
    print("layout-shift names what moved (row tops and the banner row) in the bend line: %s" % names_it)
    bad_shift = {c: v for c, v in shifted.items() if any(x != "PASS" for x in v)}
    n = len(clean) + len(table) + len(shifted) + 1
    f = len(bad) + len(missed) + len(bad_shift) + (0 if names_it else 1)
    print("layout-shift (green variant): %d cases, %d not green %s" % (len(shifted), len(bad_shift), sorted(bad_shift)))
    print("clean launch: %d cases, %d not green %s; %d mutants, %d not seen red %s" % (len(clean), len(bad), sorted(bad), len(table), len(missed), missed))
    print("%d checks, %d failed, 0 not judged" % (n, f))
    return 0 if f == 0 and table else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    from lib.ctl import Ctl, CouldNotDrive
    from lib.phonestart import leave_welcome
    try:
        ctl = Ctl().connect()
    except CouldNotDrive as e:
        sys.stderr.write("not driven: %s\n" % e)
        ctl = None
    leave_welcome(ctl)
    udid = os.environ.get("RIG_UDID", "")

    def shoot():
        if not udid:
            raise RuntimeError("RIG_UDID is not set (run this inside scripts/iphone-rig.sh)")
        path = os.path.join(tempfile.mkdtemp(prefix="sendwave-"), "s.png")
        subprocess.run(["xcrun", "simctl", "io", udid, "screenshot", path], check=True, capture_output=True)
        return luma_of(path)
    return report(judge(ctl, Clock, shoot))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
