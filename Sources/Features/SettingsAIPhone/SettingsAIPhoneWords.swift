import Foundation

/// Every line the AI screens of the iPhone say, through the app's catalogue (`Words.text`: the key is the English text, 14 languages). A name the Mac
/// already uses is reused (AIWords, RepliesWords, SettingsPhoneWords); a sentence that is new is listed in docs/lanes/settingsai.md with its English
/// text. A title is a noun; a setting is one plain short line; no Mac word stands on the phone.
@MainActor
enum SettingsAIPhoneWords {
    static func t(_ english: String) -> String { Words.text(english) }

    // names (new on the phone)
    static var aiAndAgents: String { t("AI and agents") }
    static var replies: String { t("Replies") }
    static var search: String { t("Search") }
    static var corrections: String { t("Corrections") }
    static var edit: String { t("Edit") }
    static var done: String { t("Done") }
    static var runIt: String { t("Run it") }
    static var on: String { t("On") }
    static var notSet: String { t("Not set") }
    static var yours: String { t("Your voice") }
    static var uses: String { t("Uses") }
    static var sharedMaterial: String { t("Shared material") }
    static var searchPrompt: String { t("Search prompt") }
    static var filterAfter: String { t("Filter after the search") }
    static var variable: String { t("@ variable") }
    static var revert: String { t("Revert") }
    static var addKey: String { t("Add a key") }
    static var noKeyYet: String { t("No key yet") }
    static var phoneOwn: String { t("This iPhone's own") }
    static var onThisPhone: String { t("on this iPhone") }
    static var searchModel: String { t("Search model") }
    static var index: String { t("Index") }
    static var change: String { t("Change") }
    static var preview: String { t("Preview") }
    static var off: String { AIWords.engineOff }

    // an entry's kind, the Mac's words (DecisionEntryRow.swift:54); an entry that is off says the catalogue's Off in its place
    static var kindRule: String { t("Rule") }
    static var kindModel: String { t("Model") }
    static var kindDefault: String { t("Default") }

    // the engine (docs/IPHONE-DESIGN.md 3.1)
    static var engine: String { AIWords.engine }
    static var myMacDecides: String { t("My Mac decides") }
    static var thisPhoneDecides: String { t("This iPhone decides") }
    static var comingSoon: String { t("Coming soon") }
    static var phoneLater: String { t("Apple's own model, on this iPhone. Nothing leaves it.") }
    static var comingSoonWhy: String { t("Not offered yet: Apple's model must first pass the test on your own label questions.") }

    /// The phone's route for one engine: where the rules run and who answers a question to the model. Three forms, one set of words:
    /// The one-argument form the other parts call (the quick start's sorting line): the same words, the pairing read from the app's model here.
    static func route(_ e: AISettingsStore.Engine) -> String { route(e, AppModel.shared) }

    /// The route sentence for the engine in force, with the pairing read from the Settings part's sync state.
    @MainActor static func route(_ e: AISettingsStore.Engine, _ m: AppModel) -> String { route(e, paired: SettingsPhoneSync.read(m).phase != .unpaired) }

    /// `paired`: the pairing state names a Mac (SettingsPhoneSync). The sentence that a question waits for the Mac is said only when one is paired.
    static func route(_ e: AISettingsStore.Engine, paired: Bool) -> String {
        switch e {
        case .local:
            return paired ? t("Rules run on this iPhone at once. A question to the model waits for the answer of your Mac.")
                          : t("Rules run on this iPhone at once. No Mac is paired: a question to the model has no one to answer it.")
        case .jev: return t("Rules run on this iPhone at once. Each question to the model goes to Jev, with your key.")
        case .off: return t("Rules run on this iPhone at once. Every question to the model is skipped.")
        }
    }

    // the amber lines (design W1), in the phone's words
    static var noMacForModel: String { t("No Mac is paired: a question to the model has no one to answer it.") }
    static var searchModelMissing: String { t("Search by meaning is off: the search model is not on this iPhone.") }
    static var phoneModelMissing: String { t("The decision model is not on this iPhone.") }

    static var refitNotYet: String { t("Whoosh cannot refit the model yet: your corrections are kept for when it can.") }

    // replies
    static var tryLine: String { t("Runs on the mail in focus. Nothing is sent.") }
    static func noVariable(_ names: String) -> String { Words.text("No such variable: %@", names) }

