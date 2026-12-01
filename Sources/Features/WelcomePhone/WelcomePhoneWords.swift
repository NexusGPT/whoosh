import Foundation

/// The quick start's words on the phone. Where the fact is the Mac's, the key IS the Mac's (FirstStartWords, AddAccountWords, AISetupWords,
/// RepliesStepWords): one name per thing. Where a phone has no window, no keys or no other Mac, the drawing's phone words are used
/// (docs/design/boards/iphone-screens-s1/g0.mjs, WORDS), each through `Words.text` (a key the catalogue lacks shows its English text).
/// The phone works alone: no sentence here says a Mac is needed (owner, 19 Nov 2026 08:46). A sentence about who sorts says only what the
/// app's data gives (lead's ruling, round 2): WelcomeSorting reads it.
@MainActor
enum WelcomePhoneWords {
    // the chrome of every step
    static var back: String { FirstStartWords.back }
    static var skip: String { FirstStartWords.skip }
    static var continueWord: String { FirstStartWords.continueWord }
    static func stepOf(_ n: Int) -> String { FirstStartWords.stepOf(n) }
    static func countOf(_ n: Int) -> String { FirstStartWords.countOf(n) }

    // 1
    static var welcomeKicker: String { FirstStartWords.welcomeKicker }
    static var welcomeBody: String { Words.text("All your inboxes in one fast, quiet app, sorted by a model that never leaves your devices.") }

    // 2
    static var searchFoot: String { Words.text("The field at the foot opens search from anywhere") }

    // 3: the Mac's keys become the phone's swipes; Done and Remind keep their names
    static var swipesKicker: String { Words.text("Swipes") }
    static var swipesTitle: String { Words.text("Two swipes do most of it") }
    static var swipesBody: String { Words.text("One finger each, never a menu. Watch the stage, then try them: swipe right marks done, swipe left reminds you later.") }
    static var swipeRight: String { Words.text("swipe right") }
    static var swipeLeft: String { Words.text("swipe left") }
    static var thePencil: String { Words.text("the pencil") }
    static var theField: String { Words.text("the field") }

    // 4 and 5: who sorts. Every sentence reads the decision engine in force (WelcomeSorting); no sentence places a sorting model on the phone, which runs none.
    static var labelsBody: String {
        switch WelcomeSorting.now {
        case .mac: return Words.text("Every line carries its label and who decided it. One of your rules wins when it matches. When none does, the model on your Mac picks.")
        case .jev: return Words.text("Every line carries its label and who decided it. One of your rules wins when it matches. When none does, Jev picks, with your key.")
        case .rulesOnly: return Words.text("Every line carries its label and who decided it. One of your rules wins when it matches.") + " " + sortingLine
        }
    }
    static var modelLegend: String {
        switch WelcomeSorting.now {
        case .mac: return Words.text("The model on your Mac")
        case .jev: return Words.text("The model, with Jev")
        case .rulesOnly: return Words.text("The model, off until you set it in Settings")
        }
    }
    static var nodePlace: String {
        switch WelcomeSorting.now {
        case .mac: return Words.text("on your Mac")
        case .jev: return AIWords.engineJev
        case .rulesOnly: return FirstStartWords.off
        }
    }
    /// The second sample line's decider: the model when one answers, else one of your rules (the sample's own label name).
    static var secondDecider: String {
        switch WelcomeSorting.now {
        case .mac: return Words.text("decided by: the model on your Mac")
        case .jev: return Words.text("decided by: Jev")
        case .rulesOnly: return FirstStartWords.decidedByRule(FirstStartSample.chipInvoices)
        }
    }
    static var privacyTitle: String { Words.text("Your mail stays on your devices") }
    static var privacyBody: String {
        WelcomeSorting.now == .mac
            ? Words.text("Your mail and the search index live on this iPhone. The model that sorts it lives on your Mac. Two parts are optional and stay off until you turn them on.")
            : Words.text("Your mail and the search index live on this iPhone. Two parts are optional and stay off until you turn them on.")
    }
    static var thisIPhone: String { Words.text("This iPhone") }
    static var yourMac: String { Words.text("Your Mac") }

    /// Who sorts, in one sentence: the AI settings' own route sentences (SettingsAIPhoneWords.route) where one is true; with no Mac and the Mac's
    /// model chosen, the rules sort now and the model step is off until it is set in Settings.
    static var sortingLine: String {
        switch WelcomeSorting.now {
        case .mac: return Words.text("Laya, on your Mac.")
        case .jev: return SettingsAIPhoneWords.route(.jev)
        case .rulesOnly:
            return WelcomeSorting.engine == .off ? SettingsAIPhoneWords.route(.off)
                : Words.text("Your rules sort your mail on this iPhone now. The model step is off until you set it in Settings.")
        }
    }

    // 6
    static var keychain: String { Words.text("The password stays in this iPhone’s Keychain.") }
    static var scanRow: String { Words.text("Scan the code from your Mac") }
    static var scanRowLine: String { Words.text("Your accounts arrive here, with no password to type.") }
    static var scanLine: String { Words.text("On your Mac, open Whoosh and choose Move accounts to iPhone.") }
    static var scanHold: String { Words.text("Hold the code from your Mac inside the frame.") }
    static var scanNote: String { Words.text("It moves your accounts, names, colours, order and signatures. Passwords travel through iCloud Keychain, never in this code.") }   // 6a's note (g0.mjs:60), the catalogue's sentence
    static var noMac: String { Words.text("No Mac yet") }
    static var codeFailed: String { Words.text("The code did not work") }
    static var yourAccounts: String { Words.text("Your accounts") }

