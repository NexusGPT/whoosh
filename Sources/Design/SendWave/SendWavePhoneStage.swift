#if os(iOS)
import SwiftUI
import UIKit
import QuartzCore

/// The cyber wave on the iPhone and the Duo: ONE wave over the WHOLE app screen, from the send key (docs/PRD.md "## Send shockwave").
/// How the layer effect gets the screen there: the SNAPSHOT path, as the Mac does, not a live effect on a pane. A live layer effect cannot draw a
/// platform-backed view (a List, a scroll view, the keyboard host draw as a placeholder), and the foot bar and the Duo's key column stand outside any pane.
/// So on the display frame after the send the key window is drawn once into a picture (`drawHierarchy`, after the send's own frame), and a click-through
/// glass window above it shows that picture under the one shader. Where the field is at rest the glass is transparent and the live screen shows (the send
/// key is cut out, so it draws live). The send itself is already committed: nothing here runs on the key's turn, the glass takes no touch, and reduced motion
/// turns the wave off (SendWaveCenter.start answers nil).
@MainActor
final class SendWavePhoneStage {
    static let shared = SendWavePhoneStage()

    @MainActor @Observable
    final class Model {
        var shot: UIImage?
        var start: Date?
        /// The travel's clock is held at its first value (the press has shown the wave's first frame; the send's work still runs): t is 0 until `startTravel`.
        var held = false
        var size: CGSize = .zero
        var origin: CGPoint = .zero
        var hole: CGRect = .zero
        var reach: CGFloat = 1
        var dark = false
        var hue: SendWaveHue = .phone
        var shotAt: CFTimeInterval = 0
    }

    /// A window that is never hit: every touch goes to the app under it.
    final class Glass: UIWindow {
        override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? { nil }
        override var canBecomeKey: Bool { false }
    }

    private var pane = ""
    private var id = 0
    var meter: SendWaveMeter?
    var glass: Glass?
    var hue: SendWaveHue = .phone
    private(set) var prepared = false
    /// True while the glass window is on screen (the socket's row says it: a glass left up after the run is a fault the picture alone cannot name).
    var glassShown: Bool { glass.map { !$0.isHidden } ?? false }
    let model = Model()
    /// The stage the send happened on: the key window's bounds. A key box outside it is refused; the corner fallback is computed from the same bounds, so the two agree.
    private var stage = CGRect.zero
    var rehearsed = false
    var rehearsal: Rehearsal?
    /// Where the wave starts, taken AT THE CALL (the same turn as the send, while the key is still drawn): by the first display frame the reply has left and the key may be gone.
    private struct Start { var origin: CGPoint?; var hole: CGRect; var source: String; var refused = ""; var refusedBox = CGRect.zero }
    private var primed: (button: String, pane: String, at: CFTimeInterval)?
    private var travelPending = false
    private var contentSeen = false
    private var calm = 0
    private var adoptedAt: CFTimeInterval = 0
    private var lastMaskTick: CFTimeInterval = 0
    private var pressAt: CFTimeInterval = 0
    private var start = Start(origin: nil, hole: .zero, source: "corner")
    /// The picture of the screen AS IT STOOD AT THE PRESS, taken in `fire` before the page changes (afterScreenUpdates false: the last drawn frame), and what it cost.
    private var pressShot: (image: UIImage, ms: Double)?
    /// The REST of the screen: the system's own snapshot view of the key window (device scale, no bitmap copy), taken in `fire` before the page changes and shown under the band's layer through a
    /// mask with a hole growing from the origin (the hole's edge lies under the band, which hides the seam). Ahead of the front the screen is as sharp as the live one.
    private var restView: UIView?
    private var hostView: UIView?
    private var restMs = 0.0
    private let restContainer = UIView()
    private let restMask = CAShapeLayer()

