import Foundation

/// The frame's own clock of an act and of the reply's opening (the lead, 22 Nov: 200 to 400 ms of a busy main thread at a send; the card's
/// rise unseen on the film of c9fd49eb4). Plain statics for the state row, never a layout input and never observed.
/// - an act: the press of a frame key (PhoneKey.press) or a part's own Send (PhoneFrameState.pressed): how long the act itself ran on the
///   main thread (`last_press_act_ms`, -1 when the frame did not run it) and when the main thread turned next (`last_press_turn_ms`);
/// - the opening: from that press, the card's first picture, its top past half its travel, its rest, and how many distinct tops it was drawn at.
@MainActor
enum PhoneActClock {
    private(set) static var lastId = ""
    private(set) static var at: Date?
    private(set) static var actMs: Double = 0
    private(set) static var turnMs: Double = 0

    /// A frame key's act, timed.
    static func run(_ id: String, _ act: @MainActor () -> Void) {
        let t0 = begin(id)
        act()
        actMs = Date().timeIntervalSince(t0) * 1000
    }

    /// A press the frame did not run (a part's own Send): its time only.
    static func noted(_ id: String) {
        if let a = at, lastId == id, Date().timeIntervalSince(a) < 0.05 { return }   // the frame's own run of the same press
        _ = begin(id); actMs = -1
    }

    private static func begin(_ id: String) -> Date {
        let t0 = Date()
        lastId = id; at = t0; turnMs = 0
        DispatchQueue.main.async { if at == t0 { turnMs = Date().timeIntervalSince(t0) * 1000 } }
        return t0
    }

    // the reply's opening, on the same clock
    private static var openedAt: Date?
    private(set) static var firstMs: Double = 0
    private(set) static var halfMs: Double = 0
    private(set) static var restMs: Double = 0
    private static var tops: Set<Int> = []
    private static var seen = false
    static var topsCount: Int { tops.count }

    /// The card is asked for: the clock starts at the press when it came within a second, else now.
    static func openingStarted() {
        openedAt = at.flatMap { Date().timeIntervalSince($0) < 1 ? $0 : nil } ?? Date()
        firstMs = 0; halfMs = 0; restMs = 0; tops = []; seen = false
    }

    /// Each drawn frame of the opening (PhoneCoverMove's body, called on every frame of its progress).
    static func openingFrame(p: CGFloat, top: CGFloat) {
        guard let o = openedAt else { return }
        let ms = Date().timeIntervalSince(o) * 1000
        if firstMs == 0 { firstMs = ms }
        // the FIRST VISIBLE change of the opening (the lead, 22 Nov: the owner's 50 ms): the first frame with progress, the card's top off the
        // field and the dim on the mail (at 0 the card stands under the foot, the dim at 0): `cover_events` "first-visible"
        if !seen, p > 0.005 { seen = true; PhoneFootTrace.event("first-visible") }
        tops.insert(Int(top.rounded()))
        if halfMs == 0, p >= 0.5 { halfMs = ms }
        if restMs == 0, p >= 0.999 { restMs = ms; openedAt = nil }
    }

    static func row() -> [String: Any] {
        ["last_press_id": lastId, "last_press_act_ms": actMs, "last_press_turn_ms": turnMs, "cover_press_first_ms": firstMs,
         "cover_press_half_ms": halfMs, "cover_press_rest_ms": restMs, "cover_tops": topsCount]
    }
}

/// THE SEND'S CUT (the lead, 22 Nov, wave-w8 of c9fd49eb4: behind the wave's front the reply's card still faded, the dim stood and the column's
/// keys cross-faded): at a SEND the cover closes, the dim leaves and the keys switch in one commit with no animation, the wave being the send's
/// own transition. Marked at the press of a send key for SEND_CUT_S (the wave's prime window); any other key's press clears it, so Cancel keeps
/// its movement. The press also primes the wave (SendWavePhoneStage.prime: its picture at the press, 12 to 20 ms by its builder's record), once.
@MainActor
enum PhoneSendCut {
    static let sendIds: Set<String> = [ReplyPhoneIds.send, ComposerPhoneIds.send, ComposerPhoneKeys.sendKey]
    static let seconds: TimeInterval = 1.5
    private static var until = Date.distantPast
    private static var primed: (id: String, at: Date)?
    static var now: Bool { Date() < until }

    /// Whether the send key `id` would send now (the parts' own words: ReplyPhoneState.canSend and its dictation, ComposerModel.canSend and its count).
    static func canSend(_ id: String) -> Bool {
        switch id {
        case ReplyPhoneIds.send: return ReplyPhoneState.shared.canSend && !ReplyPhoneState.shared.dictating
        case ComposerPhoneIds.send: return ComposerModel.shared.canSend && !ComposerModel.shared.isCounting
        case ComposerPhoneKeys.sendKey: return ComposerModel.shared.canSend && !ComposerModel.shared.isCounting && !PhoneSpeech.shared.isDictating && !ComposerPhoneState.shared.isSent && !ComposerPhoneState.shared.isScheduled
        default: return false
        }
    }

    /// A press (PhoneFrameState.pressed): a send key marks the cut and primes the wave once per press; any other key clears the cut.
    static func pressed(_ id: String) {
        // only a key that CAN send primes and cuts (the wave's builder, 22 Nov: the prime raises the glass): a press reaches here before the
        // parts' own refusals (no words, a send counting, the dictation's Done), so the frame asks them first
        guard sendIds.contains(id), canSend(id) else { until = .distantPast; return }
        until = Date().addingTimeInterval(seconds)
        if let p = primed, p.id == id, Date().timeIntervalSince(p.at) < 0.05 { return }   // the frame's key and the part's own call of one press
        primed = (id, Date())
        #if os(iOS)
        SendWavePhoneStage.shared.prime(button: id)
        #endif
    }
}
