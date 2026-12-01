import SwiftUI

/// The closed Duo's column: the room above and under its keys and what fits in it (PhoneDuoColumn.swift draws them). Moved here whole from
/// that file (the lead's ruling, 23 Nov: the view file past its 200 lines), not a line of behaviour changed.
@MainActor
extension PhoneOwnColumn {
    /// The room under the keys: 10 above the field's key (`.k{margin-top:10px}`); with the keyboard up, 10 above the keyboard's top, so every key
    /// of the set stands whole above it (the owner's picture of 16:48: the reply's microphone under the keyboard).
    var bottomRoom: CGFloat {
        let s = PhoneFrameState.shared
        let kept = footKey && keys.fieldKey != nil ? PhoneMetrics.columnFootKeyHeight + WhooshSpacing.s10 : 0
        // THE KEYBOARD UP DECIDES ALONE (the lead's served read, s16 on 9987b0554: the search opened from the list, the keyboard at 374, the keys'
        // region ending at 320, the raised foot's top: the old test `column.maxY > keyboardTop` failed and the bare 10 dropped Save; after a mail
        // and Back the region reached 590 and the same state took this branch): with the keyboard up the keys end 10 above its top on every path
        guard s.keyboardHeight > 0 else {
            // THE CLOSED DUO (one pane): the field's key (More) is drawn by the foot row (PhoneOwnFoot), at the top of the field's row, not by
            // this layer; the last key's word ends 10 above More's circle (drawing C2: Snooze 78 above More, the key 68 and the drawn 10). Read
            // from the foot row where it is DRAWN (footTop; More stands at its top), never from this layer's bottom (the real closed Duo, 20 Nov:
            // Snooze 6 too high) nor from the row's holder (21 Nov: 4 above the drawn row on the device, 14 measured for 10; 30 on the stand-in).
            // the field's key's OWN drawn box first (the rule names More's circle; the lead, local56 on 71749cbfd, the scaled closed-Duo space:
            // the drawn row read 30 under More's own box, Snooze 20 over More); the drawn row when More reports none
            // dev-37177bd29: the stack laid to 580 with a room served as 6: More's box was missing at the pass that laid it, the room fell to the
            // bare 10 and that pass served nothing. More's last box at rest (its place does not move) stands in while its own is missing, and
            // every pass serves the room it returns
            let more = keys.fieldKey.flatMap { s.keyFrames[$0.id] }.flatMap { $0.height > 0 ? $0 : nil }
            let place = s.context.arrangement + "|" + (keys.fieldKey?.id ?? "")   // this field key's own last box, never another screen's
            if let more { PhoneColumnRoom.footSeen(more, place: place) }
            let foot = more ?? PhoneColumnRoom.lastFoot(place: place) ?? s.footTop
            // the keys' region may END ABOVE the drawn row (the real closed Duo's row of hinge-x9: the region to 590, More's top 594): the
            // room is then less than the drawn 10, never the 10 alone (it left Snooze 14 above More)
            // dev-d1a9276aa: 'bare' with More drawn: every input of the choice served (`column_room_why`); the region's own bottom decides
            // that the region is known (the layer's box alone read 0 there)
            PhoneColumnRoom.why = "footKey \(footKey) fieldKey \(keys.fieldKey != nil) more \(more != nil) foot.h \(Double(foot.height)) column.h \(Double(s.column.height)) inner.h \(Double(s.columnInner.height)) edge \(Double(bottomEdge)) kb \(Double(s.keyboardHeight))"
            if !footKey, keys.fieldKey != nil, foot.height > 0, bottomEdge > 0 {
                let room = max(0, (bottomEdge - foot.minY) / max(s.scale, 0.01) + WhooshSpacing.s10)
                // served (the lead, dev-606c181d6 on the real closed Duo: Snooze 14 above More's 594, the room read as if More stood at 590)
                PhoneColumnRoom.note(room: room, footY: foot.minY, edge: bottomEdge, from: more != nil ? "more" : "more-last")
                return room
            }
            PhoneColumnRoom.note(room: WhooshSpacing.s10 + kept, footY: foot.minY, edge: bottomEdge, from: "bare")
            return WhooshSpacing.s10 + kept
        }
        // in the column's own points, as the branch above (the lead, s12 on fbce9ad21: in the scaled closed-Duo space the keyboard's distance in
        // screen points made the room 1.22 times too tall, the fit dropped Save and the two keys left kept their words)
        let room = (bottomEdge - s.keyboardTop) / max(s.scale, 0.01) + WhooshSpacing.s10
        PhoneColumnRoom.note(room: room, footY: s.keyboardTop, edge: bottomEdge, from: "keyboard")
        return room
    }

    /// Where the keys' region ends (global): measured on the region itself (`columnInner`), never the layer's box alone, which reaches past
    /// what the frame's foot bar keeps on one screen and not on the other.
    var bottomEdge: CGFloat {
        let s = PhoneFrameState.shared
        return s.columnInner.height > 0 ? s.columnInner.maxY : s.column.maxY
    }