    /// `hue`: the colours of this wave; without it the opened Duo's pane ("iphone-duo") draws SendWaveHue.duo (blue) and every other pane SendWaveHue.phone.
    /// `keyFrame`: when the key is not found at the call, the caller may pass its frame (in the frame probe's space, as `FrameProbe.frame` reads it); the corner is the last resort and the record says so
    /// (`origin_source`: "key at fire", "passed" or "corner"). Old callers (three or four arguments) compile unchanged.
    func fire(pane: String, button: String, reduceMotion: Bool, hue: SendWaveHue? = nil, keyFrame: CGRect? = nil) {
        // A wave the press already started (`prime`) for this very key and pane is ADOPTED: one picture, one clock; nothing restarts.
        if let p = primed, meter != nil, p.button == button, p.pane == pane {
            primed = nil
            travelPending = true             // the travel starts once the main thread is calm again (three display ticks in a row at normal pace): the send's work, and the new page's update after it, are behind it then
            calm = 0; adoptedAt = CACurrentMediaTime()
            let after = (CACurrentMediaTime() - p.at) * 1000
            SendWaveCenter.shared.update(pane, id: id) { r in r.fireAfterStartMs = after }
            return
        }
        if meter != nil { finish(primed != nil ? "a different send" : "a new send") }
        primed = nil
        startWave(pane: pane, button: button, keyFrame: keyFrame, reduceMotion: reduceMotion, hue: hue, startedAt: "fire")
    }

    /// The wave begins here, in the turn that calls it: the picture, the rest layer and the key's frame are taken NOW, before the page changes, the glass goes up and is committed, the clock starts.
    @discardableResult
    private func startWave(pane: String, button: String, keyFrame: CGRect?, reduceMotion: Bool, hue: SendWaveHue?, startedAt: String) -> Bool {
        self.hue = hue ?? (pane == "iphone-duo" ? SendWaveHue.duo : SendWaveHue.phone)
        let triggered = CACurrentMediaTime()
        let warmAtPress = SendWaveShader.isWarm, glassBuiltAtPress = glass != nil, rehearsedAtPress = rehearsed
        guard let id = SendWaveCenter.shared.start(pane: pane, origin: .zero, reduceMotion: reduceMotion) else { return false }
        self.pane = pane; self.id = id
        let c0 = CACurrentMediaTime()
        capture(button: button, keyFrame: keyFrame)
        let captureMs = (CACurrentMediaTime() - c0) * 1000
        model.held = (startedAt == "prime")
        travelPending = false
        contentSeen = false
        lastMaskTick = 0
        pressAt = triggered
        let m = SendWaveMeter(pane: pane, id: id, triggered: triggered, duration: SendWaveCenter.shared.holdT == nil ? SendWaveTuning.durationS : 8, onTick: { [weak self] in self?.updateMask() }, onEnd: { [weak self] in self?.finish(nil) })
        meter = m
        m.holding = (startedAt == "prime")
        m.start()
        // The picture covers the whole stage at rest from THIS turn, so the screen the send has just changed is never seen ahead of the front: the glass is up before the next frame.
        self.begin()
        let beginMs = (CACurrentMediaTime() - triggered) * 1000
        SendWaveCenter.shared.update(pane, id: id) { r in r.beginMs = beginMs; r.warmAtPress = warmAtPress; r.glassBuiltAtPress = glassBuiltAtPress; r.rehearsedAtPress = rehearsedAtPress; r.captureMs = captureMs; r.pressToFirstFrameMs = beginMs; r.startedAt = startedAt; r.travelStartedAfterPressMs = 0 }
        return true
    }

    /// The pane a press of this send key waves in: the opened Duo's reply is "iphone-duo", every other reply "iphone-reply", the composer "iphone-composer"; the composer waves nowhere on the opened Duo.
    private static func paneFor(button: String) -> String? {
        let twoPanes = PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes
        if button.hasPrefix("iphone-composer") { return twoPanes ? nil : "iphone-composer" }
        return twoPanes ? "iphone-duo" : "iphone-reply"
    }