    // search
    static var readyOnPhone: String { t("Ready on this iPhone") }
    static func searchModelSize(_ size: String) -> String { Words.text("On this iPhone. %@, once.", size) }
    static func notOnPhone(_ size: String) -> String { Words.text("Not on this iPhone yet. %@, downloaded once.", size) }
    static func mailsReady(_ n: String, _ of: String) -> String { Words.text("%@ of %@ mails ready", n, of) }
    /// X1.9: while fewer bodies are stored than mails, how many are on the phone so far (the rest come with the crawl).
    static func bodiesSoFar(_ b: String, _ of: String) -> String { Words.text("%@ of %@ mails on this iPhone so far.", b, of) }
    static var indexWaits: String { t("The index starts when the search model is ready.") }
    static var indexPaused: String { t("Paused: memory is full. It resumes by itself.") }
    static var indexWorking: String { t("Working. It runs only while the app is open.") }
    #if os(iOS)
    /// IX1a (the lead's ruling of 29 Nov 12:17, form a): the note under the bar says why the index waits, by its state word (PhoneIndexWatch.word).
    static func indexNote(_ word: String) -> String {
        switch word {
        case "heat": return t("Paused: your iPhone is too warm. It goes on when it cools down.")
        case "low_power": return t("Paused: Low Power Mode is on. It goes on when you turn it off.")
        case "no_body": return t("Waiting for more mail to download.")
        case "background": return t("Paused while Whoosh is in the background. It goes on while your iPhone charges.")   // IX1b: the charger task
        case "background_run": return t("Indexing goes on in the background.")   // BG4: a continued run given at the leave
        case "background_refused": return t("iOS did not let indexing go on in the background. It goes on when you come back, or while your iPhone charges.")   // BG4: the leave's ask refused
        case "held": return t("Paused. It goes on by itself.")
        default: return t("Working.")
        }
    }
    #endif
    /// X1.3: the model ready and no mail stored in an enabled folder yet.
    static var noMailYet: String { t("No mail to index yet.") }
    /// X1.3 and X1.5: the index line by the engine's figures, the card's and the served word's one rule; never the waiting sentence once ready.
    /// X1.8: ready and no read landed yet: "" (nothing is said that was not read).
    static func indexLine(_ s: MeaningModelState, _ read: SAIIndexFigures?) -> String {
        guard s.isReady else { return indexWaits }
        guard let f = read else { return "" }
        return f.messages == 0 ? noMailYet : mailsReady(IndexProgress.number(Int(f.indexed)), IndexProgress.number(Int(f.messages)))
    }

    // the hub's four doors
    static func hubTitle(_ r: SettingsAIPhoneRoot) -> String {
        switch r {
        case .decisions: return AIWords.navDecisions
        case .agents: return aiAndAgents
        case .replies: return replies
        case .search: return search
        }
    }

    /// The grey value at a door's right edge: the engine in force, the connected provider, the model's state.
    static func hubValue(_ r: SettingsAIPhoneRoot, _ m: AppModel) -> String {
        switch r {
        case .decisions:
            // The Mac's engine with no Mac paired sorts by rules alone: the value says that, never a Mac that is not there (owner rule A205).
            if AISettingsStore.shared.shownEngine == .local, SettingsPhoneSync.read(m).phase == .unpaired { return SettingsPhoneWords.rules }
            return SAIEngine.allCases.first { $0.saved == AISettingsStore.shared.shownEngine }?.title ?? ""
        case .agents:
            let d = AISetupStatus.shared.status(.writing).detail
            return d.contains("Mac") ? "" : d      // a Mac sentence never stands on the phone; the amber dot says what is missing
        case .replies: return ""
        case .search: return MeaningLineModel.shared.state.isReady ? SettingsPhoneWords.ready : ""
        }
    }

    /// The amber dot at a door: its screen holds a control with no model.
    static func hubAttention(_ r: SettingsAIPhoneRoot, _ m: AppModel) -> Bool {
        switch r {
        case .decisions: return SettingsAIPhoneMissing.line(.decision, m) != nil
        case .agents: return SettingsAIPhoneMissing.line(.writing, m) != nil
        case .replies: return SettingsAIPhoneMissing.line(.writing, m) != nil
        case .search: return SettingsAIPhoneMissing.line(.meaning, m) != nil
        }
    }
}
