import SwiftUI
import QuartzCore

/// Where every wave stands, read by the socket region `mac-main.sendwave` (SendWaveFeature). One run per pane:
/// a new send restarts its pane's wave; an input in the window or the send leaving its state ends it at once.
@MainActor @Observable
public final class SendWaveCenter {
    public static let shared = SendWaveCenter()

    public enum State: String, Sendable { case idle, running, done, interrupted, off }

    /// One pane's latest wave, as the region reports it.
    public struct Run: Sendable {
        public var pane: String
        public var id: Int
        public var state: State
        public var scheme: SendWaveScheme
        public var origin: CGPoint
        public var hole: CGRect = .zero
        public var started: CFTimeInterval
        public var ended: CFTimeInterval?
        public var reason: String
        public var snapshotMs: Double = 0
        public var snapshotSource = ""
        public var firstFrameMs: Double?
        public var frames = 0
        public var dropped = 0
        public var maxFrameMs = 0.0
        public var nominalFrameMs = 0.0
        public var maxBusyMs = 0.0
        public var overBusy = 0
        public var turns = 0
        public var windows = 0
        /// The one wave's reach (farthest corner from the origin) and the picture's size, both in points; 0 until the wave has begun.
        public var reach: Double = 0
        /// Where the origin came from ("key at fire", "passed", "corner" or "" on the Mac) and the picture's own size check: its size in points and scale, and the frame's scale at the call (below 1: the app was drawn shrunk).
        public var originSource = ""
        /// Where the picture was taken: "fire" (the send's own turn, the screen as it stood at the press) or "begin" (a display frame later).
        public var snapshotAt = ""
        /// The reveal's own numbers: the band's width (points), when the overlay was removed (ms after the picture went up), the most any content moved BEHIND the front (0 by construction: the window
        /// function zeroes the push outside the band; the driven case measures it on the device's picture), and the key frames refused for lying outside the bounds.
        public var bandWidthPt: Double = 0
        public var overlayRemovedAtMs: Double = 0
        public var maxShiftBehindFrontPt: Double = 0
        public var originRefused = ""
        /// The key frame that was refused as outside the stage (x, y, w, h in the window's points; zeros when none), the ms from the call to the end of `begin`, and where the wave started ("prime" at the press or "fire"), the begin's own cost from the press, and how long after the start `fire` came (0: none).
        public var originRefusedBox: [Double] = [0, 0, 0, 0]
        public var beginMs = 0.0
        /// The rest layer's hole edge minus the band's front (points), smallest and largest over the run: the hole stands under the band's opaque part, so a frame early or late shows no still picture behind the band.
        public var holeMinusFrontMinPt = 0.0
        public var holeMinusFrontMaxPt = 0.0
        public var flushMs = 0.0
        public var startedAt = ""
        /// The first frame's centre (the origin the shader is given, window points) and the host view's size right after the first commit.
        public var keyboardHeight = 0.0
        /// What the press's turn found and spent: the shader's pipeline compiled, the glass already built, the rehearsal done, and the capture's own cost (the snapshot, the rest layer).
        public var warmAtPress = false
        public var glassBuiltAtPress = false
        public var rehearsedAtPress = false
        public var captureMs = 0.0
        /// The longest main run-loop turn between the first frame and the travel's start (ms) and when it ended (ms into the wave), and the calm ticks counted when the travel started (3: calm; fewer: the timeout).
        public var heldMaxBusyMs = 0.0
        public var heldMaxBusyAtMs = 0.0
        public var calmRoundsAtStart = 0
        /// "calm" (three display ticks in a row at normal pace after `fire`) or "timeout" (a second after `fire` with the main thread still stalling): a long max_frame_ms with "timeout" is the send's work, inside the travel.
        public var travelStartReason = ""
        public var firstTickTargetMs = 0.0
        public var contentX = 0.0
        public var contentY = 0.0
        public var contentW = 0.0
        public var contentH = 0.0
        public var firstFrameCentreX = 0.0
        public var firstFrameCentreY = 0.0
        public var firstFrameHostW = 0.0
        public var firstFrameHostH = 0.0
        /// The wait the user saw on the wave's first frame before its travel began (ms from the press; 0 when the wave started at `fire`).
        public var travelStartedAfterPressMs = 0.0
        public var pressToFirstFrameMs = 0.0
        public var fireAfterStartMs = 0.0
        /// The stage the send happened on, in the window's points: the origin must lie inside it (the closed Duo's stage is the app's screen with its side column, not the whole window).
        public var stageX: Double = 0
        public var stageY: Double = 0
        public var stageW: Double = 0
        public var stageH: Double = 0
        /// The rest of the screen ahead of the front: "system snapshot" (the window's own snapshot view at device scale), "bitmap" or "none"; the device scale, the band bitmap's scale, and the cost of each (ms).
        public var restLayer = ""
        /// The glass's layout when the wave began, in points (a film of a path where nothing is drawn can then tell a zero-size layer from a late one), and the moments the front first stood at 25, 50, 75, 100 % of the reach (ms).
        public var glassW: Double = 0
        public var glassH: Double = 0
        public var hostW: Double = 0
        public var hostH: Double = 0
        public var restContainerW: Double = 0
        public var frontAtMs: [Double] = [0, 0, 0, 0]
        public var restScale: Double = 0
        public var bandScale: Double = 0
        public var restMs: Double = 0
        public var frameScale: Double = 1
        public var shotW: Double = 0
        public var shotH: Double = 0
        public var shotScale: Double = 0
        public var areaW: Double = 0
        public var areaH: Double = 0
        /// "send" (the shockwave) or "landing" (AuroraLanding over a card)
        public var kind = "send"
        public var maxBusyAtMs = 0.0
    }

