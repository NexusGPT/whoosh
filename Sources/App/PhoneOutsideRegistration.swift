import Foundation

/// The root's registration for what reaches the app from OUTSIDE it (round 5): the links of the parts that have no Swift folder in the app
/// (widgets, share) and the notification's mail link. Called by PhoneRegistry.registerAll like a part's own file. A part outside the app asks
/// the root for its line here; the handler lives in a file of the root (ShareInbox.swift, PhoneWidgetFeed.swift) or in the router.
/// `register()` must not read PhoneRouter.shared (the router calls it); the handlers read it later, when a link opens.
@MainActor
enum PhoneOutsideRegistration {
    static func register() {
        // a notification's tap or the Mac's link: the mail opens over the inbox (PhoneRouter.notificationTapped)
        PhoneRegistry.addLink(host: "message") { url in PhoneDeepLink.messageId(url).map { PhoneRouter.shared.notificationTapped(messageId: $0) } ?? false }
        // the Home search widget (screen 70): the search opens with its field focused (SearchPhoneBar focuses on appear)
        PhoneRegistry.addLink(host: "search") { _ in PhoneRouter.shared.openSearch(); return true }
        // Share to Whoosh (screen 71): New message with the shared files (ShareInbox.open)
        PhoneRegistry.addLink(host: "share") { url in ShareInbox.open(url) }   // the host literal: R7 reads it; = ShareInbox.host
    }
}
