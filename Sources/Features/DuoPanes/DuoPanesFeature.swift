import Foundation

/// The two panes on the socket. `rows iphone-duo.panes` serves whether they are drawn, the space, the two boxes (global points: the fold's band
/// of the duo-fold part reads `list_*` and `mail_*`), what each pane holds and the mail selected. The part draws no control of its own: the rows,
/// the mail and the reply are their parts' controls. This type is listed in Sources/App/FeatureRegistry.swift by the root (the line in
/// _captures/duopanes/feature-list-line.txt, placed by the lead); until then the row is not served.
public enum DuoPanesFeature: FeatureModule {
    public static let id = "duo-panes"

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        ["iphone-duo.panes": { m in [row(m)] }, "iphone-duo.drawn": { m in [DuoPanesDrawn.row(m)] }]
    }

    /// TEST DOOR `iphone-duo.test.settle` (the lead's C, 23 Nov): an act that does nothing, so the socket's own timing of an event (its phases,
    /// InteractionProbe) can tell when the app is settled: a no-op whose wait before dispatch and queued work after it are near nothing finds
    /// the main thread idle. It also starts the panes' counting of their own acts by name (`counts` in the row).
    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        ["iphone-duo.test.settle": { _ in DuoPanesState.shared.counting = true; return true },
         // unit LV1: the opener's touch, its start and its end, by the same two functions its gesture calls (a socket click is no finger)
         "iphone-duo.pane.opener.touch": { _ in DuoPanesOpener.touchBegan(); return true },
         "iphone-duo.pane.opener.touch-end": { _ in DuoPanesOpener.touchEnded(); return true }]
    }

    static func row(_ m: AppModel) -> ControlRow {
        let p = DuoPanesState.shared
        var r: ControlRow = ["ax": "iphone-duo.panes", "drawn": p.drawn, "space_w": Double(p.space.width), "space_h": Double(p.space.height),
                             "app_w": Double(p.app.width)]   // the app's box the panes are laid in (the space less the column the frame keeps)
        r["list_clip_y"] = Double(p.listClip.minY); r["list_clip_h"] = Double(p.listClip.height)   // the list's content clip (the foot outside it)
        r["list_x"] = Double(p.list.minX); r["list_y"] = Double(p.list.minY); r["list_w"] = Double(p.list.width); r["list_h"] = Double(p.list.height)
        // the mail pane is the root's one stack's half: its box is the root's (PhoneFrameState.stackBox), under the same names as before
        r["mail_x"] = Double(p.mail.minX); r["mail_y"] = Double(p.mail.minY); r["mail_w"] = Double(p.mail.width); r["mail_h"] = Double(p.mail.height)
        r["left"] = DuoPanesActs.left(m)
        r["opener"] = DuoPanesOpener.served(m); r["opener_cuts"] = DuoPanesOpener.cuts; r["opener_idle_touches"] = DuoPanesOpener.idleTouches   // unit LV1
        r["right"] = m.overlay ?? m.surface
        r["right_empty"] = DuoPanesActs.rightIsEmpty(m)   // the reader's empty state over the stack's half (DuoPanesEmptyReader)
        r["selected"] = ThreadPhoneState.shared.target(m) ?? NSNull()
        r["kept"] = p.kept ?? NSNull()
        r["previewing"] = p.previewing ?? NSNull()
        r["search_selected"] = DuoPanesActs.searchSelected(m) ?? NSNull()
        r["counts"] = p.counts   // the panes' own acts by name, while the settle door has asked for them   // the result drawn selected on the left (DuoPanesActs.searchSelected)
        r["list_state"] = p.listHidden ? "hidden" : "shown"
        r["motion"] = p.motion; r["motion_ms"] = p.motionMs   // the movement last started and its time (DuoPanesMotion)
        // Mailboxes in the list pane: what the pane shows, its foot's key set, the edge swipe's three counts (DuoPanesActs.sideMailboxes)
        r["side_surface"] = DuoPanesActs.sideSurface() ?? NSNull()
        r["side_answer"] = p.sideAnswer   // the door's last answer: whether the frame called it, and why it took or refused
        r["list_foot"] = DuoPanesActs.listFoot(m) ?? NSNull()
        r["menus_drawn"] = InboxOverlaysDrawn.menus; r["confirms_drawn"] = InboxOverlaysDrawn.confirms   // unit LV1: the inbox's menus and confirms drawn
        r["side_back_started"] = p.sideBackStarted; r["side_back_cancelled"] = p.sideBackCancelled; r["side_back_finished"] = p.sideBackFinished
        #if os(iOS)
        r.merge(BodyCheckouts.fields) { a, _ in a }   // PF1 (B2): body views checked out, the last one's time to shown and its half
        r.merge(DuoPlaceWatch.fields) { a, _ in a }   // DL2: the writes of the list's place, its last two values, the boxes, the form, the scale (test copies)
        #endif
        r.merge(DuoPaneDrag.shared.fields) { a, _ in a }   // unit D1a: drag_on, drag_list_w, list_rest, drag_moving, drag_moves, drag_settles, drag_rewrap
        r.merge(DuoPanesLineOpen.shared.fields) { a, _ in a }   // unit M1: line_open, line_open_ms, line_open_from, line_open_place_late, line_open_settles
        return r
    }
}
