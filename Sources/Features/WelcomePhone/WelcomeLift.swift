import SwiftUI

/// Step 10, the veil lifts (g0.mjs LIFT), as ONE movement over the inbox, which is already the window's (the state changed at the tap):
/// the card leaves (MOTION_MAX_MS, sinking 12 pt), the stage opens from the tap as a growing circle (LAND_AURORA_MS), the aurora wave crosses
/// (SENDWAVE_MS, SENDWAVE_RINGS rings, SENDWAVE_BAND of the diagonal, fading over its last 40 %), then the bar rises last (MOTION_MAX_MS).
/// It gates nothing: it takes no tap and holds no key. Reduced Motion draws none of it (the inbox cross-fades in).
enum WelcomeLiftTimeline {
    static var cardS: Double { Double(WhooshConstants.MOTION_MAX_MS) / 1000 }
    static var circleS: Double { SendWaveTuning.landingDurationS }
    static var waveS: Double { SendWaveTuning.durationS }
    static var barS: Double { Double(WhooshConstants.MOTION_MAX_MS) / 1000 }
    /// the bar starts when the wave ends
    static var barFromS: Double { waveS }
    static var totalS: Double { barFromS + barS }

    /// The socket's row: the timeline as the code plays it, in ms, and its order.
    /// `ticks_1s`: the lift's timeline ticks in the last second (WelcomeLiftTicks); `mounted`: the lift is in the tree (its window not over).
    /// On the main actor: it reads WelcomeLiftTicks (main actor); its one caller is the socket's rows (WelcomePhoneRows, a @MainActor enum).
    @MainActor static func row(played: Int, mounted: Bool) -> ControlRow {
        ["ax": "iphone-welcome.lift", "played": played, "ticks_1s": WelcomeLiftTicks.lastSecond, "mounted": mounted, "card_ms": Int(cardS * 1000), "circle_ms": Int(circleS * 1000), "wave_ms": Int(waveS * 1000),
         "bar_ms": Int(barS * 1000), "bar_from_ms": Int(barFromS * 1000), "order": ["card", "circle", "wave", "bar"], "rings": SendWaveTuning.rings]
    }
}

/// The lift's timeline ticks in the last second (served `ticks_1s` on `iphone-welcome.lift`; the lead's stack read at rest, 23 Nov: at rest
/// nothing of the quick start ticks). The frame's own count is PhoneTimelineTicks.
@MainActor enum WelcomeLiftTicks {
    private static var times: [Date] = []
    static func tick() { let now = Date(); times.append(now); times.removeAll { now.timeIntervalSince($0) > 1 } }
    static var lastSecond: Int { let now = Date(); return times.filter { now.timeIntervalSince($0) <= 1 }.count }
}

struct WelcomeLift: View {
    let start: Date
    /// where the tap was, as a share of the screen (the go key at the card's foot, right)
    var origin = UnitPoint(x: 0.78, y: 0.9)
    /// called once the window is over: the root takes the lift out of the tree (WelcomePhoneFlow.endLift)
    var onEnd: @MainActor () -> Void = {}
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    /// The window is over: a STATE, set by the task below at start + totalS. The timeline is paused by it, never by a value computed once in
    /// `body` (lead, 23 Nov: `paused: Date()… > totalS` was read once at the lift's start, false for ever: the timeline ticked for the whole run).
    @State private var over = false

    var body: some View {
        ZStack {
            Color.clear
            if !reduceMotion && !over {
                TimelineView(.animation(paused: over)) { ctx in
                    let _ = WelcomeLiftTicks.tick()
                    let t = ctx.date.timeIntervalSince(start)
                    if t < WelcomeLiftTimeline.totalS {
                        GeometryReader { geo in still(t, geo.size) }
                    }
                }
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .ignoresSafeArea()
        .task {   // one sleep to the window's end, then the state; no timer, nothing repeats (Reduced Motion: the same end, nothing drawn)
            let left = WelcomeLiftTimeline.totalS - Date().timeIntervalSince(start)
            if left > 0 { try? await Task.sleep(for: .seconds(left)) }
            guard !Task.isCancelled else { return }
            over = true
            onEnd()
        }
    }

    @ViewBuilder private func still(_ t: Double, _ size: CGSize) -> some View {
        let p = CGPoint(x: size.width * origin.x, y: size.height * origin.y)
        let reach = hypot(max(p.x, size.width - p.x), max(p.y, size.height - p.y))
        let diag = hypot(size.width, size.height)
        let open = FirstStartLook.run(t, 0, WelcomeLiftTimeline.circleS)
        let card = FirstStartLook.run(t, 0, WelcomeLiftTimeline.cardS)
        let wave = min(max(t / WelcomeLiftTimeline.waveS, 0), 1)
        let bar = FirstStartLook.run(t, WelcomeLiftTimeline.barFromS, WelcomeLiftTimeline.totalS)
        ZStack {
            // the veil: paper with a hole that grows from the tap
            ZStack {
                PhoneGround.list
                Circle().frame(width: reach * 2 * open, height: reach * 2 * open).position(p).blendMode(.destinationOut)
            }
            .compositingGroup()
            // the wave: four aurora rings, a band of the diagonal, fading over its last 40 %
            ForEach(0..<FirstStartLook.aurora.count, id: \.self) { i in
                let r = reach * wave - CGFloat(i) * diag * SendWaveTuning.band / CGFloat(SendWaveTuning.rings)
                if r > 0 {
                    Circle().stroke(FirstStartLook.aurora[i], lineWidth: diag * SendWaveTuning.band / CGFloat(SendWaveTuning.rings))
                        .frame(width: r * 2, height: r * 2).position(p)
                        .opacity(SendWaveTuning.strengthLight * (1 - FirstStartLook.run(wave, SendWaveTuning.landingFadeFrom, 1)))
                }
            }
            // the card leaves
            RoundedRectangle(cornerRadius: WelcomeMetrics.cardRadius, style: .continuous).fill(WhooshPalette.background)
                .frame(height: size.height / 3).padding(.horizontal, PhoneMetrics.gutter)
                .frame(maxHeight: .infinity, alignment: .bottom)
                .offset(y: WelcomeMetrics.liftSink * card).opacity(1 - card)
            // the bar, covered until the wave has crossed, then shown last
            PhoneGround.list.frame(height: PhoneMetrics.barButton + WhooshSpacing.s32)
                .frame(maxHeight: .infinity, alignment: .bottom).opacity(1 - bar)
        }
    }
}
