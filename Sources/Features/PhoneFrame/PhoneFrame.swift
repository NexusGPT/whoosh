import SwiftUI

/// The iPhone's frame (docs/IPHONE-CONTRACT.md section 1, "The frame"): it wraps the whole root once (PhoneRegistry.setFrame), lays the app in
/// the space it gets, and places the screen on top's keys. The phone: the foot bar (bar content at the bottom). The closed Duo, where the system
/// reports its vertical bar: placement `own` (the keys in the system's column, the app keeps its whole space) or `foot` (the phone's foot bar),
/// PhoneDuoColumn. It opens no NavigationStack (section 0): the root's stack is `content`.
///
/// The space is the size the inner reader is given (`proxy.size`, read only: no inset is read, subtracted or stored, docs/lanes/duo-skill-read.md
/// statement 7). In a test copy the rig's `--layout-space` sets the box (drawn top-leading, scaled down only if the device is smaller), and
/// `--system-column` puts a real safe-area inset at the given edge inside it, so the space is what the app keeps beside a system column.
struct PhoneFrame: View {
    let content: AnyView
    private let inputs = PhoneFrameInputs.launch
    private let m = AppModel.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    /// The size given with no keyboard: a test space keeps its scale while the keyboard is up (the lead's reading of local18: the whole Duo
    /// picture shrank to 0.827 under the phone's keyboard and the column's cases read another scale; no device scales).
    @State private var restGiven: CGSize = .zero

