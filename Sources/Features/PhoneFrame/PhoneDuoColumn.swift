import SwiftUI

/// Where the closed Duo's keys stand when the system reports its vertical bar (lead's ruling, red 2): the system gives an app no named place in
/// its column (no toolbar placement reaches it; `safeAreaBar(edge:)` lands inside the app's space), so:
/// - `own`: the app keeps the whole space it gets; the keys are drawn in the system's column, below the system's own signs (the accepted drawing);
/// - `foot`: the phone's foot bar, nothing of ours in the system's column.
enum PhoneDuoColumn {
    enum Place: String, Sendable { case own, foot }

    /// THE default of a real launch, in one place. The lead sends the word after his third test; `own` is the accepted drawing until then.
    static let defaultPlace: Place = .own

    /// The input wins in a test copy (PhoneFrameInputs reads it there only); else the default.
    static func place(input: Place?) -> Place { input ?? defaultPlace }
}

extension HorizontalEdge {
    /// The one edge as an `Edge.Set`, for `ignoresSafeArea(.container, edges:)` and `safeAreaPadding` on one layer.
    var phoneEdgeSet: Edge.Set { self == .leading ? .leading : .trailing }
}

/// `own`: the keys in the system's column. A GeometryReader layer over the app: a reader takes the size it is offered and never asks for more,
/// so the layer cannot widen the app under it (red 3.3: an HStack of a spacer as wide as the app plus the keys asked for the app's width plus
/// the keys' width; the app was centred in that wider box, 39 pt to the right, and the keys ran past the screen's edge). The reader alone has
/// `ignoresSafeArea(.container, edges:)` with the reported edge and the top, so its box reaches the screen's edge and top; the keys stand in it
/// against that edge. No inset is read, subtracted or stored, and no number sets the column's width. The first key's top is
/// DUO_COLUMN_KEYS_TOP_PT from the screen's top; each circle's outer side DUO_COLUMN_KEY_TRAIL_PT from the screen's edge, as the system's own
/// keys (duo-probe3). Order: way out, the act, the tools, a gap; the field's key stands at the column's foot in the foot row (PhoneOwnFoot).
struct PhoneOwnColumn: View {
    let keys: PhoneKeySet
    let edge: HorizontalEdge
    /// Two panes (drawing O1): the frame draws no foot, so the field's key stands at the column's own foot, under the others.
    var footKey = false
    /// Unit K3.1: the closed Duo's foot is drawn (PhoneFrame's `footShown`): its right key, the field key, is this layer's (PhoneColumnRowKey.swift).
    var rowKey = false
    /// Where the first key starts: PhoneColumnTop's (the system's block's end, K1.2), or the constant when the system reports none.
    let top: CGFloat
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var epochs = PhoneKeyEpochs()   // a place that went and comes back is a new view (PhoneKeyEpochs)
    @State private var served: CGRect = .zero   // the column box this layer served last (it takes back only its own)

