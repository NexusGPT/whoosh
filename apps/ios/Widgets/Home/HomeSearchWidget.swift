import SwiftUI
import WidgetKit

/// Screen 70, right: the one field, then the newest mail to answer. The field is a link: it opens the app on the search with the field focused.
struct HomeSearchWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: HomeWidgetShared.searchKind, provider: HomeProvider()) { entry in
            HomeSearchView(entry: entry).containerBackground(WhooshPalette.background, for: .widget)
        }
        .configurationDisplayName("Search")
        .supportedFamilies([.systemMedium])
    }
}

struct HomeSearchView: View {
    let entry: HomeEntry

    var body: some View {
        HomeSearchMediumView(rows: entry.snapshot.recent.prefix(HomeWidgetShared.recentRows).map { HomeWidgetRow(id: $0.id, sender: $0.sender, subject: $0.subject, time: $0.shownTime(now: entry.date)) },
                             searchWord: String(localized: "Search or type a command"), searchURL: HomeWidgetShared.searchURL, messageURL: HomeWidgetShared.messageURL)
    }
}

#Preview(as: .systemMedium) {
    HomeSearchWidget()
} timeline: {
    HomeEntry(date: Date(), snapshot: HomeSample.snapshot())
}
