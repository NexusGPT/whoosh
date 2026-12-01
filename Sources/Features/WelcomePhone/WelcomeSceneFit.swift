import SwiftUI

/// A coach step's scene (the stage above the card) on any room the frame gives (the lead's design for short spaces, 23 Nov; no device size here,
/// the room is read from the layout):
/// 1. The scene is a list of PARTS in an order of need (`scenePart(rank)`: rank 1 leaves first). On a room too short it drops WHOLE parts, the
///    least needed first, until what is left fits at full size; only then it scales (WelcomeMetrics.sceneMinScale at the least). A part is never
///    cut nor half drawn; a dropped part is not in the tree (no element, no tap).
/// 2. The part that carries the step's lesson is not marked: it never leaves. Only a scene marked `absentAllowed` (step 5: its card carries it)
///    leaves whole below the least scale, and is then not in the tree either.
/// 3. On the full room the scene stands where drawn (at the stage's top); once it gave anything up it sits directly above the card, the free
///    room above it.
/// 8a's wall fills its room as drawn (`fill`). Nothing ticks: measures and one scale, animated by the step change's own curve.
struct WelcomeSceneFit<Content: View>: View {
    let fill: Bool
    var absentAllowed = false
    /// the lesson cannot fit whole at the least scale even with every droppable part gone: the card's body takes the smallest step (rule 3)
    var onTight: (Bool) -> Void = { _ in }
    @ViewBuilder let content: () -> Content
    /// step 8 (lead, 24 Nov ruling Q7): under the least scale the card's body first takes its smallest step, then the scene leaves whole
    @Environment(\.welcomeSceneLeavesAfterBody) private var leavesAfterBody
    @Environment(\.welcomeSceneBodySmall) private var bodySmall
    @State private var room: CGFloat = 0
    @State private var need: CGFloat = 0
    /// each droppable part's height when last drawn (a dropped part keeps its last height: the full scene's height stays known)
    /// keyed by the step that drew the part and its rank: ONE fit serves every coach step, and a rank names another part on another step
    /// (round 5: step 5's first pass "dropped ['row 3', 'row 2', 'tiles line 2']", parts of steps 3 and 4, and stood 216.3 high in 101.7)
    @State private var parts: [String: WelcomeScenePartInfo] = [:]
    /// the coach step on screen (WelcomeCoachScreen); a part counts only for the step that drew it
    @Environment(\.welcomeSceneStep) private var step
    private var mine: [Int: WelcomeScenePartInfo] {
        Dictionary(parts.values.filter { $0.owner == step }.map { ($0.rank, $0) }, uniquingKeysWith: { $1 })
    }

