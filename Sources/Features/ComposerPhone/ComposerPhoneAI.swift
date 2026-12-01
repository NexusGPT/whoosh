import Foundation
import Observation

/// "Write a draft" on a new message (frame 40's pill, then frame 35's state: "AI draft", the draft, "Change it", "Discard draft", "Write again").
/// A new message has no thread, and the reply part's calls (`QuickReplyModel.aiKey`, `aiRequestChange`, `aiDiscard`, ReplyPhoneActs.swift) send the engine's
/// `draftReplyOnDemand(threadId:)`: they cannot serve it. The Mac composer's own twin can: `ComposerModel.runDraft` (ComposerModel+AI.swift) asks the composer's
/// writer for a draft from an instruction and marks the body as the AI's (`aiText`, `aiMarkActive`) until the owner edits it. This state sits on that model, with
/// the reply part's words (ReplyPhoneWords: Write a draft, Write again, AI draft, Discard draft, the change line) and the Mac's field words (ComposerWords).
@MainActor @Observable
public final class ComposerPhoneAI {
    public static let shared = ComposerPhoneAI()

    /// The instruction field is up (the Mac composer always asks; the Settings option of the reply, `reply/on_demand`, `instruction_before`, is read the same way).
    public var asking = false
    public var instruction = ""
    public var change = ""
    /// What the draft on screen was asked for, and the owner's own text before it (Discard brings it back).
    private(set) var last = ""
    private(set) var before = ""
    /// Counts every write sent: a check reads that one went out even when the fixture writer answers inside the same turn.
    public private(set) var writes = 0

    private var cm: ComposerModel { .shared }
    private init() {}

    func reset() { asking = false; instruction = ""; change = ""; last = ""; before = ""; writes = 0 }

    /// The AI's words are on screen and still the AI's (the first edit takes the mark away, as the Mac's).
    var shown: Bool { cm.isOpen && cm.aiMarkActive }
    var busy: Bool { cm.aiBusy }

    /// The two switches of Settings, read where the reply reads them (`reply/on_demand`); both on when the core serves nothing.
    private func options(_ m: AppModel) -> (instructionBefore: Bool, changeAfter: Bool) {
        guard let json = m.core.state(path: "reply/on_demand"), let d = json.data(using: .utf8),
              let o = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any] else { return (true, true) }
        return (o["instruction_before"] as? Bool ?? true, o["change_after"] as? Bool ?? true)
    }

    var changeShown: Bool { shown && changeAfter }
    private(set) var changeAfter = true

    /// The tool line's key: "Write a draft", or "Write again" over a draft (never asks). With "give an instruction first" on, the first press opens the instruction field.
    @discardableResult
    func write(_ m: AppModel) -> Bool {
        guard cm.isOpen, !cm.isCounting, !cm.aiBusy else { return false }
        if shown { return run(m, last) }
        if asking { return writeFromInstruction(m) }
        let o = options(m)
        changeAfter = o.changeAfter
        before = cm.bodyText
        guard o.instructionBefore else { return run(m, "") }
        asking = true; instruction = ""
        ComposerPhoneState.shared.focus = .instruction
        return true
    }

    /// The instruction field's Write (Return in it). An empty instruction writes nothing and says what to do (the Mac's).
    @discardableResult
    func writeFromInstruction(_ m: AppModel) -> Bool {
        guard asking, cm.isOpen, !cm.aiBusy else { return false }
        let words = instruction.trimmingCharacters(in: .whitespacesAndNewlines)
        return run(m, words)
    }

    /// The change field's Return or arrow: the draft is written again from what was asked and what to change.
    @discardableResult
    func requestChange(_ m: AppModel) -> Bool {
        let words = change.trimmingCharacters(in: .whitespacesAndNewlines)
        guard shown, !words.isEmpty, !cm.aiBusy else { return false }
        change = ""
        return run(m, last.isEmpty ? words : last + "\n" + words)
    }

    /// "Discard draft": the owner's text before the draft comes back and the mark goes.
    @discardableResult
    func discard(_ m: AppModel) -> Bool {
        guard shown else { return false }
        cm.session.setPlain(before)
        cm.aiText = nil
        asking = false; change = ""; last = ""
        return true
    }

    /// One write. With words, the Mac's own `runDraft`; with none (the option off), the same call to the writer without the field.
    private func run(_ m: AppModel, _ words: String) -> Bool {
        let base = cm.writer      // one write with the sign-off trimmed on landing (the page draws the signature itself); the Mac's own writer comes back at once, `runDraft` took it already
        cm.writer = ComposerPhoneSignOff(base: base, signature: cm.signature)
        defer { cm.writer = base }
        return write(m, words)
    }

    private func write(_ m: AppModel, _ words: String) -> Bool {
        if words.isEmpty, asking { cm.aiFieldOpen = true; cm.aiInput = ""; return cm.runDraft(m) }     // the Mac says what to do
        writes += 1
        last = words; asking = false
        if !words.isEmpty { cm.aiFieldOpen = true; cm.aiInput = words; return cm.runDraft(m) }
        cm.aiBusy = true; cm.line = ""
        let (w, to, subj, from) = (cm.writer, cm.to, cm.subject, cm.from?.address ?? "")
        let model = cm
        Task { @MainActor in
            defer { model.aiBusy = false }
            do {
                let text = try await w.draft(instruction: "", to: to, subject: subj, fromAddress: from)
                model.session.setPlain(text); model.aiText = text
                (m.core as? FixtureCore)?.noteAIJob(voiceProfileAddress: from)
                _ = model.focus(.body)
            } catch { model.line = ComposerModel.writerWords(error) }
        }
        return true
    }
}
