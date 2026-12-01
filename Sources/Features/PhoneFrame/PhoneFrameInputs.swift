import Foundation
import SwiftUI

/// The rig's launch inputs for the frame (docs/lanes/iphone-plan.json todo mobile-frame-space; docs/IPHONE-DIGEST.md "RIG_* inputs").
/// Read ONLY in a test copy (WHOOSH_SOCKET_DIR set, the rig's test socket), as PhoneRigDelay reads its input: a build or a launch without the
/// test socket ignores every one of them, so the shipped app always lays out from the space the system gives it.
/// - `--layout-space <w>x<h>`: the space the app gets, in points (a Duo's measure on the ordinary iPhone rig device). No size is typed here.
/// - `--vertical-bar-edge leading|trailing`: the edge the system's vertical bar would stand on. The ordinary iPhone simulator reports none
///   (docs/lanes/duo-skill-read.md, change 3), so a test copy may be told it. The system's own value always wins (PhoneBarEdge.resolve).
/// - `--fold-band <pt>`, `--pose <word>`, `--outer-edge leading|trailing`: handed to the environment for the Duo parts (fold, upright,
///   split app); the frame itself only reports them.
/// - `--duo-column own|foot`: where the closed Duo's keys stand (PhoneDuoColumn); without it the one default of PhoneDuoColumn.defaultPlace.
/// - `--system-column <pt>`: on the ordinary iPhone rig, a REAL safe-area inset of that width at the `--vertical-bar-edge`, standing in for the
///   Duo's own column so `own` runs the same code path as on the device. The number lives in the launch input only.
struct PhoneFrameInputs: Equatable, Sendable {
    var space: CGSize?
    var barEdge: HorizontalEdge?
    var foldBand: CGFloat?
    var pose: String?
    var outerEdge: HorizontalEdge?
    var duoColumn: PhoneDuoColumn.Place?
    var systemColumn: CGFloat = 0

    static let none = PhoneFrameInputs()

    /// The inputs of this launch, read once.
    static let launch: PhoneFrameInputs = {
        #if os(macOS) || DEBUG   // root round 15e: no test name and no test engine in a Release iPhone build
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return .none }
        return parse(info.arguments)
        #else
        return .none
        #endif
    }()

    /// The parse alone (no environment test), so a launch argument list maps to one value.
    static func parse(_ args: [String]) -> PhoneFrameInputs {
        func value(_ flag: String) -> String? {
            guard let i = args.firstIndex(of: flag), i + 1 < args.count else { return nil }
            return args[i + 1]
        }
        var out = PhoneFrameInputs()
        out.space = value("--layout-space").flatMap(size)
        out.barEdge = value("--vertical-bar-edge").flatMap(edge)
        out.foldBand = value("--fold-band").flatMap(Double.init).map { CGFloat($0) }
        out.pose = value("--pose")
        out.outerEdge = value("--outer-edge").flatMap(edge)
        out.duoColumn = value("--duo-column").flatMap(PhoneDuoColumn.Place.init(rawValue:))
        out.systemColumn = value("--system-column").flatMap(Double.init).map { CGFloat(max(0, $0)) } ?? 0
        return out
    }

    /// "WxH" in points; nil for anything else (a zero or a negative side included).
    static func size(_ text: String) -> CGSize? {
        let parts = text.lowercased().split(separator: "x")
        guard parts.count == 2, let w = Double(parts[0]), let h = Double(parts[1]), w > 0, h > 0 else { return nil }
        return CGSize(width: w, height: h)
    }

    static func edge(_ text: String) -> HorizontalEdge? {
        switch text.lowercased() {
        case "leading": .leading
        case "trailing": .trailing
        default: nil
        }
    }

    static func word(_ edge: HorizontalEdge?) -> String {
        switch edge {
        case .leading: "leading"
        case .trailing: "trailing"
        case nil: ""
        }
    }
}

/// What the frame hands every screen below it: the space it laid the app in, the arrangement chosen for it, the edge of the side column
/// (nil: the keys stand in the foot bar), and the Duo inputs. Read by the Duo parts with `@Environment(\.phoneFrame)`.
struct PhoneFrameContext: Equatable, Sendable {
    var space: CGSize = .zero
    var arrangement: String = PhoneArrangementRule.stack
    var columnEdge: HorizontalEdge?
    /// With an edge reported, where the keys stand (`own` or `foot`); unused without one.
    var columnPlace: PhoneDuoColumn.Place = PhoneDuoColumn.defaultPlace
    var foldBand: CGFloat?
    var pose: String?
    var outerEdge: HorizontalEdge?
}

private struct PhoneFrameContextKey: EnvironmentKey {
    static let defaultValue = PhoneFrameContext()
}

extension EnvironmentValues {
    var phoneFrame: PhoneFrameContext {
        get { self[PhoneFrameContextKey.self] }
        set { self[PhoneFrameContextKey.self] = newValue }
    }
}
