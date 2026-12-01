import Foundation

/// Root round 16ad: `fixture tab-empty <tab id>` (FixtureVerbs.swift, test copies on the phone). Drawn frame 14 ("Nothing here, and no network")
/// shows the Needs Reply tab chosen and EMPTY under the offline line; no other verb reaches that state. The tab then holds no mail (`belongs`
/// answers false for it, so its list is empty) and no count (`tabCount` answers zero unread, zero waiting); every other tab and view keeps its
/// mail and its figure, the mail itself is untouched. `fixture reset` puts it back (FixtureReset.swift). An id that is no tab is refused.
extension FixtureCore {
    public func emptyTab(_ tabId: String) -> Bool {
        let known: Bool = lock.withLock {
            guard fx.tabs.contains(where: { $0.id == tabId }) || splitTabRows.contains(where: { $0.id == tabId }) else { return false }
            emptiedTabs.insert(tabId)
            return true
        }
        if known { emit() }
        return known
    }
}
