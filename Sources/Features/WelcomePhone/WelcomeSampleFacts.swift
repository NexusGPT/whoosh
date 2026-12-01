import Foundation

/// The sample lines' day and built-in label in the app's own words (lead, 23 Nov ruling B; owner): a sample line's day
/// goes through the inbox list's own rule (PhoneTime.words, the day column of PhoneTile), so a French phone reads "Hier" where the inbox does;
/// a chip of a built-in label shows that label's catalogue name through the tab row's own accessor (PinnedTabs.name, "Mises à jour").
/// Senders, subjects and the user's own labels (Invoices) stay as written: they are sample content (FirstStartSample).
@MainActor
enum WelcomeSampleFacts {
    /// the built-in label of step 4's first sample line: its tab id in the shared sample (docs/design/fixtures/mac-main-sample.json, "updates")
    static let updatesTab = "updates"

    /// "Updates" as the inbox's tab row names it, in the app's language
    static var updatesChip: String { PinnedTabs.name(updatesTab, AppModel.shared) }

    /// The day the sample line shows: its written time ("09:12", "Yesterday", "Thu") as a date by the shared fixture's rule
    /// (FixtureCore.receivedAtMs, Sources/CoreBridge/FixtureCore.swift:1420: today at that time, yesterday, the latest past weekday), then
    /// printed by the inbox list's rule. A word the rule does not know stays as written.
    static func day(_ line: FirstStartLine, now: Date = Date()) -> String {
        guard let ms = ms(line.time, now: now) else { return line.time }
        return PhoneTime.words(ms, now: now)
    }

    static func ms(_ written: String, now: Date = Date()) -> Int64? {
        var cal = Calendar(identifier: .gregorian); cal.timeZone = .current
        func ms(_ d: Date?) -> Int64? { d.map { Int64($0.timeIntervalSince1970 * 1000) } }
        let t = written.trimmingCharacters(in: .whitespaces)
        let hm = t.split(separator: ":")
        if hm.count == 2, let h = Int(hm[0]), let mi = Int(hm[1]) { return ms(cal.date(bySettingHour: h, minute: mi, second: 0, of: now)) }
        let at = { (day: Date, hour: Int) -> Int64? in ms(cal.date(bySettingHour: hour, minute: 0, second: 0, of: day)) }
        if t == "Yesterday" { return cal.date(byAdding: .day, value: -1, to: now).flatMap { at($0, 18) } }
        let days = ["Sun": 1, "Mon": 2, "Tue": 3, "Wed": 4, "Thu": 5, "Fri": 6, "Sat": 7]
        guard let wd = days[t] else { return nil }
        var back = (cal.component(.weekday, from: now) - wd + 7) % 7
        if back == 0 { back = 7 }
        return cal.date(byAdding: .day, value: -back, to: now).flatMap { at($0, 12) }
    }

    /// `iphone-welcome.samples`: each sample line the current step draws, its written time, the day drawn and the inbox's day for the same
    /// date; each built-in chip drawn and the inbox tab's name for that label. The check compares them with the inbox's own rows.
    static func rows(_ step: WelcomeStep) -> [ControlRow] {
        let ids: [String] = switch step {
        case .search: ["m13", "m4", "m2"]
        case .swipes: ["m1", "m2", "m3"]
        case .labels: ["m9", "m4"]
        case .notify: ["m8"]
        default: []
        }
        let now = Date()
        return ids.compactMap { FirstStartSample.line($0) }.map { l in
            var r: ControlRow = ["ax": "iphone-welcome.samples." + l.id, "id": l.id, "written": l.time, "day": day(l, now: now),
                                 "ms": ms(l.time, now: now).map { Double($0) } ?? 0, "inbox_day": ms(l.time, now: now).map { PhoneTime.words($0, now: now) } ?? "",
                                 "language": Words.current]
            if step == .labels, l.id == "m9" { r["chip_tab"] = updatesTab; r["chip"] = updatesChip; r["inbox_tab"] = PinnedTabs.name(updatesTab, AppModel.shared) }
            return r
        }
    }
}
