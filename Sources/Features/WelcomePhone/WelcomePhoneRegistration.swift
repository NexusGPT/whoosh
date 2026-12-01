import SwiftUI

/// The quickstart part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). The quick start itself is the first window,
/// before the stack (PhoneRoot.showsWelcome); what it registers here is the ONE add-account screen every other part opens:
/// `PhoneRouter.shared.openPart("iphone-add-account")` (the accounts screen's "+", Settings' accounts page, the empty inbox).
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum WelcomePhoneRegistration {
    static func register() {
        PhoneRegistry.addScreen(surface: "iphone-add-account", overlay: "iphone-add-account", door: ["iphone-inbox.back", "iphone-mailboxes.chip.more", "iphone-mailboxes.add-account"], leave: { WelcomeAddScreenDoor.left() }) { _ in WelcomeAddScreen() }
        PhoneFrameKeys.add(surface: WelcomeAddScreenDoor.surface) { WelcomeAddScreenDoor.keys() }
        PhoneFrameGrounds.add(surface: WelcomeAddScreenDoor.surface, ground: .list)
        // `fixture reset` (a test copy): what a person could have left on the quick start's screens is cleared; the step and the engine are not
        // (round 18). queue nil: the block runs at once on the posting thread, the main actor, so the next click after the reset finds it done.
        resetTokens = [
            NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
                MainActor.assumeIsolated { WelcomePhoneFlow.shared.fixtureReset() }
            },
            NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
                MainActor.assumeIsolated { WelcomeAddRunner.shared.fixtureReset() }
            },
            NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
                MainActor.assumeIsolated { WelcomeReads.shared.fixtureReset() }
            },
        ]
    }
    private static var resetTokens: [NSObjectProtocol] = []
}

/// The add-account screen's acts. It opens clean (the card's fields empty), runs the phone's one add path (WelcomeAddRunner), and an added
/// account takes the person back to the screen that opened it. Cancel (the frame's way-out key) goes back and saves nothing.
@MainActor
enum WelcomeAddScreenDoor {
    static let surface = "iphone-add-account"
    /// how many times an added account took the screen back (the socket's row reads it)
    private(set) static var returns = 0
    /// how many times the screen appeared and how many times the stack dropped it (the socket's row: a push that never drew, or a drop right after)
    private(set) static var appears = 0
    private(set) static var leaves = 0
    private static var open = false

    /// The screen's first appearance after a door: a clean card.
    static func appeared() {
        appears += 1
        guard !open else { return }
        open = true
        WelcomeAddRunner.shared.open(fresh: true)
    }

    /// The stack dropped the screen (Back, Cancel, an added account): the typed password goes with it.
    static func left() {
        leaves += 1
        open = false
        WelcomeAddRunner.shared.stop()
        WelcomeAddRunner.shared.model.startOver(); WelcomeProviderPick.shared.reset()
    }

    @discardableResult
    static func submit() -> Bool {
        WelcomeAddRunner.shared.submit {
            returns += 1
            AppModel.shared.refresh()
            PhoneRouter.shared.send(.back)
        }
    }

    static func keys() -> PhoneKeySet? {
        PhoneKeySet(surface: surface, keys: [
            PhoneKey(id: PhoneKeySet.id(surface, .wayOut), slot: .wayOut, symbol: "xmark", word: "Cancel") { PhoneRouter.shared.send(.back) },
        ])
    }

    /// The screen's clicks, each the act of a control the card draws, live only while the screen is on top.
    static func clicks() -> [String: (AppModel) -> Bool] {
        let model = { WelcomeAddRunner.shared.model }
        func up(_ act: @escaping @MainActor () -> Bool) -> (AppModel) -> Bool { { m in m.surface == surface && act() } }
        var out: [String: (AppModel) -> Bool] = [
            "\(surface).add.address": up { model().setFocus(.address); return true },
            "\(surface).add.password": up { model().setFocus(.password); return true },
            "\(surface).add.continue": up { submit() },
            "\(surface).add.manual": up { model().toggleManual() },
            "\(surface).add.details": up { model().toggleDetails() },
        ]
        for f in WelcomeManualFields.ids {
            out["\(surface).add.manual.\(f)"] = up { model().manualOpen ? { model().setFocus(.init(f)); return true }() : false }
        }
        return out
    }
}

/// The server fields Manual setup draws on the phone (WelcomeAddManual), in order.
enum WelcomeManualFields {
    static let ids = ["imapHost", "imapPort", "smtpHost", "smtpPort", "username"]
}
