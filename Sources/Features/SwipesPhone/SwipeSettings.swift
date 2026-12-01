import Foundation

/// The four swipes of a row. The slot's word is the raw value (`right-short`), which is also the end of the act's socket id
/// (`iphone-inbox.list.row.0.swipe.right-short`).
public enum SwipeSlot: String, CaseIterable, Sendable {
    case rightShort = "right-short", rightLong = "right-long", leftShort = "left-short", leftLong = "left-long"

    /// The slot named as Settings, Swipes lists it (screen 64).
    public var title: String {
        switch self {
        case .rightShort: Words.text("Right, short")
        case .rightLong: Words.text("Right, long")
        case .leftShort: Words.text("Left, short")
        case .leftLong: Words.text("Left, long")
        }
    }

    public var rightward: Bool { self == .rightShort || self == .rightLong }
    public var isLong: Bool { self == .rightLong || self == .leftLong }

    public static func of(rightward: Bool, long: Bool) -> SwipeSlot {
        switch (rightward, long) {
        case (true, false): .rightShort
        case (true, true): .rightLong
        case (false, false): .leftShort
        case (false, true): .leftLong
        }
    }
}

/// The owner's four picks, kept on this device (a layout state, like the Mailboxes selection).
public struct SwipeSettings: Equatable, Sendable {
    public var rightShort: SwipeAction
    public var rightLong: SwipeAction
    public var leftShort: SwipeAction
    public var leftLong: SwipeAction
    public static let standard = SwipeSettings(rightShort: .archive, rightLong: .read, leftShort: .snooze, leftLong: .label)

    public func action(_ slot: SwipeSlot) -> SwipeAction {
        switch slot {
        case .rightShort: rightShort
        case .rightLong: rightLong
        case .leftShort: leftShort
        case .leftLong: leftLong
        }
    }

    public mutating func set(_ slot: SwipeSlot, _ action: SwipeAction) {
        switch slot {
        case .rightShort: rightShort = action
        case .rightLong: rightLong = action
        case .leftShort: leftShort = action
        case .leftLong: leftLong = action
        }
    }

    /// The two-swipe names of the first inbox: the short ones.
    public var leading: SwipeAction { get { rightShort } set { rightShort = newValue } }
    public var trailing: SwipeAction { get { leftShort } set { leftShort = newValue } }

    static func key(_ slot: SwipeSlot) -> String { "swipes." + slot.rawValue }
    static let legacyLeadingKey = "inboxphone.swipe.leading"
    static let legacyTrailingKey = "inboxphone.swipe.trailing"

    /// A pick stored by the first inbox (two swipes) still counts for its short slot.
    static func load(_ d: UserDefaults = .standard) -> SwipeSettings {
        func pick(_ slot: SwipeSlot, _ legacy: String?) -> SwipeAction {
            let raw = d.string(forKey: key(slot)) ?? legacy.flatMap { d.string(forKey: $0) }
            return raw.flatMap(SwipeAction.init(rawValue:)) ?? standard.action(slot)
        }
        return SwipeSettings(rightShort: pick(.rightShort, legacyLeadingKey), rightLong: pick(.rightLong, nil),
                             leftShort: pick(.leftShort, legacyTrailingKey), leftLong: pick(.leftLong, nil))
    }

    func save(_ d: UserDefaults = .standard) {
        for slot in SwipeSlot.allCases { d.set(action(slot).rawValue, forKey: Self.key(slot)) }
    }
}
