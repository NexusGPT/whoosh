import Foundation

/// Every word of the phone reply, through the 14-language catalogue (docs/IPHONE-CONTRACT.md section 4: no literal text in a view). A key the
/// Mac already has is reused as it is (one thing, one name); the five this screen adds are listed in docs/lanes/reply.md for the catalogue.
enum ReplyPhoneWords {
    static var cancel: String { Words.text("Cancel") }
    static var title: String { Words.text("Reply") }
    static var send: String { Words.text("Send") }
    static var done: String { Words.text("Done") }
    static var to: String { Words.text("To") }
    static var from: String { Words.text("From") }
    static var cc: String { Words.text("Cc") }
    static var subject: String { Words.text("Subject") }
    /// The small line at the To row's end that opens the header: "Cc, From".
    static var moreFields: String { "\(Words.text("Cc")), \(Words.text("From"))" }
    static var write: String { Words.text("Write a draft") }
    static var writeAgain: String { Words.text("Write again") }
    static var writing: String { Words.text("Writing the draft…") }
    static var aiDraft: String { Words.text("AI draft") }
    static var discardDraft: String { Words.text("Discard draft") }
    static var change: String { Words.text("Say what to change: “shorter”, “without the price”…") }
    static var instruction: String { Words.text("What should the reply say?") }
    static var attach: String { Words.text("Attach a file") }
    static var dictate: String { Words.text("Dictate") }
    static var listening: String { Words.text("Listening") }
    static var stopDictation: String { Words.text("Stop dictation") }
    static var speechModel: String { Words.text("Downloading the speech model") }
    static var showQuoted: String { Words.text("Show quoted text") }
    static var hideQuoted: String { Words.text("Hide quoted text") }
    static var details: String { Words.text("Details") }
    static func sendingTo(_ name: String) -> String { Words.text("Sending to %@", name) }   // the Mac's sentence, the frame's capsule draws it whole
    /// Drawing 36's line under the waves: whose speech listens and in which language. The dictation is cleaned in the app's language (PhoneSpeech's cleaner reads
    /// `Words.current`), and the controller holds no locale of its own, so that language is named, in the app's language.
    static var speechLanguage: String {
        let l = Words.current
        let loc = Locale(identifier: l)
        return (loc.localizedString(forLanguageCode: l) ?? l).capitalized(with: loc)
    }
    static var speechLine: String { Words.text("This iPhone's speech · %@", speechLanguage) }
    static var undoSend: String { Words.text("Undo send") }
    static var undo: String { Words.text("Undo") }
    static var sendNow: String { Words.text("Send now") }
    static var continueDraft: String { Words.text("Continue draft") }
    static var notSent: String { Words.text("Not sent") }
    // The six keys this screen adds to the catalogue.
    static var draftKept: String { Words.text("Draft kept") }
    /// One passage has its own sentence (the catalogue has no plural rule): "One passage used", else "N passages used".
    static func passages(_ n: Int) -> String { n == 1 ? Words.text("One passage used") : Words.text("%@ passages used", "\(n)") }
    /// Under the sentence of a refused send the engine will try again: when, in the app's 24-hour clock. Drawn only when the engine gives a retry time.
    static func retryAt(_ ms: Int64) -> String { Words.text("Whoosh tries again at %@.", time(ms)) }
    /// The top line of a refused card the engine will try again: seconds under two minutes, minutes under two hours, and nothing beyond (the card then
    /// reads "Not sent" and the line "Whoosh tries again at 14:05." says when). `left` is the seconds to the next try; nil when no countdown is shown.
    static func tryingAgain(inSeconds left: Int) -> String? {
        if left <= 0 { return ThreadCardCopy.sendingNow }
        if left < 120 { return ThreadCardCopy.tryingAgainIn(left) }
        if left < 7200 { return Words.text("Trying again in %@ min", "\((left + 59) / 60)") }
        return nil
    }

    static func retryCaption(nextMs: Int64, now: Date) -> String? { tryingAgain(inSeconds: Int((Double(nextMs) / 1000 - now.timeIntervalSince1970).rounded(.up))) }

    static func draftKeptAt(_ time: String) -> String { Words.text("Draft · kept %@", time) }

    /// The sentence of a refused send, in the app's language (SPEC A144): a broken connection is not a refusal (the engine's code is `network_<step>`);
    /// while the engine tries again by itself the sentence says so. The engine's own words are never in it: they stay behind Details.
    static func refusal(code: String?, account: String, retrying: Bool) -> String {
        guard code?.hasPrefix("network_") == true else { return retrying ? ThreadCardCopy.laterRetrying(account) : ThreadCardCopy.refused(account) }
        return retrying ? ThreadCardCopy.brokeRetrying(account) : ThreadCardCopy.broke(account)
    }

    /// The app's clock: 24-hour "09:12", as the mail lines and the open mail say it (ReaderFacts.clock), never the system's 12-hour style.
    private static let clock: DateFormatter = {
        let f = DateFormatter(); f.locale = Locale(identifier: "en_GB"); f.dateFormat = "HH:mm"; return f
    }()

    static func time(_ ms: Int64) -> String { clock.string(from: Date(timeIntervalSince1970: Double(ms) / 1000)) }
}