    /// The first key's place, `top` below the SCREEN's top (the window's) on any launch and device, the layer's measured top taken into account
    /// (the opened Duo's rig, build 20:38, letter C: the layer stood 144 above the screen and "Hide list" was cut). It cannot move what it measures.
    var topRoom: CGFloat {
        let s = PhoneFrameState.shared
        let screenTop = s.screen.minY
        let layerTop = s.column.height > 0 ? s.column.minY : screenTop
        return max(0, top - (layerTop - screenTop) / max(s.scale, 0.01))
    }

    /// The items that fit whole between the first key's place and the room under the keys (PhoneColumnItem.fitting); the rest: the overflow.
    var fitting: (shown: [PhoneColumnItem], over: [String]) { PhoneColumnItem.fitting(keys, top: topRoom, bottom: bottomRoom) }
}

/// Where a part's column card stands (M8's wheel card): its centre at the centre of the keys it belongs with (the wheel's pair: their drawn
/// boxes, served `key_frames`), kept whole inside the keys' region; with no such keys drawn, at the first key's place as before. Placed by
/// PhoneColumnCardLayout, never by an alignment guide (the lead's device line on bcdec6d3b: the terms right, the guide -324, the card still drawn
/// at the overlay's top: the overlay did not honour the guide).
@MainActor
enum PhoneColumnCard {
    /// The ids whose boxes the card centres on (the wheel's pair; the duo column part registers its card with them).
    static var beside: [String] = ["iphone-thread.key.wheel.up", "iphone-thread.key.wheel.down"]

    /// The keys' centre and the region's height, in the region's points; nil centre: no such keys drawn (the card then takes `fallback`).
    struct Place: Sendable { let centre: CGFloat?; let room: CGFloat; let fallback: CGFloat }

    static func place(fallback: CGFloat) -> Place {
        let s = PhoneFrameState.shared, sc = max(s.scale, 0.01)
        let boxes = beside.compactMap { s.keyFrames[$0] }.filter { $0.height > 0 }
        guard let lo = boxes.map(\.minY).min(), let hi = boxes.map(\.maxY).max(), s.columnInner.height > 0 else {
            return Place(centre: nil, room: 0, fallback: fallback)
        }
        return Place(centre: ((lo + hi) / 2 - s.columnInner.minY) / sc, room: s.columnInner.height / sc, fallback: fallback)
    }

    /// The card's top from the region's top: its centre on the keys' centre, its whole box inside the region (`room`: the layout's own height).
    nonisolated static func top(height h: CGFloat, room: CGFloat, _ p: Place) -> CGFloat {
        guard let c = p.centre else { return p.fallback }
        return min(max(c - h / 2, 0), max(room - h, 0))
    }
    /// What the layout last did (plain numbers written by the Layout, never read by a layout or a view): served while a card is drawn.
    nonisolated(unsafe) private(set) static var laid: (place: Place, room: Double, height: Double, top: Double) = (Place(centre: nil, room: 0, fallback: 0), 0, 0, 0)
    nonisolated static func placed(_ p: Place, room: CGFloat, height: CGFloat, top: CGFloat) { laid = (p, Double(room), Double(height), Double(top)) }
    static var fields: ControlRow {
        guard PhoneFrameState.shared.columnCard.height > 0 else { return [:] }
        // the card_ terms in the region's own points (global divided by `scale`, served beside them); card_keys global, as `key_frames`
        let keys = beside.compactMap { PhoneFrameState.shared.keyFrames[$0] }.flatMap { [Double($0.minY), Double($0.maxY)] }
        return ["card_centre_wanted": laid.place.centre.map { Double($0) } ?? -1, "card_room": laid.room, "card_keys": keys.isEmpty ? [] : [keys.min()!, keys.max()!],
                "card_height": laid.height, "card_top_placed": laid.top]
    }
}

/// The card's place, handed to the layout as its one subview's layout value (read on the main actor in the column's body).
struct PhoneColumnCardPlace: LayoutValueKey {
    static let defaultValue = PhoneColumnCard.Place(centre: nil, room: 0, fallback: 0)
}

/// M8's card in the column's region: the card its one subview, asked its size, its top at the wanted centre less half its height, clamped so the
/// whole card stays inside the bounds, against the column's edge. No state, no measured frame read back, no timeline.
struct PhoneColumnCardLayout: Layout {
    let trailing: Bool
    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize { proposal.replacingUnspecifiedDimensions() }
    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard let card = subviews.first else { return }
        let size = card.sizeThatFits(ProposedViewSize(width: bounds.width, height: nil))
        let p = card[PhoneColumnCardPlace.self]
        let top = PhoneColumnCard.top(height: size.height, room: bounds.height, p)
        PhoneColumnCard.placed(p, room: bounds.height, height: size.height, top: top)
        card.place(at: CGPoint(x: trailing ? bounds.maxX : bounds.minX, y: bounds.minY + top), anchor: trailing ? .topTrailing : .topLeading,
                   proposal: ProposedViewSize(width: bounds.width, height: size.height))
    }
}
