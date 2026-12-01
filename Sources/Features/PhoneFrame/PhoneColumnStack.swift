import SwiftUI

/// The column's keys, top to bottom (duo.css `.k{margin-top:10px}`: 10 between two keys, the drawn pitch 78). The keys before the column's gap
/// stand from the top, the keys after it from the bottom. When the room is short (the keyboard up on the opened Duo: the reply's Cancel, Send
/// and its cap of three), the room is taken from the gaps between keys, down to none, never from a key: every key stays whole.
struct PhoneColumnStack: Layout {
    let trailing: Bool
    var gap: CGFloat = WhooshSpacing.s10

    /// The ideal height is the keys alone with NO gap (the least room the set needs whole): ViewThatFits then drops the words only when even
    /// that does not fit (PhoneColumnLine.swift, the word-drop rule). A given height is taken whole: the gaps fill it.
    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let sizes = Self.slots(subviews)
        let least = sizes.reduce(0) { $0 + $1.height }
        return CGSize(width: proposal.width ?? (sizes.map(\.width).max() ?? 0), height: proposal.height ?? least)
    }

    /// ONE PITCH inside a set (the lead's rule of 20 Nov, the owner's French Duo: "Boîtes aux lettres" on two lines gave pitches 91 then 79):
    /// every key of a group (the keys above the column's gap, and those under it) takes the height of the group's TALLEST key (the circle and
    /// its longest word), so the circles stand at one pitch in every language. A cap (the pair with its note) keeps its own height. A key stands
    /// at the top of its slot.
    static func slots(_ subviews: Subviews) -> [CGSize] {
        let own = subviews.map { $0.sizeThatFits(.unspecified) }
        let split = subviews.firstIndex { $0[PhoneColumnGap.self] }
        let plain = { (i: Int) in !subviews[i][PhoneColumnCap.self] && !subviews[i][PhoneColumnGap.self] }
        let top = subviews.indices.filter { i in split.map { i < $0 } ?? true }
        let bottom = subviews.indices.filter { i in split.map { i > $0 } ?? false }
        let ht = top.filter(plain).map { own[$0].height }.max() ?? 0
        let hb = bottom.filter(plain).map { own[$0].height }.max() ?? 0
        return subviews.indices.map { i in plain(i) ? CGSize(width: own[i].width, height: top.contains(i) ? ht : hb) : own[i] }
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let sizes = Self.slots(subviews)
        let split = subviews.firstIndex { $0[PhoneColumnGap.self] }
        let keys = subviews.indices.filter { !subviews[$0][PhoneColumnGap.self] }
        let total = keys.reduce(0) { $0 + sizes[$1].height }
        let g = max(0, min(gap, (bounds.height - total) / CGFloat(max(1, keys.count - 1))))
        func put(_ i: Int, _ y: CGFloat, onBottom: Bool = false) {
            let x = trailing ? bounds.maxX - sizes[i].width : bounds.minX
            let own = subviews[i].sizeThatFits(.unspecified)   // the key at the top of its slot, at its own size
            // the LAST key stands ON the bottom line by its own placed box (anchor at its bottom), never by a height asked of it first (the lead,
            // dev-77ab7d081: the room 6, its word ended 14 above More)
            subviews[i].place(at: CGPoint(x: x, y: onBottom ? bounds.maxY : y), anchor: onBottom ? .bottomLeading : .topLeading, proposal: ProposedViewSize(own))
        }
        var y = bounds.minY
        for i in subviews.indices where split.map({ i < $0 }) ?? true {
            put(i, y)
            y += sizes[i].height + g
        }
        // the keys under the gap stand from the bottom at the same one pitch: the LAST key's own bottom on the bottom line (its word ends
        // there whatever the group's tallest word), each key above it one slot and one gap higher
        guard let s = split, let last = subviews.indices.last, last > s else { return }
        let lastOwn = subviews[last].sizeThatFits(.unspecified).height
        y = bounds.maxY - lastOwn
        PhoneColumnRoom.placed(bottom: bounds.maxY, lastHeight: lastOwn)
        for i in subviews.indices.reversed() where i > s {
            if i != last { y -= sizes[i].height + g }
            put(i, y, onBottom: i == last)
        }
    }
}

/// Marks a cap (the pair and its note): it keeps its own height, outside the group's one pitch.
struct PhoneColumnCap: LayoutValueKey {
    static let defaultValue = false
}

/// Marks the column's gap item (the place between the top keys and the bottom ones).
struct PhoneColumnGap: LayoutValueKey {
    static let defaultValue = false
}
