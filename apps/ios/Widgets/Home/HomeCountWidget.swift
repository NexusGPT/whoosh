import SwiftUI
import WidgetKit

/// Screen 70, left: the count of mail to answer, the Whoosh mark and the senders. The lock-screen circle shows the count alone. The views are
/// HomeWidgetViews.swift (Sources/Features/OutsidePreviews, compiled by this target and by the app's package).
struct HomeCountWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: HomeWidgetShared.countKind, provider: HomeProvider()) { entry in
            HomeCountView(entry: entry).containerBackground(WhooshPalette.background, for: .widget)
        }
        .configurationDisplayName("Needs Reply")
        .supportedFamilies([.systemSmall, .accessoryCircular])
    }
}

struct HomeCountView: View {
    let entry: HomeEntry
    @Environment(\.widgetFamily) private var family

    var body: some View {
        if family == .accessoryCircular { lock } else { small }
    }

    private var small: some View {
        HomeCountSmallView(waiting: entry.snapshot.waiting, names: names, head: String(localized: "Needs Reply"), mark: Image("WhooshMark"))
    }

    private var lock: some View {
        ZStack {
            AccessoryWidgetBackground()
            HomeCountLockView(waiting: entry.snapshot.waiting)
        }
    }

    private var names: String { HomeWidgetNames.line(entry.snapshot.recent.map(\.sender)) }
}

#Preview(as: .systemSmall) {
    HomeCountWidget()
} timeline: {
    HomeEntry(date: Date(), snapshot: HomeSample.snapshot())
}