    // 7 and 8
    /// Step 7's search-by-meaning line follows the search model's real state (lead's ruling, round 8), in the AI settings part's own sentences
    /// (SettingsAIPhoneSearch.swift:41, :44): on the phone, or not on it yet; the size is the model's own byte count.
    static var meaningLine: String {
        let size = AttachmentSize.words(MeaningLineModel.shared.store.spec.totalBytes)
        switch MeaningLineModel.shared.state {
        case .ready: return SettingsAIPhoneWords.searchModelSize(size)
        // ruling A2 (lead R3.2): while it downloads, ONE line says so from the first frame: the catalogue's plain word before any byte is
        // counted, then how much of how much; "Not on this iPhone yet" only while nothing downloads
        case .downloading(let got, let total):
            let all = total > 0 ? total : MeaningLineModel.shared.store.spec.totalBytes
            return got > 0 ? AIWords.downloadingOf(AttachmentSize.words(got), AttachmentSize.words(all)) : Words.text("Downloading…")
        default: return SettingsAIPhoneWords.notOnPhone(size)
        }
    }

    /// Step 7's Sorting sentence (ruling A1, corrected by the lead 24 Nov; owner rule A205: with no Mac paired no line names a Mac): with no Mac
    /// paired and the Mac's model chosen, what sorts now and the one way a phone alone has for the rest, beside the line's way on ("Turn on");
    /// else who sorts, as every other step says it (sortingLine). Main actor.
    static var sortingWayLine: String {
        guard WelcomeSorting.now == .rulesOnly, WelcomeSorting.engine == .local, !WelcomeSorting.macPaired else { return sortingLine }
        return Words.text("Your rules sort your mail on this iPhone. With Jev and your key, a model decides the rest.")
    }

    static var searchCaption: String { Words.text("Indexed on your devices. Nothing leaves them.") }

    // 8a (the Mac's step 9 is the import; a phone holds no other mail program's store)
    static var notifyKicker: String { Words.text("Notifications") }
    static var notifyTitle: String { Words.text("Only what matters") }
    static var notifyBody: String { Words.text("A banner for a VIP or a mail to answer. A quiet line for other mail. Silence for a promotion. You choose the kinds later in Settings.") }
    static var allow: String { Words.text("Allow notifications") }
    static var listOnly: String { Words.text("list only, no banner") }
    static var updates: String { Words.text("%lld updates", WelcomeMetrics.sampleUpdates) }

}

/// Who sorts the mail now, from the data the AI settings screen 56 reads: the core's decision model (as AISettingsStore.syncDecision maps it)
/// and a paired Mac (`settings_sync/devices`, as SettingsPhoneSync reads it), both read off the main thread by WelcomeReads. The rules always run on
/// this iPhone. "This iPhone decides" is not offered (SAIEngine.thisPhone.saved is nil, SettingsAIPhoneEngine.swift:12): no model runs here.
enum WelcomeSorting: Equatable {
    /// the Mac's model answers (engine local, a Mac paired) · Jev answers with the owner's key · only the rules sort
    case mac, jev, rulesOnly

    /// Both read OFF the main thread by WelcomeReads (round 13). Until the read lands nothing is claimed (round 14, A205): no Mac is named, the
    /// rules-only words show (the rules always run on this iPhone). The read starts when the quick start appears, three steps before step 4.
    @MainActor static var engine: AISettingsStore.Engine { WelcomeReads.shared.snapshot?.engine ?? .local }
    @MainActor static var macPaired: Bool { WelcomeReads.shared.snapshot?.paired ?? false }
    @MainActor static var phoneModelOffered: Bool { SAIEngine.thisPhone.saved != nil }

    /// The labels screens' door (LabelsListPhone.swift:47, LabelStepPagesPhone.swift:40): starts the quick start's own read of who sorts,
    /// OFF the main thread (WelcomeReads.load); `now` reads its snapshot when it lands. No core read happens here (round 13, "<50ms").
    @MainActor static func refresh() { WelcomeReads.shared.load() }

    @MainActor static var now: WelcomeSorting {
        switch engine {
        case .local: return macPaired ? .mac : .rulesOnly
        case .jev: return .jev
        case .off: return .rulesOnly
        }
    }


    @MainActor static var row: ControlRow {
        ["ax": "iphone-welcome.sorting", "engine": engine.rawValue, "mac_paired": macPaired, "phone_model_offered": phoneModelOffered,
         "who": "\(now)", "line": WelcomePhoneWords.sortingLine, "way_line": WelcomePhoneWords.sortingWayLine,
         "meaning_state": MeaningLineModel.shared.state.key, "meaning_line": WelcomePhoneWords.meaningLine,
         "reads_landed": WelcomeReads.shared.landed, "known": WelcomeReads.shared.snapshot != nil]
    }
}
