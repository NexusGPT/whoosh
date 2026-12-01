import Foundation

/// The accounts a Focus filter lets notify (screen 72, risk RI-42). One small store, read by the notice decision (`ArrivalRouter` through its settings port)
/// and written by the Focus filter's `perform` (IntentsPhoneFocus.swift). An empty set means no filter: every account the owner allowed still notifies.
/// Thread-safe (the router decides off the main thread); the choice survives a relaunch while the Focus stays on, so a notice that arrives in a cold start is judged.
final class IntentsFocusStore: @unchecked Sendable {
    static let shared = IntentsFocusStore()
    private static let key = "whoosh.focus-filter.accounts"

    private let lock = NSLock()
    private var chosen: Set<String>

    private init() {
        chosen = Set(UserDefaults.standard.stringArray(forKey: Self.key) ?? [])
    }

    /// The Focus turned on with these accounts, or off with none.
    func set(_ accountIds: [String]) {
        let ids = Set(accountIds)
        lock.lock(); chosen = ids; lock.unlock()
        UserDefaults.standard.set(ids.sorted(), forKey: Self.key)
    }

    /// False only when a filter is on and this account is not in it.
    func allows(accountId: String) -> Bool {
        lock.lock(); defer { lock.unlock() }
        return chosen.isEmpty || chosen.contains(accountId)
    }

    var accountIds: [String] {
        lock.lock(); defer { lock.unlock() }
        return chosen.sorted()
    }
}