    /// THE WAVE STARTS AT THE PRESS. Called by the frame at the press of an enabled Send key (before the send's work): the wave begins now (picture, glass, committed, clock), and `fire` for the same
    /// key and pane, when the send has changed its state, adopts it. When no `fire` follows within `primeWindowS` the wave ends at once, its record saying "no send" (a press that sent nothing leaves
    /// no wave running). A caller that never primes (the Mac, an older caller) keeps `fire`'s own path.
    func prime(button: String, keyFrame: CGRect? = nil, pane: String? = nil) {
        guard let pane = pane ?? Self.paneFor(button: button) else { return }
        if meter != nil { finish("a new send") }
        guard startWave(pane: pane, button: button, keyFrame: keyFrame, reduceMotion: UIAccessibility.isReduceMotionEnabled, hue: nil, startedAt: "prime"), meter != nil else { return }
        primed = (button, pane, CACurrentMediaTime())
    }
    static let primeWindowS = 0.4

    private func capture(button: String, keyFrame: CGRect?) {
        let bounds = Self.keyWindow()?.bounds ?? .zero
        stage = bounds          // the stage is the key window: on the closed Duo the whole screen with its side column, and the corner fallback below lies in the same window
        start = Self.resolve(probe: FrameProbe.frame(button), kept: PhoneFrameState.shared.keptKeyFrame(button), passed: keyFrame, bounds: bounds)
        pressShot = nil
        restView = nil
        if let window = Self.keyWindow() {
            let r0 = CACurrentMediaTime()
            restView = window.screen.snapshotView(afterScreenUpdates: false)   // PF1: the SCREEN's picture, the keyboard's window in it (UIScreen.h:116); placed and clipped to our window in installRest
            restMs = (CACurrentMediaTime() - r0) * 1000
            let t0 = CACurrentMediaTime()
            if let img = Self.snapshot(window, scale: SendWaveTuning.turnSnapshotScale) { pressShot = (img, (CACurrentMediaTime() - t0) * 1000) }
        }
    }

    /// Called once when the first pane that can wave opens (a reply, a new message): the glass window and its hosting view are built then, hidden, and the
    /// shader's pipeline is compiled (SendWaveShader.warm), so the first send pays for neither on its own frame. Not at launch: nothing is built until a pane that sends opens.
    func prepare() {
        guard glass == nil, let window = Self.keyWindow(), let scene = window.windowScene else { return }
        let g = Glass(windowScene: scene)
        g.windowLevel = .alert + 100
        g.backgroundColor = .clear
        g.isUserInteractionEnabled = false
        let host = UIHostingController(rootView: SendWavePhoneView(model: model))
        host.view.backgroundColor = .clear
        // The hosting controller applies the keyboard's safe area to its root view itself (content centred in the room above the keyboard: 133 pt too high with the keyboard up on the phone, the film's ring above the key). The glass draws in the window's own space.
        host.safeAreaRegions = []
        // Two layers: the rest of the screen (the system's snapshot, under a growing hole) and above it the band (the shader on the small bitmap).
        let root = UIViewController()
        root.view.backgroundColor = .clear
        restContainer.backgroundColor = .clear
        restContainer.clipsToBounds = true
        restContainer.layer.mask = restMask
        restMask.fillRule = .evenOdd
        root.addChild(host)
        root.view.addSubview(restContainer)
        root.view.addSubview(host.view)
        // Pinned by constraints, not by autoresizing: a glass made lazily (the opened Duo's path: no pane's `.task` built it beforehand) has a zero-size root when it is laid out, and an autoresizing
        // child of a zero-size parent stays zero-size, which drew no wave at all.
        host.view.translatesAutoresizingMaskIntoConstraints = false
        NSLayoutConstraint.activate([host.view.leadingAnchor.constraint(equalTo: root.view.leadingAnchor), host.view.trailingAnchor.constraint(equalTo: root.view.trailingAnchor),
                                     host.view.topAnchor.constraint(equalTo: root.view.topAnchor), host.view.bottomAnchor.constraint(equalTo: root.view.bottomAnchor)])
        host.didMove(toParent: root)
        hostView = host.view
        g.rootViewController = root
        g.isHidden = true
        glass = g
        prepared = true
        startRehearsal()        // the first run's first-time costs are paid once, at rest (SendWaveRehearsal.swift), never in the pane's opening
    }

