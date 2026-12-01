import Foundation

/// The open mail part's own doors, run by their ids: this part composes the closed Duo's keys from them and copies no act
/// (ThreadPhoneFeature.clickTargets: `iphone-thread.back`, `.prev`, `.next`; ThreadMoreActs: the More list's `snooze` row).
@MainActor
enum DuoDoors {
    static let back = "iphone-thread.back"
    static let previous = "iphone-thread.prev"
    static let next = "iphone-thread.next"
    static let snooze = "snooze"
    static let label = "label"

    /// A door of the open mail by its click id; false when the part has no such door.
    @discardableResult
    static func open(_ id: String, _ m: AppModel) -> Bool { ThreadPhoneFeature.clickTargets()[id]?(m) ?? false }

    /// A row of the open mail's More list by its id (Snooze has no door of its own: it is that row, which opens the snooze sheet).
    @discardableResult
    static func more(_ id: String, _ m: AppModel) -> Bool { ThreadMoreActs.all.first { $0.0 == id }?.1(m) ?? false }
}
