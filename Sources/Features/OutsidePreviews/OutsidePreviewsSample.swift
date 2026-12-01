import Foundation

/// What the Home widgets show, read the way the app's own feed reads it (Sources/App/PhoneWidgetFeed.swift): the Needs Reply tab's count and its newest mails.
@MainActor
struct OutsidePreviewsSample {
    struct Recent: Hashable { let sender: String; let subject: String; let time: String }
    let waiting: Int
    let recent: [Recent]
    /// The small widget's senders line by the widget's own rule (HomeWidgetNames: whole first names within its budget).
    var names: String { HomeWidgetNames.line(recent.map(\.sender)) }
    /// The Search widget's field word, the catalogue's (the phone's own field says the same).
    let field = Words.text("Search or type a command")

    static var current: OutsidePreviewsSample?

    static func make(_ app: AppModel = .shared) -> OutsidePreviewsSample {
        let waiting = app.counts.tabs.first { $0.tabId == "needs-reply" }.map { Int($0.waiting) } ?? 0
        let rows = app.core.inbox(query: InboxQuery(tabId: "needs-reply", accountId: nil, labelId: nil)).prefix(OutsidePreviewsMetrics.recentRows)
        let recent = rows.map { r in
            Recent(sender: r.senderName, subject: r.subject, time: PhoneTime.words(r.receivedAtMs))   // the list's rule, as the widget prints it
        }
        return OutsidePreviewsSample(waiting: waiting, recent: Array(recent))
    }
}
