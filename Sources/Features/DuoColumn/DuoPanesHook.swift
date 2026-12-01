import Foundation

/// The seam the panes part (Sources/Features/DuoPanes, the frame's helper) fills: the opened Duo's "Hide list" act (board O1). This part never
/// calls into the panes part's files; while `hideList` is nil the key is not drawn (DuoMailKeys), so no key is dead.
@MainActor
enum DuoPanesHook {
    /// Hides the list beside the mail; the panes part sets it from its registration. True when the list was hidden.
    static var hideList: (@MainActor () -> Bool)?
    /// Whether the list is hidden now; the panes part sets it beside `hideList`. The key then says "Show list" (lead's decision, 20 Nov: the
    /// drawing gives no word for that state). Nil reads as shown.
    static var listHidden: (@MainActor () -> Bool)?

    /// The key's word for the list's state.
    static var word: String { (listHidden?() ?? false) ? "Show list" : "Hide list" }
}
