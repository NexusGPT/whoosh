import Foundation

/// The duo-column part on the socket (listed in FeatureRegistry.all by the lead: _captures/duocolumn/outside-owns-registry.patch).
/// - `rows iphone-duo.state`: the column up or not, the act key's word and sign, the send's window (ring share, seconds, guard), the counts.
/// - `click iphone-duo.slide.down2` / `.up2`: a test door that runs a slide of two key heights and the lift through the wheel's own slide path
///   (the same function the key's drag calls; a door is not a thumb). `.hold-down2` slides without lifting (the card is up); `.lift` lifts.
public enum DuoColumnFeature: FeatureModule {
    public static let id = "duocolumn"

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        ["iphone-duo.state": { m in [DuoColumnProbe.state(m, at: Date())] }]
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        ["iphone-duo.slide.down2": { m in DuoColumnProbe.slide(2, m, lift: true) },
         "iphone-duo.slide.up2": { m in DuoColumnProbe.slide(-2, m, lift: true) },
         "iphone-duo.slide.hold-down2": { m in DuoColumnProbe.slide(2, m, lift: false) },
         "iphone-duo.slide.lift": { m in DuoColumnProbe.lift(m) }]
    }
}

@MainActor
enum DuoColumnProbe {
    static func state(_ m: AppModel, at now: Date) -> ControlRow {
        let set = PhoneFrameKeys.keys(for: m.surface)
        let act = set?.keys(in: .act).first
        let live = DuoUndoKey.shared.live(at: now)
        var row: ControlRow = ["ax": "iphone-duo.state", "surface": m.surface, "column": DuoColumnMode.column]
        row["act_id"] = act?.id ?? ""; row["act_word"] = act.map { Words.text($0.word) } ?? ""; row["act_symbol"] = act?.symbol ?? ""
        row["act_ring"] = act?.ring?(now) ?? -1
        row["undo_live"] = live != nil; row["undo_window_s"] = live?.total ?? 0; row["undo_fraction"] = live?.fraction(at: now) ?? 0
        row["undo_guarded"] = live.map { DuoUndoKey.guarded($0, at: now) } ?? false; row["guard_ms"] = DuoColumnMetrics.undoGuardMs
        row["ignored"] = DuoUndoKey.shared.ignored; row["undone"] = DuoUndoKey.shared.undone
        let pair = set?.keys(in: .tools).filter { $0.wheel != nil } ?? []
        row["wheel_keys"] = pair.map(\.id)
        row["mail_set"] = m.surface == ThreadPhoneKeys.surface && DuoColumnMode.column && set != nil ? DuoMailKeys.name(opened: DuoColumnMode.twoPanes) : ""
        row["arrangement"] = PhoneFrameState.shared.context.arrangement; row["hide_list"] = DuoPanesHook.hideList != nil
        row["upright_keys"] = DuoMailKeys.upright(m)?.map(\.id) ?? []   // drawing O4's top row, as the frame reads it
        row["pair_drawn"] = pair.map(\.wordDrawn); row["pair_note"] = pair.map { $0.note ?? "" }; row["pair_cap"] = pair.map { $0.cap ?? "" }   // C2: no word drawn, "n of N" under the pair once
        row["moved"] = DuoWheel.shared.moved
        let p = DuoWheel.shared.passing
        row["passing"] = p.map { $0 + 1 } ?? 0; row["card_sender"] = p.flatMap { DuoWheelCard.row($0, m)?.senderName } ?? ""
        let e = DuoWheelCard.emblemBox   // M8's emblem as drawn (global points), empty with no card
        row["card_emblem"] = p == nil || e.height == 0 ? [] : [Double(e.minX), Double(e.minY), Double(e.width), Double(e.height)]
        row["position"] = ThreadPhoneState.shared.position(m).map { $0.index } ?? 0
        row["motion_ms"] = WhooshConstants.MOTION_MAX_MS
        return row
    }

    /// The door: the wheel's own slide path, `keys` key heights down (positive) or up, then the end of the slide.
    static func slide(_ keys: Int, _ m: AppModel, lift: Bool) -> Bool {
        guard DuoColumnMode.column, m.surface == ThreadPhoneKeys.surface else { return false }
        DuoWheel.shared.slide(CGFloat(keys) * PhoneMetrics.keyTarget, m)
        if lift { DuoWheel.shared.slide(nil, m) }
        return true
    }

    static func lift(_ m: AppModel) -> Bool {
        guard DuoWheel.shared.passing != nil else { return false }
        DuoWheel.shared.slide(nil, m)
        return true
    }
}
