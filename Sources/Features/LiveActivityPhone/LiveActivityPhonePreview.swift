#if os(iOS)
import SwiftUI

/// The states the preview host draws, frozen at one moment: screen 69's board shows 6 seconds left in a window of UNDO_SEND_DEFAULT_S.
/// Words come from the catalogue exactly as the controller's do; the recipient is the first inbox row's sender name.
@MainActor
struct LiveActivityPhonePreviewSample {
    /// Seconds left in the picture (board n69: "Sending in 6 s").
    static let previewSecondsLeft = 6
    /// The sample the screen drew last, for the probe's `preview` row.
    static var current: LiveActivityPhonePreviewSample?

    let frozenAt: Date
    let undo: SendCountdownAttributes.ContentState
    let waiting: SendCountdownAttributes.ContentState
    var secondsLeft: Int { Int(undo.endsAt.timeIntervalSince(frozenAt).rounded(.up)) }

    static func make(at now: Date) -> LiveActivityPhonePreviewSample {
        let total = UndoCountdown(startedAt: now).total
        let endsAt = now.addingTimeInterval(Double(previewSecondsLeft))
        let to = AppModel.shared.rows.first?.senderName ?? ""
        let undo = SendCountdownAttributes.ContentState(
            phase: .undo, startedAt: endsAt.addingTimeInterval(-total), endsAt: endsAt, totalSeconds: Int(total),
            heading: SendCountdownState.countdownWords.lead, unit: SendCountdownState.countdownWords.unit, recipient: SendCountdownState.toLine(to),
            undoWord: Words.text("Undo"))
        let waiting = SendCountdownAttributes.ContentState(
            phase: .waiting, startedAt: now, endsAt: now, totalSeconds: 0,
            heading: Words.text("Outbox · 1 mail"), unit: "", recipient: Words.text("Sends when the network is back"), undoWord: Words.text("Undo"))
        return LiveActivityPhonePreviewSample(frozenAt: now, undo: undo, waiting: waiting)
    }
}

/// The preview host (screen 69): the extension's own views, drawn in the app so the rig can picture them. The Dynamic Island on its black,
/// then the two Lock Screen rows, both dark as the board draws them. Nothing here starts an activity. This page is TEST-ONLY: no control of the app
/// opens it (its door is the control socket's `iphone-live-activity.preview.open`), so it keeps its own Back and does not use the frame's top line.
struct LiveActivityPhonePreview: View {
    @State private var sample = LiveActivityPhonePreviewSample.make(at: Date())

    var body: some View {
        VStack(alignment: .leading, spacing: SendCountdownMetrics.gap) {
            header
            island.accessibilityIdentifier(LiveActivityPhoneIds.previewIsland)
            row(sample.undo).accessibilityIdentifier(LiveActivityPhoneIds.previewLock)
            row(sample.waiting).accessibilityIdentifier(LiveActivityPhoneIds.previewWaiting)
            Spacer(minLength: 0)
        }
        .padding(.horizontal, SendCountdownMetrics.padSide)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(WhooshPalette.background)
        .onAppear { LiveActivityPhonePreviewSample.current = sample }
        .onDisappear { LiveActivityPhonePreviewSample.current = nil }
    }

    /// The app's own icon as its bundle names it (the one the Settings screen draws); nil where the bundle holds none, and the tile then draws the envelope.
    private static var appIcon: Image? {
        #if canImport(UIKit)
        SettingsPhoneAppIcon.bundleIcon.map { Image(uiImage: $0) }
        #else
        nil
        #endif
    }

    private var header: some View {
        HStack {
            Button { PhoneTouchRecord.acted(); AppModel.shared.overlay = nil } label: {
                HStack(spacing: SendCountdownMetrics.wordGap) { Image(systemName: "chevron.left"); Text(Words.text("Back")) }
                    .foregroundStyle(WhooshPalette.accent)
            }
            .accessibilityIdentifier(LiveActivityPhoneIds.back)
            Spacer()
        }
        .padding(.top, SendCountdownMetrics.gap)
    }

    /// The island's expanded row: the hardware's own black, mark, two lines, ring and Undo (board `.isle`).
    private var island: some View {
        HStack(spacing: SendCountdownMetrics.gap) {
            SendCountdownTile(picture: Self.appIcon)
            SendCountdownLines(state: sample.undo, frozenAt: sample.frozenAt).frame(maxWidth: .infinity, alignment: .leading)
            SendCountdownRing(state: sample.undo, frozenAt: sample.frozenAt)
            SendCountdownUndoLabel(word: sample.undo.undoWord)
        }
        .padding(.horizontal, SendCountdownMetrics.padSide)
        .frame(height: SendCountdownMetrics.islandHeight)
        .background(Color.black, in: Capsule())
        .environment(\.colorScheme, .dark)
    }

    /// A Lock Screen row on the system's own card surface.
    private func row(_ state: SendCountdownAttributes.ContentState) -> some View {
        SendCountdownCard(state: state, frozenAt: sample.frozenAt, picture: Self.appIcon, undo: SendCountdownUndoLabel(word: state.undoWord))
            .background(WhooshPalette.background.color(.dark), in: RoundedRectangle(cornerRadius: SendCountdownMetrics.cardCorner, style: .continuous))
    }
}
#endif
