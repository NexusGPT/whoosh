import CoreGraphics

/// The duo-column part's numbers. No Duo size is here: the column's place comes from the space the app gets (PhoneFrameContext).
enum DuoColumnMetrics {
    /// M2's guard: the Undo key ignores a press this soon after Send, so a second quick press does not take the send back by accident. The
    /// number is the design's (board M2: "The number is mine, to set on a phone"); it waits for its docs/CONSTANTS.md row (outside this part).
    static let undoGuardMs = 300
    /// M8's card: the drawn width (board `.jog`, 262) is the phone list's two-line row width; it is the kit's card measure, not a Duo size.
    static let cardWidth: CGFloat = 262
    /// M8's card: the mail's emblem at the drawing's size (board `.jog .emw.big`, `svg.emb` 44 by 44), centred on the card's height.
    static let cardEmblem: CGFloat = 44
}

/// The closed Duo's column is up: the system reports its vertical bar and the keys stand in the app's own column (PhoneDuoColumn `own`).
@MainActor
enum DuoColumnMode {
    static var column: Bool {
        let c = PhoneFrameState.shared.context
        return c.columnEdge != nil && c.columnPlace == .own
    }

    /// The opened Duo: the list and the mail side by side (the frame's arrangement word, never a size).
    static var twoPanes: Bool { PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes }
}
