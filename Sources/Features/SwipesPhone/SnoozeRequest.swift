import Foundation
import Observation

/// One line of the Snooze sheet (screen 30): its word, its sign, the time it stands for and the core's word for it.
struct SnoozeChoice: Identifiable {
    let id: String          // later-today, tomorrow, weekend, next-week
    let title: String
    let symbol: String
    let date: Date
    let when: SnoozeWhen

    /// This weekend is Saturday morning: the core has no word for it, so it goes as a time.
    private static let saturday = 7
    private static let weekendHour = 9

    /// The lines the sheet offers now, in the drawing's order. "Later today" is left out when its time is no longer today
    /// (a dimmed line would be faded text, and a line with no act is a fault). "Pick a date…" is the sheet's own control.
    static func all(now: Date, calendar: Calendar = .current) -> [SnoozeChoice] {
        var out: [SnoozeChoice] = []
        for o in TimeInWords.options(now: now, calendar: calendar) {
            guard let date = o.when, o.refusal == nil else { continue }
            switch o.kind {
            case .laterToday: out.append(SnoozeChoice(id: "later-today", title: Words.text(o.title), symbol: "clock", date: date, when: .laterToday))
            case .tomorrowMorning:
                out.append(SnoozeChoice(id: "tomorrow", title: Words.text(o.title), symbol: "clock", date: date, when: .tomorrowMorning))
                if let w = weekend(now: now, calendar: calendar) {
                    out.append(SnoozeChoice(id: "weekend", title: Words.text("This weekend"), symbol: "calendar", date: w, when: .at(atMs: ms(w))))
                }
            case .nextWeek: out.append(SnoozeChoice(id: "next-week", title: Words.text(o.title), symbol: "calendar", date: date, when: .nextWeek))
            case .pickDate: break
            }
        }
        return out
    }

    static func weekend(now: Date, calendar: Calendar) -> Date? {
        calendar.nextDate(after: now, matching: DateComponents(hour: weekendHour, minute: 0, weekday: saturday), matchingPolicy: .nextTime)
    }

    static func ms(_ d: Date) -> Int64 { Int64(d.timeIntervalSince1970 * 1000) }

    /// The value at the line's right, in the frame's one form for a time ahead (PhoneTime.ahead, the drawing's "18:00", "Sat 09:00", "23 Nov 08:00"): the time alone today and
    /// tomorrow, the short weekday and the time within the week, day, short month and time beyond; 24 hours; the names in the app's language. The sheet has no formatter of its own.
    var time: String { PhoneTime.ahead(date, locale: Locale(identifier: Words.current)) }
}

/// The Snooze sheet's state: which mail it is open for, whether the date picker is open, and the time the owner chose. A short left swipe
/// opens it (SwipeCommit); a line or the picker's Snooze runs the act with that time through the inbox's own path (undo capsule included).
@MainActor @Observable
final class SnoozeRequest {
    static let shared = SnoozeRequest()

    private(set) var mail: String?
    var picking = false
    var date = Calendar.current.date(byAdding: .day, value: 1, to: Date()) ?? Date()
    private var chosen: SnoozeWhen?

    private init() {}

    func open(_ mail: String) {
        self.mail = mail
        picking = false
        chosen = nil
        date = Calendar.current.date(byAdding: .day, value: 1, to: Date()) ?? Date()
    }

    func close() { mail = nil; picking = false }

    /// `fixture reset`: the sheet closes, the picker folds, no chosen time is kept. The engine owns nothing here.
    func fixtureReset() {
        mail = nil; picking = false; chosen = nil
        date = Calendar.current.date(byAdding: .day, value: 1, to: Date()) ?? Date()
    }

    /// A sheet opened by another screen (the open mail) starts closed on the date picker, with tomorrow in it.
    func prepare() {
        picking = false
        date = Calendar.current.date(byAdding: .day, value: 1, to: Date()) ?? Date()
    }

    /// The time the act takes, read once by SwipeAction.command; nil means the default, tomorrow morning.
    func consume() -> SnoozeWhen? {
        defer { chosen = nil }
        return chosen
    }

    /// Runs Snooze on the open mail at that time. The row leaves, the capsule says "Snoozed", the sheet closes. False when no sheet is open,
    /// the mail is gone, or the core refused (the inbox's failure line says why).
    @discardableResult
    func pick(_ when: SnoozeWhen, in m: AppModel) -> Bool {
        guard let id = mail else { return false }
        let state = InboxPhoneState.shared
        guard let i = state.rows(m).firstIndex(where: { $0.messageId == id }) else { close(); return false }
        chosen = when
        let ok = state.act(.snooze, row: i, in: m)
        chosen = nil
        close()
        return ok
    }

    @discardableResult
    func pick(choice id: String, in m: AppModel) -> Bool {
        guard let c = SnoozeChoice.all(now: Date()).first(where: { $0.id == id }) else { return false }
        return pick(c.when, in: m)
    }

    @discardableResult
    func pickDate(in m: AppModel) -> Bool { pick(.at(atMs: SnoozeChoice.ms(date)), in: m) }
}
