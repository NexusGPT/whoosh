import Foundation

/// The frame on the socket (docs/IPHONE-CONTRACT.md "Ids"). Listed in FeatureRegistry.all by the lead (this part's outside-owns patch).
/// - `rows iphone-frame.state`: the space, the arrangement, the edge, the closed Duo's placement and how the screen on top's keys are drawn.
/// - `rows iphone-frame.undo`: the undo capsule's outline while it is up (the share the drawing uses), else no row.
/// - `rows iphone-frame.system-block`: what the system reports of its own block in the side column (PhoneSystemBlock, the lead's K1.1).
/// - `click iphone-<surface>.key.<slot>`: the key's own action, live only for the screen on top (the key the user sees).
public enum PhoneFrameFeature: FeatureModule {
    public static let id = "phoneframe"

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            "iphone-frame.state": { m in [PhoneFrameProbe.state(m)] },
            "iphone-frame.loop": { _ in [PhoneFrameLoop.row()] },   // unit N5: the frame's one door, its counts and its last trip (PhoneFrameLoop)
            "iphone-frame.undo": { _ in PhoneFrameProbe.undo(Date()) },
            "iphone-frame.system-block": { _ in [PhoneSystemBlock.row()] },   // the system's own block in the column (K1.1, PhoneSystemBlock)
        ]
    }

    /// The surface the list pane's foot draws now on the two panes: none while it holds the mail (a reply open), the side pane's own
    /// (PhonePanes.sideSurface: Mailboxes), the search while it is active, else the inbox.
    /// Two panes and the search up: the list pane draws the search's foot itself (PhoneFramePaneFoot), so the frame draws none (the owner's O3
    /// of 23 Nov: the search's field drawn twice, the caret in the right half's copy over the mail). Other surfaces keep today's feet.
    @MainActor static func listPaneDrawsFoot(of surface: String, _ ctx: PhoneFrameContext) -> Bool {
        ctx.arrangement == PhoneArrangementRule.twoPanes && surface == "iphone-search" && listPaneSurface == "iphone-search" || PhonePanes.readerEmpty()   // R2: the list pane's foot is the only one
    }

    @MainActor static var listPaneSurface: String? {
        // D2-S: the panes' own word for the list pane's foot (DuoPanesActs.listFoot): none beside the reply, none while the results hold the
        // right half (the search's ONE field is then the frame's, under the results), Mailboxes', the search's, else the inbox's
        DuoPanesActs.listFoot(AppModel.shared)
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        var out: [String: (AppModel) -> Bool] = PhoneSideStandIn.doors().merging(PhoneColumnTop.doors()) { a, _ in a }   // + the block's test door (K1.4)
        // the frame's capsule (PhoneCapsule): its buttons' clicks run the buttons' own acts on the source it shows (the newest note), live only
        // while that button is drawn
        if let src = PhoneRegistry.undoSource {
            out["iphone-frame.undo.button"] = { _ in guard src.undoNote != nil, src.undoFailure == nil else { return false }; PhoneCapsule.undoAct(src)(); return true }
            out["iphone-frame.undo.ok"] = { _ in guard src.undoFailure != nil else { return false }; PhoneCapsule.okAct(src)(); return true }
        }
        // the two panes: the list pane's own foot (PhoneFramePaneFoot) draws one surface's keys beside the top's: their doors too, and ONLY that
        // drawn surface's (the lead, 22 Nov: a door for a key no finger can reach lets a driven check pass a control that is not on the screen)
        if PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes, let surface = Self.listPaneSurface, surface != PhoneFrameKeys.topSurface {
            for key in PhoneFrameKeys.keys(for: surface)?.pressable ?? [] { out[key.id] = { _ in key.press(); return true } }
        }
        // the half fold draws none of the frame's own keys: its doors are the keys the half fold DRAWS (the desk's row, the deck's tiles), only those
        if PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.halfFold {
            for key in PhoneRegistry.drawnKeys(arrangement: PhoneArrangementRule.halfFold) ?? [] { out[key.id] = { _ in key.press(); return true } }
            return out
        }
        guard let set = PhoneFrameKeys.keys(for: PhoneFrameKeys.footSurface) else { return out }   // the doors of the keys drawn: the bar's owner's
        for key in set.pressable { out[key.id] = { _ in key.press(); return true } }
        // A TEST COPY ONLY (the lead, 23 Nov: the undo guard's case could never be judged, its driver's reads took 0.5 s for a guard of 0.3):
        // the act key (Send) pressed, then the act key standing there pressed again half the guard later, timed by the app itself
        if PhoneSideStandIn.testCopy, let send = set.keys(in: .act).first {
            out["iphone-frame.test.send-then-press"] = { _ in PhoneTestPress.run(send, surface: PhoneFrameKeys.footSurface); return true }
        }
        return out
    }
}