    private var stack: some View {
        let shown = fitting.shown
        let ids = epochs.ids(shown.indices.map { i in "\(i)." + shown[i].place })
        return PhoneColumnStack(trailing: edge == .trailing) {
            ForEach(Array(zip(ids, shown)), id: \.0) { _, item in
                switch item {
                case .key(let key): PhoneFrameKeyButton(key: key, showsWord: true).phoneKeyArrives(key.id, fades: true).transition(PhoneFrameMotion.columnKeyComesOrGoes)
                case .cap(let capped): PhoneFrameKeyCap(keys: capped).phoneKeyArrives(capped.first?.id ?? "cap", fades: true).layoutValue(key: PhoneColumnCap.self, value: true).transition(PhoneFrameMotion.columnKeyComesOrGoes)
                case .gap: Color.clear.frame(width: 0, height: 0).layoutValue(key: PhoneColumnGap.self, value: true)
                }
            }
        }
        // THE KEY SET CHANGES WITHOUT ANIMATION (the lead's ruling of 23 Nov, dev-854566ec6: a leaving key's removal never ended, its copy
        // stayed live at 0.9 under its id): a leaving key goes at once; an arriving key grows and fades in by its own run (PhoneKeyArrival,
        // `fades`), a key that stays swaps its sign and word by its own animation (PhoneFrameKeyButton)
        // a move of the first key's top (PhoneColumnTop, ruling K1.2) keeps its movement: the transaction's mark carries it past the line below
        // (an outer modifier: it runs first), the stack's own key-set changes stay without animation
        .transaction { if let carried = $0[PhoneColumnTopMove.self] { $0.animation = carried } }
        .transaction { $0.animation = $0[DuoLineOpenKeysFade.self] }   // M1: the line's open carries the keys' cross-fade; nil in every other transaction
        // the keys' stack as LAID OUT (global): served `column_stack` beside the room it was given (dev-3bf8f8505: the room read 6, the last
        // key ended where a room of 10 puts it)
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneColumnRoom.laid($0) }
    }

    var body: some View {
        // THE ROOM READ IN THE COLUMN'S OWN BODY (the lead, dev-3bf8f8505: the room served 6 from More's box, the last key laid where 10 puts it):
        // the reads inside the reader's closure alone did not lay the keys out again when More's box came; here they make the column itself
        // follow the room, so the keys are laid out again with it
        let _ = (bottomRoom, topRoom, PhoneBodies.ran(.column))   // unit R2.2: the column's body runs counted on its first statement
        GeometryReader { _ in
            // THE KEYS' REGION, measured on a view that has no content of its own (the lead, 21 Nov, the freeze on the closed Duo's stand-in,
            // 2233 of 2259 samples in this layout): measured on the padded keys, the region grew with the room under the keys whenever they
            // overflowed, and the room is read from the region, so each pass asked for a taller region than the last. A clear view fills what
            // the reader is given, inside its safe areas, whatever the keys ask: the room it gives can never change it.
            Color.clear.allowsHitTesting(false).accessibilityHidden(true)   // over the app: never takes a touch
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setColumnInner($0) }
            // two panes: the field's key at the column's foot, on the column's axis (its own layer, so the keys above keep their places)
            if footKey, let key = keys.fieldKey, PhoneFrameState.shared.keyboardHeight == 0 {   // the keyboard up: the column's keys above it, no foot key under it
                PhoneFrameKeyButton(key: key, showsWord: true)
                    .padding(edge.phoneEdgeSet, PhoneMetrics.columnKeyEdgePad)
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: edge == .trailing ? .bottomTrailing : .bottomLeading)
            }
            // the word-drop rule (PhoneColumnLine.swift): the set with its words when it fits at no gap, else every key without its word
            ViewThatFits(in: .vertical) {
                stack.environment(\.phoneColumnWords, true).onAppear { PhoneFrameState.shared.setColumnWords(true) }
                stack.environment(\.phoneColumnWords, false).onAppear { PhoneFrameState.shared.setColumnWords(false) }
            }
            .onChange(of: fitting.over, initial: true) { _, over in PhoneFrameState.shared.setColumnOverflow(over) }
            .padding(.top, topRoom)
            .padding(.bottom, bottomRoom)   // the next key's `.k{margin-top:10px}`: the last tool's word ends 10 above the field's key or the keyboard
            .padding(edge.phoneEdgeSet, PhoneMetrics.columnKeyEdgePad)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: edge == .trailing ? .topTrailing : .topLeading)
            // a part's card beside the keys (PhoneFrameKeys.columnCard: M8's wheel card), clear of the keys' column, its centre at the wheel's
            // (drawing M8 `.jog` beside the rocker; the lead, 23 Nov: it stood at the column's top), whole inside the region (PhoneColumnCard)
            .overlay {
                let place = PhoneColumnCard.place(fallback: topRoom)   // read here, on the main actor; the layout below is plain arithmetic
                PhoneColumnCardLayout(trailing: edge == .trailing) {
                    PhoneFrameKeys.columnCard?()
                        .padding(edge.phoneEdgeSet, PhoneMetrics.columnKeyEdgePad + PhoneMetrics.columnKeyWidth + WhooshSpacing.s10)   // past the keys' one width (68)
                        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.columnCard = $0 }
                        .onDisappear { PhoneFrameState.shared.columnCard = .zero }
                        .layoutValue(key: PhoneColumnCardPlace.self, value: place)
                }
            }
        }
        // the layer's own box (the app's box and the system's column), for the axis and edge cases
        .padding(edge.phoneEdgeSet, -PhoneMetrics.standInColumn)   // the stand-in's column is a padding, not a safe area: reach it too
        .overlay { rowKeyLayer }   // unit K3.1: the closed Duo's foot right key, hosted here (PhoneColumnRowKey.swift); outside the measured box below
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setColumn($0); served = $0 }
        // no column drawn, no column box (the lead, the real Duo upright: column_w 867, the opened landscape's, kept after the turn)
        // dev-9a7fc0349: a column layer that left cleared the live one's box, the room fell to the bare 10 with More drawn (its own box only)
        .onDisappear { PhoneFrameState.shared.clearColumn(if: served) }
        .ignoresSafeArea(.container, edges: edge.phoneEdgeSet.union(.top))
    }
}

