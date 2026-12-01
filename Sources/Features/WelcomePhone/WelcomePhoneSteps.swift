import Foundation

/// The quick start's steps on the phone: the Mac's ten (FirstStartModel), in the Mac's order, plus the phone's second way in at step 6
/// (the Mac's code: scanning, refused, arriving). `done` hands the window to the inbox; Skip at step 6 ends there too, on the inbox's own empty state
/// (screen 8c: one screen, the inbox part's `no-account` state, with its tabs, top keys and list bar).
enum WelcomeStep: String, CaseIterable {
    case first, search, swipes, labels, privacy, account, scanning, refused, arriving, ai, replies, notify, done

    /// The step's place among the ten: the dots and "Step n of 10".
    var number: Int {
        switch self {
        case .first: 1
        case .search: 2
        case .swipes: 3
        case .labels: 4
        case .privacy: 5
        case .account, .scanning, .refused, .arriving: 6
        case .ai: 7
        case .replies: 8
        case .notify: 9
        case .done: 10
        }
    }

    /// The accepted drawing's screen id (boards/iphone-screens-s1/g0.mjs). The account step showing a refusal is 6b.
    func screen(refusal: Bool) -> String {
        switch self {
        case .account: refusal ? "6b" : "6"
        case .scanning, .refused, .arriving: "6a"
        case .notify: "8a"
        case .done: "8b"
        default: String(number)
        }
    }
}

/// One control a step draws: its ax id and its word (a catalogue key). The screen and the `rows` answer both read this table,
/// so a control the check taps is a control the screen draws, and no act exists without its drawn control.
struct WelcomeControl: Equatable {
    let ax: String
    let label: String
}

enum WelcomeControls {
    static let next = WelcomeControl(ax: "iphone-welcome.continue", label: "Continue")
    static let back = WelcomeControl(ax: "iphone-welcome.back", label: "Back")
    static let skip = WelcomeControl(ax: "iphone-welcome.skip", label: "Skip")
    static let scan = WelcomeControl(ax: "iphone-welcome.scan", label: "Scan the code from your Mac")
    static let noMac = WelcomeControl(ax: "iphone-welcome.no-mac", label: "No Mac yet")
    static let cancel = WelcomeControl(ax: "iphone-welcome.cancel", label: "Cancel")
    static let scanAgain = WelcomeControl(ax: "iphone-welcome.scan-again", label: "Scan again")
    static let allow = WelcomeControl(ax: "iphone-welcome.allow", label: "Allow notifications")
    /// 8a's Skip: notifications not now (the id the leave path and J4 click)
    static let notNow = WelcomeControl(ax: "iphone-welcome.not-now", label: "Skip")
    // screen 6's card (the Mac's add path, drawn in the phone's look)
    static let address = WelcomeControl(ax: "iphone-welcome.add.address", label: "Email")
    static let password = WelcomeControl(ax: "iphone-welcome.add.password", label: "Password")
    static let addContinue = WelcomeControl(ax: "iphone-welcome.add.continue", label: "Continue")
    static let manual = WelcomeControl(ax: "iphone-welcome.add.manual", label: "Manual setup")
    static let details = WelcomeControl(ax: "iphone-welcome.add.details", label: "Details")
    // step 2's try-it (g0.mjs frame 2): the field, and its clear key while it holds a word
    static let tryField = WelcomeControl(ax: "iphone-welcome.try.field", label: "Search or type a command")
    static let tryClear = WelcomeControl(ax: "iphone-welcome.try.clear", label: "Clear")
    /// ends the typing on step 2 (the card and its keys come back), drawn beside the field while it holds the keyboard
    static let tryDone = WelcomeControl(ax: "iphone-welcome.try.done", label: "Done")
    /// step 7's key on the search row while the search model is not on the phone (its word is the state's: Download model, Retry)
    static let download = WelcomeControl(ax: "iphone-welcome.ai.download", label: "Download model")
    /// ruling A1: step 7's way on for a line that reads "off": Sorting opens the AI settings' Decisions page (who decides), Writing and asking
    /// the AI and agents page (the keys)
    static let sortingOn = WelcomeControl(ax: "iphone-welcome.ai.sorting.on", label: "Turn on")
    static let writingKey = WelcomeControl(ax: "iphone-welcome.ai.writing.key", label: "Add a key")

    /// The controls each step always draws. Screen 6 adds Details while a refusal has the server's words behind it (WelcomeAddFlow).
    static func of(_ step: WelcomeStep) -> [WelcomeControl] {
        switch step {
        case .first: [skip, next]
        case .search: [tryField, back, skip, next]
        case .swipes, .labels, .privacy, .ai, .replies: [back, skip, next]
        case .account: [address, password, addContinue, manual, scan, back, skip]
        case .scanning: [cancel, noMac]
        case .refused: [scanAgain, noMac]
        case .arriving: [next]
        case .notify: [back, notNow, allow]
        case .done: []
        }
    }

    /// The text inputs each step draws: screen 6's address and its secure password field (owner, 19 Nov 2026: the phone adds its own mail).
    static func fields(_ step: WelcomeStep) -> [String] { step == .account ? ["email", "secure"] : [] }
}

/// The phone's second way in, the Mac's code (screen 6a), against what the engine can do (SPEC A185: no redeem of a Mac's code, no account
/// pull). Until it can, the row "Scan the code from your Mac" stays drawn on screen 6, marked "Coming soon", and does nothing: no screen 6a,
/// no camera question (lead's default of 19 Nov, after round 8: on a real phone the scan ended on a live camera with no outcome).
enum WelcomeTransfer {
    /// THE switch: true the day the engine redeems a Mac's code and pulls its accounts. This one line brings screen 6a back; its flow stays below.
    static let macToPhoneTransferExists = false
    /// A test copy may open the route so screen 6a's cases stay driven (`iphone-welcome.test-transfer-on`); a real phone never can.
    @MainActor static var testOpen = false
    @MainActor static var offered: Bool { macToPhoneTransferExists || (WelcomeTestCopy.on && testOpen) }
}