    func interrupt(_ why: String, pane: String) { if self.pane == pane, meter != nil { finish(why) } }

    /// The first display frame after the send: the origin, the picture, the glass.
    private func begin() {
        guard let window = Self.keyWindow() else { SendWaveCenter.shared.end(pane, id: id, interrupted: "no window"); meter?.stop(); meter = nil; return }
        let (origin, hole, source) = Self.place(start, in: window)
        guard let taken = pressShot else { SendWaveCenter.shared.end(pane, id: id, interrupted: "no picture"); meter?.stop(); meter = nil; return }
        let shot = taken.image
        pressShot = nil
        let size = window.bounds.size
        let corners = [CGPoint.zero, CGPoint(x: size.width, y: 0), CGPoint(x: 0, y: size.height), CGPoint(x: size.width, y: size.height)]
        model.size = size; model.origin = origin; model.hole = hole
        model.reach = corners.map { hypot($0.x - origin.x, $0.y - origin.y) }.max() ?? 1
        model.dark = window.traitCollection.userInterfaceStyle == .dark
        model.hue = hue
        model.shot = shot
        model.start = Date()
        model.shotAt = CACurrentMediaTime()
        frontSeen = [Double?](repeating: nil, count: 4)
        holeRange = nil
        showGlass(over: window)
        glass?.frame = window.bounds
        glass?.rootViewController?.view.frame = window.bounds
        glass?.layoutIfNeeded()
        installRest(over: window)
        meter?.begin(at: CACurrentMediaTime())
        // The glass and its picture of the OLD screen are committed to the screen NOW, not at the end of this turn: the send's own work and the new page's update may hold the main thread for
        // hundreds of ms after this line (first_frame_ms read 145 to 241 against a 12 to 20 ms cost of ours), and until the turn ends nothing is drawn, so the wave's first frame waited on them.
        hostView?.setNeedsLayout(); hostView?.layoutIfNeeded()
        let f0 = CACurrentMediaTime()
        CATransaction.flush()
        let flushMs = (CACurrentMediaTime() - f0) * 1000
        let hostAfter = hostView?.bounds.size ?? .zero
        let ms = taken.ms
        SendWaveCenter.shared.update(pane, id: id) { r in
            r.origin = origin; r.hole = hole; r.originSource = source; r.frameScale = Double(PhoneFrameState.shared.scale); r.shotW = Double(shot.size.width); r.shotH = Double(shot.size.height); r.shotScale = Double(shot.scale); r.windows = 1; r.reach = Double(model.reach); r.areaW = Double(size.width); r.areaH = Double(size.height); r.snapshotMs = ms; r.snapshotSource = "drawHierarchy"; r.snapshotAt = "fire"; r.restLayer = restView == nil ? "none" : "system snapshot"; r.restScale = Double(window.screen.scale); r.bandScale = Double(shot.scale); r.restMs = restMs; r.glassW = Double(glass?.bounds.width ?? 0); r.glassH = Double(glass?.bounds.height ?? 0); r.hostW = Double(hostView?.bounds.width ?? 0); r.hostH = Double(hostView?.bounds.height ?? 0); r.restContainerW = Double(restContainer.bounds.width); r.bandWidthPt = Double(SendWaveTuning.cyberBand * Double(model.reach)); r.maxShiftBehindFrontPt = SendWaveTuning.maxShiftBehindFrontPt; r.flushMs = flushMs; r.keyboardHeight = Double(PhoneFrameState.shared.keyboardHeight); r.firstFrameCentreX = Double(origin.x); r.firstFrameCentreY = Double(origin.y); r.firstFrameHostW = Double(hostAfter.width); r.firstFrameHostH = Double(hostAfter.height); r.originRefused = start.refused; r.originRefusedBox = [Double(start.refusedBox.minX), Double(start.refusedBox.minY), Double(start.refusedBox.width), Double(start.refusedBox.height)]; r.stageX = Double(stage.minX); r.stageY = Double(stage.minY); r.stageW = Double(stage.width); r.stageH = Double(stage.height); r.started = CACurrentMediaTime()
        }
    }

