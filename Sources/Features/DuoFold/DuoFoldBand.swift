import SwiftUI
#if os(iOS)
import UIKit
#endif

/// The fold's band and the pose, as the test tool injects them (`--fold-band <from>-<to>` in points along the space's long side, `--pose <word>`).
/// Read only in a test copy, as PhoneFrameInputs does. No size is typed here: the band is a pair of numbers handed in, and the regions are what is left of
/// the space around it (docs/lanes/iphone-plan.json todo mobile-duo-fold, O5).
struct DuoFoldBand: Equatable, Sendable {
    var from: CGFloat
    var to: CGFloat
    /// The axis the band's extent runs along: set by a rectangle (its thin side), nil for a bare pair (then the space's long side decides).
    var along: Axis? = nil
    var width: CGFloat { max(0, to - from) }

    /// "455.5-495.5"; nil for anything else (an empty or reversed pair included).
    static func parse(_ text: String) -> DuoFoldBand? {
        if text.contains(",") { return rect(text) }
        let parts = text.split(separator: "-", omittingEmptySubsequences: false)
        guard parts.count == 2, let a = Double(parts[0]), let b = Double(parts[1]), b > a, a >= 0 else { return nil }
        return DuoFoldBand(from: CGFloat(a), to: CGFloat(b))
    }

    /// The rig's form "X,Y,WxH" (RIG_FOLD_BAND): a strip as thin as its short side; a tall one cuts the x axis, a wide one the y axis.
    static func rect(_ text: String) -> DuoFoldBand? {
        let p = text.split(separator: ",", omittingEmptySubsequences: false)
        guard p.count == 3, let x = Double(p[0]), let y = Double(p[1]) else { return nil }
        let wh = p[2].split(separator: "x")
        guard wh.count == 2, let w = Double(wh[0]), let h = Double(wh[1]), w > 0, h > 0 else { return nil }
        return h > w ? DuoFoldBand(from: CGFloat(x), to: CGFloat(x + w), along: .horizontal) : DuoFoldBand(from: CGFloat(y), to: CGFloat(y + h), along: .vertical)
    }

    /// The band along the long side of the space: across x on a wide space (a book fold), across y on a tall one.
    static func axis(of space: CGSize) -> Axis { space.width >= space.height ? .horizontal : .vertical }

    /// The two regions around the band, along `axis`, in points from the space's start edge: (start, length) each.
    func regions(along length: CGFloat) -> (CGFloat, CGFloat, CGFloat, CGFloat) { (0, min(from, length), min(to, length), max(0, length - to)) }

    /// A frame (in the space's own coordinates) meets the band: its extent along `axis` overlaps (from, to).
    func meets(_ frame: CGRect, axis: Axis) -> Bool {
        let lo = axis == .horizontal ? frame.minX : frame.minY
        let hi = axis == .horizontal ? frame.maxX : frame.maxY
        return hi > from && lo < to
    }
}

enum DuoFoldInputs {
    struct Launch: Equatable, Sendable { var band: DuoFoldBand?; var pose: String? }

