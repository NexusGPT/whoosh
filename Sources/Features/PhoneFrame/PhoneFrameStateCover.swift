import Foundation
import SwiftUI

/// The reply's card, its words and the heads drawn (PhoneFrameState's `coverOpenedAt`, `heads`), the keyboard's notice and the top line's back.
/// Split from PhoneFrameState.swift (no behaviour changed).
extension PhoneFrameState {
    /// The reply's card, as drawn, stands over the foot: its top at or above the foot's top (global points).
    var coverCoversFoot: Bool { coverCard.height > 0 && footTop.height > 0 && coverCard.minY <= footTop.minY + 1 }
    func coverOpened() { coverCards += 1; coverOpenedAt = Date(); coverFirstMs = 0; footHanded = false; coverContentDrawn = false; PhoneFootTrace.reset() }
    func coverClosed() { coverCards = max(0, coverCards - 1); footHanded = false; coverContentDrawn = false }
    func coverFirstFrame() {
        guard let at = coverOpenedAt else { return }
        coverFirstMs = Date().timeIntervalSince(at) * 1000; coverOpenedAt = nil
        PhoneFootTrace.event("card-laid")
        PhoneFootTrace.markTurnAndTick()   // the cold delay's marks: this turn's end, the next display tick
    }
    func setReplyWords(_ frame: CGRect, _ words: String) {
        guard PhoneFrameLoop.pass("setReplyWords", frame) else { return }   // N5
        var moved = false   // W1.1: one change told per call
        if replyWords != frame { replyWords = frame; moved = true }
        if replyWordsText != words { replyWordsText = words; moved = true }
        if moved { PhoneFrameLoop.changed("setReplyWords") }
    }
    /// `surface`: the page the head is drawn on (PhoneTitleLine reads it from `phonePageSurface`); a part's own head may give none.
    func headAppeared(_ instance: Int, surface: String? = nil) {
        guard PhoneFrameLoop.pass("headAppeared", Double(instance), 0, 0, 0) else { return }   // N5
        let had = heads.count
        let i = headEntry(instance)
        var moved = heads.count != had   // W2.1: a new entry is a change; an equal surface writes nothing
        if let surface, heads[i].surface != surface { heads[i].surface = surface; moved = true }
        if publishHead() { moved = true }
        if moved { PhoneFrameLoop.changed("headAppeared") }
    }
    func headGone(_ instance: Int) { heads.removeAll { $0.instance == instance }; publishHead() }
    /// A geometry report can come before the appearance: the entry is made by whichever comes first.
    private func headEntry(_ instance: Int) -> Int {
        if let i = heads.firstIndex(where: { $0.instance == instance }) { return i }
        heads.append((instance, .zero, .zero, 0, nil)); return heads.count - 1
    }
    func setHead(block: CGRect, size: CGFloat, instance: Int) {
        guard PhoneFrameLoop.pass("setHead.block", Double(block.minY), Double(block.height), Double(size), Double(instance)) else { return }   // N5
        let had = heads.count
        let i = headEntry(instance)
        var moved = heads.count != had   // W2.1: an equal block and size write nothing
        if heads[i].block != block { heads[i].block = block; moved = true }
        if heads[i].size != size { heads[i].size = size; moved = true }
        if publishHead() { moved = true }
        if moved { PhoneFrameLoop.changed("setHead.block") }
    }
    func setHead(title: CGRect, instance: Int) {
        guard PhoneFrameLoop.pass("setHead.title", Double(title.minY), Double(title.height), Double(instance), 0) else { return }   // N5
        let had = heads.count
        let i = headEntry(instance)
        var moved = heads.count != had   // W2.1: an equal title writes nothing
        if heads[i].title != title { heads[i].title = title; moved = true }
        if publishHead() { moved = true }
        if moved { PhoneFrameLoop.changed("setHead.title") }
    }
    /// THE TOP SURFACE'S HEAD (the lead's ruling, 22 Nov: the head of the page the user sees; the reply's pane head read 19 for 22 from another
    /// drawing): the last appeared head drawn on the top surface, else the last appeared that names no surface, else the last appeared.
    var topHead: (block: CGRect, title: CGRect, size: CGFloat)? {
        let top = PhoneFrameKeys.topSurface
        return (heads.last { $0.surface == top } ?? heads.last { $0.surface == nil } ?? heads.last).map { ($0.block, $0.title, $0.size) }
    }
    /// The top surface's head published, each value written only when it changed; true when one did (W2.1: the setters tell that change).
    @discardableResult private func publishHead() -> Bool {
        let h = topHead
        var moved = false
        if headBlock != (h?.block ?? .zero) { headBlock = h?.block ?? .zero; moved = true }
        if headTitle != (h?.title ?? .zero) { headTitle = h?.title ?? .zero; moved = true }
        if headSize != (h?.size ?? 0) { headSize = h?.size ?? 0; moved = true }
        return moved
    }
    func setKeyboard(y: CGFloat, height: CGFloat, device: CGFloat) {
        guard PhoneFrameLoop.pass("setKeyboard", Double(y), Double(height), Double(device), 0) else { return }   // N5
        PhoneFrameLoop.release()   // N5: the keyboard's notice frees a held writer
        var moved = false   // W1.1: one change told per call
        if keyboardTop != y { keyboardTop = y; moved = true }
        if keyboardHeight != height { keyboardHeight = height; moved = true; PhoneFootTrace.event("keyboard:\(Int(height.rounded()))") }   // PF2: the probe's moment, test copies only
        if deviceHeight != device { deviceHeight = device; moved = true }
        if moved { PhoneFrameLoop.changed("setKeyboard") }
    }
    func setTopBack(_ surface: String?, fault: Bool) {
        guard PhoneFrameLoop.pass("setTopBack", fault ? 1 : 0, surface == nil ? 0 : 1, 0, 0) else { return }   // N5
        var moved = false   // W1.1: one change told per call
        if topBack != surface { topBack = surface; moved = true }
        let f = fault ? surface : nil
        if topBackFault != f { topBackFault = f; moved = true }
        if moved { PhoneFrameLoop.changed("setTopBack") }
    }
}