    var body: some View {
        #if os(iOS)
        let _ = PhoneActLog.markBody()   // unit P1.1: the frame's first body (the start line's body=); one Int test after it
        #endif
        PhoneSystemEdge { system in
            GeometryReader { outer in
                let given = outer.size
                let box = PhoneFrameState.shared.liveSpace ?? inputs.space ?? given, footUnder = PhoneFootKeyboard.under(laid: outer.safeAreaInsets.bottom)   // SC2g, F6: the foot's keyboard (the one inset read, a yes or no); a live test space first (PhoneLayoutVerb)
                // a TEST SPACE only (the lead, 21 Nov: on a real device the rule kept a scale of 0.585 and 0.638 after a send; no device scales)
                let testSpace = PhoneFrameState.shared.liveSpace != nil || inputs.space != nil
                let steady = testSpace && PhoneFrameState.shared.keyboardHeight > 0 && restGiven.height > 0 ? restGiven : given
                let scale = Self.scale(space: box, given: steady)
                GeometryReader { geo in
                    let ctx = context(space: geo.size, system: system)
                    framed(ctx, footUnder: footUnder)
                        .onAppear { report(ctx, geo.frame(in: .global).origin, scale, system) }
                        .onChange(of: ctx) { _, now in PhoneBodies.frameValue(); report(now, geo.frame(in: .global).origin, scale, system) }   // S13.2: frame_values
                        .onChange(of: geo.frame(in: .global).origin) { _, now in report(ctx, now, scale, system) }
                        // the SERVED scale follows the drawn one (the lead, 26 Nov, device s281 on ec47939e9: after the keyboard's fall the box grew
                        // back from 405 to 635 with no change of arrangement or origin, and the state kept 0.6 where the drawn scale was 0.94;
                        // the opened Duo's halves case then divided the panes by it). A test space only: a device's scale is always 1.
                        .onChange(of: scale) { _, now in report(ctx, geo.frame(in: .global).origin, now, system) }
                }
                // the stand-in's column (a test copy only; 0 on a device, where the system's own safe area does it): a PADDING, so the app is
                // PROPOSED the narrower box as the device's safe area proposes it (DU3, lead 21 Nov: an added safe area left the stack's pushed
                // page at the whole rig space and the list was cut at the column); the layers that stand in the column reach it (standInColumn)
                .padding((inputs.barEdge ?? inputs.outerEdge ?? .trailing).phoneEdgeSet, Self.reserved(inputs))   // the outer edge stands in for the half's column (DuoSplitAppEdge)
                .frame(width: box.width, height: box.height)
                .scaleEffect(scale, anchor: .topLeading)
                .frame(width: given.width, height: given.height, alignment: .topLeading)
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneGivenBox.box = $0 }   // the box the device gives (its safe-area top), served
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { _ in PhoneSystemBlock.pass() }   // the system's block read again (K1.1)
                .onChange(of: given, initial: true) { _, now in
                    // the larger rest size: a write can come between the box's shrink and the keyboard's notice
                    if testSpace, PhoneFrameState.shared.keyboardHeight == 0, now.height >= restGiven.height { restGiven = now }
                }
                // the frame's outer box stands on the page's ground too: past a scaled box (a rig space larger than the device) the screen is
                // the page's ground, never the window's
                .background { PhoneFrameGrounds.ground(for: PhoneFrameKeys.topSurface).color.ignoresSafeArea(.container, edges: .all) }
            }
        }
        // the whole screen's box, its home area included (no inset read: a clear layer reaching every edge), for the state row's
        // `screen_bottom`: a foot is judged from the SCREEN's bottom edge as the drawings place it (looks.css `.bar{bottom:42px}`)
        // THE KEYBOARD'S REGION TOO (the lead, upright-u3 on the real Duo at half fold: with the reply's keyboard up this box shrank to a screen
        // wider than high, so the fold's axis read from it (DuoFoldInputs.foldAxis) turned to the book's, and the stack took half the width)
        .background { Color.clear.ignoresSafeArea(.all, edges: .all)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setSafeBox($0) } }
            .background { Color.clear.ignoresSafeArea(.all, edges: .all)
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { _ in PhoneSystemBlock.pass() } }   // K1.1: the block read in layout
            .background { PhoneScenePhaseWatch() }   // ST2 (P2): the scene's phase watched by its own leaf (PhoneScenePhaseWatch.swift), never by this body: no round per phase
    }

    /// The room kept at the column's edge in a test copy: the rig's system column for its bar edge; beside another app (the outer edge, M9) the
    /// column is the app's OWN, so its drawn width is kept even when no system column is given (the 16:2x run: DSA-1.app-beside, the keys over
    /// the app with RIG_SYSTEM_COLUMN unset).
    /// A bar edge with NO system column (a test copy's input no device has; the lead's closed-Duo picture run of 20 Nov) keeps the drawn
    /// column's width (DUO_COLUMN_PT) free beside the app: the keys never stand over the list or the field.
    static func reserved(_ inputs: PhoneFrameInputs) -> CGFloat {
        if inputs.barEdge != nil { return inputs.systemColumn > 0 ? inputs.systemColumn : PhoneMetrics.columnWidth }
        return inputs.outerEdge == nil ? 0 : max(inputs.systemColumn, PhoneMetrics.columnWidth)
    }

    /// Two panes: how far the stack's half starts from the app box's leading side (app points), so the frame's foot and its opaque ground stand
    /// in that half only, as on the closed screen; 0 in every other arrangement.
    private func footLead(_ ctx: PhoneFrameContext) -> CGFloat {
        let s = PhoneFrameState.shared
        guard ctx.arrangement == PhoneArrangementRule.twoPanes, s.stackBox.width > 0, s.content.width > 0 else { return 0 }
        return max(0, (s.content.width - s.stackBox.width) / max(s.scale, 0.01))
    }

    /// Below 1 only when a rig space is larger than the device it runs on; never above 1.
    static func scale(space: CGSize, given: CGSize) -> CGFloat {
        guard space.width > 0, space.height > 0, given.width > 0, given.height > 0 else { return 1 }
        return min(1, given.width / space.width, given.height / space.height)
    }

    private func context(space: CGSize, system: HorizontalEdge?) -> PhoneFrameContext {
        let arrangement = PhoneArrangementRule.drawn(for: space)   // the root's pick (a half fold outranks the size rule's word)
        // the upright split (O4) draws no side column: its keys stand in its top row and the list half's foot. A reported system column stays the
        // system's (the app is kept clear of it), but no part puts its keys there (16:2x: the frame drew its keys' column over the split). The half
        // fold neither (M6, M7 draw no column keys): `.foot`, and its panesDrawFeet is true, so the frame draws no keys at all there
        let place: PhoneDuoColumn.Place = arrangement == PhoneArrangementRule.uprightSplit || arrangement == PhoneArrangementRule.halfFold ? .foot
            : PhoneDuoColumn.place(input: inputs.duoColumn)
        return PhoneFrameContext(space: space, arrangement: arrangement,
                          columnEdge: DuoSplitAppEdge.resolve(system: system, barInput: inputs.barEdge, outer: inputs.outerEdge, arrangement: arrangement),
                          columnPlace: place,
                          foldBand: inputs.foldBand, pose: inputs.pose, outerEdge: inputs.outerEdge)
    }

    /// The app keeps the whole space in every placement (red 2: never laid beside a second column), and stays in it: with an edge reported, the
    /// app is masked to its own box at that edge, so nothing of it (a tab strip's scroll, a list) is drawn under the system's column (red 3.5);
    /// the mask reaches every other edge, so grounds that fill the top and the bottom still do. Behind the frame, the ground the screen on top
    /// draws (PhoneFrameGrounds: grey beside Mailboxes, white beside the inbox) fills what the mask leaves under the system's column (red 4,
    /// fault 1: one paper ground for every screen showed a white column beside grey Mailboxes). `own` adds the keys' layer over the app; the
    /// foot is bar content at the bottom, on its ground (F5).
    /// The modifiers are always attached (an empty layer or foot when the screen has no keys), so the app keeps its identity.
    private func framed(_ ctx: PhoneFrameContext, footUnder: Bool) -> some View {
        let footOf = PhoneFrameKeys.footSurface   // the stack's top, never the last pane's word; under a cover not yet over the foot: the screen under it
        let keys = PhoneFrameKeys.keys(for: footOf)
        let footGround = PhoneFrameGrounds.ground(for: footOf)   // the foot's ground: the screen whose keys it holds
        let own = keys == nil || ctx.columnPlace != .own || PhonePanes.readerEmpty() ? nil : ctx.columnEdge   // no column beside an empty reader (R2)
        let kept = Edge.Set.all.subtracting(ctx.columnEdge?.phoneEdgeSet ?? [])
        let ground = PhoneFrameGrounds.ground(for: PhoneFrameKeys.topSurface)
        let footShown = keys.map { k in !PhoneArrangementRule.panesDrawFeet(ctx.arrangement, top: PhoneRouter.shared.nav.top) && (own != nil || k.drawsFoot) } ?? false && !PhoneFrameFeature.listPaneDrawsFoot(of: footOf, ctx)
        let why = "own \(own != nil) keys \(keys != nil) surface \(footOf) mode \(ctx.columnPlace)"   // the inputs, for the layers' trace
        if PhoneKeyboardWatch.pass { let _ = PhoneFrameState.shared.keyboardTop }   // off: see PhoneKeyboardWatch (one more pass per keyboard change)
        return content
            .environment(\.phoneFrame, ctx)
            // look S1 (brand.css `.s1 .tg.on{background:var(--accent)}` wins over kit.css's green): every switch on the phone is on in the accent,
            // set ONCE here at the root through the Mac's token; no part sets a switch tint of its own (framelook FL12)
            .tint(WhooshPalette.accent)
            .phoneKeyboardWatch()   // the keyboard's top for the state row (`keyboard_top`, PhoneKeyboardWatch.swift)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setContent($0) }
            .onAppear { PhoneTouchRecord.install() }   // unit K3.4: the window's touch watch, at the launch (it never takes a touch)
            .mask { Rectangle().ignoresSafeArea(.container, edges: kept) }
            .background { ground.color.ignoresSafeArea(.container, edges: .all) }
            .onChange(of: own != nil) { _, on in PhoneFrameLayerTrace.note("column", on ? "shown" : "hidden", why) }
            .onChange(of: footShown) { _, on in PhoneFrameLayerTrace.note("foot", on ? "shown" : "hidden", why) }
            .phoneFootBarPlacement {
                // THE BAR IS NEVER EMPTY (dev-9a7fc0349, the save sheet: with the key set nil a field still stood at 310, its own body no longer
                // updated): a base of no height stays under the foot, so the bar's host keeps a live content and lets the foot go
                VStack(spacing: 0) {
                Color.clear.frame(height: 0).onGeometryChange(for: CGFloat.self) { $0.size.height } action: { PhoneFrameLayerTrace.base($0) }
                // no field, no phone foot: never a lone key over the screen's own field; two panes: no foot across, each pane draws its own
                // (PhoneFramePaneFoot, drawing O1)
                if let keys, footShown {
                    Group {
                        if let own { PhoneOwnFoot(keys: keys, edge: own).environment(\.phoneFootKeyboard, footUnder) } else { PhoneFootBar(keys: keys) }
                    }
                    // the reply's card moving: the card stands in the field's place, on the phone AND the Duo's own foot (the lead, motion-q10 of
                    // 1fce27de8: on the closed Duo the reply's tools line stood on the unmoved mail before the card showed): the tools come with the
                    // card at its rest. It stays drawn until the card's DRAWN top reaches the foot's top (coverCoversFoot; the lead, motion-q11
                    // and q12: the field and More went at the press, the strip empty for thirteen pictures before the card showed: the card's
                    // appearance came long before its ground stood over the foot)
                    .opacity(PhoneFrameState.shared.coverClosing || (PhoneFrameState.shared.coverMoving && PhoneFrameState.shared.footHanded) ? 0 : 1)
                    // the page's own ground, opaque under the bar; two panes: the bar's own box ends at the closed place (PhoneOwnFoot), the ground
                    // with it (join34's pair: 590 closed, 599 opened with a padding on top of it; the 579 read before was the list pane's ground)
                    .background(alignment: .bottom) { PhoneFootGround(ground: footGround.color, column: own) }   // the ground of the screen whose keys it holds
                    .padding(.leading, footLead(ctx)).modifier(DuoFootLead())   // two panes: the foot and its ground in the stack's half only (the closed screen's foot); D1a: and the drag's shift
                    // root round 16v, the kind 1 instrument: the foot bar's height for the word it is drawn for (test copy only, inside traceFoot)
                    .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { PhoneStackPace.shared.traceFoot(m.surface, $0) }
                    .onAppear { PhoneFrameLayerTrace.note("foot", "appear", why) }.onDisappear { PhoneFrameLayerTrace.note("foot", "disappear", why) }
                }
                }
                .transaction(value: footShown) { $0.animation = nil }
            }
            .overlay(alignment: .bottom) { if own != nil, let keys, footShown { PhoneFootBand(keys: keys) } }   // E1.5, E1.6: the band under the bar's box takes the foot's touches at rest; it asks whether it stands in its own body (PhoneFootBand.swift)
            // two panes: More at the column's own foot. ABOVE THE FOOT'S BAR (s18: the bar cut the third key; C4: the column beside the foot)
            // A WHOLE LAYER COMES AND GOES AT ONCE (the lead, dev-9a7fc0349: a column that left kept its keys live and publishing): no animation
            // carries a layer's presence, so a layer that left is out of the tree; a single key of one screen still fades with its scale
            .overlay { Group { if let own, let keys { PhoneOwnColumn(keys: keys, edge: own, footKey: PhoneArrangementRule.panesDrawFeet(ctx.arrangement, top: PhoneRouter.shared.nav.top),
                                                                   rowKey: footShown,   // K3.1: the foot's right key
                                                                   top: PhoneColumnTop.shared.top)   // under the system's block (K1.2, PhoneColumnTop)
                    .environment(\.phonePane, PhonePanes.shared.boxes.isEmpty ? nil : PhonePanes.pane(of: footOf))   // the column's acts name the pane of the screen whose keys they are
                    .onAppear { PhoneFrameLayerTrace.note("column", "appear", why) }.onDisappear { PhoneFrameLayerTrace.note("column", "disappear", why) } } }
                .transaction(value: own != nil) { $0.animation = nil } }
            .animation(reduceMotion ? nil : PhoneFrameMotion.swap, value: own)
            .onChange(of: footOf, initial: true) { _, now in PhoneFootTrace.note(now); PhoneSwipeTrace.owner(now) }   // the bar's owner, each change with its time (test copy only)
            .onChange(of: PhoneFrameState.shared.coverClosing || (PhoneFrameState.shared.coverMoving && PhoneFrameState.shared.footHanded)) { _, hidden in
                PhoneFootTrace.event(hidden ? "foot-hidden" : "foot-shown") }
            // the one undo capsule over the app's own box (no panes); the act's pane is frozen when the note appears
            .overlay { PhoneUndoHost(pane: nil) }
            .overlay { PhoneFrameDimLayer() }   // the one dim's part outside the screen's own box, over the column too (PhoneFrameDim.swift)
            .onChange(of: PhoneRegistry.undoSource?.undoNote) { _, note in PhonePanes.shared.holdUndo(note != nil) }
    }

    private func report(_ ctx: PhoneFrameContext, _ origin: CGPoint, _ scale: CGFloat, _ system: HorizontalEdge?) {
        PhoneFrameState.shared.update(ctx, origin: origin, scale: scale, systemEdge: system)
    }
}

/// The system's vertical bar edge, read from the environment where the SDK has it (`toolbarVerticalEdge`, iOS 27.1); nil elsewhere, and on the
/// Mac, where the system never places one. Read, handed down, never stored.
struct PhoneSystemEdge<Content: View>: View {
    @ViewBuilder let content: (HorizontalEdge?) -> Content

    var body: some View {
        #if os(iOS)
        if #available(iOS 27.1, *) { PhoneSystemEdgeReader(content: content) } else { content(nil) }
        #else
        content(nil)
        #endif
    }
}

#if os(iOS)
@available(iOS 27.1, *)
private struct PhoneSystemEdgeReader<Content: View>: View {
    @Environment(\.toolbarVerticalEdge) private var edge
    let content: (HorizontalEdge?) -> Content

    var body: some View { content(edge) }
}
#endif
