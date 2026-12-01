import Foundation

struct HomeRecent: Codable, Hashable, Sendable {
    let id: String
    let sender: String
    let subject: String
    let time: String
    /// When the mail arrived (ms since 1970), when the feed writes it; the widget then prints the time by the phone list's rule (PhoneTime.words, Sources/Features/PhoneFrame/PhoneTime.swift) at the
    /// moment it draws, so a mail of this morning reads "Yesterday" tomorrow without the app running. Absent: the feed's own `time` word.
    var receivedAtMs: Int64? = nil

    func shownTime(now: Date = Date()) -> String { receivedAtMs.map { PhoneTime.words($0, now: now) } ?? time }
}

/// What the app publishes: the count of mail to answer and the newest of it. Nothing else leaves the app.
struct HomeSnapshot: Codable, Equatable, Sendable {
    let waiting: Int
    let recent: [HomeRecent]

    static let empty = HomeSnapshot(waiting: 0, recent: [])
}

enum HomeSnapshotStore {
    /// The app's last snapshot (the file the app's feed writes in the part's shared folder), or nil when it never wrote one or the folder is not granted.
    static func read() -> HomeSnapshot? {
        guard let dir = PhoneSharedFolder.folder(HomeWidgetShared.folder),
              let data = try? Data(contentsOf: dir.appendingPathComponent(HomeWidgetShared.file)) else { return nil }
        return try? JSONDecoder().decode(HomeSnapshot.self, from: data)
    }
}

/// The design fixture the app ships (docs/design/fixtures/mac-main-sample.json, copied into the extension's resources): what a widget preview and
/// the gallery show, so the picture and the test both read the sample's own numbers.
enum HomeSample {
    static func snapshot(bundle: Bundle = .main) -> HomeSnapshot {
        guard let url = bundle.url(forResource: "mac-main-sample", withExtension: "json"), let data = try? Data(contentsOf: url),
              let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return .empty }
        let tabs = root["tabs"] as? [[String: Any]] ?? []
        let waiting = tabs.first { ($0["id"] as? String) == HomeWidgetShared.needsReplyTab }?["waiting"] as? Int ?? 0
        let messages = root["messages"] as? [[String: Any]] ?? []
        let recent = messages.prefix(HomeWidgetShared.recentRows).compactMap { m -> HomeRecent? in
            guard let id = m["id"] as? String, let sender = m["sender"] as? String, let subject = m["subject"] as? String else { return nil }
            return HomeRecent(id: id, sender: sender, subject: subject, time: m["time"] as? String ?? "")
        }
        return HomeSnapshot(waiting: waiting, recent: Array(recent))
    }
}
