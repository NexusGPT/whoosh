import Foundation

/// The split-app rule on the socket (docs/IPHONE-CONTRACT.md "Ids"). Listed in FeatureRegistry.all by the lead (this part's outside-owns patch).
/// - `rows iphone-duo-splitapp.state`: the outer edge handed in, the edge the rule gives, the edge the frame drew its column on, the arrangement,
///   whether the half rule decided (`beside`), and where the app's box stands against the space (`content_side`: the side the column leaves it on).
/// This part has no control of its own: the keys are the screen on top's, drawn by the frame (PhoneFrameKeys); no click is registered here.
public enum DuoSplitAppFeature: FeatureModule {
    public static let id = "duo-splitapp"

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        ["iphone-duo-splitapp.state": { _ in [DuoSplitAppProbe.state()] }]
    }
}

@MainActor
enum DuoSplitAppProbe {
    static func state() -> ControlRow {
        let s = PhoneFrameState.shared
        let ctx = s.context
        let input = PhoneFrameInputs.launch
        let rule = DuoSplitAppEdge.resolve(system: s.systemEdge, barInput: input.barEdge, outer: ctx.outerEdge, arrangement: ctx.arrangement)
        var row: ControlRow = ["ax": "iphone-duo-splitapp.state", "outer_edge": PhoneFrameInputs.word(ctx.outerEdge), "rule_edge": PhoneFrameInputs.word(rule),
                               "frame_edge": PhoneFrameInputs.word(ctx.columnEdge), "arrangement": ctx.arrangement]
        row["beside"] = DuoSplitAppEdge.besideApp(system: s.systemEdge, barInput: input.barEdge, outer: ctx.outerEdge, arrangement: ctx.arrangement)
        // The app's box against the WHOLE box the frame was given (the test space, else the space and the column): it starts after the column on
        // the leading side, ends before it on the trailing side (points, the frame's scale undone). The 16:2x run measured it against the frame's
        // own space, which the column has already left: 0 and 0 whatever the side (the frame draws from the window's leading edge).
        let sc = s.scale > 0 ? s.scale : 1
        let column = ctx.columnEdge == nil ? 0 : (input.systemColumn > 0 ? input.systemColumn : PhoneMetrics.columnWidth)
        let whole = input.space?.width ?? (ctx.space.width + column)
        let left = s.content.minX / sc, right = whole - s.content.maxX / sc
        row["content_left_pt"] = Double(left); row["content_right_pt"] = Double(right)
        row["content_side"] = left > right + 1 ? "leading" : (right > left + 1 ? "trailing" : "")
        return row
    }
}
