import SwiftUI

/// The iPhone composer's registrations: rows, clicks, keys and the screen register here, never in a hub.
/// ax ids follow `<surface>.<region>[.<element>...][.<index>]` (checks/composerphone-check.py).
public enum ComposerPhoneFeature: FeatureModule {
    public static let id = "composerphone"
    public static let surfaces: [String] = ["iphone-composer"]

    static var state: ComposerPhoneState { .shared }
    static var model: ComposerModel { .shared }
    static var speech: PhoneSpeech { .shared }

    /// The doors the inbox and the thread call instead of setting the overlay by hand (docs/lanes/composerphone.md "Wiring").
    @MainActor public static func compose(_ m: AppModel) { _ = state.open(reply: nil, m) }
    @MainActor public static func reply(_ m: AppModel, messageId: String) { _ = state.open(reply: messageId, m) }
    /// The open mail's Forward (the More menu): the phone composer on a forward draft of the message, the cursor in To. False, and nothing shown, when the core refuses.
    @MainActor @discardableResult public static func forward(_ m: AppModel, messageId: String) -> Bool { state.openForward(messageId, m) }

    public static func view(for slot: SurfaceSlot) -> AnyView? {
        slot.id == ComposerPhoneIds.surface ? AnyView(ComposerPhoneScreen()) : nil
    }

    /// The socket's `type`, a paste and the finished dictation: the field that has the cursor takes it; words from the microphone go to the body.
    public static func typeText(_ text: String, _ m: AppModel) -> Bool {
        guard model.isOpen, hasFocus(m) else { return false }
        if speech.isDictating { state.insertDictated(text); return true }
        return state.type(text)
    }