    /// Puts the screen's picture in the rest container, the keyboard in it, until the ring's hole passes (PF1: the place the keyboard leaves is never drawn empty).
    private func installRest(over window: UIWindow) {
        guard let rest = restView, glass != nil else { return }
        restContainer.subviews.forEach { $0.removeFromSuperview() }
        restContainer.addSubview(rest)
        let o = window.convert(CGPoint.zero, to: window.screen.coordinateSpace)   // PF1: our window's place on the screen (beside another app, a test space)
        rest.frame = CGRect(x: -o.x, y: -o.y, width: window.screen.bounds.width, height: window.screen.bounds.height)   // the screen's picture placed by it
        restContainer.frame = window.bounds   // the window's full height, clipped to it (restContainer.clipsToBounds, prepare): nothing outside our window
        updateMask()
    }

    /// Every display frame: the hole in the rest layer grows with the front (its edge 0.75 band ahead of it, under the band's opaque part).
    /// The moment (ms after the picture went up) the front FIRST stood at 25, 50, 75 and 100 % of the reach, as a display tick saw it: served in the record so a film can check the pace.
    private var frontSeen = [Double?](repeating: nil, count: 4)
    private func noteFront(_ front: Double, ms: Double) {
        let shares = [0.25, 0.5, 0.75, 1.0]
        for i in shares.indices where frontSeen[i] == nil && front >= shares[i] * Double(model.reach) {
            frontSeen[i] = ms
            let seen = frontSeen
            SendWaveCenter.shared.update(pane, id: id) { r in r.frontAtMs = seen.map { $0 ?? 0 } }
        }
    }

    /// The hole's edge minus the band's front, in points, the smallest and the largest over the run (served so a film can check the margin); written only when a new extreme appears.
    private var holeRange: (lo: Double, hi: Double)?
    private func noteHole(_ d: Double) {
        let r = holeRange.map { (min($0.lo, d), max($0.hi, d)) } ?? (d, d)
        if let h = holeRange, h.lo == r.0, h.hi == r.1 { return }
        holeRange = (r.0, r.1)
        SendWaveCenter.shared.update(pane, id: id) { rec in rec.holeMinusFrontMinPt = r.0; rec.holeMinusFrontMaxPt = r.1 }
    }

    /// The travel begins: its clock starts NOW (the first display tick after `fire` adopted the wave), the frame counters and the meter's end start over, so the record's frames, max_frame_ms and
    /// front_at_ms are of the travel alone; the wait the user saw on the first frame is served.
    /// The drawn content's own box (global points), reported by the view: the first one of a run is served (its origin must be 0, 0 and its size the window's, with or without a keyboard).
    func contentBoxChanged(_ box: CGRect) {
        guard meter != nil, !contentSeen else { return }
        contentSeen = true
        SendWaveCenter.shared.update(pane, id: id) { r in r.contentX = Double(box.minX); r.contentY = Double(box.minY); r.contentW = Double(box.width); r.contentH = Double(box.height) }
    }

    private func startTravel(reason: String) {
        travelPending = false
        let now = CACurrentMediaTime()
        model.start = Date(); model.shotAt = now; model.held = false
        frontSeen = [Double?](repeating: nil, count: 4)
        meter?.restart()
        let waited = (now - pressAt) * 1000
        let (heldBusy, heldBusyAt) = SendWaveTurns.peek()          // the turns of the held wait, read before the restart clears them: the freeze after the first frame is the longest of them
        let rounds = calm
        SendWaveCenter.shared.update(pane, id: id) { r in r.travelStartedAfterPressMs = waited; r.travelStartReason = reason; r.heldMaxBusyMs = heldBusy; r.heldMaxBusyAtMs = heldBusyAt; r.calmRoundsAtStart = rounds; r.frames = 0; r.dropped = 0; r.maxFrameMs = 0 }
    }

