import SwiftUI
import Observation

/// The open mail's keys, registered ONCE with the frame (PhoneFrameKeys): the frame draws them as the foot bar on a phone (Done, the field,
/// More: layout D, screen 23 `mailBar`) and as the side column on a closed Duo. The screen never draws them a second time.
/// Ids: `iphone-thread.key.way-out` (Done), `iphone-thread.key.field` (the reply), `iphone-thread.key.field.mic`, `iphone-thread.key.field-key` (More).
@MainActor
enum ThreadPhoneKeys {
    static let surface = ThreadPhoneState.overlayId

    static func id(_ slot: PhoneKeySlot) -> String { PhoneKeySet.id(surface, slot) }

    /// Unit O2.2 (the lead's order of 27 Nov; the reading O1: the set was BUILT in every body that asked for it, the frame's foot and column
    /// included, each time with two core reads, `isDone` and the draft card's): THE KEYS ARE HANDED, the search's pattern (SearchPhoneKeys.hand).
    /// `set()` is what the frame's provider and every caller read: the set last handed, a stored value, no work. `hand()` builds it under
    /// observation of what the build reads (the open mail, its row, the act's word, the mail's revision, the drafts' revision, the pages);
    /// when one of those changes, the next turn of the main queue hands again, outside any pass. The open (`begin`) hands at once.
    static func set() -> PhoneKeySet? {
        return handedKeys
    }

    /// The set last handed, and the identity of its keys (a hand of an equal set writes nothing). Kept in an OBSERVED store (ThreadKeysHanded),
    /// as the search keeps its set in its observed model: a body that read the set is drawn again when a later hand changes it.
    private(set) static var handedKeys: PhoneKeySet? {
        get { ThreadKeysHanded.shared.keys }
        set { ThreadKeysHanded.shared.keys = newValue }
    }
    private static var handedSig: [String] = []
    /// O2.7, served `keys_hands` on `rows iphone-thread.open`: hands since the open, and builds since launch.
    private(set) static var hands = 0
    private(set) static var builds = 0
    nonisolated(unsafe) private static var handGen = 0

    /// Builds the set now and hands it when it differs from the one handed; then watches what the build read, once. Called by the open and by
    /// its own watch, never from a body.
    static func hand(_ reason: String = "open") {
        handGen &+= 1
        let gen = handGen
        if reason == "open" { hands = 0 }
        hands &+= 1
        let built = withObservationTracking { build() } onChange: {
            DispatchQueue.main.async { MainActor.assumeIsolated { if gen == handGen { hand("watch") } } }   // a newer hand took over: this watch ends
        }
        builds &+= 1
        let sig = signature(built)
        if sig != handedSig { handedSig = sig; handedKeys = built }
    }

    /// What makes two sets the same for the frame: each key's id, slot, word, sign and tone, the field's accessory and sign; nil is its own word.
    private static func signature(_ set: PhoneKeySet?) -> [String] {
        guard let set else { return ["nil"] }
        let keys = set.keys + (set.fieldAccessory.map { [$0] } ?? []) + (set.fieldSign.map { [$0] } ?? [])
        return keys.map { "\($0.id)|\($0.slot)|\($0.word)|\($0.symbol)|\($0.tone)" }
    }

    /// No keys while no mail is open (the screen's empty state keeps its own Back) or while a page is pushed over it (Files, a preview).
    static func build() -> PhoneKeySet? {
        let m = AppModel.shared
        let state = ThreadPhoneState.shared
        guard state.pages.isEmpty, let t = state.thread(m) else { return nil }
        let field = id(.field)
        let done = state.isDone(t.messageId, m)
        // "Dictate a reply" opens the reply AND starts the dictation (drawing M7 "Reply by voice"; the reply part's openByVoice, lane/reply 88358fd55)
        let mic = PhoneKey(id: field + ".mic", slot: .field, symbol: "mic", word: "Dictate a reply") { _ = state.replyByVoice(m) }
        // The field's draft sign (g2.mjs:11 `I.spark`, before the microphone): the reply opens and its AI draft starts, the reply's own
        // "Write a draft" (ReplyPhoneKeys.swift, iphone-reply.key.tools.0).
        // The drawn outlined star, the frame's one copy (PhoneSigns.spark, PhoneDrawnSign.swift): no icon set has it outlined.
        let draft = PhoneKey(id: field + ".draft", slot: .field, symbol: PhoneSigns.spark, word: "Write a draft") { _ = state.replyWithDraft(m) }
        var set = PhoneKeySet(surface: surface, keys: [
            // Done in the accent: drawn `.mailbar .bb:first-child{color:var(--accent)}` (index.html:56), frames 23 to 25.
            // One word for one act: the Mac's "Mark done" (MacFootHints.swift:22, catalogue key "Mark done"), as the inbox's selection key.
            // Ruling R9 (probe s57: a mail opened from the search after it was marked done kept "Mark done", a dead key): on a mail the core
            // says is archived the key is the Mac's "Mark not done" (TriageKeys.markNotDone, MacFootHints.swift:124-125), the core's unarchive
            !done ? PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "checkmark", word: "Mark done", tone: .accent) { _ = state.done(m) }
                  : PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "tray.and.arrow.up", word: "Mark not done", tone: .accent) { _ = state.markNotDone(m) },
            // drawing 38: "Continue draft…" while this mail's draft is kept (the Mac's foot word, MacFootHints.swift:119; the same draft test)
            PhoneKey(id: field, slot: .field, symbol: "arrowshape.turn.up.left",
                     word: ThreadCardsRegistry.showsDraftCard(threadId: t.threadId, m) ? ThreadPhoneWords.continueDraft : ThreadPhoneWords.replyTo(t.sender)) { _ = state.reply(m) },
            PhoneKey(id: id(.fieldKey), slot: .fieldKey, symbol: "ellipsis", word: "More") { state.sheet = .more },
        ], fieldAccessory: mic)
        set.fieldSign = draft
        return set
    }
}

/// Unit O2.2: the open mail's handed key set, observed (its readers are the frame's bodies); written only by ThreadPhoneKeys.hand.
@MainActor @Observable
final class ThreadKeysHanded {
    static let shared = ThreadKeysHanded()
    var keys: PhoneKeySet?
}
