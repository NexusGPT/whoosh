import SwiftUI

/// The clicks of the pages' controls, by id. Each one calls the act the drawn control calls (SettingsAIPhoneActs, the stores' own doors), and answers
/// false when its control is not on screen now (a decision's controls answer on a decision page only).
@MainActor
enum SettingsAIPhoneClicks {
    private static let P = "iphone-settings-ai."
    private static var ai: AISettingsStore { .shared }
    private static var rs: RepliesStore { .shared }
    private static var state: SettingsAIPhoneState { .shared }

    private static var decisionId: String? {
        if case .decision(let id)? = state.current { return id }
        return nil
    }

    private static func onDecision(_ act: @escaping (String) -> Void) -> (AppModel) -> Bool {
        { _ in guard let id = decisionId else { return false }; act(id); return true }
    }

    private static func onEngine(_ act: @escaping () -> Void) -> (AppModel) -> Bool {
        { _ in guard state.current == .engine else { return false }; act(); return true }
    }

    static func decisions() -> [String: (AppModel) -> Bool] {
        var c: [String: (AppModel) -> Bool] = [
            P + "decisions.make-rule": { _ in SAICorrections.makeRule() },
            P + "decisions.refit": { _ in SAICorrections.refit() },
            // Jev's key and consent are on the engine's page
            P + "decisions.jev.key.field": onEngine { ai.keyFocus = "jev" },
            P + "decisions.jev.connect": onEngine { SettingsAIPhoneActs.connectJev() },
            P + "decisions.jev.test": { _ in guard state.current == .engine, ai.jevConnected else { return false }; ai.testJev(); return true },
            P + "decisions.jev.consent.allow": onEngine { ai.setConsent(true) },
            P + "decisions.jev.consent.withdraw": onEngine { ai.setConsent(false) },
            P + "decision.edit": { _ in state.reordering.toggle(); return true },
            P + "decision.add-rule": onDecision { ai.addRule(page: $0) },
            P + "decision.add-model": onDecision { ai.addModel(page: $0) },
            P + "decision.preview": onDecision { ai.runPreview(page: $0) },
            P + "decision.apply": onDecision { ai.apply(page: $0) },
            P + "decision.make-rule": onDecision { _ = ai.ruleFromCorrections(page: $0) },
            P + "decision.refit": onDecision { _ = ai.refit(page: $0) },
            P + "decision.proposal.accept": onDecision { ai.acceptProposal(page: $0) },
            P + "decision.proposal.dismiss": onDecision { ai.proposals[$0] = nil },
        ]
        // the entries of the open page: each line opens its entry's page (not the default's, not in Edit); the order keys in Edit
        if let id = decisionId, let p = ai.pageIndex(id) {
            let entries = ai.pages[p].entries
            for (i, e) in entries.enumerated() {
                let n = i + 1
                if e.kind != .default { c[P + "decision.entry.\(n)"] = { _ in guard !state.reordering else { return false }; state.open(.entry(id, e.id)); return true } }
                c[P + "decision.entry.\(n).up"] = { _ in guard state.reordering, n > 1 else { return false }; SettingsAIPhoneActs.move(id, from: n - 1, to: n - 2); return true }
                c[P + "decision.entry.\(n).down"] = { _ in guard state.reordering, n < entries.count - 1 else { return false }; SettingsAIPhoneActs.move(id, from: n - 1, to: n); return true }
            }
        }
        // the open entry's page: its switch (not the default's), the model entry's question (the click focuses it for `type`)
        if let page = state.decisionPage, let entry = state.openEntry, let p = ai.pageIndex(page), let i = ai.pages[p].entries.firstIndex(where: { $0.id == entry }) {
            let n = i + 1, e = ai.pages[p].entries[i]
            if i < ai.pages[p].entries.count - 1 { c[P + "decision.entry.\(n).enabled"] = { _ in SettingsAIPhoneActs.toggle(page, entry: e.id); return true } }
            if e.kind == .model { c[P + "decision.entry.\(n).question"] = { _ in ai.questionFocus = (page, e.id); return true } }
        }
        return c
    }