    public private(set) var runs: [String: Run] = [:]

    /// A test copy only (the doors `iphone-sendwave.hold.<percent>` / `.hold.off`): the wave stands still at this share of its run, so the device's own
    /// picture can be taken while the front crosses the screen. nil: the wave runs in time.
    var holdT: Double?
    private var nextId = 0

    /// Test switches (launch environment): WHOOSH_REDUCE_MOTION=1 stands for the system setting;
    /// WHOOSH_MUTANT_SENDWAVE=never|gate|gate-landing|ignore-motion|freeze-button are par-sendwave's mutants
    /// (gate-landing: the landing holds the main thread for its whole run; the others: the wave never
    /// starts; the wave holds the main thread for its whole run, so the next action waits on it; reduced motion is
    /// ignored; the send button is drawn from the picture instead of live). WHOOSH_SENDWAVE_SCHEME picks a scheme
    /// for the owner's preview strips until Settings carries the choice.
    nonisolated static let env = ProcessInfo.processInfo.environment
    #if os(macOS) || DEBUG   // root round 15e: no test name in a Release iPhone build
    nonisolated static var reduceMotionOverride: Bool { env["WHOOSH_REDUCE_MOTION"] == "1" }
    static var mutant: String { env["WHOOSH_MUTANT_SENDWAVE"] ?? "" }
    #else
    nonisolated static var reduceMotionOverride: Bool { false }
    static var mutant: String { "" }
    #endif

    /// A send succeeded in `pane`: start (or restart) its wave from `origin` (pane points). Returns the run id,
    /// or nil when reduced motion turns the wave off.
    @discardableResult
    func start(pane: String, origin: CGPoint, hole: CGRect = .zero, reduceMotion: Bool, kind: String = "send") -> Int? {
        nextId += 1
        let now = CACurrentMediaTime()
        var run = Run(pane: pane, id: nextId, state: .running, scheme: SendWaveScheme.current, origin: origin,
                      started: now, ended: nil, reason: "")
        run.hole = hole
        run.kind = kind
        if (reduceMotion || Self.reduceMotionOverride) && Self.mutant != "ignore-motion" {
            run.state = .off; run.ended = now; run.reason = "reduced motion"
            runs[pane] = run
            return nil
        }
        if Self.mutant == "never" { run.state = .idle; run.reason = "mutant never"; runs[pane] = run; return nil }
        runs[pane] = run
        if Self.mutant == "gate", kind == "send" { Thread.sleep(forTimeInterval: SendWaveTuning.durationS) }
        if Self.mutant == "gate-landing", kind == "landing" { Thread.sleep(forTimeInterval: SendWaveTuning.landingDurationS) }
        return nextId
    }

    func update(_ pane: String, id: Int, _ change: (inout Run) -> Void) {
        guard var r = runs[pane], r.id == id else { return }
        change(&r)
        runs[pane] = r
    }

    /// Ends a running wave: `done` when it ran its course, `interrupted` (with why) when an input cut it short.
    func end(_ pane: String, id: Int, interrupted reason: String? = nil) {
        update(pane, id: id) { r in
            guard r.state == .running else { return }
            r.state = reason == nil ? .done : .interrupted
            r.reason = reason ?? ""
            r.ended = CACurrentMediaTime()
        }
    }

