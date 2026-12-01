import SwiftUI

/// The AI screens' registrations on the control socket: rows and clicks register here, never in a hub. ids: `iphone-settings-ai.<region>[.<element>...]`
/// (docs/IPHONE-CONTRACT.md section 2). Every drawn control carries the id of its act (`whooshAx`), and no act exists without a drawn control.
/// Listed in FeatureRegistry.all by the lead (the patch `_captures/settingsai/outside-owns.patch`).
public enum SettingsAIPhoneFeature: FeatureModule {
    public static let id = "settingsai"
    public static let surfaces: [String] = ["iphone-settings-ai"]

    private static let P = "iphone-settings-ai."

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        let pr = SettingsAIPhoneProbeReplies.self
        return [
            P + "nav": { m in SettingsAIPhoneProbe.nav(m) },
            P + "decisions.engine": { m in SettingsAIPhoneProbe.engines(m) },
            P + "decisions.route": { m in SettingsAIPhoneProbe.route(m) },
            P + "decisions.jev": { m in SettingsAIPhoneProbe.jev(m) },
            P + "decisions.pages": { m in SettingsAIPhoneProbe.pages(m) },
            P + "decision": { m in SettingsAIPhoneProbe.decision(m) },
            P + "decisions.teaching": { m in SettingsAIPhoneProbe.teaching(m) },
            P + "decision.entries": { m in SettingsAIPhoneProbe.entries(m) },
            P + "agents.providers": { m in SettingsAIPhoneProbe.providers(m) },
            P + "agents.list": { m in SettingsAIPhoneProbe.agents(m) },
            P + "agents.speech": { m in SettingsAIPhoneProbe.speech(m) },
            P + "missing": { m in SettingsAIPhoneProbe.missing(m) },
            P + "replies": { m in pr.replies(m) },
            P + "prompt": { m in pr.prompt(m) },
            P + "versions": { m in pr.versions(m) },
            P + "sources": { m in pr.sources(m) },
            P + "excerpts": { m in pr.excerpts(m) },
            P + "filter": { m in pr.filter(m) },
            P + "search": { m in pr.search(m) },
            P + "lm": { m in SAIPhoneModelProbe.rows(m) },
        ]
    }

    /// The text the socket's `type` verb sends: the prompt being typed takes it; else a key field opened by its click; else the next feature.
    public static func typeText(_ text: String, _ m: AppModel) -> Bool {
        let state = SettingsAIPhoneState.shared
        if case .prompt(let raw)? = state.current, state.editing {
            let e = RepliesStore.shared.editor(SettingsAIPhoneActs.editorKey(raw))
            e.draft = e.text + text
            e.revision += 1
            return true
        }
        guard m.surface == SettingsAIPhoneState.surface, !text.isEmpty else { return false }
        return AISettingsStore.shared.typeIntoDraft(text)   // a key field, a model entry's question or the agent's name, whichever was clicked last
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        var c: [String: (AppModel) -> Bool] = [:]
        // screen 56's ENGINE line opens the engine's page; the four choices answer there only
        c[P + "decisions.engine.open"] = { _ in SettingsAIPhoneState.shared.open(.engine); return true }
        for e in SAIEngine.allCases {
            c[P + "decisions.engine." + e.rawValue] = { _ in guard SettingsAIPhoneState.shared.current == .engine else { return false }; SettingsAIPhoneActs.choose(e); return true }
        }
        for p in AISettingsStore.shared.pages { c[P + "decisions.page." + p.id] = { _ in SettingsAIPhoneState.shared.open(.decision(p.id)); return true } }
        c.merge(SettingsAIPhoneClicks.decisions(), uniquingKeysWith: { a, _ in a })
        c.merge(SettingsAIPhoneClicks.agents(), uniquingKeysWith: { a, _ in a })
        c.merge(SettingsAIPhoneClicks.replies(), uniquingKeysWith: { a, _ in a })
        c.merge(SAIPhoneModelClicks.all(), uniquingKeysWith: { a, _ in a })
        return c
    }
}
