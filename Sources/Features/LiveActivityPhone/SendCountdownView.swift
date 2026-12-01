#if os(iOS)
import SwiftUI

// SHARED FILE (see SendCountdownAttributes.swift). The views of screen 69, drawn once: the extension draws them on the Lock Screen and in the
// Dynamic Island, the app draws the same ones in its preview host (LiveActivityPhonePreview.swift) so the rig can picture them. Colours come
// from WhooshPalette, type from WhooshTypography, the mark from EnvelopeShape (the brand envelope); the text colours are the system's own
// primary and secondary, which follow the surface they sit on (black in the island, the system's material on the Lock Screen).

/// The mark: the app's own icon (board `aicon(42)`, whose picture is the app icon). `picture` is that icon: the extension passes its copy of the
/// app's icon asset, the app passes the one its bundle names. With no picture the brand envelope on the accent tile stands in.
struct SendCountdownTile: View {
    var size: CGFloat = SendCountdownMetrics.tile
    var picture: Image?
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: size * SendCountdownMetrics.tileCorner, style: .continuous)
        Group {
            if let picture {
                picture.resizable().scaledToFill().frame(width: size, height: size).clipShape(shape)
            } else {
                ZStack {
                    shape.fill(LinearGradient(colors: [WhooshPalette.accent.color(scheme), WhooshPalette.selection.color(scheme)],
                                              startPoint: .top, endPoint: .bottom))
                    EnvelopeShape()
                        .fill(WhooshPalette.onAccent)
                        .aspectRatio(EnvelopeShape.aspect, contentMode: .fit)
                        .padding(size * SendCountdownMetrics.tileInset)
                }
            }
        }
        .frame(width: size, height: size)
        .accessibilityHidden(true)
    }
}

/// The ring that drains over the window (board `.ringw`: a track and an accent arc from the top, clockwise). Live: the system runs it between
/// startedAt and endsAt. `frozenAt` (the preview host) draws the arc at that one moment, so a picture shows a fixed state: a determinate
/// circular ProgressView draws a spinner on the phone, so the frozen ring is drawn here.
struct SendCountdownRing: View {
    let state: SendCountdownAttributes.ContentState
    var frozenAt: Date?
    var size: CGFloat = SendCountdownMetrics.ring

    var body: some View {
        Group {
            if let frozenAt {
                ZStack {
                    Circle().stroke(WhooshPalette.tertiaryLabel, lineWidth: SendCountdownMetrics.ringLine)
                    Circle().trim(from: 0, to: fraction(at: frozenAt))
                        .stroke(WhooshPalette.accent, style: StrokeStyle(lineWidth: SendCountdownMetrics.ringLine, lineCap: .butt))
                        .rotationEffect(.degrees(-90))
                }
                .padding(SendCountdownMetrics.ringLine / 2)
            } else {
                ProgressView(timerInterval: state.startedAt...state.endsAt, countsDown: true) { EmptyView() } currentValueLabel: { EmptyView() }
                    .progressViewStyle(.circular)
                    .tint(WhooshPalette.accent)
            }
        }
        .frame(width: size, height: size)
    }

    private func fraction(at moment: Date) -> Double {
        max(0, min(1, state.endsAt.timeIntervalSince(moment) / Double(max(1, state.totalSeconds))))
    }
}

/// The seconds left, run by the system from the two dates (no update from the app); frozen the same way as the ring.
struct SendCountdownClock: View {
    let state: SendCountdownAttributes.ContentState
    var frozenAt: Date?

    var body: some View {
        if let frozenAt {
            Text(timerInterval: state.startedAt...state.endsAt, pauseTime: frozenAt, countsDown: true, showsHours: false)
        } else {
            Text(timerInterval: state.startedAt...state.endsAt, countsDown: true, showsHours: false)
        }
    }
}

/// The two lines. Live: the heading, then the system's clock ("Sending in 0:06"). Frozen (the picture): the Mac's sentence as the board draws it
/// ("Sending in 6 s"). While waiting: the outbox line. The second line is who it goes to, or the waiting words.
struct SendCountdownLines: View {
    let state: SendCountdownAttributes.ContentState
    var frozenAt: Date?

    var body: some View {
        VStack(alignment: .leading, spacing: SendCountdownMetrics.lineGap) {
            first
                .font(WhooshTypography.body.font)
                .foregroundStyle(.secondary)
                .lineLimit(1)
            Text(state.recipient)
                .font(WhooshTypography.title3.font(emphasized: true))
                .foregroundStyle(.primary)
                .lineLimit(1)
        }
    }

    @ViewBuilder private var first: some View {
        if state.phase == .undo, let frozenAt {
            Text([state.heading, "\(seconds(at: frozenAt))", state.unit].filter { !$0.isEmpty }.joined(separator: " "))
        } else if state.phase == .undo {
            HStack(spacing: SendCountdownMetrics.wordGap) {
                Text(state.heading)
                SendCountdownClock(state: state, frozenAt: nil)
            }
        } else {
            Text(state.heading)
        }
    }

    private func seconds(at moment: Date) -> Int { max(0, Int(state.endsAt.timeIntervalSince(moment).rounded(.up))) }
}

/// The Undo word on its filled pill: the label of the extension's Button(intent:) and of the preview's plain pill.
struct SendCountdownUndoLabel: View {
    let word: String

    var body: some View {
        Text(word)
            .font(WhooshTypography.body.font(emphasized: true))
            .foregroundStyle(WhooshPalette.onAccent)
            .padding(.horizontal, SendCountdownMetrics.pillSide)
            .frame(height: SendCountdownMetrics.pillHeight)
            .background(WhooshPalette.filledControl, in: Capsule())
    }
}

/// The row of the Lock Screen (board `.la`): mark, two lines, ring, Undo; while waiting for the network, the mark, two lines and a warning dot.
/// `undo` is the control: the extension passes its intent button, the preview a plain pill.
struct SendCountdownCard<Undo: View>: View {
    let state: SendCountdownAttributes.ContentState
    var frozenAt: Date?
    var picture: Image?
    let undo: Undo

    var body: some View {
        HStack(spacing: SendCountdownMetrics.gap) {
            SendCountdownTile(picture: picture)
            SendCountdownLines(state: state, frozenAt: frozenAt).frame(maxWidth: .infinity, alignment: .leading)
            if state.phase == .undo {
                SendCountdownRing(state: state, frozenAt: frozenAt)
                undo
            } else {
                Circle().fill(WhooshPalette.warning).frame(width: SendCountdownMetrics.waitingDot, height: SendCountdownMetrics.waitingDot)
            }
        }
        .padding(.vertical, SendCountdownMetrics.padTop)
        .padding(.horizontal, SendCountdownMetrics.padSide)
        .environment(\.colorScheme, .dark)   // both cards of the board are dark: the island's black and the Lock Screen row's dark surface
    }
}
#endif
