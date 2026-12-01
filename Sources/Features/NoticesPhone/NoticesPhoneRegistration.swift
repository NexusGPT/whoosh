import SwiftUI
import UserNotifications

/// The notices part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). The part has no screen: a notice is the system's surface
/// (screens 66 to 68), and the badge belongs to the app icon (screen 74). `register()` runs once, from PhoneRegistry.registerAll, on the main actor;
/// it never reads PhoneRouter.shared (the router calls it).
@MainActor
enum NoticesPhoneRegistration {
    static func register() {
        #if os(iOS)
        PhoneRegistry.addScreen(surface: NoticePreviewIds.surface, overlay: NoticePreviewIds.surface, door: [NoticePreviewIds.open]) { _ in NoticePreview() }
        #endif
        if CoreHost.shared.kind == .fixture {
            NoticeRig.startIfFixture()   // the test copy: an arrival router with this part's poster, recorded, nothing posted to the system
        } else {
            UNUserNotificationCenter.current().setNotificationCategories(NoticeCategories.make())   // the acts of a notice, on a real phone
            NoticeSettings.publishWeights(CoreHost.shared.core.notchAlerts())                         // the extension draws a push by the same weights
            #if os(iOS)
            NoticeLive.startOnPhone()   // unit N1a: the arrivals, the badge and the removal on a real phone (the system's centre)
            UNUserNotificationCenter.current().setNotificationCategories(NoticeCategories.make().union(NoticeKinds.categories()))   // unit N1d: and the failed send's Retry
            #endif
        }
    }
}
