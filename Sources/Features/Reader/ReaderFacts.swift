import Foundation

/// One message's facts as the reader draws them. They come from `core.message(id)` (root delta 6): from name and
/// address, time, attachment names, the sign-in code and the tracker count. A message the core does not answer
/// for keeps only what the list row already says.
struct ReaderFact: Equatable {
    let id: String
    let from: String
    let address: String
    let time: String
    let preview: String
    let attachments: [String]
    let code: String?
    let trackers: Int
    /// The recipients as the core serves them ("Name <address>" or a bare address); Cc is not served (no field yet).
    let to: [String]
    /// Cc as the core serves it; nil while the contract has no cc field (contract delta 12). The header keeps its slot.
    let cc: [String]? = nil
    let receivedAtMs: Int64

    init(_ m: Message) {
        // a mail with no sender name shows its address as the name (owner's pictures 213 and 214: an empty sender line)
        id = m.id; from = m.senderName.isEmpty ? m.fromAddress : m.senderName; address = m.fromAddress; time = ReaderWords.when(m.receivedAtMs)
        preview = m.preview; attachments = m.attachmentNames; code = m.loginCode; trackers = Int(m.trackersBlocked)
        to = m.to; receivedAtMs = m.receivedAtMs
    }

    /// The message's own text without the quoted reply, from the core's body; nil where the core holds none.
    @MainActor
    static func wholeText(_ id: String) -> String? {
        guard let b = ReaderBodies.shared.body(AppModel.shared, id) else { return nil }
        guard let quote = b.quotedRanges.first else { return b.plainText }
        let bytes = Array(b.plainText.utf8)
        return String(decoding: bytes.prefix(Int(quote.start)), as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
    }

    init(row r: InboxRow) {
        id = r.messageId; from = r.senderName; address = r.senderAddress; time = ReaderWords.when(r.receivedAtMs)
        preview = r.preview; attachments = []; code = nil; trackers = 0
        to = []; receivedAtMs = r.receivedAtMs
    }
}

extension ReaderWords {
    /// "Today 09:12", "Mon 14:02", else "4 Nov 09:12", in the app's language: "Today" from the catalogue, the weekday
    /// and month names from the language's own calendar words (Words.current), 24-hour like the fixture.
    static func when(_ ms: Int64, now: Date = Date(), calendar: Calendar = .current) -> String {
        #if os(iOS)
        if Thread.isMainThread { return MainActor.assumeIsolated { ReaderWhenKept.when(ms, now: now, calendar: calendar) } }
        #endif
        let d = Date(timeIntervalSince1970: Double(ms) / 1000)
        let f = DateFormatter()
        f.calendar = calendar; f.locale = Locale(identifier: Words.current); f.timeZone = calendar.timeZone
        let time = Self.clock(d, calendar)
        if calendar.isDate(d, inSameDayAs: now) { return Words.text("Today %@", default: "Today %@", time) }
        if let days = calendar.dateComponents([.day], from: d, to: now).day, days >= 0, days < 7 {
            f.setLocalizedDateFormatFromTemplate("EEE")
        } else {
            f.setLocalizedDateFormatFromTemplate("dMMM")
        }
        return f.string(from: d) + " " + time
    }

    /// The header's full date: "Sunday, November 8, 2026 at 17:46 CET" / "dimanche 8 novembre 2026 à 17:46 CET".
    /// The date in the language's own words, the joining word from the catalogue, the zone as its short name.
    static func fullDate(_ ms: Int64, calendar: Calendar = .current) -> String {
        let d = Date(timeIntervalSince1970: Double(ms) / 1000)
        let f = DateFormatter()
        f.calendar = calendar; f.locale = Locale(identifier: Words.current); f.timeZone = calendar.timeZone
        f.dateStyle = .full; f.timeStyle = .none
        let zone = DateFormatter()
        zone.locale = Locale(identifier: "en_GB"); zone.timeZone = calendar.timeZone; zone.dateFormat = "zzz"  // "CET": a name, not a word
        return Words.text("%1$@ at %2$@ %3$@", f.string(from: d), clock(d, calendar), zone.string(from: d))
    }

    private static func clock(_ d: Date, _ calendar: Calendar) -> String {
        let f = DateFormatter()
        f.calendar = calendar; f.locale = Locale(identifier: "en_GB"); f.timeZone = calendar.timeZone; f.dateFormat = "HH:mm"
        return f.string(from: d)
    }

    static func trackers(_ n: Int) -> String {
        n == 0 ? Words.text("No trackers") : n == 1 ? Words.text("1 tracker blocked") : Words.text("%@ trackers blocked", n)
    }
    static func codeLine(_ code: String) -> String { Words.text("Sign-in code") + " " + code }
}

#if os(iOS)
/// Unit O2.4 (the lead's order of 27 Nov 2026, the written grant for this phone-only path; the reading O1: `when` made two new DateFormatters for
/// every message of an opened mail, on the main thread): on the phone, the main actor's calls use formatters KEPT per (locale identifier, time
/// zone identifier, calendar identifier), each set up exactly as `when` and `clock` set theirs, so the words are the same, character for
/// character. A call from another thread makes its own, as before (above). The Mac's lines are untouched.
@MainActor
enum ReaderWhenKept {
    private static var formatters: [String: DateFormatter] = [:]

    /// The formatter for `template` ("EEE", "dMMM") or `format` ("HH:mm" in en_GB, the clock), made once per key.
    private static func kept(_ calendar: Calendar, locale: String, template: String?, format: String?) -> DateFormatter {
        let key = [locale, calendar.timeZone.identifier, "\(calendar.identifier)", template ?? "", format ?? ""].joined(separator: "|")
        if let f = formatters[key] { return f }
        let f = DateFormatter()
        f.calendar = calendar; f.locale = Locale(identifier: locale); f.timeZone = calendar.timeZone
        if let template { f.setLocalizedDateFormatFromTemplate(template) }
        if let format { f.dateFormat = format }
        formatters[key] = f
        return f
    }

    /// `ReaderWords.when`, with the kept formatters: the same tests in the same order.
    static func when(_ ms: Int64, now: Date, calendar: Calendar) -> String {
        let d = Date(timeIntervalSince1970: Double(ms) / 1000)
        let time = kept(calendar, locale: "en_GB", template: nil, format: "HH:mm").string(from: d)
        if calendar.isDate(d, inSameDayAs: now) { return Words.text("Today %@", default: "Today %@", time) }
        let template: String
        if let days = calendar.dateComponents([.day], from: d, to: now).day, days >= 0, days < 7 {
            template = "EEE"
        } else {
            template = "dMMM"
        }
        return kept(calendar, locale: Words.current, template: template, format: nil).string(from: d) + " " + time
    }
}
#endif