@MainActor
enum PhoneFrameProbe {
    static func state(_ m: AppModel) -> ControlRow {
        let s = PhoneFrameState.shared
        let ctx = s.context
        let top = PhoneFrameKeys.topSurface   // the keys drawn follow the stack's top; `surface` stays the word as written, to compare
        let set = PhoneFrameKeys.keys(for: PhoneFrameKeys.footSurface)   // what the bar and the column DRAW (the screen under a cover not yet over the foot)
        let mode = set == nil ? "none" : (ctx.columnEdge != nil && ctx.columnPlace == .own ? "column" : "foot")
        // Drawn order: the column top to bottom, then the field's key at its foot; on the phone the foot bar's keys left to right.
        let topBack = s.topBack == top
        // the column's keys the fit rule left out (`column_overflow`, the keyboard up) are not drawn, so they are not listed as drawn either
        // (the opened Duo's reply, dev-77ab7d081: tools.0 to .2 listed with no box)
        let drawn: [PhoneKey] = set.map { mode == "column" ? ($0.column.compactMap { $0 } + ($0.fieldKey.map { [$0] } ?? [])).filter { !s.columnOverflow.contains($0.id) } : ($0.findRaised || !$0.drawsFoot ? [] : $0.foot.filter { $0.slot != .field }) } ?? []   // raised: the field alone; no field: no foot
        let input = PhoneFrameInputs.launch
        // Built field by field: one heterogeneous literal of this size is slow for the type checker.
        var row: ControlRow = ["ax": "iphone-frame.state", "surface": m.surface, "arrangement": ctx.arrangement, "mode": mode]
        row["stack_word"] = PhoneRouter.shared.nav.surfaceName   // the stack's own word: with no sheet up it must equal `surface` (the Duo picture of 20 Nov)
        row["space_w"] = Double(ctx.space.width); row["space_h"] = Double(ctx.space.height)
        row["origin_x"] = Double(s.origin.x); row["origin_y"] = Double(s.origin.y); row["scale"] = Double(s.scale)
        // the RIG's whole box on the device (the space the rig asked, the stand-in's column included): `origin` is the APP's box, which a leading
        // column moves right by its width through the scale (the lead, the leading beside-another-app space: origin 72 for a rig box from 0)
        let lead = (input.barEdge ?? input.outerEdge) == .leading ? PhoneFrame.reserved(input) * s.scale : 0
        row["rig_x"] = Double(s.origin.x - lead); row["rig_y"] = Double(s.origin.y)
        let given = PhoneGivenBox.box   // the box the device gives: its top is the safe-area top the space is laid at
        row["given_x"] = Double(given.minX); row["given_y"] = Double(given.minY); row["given_w"] = Double(given.width); row["given_h"] = Double(given.height)
        row["foot_hidden"] = s.coverClosing || (s.coverMoving && s.footHanded); row["foot_keys_of"] = PhoneFrameKeys.footSurface; row["foot_handed"] = s.footHanded   // the frame's foot drawn or not (PhoneFrame: the card over it)
        row.merge(PhoneFootTrace.fields(set, s)) { a, _ in a }   // the bar's owner, its ids, the card over the foot, the owner's changes
        // a launch whose box is shrunk inside an iPhone window (the stand-in's RIG_SPACE): its pushed and presented pages follow the window, so its
        // pictures are not the Duo's (lead, 20 Nov); scale 1: the device's own
        row["scale_ok"] = s.scale >= 1
        row["edge"] = PhoneFrameInputs.word(ctx.columnEdge); row["system_edge"] = PhoneFrameInputs.word(s.systemEdge)
        row["input_space"] = input.space.map { "\(Int($0.width))x\(Int($0.height))" } ?? ""
        row["input_edge"] = PhoneFrameInputs.word(input.barEdge); row["pose"] = ctx.pose ?? ""
        row["fold_band"] = ctx.foldBand.map { Double($0) } ?? 0; row["outer_edge"] = PhoneFrameInputs.word(ctx.outerEdge)
        row["keys"] = drawn.map(\.id); row["slots"] = drawn.map(\.slot.rawValue); row["caps"] = drawn.map { $0.cap ?? "" }
        row["words"] = drawn.map { Words.text($0.word) }
        row["key_kinds"] = drawn.map { PhoneKeyKinds.kind($0) }   // unit K3.5: press, menu, long or wheel, in the order of `keys`
        // unit K3.4: every touch the window saw (PhoneTouchRecord): how many, the last one's end and the frame key pressed with it, the missed taps
        row["touches"] = PhoneTouchRecord.touches; row["touch_last_x"] = PhoneTouchRecord.lastX; row["touch_last_y"] = PhoneTouchRecord.lastY
        row["touch_last_ms"] = PhoneTouchRecord.lastMs; row["touch_last_key"] = PhoneTouchRecord.lastKey; row["touch_missed"] = PhoneTouchRecord.missed; row["touch_grace"] = PhoneTouchRecord.graced   // K3r1.3
        // unit F1.3-F1.4: the stamped acts, the idle taps (the last one's point and the blocks on then), the blocks on now and the oldest one's age
        row["acts_stamped"] = PhoneTouchRecord.stamped; row["touch_idle"] = PhoneTouchRecord.idle; row["touch_idle_x"] = PhoneTouchRecord.idleX
        row["touch_idle_y"] = PhoneTouchRecord.idleY; row["touch_idle_by"] = PhoneTouchRecord.idleBy
        row["blocks"] = PhoneTouchRecord.blocks; row["block_oldest_ms"] = PhoneTouchRecord.blockOldestMs
        // each drawn key's OWN box (global points, [x, y, w, h]; empty when not laid out yet), in the order of `keys`
        row["word_forms"] = drawn.map { s.wordForms[$0.id] ?? "" }; row["word_w"] = drawn.map { Double(s.wordWidths[$0.id] ?? 0) }
        row["word_pt"] = Double(PhoneType.columnWord.size)   // the column word's one size (no form scales it: framelook FL97)
        let columnFrom: CGFloat? = s.column.width > 0 && ctx.columnPlace == .own && ctx.columnEdge == .trailing ? s.column.minX + s.column.width - PhoneMetrics.columnWidth - 1 : nil
        row["key_frames"] = drawn.map { k in s.keyFrame(k.id, columnFrom: columnFrom).map { [Double($0.minX), Double($0.minY), Double($0.width), Double($0.height)] } ?? [] }
        row.merge(PhoneKeyTrace.fields(drawn.map(\.id), s)) { a, _ in a }   // each drawn key's reports and held boxes (PhoneKeyTrace)
        row["field"] = set?.field?.id ?? ""; row["field_word"] = set?.field.map { Words.text($0.word) } ?? ""
        row["mic"] = set?.fieldAccessory?.id ?? ""; row["field_sign"] = set?.fieldSign?.id ?? ""
        row["accent_keys"] = drawn.filter { $0.tone == .accent }.map(\.id)   // keys whose sign is drawn in the accent (PhoneKey.tone)
        row["column_place"] = ctx.columnPlace.rawValue; row["input_place"] = input.duoColumn?.rawValue ?? ""
        row["system_column"] = Double(input.barEdge == nil ? 0 : input.systemColumn); row["keys_top"] = Double(PhoneColumnTop.shared.top); row["column_words"] = s.columnWords
        let box = { (id: String) -> [Double] in s.signFrames[id].map { [Double($0.minX), Double($0.minY), Double($0.width), Double($0.height)] } ?? [] }
        row["sign_frames"] = drawn.map { box($0.id) }   // each drawn key's sign (PhoneSign), in the order of `keys`
        row["field_sign_frames"] = [set?.fieldAccessory?.id, set?.fieldSign?.id, set?.field.map { $0.id + ".find-sign" }].compactMap { $0 }.map(box)
        let paneSet = PhoneFrameFeature.listPaneSurface.flatMap { PhoneFrameKeys.keys(for: $0) }   // two panes: the list pane's foot (its microphone against the mail's)
        row["pane_foot_box"] = ctx.arrangement == PhoneArrangementRule.twoPanes ? [Double(PhonePaneFootBox.box.minX), Double(PhonePaneFootBox.box.minY), Double(PhonePaneFootBox.box.width), Double(PhonePaneFootBox.box.height)] : []
        row["pane_field_sign_frames"] = ctx.arrangement == PhoneArrangementRule.twoPanes ? [paneSet?.fieldAccessory?.id, paneSet?.field.map { $0.id + ".find-sign" }].compactMap { $0 }.map(box) : []
        // the head drawn last (PhoneTitleLine, PhoneHead): its block, its title's box, its size
        row["head_y"] = Double(s.headBlock.minY); row["head_h"] = Double(s.headBlock.height); row["head_title_y"] = Double(s.headTitle.minY)
        row["head_title_h"] = Double(s.headTitle.height); row["head_pt"] = Double(s.headSize); row["top_air"] = Double(PhoneHead.topAir(ctx))   // E1.5
        let tools = set?.keys(in: .footTool) ?? []   // the closed Duo's tools bar (PhoneFootTools), in place of the field
        row["foot_tools"] = tools.map(\.id); row["foot_tool_frames"] = tools.map { k in s.keyFrames[k.id].map { [Double($0.minX), Double($0.minY), Double($0.width), Double($0.height)] } ?? [] }
        row["column_fits"] = s.columnOverflow.isEmpty; row["column_overflow"] = s.columnOverflow; row["column_fit"] = PhoneColumnRoom.fit   // the fit rule
        row["column_x"] = Double(s.column.minX); row["column_w"] = Double(s.column.width)
        row["column_y"] = Double(s.column.minY); row["column_h"] = Double(s.column.height)
        row["column_inner_y"] = Double(s.columnInner.minY); row["column_inner_h"] = Double(s.columnInner.height)   // the keys' own region (word-over-more)
        row["key_edge_pad"] = Double(PhoneMetrics.columnKeyEdgePad)
        row["field_text_w"] = Double(s.fieldTextDrawn); row["field_text_ideal"] = Double(s.fieldTextIdeal)
        row["ground_y"] = Double(s.ground.minY); row["ground_h"] = Double(s.ground.height); row["ground_x"] = Double(s.ground.minX); row["ground_w"] = Double(s.ground.width); row["foot_w"] = Double(s.footBox.width)
        row["kept_edge"] = ctx.columnEdge == nil ? "" : PhoneFrameInputs.word(ctx.columnEdge)
        row["column_ground"] = PhoneFrameGrounds.ground(for: top).rawValue; row["top_surface"] = top
        row["top_keys"] = s.topKeys
        row["find_field_y"] = Double(s.findField.minY); row["find_field_h"] = Double(s.findField.height); row["find_fields_drawn"] = PhoneFindDrawn.count; row["test_press_after_ms"] = PhoneTestPress.afterMs; row["pill_cross_taps"] = PhoneFindTaps.cross; row["field_taps"] = PhoneFindTaps.field; row["field_touches"] = PhoneFindTaps.touch
        let dim = PhoneDimState.shared, laid = dim.laid, hole = dim.seenHole(s)   // the one dim: its frame part's laid box and the screen's own seen part
        row["dim_on"] = dim.owner != nil; row["dim_box"] = [Double(laid.minX), Double(laid.minY), Double(laid.width), Double(laid.height)]
        row["dim_hole"] = [Double(hole.minX), Double(hole.minY), Double(hole.width), Double(hole.height)]
        row["layer_events"] = PhoneFrameLayerTrace.rows(); row["foot_layers"] = PhoneFrameLayerTrace.footLayers; row["bar_base_h"] = PhoneFrameLayerTrace.barBase   // PhoneFrameLayerTrace   // the typing field's box (global points)
        row["foot_drawn"] = set.map { mode == "column" || $0.drawsFoot } ?? false   // the phone's foot only around a field (PhoneKeySet.drawsFoot)
        row["find_raised"] = set?.findRaised ?? false
        row["keyboard_top"] = Double(s.keyboardTop)   // the keyboard's top edge (PhoneKeyboardWatch); the field's bottom must stand above it
        row["keyboard_y"] = Double(s.keyboardTop); row["keyboard_h"] = Double(s.keyboardHeight)   // the keyboard's own box, device points; 0 and 0 when down
        row["device_h"] = Double(s.deviceHeight)
        // N6.3 (unit N6): the keyboard notices not taken (no place on this screen) and the last one (y, height); the lift's cuts by the screen;
        // the highest foot box written, against device_h
        row["keyboard_notices_ignored"] = PhoneKeyboardWatch.ignored; row["keyboard_ignored_last"] = [PhoneKeyboardWatch.ignoredLast.y, PhoneKeyboardWatch.ignoredLast.height]
        row["foot_lift_bounded"] = PhoneFrameState.footLiftBounded; row["foot_box_max_h"] = Double(PhoneFrameState.footBoxMaxH)
        row["foot_body_runs"] = PhoneOwnFoot.bodyRuns   // G5 (unit D3 round 4): how often a foot's body ran since launch; a runaway shows before a hang
        row["foot_lift"] = Double(s.footLift); row["foot_state"] = s.footState; row["foot_carrier"] = s.footCarrier; row["foot_cover"] = Double(PhoneFramePaneFoot.cover(set)); row["timeline_ticks_1s"] = PhoneTimelineTicks.lastSecond; row["column_card"] = [Double(s.columnCard.minX), Double(s.columnCard.minY), Double(s.columnCard.width), Double(s.columnCard.height)]; row["stack_builds"] = s.stackBuilds; row["stack_veiled"] = s.stackVeiled; row.merge(PhoneColumnCard.fields) { a, _ in a }   // the card's place while drawn
        row["foot_touch_bottom"] = Double(PhoneFootBand.laidBottom > 0 ? PhoneFootBand.laidBottom : s.footHost)   // E1.2, E1.5: the bottom of the box that takes the foot's touches: the band's laid bottom while it stands, else the bar host's own bottom (setFootHost)
        row["foot_band_taps"] = PhoneFootBand.taps; row["foot_band_given"] = PhoneFootBand.given; row["foot_band_half"] = PhoneFootBand.half   // E2.4: the band's taps, what the last gave, its half
        row["reply_source_y"] = Double(s.replySource.minY); row["reply_source_h"] = Double(s.replySource.height); row["cover_closing"] = s.coverClosing
        row["cover_card_y"] = Double(s.coverCard.minY); row["cover_card_h"] = Double(s.coverCard.height)
        row["cover_cards"] = s.coverCards; row["cover_first_ms"] = s.coverFirstMs; row.merge(PhoneSideStandIn.lookupFields) { a, _ in a }   // the click lookup (grant 86)
        // the box kept for the LAST PRESSED send key (the lead, wave-w10 p3: the new message's send served the reply's last box, 793): the
        // reply's when no send key was pressed
        let sendId = PhoneSendCut.sendIds.contains(PhoneFrameState.pressSeen.id) ? PhoneFrameState.pressSeen.id : "iphone-reply.key.act"
        row["kept_send_key"] = s.keptKeyFrame(sendId).map { [Double($0.minX), Double($0.minY), Double($0.width), Double($0.height)] } ?? []
        row.merge(PhoneActClock.row()) { mine, _ in mine }
        row["cover_p"] = Double(PhoneCover.drawnP); row["send_cut"] = PhoneSendCut.now
        let kept = s.keptKey(sendId)
        row["kept_send_key_from"] = kept?.from ?? ""; row["pressed_id"] = PhoneFrameState.pressSeen.id; row["pressed_drawings"] = PhoneFrameState.pressSeen.drawings
        row["pressed_seen"] = PhoneFrameState.pressSeen.seen; row["pressed_keyboard_top"] = PhoneFrameState.pressSeen.keyboardTop
        row["screen_x"] = Double(s.screen.minX); row["screen_y"] = Double(s.screen.minY); row["screen_w"] = Double(s.screen.width); row["screen_h"] = Double(s.screen.height)
        row["kept_send_key_arrangement"] = ctx.arrangement; row["kept_send_key_at_ms"] = s.keptKeyAt("iphone-reply.key.act") ?? 0
        row["cover_moving"] = s.coverMoving; row["reply_words_y"] = Double(s.replyWords.minY); row["reply_body_words_y"] = Double(s.replyBodyWords.minY)
        row["page_x"] = Double(s.page.minX); row["page_w"] = Double(s.page.width); row["page_y"] = Double(s.page.minY); row["page_h"] = Double(s.page.height)
        row["cover_page_y"] = Double(PhoneCover.pageBox.minY); row["cover_page_h"] = Double(PhoneCover.pageBox.height); row["cover_page_held_h"] = Double(PhoneCover.heldH)
        row["column_room"] = [PhoneColumnRoom.last.room, PhoneColumnRoom.last.footY, PhoneColumnRoom.last.edge]; row["column_room_from"] = PhoneColumnRoom.last.from; row["column_room_why"] = PhoneColumnRoom.why
        row["column_placed"] = [PhoneColumnRoom.placedAt.bottom, PhoneColumnRoom.placedAt.lastHeight]   // the layout's bottom line (its own space), the last key's asked height
        row["column_stack"] = [Double(PhoneColumnRoom.stack.minY), Double(PhoneColumnRoom.stack.maxY)]   // the keys' stack as laid (its bottom: the last key's line)
        // THE COLUMN AT REST (the lead, 23 Nov, the thread's first split-app picture: Snooze one pitch high): the stack laid where the served
        // room puts its bottom, the room read from a box drawn now (never a field key's last box standing in); a picture or a case waits on it
        let roomBottom = PhoneColumnRoom.last.edge - PhoneColumnRoom.last.room * Double(s.scale)
        row["column_settled"] = PhoneColumnRoom.stack.height > 0 && abs(Double(PhoneColumnRoom.stack.maxY) - roomBottom) <= 1 && PhoneColumnRoom.last.from != "more-last"
        row["ambient_views"] = PhoneRegistry.ambients.count; row["ambient_drawn"] = PhoneRegistry.ambientDrawn   // drawn behind the app in every arrangement
        row["cover_behind_scale"] = Double(1 - (1 - PhoneCoverMetrics.behindScale) * PhoneCover.drawnP)   // the page under a cover; 1 with none
        row["cover_behind_y"] = Double(PhoneCover.behindBox.minY); row["cover_behind_h"] = Double(PhoneCover.behindBox.height)   // the page under the cover, its laid top
        row["cover_page_x"] = Double(PhoneCover.pageBox.minX); row["cover_page_w"] = Double(PhoneCover.pageBox.width)
        row["cover_card_x"] = Double(s.coverCard.minX); row["cover_card_w"] = Double(s.coverCard.width)
        // the hints drawn over the opening: the page's own first line only (the frame carries no words of its own since the lead's ruling)
        row["cover_hints"] = s.replyBodyWords.height > 0 ? 1 : 0; row["reply_words_text"] = s.replyWordsText
        row["stack_x"] = Double(s.stackBox.minX); row["stack_y"] = Double(s.stackBox.minY); row["stack_w"] = Double(s.stackBox.width); row["stack_h"] = Double(s.stackBox.height)
        row["foot_box_writes"] = PhoneFrameState.footBoxWrites; row["foot_hidden_focused"] = PhoneFrameState.footHiddenFocused   // N3.3
        row["frame_loop_trips"] = PhoneFrameLoop.trips   // unit N5: the door's trips since launch (rows iphone-frame.loop holds the last)
        row["foot_lift_inputs"] = PhoneFrameState.footLiftInputs; row["foot_seen_takes"] = PhoneFrameState.footSeenTakes   // N3.5
        row["foot_box_last"] = PhoneFrameState.footBoxLast.map { [Double($0.minX), Double($0.minY), Double($0.width), Double($0.height)] }
        row["foot_top_y"] = Double(s.footTop.minY); row["foot_y"] = Double(s.footBox.minY); row["foot_x"] = Double(s.footBox.minX); row["foot_h"] = Double(s.footBox.height)   // the raised field's own lift   // the device's height, device points (the page's own box is content_y / content_h)   // the typing field raised: alone across the foot, the way-out as its last word
        row["find_focus"] = s.findFocus.map { $0.surface == top && $0.focus } ?? false   // the typing field's FocusState for the screen on top
        row["find_flag"] = s.findFocus.map { $0.surface == top && $0.flag } ?? false; row.merge(PhoneFindFocus.fields) { a, _ in a }   // `find_focus_of`: the field's own surface
        row["screen_bottom"] = Double(s.screen.maxY)   // the screen's own bottom edge, from the one screen box served above
        // the safe box under its own name (the clear layer's reading), never mixed into `screen_*`
        row["safe_x"] = Double(s.safeBox.minX); row["safe_y"] = Double(s.safeBox.minY); row["safe_w"] = Double(s.safeBox.width); row["safe_h"] = Double(s.safeBox.height)
        row["top_back"] = topBack; row["top_back_fault"] = s.topBackFault ?? ""   // the top line draws the back; a pushed screen with no way-out key
        row["content_x"] = Double(s.content.minX); row["content_y"] = Double(s.content.minY)
        row["content_w"] = Double(s.content.width); row["content_h"] = Double(s.content.height)
        // the half holding the undo capsule (the opened Duo's pane; else the app's own box), and every pane left to right (PhonePanes)
        let half = PhonePanes.shared.capsuleBox ?? s.content
        row["pane_x"] = Double(half.minX); row["pane_w"] = Double(half.width); row["pane_boxes"] = PhonePanes.shared.ordered
        row["pane_grounds"] = PhonePanes.shared.groundRows(origin: s.origin, scale: s.scale)
        return row
    }

