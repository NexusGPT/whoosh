import Foundation

/// UNIT LM1 S1: every sentence of the iPhone's language model, its line in the provider card and its page, from the catalogue in 14 languages (the
/// key is the English text). No Mac word: the phone names itself.
enum SAIPhoneModelWords {
    /// The provider card's first line, and the fact "Stays".
    static var onThisPhone: String { Words.text("On this iPhone") }
    static var pageTitle: String { Words.text("Language model") }
    static var lead: String { Words.text("One model runs on this iPhone for reply drafts when no provider is connected. It downloads once and nothing leaves your iPhone.") }
    static var model: String { Words.text("Model") }
    static var download: String { Words.text("Download") }
    static var licence: String { Words.text("Licence") }
    static var stays: String { Words.text("Stays") }
    static var pause: String { Words.text("Pause") }
    static var resume: String { Words.text("Resume") }
    static var cancel: String { Words.text("Cancel") }
    static var retry: String { Words.text("Try again") }
    static var ready: String { Words.text("Ready") }
    static var paused: String { Words.text("Paused") }
    static var failed: String { Words.text("Failed") }
    static var checking: String { Words.text("Checking the download against its checksum.") }
    static var remove: String { Words.text("Remove from this iPhone") }
    static var moreModels: String { Words.text("More models") }
    static var inkling: String { Words.text("Inkling 2 Mini") }
    static func downloading(_ got: String, _ total: String) -> String { Words.text("Downloading %@ of %@", got, total) }
    static func pausedAt(_ got: String, _ total: String) -> String { Words.text("Paused at %@ of %@", got, total) }
    static func readyOn(_ size: String) -> String { Words.text("Ready on this iPhone (%@). Nothing leaves it.", size) }
    // step S2a: the Apple card, and the sentence of the model's card
    static var appleTitle: String { Words.text("Apple Intelligence") }
    static var appleWrites: String { Words.text("Apple Intelligence writes reply drafts on this iPhone.") }
    static var modelFor: String { Words.text("This model is for an iPhone without Apple Intelligence, or with it turned off.") }
    // step S2: the reply's words when nothing on this iPhone can write, and the Writer's provider named on the phone
    static var getTheModel: String { Words.text("To write a draft without a provider, download the language model in Settings, AI and agents.") }
    static func providerName(_ id: String) -> String {
        #if os(iOS)
        return id == "local" ? onThisPhone : id
        #else
        return id
        #endif
    }

    /// The reply's words for a refused AI command (QuickReplyAIActions.aiWords): on the phone, "no model" while nothing here can answer says where
    /// to download, in one sentence; every other refusal keeps its own words. The Mac keeps the refusal's words.
    @MainActor static func replyRefusal(_ failure: ActionFailed) -> String {
        #if os(iOS)
        if failure.code == "ai_no_model", !PhoneLanguageModel.shared.canAnswer { return getTheModel }
        #endif
        return failure.reasonWords
    }

    /// The value at the right of the provider card's first line, two words at most: "Ready" when Apple Intelligence or the downloaded model can
    /// answer, else the download's state ("Download", the percent, "100 %" while it is checked, "Paused", "Failed").
    static func value(appleReady: Bool, state: ModelInstallState) -> String {
        if appleReady { return ready }
        switch state {
        case .notInstalled: return download
        case .downloading: return OnDeviceWords.percent(state.fraction ?? 0)
        case .verifying: return OnDeviceWords.percent(1)
        case .paused: return paused
        case .ready: return ready
        case .failed, .corrupt: return failed
        }
    }

    /// The state area's one sentence (the probe serves it as `words`), empty where the state says itself by its line ("Download" with the size).
    static func sentence(_ state: ModelInstallState) -> String {
        switch state {
        case .notInstalled: return ""
        case .downloading(let r, let t): return downloading(ModelInstallState.size(r), ModelInstallState.size(t))
        case .paused(let r, let t): return pausedAt(ModelInstallState.size(r), ModelInstallState.size(t))
        case .verifying: return checking
        case .ready(let b): return readyOn(ModelInstallState.size(b))
        case .failed(let why), .corrupt(let why): return why
        }
    }

    /// The state's code word on the socket (the probe's `state`).
    static func key(_ state: ModelInstallState) -> String {
        switch state {
        case .notInstalled: return "notInstalled"
        case .downloading: return "downloading"
        case .paused: return "paused"
        case .verifying: return "verifying"
        case .ready: return "ready"
        case .failed: return "failed"
        case .corrupt: return "corrupt"
        }
    }
}