    var body: some View {
        let own = mine
        let fit = WelcomeSceneFitRule.fit(room: room, need: need, drawnDrop: drawnDrop, parts: own.mapValues(\.height), fill: fill,
                                          absentAllowed: absentAllowed || (leavesAfterBody && bodySmall))
        // the row serves the fit THIS pass draws (the overlay below reads the same `fit`), written in the pass itself: round 6 (builds a3418fc43,
        // 6560c668f) served step 5 "scale 1, shown True" from an `onChange(of: fit)` call made at the last step's room while the screen drew it
        // absent. A plain store into a log no view reads: no state, no new pass, nothing timed.
        let _ = WelcomeSceneLog.drawn(fit, step: step, room: room, need: need, needDrop: drawnDrop, parts: own, fill: fill)
        Color.clear
            .onChange(of: fit.tight, initial: true) { _, t in onTight(t) }
            // the fit as the change callback last saw it: served beside the drawn one as a witness only (`seen_*`), never as the fit
            .onChange(of: fit, initial: true) { _, f in WelcomeSceneLog.seen = f }
            // the step change is the event: the last step's height and drop are not this step's; the new scene is measured whole first
            .onChange(of: step) { _, _ in need = 0; drawnDrop = 0 }
            .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { h in room = h; WelcomeSceneLog.room = h }
            .onGeometryChange(for: CGRect.self, of: { $0.frame(in: .global) }) { r in WelcomeSceneLog.roomBox = r }
            .overlay(alignment: fit.moved ? .bottom : .top) {
                if fit.shown {
                    content()
                        // the height and the drop it was laid out at, read TOGETHER from the layout (round 4, step 5 cut in French: r22 paired the
                        // height with the drop the closure had captured, so a height of one drop could be taken for another's)
                        .modifier(WelcomeSceneNeedProbe())
                        .environment(\.welcomeSceneDrop, fit.drop)
                        .fixedSize(horizontal: false, vertical: !fill)
                        .frame(height: fill ? max(room, 0) : nil, alignment: .top)
                        .onPreferenceChange(WelcomeSceneNeedKey.self) { n in
                            guard n.height > 0 else { return }
                            need = n.height; drawnDrop = n.drop
                            WelcomeSceneLog.need = n.height
                        }
                        .onPreferenceChange(WelcomeScenePartKey.self) { p in parts.merge(p, uniquingKeysWith: { $1 }) }
                        // the boxes as DRAWN (read inside the scale, so the scale is in them), once per layout: the scene's foot and its grounds
                        // and words, served for the check (no scene word outside an opaque ground; the foot 12 above the card; lead, 23 Nov)
                        // the foot carries the step and the drop it was laid out at: the row serves it only for the fit in force (round 6: step 4's
                        // foot 321.5 served under a room ending at 308, a foot of another layout)
                        .onGeometryChange(for: WelcomeSceneFoot.self, of: { [s = step, d = fit.drop] g in WelcomeSceneFoot(y: g.frame(in: .global).maxY, step: s, drop: d) }) { f in WelcomeSceneLog.foot = f }
                        // the boxes read where the view is built from them, in the same update (round 6 round 2, build 23c4ecfa3: step 3's boxes stayed
                        // as first laid out, {'3/0': 23}, while its height and foot were read at drop 2: the change callback missed the drop-2 layout)
                        .backgroundPreferenceValue(WelcomeSceneBoxKey.self) { b in
                            let _ = MainActor.assumeIsolated { WelcomeSceneLog.boxes = b }
                            Color.clear
                        }
                        .scaleEffect(fit.scale, anchor: fit.moved ? .bottom : .top)
                }
            }
            // the scene takes its place for a new fit at once, never sliding from the last step's place (round 2: step 4's foot read at 324.9 and
            // 312.0 on the way to 308, step 8's tag at -5.6 on the way down to its room's top). Round 3 (831090e10: step 8's tag at -17.7 with the
            // card at rest): on the room, where the overlay's alignment places the scene, not inside the scene (a child's place is set by its
            // parent's transaction). The stage's own fade keeps its animation (its transition carries it)
            .transaction(value: fit) { $0.animation = nil }
    }

    /// the drop the measured `need` was drawn at (so the full height is known whatever is dropped now)
    @State private var drawnDrop = 0
}

/// The rule, one place.
enum WelcomeSceneFitRule {
    /// `spare`: the room the last dropped part (and its gap) would take: the free room is always under it, else that part would stay
    struct Fit: Equatable { let drop: Int; let scale: CGFloat; let shown: Bool; let moved: Bool; let full: CGFloat; var spare: CGFloat = 0; var tight = false
        /// the scene's height at this drop, before the scale: what stands in the room (round 3: the row's `need` is the height of the drop it was
        /// laid out at, 475.1 at drop 0, while the screen drew 335.1 at drop 2)
        var height: CGFloat = 0 }

    static func fit(room: CGFloat, need: CGFloat, drawnDrop: Int, parts: [Int: CGFloat], fill: Bool, absentAllowed: Bool) -> Fit {
        guard !fill, room > 0, need > 0 else { return Fit(drop: 0, scale: 1, shown: true, moved: false, full: need, height: need) }
        let gap = WelcomeMetrics.scenePartGap
        // a part reported at 0 (step 3's second tile line while the four stand on one line) takes no room and no gap
        let gone: (Int) -> CGFloat = { d in parts.filter { $0.key <= d && $0.value > 0 }.values.reduce(0) { $0 + $1 + gap } }
        let full = need + gone(drawnDrop)                       // the whole scene's height, every part drawn
        let ranks = parts.keys.sorted()
        var drop = 0
        for r in ranks where full - gone(drop) > room { drop = r }
        let left = full - gone(drop)
        let scale = left > room ? room / left : 1
        let shown = !absentAllowed || scale >= WelcomeMetrics.sceneMinScale
        return Fit(drop: drop, scale: scale, shown: shown, moved: drop > 0 || scale < 1, full: full, spare: drop > 0 ? (parts[drop] ?? 0) + gap : 0,
                   tight: !absentAllowed && scale < WelcomeMetrics.sceneMinScale, height: left)
    }
}