    static func agents() -> [String: (AppModel) -> Bool] {
        var c: [String: (AppModel) -> Bool] = [
            P + "agents.new": { _ in SettingsAIPhoneActs.newAgent(); return true },
            P + "agents.save": { _ in guard ai.draftAgent != nil else { return false }; ai.saveDraft(); return true },
            P + "agents.name": { _ in ai.focusDraftName() },
            P + "agents.speech.engine.local": { _ in ai.chooseSpeech(provider: nil); return true },
        ]
        for p in ai.providers {
            c[P + "agents.provider.\(p.id).add-key"] = { _ in SettingsAIPhoneActs.openKey(p.id); return true }
            c[P + "agents.provider.\(p.id).key"] = { _ in ai.keyFocus = p.id; return true }
            c[P + "agents.provider.\(p.id).connect"] = { _ in SettingsAIPhoneActs.connect(p.id); return true }
            if p.connected { c[P + "agents.speech.engine." + p.id] = { _ in ai.chooseSpeech(provider: p.id); return true } }
        }
        // each agent's line opens its page; the model menu is on that page, so its choices answer there only
        let choices = SettingsAIPhoneActs.modelChoices()
        for (i, a) in ai.cards.enumerated() {
            c[P + "agents.agent.\(i)"] = { _ in state.open(.agent(a.id)); return true }
            guard state.current == .agent(a.id) else { continue }
            for (j, choice) in choices.enumerated() { c[P + "agents.agent.\(i).model.\(j)"] = { _ in SettingsAIPhoneActs.setModel(agent: a.id, choice); return true } }
        }
        return c
    }

    static func replies() -> [String: (AppModel) -> Bool] {
        var c: [String: (AppModel) -> Bool] = [
            P + "replies.sources": { _ in state.open(.sources); return true },
            P + "replies.search-prompt": { _ in state.open(.prompt(RepliesEditorKey.retrievalPrompt.raw)); return true },
            P + "replies.excerpts": { _ in state.open(.excerpts); return true },
            P + "replies.filter": { _ in state.open(.filter); return true },
            P + "replies.voice": { _ in state.open(.prompt(RepliesEditorKey.voiceText.raw)); return true },
            P + "replies.prompt": { _ in state.open(.prompt(RepliesEditorKey.prompt.raw)); return true },
            P + "replies.use.auto": { _ in SettingsAIPhoneActs.setUse(.auto, !(rs.use(.auto)?.enabled ?? false)); return true },
            P + "replies.use.on-demand": { _ in SettingsAIPhoneActs.setUse(.onDemand, !(rs.use(.onDemand)?.enabled ?? false)); return true },
            P + "prompt.edit": { _ in state.editing = true; return true },
            P + "prompt.done": { _ in state.editing = false; return true },
            P + "prompt.versions": { _ in state.open(.versions); return true },
            P + "prompt.try": { _ in rs.tryOnMessage(.onDemand); return true },
            P + "search.download": { _ in SettingsAIPhoneActs.downloadSearchModel(); return true },
            P + "search.cancel": { _ in SettingsAIPhoneActs.cancelSearchModel(); return true },
            P + "filter.off": { _ in rs.setRetrieval(.aiFilterQuestion(question: nil)); return true },
        ]
        #if os(iOS)
        c[P + "search.index.goon"] = { _ in PhoneIndexRun.shared.press() }   // IX1b: the Index card's key (a test copy records the submit)
        #endif
        if case .prompt(let raw)? = state.current {
            c[P + "prompt.save"] = { _ in SettingsAIPhoneActs.savePrompt(raw) }
            c[P + "prompt.revert"] = { _ in SettingsAIPhoneActs.revert(raw); return true }
            for v in rs.variables { c[P + "prompt.variable." + v.id] = { _ in SettingsAIPhoneActs.place(v, in: raw); return true } }
        }
        for v in rs.versions { c[P + "versions.\(v.version)"] = { _ in guard !v.current else { return false }; rs.restore(v.version); return true } }
        for a in rs.sources.accounts {
            for (i, f) in a.folders.enumerated() where SAISourceWhere.switchable(f) { c[P + "sources.account.\(a.accountId).folder.\(i)"] = { _ in SettingsAIPhoneActs.toggleSource(f); return true } }
        }
        for cal in rs.sources.calendars { c[P + "sources.calendar." + cal.calendarId] = { _ in SettingsAIPhoneActs.toggleCalendar(cal); return true } }
        for f in RepliesField.allCases { c[P + "excerpts.field." + f.rawValue] = { _ in rs.toggleField(f); return true } }
        if let r = rs.retrieval {
            for (j, n) in RepliesChoices.with(RepliesChoices.perQuestion, r.excerptsPerQuestion).enumerated() { c[P + "excerpts.per-question.\(j)"] = { _ in rs.setRetrieval(.excerptsPerQuestion(n: n)); return true } }
            for (j, s) in [ExcerptSize.sentence, .paragraph, .section].enumerated() { c[P + "excerpts.size.\(j)"] = { _ in rs.setRetrieval(.excerptSize(size: s)); return true } }
            for (j, n) in RepliesChoices.with(RepliesChoices.keep, r.keepN).enumerated() { c[P + "excerpts.keep.\(j)"] = { _ in rs.setRetrieval(.keepN(n: n)); return true } }
        }
        return c
    }
}
