import SwiftUI
import Observation

/// The pages the home list pushes. Each is one row of a list and one file of this folder. The page words are ids: `iphone-settings.row.<word>`.
/// `sync` is the Devices page (screen 63): its word stays, the doors of other parts name it.
enum SettingsPhonePage: String, CaseIterable, Hashable, Identifiable {
    case accounts, account, notifications, sync, swipes, general, language, appearance, about
    var id: String { rawValue }

    /// The tile's line sign: the Mac's own for the panes it has (SettingsPane). The tile itself is neutral (look S1: no hue).
    var symbol: String {
        switch self {
        case .accounts, .account: return SettingsPane.accounts.symbol
        case .notifications: return SettingsPane.notifications.symbol
        case .sync: return "laptopcomputer.and.iphone"
        case .swipes: return "arrow.left.arrow.right"
        case .general: return SettingsPane.general.symbol
        case .language: return "globe"
        case .appearance: return "circle.lefthalf.filled"
        case .about: return "info.circle"
        }
    }
    @MainActor var title: String {
        switch self {
        case .accounts, .account: return SettingsPhoneWords.accounts
        case .notifications: return SettingsPhoneWords.notifications
        case .sync: return SettingsPhoneWords.devices
        case .swipes: return SettingsPhoneWords.swipes
        case .general: return SettingsPhoneWords.general
        case .language: return SettingsPhoneWords.language
        case .appearance: return SettingsPhoneWords.appearance
        case .about: return SettingsPhoneWords.about
        }
    }
}

/// What the screen holds beyond the core: the page stack, the account and the open choice of a page, the finder, the review of a removal.
/// A setting itself is never kept here: language and appearance are `GeneralStore`'s (the record the Mac reads), the accounts are
/// `AccountsSession`'s, the notice weights are the core's notch alerts, the swipes are `SwipeSettings`'s, the sync line is the core's
/// `settings_sync/*` state (SettingsPhoneSync).
@MainActor @Observable
final class SettingsPhoneState {
    static let shared = SettingsPhoneState()

    var path: [SettingsPhonePage] = []
    /// `fixture reset` puts the screen back as a first visit finds it: no page, no open choice, no edit mode, no finder or typed text, no swipe tried,
    /// no confirm pending, no signature draft. It clears nothing the engine owns (accounts, settings, the core's sync state).
    func fixtureReset() {
        path = []; accountId = ""; editing = false; openChoice = ""; finding = false; query = ""; swipeTried = ""; retries = 0
        AccountsSession.shared.removing = nil
        AccountsSession.shared.clearDrafts()
        // The two choices of this part that are stored app-wide (the Mac's record): a check that picked Dark or a language must not leave it for the
        // next screen's check (`preferredColorScheme` of the schemed pages follows the stored pick).
        if GeneralStore.shared.appearance != .auto { _ = GeneralStore.shared.setAppearance(.auto) }
        if GeneralStore.shared.language != Words.system { _ = GeneralStore.shared.setLanguage(Words.system) }
    }

    /// Counts Sync now presses; the Devices page reads it so a press redraws it on the input frame.
    private(set) var retries = 0
    /// The account the account page (screen 54) shows. The removal review is the Mac's own state: `AccountsSession.removing` (one name per thing).
    var accountId = ""
    /// Accounts page in edit mode: each row shows its move keys.
    var editing = false
    /// The one open choice of a page: a notice kind's word, a swipe slot's word, `undo` or `badge`. A second tap on it closes it.
    var openChoice = ""
    /// The finder (the frame's field "Find a setting"): open or not, and what was typed.
    var finding = false
    var query = ""
    /// The last swipe tried on the sample row, as the act's own words ("Marked done").
    var swipeTried = ""

    /// A test copy: the rig's control socket folder is set. A real copy never is.
    #if os(macOS) || DEBUG   // root round 15e: no test name and no test engine in a Release iPhone build
    static let testCopy = !(ProcessInfo.processInfo.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty
    #else
    static let testCopy = false
    #endif

    var current: SettingsPhonePage? { path.last }

    func open(_ page: SettingsPhonePage) {
        #if os(iOS)
        if page == .notifications { SettingsPhoneOutside.shared.open(); return }   // unit N1b: Whoosh's page in the iPhone's Settings, never an in-app page
        #endif
        openChoice = ""; if path.last != page { path.append(page) }
    }
    func openAccount(_ id: String) { accountId = id; open(.account) }

    /// One step back: the finder first, then a page. False on the home list with nothing to close.
    @discardableResult func back() -> Bool {
        openChoice = ""; AccountsSession.shared.removing = nil; editing = false
        if finding && path.isEmpty { closeFinder(); return true }
        guard !path.isEmpty else { return false }
        path.removeLast(); return true
    }

    /// The home or one of its pages appeared: the screen word is written only while Settings is the top screen of the one stack. A late appear
    /// under a screen of another part (the AI screens opened from the home rows) must not take the word. The test door `iphone-settings.appear`
    /// runs this same function on a test copy.
    func appeared(_ m: AppModel) {
        guard PhoneRouter.shared.nav.top == .settings else { return }
        if m.surface != SettingsPhoneKeys.surface { m.surface = SettingsPhoneKeys.surface }
    }

    /// The frame's way-out key: a page back, else off the screen (Done's own path).
    func leave(_ m: AppModel) { if !back() { close(m) } }

    /// Closes the screen: the stack empties, the overlay the Mailboxes screen set goes away.
    func close(_ m: AppModel) { path = []; openChoice = ""; editing = false; AccountsSession.shared.removing = nil; closeFinder(); m.overlay = nil; m.surface = "iphone-mailboxes" }

    /// The frame's field: opens the finder on the home list.
    func startFinder() { path = []; openChoice = ""; AccountsSession.shared.removing = nil; finding = true }
    func closeFinder() { finding = false; query = "" }

    func toggleChoice(_ word: String) { openChoice = openChoice == word ? "" : word }

    func tried(_ words: String) { swipeTried = words }

    /// Sync now asks the core for every account's sync state again and the list again; the Devices page shows what the core answers.
    func syncNow(_ m: AppModel) {
        retries += 1
        AccountsSession.shared.refreshStates()
        m.refresh()
    }
}
