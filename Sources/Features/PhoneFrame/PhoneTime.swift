import Foundation

/// THE TIME OF A MAIL, one rule for the phone's list, its search and menu rows, the Home widgets and their preview (lead, grant 41, 21 Nov).
/// Foundation only: the widget extension compiles this file too (apps/ios/project.yml, WhooshHomeWidgets' sources), so its rows print by
/// this rule, not by a copy.
/// Today "09:12", yesterday "Yesterday", this week the weekday, older "4 Nov" (the fixture's words).
enum PhoneTime {
    /// THE APP'S LANGUAGE (the testers, 23 Nov: "Wed" in a search row on a French phone): the app hands the catalogue's language and its
    /// "Yesterday" at its start (PhoneRegistry.registerAll: Words.current, Words.text); the widget, which compiles this file alone, keeps the
    /// English defaults. Every day and date word the phone draws comes through `locale`.
    nonisolated(unsafe) static var language: () -> String = { "en_GB" }
    nonisolated(unsafe) static var yesterday: () -> String = { "Yesterday" }
    static var locale: Locale { Locale(identifier: language()) }
    static func words(_ ms: Int64, now: Date = Date(), calendar: Calendar = .current) -> String {
        let d = Date(timeIntervalSince1970: Double(ms) / 1000)
        if calendar.isDate(d, inSameDayAs: now) { return d.formatted(.dateTime.hour(.twoDigits(amPM: .omitted)).minute(.twoDigits).locale(locale)) }
        if calendar.isDateInYesterday(d) { return yesterday() }
        if let days = calendar.dateComponents([.day], from: d, to: now).day, days < 7 { return d.formatted(.dateTime.weekday(.abbreviated).locale(locale)) }
        return d.formatted(.dateTime.day().month(.abbreviated).locale(locale))
    }

    /// A time AHEAD (a snooze's choices, a schedule; lead, 21 Nov, the snooze sheet beside its drawing: "18:00", "08:00", "Sat 09:00",
    /// "Mon 08:00"): today and tomorrow the time alone (the line's own title says the day); within the next 7 days the short weekday and the
    /// time; beyond, the day, the short month and the time in the app's own order ("23 Nov 08:00"); 24 hours always. The names come from
    /// `locale`: the app passes the catalogue's language (Locale(identifier: Words.current)); this file stays Foundation only for the widget.
    /// A time already gone reads by `words`.
    static func ahead(_ date: Date, now: Date = Date(), calendar: Calendar = .current, locale: Locale = PhoneTime.locale) -> String {
        let start = calendar.startOfDay(for: now)
        guard date >= start else { return words(Int64(date.timeIntervalSince1970 * 1000), now: now, calendar: calendar) }
        let days = calendar.dateComponents([.day], from: start, to: calendar.startOfDay(for: date)).day ?? 0
        let clock = format("HH:mm", locale, calendar).string(from: date)
        if days <= 1 { return clock }
        if days < 7 { return format("EEE", locale, calendar).string(from: date) + " " + clock }
        return format("d", locale, calendar).string(from: date) + " " + format("MMM", locale, calendar).string(from: date) + " " + clock
    }

    /// THE FULL DATE (the open mail's header card; lead, 21 Nov, the drawing's "Wed 18 Nov 2026, 09:12" against the Mac's long form on two
    /// lines): the short weekday, the day, the short month, the year, a comma, the time in 24 hours, in that order; the names in `locale` (the
    /// app passes Locale(identifier: Words.current)).
    static func full(_ date: Date, calendar: Calendar = .current, locale: Locale = PhoneTime.locale) -> String {
        let f = { (p: String) in Self.format(p, locale, calendar).string(from: date) }
        return f("EEE") + " " + f("d") + " " + f("MMM") + " " + f("yyyy") + ", " + f("HH:mm")
    }

    /// One fixed pattern in `locale` (the order is the app's, the names the language's).
    private static func format(_ pattern: String, _ locale: Locale, _ calendar: Calendar) -> DateFormatter {
        let f = DateFormatter()
        f.locale = locale; f.calendar = calendar; f.timeZone = calendar.timeZone; f.dateFormat = pattern
        return f
    }
}
