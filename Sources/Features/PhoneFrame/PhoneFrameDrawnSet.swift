import SwiftUI

/// WHAT THE FRAME DRAWS NOW, for a served listing (the lead's rulings R1 and R2 of 24 Nov: the owner's opened Duo with no account drew "No
/// conversation open", then a second "Search or type a command" under it, and the inbox's Mailboxes, Filter, Select and Compose in the side
/// column beside the list pane's own). PhoneFrame.framed decides with the same three values (`keys`, `own`, `footShown`): the column stands
/// when `own` is set, the foot when `footShown` is; while a Duo part's reader's half is empty (PhonePanes.readerEmpty) neither is. Kept as
/// the frame's own lines (their texts are read by the frame's look checks), read here for the Duo parts' row `iphone-duo.drawn`.
@MainActor
enum PhoneFrameDrawnSet {
    struct Drawn {
        /// The key set the frame holds (the screen whose keys the bar and the column draw).
        let keys: PhoneKeySet?
        /// The column's keys, top to bottom, the field's key at its foot; empty with no column.
        let column: [PhoneKey]
        /// The foot's keys, left to right, the field included; empty with no foot.
        let foot: [PhoneKey]
    }

    static func now() -> Drawn {
        let ctx = PhoneFrameState.shared.context
        let footOf = PhoneFrameKeys.footSurface
        let keys = PhoneFrameKeys.keys(for: footOf)
        let own = keys == nil || ctx.columnPlace != .own || PhonePanes.readerEmpty() ? nil : ctx.columnEdge
        let footShown = keys.map { k in !PhoneArrangementRule.panesDrawFeet(ctx.arrangement, top: PhoneRouter.shared.nav.top) && (own != nil || k.drawsFoot) } ?? false && !PhoneFrameFeature.listPaneDrawsFoot(of: footOf, ctx)
        guard let keys else { return Drawn(keys: nil, column: [], foot: []) }
        let column = own == nil ? [] : keys.column.compactMap { $0 } + (keys.fieldKey.map { [$0] } ?? [])
        // with the column the foot holds the field alone (PhoneOwnFoot); else the bar's three places (PhoneFootBar)
        let foot = !footShown ? [] : (own != nil ? (keys.field.map { [$0] } ?? []) : keys.foot)
        return Drawn(keys: keys, column: column, foot: foot)
    }
}
