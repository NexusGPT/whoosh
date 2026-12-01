import SwiftUI

/// What the closed Duo's column draws, top to bottom: a key, a cap of keys (`PhoneKey.cap`), or the drawn gap.
enum PhoneColumnItem {
    case key(PhoneKey)
    case cap([PhoneKey])
    case gap

    /// What the item draws, for its place's identity (PhoneKeyEpochs): a key, a cap or the gap.
    var place: String {
        switch self {
        case .key: "key"
        case .cap: "cap"
        case .gap: "gap"
        }
    }

    /// The column's keys with the keys that STAND TOGETHER under one `cap` gathered into one item; a gap (nil) stays a gap.
    static func items(_ column: [PhoneKey?]) -> [PhoneColumnItem] {
        var out: [PhoneColumnItem] = []
        for key in column {
            guard let key else { out.append(.gap); continue }
            if let cap = key.cap, case .cap(let held)? = out.last, held.first?.cap == cap {
                out[out.count - 1] = .cap(held + [key])
            } else {
                out.append(key.cap == nil ? .key(key) : .cap([key]))
            }
        }
        return out
    }

    /// The item's least height, its words dropped (the word-drop rule): a key its 52 circle, a cap its cells and pads, a gap nothing.
    var leastHeight: CGFloat {
        switch self {
        case .key: PhoneMetrics.barButton
        case .cap(let keys): 2 * PhoneMetrics.capPad + PhoneMetrics.capCell * CGFloat(keys.count)
        case .gap: 0
        }
    }

    /// The ids the item draws.
    var ids: [String] {
        switch self {
        case .key(let key): [key.id]
        case .cap(let keys): keys.map(\.id)
        case .gap: []
        }
    }

    /// THE COLUMN'S FIT RULE (lead, 20 Nov, the real closed Duo: with the keyboard up the reply's tools were cut at 342 and their microphone
    /// drawn under the keyboard): only what fits WHOLE in `room` (from the first key's place to the room under the keys: the keyboard's top
    /// with the keyboard up) is drawn. The items are taken in the column's order at their least height; the first that does not fit and every
    /// item after it are NOT DRAWN, and their ids are the column's overflow (`column_fits`, `column_overflow` on the state row) for the part
    /// and the lead's frame to place. Never cut, never under the keyboard.
    /// The set's column items for its room: from the column layer's measured height less the first key's place and the room under the keys.
    @MainActor static func fitting(_ keys: PhoneKeySet, top: CGFloat, bottom: CGFloat) -> (shown: [PhoneColumnItem], over: [String]) {
        let all = items(keys.column), s = PhoneFrameState.shared
        guard s.column.height > 0 else { PhoneColumnRoom.fitSeen(all, room: -1, top: top, bottom: bottom, end: 0, shown: all.count); return (all, []) }
        let end = s.columnInner.height > 0 ? s.columnInner.maxY : s.column.maxY   // the keys' own region (PhoneOwnColumn bottomEdge)
        let room = (end - s.column.minY) / max(s.scale, 0.01) - top - bottom
        let r = fit(all, room: room)
        PhoneColumnRoom.fitSeen(all, room: room, top: top, bottom: bottom, end: end, shown: r.shown.count)   // served `column_fit` (s14)
        return r
    }

    static func fit(_ all: [PhoneColumnItem], room: CGFloat) -> (shown: [PhoneColumnItem], over: [String]) {
        var used: CGFloat = 0
        for (i, item) in all.enumerated() {
            used += item.leastHeight
            if used > room + 0.5 { return (Array(all[..<i]), all[i...].flatMap(\.ids)) }
        }
        return (all, [])
    }
}

/// One glass cap holding several keys' signs one under another (drawing C3 `kcap`, duo.css `.k.kcap>i{padding:4px 0}`,
/// `.k.kcap>i>u{width:52px;height:44px}`; C2's rocker of up and down is the same cap with its note under it). 52 wide, the circle's
/// radius at its ends; each sign is its own button with its id, act and word read out, 44 tall. The line under the cap is its last key's
/// note (C2's "1 of 23"); the keys' own words are read, not drawn. In the key's column frame, on the column's one axis.
struct PhoneFrameKeyCap: View {
    let keys: [PhoneKey]
    @State private var instance = PhoneFrameState.keyInstance()   // this cap's own boxes in `key_frames`

