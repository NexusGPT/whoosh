import SwiftUI

extension View {
    /// A key's own box for the state row (`key_frames`) and the kept Send box: a clear reader of the key's size, whose IDENTITY carries what
    /// can move the key on the screen without moving it in its own container (PhoneFrameState.placeKey: the arrangement, the space, the scale,
    /// the column's place, the keyboard). The lead, wave-w10 and hinge-x18 on 1fce27de8: after the Duo closed, the column's Send and Back
    /// still served the opened Duo's boxes (the Send key past the closed screen's edge): a geometry change in the key's own space never fired again.
    /// A new identity reports its first value at once; its place on the screen is read again on every change after.
    func phoneKeyBox(_ id: String, instance: Int = 0) -> some View {
        modifier(PhoneKeyBoxReporter(id: id, instance: instance))
    }
}

/// THE BOX AT REST (the lead's decision of 22 Nov, local57/local58: a key's held box was 68 x 0.9 = 61.2 wide, 3.4 off its place: reported once,
/// at its arrival's first scaled frame, PHONE_KEY_ARRIVE_SCALE, and never at rest). UNIT K1 (the lead's order of 29 Nov; the owner's reply open:
/// setKeyFrame 46 and setSignFrame 46 in one turn; `mail-move` 50 to 89 reports in one Cancel): THE DOOR HEARS A KEY AT ITS START AND AT ITS
/// REST ONLY. Every box the reader sees goes to the plain store (PhoneKeyLive: the taps' box, no door call, nothing observed); the door is told
/// the reader identity's first box, with the sign's box measured on the same read (its anchor). A movement (any box after the first) starts
/// ONE rest task (change A: no state write per frame): it sleeps the push's time, reads the store's stamp, sleeps again while boxes still come,
/// then makes the reader anew (`rested`), whose first box is the rest report.
private struct PhoneKeyBoxReporter: ViewModifier {
    let id: String
    let instance: Int
    @State private var rested = 0   // bumped once a movement has ended: the reader's identity, so it reports its box at rest
    @State private var moving = false   // a movement under way: its one rest task runs (set at its start, cleared at its rest)

    func body(content: Content) -> some View {
        let k = PhoneFrameState.shared.scale   // the space's own scale (a test space larger than the device): global points per layout point
        let token = PhoneFrameState.shared.placeKey + "|\(rested)|" + id
        return content
            .backgroundPreferenceValue(PhoneKeySignAnchor.self) { sign in
                Color.clear
                    // THE LAYOUT BOX, FINAL BY CONSTRUCTION (the lead, dev-ed28b5cac: a 0.9 arrival box reported 0.006 ms after the rest box won):
                    // the key's own laid-out size (never touched by a scale effect) about its drawn centre; the sign's drawn box on the same read
                    .onGeometryChange(for: PhoneKeyBoxes.self) { p in PhoneKeyBoxes(key: PhoneKeyBoxReporter.layoutBox(p, scale: k), sign: sign.map { PhoneKeyBoxReporter.global($0, in: p) }) } action: { b in
                        PhoneKeyLive.kept(id, b.key, instance: instance)   // every box: the taps' box and the rest task's stamp
                        let said = PhoneKeyLive.tell(token, id: id, instance: instance, box: b.key, sign: b.sign); if said.fresh || said.door { PhoneKeyTrace.read(id, b.key, instance: instance, rest: rested, told: said.door) }   // CD1b; CD1e: a told later box too
                        if said.door {
                            PhoneKeyTrace.reported(id, b.key, instance: instance, rest: rested)
                            PhoneFrameState.shared.setKeyFrame(id, b.key, instance: instance, sign: b.sign)
                        }
                        if !said.fresh || rested == 0, !moving { moving = true }   // the arrival, or a box after the first (a movement): its one rest task
                    }
                    // the key's id too (the lead, 23 Nov, the thread's first picture: More's place kept its view from the inbox's Compose, its id
                    // changed and its box did not move, so no report came under the new id and the column's room fell back for Snooze)
                    .id(PhoneFrameState.shared.placeKey + "|\(rested)|" + id)
                    .allowsHitTesting(false).accessibilityHidden(true)
            }
            .preference(key: PhoneKeySignAnchor.self, value: nil)   // RD1a: the sign's anchor stops at its key's reader; it never reaches the stack
            .onDisappear { PhoneKeyLive.gone(id, instance: instance); PhoneFrameState.shared.setKeyFrame(id, nil, instance: instance) }
            .task(id: id) { PhoneKeyTrace.arrived(id); if !moving { moving = true } }   // CD1: an id's coming (a kept place's new key) has its rest too
            // ONE rest task per movement: the push's time after the store's last box, the reader made anew reports the box at rest
            .task(id: moving) {
                guard moving else { return }; PhoneKeyTrace.movingWrites &+= 1   // RD1a: one per `moving` write (the task starts once per write)
                var waits = 0; repeat { try? await Task.sleep(for: .seconds(PhoneFrameMotion.pushSeconds)); waits += 1; PhoneKeyLive.waiting(id, instance, waits) } while !Task.isCancelled && waits < PhoneKeyLive.restWaitsMax && !PhoneKeyLive.still(id, instance: instance, for: PhoneFrameMotion.pushSeconds)   // CD1c: bounded
                if !Task.isCancelled { rested &+= 1; moving = false; PhoneKeyTrace.rested(id) }; PhoneKeyLive.waiting(id, instance, 0)
            }
    }