extension View {
    /// A foot row whose drawing sets its bottom from the SCREEN's edge (duo.css `bottom:30px`), not from the safe edge: the bar keeps `height`
    /// above the safe edge, and the row is placed in that box's background, which reaches the screen's bottom (`ignoresSafeArea(.container,
    /// edges: .bottom)`, the foot ground's own way), DuoFootDrop points above it. No inset is read. Raised (the keyboard up), the row stays in the
    /// box: the frame's lift places it.
    func phoneDrawnBottom(height: CGFloat, raised: Bool, drop: CGFloat = PhoneMetrics.duoFootDrop) -> some View {
        Color.clear.frame(height: height).frame(maxWidth: .infinity)
            .background(alignment: .bottom) {
                self.padding(.bottom, raised ? 0 : drop).ignoresSafeArea(.container, edges: raised ? [] : .bottom)
            }
    }
}

/// The opened and closed Duo's drawn foot numbers (iphone-duo-s1/duo.css), beside the frame's metrics.
extension PhoneMetrics {
    static let duoFootDrop: CGFloat = 30           // `.fld.dfld{bottom:30px}`, `.dpl .bar{bottom:30px}`: from the screen's bottom edge
    static let duoFieldRaisedBottom: CGFloat = 8   // `.kbup .fld.dfld{bottom:8px}`: above the keyboard
    static let duoFieldRaisedInner: CGFloat = 8    // `.kbup .fld.dfld{right:8px}`: from the column's side, the keyboard up
    static let paneBarSide: CGFloat = sideAir      // `.dpl .bar{left:16px;right:16px}` (`.dpl .fld.dfld{right:16px}`; E2.1, 28 Nov, was 12)
    static let paneBarHeight: CGFloat = 54         // `.dpl .bar{height:54px}`, `.bb{width:54px;height:54px}`, `.fld{height:54px}`
}

extension PhoneMetrics {
    /// The stand-in's column (a test copy's `--system-column`, or the app's own column beside another app): the frame gives it as a padding
    /// (PhoneFrame.reserved), so the layers that stand in the column reach past the app's box by it. 0 on a device: the system's safe area.
    static var standInColumn: CGFloat { PhoneFrame.reserved(PhoneFrameInputs.launch) }
}

