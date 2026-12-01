import Foundation

/// UNIT T6.1 (the lead's order of 28 Nov; the owner; the search's open: one pass of 422 to 511 ms with few bodies
/// run): named points of a main turn, each the ms since the turn's wake (PhoneActLog's clock, handed at the wake and at the turn's end), so the
/// act line splits its pass. One Int per point in a table made once; no string in the turn (the word is made at the line's write); -1: the point
/// did not come in that turn. The last act line's marks are kept for rows iphone-frame.loop.
enum PhoneActMark: Int, CaseIterable {
    case openEnd, searchBody, focusAsked, focusOn, kbdNote, lastBody, landed

    var word: StaticString {
        switch self {
        case .openEnd: return "open_end"
        case .searchBody: return "search_body"
        case .focusAsked: return "focus_asked"
        case .focusOn: return "focus_on"
        case .kbdNote: return "kbd_note"
        case .lastBody: return "last_body"
        case .landed: return "landed"
        }
    }
}

@MainActor
enum PhoneActMarks {
    private static let names = PhoneActMark.allCases.count
    private static var now = [Int](repeating: -1, count: names)
    private static var kept = [Int](repeating: -1, count: names)
    /// The turn holds a mark already: `PhoneBodies.ran` stamps `last_body` only then (no clock read in a turn with no mark).
    private(set) static var armed = false
    private static var keptAny = false
    private static var wakeAt: CFAbsoluteTime = 0

    /// The turn begins (PhoneActLog's wake, and the end of the turn before): every point back to -1.
    static func reset(_ at: CFAbsoluteTime) {
        wakeAt = at
        guard armed else { return }
        for i in 0..<names where now[i] != -1 { now[i] = -1 }
        armed = false
    }

    /// A point came: its ms since the wake (the first time only, except `last_body`, which keeps the latest).
    static func mark(_ m: PhoneActMark) {
        guard wakeAt > 0, m == .lastBody || now[m.rawValue] < 0 else { return }
        now[m.rawValue] = Int(((CFAbsoluteTimeGetCurrent() - wakeAt) * 1000).rounded())
        armed = true
    }

    /// The act line's tail: nothing for a turn with no mark; else every point, -1 for one that did not come, and the search's focus way.
    /// Only letters, digits, `_`, `:`, `,` and `-` (an Int printed by `\(Int)`).
    static var word: String {
        guard armed else { return "" }
        for i in 0..<names { kept[i] = now[i] }
        keptAny = true
        return " marks=" + PhoneActMark.allCases.map { "\($0.word):\(now[$0.rawValue])" }.joined(separator: ",") + " focus_way=" + SearchPhoneFocusWay.word
    }

    /// rows iphone-frame.loop: the last act line's marks, [[name, ms]], and the focus way.
    static var fields: [String: Any] {
        ["act_marks": keptAny ? PhoneActMark.allCases.map { ["\($0.word)", kept[$0.rawValue]] as [Any] } : [], "focus_way": SearchPhoneFocusWay.word]
    }
}

extension PhoneActLog {
    /// UNIT T6.1: a named point of this turn (PhoneActMarks).
    static func mark(_ m: PhoneActMark) { PhoneActMarks.mark(m) }
}