/// The scene's laid-out height with the drop it was laid out at (one value: never a height of one drop beside another drop).
struct WelcomeSceneNeed: Equatable, Sendable { var height: CGFloat = 0; var drop = 0 }

struct WelcomeSceneNeedKey: PreferenceKey {
    static let defaultValue = WelcomeSceneNeed()
    static func reduce(value: inout WelcomeSceneNeed, nextValue: () -> WelcomeSceneNeed) { let n = nextValue(); if n.height > 0 { value = n } }
}

struct WelcomeSceneNeedProbe: ViewModifier {
    @Environment(\.welcomeSceneDrop) private var drop

    func body(content: Content) -> some View {
        content.background { GeometryReader { g in Color.clear.preference(key: WelcomeSceneNeedKey.self, value: WelcomeSceneNeed(height: g.size.height, drop: drop)) } }
    }
}

/// A droppable part of a scene: drawn while its rank is above the scene's drop, its height reported; gone (not in the tree) once dropped.
struct WelcomeScenePartInfo: Equatable, Sendable { let height: CGFloat; let name: String; var owner = 0; var rank = 0 }

struct WelcomeScenePart: ViewModifier {
    let rank: Int
    let name: String
    /// the content leaves the tree once its rank is dropped (false: a view that only reports the part's height, inside a part that leaves)
    var hide = true
    /// the content's height reported for the part (false: a part that only leaves, its height reported by a view inside it)
    var report = true
    /// added to the reported height: the part's own frame around the reporting view (step 3's panel: its padding and its top margin)
    var extra: CGFloat = 0
    /// reports the part as taking no room (step 3's second tile line while the four tiles stand on one line)
    var zero = false
    @Environment(\.welcomeSceneDrop) private var drop
    /// the step whose stage holds this part (set inside each step's stage, so a stage leaving in the step change keeps its own)
    @Environment(\.welcomeSceneOwner) private var owner

    func body(content: Content) -> some View {
        if rank > drop || !hide {
            if report {
                content.background { GeometryReader { g in Color.clear.preference(key: WelcomeScenePartKey.self, value: ["\(owner)/\(rank)": WelcomeScenePartInfo(height: zero ? 0 : g.size.height + extra, name: name, owner: owner, rank: rank)]) } }
            } else {
                content
            }
        }
    }
}

extension View {
    /// Marks a droppable part of a coach scene; rank 1 leaves first. The lesson's part carries no mark.
    func scenePart(_ rank: Int, _ name: String) -> some View { modifier(WelcomeScenePart(rank: rank, name: name)) }
    /// A part whose column gap differs from the scene's: `extra` is that difference (step 5's chips under the devices).
    func scenePart(_ rank: Int, _ name: String, extra: CGFloat) -> some View { modifier(WelcomeScenePart(rank: rank, name: name, extra: extra)) }
    /// A part that leaves whole at its rank; a view inside it reports its height (`sceneReport`).
    func sceneLeaves(_ rank: Int) -> some View { modifier(WelcomeScenePart(rank: rank, name: "", report: false)) }
    /// Reports a part's height from a view inside it, plus the part's own frame around that view.
    func sceneReport(_ rank: Int, _ name: String, extra: CGFloat) -> some View { modifier(WelcomeScenePart(rank: rank, name: name, hide: false, extra: extra)) }
    /// Reports a part that takes no room in this layout.
    func sceneNoRoom(_ rank: Int, _ name: String) -> some View { modifier(WelcomeScenePart(rank: rank, name: name, hide: false, zero: true)) }
    /// A scene's box served on `iphone-welcome.scene`: "ground:<name>" an opaque ground, "word:<name>" a word drawn on the scene.
    func sceneBox(_ name: String) -> some View { modifier(WelcomeSceneBoxed(name: name)) }
}