    /// A cap whose last key carries a note is a ROCKER (C2's up and down over "1 of 23"): a hairline between its cells, as duo.css draws
    /// `.k.rk>i>u+u{box-shadow:inset 0 .5px 0 ...}`. The reply's tools (C3 `kcap`) carry no note and draw none.
    private var rocker: Bool { keys.last?.note != nil }
    @Environment(\.phoneColumnWords) private var columnWords   // the word-drop rule (PhoneColumnLine.swift)

    var body: some View {
        let _ = PhoneBodies.ran(.keycap)   // unit R2.2: this body's runs in the turn
        VStack(spacing: WhooshSpacing.s4) {
            VStack(spacing: 0) {
                ForEach(Array(keys.enumerated()), id: \.element.id) { index, key in
                    Button(action: key.press) {
                        Group {
                            if PhoneSigns.isDrawn(key.symbol) { PhoneDrawnSign(name: key.symbol, size: PhoneMetrics.fieldMic) }   // FL90
                            else { Image(systemName: key.symbol).phoneSign(PhoneSign.columnBox, fit: key.symbol).phoneKeySignPlace() }
                        }
                            .foregroundStyle(key.tone == .accent ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.label))
                            .frame(width: PhoneMetrics.barButton, height: PhoneMetrics.capCell)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(PressStyle())
                    .overlay(alignment: .top) {
                        if rocker && index > 0 { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2) }
                    }
                    .accessibilityLabel(Words.text(key.word))
                    .accessibilityValue(key.note ?? "")
                    .whooshAx(key.id)
                    // each cell's own box for the state row (`key_frames`), as a key's: the fit rule's driven case reads every drawn sign
                    .phoneKeyBox(key.id, instance: instance)
                }
            }
            .padding(.vertical, PhoneMetrics.capPad)
            .whooshGlass(in: RoundedRectangle(cornerRadius: PhoneMetrics.barButton / 2, style: .continuous))
            if columnWords, let note = keys.last?.note { PhoneColumnLine(words: note) }
        }
        .frame(width: PhoneMetrics.columnKeyWidth)
    }
}

/// The cap's drawn sizes (duo.css `.k.kcap`), beside the frame's metrics.
extension PhoneMetrics {
    static let capCell: CGFloat = 44
    static let capPad: CGFloat = 4
}

/// The same cap laid sideways (drawing O4 `.hcap`: 44 tall, radius 22, the foot's glass and shadow, padding 0 6; `.hcap u{width:44px}`, its signs
/// 22, the first in the accent): the upright split's mail half draws the open mail's acts in it, at the right of its top row. Each sign keeps its
/// own button, id, act and word read out (a 44 x 44 target).
struct PhoneFrameKeyCapRow: View {
    let keys: [PhoneKey]

    var body: some View {
        HStack(spacing: 0) {
            ForEach(keys, id: \.id) { key in
                Button(action: key.press) {
                    Group {
                        if PhoneSigns.isDrawn(key.symbol) { PhoneDrawnSign(name: key.symbol, size: PhoneMetrics.capRowSign) }   // FL90
                        else { Image(systemName: key.symbol).phoneSign(PhoneMetrics.capRowSign, fit: key.symbol) }
                    }
                        .foregroundStyle(key.tone == .accent ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.label))
                        .frame(width: PhoneMetrics.capCell, height: PhoneMetrics.capCell)
                        .contentShape(Rectangle())
                }
                .buttonStyle(PressStyle())
                .accessibilityLabel(Words.text(key.word))
                .whooshAx(key.id)
            }
        }
        .padding(.horizontal, PhoneMetrics.capRowPad)
        .phoneKeyGlass(foot: true, in: Capsule())
    }
}

/// The sideways cap's drawn sizes (duo.css `.hcap`, `.hcap svg`), beside the frame's metrics.
extension PhoneMetrics {
    static let capRowSign: CGFloat = 22
    static let capRowPad: CGFloat = 6
}
