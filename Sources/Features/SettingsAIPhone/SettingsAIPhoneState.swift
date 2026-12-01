import Foundation
import Observation

/// The screens the AI part of Settings opens from four rows of the Settings home: one registered screen, `iphone-settings-ai`, whose first page is named
/// by the argument it is opened on, then the pages a first page pushes (`SettingsAIPhonePage`). The first page's word is the home row's own: `iphone-settings.row.<word>`.
enum SettingsAIPhoneRoot: String, CaseIterable, Hashable {
    case decisions, agents, replies, search
}

/// A page pushed on a first page, drawn by the phone's one stack (SettingsAIPhoneRegistration.addPages). Hashable values, never strings.
enum SettingsAIPhonePage: Hashable {
    case decision(String)   // screen 57: one decision page, by its id (AISettingsStore.pages)
    case entry(String, UUID) // one entry of a decision page (its switch, a model entry's question and trust): the page's id, the entry's id
    case agent(String)      // one agent of screen 58 (its name, its model, what it may do), by its id
    case engine             // screen 56's ENGINE line opened: the four choices, the route, Jev's key
    case prompt(String)     // screen 60: one text, by its editor key (RepliesEditorKey.raw)
    case versions           // the reply prompt's versions
    case sources            // screen 61
    case excerpts           // the excerpts and what comes with each
    case filter             // the filter after the search
    case lm                 // UNIT LM1: the iPhone's language model (the provider card's first line)

    /// The page's word on the socket (`iphone-settings-ai.nav` field `page`).
    var word: String {
        switch self {
        case .decision(let id): return "decision." + id
        case .entry(let page, let id): return "entry." + page + "." + id.uuidString
        case .agent(let id): return "agent." + id
        case .engine: return "engine"
        case .prompt(let key): return "prompt." + key
        case .versions: return "versions"
        case .sources: return "sources"
        case .excerpts: return "excerpts"
        case .filter: return "filter"
        case .lm: return "lm"
        }
    }
}

/// What the AI screens hold beyond the stores: the page path, the screen's first page, and a few words of the moment. A setting itself is never kept
/// here: decisions, agents, keys and speech are `AISettingsStore`'s, the replies' pages `RepliesStore`'s, the models `AISetupStatus`'s and the search
/// model's `MeaningLineModel`'s, so a relaunch shows what the stores hold.
@MainActor @Observable
final class SettingsAIPhoneState {
    static let shared = SettingsAIPhoneState()
    static let surface = "iphone-settings-ai"

    var path: [SettingsAIPhonePage] = []
    /// The first page the screen was opened on ("" until it draws).
    var rootWord = ""
    /// The line the choice "This iPhone decides" answers with while it is not offered.
    var notice: String?
    /// The provider whose key field is open on the AI and agents page.
    var keyOpen: String?
    /// The text on screen 60 is being typed (the editor, not the pills).
    var editing = false
    /// Screen 57's reorder mode.
    var reordering = false

    var current: SettingsAIPhonePage? { path.last }

    /// The decision page the open page belongs to: the page itself, or the page of the open entry.
    var decisionPage: String? {
        switch current {
        case .decision(let id)?: return id
        case .entry(let page, _)?: return page
        default: return nil
        }
    }

    /// The entry whose own page is open.
    var openEntry: UUID? { if case .entry(_, let id)? = current { return id }; return nil }

    func open(_ page: SettingsAIPhonePage) { if path.last != page { path.append(page) } }

    /// The way out: one page back, else the screen itself (the router's Back). The frame's key and the system's swipe both end here or in the stack.
    @discardableResult
    func back() -> Bool {
        editing = false; reordering = false
        if !path.isEmpty { path.removeLast(); return true }
        reset()
        PhoneRouter.shared.send(.back)
        return true
    }

    /// The field of the foot: off this screen onto the Settings home, with its finder open (the home's own `startFinder`).
    func openFinder() {
        reset()
        PhoneRouter.shared.send(.back)
        SettingsPhoneState.shared.startFinder()
    }

    /// The test reset: what a person could have left on these screens (the page path, the first page, the shown notice, the open key field, the
    /// typing and reorder modes) goes back to the fresh state. The stores' own settings, drafts and versions belong to the engine and stay.
    func fixtureReset() { reset() }

    /// The screen left the stack: it forgets what it held.
    func reset() { path = []; rootWord = ""; notice = nil; keyOpen = nil; editing = false; reordering = false }
}

/// The doors from the Settings home rows `iphone-settings.row.decisions|agents|replies|search` to the screens.
@MainActor
enum SettingsAIPhoneDoors {
    @discardableResult
    static func open(_ root: SettingsAIPhoneRoot) -> Bool {
        PhoneRouter.shared.openPart(SettingsAIPhoneState.surface, argument: root.rawValue)
    }
}