    public static func keyBindings() -> [String: (AppModel) -> Bool] {
        ["⌘Enter": { m in hasFocus(m) && model.isOpen ? state.send(m) : false }]
    }

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        var rows: [String: (AppModel) throws -> [ControlRow]] = [
            ComposerPhoneIds.header: { m in ComposerPhoneProbe.header(m) },
            ComposerPhoneIds.from: { m in ComposerPhoneProbe.from(m) },
            ComposerPhoneIds.fromChoices: { m in ComposerPhoneProbe.fromChoices(m) },
            ComposerPhoneIds.body: { _ in ComposerPhoneProbe.body() },
            ComposerPhoneIds.line: { _ in model.isOpen ? [["ax": ComposerPhoneIds.line, "text": model.line]] : [] },
            ComposerPhoneIds.dictate: { _ in ComposerPhoneProbe.dictate() },
            ComposerPhoneIds.speechModel: { _ in ComposerPhoneProbe.speechModel() },
            ComposerPhoneIds.attachments: { _ in ComposerPhoneProbe.tiles() },
            ComposerPhoneIds.signature: { _ in model.isOpen && !model.signature.isEmpty ? [["ax": ComposerPhoneIds.signature, "text": model.signature]] : [] },
            ComposerPhoneIds.undo: { _ in ComposerPhoneProbe.undo() },
            ComposerPhoneIds.completions: { _ in
                guard model.isOpen else { return [] }
                return Array(model.completions.prefix(3)).enumerated().map { ["ax": ComposerPhoneIds.completion($0.offset), "name": $0.element.name, "address": $0.element.address,
                                                                                               "account": ComposerPhoneCompletions.account(of: $0.element.address)?.id ?? ""] }
            },
            ComposerPhoneIds.quoted: { _ in
                model.isOpen && !model.quoted.isEmpty ? [["ax": ComposerPhoneIds.quoted, "count": model.quoted.count, "open": state.quotedOpen]] : []
            },
            ComposerPhoneIds.kept: { _ in state.draftKept ? [["ax": ComposerPhoneIds.kept, "text": Words.text("Draft kept")]] : [] },
        ]
        rows.merge(ComposerPhoneDoors.rows()) { mine, _ in mine }
        return rows
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        var t: [String: (AppModel) -> Bool] = [
            ComposerPhoneIds.cancel: { m in guard model.isOpen, !model.isCounting else { return false }; state.close(m); return true },
            ComposerPhoneIds.send: { m in state.send(m) },
            ComposerPhoneIds.undoCancel: { _ in      // the capsule's own acts, live only while the button is drawn (a note for Undo, a refusal for OK)
                let src = ComposerPhoneUndoSource.shared
                guard src.undoNote != nil else { return false }
                PhoneCapsule.undoAct(src)(); return true
            },
            ComposerPhoneIds.cardScrim: { _ in guard state.wanted != nil else { return false }; state.closeCard(); return true },
            ComposerPhoneIds.undoOk: { _ in
                let src = ComposerPhoneUndoSource.shared
                guard src.undoFailure != nil else { return false }
                PhoneCapsule.okAct(src)(); return true
            },
            ComposerPhoneIds.dictate: { _ in guard model.isOpen else { return false }; speech.tap(); return true },
            ComposerPhoneIds.from: { _ in guard model.isOpen, !model.isCounting else { return false }; state.fromOpen.toggle(); return true },
            ComposerPhoneIds.ccToggle: { _ in
                guard model.isOpen else { return false }
                let on = !(model.showCc || model.showBcc); model.showCc = on; model.showBcc = on; return true
            },
            ComposerPhoneIds.quotedToggle: { _ in guard model.isOpen, !model.quoted.isEmpty else { return false }; state.quotedOpen.toggle(); return true },
            ComposerPhoneIds.to: { _ in focusField(.to) },
            ComposerPhoneIds.cc: { _ in focusField(.cc) },
            ComposerPhoneIds.bcc: { _ in focusField(.bcc) },
            ComposerPhoneIds.subject: { _ in focusField(.subject) },
            ComposerPhoneIds.body: { _ in focusField(.body) },
        ]
        t.merge(ComposerPhoneDoors.clicks()) { mine, _ in mine }
        // Rule K3: where the frame draws the keys (the Duo's column) the page draws none of its own: their doors go, the frame's keys answer (one control per act)
        if ComposerPhoneKeys.inColumn { for id in ComposerPhoneKeys.pageDoors { t[id] = nil } }
        // The socket act for the open mail's Forward row: `iphone-composer.forward.<message id>`, one per message of the list now on screen and the shown one.
        for id in Set(AppModel.shared.rows.prefix(200).map(\.messageId) + [AppModel.shared.shownMessageId].compactMap { $0 }) {
            t[ComposerPhoneIds.forward(id)] = { m in forward(m, messageId: id) }
        }
        for i in 0..<max(model.accounts.count, 8) { t[ComposerPhoneIds.fromChoice(i)] = { m in state.pickFrom(i, m) } }
        for i in 0..<8 {
            t[ComposerPhoneIds.tileRemove(i)] = { _ in
                guard model.isOpen, !model.isCounting, model.attachments.indices.contains(i) else { return false }
                model.removeAttachment(model.attachments[i]); return true
            }
        }
        for i in 0..<3 {
            t[ComposerPhoneIds.completion(i)] = { _ in
                let found = Array(model.completions.prefix(3))
                guard found.indices.contains(i) else { return false }
                model.to.append(found[i].address); model.toInput = ""; return true
            }
        }
        for i in 0..<8 {
            t[ComposerPhoneIds.chipRemove("to", i)] = { _ in model.to.indices.contains(i) && removeAt(i, in: \.to) }
            t[ComposerPhoneIds.chipRemove("cc", i)] = { _ in model.cc.indices.contains(i) && removeAt(i, in: \.cc) }
            t[ComposerPhoneIds.chipRemove("bcc", i)] = { _ in model.bcc.indices.contains(i) && removeAt(i, in: \.bcc) }
        }
        return t
    }

    private static func focusField(_ f: ComposerPhoneState.Field) -> Bool {
        guard model.isOpen, !model.isCounting else { return false }
        if f == .cc { model.showCc = true }
        if f == .bcc { model.showBcc = true }
        state.focus = f
        return true
    }

    private static func removeAt(_ i: Int, in list: KeyPath<ComposerModel, [String]>) -> Bool {
        model.removeRecipient(model[keyPath: list][i]); return true
    }
}

/// The `rows` answers: the same facts the screen draws.
@MainActor
enum ComposerPhoneProbe {
    static func header(_ m: AppModel) -> [ControlRow] {
        let s = ComposerPhoneState.shared, cm = ComposerModel.shared
        var row: ControlRow = ["ax": ComposerPhoneIds.header, "is_open": cm.isOpen]
        guard cm.isOpen else { return [row] }
        // Built field by field: one heterogeneous literal of this size is slow for the type checker.
        row["kind"] = cm.kind.rawValue; row["title"] = ComposerWords.title(cm.kind)
        row["to"] = cm.to; row["cc"] = cm.cc; row["bcc"] = cm.bcc; row["cc_visible"] = cm.showCc; row["bcc_visible"] = cm.showBcc
        row["to_input"] = cm.toInput; row["subject"] = cm.subject; row["focused"] = s.focus?.rawValue ?? ""; row["cursor"] = s.realFocus
        row["line"] = cm.line; row["phase"] = s.phaseWord; row["accounts"] = cm.accounts.count
        row["from_open"] = s.fromOpen; row["attach_open"] = s.add.open || s.attaching; row["add_open"] = s.add.open; row["add_door"] = !s.add.open ? "" : (s.add.door?.rawValue ?? "tiles")
        row["options_open"] = s.options.open; row["options_system_closes"] = s.options.systemCloses; row["sheet_shown"] = s.sheetShown; row["sheet_getter"] = s.sheet?.rawValue ?? ""; row["appear_calls"] = s.appearCalls; row["disappear_calls"] = s.disappearCalls; row["shown_counts"] = s.shownCounts.sorted { $0.key < $1.key }.map { $0.key + "=" + String($0.value) }.joined(separator: ","); row["sheet_events"] = s.sheetEvents.joined(separator: " "); row["appear_totals"] = s.appearTotals.sorted { $0.key < $1.key }.map { $0.key + "=" + String($0.value) }.joined(separator: ","); row["open_calls"] = s.openCalls; row["close_acts"] = s.closeActs; row["arrive_calls"] = s.arriveCalls; row["surface"] = m.surface; row["overlay"] = m.overlay ?? ""; row["is_counting"] = cm.isCounting; row["kept"] = s.draftKept
        row["can_send"] = cm.canSend; row["reply_message_id"] = cm.replyMessageId ?? ""; row["attachments"] = cm.attachments.count
        return [row]
    }

