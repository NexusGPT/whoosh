import Foundation

/// What the app (the feed, Sources/App/PhoneWidgetFeed.swift) and the two Home widgets agree on.
/// The widget extension is its own process: it reads the file the app wrote into the shared folder (PhoneSharedFolder), never the core.
enum HomeWidgetShared {
    /// The widgets' folder under the shared root and the one file in it (PhoneSharedFolder.folder; the app's feed, Sources/App/PhoneWidgetFeed.swift, writes the same two words).
    static let folder = "widgets"
    static let file = "home-snapshot.json"
    static let countKind = "io.nexus.whoosh.home.count"
    static let searchKind = "io.nexus.whoosh.home.search"
    /// The split tab whose `waiting` count is the mail to answer (docs/CONSTANTS.md SPLIT_TABS_DEFAULT: Needs Reply).
    static let needsReplyTab = "needs-reply"
    /// The link the search widget opens; the app's router opens the search with its field focused.
    static let searchLink = "whoosh://search"
    /// The Mac's message link (MacShellLinks.scheme); the router opens the thread.
    static let messageLinkPrefix = "whoosh://message/"
    /// Rows the search widget lists (screen 70 draws three).
    static let recentRows = 3
    /// Seconds between two timeline reads when the app has not asked for one sooner.
    static let refreshSeconds: TimeInterval = 900

    static var searchURL: URL { URL(string: searchLink) ?? URL(fileURLWithPath: "/") }
    static func messageURL(_ id: String) -> URL { URL(string: messageLinkPrefix + id) ?? searchURL }
}
