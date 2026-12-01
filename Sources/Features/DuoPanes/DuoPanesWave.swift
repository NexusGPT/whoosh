import SwiftUI

/// M10, "The send wave crosses the fold", as THE ONE cyber wave (the owner, 21 Nov, on the opened Duo's flat ring; the lead's design). A send of the reply on the opened Duo starts the phone's one wave
/// (SendWavePhoneStage: a picture of the whole window under the one shader, both halves and the side column displaced by the front), from the
/// reply's Send key in the side column (its id, as the frame names a key: `iphone-reply.key.act`), across the fold to the list's far corner.
/// The part draws no wave of its own. The send is committed before anything here runs: the reply's live send (`QuickReplyModel.outboxId`, the
/// one the reply page's Send fills) becoming a new id starts the wave on the next turn; the send leaving its state (undo) ends it. Reduce Motion:
/// no wave (SendWaveCenter answers nil). No touch is taken. The record's pane stays "iphone-duo" (`rows mac-main.sendwave`).
struct DuoPanesWave: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    static let pane = "iphone-duo"
    /// The Send key in the opened Duo's side column: the reply's act key, named as the frame names every key (PhoneKeySet.id).
    static var sendKey: String { PhoneKeySet.id(DuoPanesActs.replyOverlay, .act) }

    /// The layer spans both halves (the side pane's overlay): under the wave's clear layer, the reader's empty state on the stack's half while
    /// the list holds no row (DuoPanesEmptyReader; the lead's ruling, 23 Nov).
    var body: some View {
        ZStack(alignment: .topLeading) {
            DuoPanesEmptyReader()
            waveLayer
        }
    }

    private var waveLayer: some View {
        Color.clear
            .allowsHitTesting(false)
            .accessibilityHidden(true)
            .onChange(of: QuickReplyModel.shared.outboxId) { old, new in
                #if os(iOS)
                guard let new, new != old else {
                    if new == nil, old != nil { SendWavePhoneStage.shared.interrupt("the send left its state", pane: Self.pane) }
                    return
                }
                SendWavePhoneStage.shared.fire(pane: Self.pane, button: Self.sendKey, reduceMotion: reduceMotion)
                #endif
            }
            #if os(iOS)
            .onDisappear { SendWavePhoneStage.shared.interrupt("the panes closed", pane: Self.pane) }
            #endif
    }

    /// Warm-up, as the reply page does, when the opened Duo's side pane appears (never at launch): the glass window built hidden and the
    /// shader compiled, so the first send pays for neither on its own frame.
    static func warm() async {
        #if os(iOS)
        SendWavePhoneStage.shared.prepare()
        await SendWaveShader.warm()
        #endif
    }
}