    /// One row per file tile: the name as the file carries it, its size in bytes and its state (adding, ready, ...); `size` is the words the tile draws ("" for a file of 0 bytes).
    static func tiles() -> [ControlRow] {
        let cm = ComposerModel.shared
        guard cm.isOpen else { return [] }
        cm.syncFiles()
        return cm.attachments.enumerated().map { ["ax": ComposerPhoneIds.tile($0.offset), "name": $0.element.name, "bytes": Int($0.element.sizeBytes), "size": ComposerPhoneTiles.sizeWords($0.element), "state": $0.element.state.rawValue] }
    }

    static func from(_ m: AppModel) -> [ControlRow] {
        let s = ComposerPhoneState.shared
        guard ComposerModel.shared.isOpen, let a = s.current(m) else { return [] }
        return [["ax": ComposerPhoneIds.from, "text": a.address, "id": a.id, "name": a.name, "open": s.fromOpen,
                 "mark_label": a.name, "mark_colour": a.colour, "mark_icon": a.markIcon, "mark_attention": a.needsAttention]]
    }

    static func fromChoices(_ m: AppModel) -> [ControlRow] {
        let s = ComposerPhoneState.shared
        guard ComposerModel.shared.isOpen else { return [] }
        return s.accountChoices(m).enumerated().map { i, a in
            ["ax": ComposerPhoneIds.fromChoice(i), "text": a.address, "id": a.id, "name": a.name, "picked": a.id == ComposerModel.shared.fromId,
             "mark_label": a.name, "mark_colour": a.colour, "mark_icon": a.markIcon]
        }
    }

    static func body() -> [ControlRow] {
        let cm = ComposerModel.shared
        guard cm.isOpen else { return [] }
        return [["ax": ComposerPhoneIds.body, "text": cm.bodyText, "outgoing": cm.outgoing, "signature": cm.signature, "dictated": PhoneSpeech.shared.dictated]]
    }

    static func dictate() -> [ControlRow] {
        let p = PhoneSpeech.shared
        guard ComposerModel.shared.isOpen else { return [] }
        return [["ax": ComposerPhoneIds.dictate, "state": p.mic.rawValue, "percent": p.mic == .downloading ? p.percent : 0, "live": p.liveWords, "line": p.line]]
    }

    static func speechModel() -> [ControlRow] {
        let p = PhoneSpeech.shared
        let word: String
        switch p.model {
        case .ready: word = "ready"
        case .missing: word = "missing"
        case .downloading: word = "downloading"
        case .failed: word = "failed"
        }
        return [["ax": ComposerPhoneIds.speechModel, "state": word, "progress": p.progress, "percent": p.percent]]
    }

    /// The undo bar: "Sending" with the seconds left of the core's window and Undo offered, then "Sent"; no row while editing.
    static func undo() -> [ControlRow] {
        let s = ComposerPhoneState.shared, cm = ComposerModel.shared
        switch cm.phase {
        case .counting(let id, _):
            // `capsule`: who draws the window, the page's capsule ("page") or the Duo column's act key ("key", rule K9); `key_ring`: that key's ring now (K8)
            let ring = ComposerPhoneKeys.set()?.keys(in: .act).first?.ring?(Date()) ?? 0
            return [["ax": ComposerPhoneIds.undo, "text": ComposerWords.sending, "seconds": s.secondsLeft(), "undo_offered": true, "outbox_id": id,
                     "capsule": ComposerPhoneKeys.inColumn ? "key" : "page", "key_ring": ring]]
        case .sent:
            return [["ax": ComposerPhoneIds.undo, "text": ComposerWords.sent, "seconds": 0, "undo_offered": false]]
        case .scheduled(let words):
            return [["ax": ComposerPhoneIds.undo, "text": words, "seconds": 0, "undo_offered": false, "scheduled": true]]
        default:
            return []
        }
    }
}
