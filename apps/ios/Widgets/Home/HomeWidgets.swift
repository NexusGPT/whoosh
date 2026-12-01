import SwiftUI
import WidgetKit

/// The Home widget extension (apps/ios/project.yml target WhooshHomeWidgets): the count widget and the search widget of screen 70.
@main
struct WhooshHomeWidgets: WidgetBundle {
    var body: some Widget {
        HomeCountWidget()
        HomeSearchWidget()
    }
}
