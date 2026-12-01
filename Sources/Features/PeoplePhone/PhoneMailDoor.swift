import Foundation

/// The one way these screens open a mail: its thread is pushed on the phone's one stack over the screen that listed it, so Back lands on that
/// screen again. The mail may sit on another tab of the inbox or past its first page: the door finds its tab, then asks the thread to open it by
/// its id (the search screen's own door, SearchPhoneActs.openResult). False, and nothing changes, when no tab holds the mail.
@MainActor
enum PhoneMailDoor {
    @discardableResult
    static func open(_ messageId: String, in m: AppModel) -> Bool {
        if m.knownRow(messageId) == nil {
            guard let tab = m.tabIds.first(where: { t in m.core.inbox(query: InboxQuery(tabId: t, accountId: nil, labelId: nil)).contains { $0.messageId == messageId } }) else { return false }
            m.tab = tab; m.accountFilter = nil
        }
        #if os(iOS)
        m.refreshNow(); m.focus(messageId: messageId)   // unit A2.1: this caller needs the landing
        #else
        m.refresh(); m.focus(messageId: messageId)
        #endif
        return ThreadPhoneState.shared.open(messageId: messageId, unfolding: nil, in: m)
    }
}
