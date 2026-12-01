import SwiftUI

/// THE NEW MESSAGE'S KEYS ON THE iPHONE DUO (unit D4, drawing iphone-duo-newmessage-r1; the owner's accepted Duo rule 1: "Closed screen: every
/// button stands in the side column, under the camera. Order from the top: the way out, the act of the screen, the screen's tools"). ONE RULE
/// FOR BOTH WRITING SCREENS: the new message takes the reply's keys in the reply's places (ReplyPhoneKeys, condition by condition): Cancel and
/// Send in the column; Write a draft, attach and dictate in the closed Duo's foot row, in the opened Duo's column cap with the keyboard down,
/// in one capsule at the foot of the page with it up. The camera is reached through attach (the Add card's Camera door). Send later stays a
/// long press on Send. Registered once with the frame; answered only while the frame draws the column, so each id has one drawn control: on
/// the plain phone (and wherever the frame draws no column) the set is nil and the page draws its own Cancel and tool line, as before.
@MainActor
enum ComposerPhoneKeys {
    /// The reply's column condition, read as it is (the frame's `column` mode). The half fold is not here: no part draws the writing keys there
    /// (PhoneRegistry.addDrawnKeys has no caller), so the page keeps its own controls in it.
    static var inColumn: Bool { ReplyPhoneKeys.columnDrawn }

    /// The opened Duo's column draws the three tools under ONE glass cap (drawing O2's `kcap`), each with its own id and act.
    static let toolsCap = "composer-tools"

    /// The page's own doors (ComposerPhoneTop's Cancel, ComposerPhoneBar's keys): registered only where the page draws them (the reply's rule,
    /// ReplyPhoneFeature.swift:77), so on a Duo the frame's key is the one control of each act.
    /// The column's act key (Send, then Undo, then Done): `PhoneKeySet.id(surface, .act)`. The frame's send clock knows it (PhoneSendCut.sendIds, rule K10), so the
    /// send wave starts under the key that was pressed.
    static let sendKey = "iphone-composer.key.act"

    /// RULE K11: on the Duo a press on Undo in the first `DuoColumnMetrics.undoGuardMs` after the send is ignored, the reply's Duo Undo's own rule and value
    /// (`DuoUndoKey.guarded`: the wall clock at the press against the window's start, no timer): a quick double tap on Send never takes the send back.
    /// The key's word and ring are drawn from the first moment; only the press waits. Off the Duo (the page's capsule) nothing is guarded, as before.
    static func undoGuarded(at now: Date = Date()) -> Bool {
        guard inColumn else { return false }
        if case .counting(_, let c) = ComposerModel.shared.phase { return DuoUndoKey.guarded(c, at: now) }
        return false
    }

    static let pageDoors = [ComposerPhoneIds.cancel, ComposerPhoneIds.send, ComposerPhoneIds.attach, ComposerPhoneIds.camera, ComposerPhoneIds.dictate, ComposerPhoneIds.aiWrite]

    /// The tools the page draws itself now: the opened Duo with the keyboard up (ReplyPhoneKeys.paneTools), all three or none; none while listening.
    static var paneToolKeys: [PhoneKey] { Self.set()?.keys(in: .paneTool) ?? [] }

    static func set() -> PhoneKeySet? {
        guard inColumn else { return nil }
        let s = ComposerPhoneState.shared, cm = ComposerModel.shared, ai = ComposerPhoneAI.shared, speech = PhoneSpeech.shared, m = AppModel.shared
        let surface = ComposerPhoneIds.surface
        let id = { (slot: PhoneKeySlot, index: Int?) in PhoneKeySet.id(surface, slot, index: index) }
        _ = speech.revision      // the controller's changes (listening, cleaning) redraw the keys, as they redraw the phone's tool line
        let dictating = speech.isDictating
        let column: PhoneKeySlot = ReplyPhoneKeys.closedDuo ? .footTool : .tools
        let tool: PhoneKeySlot = ReplyPhoneKeys.paneTools ? .paneTool : column
        let cap: String? = ReplyPhoneKeys.closedDuo ? nil : Self.toolsCap
        let writeWord: String = ai.shown ? "Write again" : "Write a draft"
        // While listening NO tool is registered (the reply's rule, drawing 36): Cancel and Done; the words heard stand on the page.
        let tools: [PhoneKey] = dictating ? [] : [
            PhoneKey(id: id(.tools, 0), slot: tool, symbol: PhoneSigns.spark, word: writeWord, cap: cap, tone: .accent) { _ = ai.write(m) },
            PhoneKey(id: id(.tools, 1), slot: tool, symbol: "paperclip", word: "Attach a file", cap: cap) { _ = s.add.toggle() },
            PhoneKey(id: id(.tools, 2), slot: tool, symbol: "mic", word: "Dictate", cap: cap) { speech.tap() },
        ]
        // The opened Duo's Send is the filled accent key (drawing O2, the reply's rule); the phone and the closed Duo fill it once the message can go.
        let opened = PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes
        // Typed values, no ternary around a closure (the lead's type check, 25 Nov: the compiler crashed, signal 5, on a ternary of nil and this tuple)
        let hold: (word: String, action: @MainActor () -> Void)?
        if dictating { hold = nil } else { hold = (word: "Send later", action: { _ = s.options.show() }) }
        let actSign: String = dictating ? "checkmark" : "arrow.up"
        let actWord: String = dictating ? "Done" : "Send"
        let actFilled: Bool = !dictating && (cm.canSend || opened)
        let act: @MainActor () -> Void = { if dictating { speech.tap() } else { _ = s.send(m) } }
        let wayOut = PhoneKey(id: id(.wayOut, nil), slot: .wayOut, symbol: "xmark", word: "Cancel") { if !cm.isCounting { s.close(m) } }
        let send = PhoneKey(id: id(.act, nil), slot: .act, symbol: actSign, word: actWord, prominent: actFilled, longPress: hold, action: act)
        // RULE K8 (the owner's accepted Duo rule 4: "After Send, the Send key is Undo for UNDO_SEND_DEFAULT_S, with a ring that empties. Then it is Done."): while the
        // window counts the act key is Undo, its ring the window's share left, its act the capsule's own undo; once "Sent" or "Scheduled for ..." stands, Done closes
        // the page at once (as the beat's end does). No tool then. The same id in the same place as Send. Typed values, no ternary around a closure.
        let counting = cm.isCounting
        let finished = s.isSent || s.isScheduled
        let ring: @MainActor (Date) -> Double? = { now in ComposerPhoneUndoSource.shared.undoNote.map { PhoneUndoRing.fraction(startedAt: $0.at, seconds: $0.seconds, at: now) } }
        let undo: @MainActor () -> Void = { PhoneCapsule.undoAct(ComposerPhoneUndoSource.shared)() }
        let done: @MainActor () -> Void = { if s.isScheduled { cm.discardDraft() }; PhoneSpeech.shared.reset(); s.close(m) }
        let undoKey = PhoneKey(id: id(.act, nil), slot: .act, symbol: "arrow.uturn.backward", word: "Undo", prominent: true, ring: ring, action: undo)
        let doneKey = PhoneKey(id: id(.act, nil), slot: .act, symbol: "checkmark", word: "Done", prominent: true, action: done)
        var actKey = send
        var shown = tools
        if counting { actKey = undoKey; shown = [] } else if finished { actKey = doneKey; shown = [] }
        return PhoneKeySet(surface: surface, keys: [wayOut, actKey] + shown)
    }
}
