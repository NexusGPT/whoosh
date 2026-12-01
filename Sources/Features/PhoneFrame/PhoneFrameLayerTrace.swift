import Foundation

/// When the frame's column layer and foot layer come and go, and why (the lead, dev-9a7fc0349: three copies of one key id, two live; "why that
/// layer leaves at all" served, whatever the fix does). Served as `layer_events`: the last twelve [layer, event, reason, ms ago], an event being
/// "shown" or "hidden" (the frame's condition changed; the reason names the inputs then) or "appear" or "disappear" (a view instance came or
/// went; a view that comes or goes with no condition change names a new identity). `foot_layers`: the foot views alive now; `bar_base_h`: the
/// bar's base's laid height (the bar host lays its content even when the key set is nil). Plain statics, never observed.
@MainActor
enum PhoneFrameLayerTrace {
    private static var events: [(layer: String, event: String, reason: String, at: Date)] = []
    private(set) static var footLayers = 0
    private(set) static var barBase: Double = -1

    static func note(_ layer: String, _ event: String, _ reason: String) {
        events = Array((events + [(layer, event, reason, Date())]).suffix(12))
        if layer == "foot", event == "appear" { footLayers += 1 }
        if layer == "foot", event == "disappear" { footLayers -= 1 }
    }
    static func base(_ h: CGFloat) { barBase = Double(h) }

    static func rows() -> [[String]] {
        let now = Date()
        return events.map { [$0.layer, $0.event, $0.reason, String(Int(now.timeIntervalSince($0.at) * 1000))] }
    }
}