    static let launch: Launch = {
        #if os(macOS) || DEBUG
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return Launch() }
        return parse(info.arguments)
        #else
        return Launch()
        #endif
    }()

    static func parse(_ args: [String]) -> Launch {
        func value(_ flag: String) -> String? {
            guard let i = args.firstIndex(of: flag), i + 1 < args.count else { return nil }
            return args[i + 1]
        }
        return Launch(band: value("--fold-band").flatMap(DuoFoldBand.parse), pose: value("--pose"))
    }

    /// The half-folded pose: a test copy's `--pose` when it gives one (the test's override: `half`, the rig's `half-open`, or a hinge angle near
    /// the middle of its range), else THE SYSTEM'S HINGE partly open (DuoFoldHinge, iOS 27.1; the lead, 22 Nov).
    @MainActor static var halfFolded: Bool {
        if let p = launch.pose?.lowercased() {
            if p == "half" || p == "half-open" { return true }
            return Double(p).map { $0 > 45 && $0 < 135 } ?? false
        }
        return DuoFoldHinge.shared.status == .partlyOpen
    }

    /// Where the pose comes from: "input" (the test's `--pose`) or "system" (the hinge).
    static var poseSource: String { launch.pose == nil ? "system" : "input" }

    /// The fold's band for a space: the test's `--fold-band` when given (its override); else, with the SYSTEM'S hinge partly open, a band
    /// DuoFoldMetrics.bandWidth wide centred ON THE FOLD (foldCenter: the SCREEN's middle along the fold's axis, in the view's own points; a
    /// wide space folds on a vertical line, a tall one on a horizontal line); else none.
    @MainActor static func band(for space: CGSize) -> DuoFoldBand? {
        if let b = launch.band { return b }
        guard launch.pose == nil, DuoFoldHinge.shared.status == .partlyOpen else { return nil }
        let along = foldAxis(space)
        let length = restLength(along, space)
        let w = min(DuoFoldMetrics.bandWidth, length)
        let from = foldCenter(along, space) - w / 2
        return DuoFoldBand(from: from, to: from + w, along: along)
    }

    /// THE FOLD'S PLACE, in the view's own points along `along`: the SCREEN's middle less the space's place on the screen (the lead, dev-77ab7d081
    /// on the real Duo upright: the band centred in the SAFE space, 82 above and 34 below, stood at 499.5 on the screen for a fold at 475.5).
    /// The system serves no place for the fold (UIHingeInteraction.Update carries the hinge's status and angle only), so the fold is the
    /// screen's middle. THE SCREEN IS THE APP'S WINDOW (global points are the window's: origin 0, the device's whole size): dev-0fcaafead, the
    /// frame's clear layer (PhoneFrameState.screen) reported the SAFE space (y 82, 835 high at rest, 373.67 with the keyboard up), so the band
    /// read from it never moved and followed the keyboard. The space's place and scale are the frame's (PhoneFrameState.origin, .scale).
    /// No window (off the phone): the middle of the space at rest (restLength, foldShift). The path and the box are kept for the state row.
    @MainActor static func foldCenter(_ along: Axis, _ space: CGSize) -> CGFloat {
        let s = PhoneFrameState.shared
        let k = s.scale > 0 ? s.scale : 1
        guard let screen = screenBox, screen.width > 0, screen.height > 0 else {
            foldRead = ("rest", .zero)
            let rest = restLength(along, space)
            return rest / 2 + (along == .vertical ? foldShift(space) : 0)
        }
        foldRead = ("window", screen)
        return along == .vertical ? (screen.midY - s.origin.y) / k : (screen.midX - s.origin.x) / k
    }
    /// THE SCREEN'S BOX: the bounds of the window the phone's root draws in, as root's anchor records it (PhoneWindowAnchor, root/frame
    /// e678e950a: a clear view in the root's background, the window it moved into). No walk of the app's scenes or key window (the
    /// Duo rules: a global window read is red; the lead's ruling, 22 Nov). Global points are the window's: origin 0, the device's size.
    @MainActor static var screenBox: CGRect? {
        #if os(iOS)
        return PhoneWindowAnchor.window?.bounds
        #else
        return nil
        #endif
    }

    /// The path foldCenter took last ("window" or "rest") and the screen box it read, served in `duo-fold.band` (fold_path, fold_screen).
    @MainActor static var foldRead: (path: String, box: CGRect) = ("", .zero)

    /// The fold's axis for a space: the test's band's own, else the SCREEN's shape (PhoneFrameState.screen; the space's while it is not
    /// measured): higher than wide, the fold is horizontal (upright), wider than high, vertical (the book). Never the app's space alone: with
    /// the keyboard up the upright space is wider than high (upright-u2 on the real Duo) and the fold would turn to its book form.
    @MainActor static func foldAxis(_ space: CGSize) -> Axis {
        if let a = launch.band?.along { return a }
        // THE TALLEST SHAPE among the readings of the whole screen (upright-u4 on the real Duo, build 5d173a336: with the keyboard up the stack
        // still took half the width: a reading of the screen that shrinks with the keyboard turns the upright screen into a wide one): the
        // app's window (screenBox: the root's anchor's window), the frame's clear layer (PhoneFrameState.screen), and the app's space with the keyboard's
        // room given back. The keyboard only ever takes height away, so the tallest of them is the screen's own shape.
        let s = PhoneFrameState.shared
        let rest = CGSize(width: space.width, height: space.height + max(0, s.keyboardHeight) / (s.scale > 0 ? s.scale : 1))
        let readings = [screenBox?.size, s.screen.size, rest].compactMap { $0 }.filter { $0.width > 0 && $0.height > 0 }
        let tallest = readings.max { $0.height / $0.width < $1.height / $1.width } ?? space
        return DuoFoldBand.axis(of: tallest)
    }

    /// THE FOLD DOES NOT MOVE WITH THE KEYBOARD: along y, the TALLEST height the space has had at its present width (the keyboard only ever
    /// takes height, never width). Not the space plus the keyboard's height (5c8d1530d: keyboard_h 350 holds 34 the space never lost, the band
    /// read 414.5-454.5), and not the height read while the frame's keyboard height reads 0 (9052aee04, dev-b4f387577: the space shrank to 519
    /// BEFORE the keyboard's height was written, 519 was kept as the rest, and the band read 239.5-279.5 under a keyboard of 495.5).
    @MainActor static func restLength(_ along: Axis, _ space: CGSize) -> CGFloat {
        guard along == .vertical else { return space.width }
        let key = Int((space.width * 2).rounded())   // the width to the half point: one rest per width (upright, closed, opened)
        let rest = max(restHeights[key] ?? 0, space.height)
        if rest > 0 { restHeights[key] = rest }
        return rest
    }
    @MainActor private static var restHeights: [Int: CGFloat] = [:]

    /// THE FOLD IS A PLACE ON THE SCREEN, the space's points move (dev-b4f387577 on the real Duo: with the keyboard of 495.5 the frame's
    /// origin, the space's place on the screen (PhoneFrameState.origin), stood at 82; the band kept in the space's points went down with it):
    /// the space's top on the screen is kept while the space has its rest height at its width, and the fold, counted from that top at rest,
    /// is turned back into the space's points of the moment. 0 at rest. Call after restLength (it keeps the rest height).
    @MainActor static func foldShift(_ space: CGSize) -> CGFloat {
        let s = PhoneFrameState.shared
        let key = Int((space.width * 2).rounded())
        if space.height >= (restHeights[key] ?? 0) - 0.5 { restOriginY[key] = s.origin.y }
        return ((restOriginY[key] ?? s.origin.y) - s.origin.y) / (s.scale > 0 ? s.scale : 1)
    }
    @MainActor private static var restOriginY: [Int: CGFloat] = [:]

    /// Where the band comes from: "input", "middle" (the hinge's rule) or "none".
    @MainActor static func bandSource(for space: CGSize) -> String {
        launch.band != nil ? "input" : (band(for: space) != nil ? "middle" : "none")
    }
}
