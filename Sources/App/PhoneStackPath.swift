import SwiftUI

// The phone's ONE navigation stack (lead's ruling of 18 Nov 2026, docs/lanes/root-round3.md; docs/IPHONE-CONTRACT.md section 1). A pushed screen
// never opens a NavigationStack of its own: measured on the hidden phone, one inner stack left Mailboxes on screen and every later push blank.
// A screen with pages of its own registers them here; the root's stack draws one path: each route of PhoneNav, followed by its owner's pages.
// PhoneNav and its reducer stay pure (routes only); each part's own page path stays the truth for its pages (the probes and checks read it).

/// One element of the root stack's path: a route of `PhoneNav.path`, or a page of the screen whose surface is `owner`, in that part's page type.
/// Root round 16x: each item carries the `token` it was given when it was pushed (PhoneStackTokens). The system matches its pages to items by value:
/// without the token, an inbox pushed again while the system still removed the previous inbox was EQUAL to it, and the system kept two pages for one
/// item with a top that no longer matched the path (trial D: K8, K10). With it, an item pushed is never equal to an item pushed before it.
enum PhoneStackItem: Hashable {
    case route(PhoneRoute, token: Int)
    case page(owner: String, AnyHashable, token: Int)

    var token: Int {
        switch self {
        case .route(_, let t), .page(_, _, let t): t
        }
    }
}

/// The tokens of the path, given ONCE when an item is pushed and kept while it stays on the path. Stored here, beside the path it numbers: the
/// last list of items (without tokens) and its tokens. A new list keeps the tokens of its common prefix with the last one and draws a new token for
/// every item after it, from a counter that only grows (`next`, never reset, `fixture reset` included). The same list asked twice (a body that runs
/// again) gets the same tokens: no pass of the body makes a new stack.
@MainActor
enum PhoneStackTokens {
    enum Key: Hashable { case route(PhoneRoute), page(String, AnyHashable) }
    private static var lastKeys: [Key] = []
    private static var lastTokens: [Int] = []
    private static var next = 1

    static func assign(_ keys: [Key]) -> [Int] {
        var common = 0
        while common < keys.count, common < lastKeys.count, keys[common] == lastKeys[common] { common += 1 }
        var tokens = Array(lastTokens.prefix(common))
        for _ in common..<keys.count { tokens.append(next); next += 1 }
        lastKeys = keys
        lastTokens = tokens
        return tokens
    }

    /// Unit LV1's cut (DuoPanesOpener): an item taken out from UNDER the top leaves every other item its token, so the top is not made anew.
    static func drop(_ key: Key) {
        guard let i = lastKeys.lastIndex(of: key), i < lastKeys.count - 1 else { return }
        lastKeys.remove(at: i); lastTokens.remove(at: i)
    }
}

/// The pages one screen draws after its own route: read its page path, write it back (the system's pop or swipe back), draw one page.
struct PhonePages {
    let owner: String
    let read: @MainActor () -> [AnyHashable]
    let write: @MainActor ([AnyHashable]) -> Void
    let view: @MainActor (AnyHashable) -> AnyView?
}

@MainActor
extension PhoneRegistry {
    private static var pageOwners: [String: PhonePages] = [:]

    /// What a part's register() calls: `owner` is its registered screen's surface; `Page` its own Hashable page type.
    static func addPages<Page: Hashable, V: View>(owner: String, read: @escaping @MainActor () -> [Page], write: @escaping @MainActor ([Page]) -> Void,
                                                  view: @escaping @MainActor (Page) -> V) {
        guard pageOwners[owner] == nil else { conflicts.append("pages " + owner); return }
        pageOwners[owner] = PhonePages(owner: owner, read: { read().map { AnyHashable($0) } },
                                       write: { write($0.compactMap { $0.base as? Page }) },
                                       view: { ($0.base as? Page).map { AnyView(view($0)) } })
    }

    /// The root stack's one path: each route, then the pages its owner holds now.
    static func stackPath(_ routes: [PhoneRoute]) -> [PhoneStackItem] {
        registerAll()
        var keys: [PhoneStackTokens.Key] = []
        for route in routes {
            keys.append(.route(PhoneThreadInPlace.stackForm(route)))   // one page per thread, its message changed in place
            if let p = pageOwners[route.surfaceName] { keys += p.read().map { .page(p.owner, $0) } }
        }
        let tokens = PhoneStackTokens.assign(keys)
        return zip(keys, tokens).map { key, token in
            switch key {
            case .route(let r): .route(r, token: token)
            case .page(let owner, let v): .page(owner: owner, v, token: token)
            }
        }
    }

    /// The system moved the one path: the routes go to the router's reducer, each owner still on the stack gets its pages back.
    static func stackPathChanged(_ items: [PhoneStackItem], router: PhoneRouter) {
        var routes: [PhoneRoute] = []
        var pages: [String: [AnyHashable]] = [:]
        for item in items {
            switch item {
            case .route(let r, _): routes.append(r)
            case .page(let owner, let v, _): pages[owner, default: []].append(v)
            }
        }
        // the stack holds the path without a cover on top (PhoneStackCover); the router keeps it over what the system wrote, unless the system
        // popped the page it covers (a back swipe on the reply: both leave, the router drops the reply and its `leave` keeps the draft)
        let under = PhoneCover.stacked(router.nav.path)
        let cover = PhoneCover.isCover(router.nav.path.last) && routes.count >= under.count ? router.nav.path.suffix(1) : []
        if routes != under.map(PhoneThreadInPlace.stackForm) { router.pathChanged(PhoneThreadInPlace.routerForm(routes, router: under) + cover) }
        for route in routes {
            guard let p = pageOwners[route.surfaceName] else { continue }
            let now = pages[p.owner] ?? []
            if p.read() != now { p.write(now) }
        }
    }

    static func pageView(owner: String, _ value: AnyHashable) -> AnyView {
        registerAll()
        return pageOwners[owner]?.view(value) ?? AnyView(Color.clear.accessibilityIdentifier("iphone-root.unregistered-page." + owner))
    }

    static var pageOwnerSurfaces: [String] { registerAll(); return pageOwners.keys.sorted() }

    /// Unit LV1 (DuoPanesOpener): an owner's pages now, read with no token given (stackPath gives them), and written back by the opener's cut.
    static func pages(of owner: String) -> [AnyHashable] { registerAll(); return pageOwners[owner]?.read() ?? [] }
    static func setPages(of owner: String, _ pages: [AnyHashable]) { pageOwners[owner]?.write(pages) }
}