extension PhoneMetrics {
    /// ONE RULE for the column's first key on both Duos, THE CLOSED SCREEN'S (the owner, 21 Nov 10:5x: the closed screen and the opened right half
    /// placed identically, so the system's blurred picture of one fades into the other without a double image; the lead's design: the opened
    /// half IS the closed screen, point for point, anchored at the top trailing corner). The system's own block stands higher on the opened
    /// screen (no camera above its clock); the room between its sign and our first key is left empty there. The closed screen's value, read on
    /// lead-tools/audit/relook5/duo-display1.png (1398 x 2034): the clock 86.7 to 98.3, the sign 109.7 to 141.0, the dots to about 150.7; the first
    /// key at 161 (docs/CONSTANTS.md DUO_COLUMN_KEYS_TOP_PT).
    /// In every arrangement (the opened screen's own block is no longer the rule: DUO_COLUMN_KEYS_TOP_OPEN_PT had the keys 54 higher and one
    /// key more than the closed screen).
    static let columnKeysTopClosed = CGFloat(WhooshConstants.DUO_COLUMN_KEYS_TOP_PT)
    /// The closed Duo's app box (the space the system gives the app beside its column: served `space_w`, `space_h` on the closed device, 21 Nov,
    /// build 5080e2973: 382 x 644). The opened screen's stack half takes this width; its foot stands at this box's foot place measured from the
    /// TOP, so the 9 the opened screen is shorter come off the room under the foot. Awaiting their ledger rows: DUO_CLOSED_APP_W_PT 382,
    /// DUO_CLOSED_APP_H_PT 644.
    static let duoClosedApp = CGSize(width: 382, height: 644)
    /// The foot's drop from the screen's bottom for the arrangement: the drawn 30 on the closed screen; on the opened screen less by what its app
    /// box is shorter than the closed one's, so the field stands at the same place from the top.
    static func duoFootDrop(for context: PhoneFrameContext) -> CGFloat {
        guard context.arrangement == PhoneArrangementRule.twoPanes, context.space.height > 0 else { return duoFootDrop }
        return max(0, duoFootDrop - max(0, duoClosedApp.height - context.space.height))
    }
    /// A key with its word under it (duo.css `.k`): the 52 circle, 4, the 12 line.
    static var columnFootKeyHeight: CGFloat { barButton + WhooshSpacing.s4 + PhoneType.columnWord.lineHeight }
}

/// What the column's room under its keys was computed from, last time (a plain static, never a layout input): served `column_room`
/// [room, the foot's top it read, the keys' region's bottom] and `column_room_from` ("more": More's own box, "row": the foot row's top).
@MainActor
enum PhoneColumnRoom {
    private(set) static var last: (room: Double, footY: Double, edge: Double, from: String) = (0, 0, 0, "")
    /// The keys' stack's laid box (global): its top and its bottom, the last key's bottom line.
    private(set) static var stack: CGRect = .zero
    static func laid(_ box: CGRect) { if stack != box { stack = box } }
    /// The field key's last box at rest, per arrangement and key id (its place does not move between passes): the room's input while its own
    /// box is missing; another screen's field key never stands in.
    private static var feet: [String: CGRect] = [:]
    static func footSeen(_ box: CGRect, place: String) { if feet[place] != box { feet[place] = box } }
    static func lastFoot(place: String) -> CGRect? { feet[place] }
    /// Where the stack put its last key (global, served `column_placed`): the bottom line, and the height the last key was asked for.
    /// Written by the column's Layout, which is not on the main actor (SwiftUI runs it on the main thread): plain numbers, nonisolated.
    nonisolated(unsafe) private(set) static var placedAt: (bottom: Double, lastHeight: Double) = (0, 0)
    nonisolated static func placed(bottom: CGFloat, lastHeight: CGFloat) { placedAt = (Double(bottom), Double(lastHeight)) }
    /// Every input of the room's branch at the last pass (served `column_room_why`).
    static var why = ""
    /// The fit's own inputs and verdict at its last pass (served `column_fit`; the lead, s14: Save late at the first result): every id of the set
    /// it was handed, the room it computed (points; -1: no column box yet, all drawn), the top and bottom rooms, the region's end, items shown.
    private(set) static var fit: [String: Any] = [:]
    static func fitSeen(_ all: [PhoneColumnItem], room: CGFloat, top: CGFloat, bottom: CGFloat, end: CGFloat, shown: Int) {
        fit = ["set": all.flatMap(\.ids), "room": Double(room), "top": Double(top), "bottom": Double(bottom), "end": Double(end), "shown": shown]
    }
    static func note(room: CGFloat, footY: CGFloat, edge: CGFloat, from: String) {
        let now = (Double(room), Double(footY), Double(edge), from)
        if now != last { last = now }
    }
}
