import Foundation

/// UNIT S1 (ST4 build, 29 Nov 2026): whether the meaning model embeds for the index now, or did inside a given turn: the stall line's `idx=`
/// (PhoneStartMarks.stallWord). GemmaEmbedder's two document entries mark a call's start and end (in place, beside EmbedTimes' own two clock
/// reads). The query's embed (the owner's own search) is not the index's and is not marked. Any thread: two doubles under a lock. The Mac
/// compiles a version that records nothing (its lines unchanged; no reader there).
public enum EmbedPace {
    #if os(iOS)
    nonisolated(unsafe) private static var begun: CFAbsoluteTime = 0
    nonisolated(unsafe) private static var last: CFAbsoluteTime = 0
    private static let lock = NSLock()

    /// A document call starts (its own clock read, GemmaEmbedder's `t0`).
    static func began(_ t0: CFAbsoluteTime) { lock.withLock { begun = t0 } }
    /// The call ended (one clock read, as EmbedTimes.note reads one).
    static func ended() { let now = CFAbsoluteTimeGetCurrent(); lock.withLock { begun = 0; last = now } }
    /// A call runs now, or one ended after `since`.
    static func busy(since: CFAbsoluteTime) -> Bool { lock.withLock { begun > 0 || last >= since } }
    #else
    static func began(_ t0: CFAbsoluteTime) {}
    static func ended() {}
    static func busy(since: CFAbsoluteTime) -> Bool { false }
    #endif
}