extension PhoneFrameState {
    /// A view that served the foot's or the find field's box takes it back when it goes, ONLY if the box served now is still its own (the lead,
    /// dev-3bf8f8505: the closed Duo served no foot box while its foot was drawn: the phone bar's going cleared the box the Duo's row had just set).
    func clearFootBox(if box: CGRect) { if box != .zero, footBox == box { footBox = .zero } }
    func clearFindField(if box: CGRect) { if box != .zero, findField == box { findField = .zero } }
    func clearColumn(if box: CGRect) { if box != .zero, column == box { column = .zero } }
}

/// How many typing fields the frame draws now, served as `find_fields_drawn` (dev-3bf8f8505, the search's save sheet: `measure` answered a
/// field at y 310 while the key set was nil; 0 here with a box from `measure` names the measure's source as the stale one).
@MainActor enum PhoneFindDrawn { static var count = 0 }

/// The box the device gives the frame (global points; its top is the safe-area top), served as `given_x/y/w/h` (the lead, the split space's
/// pictures moved 1 to 3 points from one launch to the next: the space is laid at this box's top). Plain static, never a layout input.
@MainActor enum PhoneGivenBox { static var box: CGRect = .zero }

/// The test door `iphone-frame.test.send-then-press` (test copy only): the act key pressed, then the act key standing there half of
/// DUO_UNDO_GUARD_MS later, in the app's own clock; the delay measured is served as `test_press_after_ms` (-1 before any).
@MainActor enum PhoneTestPress {
    private(set) static var afterMs: Double = -1
    static func run(_ send: PhoneKey, surface: String) {
        let at = Date()
        send.press()
        // the act key already Undo in the same turn (the send counted at once): pressed now, inside the guard whatever the machine's load (the
        // device run on c318cc441, load 300: the sleep woke 480 ms after Send, past the guard, and the case judged nothing)
        if let act = PhoneFrameKeys.keys(for: surface)?.keys(in: .act).first, act.word != send.word {
            afterMs = Date().timeIntervalSince(at) * 1000
            act.press()
            return
        }
        Task { @MainActor in
            try? await Task.sleep(for: .milliseconds(WhooshConstants.DUO_UNDO_GUARD_MS / 2))
            guard let act = PhoneFrameKeys.keys(for: surface)?.keys(in: .act).first else { return }
            afterMs = Date().timeIntervalSince(at) * 1000
            act.press()
        }
    }
}

extension PhoneFrameState {
    /// The foot's one visible state (served `foot_state`; the lead, s16: one screen, never two placements): "raised" while a typing field stands
    /// with the keyboard up (the field 8 above the keyboard, the bar's box from the field's top, by construction on every path), else "rest".
    /// `foot_carrier` says what carried it there: "keyboard" (the system's own avoidance moved the bar) or "frame" (the frame's lift), served so a
    /// read shows the carrier may differ while the state and its numbers do not.
    var footState: String { keyboardHeight > 0 && findField.height > 0 ? "raised" : "rest" }
    var footCarrier: String { keyboardHeight == 0 ? "none" : footBox.maxY <= keyboardTop + 1 ? "keyboard" : "frame" }
}

/// The frame's timeline ticks in the last second (served `timeline_ticks_1s`; the lead's stack read at rest, 23 Nov: at rest nothing ticks).
@MainActor enum PhoneTimelineTicks {
    private static var times: [Date] = []
    static func tick() { let now = Date(); times.append(now); times.removeAll { now.timeIntervalSince($0) > 1 } }
    static var lastSecond: Int { let now = Date(); return times.filter { now.timeIntervalSince($0) <= 1 }.count }
}
