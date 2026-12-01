import Foundation

/// What the socket reads (`rows <id>`): the facts the screens draw, in the words and figures they draw them with, so a check proves the screen
/// and the stores agree. ids follow `iphone-settings-ai.<region>[.<element>...]`. A read never changes what is on screen.
@MainActor
enum SettingsAIPhoneProbe {
    private static var ai: AISettingsStore { .shared }
    private static var replies: RepliesStore { .shared }
    private static var state: SettingsAIPhoneState { .shared }

    /// A value or JSON null (a socket row carries no Swift nil).
    static func orNull<T>(_ v: T?) -> Any { v.map { $0 as Any } ?? NSNull() }

    static func nav(_ m: AppModel) -> [ControlRow] {
        [["ax": "iphone-settings-ai.nav", "root": state.rootWord, "page": state.current?.word ?? "", "depth": state.path.count,
          "open": m.surface == SettingsAIPhoneState.surface, "editing": state.editing, "reordering": state.reordering]]
    }

    // MARK: 56, 57

    static func engines(_ m: AppModel) -> [ControlRow] {
        let on = ai.shownEngine
        return SAIEngine.allCases.map { e -> ControlRow in
            ["ax": "iphone-settings-ai.decisions.engine." + e.rawValue, "id": e.rawValue, "title": e.title, "on": e.saved == on,
             "offered": e.saved != nil, "state": e == .thisPhone ? SettingsAIPhoneWords.comingSoon : "", "notice": state.notice ?? "", "sub": e.sub(m)]
        }
    }

    static func route(_ m: AppModel) -> [ControlRow] {
        [["ax": "iphone-settings-ai.decisions.route", "text": SettingsAIPhoneWords.route(ai.shownEngine, m), "engine": ai.shownEngine.rawValue]]
    }

    static func jev(_ m: AppModel) -> [ControlRow] {
        [["ax": "iphone-settings-ai.decisions.jev", "connected": ai.jevConnected, "state": ai.jevChip, "consent": ai.jevConsent, "refusal": ai.refusals["jev"] ?? ""]]
    }

    static func pages(_ m: AppModel) -> [ControlRow] {
        ai.pages.enumerated().map { i, p -> ControlRow in
            ["ax": "iphone-settings-ai.decisions.page." + p.id, "id": p.id, "title": Words.text(p.title), "entries": p.entries.count, "value": AIWords.entries(p.entries.count), "index": i]
        }
    }

    /// The open decision page, or the page of the open entry (`entry`: the open entry's number, 0 on the list itself). `route` is the sentence the
    /// model entry's page draws under its question.
    static func decision(_ m: AppModel) -> [ControlRow] {
        guard let id = state.decisionPage, let p = ai.pageIndex(id) else { return [] }
        let open = state.openEntry.flatMap { e in ai.pages[p].entries.firstIndex { $0.id == e } }.map { $0 + 1 } ?? 0
        return [["ax": "iphone-settings-ai.decision", "page": id, "entries": ai.pages[p].entries.count, "route": SettingsAIPhoneWords.route(ai.shownEngine, m),
                 "preview": ai.previewState(id).rawValue, "preview_rows": ai.previews[id]?.count ?? 0, "applied": ai.applied.contains(id), "reordering": state.reordering,
                 "entry": open]]
    }

    /// Screen 56's Corrections block: the count over every page, the links on offer, the engine's answer to Refit.
    static func teaching(_ m: AppModel) -> [ControlRow] {
        [["ax": "iphone-settings-ai.decisions.teaching", "corrections": SAICorrections.total, "make_rule": SAICorrections.canMakeRule, "refit": SAICorrections.canRefit,
          "note": SAICorrections.refitNote ?? "", "rule_page": SAICorrections.page(offering: "make-rule") ?? ""]]
    }

    static func entries(_ m: AppModel) -> [ControlRow] {
        guard let id = state.decisionPage, let p = ai.pageIndex(id) else { return [] }
        return ai.pages[p].entries.enumerated().map { i, e -> ControlRow in
            ["ax": "iphone-settings-ai.decision.entry.\(i + 1)", "n": i + 1, "kind": e.kind.rawValue, "text": e.text, "outcome": e.outcome, "enabled": e.enabled, "trust": orNull(e.trust),
             "badge": SAIEntryWords.kind(e)]
        }
    }

    // MARK: 58 and the amber dot

    static func providers(_ m: AppModel) -> [ControlRow] {
        ai.providers.map { p -> ControlRow in
            ["ax": "iphone-settings-ai.agents.provider." + p.id, "id": p.id, "name": p.name, "connected": p.connected, "state": ai.state(of: p.id),
             "mark": ProviderMark.of(p.id)?.asset ?? "", "mark_present": ProviderMark.of(p.id)?.present ?? false, "models": p.models.count]
        }
    }

    static func agents(_ m: AppModel) -> [ControlRow] {
        let choices = SettingsAIPhoneActs.modelChoices()
        return ai.cards.enumerated().map { i, a -> ControlRow in
            ["ax": "iphone-settings-ai.agents.agent.\(i)", "index": i, "id": a.id, "name": a.name, "provider": a.providerId, "model": a.model,
             "refusal": ai.agentRefusals[a.id] ?? "", "draft": ai.draftAgent?.id == a.id,
             "choices": choices.enumerated().map { j, c -> ControlRow in ["j": j, "provider": c.provider.id, "model": c.model ?? ""] }]
        }
    }

    static func speech(_ m: AppModel) -> [ControlRow] {
        [["ax": "iphone-settings-ai.agents.speech", "engine": ai.speechKind, "state": ai.speech.rawValue]]
    }

    /// Every need with no model: the amber dot and the one line that says what is missing.
    static func missing(_ m: AppModel) -> [ControlRow] {
        SettingsAIPhoneMissing.all(m).map { l -> ControlRow in
            ["ax": "iphone-settings-ai.missing." + l.need.rawValue, "need": l.need.rawValue, "reason": l.reason, "words": l.words, "working": l.working, "dot": !l.working]
        }
    }
}