    /// The key's layout box in global points: its laid-out size (times the space's scale) about its drawn centre.
    nonisolated static func layoutBox(_ p: GeometryProxy, scale k: CGFloat) -> CGRect {
        let g = p.frame(in: .global)
        let w = p.size.width * k, h = p.size.height * k
        return CGRect(x: g.midX - w / 2, y: g.midY - h / 2, width: w, height: h)
    }

    /// The sign's drawn box (its anchor in the key's reader) in global points.
    nonisolated static func global(_ a: Anchor<CGRect>, in p: GeometryProxy) -> CGRect {
        p[a].offsetBy(dx: p.frame(in: .global).minX, dy: p.frame(in: .global).minY)
    }
}

/// The key's box and its sign's box, read together (one geometry read, one report).
struct PhoneKeyBoxes: Equatable { let key: CGRect; let sign: CGRect? }

/// UNIT K1: THE PLAIN STORE. Every box a key's (or a field sign's) reader sees, with the moment it came: the taps read it (PhoneFootBand,
/// PhoneTouchRecord), the rest task reads its stamp. Plain statics: no door call, nothing observed, no view runs for a write.
@MainActor
enum PhoneKeyLive {
    private static var boxes: [String: [Int: (box: CGRect, at: CFAbsoluteTime, arrangement: String, seq: Int)]] = [:]
    private static var told: [String: [Int: (token: String, box: CGRect, sign: CGRect?)]] = [:]
    private static var seq = 0; private static var faded: Set<String> = []; private static var waits: [String: [Int: Int]] = [:]; static let restWaitsMax = WhooshConstants.PHONE_KEY_REST_WAITS_MAX   // CD1c: a rest waits at most that many push times (the ledger); the wait in course per drawing
    /// Change B: the boxes kept per id since the last read (served `key_live_boxes`).
    private static var counts: [String: Int] = [:]

    static func kept(_ id: String, _ box: CGRect, instance: Int) {
        seq &+= 1
        boxes[id, default: [:]][instance] = (box, CFAbsoluteTimeGetCurrent(), PhoneFrameState.shared.context.arrangement, seq)
        counts[id, default: 0] &+= 1
    }
    static func gone(_ id: String, instance: Int) { boxes[id]?[instance] = nil; told[id]?[instance] = nil }
    /// `fresh`: this box is the reader identity's first. `door`: the door is told it (a first box, unless it and its sign's box equal the last told).
    static func tell(_ token: String, id: String, instance: Int, box: CGRect, sign: CGRect?) -> (fresh: Bool, door: Bool) {
        let t = told[id]?[instance]; if let t, t.token == token, t.box != box, faded.contains(id + "|\(instance)") { told[id, default: [:]][instance] = (token, box, sign); if DuoLineOpenStack.keysFade == nil { faded.remove(id + "|\(instance)") }; return (false, true) }   // CD1e, CD1f: every differing box of a drawing marked in the fade is told; the mark ends with the first one told after the fade
        guard t?.token != token else { return (false, false) }
        told[id, default: [:]][instance] = (token, box, sign); if DuoLineOpenStack.keysFade != nil { faded.insert(id + "|\(instance)") } else { faded.remove(id + "|\(instance)") }   // CD1e: a first box read in the line open's fade
        return (true, !(t.map { $0.box == box && $0.sign == sign } ?? false))
    }
    /// No box came for `s` seconds (or the drawing is gone): the movement has ended.
    static func still(_ id: String, instance: Int, for s: Double) -> Bool { boxes[id]?[instance].map { CFAbsoluteTimeGetCurrent() - $0.at >= s } ?? true }
    /// The drawings of `id` now, in this arrangement, the last kept last.
    static func drawn(_ id: String) -> [CGRect] {
        let a = PhoneFrameState.shared.context.arrangement
        return (boxes[id] ?? [:]).values.filter { $0.arrangement == a }.sorted { $0.seq < $1.seq }.map(\.box)
    }
    static func box(_ id: String) -> CGRect? { drawn(id).last }; static func rows(_ id: String) -> [[Double]] { (boxes[id] ?? [:]).sorted { $0.value.seq < $1.value.seq }.map { e in [Double(e.key), Double(e.value.box.minX), Double(e.value.box.minY), Double(e.value.box.width), Double(e.value.box.height), Double(e.value.seq), CFAbsoluteTimeGetCurrent() - e.value.at, e.value.arrangement == PhoneFrameState.shared.context.arrangement ? 1 : 0, Double(waits[id]?[e.key] ?? -1)] } }; static func waiting(_ id: String, _ instance: Int, _ n: Int) { guard PhoneSideStandIn.testCopy else { return }; waits[id, default: [:]][instance] = n }   // CD1b: every drawing in the store, served `key_live_drawn`
    /// The boxes kept per id since the last read, then back to zero.
    static func taken(_ ids: [String]) -> [Int] { let r = ids.map { counts[$0] ?? 0 }; for i in ids { counts[i] = 0 }; return r }
}
