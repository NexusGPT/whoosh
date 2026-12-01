#if os(iOS)
import Foundation

/// The test copy's way to run an intent without Siri: the socket's `fixture intent <act> <words...>` (a served verb; the line is in _captures/intents/outside-owns.patch).
/// It builds the REAL intent and runs its `perform`, so what a check sees is what Siri or Shortcuts would do in the app. Acts:
///   search-mail <words...>        SearchMailIntent
///   new-message <address|name>    NewMessageIntent
///   focus <account-id,...>|off    WhooshFocusFilter with those accounts, or with none (the Focus turned off)
/// `fixture reset` clears the filter, as the Focus turning off would. Nothing here runs on a copy that never receives the verb.
@MainActor
enum IntentsPhoneRig {
    private static var installed = false

    static func install() {
        guard !installed else { return }
        installed = true
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("intent"), object: nil, queue: nil) { note in
            let args = note.userInfo?["args"] as? [String] ?? []
            MainActor.assumeIsolated { run(args) }
        }
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            IntentsFocusStore.shared.set([])
        }
    }

    private static func run(_ args: [String]) {
        guard let act = args.first else { return }
        let rest = Array(args.dropFirst())
        Task { @MainActor in
            switch act {
            case "search-mail":
                _ = try? await SearchMailIntent(words: rest.joined(separator: " ")).perform()
            case "new-message":
                _ = try? await NewMessageIntent(recipient: rest.joined(separator: " ")).perform()
            case "focus":
                var filter = WhooshFocusFilter()
                let ids = rest.first == "off" ? [] : (rest.first ?? "").split(separator: ",").map(String.init)
                filter.accounts = IntentsPhoneAccounts.entities(for: ids)
                _ = try? await filter.perform()
            default:
                break
            }
        }
    }
}
#endif
