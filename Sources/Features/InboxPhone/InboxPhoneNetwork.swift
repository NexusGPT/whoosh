import Foundation
import Network
import Observation

/// Whether the phone has a network path (screen 14). Offline is not an error on the phone: the stored list stays and every act still
/// commits to the local store (docs/IPHONE-CONTRACT.md "Error and empty words"; risk RI-35). The real engine's phone reads the system's
/// path (NWPathMonitor, event-driven). The test engine has no path of its own: its door `fixture offline on|off` is read instead, by a
/// light re-read while the inbox is on screen in a test copy only (the door posts no event).
@MainActor @Observable
final class InboxPhoneNetwork {
    static let shared = InboxPhoneNetwork()

    /// What the banner draws and the socket reads: one value, so the probe and the picture cannot disagree.
    private(set) var offline = false
    @ObservationIgnored private var monitor: NWPathMonitor?

    private init() {}

    /// Starts the system's path monitor once (real engine). Each change hops to the main actor carrying a Bool only.
    func start(_ m: AppModel) {
        if m.host.fixture != nil { readFixture(m); return }
        guard monitor == nil else { return }
        let mon = NWPathMonitor()
        mon.pathUpdateHandler = { path in
            let off = path.status != .satisfied
            Task { @MainActor in InboxPhoneNetwork.shared.set(off) }
        }
        mon.start(queue: DispatchQueue(label: "whoosh.inbox.network"))
        monitor = mon
    }

    /// The test engine's door, read under its own lock. No-op under the real engine.
    func readFixture(_ m: AppModel) {
        guard let f = m.host.fixture else { return }
        set(f.lock.withLock { f.outboxHold.offline })
    }

    /// True while a test engine serves the phone: the inbox screen then re-reads the door while it is up.
    func watchesFixture(_ m: AppModel) -> Bool { m.host.fixture != nil }

    private func set(_ off: Bool) { if offline != off { offline = off } }

    /// "09:12": the newest successful sync the engine reports for any account; nil when it reports none (no time is invented).
    static func lastSync(_ states: [SyncState]) -> String? {
        guard let ms = states.compactMap(\.lastSyncedMs).max() else { return nil }
        return PhoneTime.words(ms)
    }
}