/// A served box carries the drop it was drawn at: the row serves only the boxes of the fit in force (device run bed0025be served step 3's
/// second tile line, already gone for room, at 443 under a room ending at 394).
/// It also carries the step whose stage drew it (round 6: a box of the step before must never stand for this step's).
struct WelcomeSceneBox: Equatable, Sendable { let rect: CGRect; let drop: Int; var owner = 0 }

/// The scene's foot as laid out, with the step and the drop of that layout.
struct WelcomeSceneFoot: Equatable, Sendable { var y: CGFloat = 0; var step = 0; var drop = 0 }

struct WelcomeSceneBoxed: ViewModifier {
    let name: String
    @Environment(\.welcomeSceneDrop) private var drop
    @Environment(\.welcomeSceneOwner) private var owner

    func body(content: Content) -> some View {
        content.background { GeometryReader { g in Color.clear.preference(key: WelcomeSceneBoxKey.self, value: [name: WelcomeSceneBox(rect: g.frame(in: .global), drop: drop, owner: owner)]) } }
    }
}

struct WelcomeSceneBoxKey: PreferenceKey {
    static let defaultValue: [String: WelcomeSceneBox] = [:]
    static func reduce(value: inout [String: WelcomeSceneBox], nextValue: () -> [String: WelcomeSceneBox]) { value.merge(nextValue(), uniquingKeysWith: { $1 }) }
}

struct WelcomeScenePartKey: PreferenceKey {
    static let defaultValue: [String: WelcomeScenePartInfo] = [:]
    static func reduce(value: inout [String: WelcomeScenePartInfo], nextValue: () -> [String: WelcomeScenePartInfo]) { value.merge(nextValue(), uniquingKeysWith: { $1 }) }
}

private struct WelcomeSceneDropKey: EnvironmentKey { static let defaultValue = 0 }
private struct WelcomeSceneStepKey: EnvironmentKey { static let defaultValue = 0 }
private struct WelcomeSceneOwnerKey: EnvironmentKey { static let defaultValue = 0 }
private struct WelcomeSceneLeavesAfterBodyKey: EnvironmentKey { static let defaultValue = false }
private struct WelcomeSceneBodySmallKey: EnvironmentKey { static let defaultValue = false }

extension EnvironmentValues {
    /// the scene leaves whole under the least scale once the card's body is on its smallest step (step 8, ruling Q7)
    var welcomeSceneLeavesAfterBody: Bool {
        get { self[WelcomeSceneLeavesAfterBodyKey.self] }
        set { self[WelcomeSceneLeavesAfterBodyKey.self] = newValue }
    }
    /// the card's body is on its smallest step (rule 3)
    var welcomeSceneBodySmall: Bool {
        get { self[WelcomeSceneBodySmallKey.self] }
        set { self[WelcomeSceneBodySmallKey.self] = newValue }
    }
    /// the coach step on screen, given to the scene's fit
    var welcomeSceneStep: Int {
        get { self[WelcomeSceneStepKey.self] }
        set { self[WelcomeSceneStepKey.self] = newValue }
    }
    /// the step whose stage a part belongs to, set inside that stage
    var welcomeSceneOwner: Int {
        get { self[WelcomeSceneOwnerKey.self] }
        set { self[WelcomeSceneOwnerKey.self] = newValue }
    }
    /// how many of the scene's droppable parts are dropped (ranks 1 to this)
    var welcomeSceneDrop: Int {
        get { self[WelcomeSceneDropKey.self] }
        set { self[WelcomeSceneDropKey.self] = newValue }
    }
}

