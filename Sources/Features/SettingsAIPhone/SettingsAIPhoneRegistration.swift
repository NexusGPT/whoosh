import SwiftUI

/// The settingsai part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Written by the root cut; from then on this file
/// is the settingsai part's own: it adds its screens, arrangements and settings pages here, and never edits a root file to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum SettingsAIPhoneRegistration {
    static func register() {
        // Screens 56 to 62: one registered screen, its first page named by the argument; the pages it pushes are drawn by the root's one stack.
        PhoneRegistry.addScreen(surface: "iphone-settings-ai", overlay: "iphone-settings-ai", door: ["iphone-inbox.back", "iphone-mailboxes.settings", "iphone-settings.row.decisions"], leave: { SettingsAIPhoneState.shared.reset() }) { argument in SettingsAIPhoneScreen(argument: argument) }
        PhoneRegistry.addPages(owner: "iphone-settings-ai", read: { SettingsAIPhoneState.shared.path }, write: { SettingsAIPhoneState.shared.path = $0 }) { page in
            SettingsAIPhonePageView(page: page)
        }
        // The way out is the frame's key (the foot bar on a phone, the side column on the closed Duo): a page draws no Back of its own.
        PhoneFrameKeys.add(surface: SettingsAIPhoneState.surface) { SettingsAIPhoneKeys.set() }
        // The screen's title for the top line's parent name: the first page's own catalogue name.
        PhoneTitles.add(surface: SettingsAIPhoneState.surface) {
            switch SettingsAIPhoneRoot(rawValue: SettingsAIPhoneState.shared.rootWord) ?? .decisions {
            case .decisions: return AIWords.navDecisions
            case .agents: return SettingsAIPhoneWords.aiAndAgents
            case .replies: return SettingsAIPhoneWords.replies
            case .search: return SettingsAIPhoneWords.search
            }
        }
        PhoneFrameGrounds.add(surface: SettingsAIPhoneState.surface, ground: .grouped)
        // The inbox's long-press line "Create a rule from this message" is drawn once this door is set (lane/inbox InboxPhoneRuleDoor.swift).
        InboxPhoneRuleDoor.open = { SettingsAIPhoneActs.ruleFromSender($0) }
        // The test reset puts this part's screen state back (queue nil: the reset runs at once, before the next click).
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { SettingsAIPhoneState.shared.fixtureReset() }
        }
    }
}

/// The screen's first page: Decisions, AI and agents, Replies or Search, by the argument it was opened on (Decisions for none).
struct SettingsAIPhoneScreen: View {
    let argument: String
    private let state = SettingsAIPhoneState.shared
    @Environment(\.phonePane) private var pane   // unit LV1: drawn in the left half (the opener), it writes no screen word

    var body: some View {
        let root = SettingsAIPhoneRoot(rawValue: argument) ?? .decisions
        SettingsAIPhoneSchemed {
            switch root {
            case .decisions: SettingsAIPhoneDecisions()
            case .agents: SettingsAIPhoneAgents()
            case .replies: SettingsAIPhoneReplies()
            case .search: SettingsAIPhoneSearch()
            }
        }
        .onAppear { guard pane != "list" else { return }; state.rootWord = root.rawValue; AppModel.shared.surface = SettingsAIPhoneState.surface }
    }
}

/// A page pushed on the first page.
struct SettingsAIPhonePageView: View {
    let page: SettingsAIPhonePage
    @Environment(\.phonePane) private var pane   // unit LV1: drawn in the left half (the opener), it writes no screen word

    var body: some View {
        SettingsAIPhoneSchemed {
            switch page {
            case .decision(let id): SettingsAIPhoneDecisionPage(pageId: id)
            case .entry(let page, let id): SettingsAIPhoneEntryPage(pageId: page, entryId: id)
            case .agent(let id): SettingsAIPhoneAgentPage(agentId: id)
            case .engine: SettingsAIPhoneEnginePage()
            case .prompt(let key): SettingsAIPhonePrompt(keyRaw: key)
            case .versions: SettingsAIPhoneVersions()
            case .sources: SettingsAIPhoneSources()
            case .excerpts: SettingsAIPhoneExcerpts()
            case .filter: SettingsAIPhoneFilter()
            case .lm: SettingsAIPhoneModelPage()
            }
        }
        .onAppear { guard pane != "list" else { return }; AppModel.shared.surface = SettingsAIPhoneState.surface }
    }
}

/// The appearance the owner picked, applied on each screen (Settings does the same: `GeneralStore.apply` restyles the Mac's windows only).
struct SettingsAIPhoneSchemed<Content: View>: View {
    @State private var store = GeneralStore.shared
    @ViewBuilder var content: Content

    var body: some View { content.preferredColorScheme(scheme) }

    private var scheme: ColorScheme? {
        switch store.appearance { case .auto: return nil; case .light: return .light; case .dark: return .dark }
    }
}

/// The screen's keys: the way out (Back one page, else off the screen) and the Settings field "Find a setting". The act of a page (Save) is drawn on the page, in its top bar.
@MainActor
enum SettingsAIPhoneKeys {
    static func set() -> PhoneKeySet? {
        let surface = SettingsAIPhoneState.surface
        return PhoneKeySet(surface: surface, keys: [
            PhoneKey(id: PhoneKeySet.id(surface, .wayOut), slot: .wayOut, symbol: "chevron.left", word: "Back") { SettingsAIPhoneState.shared.back() },
            // One foot for Settings: the same field as the home's, which leaves this screen and opens the home's finder.
            PhoneKey(id: PhoneKeySet.id(surface, .field), slot: .field, symbol: "magnifyingglass", word: "Find a setting") { SettingsAIPhoneState.shared.openFinder() },
        ])
    }
}
