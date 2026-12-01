import Foundation
import Observation

/// One page after the people list: one person, keyed by one of their addresses (the page reads the whole person from the core).
enum PeoplePage: Hashable, Sendable {
    case contact(String)
}

/// The people screen's one state object: the pushed pages, the find field, the VIP filter and the failure of the last merge. People, mail and
/// merges stay in the core. The screen is a route of the phone's one stack (PeoplePhoneRegistration); its pages are drawn by that stack after it.
/// The doors: the Mailboxes row opens the screen (`PhoneRouter.openPart`), a row of the list pushes a page, a sender's name elsewhere calls `openContact`.
@MainActor @Observable
final class PeoplePhoneState {
    static let shared = PeoplePhoneState()
    /// The surface word, and the value of `AppModel.overlay` while the screen is up.
    static let surface = PeopleIds.people

    var path: [PeoplePage] = []
    var finding = false
    var query = ""
    var vipsOnly = false
    private(set) var mergeFailure: String?
    /// The address a Block waits on: set by the Block row, cleared by Cancel or by the confirm. Nothing is blocked while it is only set.
    private(set) var confirmBlock: String?
    private(set) var actFailure: String?
    /// Moves when a write lands, so the pages read the core again.
    private(set) var revision = 0

    @ObservationIgnored private var resetToken: NSObjectProtocol?

    private init() {
        // `fixture reset` clears what a person left on this screen (a find, VIPs only, a page, a pending Block, a shown refusal). queue nil: the block runs on
        // the posting thread at once, the main actor, so the next click after the reset finds a clean screen (the form of MailboxesPhoneState).
        resetToken = NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { PeoplePhoneState.shared.fixtureReset() }
        }
    }

    /// Everything this screen holds; People, mail, VIP marks and blocks stay in the core.
    func fixtureReset() { reset(); revision += 1 }

    var currentAddress: String? {
        if case .contact(let a)? = path.last { return a }
        return nil
    }

    /// The stack dropped the screen (system Back, a deep link over it): it forgets what it held, as its own Back does.
    func reset() { path = []; finding = false; query = ""; vipsOnly = false; mergeFailure = nil; confirmBlock = nil; actFailure = nil }

    func beginFind() { finding = true }

    func endFind() { finding = false; query = "" }

    func toggleVips() { vipsOnly.toggle() }

    func push(address: String) { mergeFailure = nil; confirmBlock = nil; actFailure = nil; path.append(.contact(address)) }

    /// A sender's name elsewhere (a thread's header) opens that person; the screen opens first when it is not up. False for an address the core lacks.
    @discardableResult
    func openContact(address: String, in m: AppModel) -> Bool {
        guard m.core.contact(address: address) != nil else { return false }
        path = [.contact(address)]; mergeFailure = nil
        if m.overlay != Self.surface { m.overlay = Self.surface }
        return true
    }

    /// Back pops one page; on the list it leaves the screen for Mailboxes.
    @discardableResult
    func back(_ m: AppModel) -> Bool {
        if path.isEmpty { PhoneRouter.shared.showMailboxes() } else { path.removeLast(); mergeFailure = nil; confirmBlock = nil; actFailure = nil }
        return true
    }

    /// The only write on this screen: the look-alike joins the open card through `mergeContacts`. A refusal stays in place in the core's words.
    @discardableResult
    func merge(_ r: PhoneContactRead, _ m: AppModel) -> Bool {
        guard PhoneContactReader.merge(r, m) else {
            mergeFailure = m.lastFailure?.reasonWords ?? PeoplePhoneWords.notMerged
            return false
        }
        mergeFailure = nil; revision += 1
        return true
    }

    /// VIP on or off: the engine's VIP write on the person's newest mail (the sender joins or leaves the VIP list). False when the person has no mail.
    @discardableResult
    func toggleVip(_ c: PhoneContactRead, _ m: AppModel) -> Bool {
        guard let id = c.messages.first?.messageId, m.perform(.markVip(messageId: id, vip: !PeopleReader.isVip(c, m))) else {
            actFailure = m.lastFailure?.reasonWords ?? PeoplePhoneWords.notVip
            return false
        }
        actFailure = nil; revision += 1
        return true
    }

    /// Block asks first: this only opens the confirm that names the address. The block runs in `confirmBlockNow`.
    @discardableResult
    func askBlock(_ address: String) -> Bool {
        guard confirmBlock == nil else { return false }
        confirmBlock = address; actFailure = nil
        return true
    }

    @discardableResult
    func cancelBlock() -> Bool {
        guard confirmBlock != nil else { return false }
        confirmBlock = nil
        return true
    }

    /// The only act that blocks. The engine has no unblock, so the page shows "Blocked" with no way back.
    @discardableResult
    func confirmBlockNow(_ m: AppModel) -> Bool {
        guard let a = confirmBlock else { return false }
        guard m.perform(.blockSender(address: a)) else {
            actFailure = m.lastFailure?.reasonWords ?? PeoplePhoneWords.notBlocked
            return false
        }
        confirmBlock = nil; actFailure = nil; revision += 1
        return true
    }

    /// The foot's field on a contact page: the inbox's search opens on this sender's mail (the colon form `from:"<address>"`).
    @discardableResult
    func searchMail(of address: String, _ m: AppModel) -> Bool {
        PhoneRouter.shared.openSearch()
        m.typed = "from:\"\(address)\""
        SearchPhoneModel.shared.typedChanged()
        return true
    }
}
