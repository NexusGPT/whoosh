import Foundation
import WidgetKit

/// Writes what the Home widgets show (screen 70; written by the root from the widgets part's patch, round 5): the count of mail to answer
/// (the Needs Reply tab's `waiting`) and its newest mails, as one JSON file in <PhoneSharedFolder.folder("widgets")>/home-snapshot.json.
/// The widget extension reads the same file through the same function (apps/ios/Widgets/Home, the widgets part's). Nothing leaves the phone.
@MainActor
enum PhoneWidgetFeed {
    static let folder = "widgets"
    static let file = "home-snapshot.json"
    private static let needsReplyTab = "needs-reply"
    private static let recentRows = 3

    /// `receivedAtMs` lets the widget print the time by the list's rule when it draws (HomeRecent.shownTime); `time` is that rule's word now.
    private struct Recent: Codable { let id: String; let sender: String; let subject: String; let time: String; let receivedAtMs: Int64 }
    private struct Snapshot: Codable { let waiting: Int; let recent: [Recent] }

    static func publish(_ app: AppModel) {
        guard let dir = PhoneSharedFolder.folder(folder) else { return }
        let waiting = app.counts.tabs.first { $0.tabId == needsReplyTab }.map { Int($0.waiting) } ?? 0
        let rows = app.core.inbox(query: InboxQuery(tabId: needsReplyTab, accountId: nil, labelId: nil)).prefix(recentRows)
        let recent = rows.map { r in
            Recent(id: r.messageId, sender: r.senderName, subject: r.subject, time: PhoneTime.words(r.receivedAtMs), receivedAtMs: r.receivedAtMs)
        }
        guard let data = try? JSONEncoder().encode(Snapshot(waiting: waiting, recent: recent)) else { return }
        let url = dir.appendingPathComponent(file)
        guard data != (try? Data(contentsOf: url)) else { return }
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try? data.write(to: url, options: .atomic)
        WidgetCenter.shared.reloadAllTimelines()
    }
}
