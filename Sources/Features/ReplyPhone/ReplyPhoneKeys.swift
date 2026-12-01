import SwiftUI

/// The reply's keys, registered ONCE with the frame (docs/IPHONE-CONTRACT.md section 3): the way out (Cancel), the act (Send, or Done while the
/// microphone works) and two tools (Write a draft, the microphone). The frame draws them in the closed iPhone Duo's column; on the phone the
/// screen draws the same keys itself, with the same ids, and the frame draws none (no foot bar over the keyboard). So the set is answered only
/// while the frame reports the column placement: a key is never drawn twice, and each id has one drawn control.
@MainActor
enum ReplyPhoneKeys {
    /// The same condition the frame uses to draw the column (`PhoneFrame.framed`: an edge, and the placement `own`).
    static var columnDrawn: Bool {
        let ctx = PhoneFrameState.shared.context
        return ctx.columnEdge != nil && ctx.columnPlace == .own
    }

    /// The half-folded Duo ("The writing desk", drawing M6): the arrangement the frame names `half-fold` (the fold part's arrangement id). It draws no column, but it draws THE REPLY'S KEYS in
    /// one row under the fold (Cancel, the three tools, Send), each a round key with its word, from this same key set.
    static let halfFoldId = "half-fold"
    static var halfFold: Bool { PhoneFrameState.shared.context.arrangement == halfFoldId }

    /// The frame draws the reply's keys (in the column, in the closed Duo's foot bar, or in the half fold's desk row): the screen draws none of its own, so each key id has one drawing.
    static var inColumn: Bool { columnDrawn || halfFold }

    /// The closed Duo: one stack, the column on the app's edge. There the frame draws the three tools in the FOOT ROW in place of the field (drawings D3 and D4 of
    /// iphone-duo-device-r1: the column's height under the keyboard holds only Cancel and Send), so the tools take the slot `.footTool`; ids unchanged. The opened Duo's
    /// column keeps them in the column's cap.
    static var closedDuo: Bool { columnDrawn && PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.stack }

    /// The three tools stand in ONE cap in the closed Duo's column, sparkle (the accent), paper clip, microphone, in this order (drawing C3, d.mjs:21-29 `kcap`);
    /// each keeps its own id, act and word (the frame draws keys that stand together with one `cap` as one glass cap).
    static let toolsCap = "reply-tools"

    /// THE TOOLS' TWO PLACES ON THE OPENED DUO (the lead's ruling D2-R2, final, 24 Nov): the column keeps the closed screen's first-key place (the
    /// owner, 21 Nov: no [words not kept]), so with the keyboard up it has room for Cancel
    /// and Send only and its fit rule dropped the three tools (the lead's picture running-opened-reply-a75389db7: Cancel and Send, nothing else).
    /// With the keyboard up the three tools leave the column together and the reply's pane draws them as ONE capsule at its foot's trailing
    /// side, above the keyboard (ReplyPhonePaneTools); with it down they stand in the column's cap under Send. All three or none in a place.
    static var paneTools: Bool {
        PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes && columnDrawn && PhoneFrameState.shared.keyboardHeight > 0
    }

    /// The tools the reply's pane draws itself now (empty unless `paneTools`, and while listening: no tool then).
    static var paneToolKeys: [PhoneKey] { Self.set()?.keys(in: .paneTool) ?? [] }

    static func set() -> PhoneKeySet? {
        guard inColumn else { return nil }
        let s = ReplyPhoneState.shared
        let surface = ReplyPhoneIds.surface
        let id = { (slot: PhoneKeySlot, index: Int?) in PhoneKeySet.id(surface, slot, index: index) }
        let dictating = s.dictating
        let column: PhoneKeySlot = closedDuo ? .footTool : .tools
        let tool: PhoneKeySlot = paneTools ? .paneTool : column   // D2-R2: the opened Duo's pane with the keyboard up
        let cap: String? = closedDuo || halfFold ? nil : Self.toolsCap      // the desk row draws each tool as its own round key
        // While listening NO tool is registered, in every layout the frame draws the keys in (the closed Duo's bar, the opened Duo's column, the half fold's desk row): drawing 36 shows
        // Cancel, Listening and Done and no tool; the stop key and the wave are the screen's own.
        let tools: [PhoneKey] = dictating ? [] : [
            PhoneKey(id: id(.tools, 0), slot: tool, symbol: PhoneSigns.spark, word: s.q.ai.draft != nil ? "Write again" : "Write a draft", cap: cap, tone: .accent) { _ = s.writeDraft(AppModel.shared) },
            PhoneKey(id: id(.tools, 1), slot: tool, symbol: "paperclip", word: "Attach a file", cap: cap) { _ = s.attach(AppModel.shared) },
            PhoneKey(id: id(.tools, 2), slot: tool, symbol: "mic", word: "Dictate", cap: cap) { s.micTap() },
        ]
        // THE OPENED DUO'S SEND IS THE FILLED ACCENT KEY (drawing O2: Cancel, then Send filled with its white arrow, then the one cap of three
        // tools; the owner's Duo picture of 24 Nov showed Cancel and Send both white): beside the mail the act of the screen is always drawn as
        // the act; a press with no words is refused by `send` as everywhere. The phone and the closed Duo keep it filled once there are words.
        let opened = PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes
        return PhoneKeySet(surface: surface, keys: [
            PhoneKey(id: id(.wayOut, nil), slot: .wayOut, symbol: "xmark", word: "Cancel") { _ = s.cancel(AppModel.shared) },
            PhoneKey(id: id(.act, nil), slot: .act, symbol: dictating ? "checkmark" : "arrow.up", word: dictating ? "Done" : "Send",
                     prominent: !dictating && (s.canSend || opened)) { _ = s.send(AppModel.shared) },
        ] + tools)
    }
}
