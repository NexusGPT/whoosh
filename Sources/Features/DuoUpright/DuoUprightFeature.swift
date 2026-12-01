import SwiftUI

/// The upright split on the socket (docs/IPHONE-CONTRACT.md "Ids"). Listed in FeatureRegistry.all by the lead (outside-owns patch).
/// - `rows iphone-duo-upright.state`: the arrangement the frame reports, whether the split is drawn, the two halves' boxes (global points), the side
///   column's width, the mail the upper half shows and the row the list has selected.
/// The part draws no control of its own: its two halves are the inbox's and the open mail's screens, whose controls their parts register.
public enum DuoUprightFeature: FeatureModule {
    public static let id = "duoupright"

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        ["iphone-duo-upright.state": { m in [DuoUprightProbe.state(m)] }]
    }

    /// TEST DOORS (unit D1b): the list put at a rest place over an open mail, as the grip's settle does; refused where the place does not stand
    /// (half folded: no full) or with no mail on top.
    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        var doors: [String: (AppModel) -> Bool] = [:]
        for rest in [DuoUprightRise.Rest.down, .fold, .full] {
            doors["iphone-duo-upright.test.rise.\(rest.rawValue)"] = { _ in
                guard DuoUprightRise.shared.mailOnTop, DuoUprightRise.shared.places.contains(rest) else { return false }
                DuoUprightRise.shared.settle(to: rest); return true
            }
        }
        return doors
    }
}

@MainActor
enum DuoUprightProbe {
    static func state(_ m: AppModel) -> ControlRow {
        let f = DuoUprightFrames.shared
        let ctx = PhoneFrameState.shared.context
        // the mail half is the root's one stack (PhoneSideStack): its box, its head row included; the list half is the side pane
        let mail = PhoneFrameState.shared.stackBox
        var row: ControlRow = ["ax": "iphone-duo-upright.state", "arrangement": ctx.arrangement, "surface": m.surface]
        row["split"] = mail != .zero && f.list.height > 0 && ctx.arrangement == PhoneArrangementRule.uprightSplit
        row["mail_y"] = Double(mail.minY); row["mail_h"] = Double(mail.height); row["mail_w"] = Double(mail.width)
        row["list_y"] = Double(f.list.minY); row["list_h"] = Double(f.list.height); row["list_w"] = Double(f.list.width)
        row["column_w"] = Double(PhoneFrameState.shared.column.width)
        row["edge"] = PhoneFrameInputs.word(ctx.columnEdge)
        row["mail_id"] = ThreadPhoneState.shared.target(m) ?? ""
        row["selected"] = m.focusedMessageId ?? ""
        row["top"] = PhoneRouter.shared.nav.top.map { "\($0)" } ?? "mailboxes"
        // unit D1b: the rise and its rest, the bottom field, and in global points the list's top, the field's top and the cut (the fold rest)
        let r = DuoUprightRise.shared, k = PhoneFrameState.shared.scale
        row.merge(DuoUprightRise.shared.fields) { a, _ in a }
        row["list_top_y"] = Double(f.list.minY + (r.mailOnTop ? DuoUprightRise.grip * k : 0)); row["field_y"] = Double(f.list.maxY - r.room * k)
        let c = DuoUprightView.cut(height: ctx.space.height, band: DuoFoldInputs.band(for: ctx.space))
        row["cut_y"] = Double(mail.minY + (c.mail + c.gap) * k)
        return row
    }
}
