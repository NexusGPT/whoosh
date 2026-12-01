#if os(iOS)
import UIKit

/// What the first send would otherwise pay on its own frames, paid once, AWAY from the reply's opening and from every press: the shader pipeline (SendWaveShader.warm, off the main thread),
/// the glass drawn once, one system snapshot of the window and one small bitmap of it. Each of those is its own turn on its own display tick (never two in one frame), and a step runs only
/// while the page stands at rest: the frame's cover is not moving (`PhoneFrameState.coverMoving`, `coverClosing`, PhoneFrameState.swift) and the keyboard's top and height have not changed for
/// two display ticks (`keyboardTop`, `keyboardHeight`, the same file: the frame serves no "keyboard moving" flag, so its own two numbers are compared across ticks). No timer: the display
/// link is the screen's own clock. A send that begins first owns the glass and runs as it always did (the first-send path before this class existed): the rehearsal stops, nothing waits.
/// Nothing it draws can be seen: the glass holds a clear picture of the press's own size under the shader (alpha 0 everywhere), and the system snapshot and the bitmap are dropped in the line that takes them.
@MainActor final class Rehearsal: NSObject {
    private unowned let stage: SendWavePhoneStage
    private let appeared = CACurrentMediaTime()
    private var link: CADisplayLink?
    private var step = 0, still = 0, shown = false
    private var keyboard: (CGFloat, CGFloat)?
    /// Served in `rows iphone-sendwave.state`: when the first step ran (ms after the pane appeared), the whole rehearsal's main-thread time, and its longest single turn.
    var beganAtMs = 0.0, totalMs = 0.0, maxTurnMs = 0.0
    /// Each step's own main-thread time (ms), in the order: the clear picture, the glass shown, the system snapshot, the small bitmap, the glass hidden.
    var stepMs: [Double] = []
    private var picture: UIImage?

    init(stage: SendWavePhoneStage) {
        self.stage = stage
        super.init()
        Task { await SendWaveShader.warm() }
        let l = CADisplayLink(target: self, selector: #selector(tick))
        l.add(to: .main, forMode: .common)
        link = l
    }

    private func stop() { link?.invalidate(); link = nil }

    @objc private func tick() {
        guard stage.meter == nil else { stop(); return }               // a send began: it owns the glass and runs as before
        let f = PhoneFrameState.shared
        let now = (f.keyboardTop, f.keyboardHeight)
        let moved = keyboard.map { $0 != now } ?? false
        keyboard = now
        if f.coverMoving || f.coverClosing || moved || !SendWaveShader.isWarm {
            still = 0
            if shown { stage.rehearseHide(); shown = false; step = 1 }      // motion began mid-way: the glass goes at once, the steps start over at rest
            return
        }
        still += 1
        if still < 2 { return }
        still = 0
        let t0 = CACurrentMediaTime()
        if totalMs == 0 && step == 0 { beganAtMs = (t0 - appeared) * 1000 }
        switch step {
        case 0: picture = stage.rehearsalPicture()
        case 1: stage.rehearseShow(picture); shown = true
        case 2: _ = stage.restSnapshotForWarming()
        case 3: _ = stage.bitmapForWarming()
        default: stage.rehearseHide(); shown = false; stage.rehearsed = true; stop()
        }
        let ms = (CACurrentMediaTime() - t0) * 1000
        totalMs += ms; maxTurnMs = max(maxTurnMs, ms); stepMs.append(ms)
        step += 1
    }
}

extension SendWavePhoneStage {
    func startRehearsal() {
        guard !rehearsed, rehearsal == nil else { return }
        rehearsal = Rehearsal(stage: self)
    }

    /// The clear picture of the press's own size (its own step: allocating it is a turn of its own).
    fileprivate func rehearsalPicture() -> UIImage? {
        guard let window = Self.keyWindow() else { return nil }
        let f = UIGraphicsImageRendererFormat(); f.scale = SendWaveTuning.turnSnapshotScale; f.opaque = false
        return UIGraphicsImageRenderer(size: window.bounds.size, format: f).image { _ in }      // clear: the glass draws nothing anyone can see, but its texture and pass are the ones the first send needs
    }

    fileprivate func rehearseShow(_ picture: UIImage?) {
        guard let glass, let window = Self.keyWindow() else { return }
        let size = window.bounds.size
        model.size = size; model.origin = CGPoint(x: size.width / 2, y: size.height / 2); model.hole = .zero
        model.reach = Double(hypot(size.width, size.height)) / 2; model.dark = window.traitCollection.userInterfaceStyle == .dark; model.hue = hue
        model.shot = picture
        model.start = Date(); model.shotAt = CACurrentMediaTime()
        glass.alpha = 0.01; glass.frame = window.bounds; glass.isHidden = false; glass.layoutIfNeeded()
    }

    fileprivate func rehearseHide() {
        guard meter == nil else { return }
        glass?.isHidden = true; glass?.alpha = 1
        model.shot = nil; model.start = nil
    }

    /// The window's own snapshot view of the page at rest, taken to pay its first cost and dropped in the same line: it is never added to a view, nothing of it is ever shown.
    fileprivate func restSnapshotForWarming() -> Bool { Self.keyWindow()?.snapshotView(afterScreenUpdates: false) != nil }

    /// The press's bitmap path at a quarter scale (a quarter of the pixels: well under a frame), dropped at once.
    fileprivate func bitmapForWarming() -> Bool { Self.keyWindow().flatMap { Self.snapshot($0, scale: 0.25) } != nil }
}
#else
final class Rehearsal { var beganAtMs = 0.0, totalMs = 0.0, maxTurnMs = 0.0, stepMs: [Double] = [] }       // the Mac has no phone glass: only the state row's type
#endif
