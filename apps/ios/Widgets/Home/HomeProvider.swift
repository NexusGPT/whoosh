import WidgetKit

struct HomeEntry: TimelineEntry {
    let date: Date
    let snapshot: HomeSnapshot
}

/// One provider for both widgets: the snapshot the app wrote; in a preview (the gallery, Xcode) the design sample; otherwise the empty one,
/// never an invented count.
struct HomeProvider: TimelineProvider {
    static func snapshot(isPreview: Bool) -> HomeSnapshot {
        HomeSnapshotStore.read() ?? (isPreview ? HomeSample.snapshot() : .empty)
    }

    func placeholder(in context: Context) -> HomeEntry { HomeEntry(date: Date(), snapshot: HomeSample.snapshot()) }

    func getSnapshot(in context: Context, completion: @escaping (HomeEntry) -> Void) {
        completion(HomeEntry(date: Date(), snapshot: Self.snapshot(isPreview: context.isPreview)))
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<HomeEntry>) -> Void) {
        let now = Date()
        let entry = HomeEntry(date: now, snapshot: Self.snapshot(isPreview: context.isPreview))
        completion(Timeline(entries: [entry], policy: .after(now.addingTimeInterval(HomeWidgetShared.refreshSeconds))))
    }
}