    private func updateMask() {
        let tickAt = CACurrentMediaTime()
        let gap = lastMaskTick > 0 ? (tickAt - lastMaskTick) * 1000 : 0
        lastMaskTick = tickAt
        if travelPending {
            calm = (gap > 0 && gap <= 2 * SendWaveTuning.frameMs) ? calm + 1 : 0
            if calm >= 3 || tickAt - adoptedAt > 1.0 { startTravel(reason: calm >= 3 ? "calm" : "timeout") }          // the held first frame stands until then (at most a second after `fire`)
        }
        if let p = primed, CACurrentMediaTime() - p.at > Self.primeWindowS { primed = nil; finish("no send"); return }          // pressed, nothing sent: the wave ends at once (the display link's own clock)
        guard restView != nil, let start = model.start else { return }
        let t = SendWaveCenter.shared.holdT ?? (model.held ? 0 : min(max(Date().timeIntervalSince(start) / SendWaveTuning.durationS, 0), 1))
        let wd = max(SendWaveTuning.cyberBand * Double(model.reach), 1)
        let front = t * (Double(model.reach) + 2.5 * wd)                      // the shader's pace: even
        noteFront(front, ms: (CACurrentMediaTime() - model.shotAt) * 1000)
        // The hole's edge stands under the part of the band where the band's own picture is fully opaque (x from 0 to 1.5 bands, the shader's picA): 0.75 band ahead of the front, so a hole cut one or
        // two display frames early or late (21 pt a frame on a 910 pt run) still leaves no pixel of the still picture behind the band and none of the live screen ahead of it.
        let radius = front + 0.75 * wd
        noteHole(radius - front)
        let bounds = restContainer.bounds
        let path = CGMutablePath()
        path.addRect(bounds.insetBy(dx: -4, dy: -4))
        if radius > 0 { path.addEllipse(in: CGRect(x: model.origin.x - radius, y: model.origin.y - radius, width: 2 * radius, height: 2 * radius)) }
        CATransaction.begin(); CATransaction.setDisableActions(true)
        restMask.frame = bounds
        restMask.path = path
        CATransaction.commit()
    }

    private func showGlass(over window: UIWindow) {
        if glass == nil { prepare() }          // a send that came before any pane opened its warm-up (the test door): built here, on its own frame
        glass?.alpha = 1
        glass?.isHidden = false
    }

    private func finish(_ reason: String?) {
        primed = nil
        let wasRunning = meter != nil
        SendWaveCenter.shared.end(pane, id: id, interrupted: reason)
        meter?.stop(); meter = nil
        if wasRunning, let r = SendWaveCenter.shared.runs[pane], r.id == id { SendWavePerfLog.write(r) }
        let removedAt = (CACurrentMediaTime() - model.shotAt) * 1000
        SendWaveCenter.shared.update(pane, id: id) { r in r.overlayRemovedAtMs = removedAt }
        restView?.removeFromSuperview(); restView = nil
        model.held = false; travelPending = false
        model.shot = nil; model.start = nil
        glass?.isHidden = true                 // kept for the next wave: no window is built on a send's frame
    }

    static func keyWindow() -> UIWindow? {
        UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap(\.windows).first { $0.isKeyWindow && !($0 is Glass) }
    }