    func isRunning(_ pane: String, id: Int) -> Bool { runs[pane].map { $0.id == id && $0.state == .running } ?? false }

    /// The region's rows: one per pane that has waved, the run that started last FIRST (`latest`: true on it), so a reader of the first row reads the send it just made, not an older pane's.
    func rows() -> [ControlRow] {
        let now = CACurrentMediaTime()
        return runs.values.sorted { $0.started > $1.started }.enumerated().map { (i, r) in
            let elapsed = ((r.ended ?? now) - r.started) * 1000
            var row: ControlRow = [
                "pane": r.pane, "run": r.id, "state": r.state.rawValue, "scheme": r.scheme.rawValue,
                "elapsed_ms": elapsed, "duration_ms": WhooshConstants.SENDWAVE_MS, "reason": r.reason,
                "origin_x": r.origin.x, "origin_y": r.origin.y,
                "live_x": r.hole.minX, "live_y": r.hole.minY, "live_w": r.hole.width, "live_h": r.hole.height,
                "snapshot_ms": r.snapshotMs, "snapshot_source": r.snapshotSource,
                "frames": r.frames, "dropped": r.dropped, "max_frame_ms": r.maxFrameMs,
                "nominal_frame_ms": r.nominalFrameMs, "max_busy_ms": r.maxBusyMs, "over_busy": r.overBusy, "kind": r.kind, "turns": r.turns, "windows": r.windows, "reach": r.reach, "origin_source": r.originSource, "snapshot_at": r.snapshotAt, "band_width_pt": r.bandWidthPt, "overlay_removed_at_ms": r.overlayRemovedAtMs, "max_shift_behind_front_pt": r.maxShiftBehindFrontPt, "origin_refused": r.originRefused, "origin_refused_box": r.originRefusedBox, "begin_ms": r.beginMs, "hole_minus_front_min_pt": r.holeMinusFrontMinPt, "hole_minus_front_max_pt": r.holeMinusFrontMaxPt, "flush_ms": r.flushMs, "started_at": r.startedAt, "keyboard_height": r.keyboardHeight, "warm_at_press": r.warmAtPress, "glass_built_at_press": r.glassBuiltAtPress, "rehearsed_at_press": r.rehearsedAtPress, "capture_ms": r.captureMs, "held_max_busy_ms": r.heldMaxBusyMs, "held_max_busy_at_ms": r.heldMaxBusyAtMs, "calm_rounds_at_start": r.calmRoundsAtStart, "travel_start_reason": r.travelStartReason, "first_ring_x": r.firstFrameCentreX + r.contentX, "first_ring_y": r.firstFrameCentreY + r.contentY, "first_tick_target_ms": r.firstTickTargetMs, "first_frame_content_x": r.contentX, "first_frame_content_y": r.contentY, "first_frame_content_w": r.contentW, "first_frame_content_h": r.contentH, "first_frame_centre_x": r.firstFrameCentreX, "first_frame_centre_y": r.firstFrameCentreY, "first_frame_host_w": r.firstFrameHostW, "first_frame_host_h": r.firstFrameHostH, "travel_started_after_press_ms": r.travelStartedAfterPressMs, "press_to_first_frame_ms": r.pressToFirstFrameMs, "fire_after_start_ms": r.fireAfterStartMs, "latest": i == 0, "started_ago_ms": (now - r.started) * 1000, "stage_x": r.stageX, "stage_y": r.stageY, "stage_w": r.stageW, "stage_h": r.stageH, "rest_layer": r.restLayer, "glass_w": r.glassW, "glass_h": r.glassH, "host_w": r.hostW, "host_h": r.hostH, "rest_container_w": r.restContainerW, "front_at_ms_25": r.frontAtMs[0], "front_at_ms_50": r.frontAtMs[1], "front_at_ms_75": r.frontAtMs[2], "front_at_ms_100": r.frontAtMs[3], "rest_scale": r.restScale, "band_scale": r.bandScale, "rest_ms": r.restMs, "frame_scale": r.frameScale, "shot_w": r.shotW, "shot_h": r.shotH, "shot_scale": r.shotScale, "picture_shrunk": r.frameScale < 0.99, "area_w": r.areaW, "area_h": r.areaH, "max_busy_at_ms": r.maxBusyAtMs,
                "rings": SendWaveTuning.rings, "channel_offset": SendWaveTuning.channelOffset,
            ]
            if let f = r.firstFrameMs { row["first_frame_ms"] = f }
            return row
        }
    }
}
