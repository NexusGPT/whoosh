import SwiftUI

/// ONE THREAD PAGE, ITS MAIL CHANGED IN PLACE (the lead's read on the opened Duo, 23 Nov, s07: five letters typed fast left the router on the inbox
/// alone while the right half still drew a mail, grey under the page depth's dim; the panes' preview replaced the thread route once per letter).
/// The open mail's screen draws the message its own state holds (ThreadPhoneRegistration: the route's argument is not read), so the stack keeps
/// ONE page for a thread whatever its message: a replaced message is no new page, no transition, no dim. The router keeps the real route.
@MainActor
enum PhoneThreadInPlace {
    /// The route as the stack holds it: a thread without its message (one key, one token, one page); every other route as it is.
    static func stackForm(_ r: PhoneRoute) -> PhoneRoute { r.isThread ? .thread("") : r }

    /// The routes the system wrote, back in the router's own form: a thread takes the router's message at the same place.
    static func routerForm(_ routes: [PhoneRoute], router path: [PhoneRoute]) -> [PhoneRoute] {
        routes.enumerated().map { i, r in r.isThread && i < path.count && path[i].isThread ? path[i] : r }
    }

    /// A nil overlay never takes the mail on top away while the right half holds it: on two panes always (the lead's ruling, 23 Nov: the path
    /// ends with ONE thread item while the right half holds a mail; s09: the search's open and its screen's appear each wrote nil, the router
    /// popped the thread, a preview pushed it back, the next nil popped it again), and wherever the nil is the search taking the surface.
    static func keepsTheMail(_ app: AppModel, _ nav: PhoneNav) -> Bool {
        guard app.overlay == nil, nav.path.last?.isThread == true else { return false }
        return PhonePanes.twoDrawn || (app.surface == SearchPhoneKeys.surface && nav.searching && PhonePanes.listShown())   // the list hidden: the search is the only pane
    }
}