    /// The key's frame at the call: the probe's, else the kept one, else the passed one, else none. A frame whose origin lies outside the stage's bounds is REFUSED (a stale box: the
    /// closed Duo read (900, 274) on a 466-wide stage) and the next source is tried; the record names what was refused.
    private static func resolve(probe: CGRect?, kept: CGRect?, passed: CGRect?, bounds: CGRect) -> Start {
        var refused: [String] = []
        var box = CGRect.zero
        for (frame, source) in [(probe, "key at fire"), (kept, "key kept"), (passed, "passed")] {
            guard let b = frame, b.width > 0 else { continue }
            var st = from(b, source)
            if bounds.isEmpty || (st.origin.map { bounds.insetBy(dx: -1, dy: -1).contains($0) } ?? false) { st.refused = refused.joined(separator: ", "); st.refusedBox = box; return st }
            refused.append(source + " outside the bounds"); if box == .zero { box = b }
        }
        return Start(origin: nil, hole: .zero, source: "corner", refused: refused.joined(separator: ", "), refusedBox: box)
    }

    /// A frame the probe holds is ALREADY in the window's own points (its `.global` space is the screen's, the rig's scaled space included: the panes' builder read the record scaled twice on a
    /// shrunk stand-in at 0.42271): it is used as it stands, never scaled again. The record's places (origin, live box) are in the window's points, scaled once; a case divides by the frame's
    /// scale (`frame_scale`) once to read the stage's own points. The origin is the key's round end, the hole the key's frame.
    private static func from(_ b: CGRect, _ source: String) -> Start {
        let r = b
        return Start(origin: CGPoint(x: r.maxX - r.height / 2, y: r.midY), hole: SendWaveCenter.mutant == "freeze-button" ? .zero : r, source: source)
    }

    /// The corner is the last resort, used only when neither the call nor the caller gave a key frame.
    private static func place(_ s: Start, in window: UIWindow) -> (CGPoint, CGRect, String) {
        guard let o = s.origin else { return (CGPoint(x: window.bounds.maxX - 36, y: window.bounds.maxY - 64), .zero, "corner") }
        return (o, s.hole, s.source)
    }

    static func snapshot(_ window: UIWindow, scale: Double) -> UIImage? {
        let f = UIGraphicsImageRendererFormat()
        f.scale = min(CGFloat(scale), window.screen.scale)
        f.opaque = false
        // The keyboard stands in its own window, which a drawHierarchy of the key window leaves blank white: that rectangle is made TRANSPARENT in the picture, so the live screen (the keyboard going
        // down, or the new state) shows there instead of a white block.
        let keyboard = (window.windowScene?.windows ?? []).filter { String(describing: type(of: $0)).contains("Keyboard") && !$0.isHidden }.map { $0.frame.intersection(window.bounds) }
        return UIGraphicsImageRenderer(bounds: window.bounds, format: f).image { ctx in
            window.drawHierarchy(in: window.bounds, afterScreenUpdates: false)
            for k in keyboard where !k.isEmpty { ctx.cgContext.clear(k) }
        }
    }
}

/// The drawing on the glass: the picture under the cyber shader, redrawn every display frame for SENDWAVE_MS.
struct SendWavePhoneView: View {
    let model: SendWavePhoneStage.Model

    var body: some View {
        if let shot = model.shot, let start = model.start, model.size.width > 0 {
            TimelineView(.animation) { ctx in
                let t = SendWaveCenter.shared.holdT ?? (model.held ? 0 : min(max(ctx.date.timeIntervalSince(start) / SendWaveTuning.durationS, 0), 1))
                Image(uiImage: shot)
                    .resizable()
                    .interpolation(.high)            // the band's bitmap is half scale: read smoothly (a plain upscale shows square blocks at the key and stripes in bent text)
                    .antialiased(true)
                    .frame(width: model.size.width, height: model.size.height)
                    .layerEffect(SendWaveShader.cyber(t: t, size: model.size, origin: model.origin, hole: model.hole, dark: model.dark, reach: model.reach, hue: model.hue, restLayer: true),
                                 maxSampleOffset: SendWaveShader.cyberMaxOffset)
            }
            .frame(width: model.size.width, height: model.size.height)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { SendWavePhoneStage.shared.contentBoxChanged($0) }      // served: the drawn content's own box on the screen
            .ignoresSafeArea()
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)       // anchored at the window's top left: a host that is not yet at its final size shifts nothing
            .allowsHitTesting(false)
        }
    }
}
#endif