    static func undo(_ now: Date) -> [ControlRow] {
        // the note the ONE capsule shows (PhoneRegistry.undoSource: a refusal first, else the newest note of every registered source)
        if let src = PhoneRegistry.undoSource {
            guard src.undoFailure == nil, let u = src.undoNote, UndoCountdown(startedAt: u.at, seconds: u.seconds).remaining(at: now) > 0 else { return [] }
            let row: ControlRow = ["ax": "iphone-frame.undo", "outline": PhoneUndoRing.fraction(startedAt: u.at, seconds: u.seconds, at: now), "verb": u.verb,
                     "sender": u.sender, "window_s": UndoCountdown(startedAt: u.at, seconds: u.seconds).total, "words": u.sentence ?? "\(u.verb) · \(u.sender)",
                     "sources": PhoneRegistry.undoSources.count]
            return [row.merging(PhoneCapsuleTrace.fields) { a, _ in a }]   // the capsule's box, rise and what let it in (PhoneCapsuleTrace)
        }
        let st = InboxPhoneState.shared
        guard st.failure == nil, let u = st.undo, st.undoVisible(now: now) else { return [] }
        return [["ax": "iphone-frame.undo", "outline": PhoneUndoRing.fraction(startedAt: u.at, at: now), "verb": u.verb, "sender": u.sender,
                 "window_s": UndoCountdown(startedAt: u.at).total]]
    }
}
