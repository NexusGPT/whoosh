#if os(iOS)
import ActivityKit
import Foundation

// SHARED FILE. The app (module WhooshUI) and the Live Activity extension (target WhooshLiveActivity) each compile this one file
// (docs/lanes/liveactivity.md "Outside the Owns": apps/ios/project.yml lists it for the extension). ActivityKit pairs the app's activity
// with the extension's view by this type's name and its Codable shape, so the two copies must stay one file. It imports only
// ActivityKit and Foundation: the extension has no Words catalogue, no core and no constants, so every word and number arrives in the state.

/// The send countdown of screen 69: one activity per outbox entry in its undo window.
struct SendCountdownAttributes: ActivityAttributes {
    /// What the activity is showing.
    enum Phase: String, Codable, Hashable, Sendable {
        /// the undo window runs: the countdown, the ring and Undo
        case undo
        /// the send is due and waits for the network: the outbox line, no countdown (screen 69, second row)
        case waiting
    }

    struct ContentState: Codable, Hashable, Sendable {
        var phase: Phase
        /// the window opened (endsAt minus totalSeconds); the ring and the timer run between the two with no update
        var startedAt: Date
        var endsAt: Date
        /// the window in whole seconds, from UNDO_SEND_DEFAULT_S unless the setting moved it (UndoCountdown clamps it)
        var totalSeconds: Int
        /// the first line's words, already in the owner's language: what comes before the seconds in the Mac's sentence "Sending in %@ s"
        /// ("Sending in"), or the outbox line while waiting ("Outbox · 1 mail")
        var heading: String
        /// what comes after the seconds in that sentence ("s"); empty while waiting. The live row shows a clock after the heading and no unit
        /// (a system timer prints minutes and seconds only); the frozen picture shows "<heading> 6 <unit>" as the board draws it.
        var unit: String
        /// the second line ("to <recipient>", or the waiting words)
        var recipient: String
        /// the Undo control's word
        var undoWord: String
    }

    /// The outbox entry this activity counts for: Undo cancels this one.
    var outboxId: String
}

/// The one name the extension's Undo intent posts in the app's process and the controller listens for. It is typed twice, here and in
/// apps/ios/Widgets/LiveActivity/UndoSendIntent.swift (that file cannot import the package); checks/liveactivityphone-check.py reads both.
enum SendCountdownSignal {
    static let undo = "whoosh.liveactivity.undo"
    static let outboxKey = "outboxId"
}
#endif