/// The last measures, served on `iphone-welcome.scene` (the check reads the room, the scene's drawn height, what it dropped and where it stands).
@MainActor enum WelcomeSceneLog {
    /// the room as last laid out (a witness: the fit's own room is `fitRoom`)
    static var room: CGFloat = 0
    /// the last height reported by the scene's layout (a witness: the fit's own height is `fitNeed`)
    static var need: CGFloat = 0
    /// the fit the last pass DREW, with the step, room, height and parts it was taken from (written in WelcomeSceneFit's body)
    static var fit = WelcomeSceneFitRule.Fit(drop: 0, scale: 1, shown: true, moved: false, full: 0)
    static var step = 0
    static var fitRoom: CGFloat = 0
    static var fitNeed: CGFloat = 0
    static var fitNeedDrop = 0
    /// the scene fills its room by its own rule (step 9's wall): its height is the room's
    static var fill = false
    /// the coach card's height eases in flight (WelcomeCoachCard.settle counts each ease and its end): the room and the scene on it still move
    static var cardMoves = 0
    static var parts: [Int: WelcomeScenePartInfo] = [:]
    /// the fit as `onChange(of: fit)` last saw it (round 6's served fit): a witness for the lead's probe, never served as the fit
    static var seen = WelcomeSceneFitRule.Fit(drop: 0, scale: 1, shown: true, moved: false, full: 0)
    /// the scene's foot as drawn, the card's top, the grounds and words of the scene (window points; WelcomeSceneFit, WelcomeCoachScreen)
    static var foot = WelcomeSceneFoot()
    static var cardTop: CGFloat = 0
    static var boxes: [String: WelcomeSceneBox] = [:]
    static var roomBox: CGRect = .zero
    static func drawn(_ f: WelcomeSceneFitRule.Fit, step s: Int, room r: CGFloat, need n: CGFloat, needDrop nd: Int, parts p: [Int: WelcomeScenePartInfo], fill fl: Bool) {
        fit = f; step = s; fitRoom = r; fitNeed = n; fitNeedDrop = nd; parts = p; fill = fl
    }
    /// the parts the drawn fit dropped, least needed first
    static var dropped: [String] { parts.filter { $0.key <= fit.drop }.sorted { $0.key < $1.key }.map(\.value.name) }
    /// the foot, only when it was laid out at the fit in force and the scene is drawn (an absent scene has no foot)
    static var footInForce: Bool { fit.shown && foot.step == step && foot.drop == fit.drop }
    /// a box counts only when the scene is drawn, the step on screen drew it, at the drop in force
    private static func list(_ kind: String) -> [ControlRow] {
        guard fit.shown else { return [] }
        return boxes.filter { $0.key.hasPrefix(kind + ":") && $0.value.drop == fit.drop && $0.value.owner == step }.sorted { $0.key < $1.key }.map { k, b in
            let r = b.rect
            return ["name": String(k.dropFirst(kind.count + 1)), "x": Double(r.minX), "y": Double(r.minY), "w": Double(r.width), "h": Double(r.height)] as ControlRow
        }
    }
    /// what the box log holds, counted by "step/drop" (a witness for the lead's probe: why a step serves no box)
    private static var held: [String: Int] {
        Dictionary(boxes.values.map { ("\($0.owner)/\($0.drop)", 1) }, uniquingKeysWith: +)
    }
    static var row: ControlRow {
        let bottom: Any = footInForce ? Double(foot.y) : NSNull()
        let clear: Any = footInForce ? Double(cardTop - foot.y) : NSNull()
        return ["ax": "iphone-welcome.scene", "step": step, "room": Double(fitRoom), "need": Double(fitNeed), "need_drop": fitNeedDrop, "fill": fill, "drawn_h": Double(fit.height), "card_moving": cardMoves > 0, "full": Double(fit.full), "drop": fit.drop,
         "scale": Double(fit.scale), "shown": fit.shown, "moved": fit.moved, "spare": Double(fit.spare), "dropped": dropped,
         "under_min": fit.shown && fit.scale < WelcomeMetrics.sceneMinScale, "body_small": fit.tight,
         "bottom": bottom, "card_top": Double(cardTop), "clear": clear, "clear_min": Double(WelcomeMetrics.sceneClear),
         "foot_in_force": footInForce, "foot_step": foot.step, "foot_drop": foot.drop, "foot_y": Double(foot.y),
         "room_now": Double(room), "need_now": Double(need),
         "seen_drop": seen.drop, "seen_scale": Double(seen.scale), "seen_shown": seen.shown, "seen_full": Double(seen.full),
         "boxes_held": held,
         "grounds": list("ground"), "words": list("word"),
         "room_top": Double(roomBox.minY), "room_bottom": Double(roomBox.maxY),
         // the stage's clip: the room and the stage's own top margin above it (WelcomeCoachScreen `.padding(.top, WhooshSpacing.s16).clipped()`),
         // where the sample tag stands by design (its `top:10px` over the stage)
         "clip_top": Double(roomBox.minY - WhooshSpacing.s16)]
    }
}
