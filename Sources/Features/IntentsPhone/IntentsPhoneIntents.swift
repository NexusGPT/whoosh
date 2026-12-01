#if os(iOS)
import AppIntents

/// The words of each act's parameter summary and of its parameter's title, ONE source. `Summary(...)` takes only a string literal with its parameter marks and the
/// parameter's title is read by the build's intent extractor from a literal, so neither can read these constants; the preview reads them, and
/// checks/intentsphone-check.py (ip-intents-src/summary-one-source, ip-intents-src/token-one-source) proves each literal below equals its constant.
enum IntentsPhoneSummary {
    static let searchLead: LocalizedStringResource = "Search my mail for"
    static let searchToken: LocalizedStringResource = "Words"
    static let messageLead: LocalizedStringResource = "New message to"
    static let messageToken: LocalizedStringResource = "Person"
}

/// "Search my mail for <words>" (screen 72). Runs in the app, which opens on the results.
struct SearchMailIntent: AppIntent {
    static let title: LocalizedStringResource = "Search my mail"
    static let description = IntentDescription("Opens Whoosh on the results for your words.")
    static let openAppWhenRun: Bool = true

    @Parameter(title: "Words", requestValueDialog: "What do you want to find?")
    var words: String

    static var parameterSummary: some ParameterSummary {
        Summary("Search my mail for \(\.$words)")
    }

    init() {}
    init(words: String) { self.words = words }

    @MainActor
    func perform() async throws -> some IntentResult {
        IntentsPhoneDoors.searchMail(words: words)
        return .result()
    }
}

/// "New message to <person>" (screen 72). Runs in the app, which opens on the composer with the person in To.
struct NewMessageIntent: AppIntent {
    static let title: LocalizedStringResource = "New message"
    static let description = IntentDescription("Opens a new message in Whoosh, addressed to the person you name.")
    static let openAppWhenRun: Bool = true

    @Parameter(title: "Person", requestValueDialog: "Who is it for?")
    var recipient: String

    static var parameterSummary: some ParameterSummary {
        Summary("New message to \(\.$recipient)")
    }

    init() {}
    init(recipient: String) { self.recipient = recipient }

    @MainActor
    func perform() async throws -> some IntentResult {
        IntentsPhoneDoors.newMessage(to: recipient)
        return .result()
    }
}

/// The two acts as Siri and the Shortcuts app offer them without setup. Every phrase carries the app's name; a free-text parameter cannot sit in a phrase,
/// so Siri asks for the words or the person after the phrase (requestValueDialog above).
struct IntentsPhoneShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: SearchMailIntent(),
                    phrases: ["Search my mail in \(.applicationName)", "Search \(.applicationName)"],
                    shortTitle: "Search my mail", systemImageName: "magnifyingglass")
        AppShortcut(intent: NewMessageIntent(),
                    phrases: ["New message in \(.applicationName)", "Write in \(.applicationName)"],
                    shortTitle: "New message", systemImageName: "square.and.pencil")
    }
}
#endif
