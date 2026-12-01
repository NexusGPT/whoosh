import SwiftUI

/// The cards at the foot of the conversation for the reply (screens 37 to 39): each send of this thread (waiting in its undo window, on its way,
/// sent, or refused) and the thread's kept draft. The thread screen mounts it after its last message (docs/lanes/reply.md "Outside the Owns").
/// The state of each is the engine's own, read now: the stream's last copy can say "waiting" after the engine has marked a send refused.
/// The kept draft follows the Mac's rule (SPEC A165): no card beside the open reply, and one card, the newest, when several are saved.
public struct ReplyPhoneCards: View {
    let threadId: String
    let messageId: String
    @State private var app = AppModel.shared      // local-ui: observed for the rows
    @State private var spine = Spine.shared       // local-ui: observed for the outbox stream's ticks
    @State private var quick = QuickReplyModel.shared   // local-ui: observed for the draft, the phase and the last delete

    public init(threadId: String, messageId: String) { self.threadId = threadId; self.messageId = messageId }

    public var body: some View {
        let _ = (quick.draftsRevision, quick.phase, quick.lastDeletedDraft, app.rows)
        let cards = ThreadCards.outgoing(threadId: threadId, core: app.core)
        let draft = ThreadCardsRegistry.cardDraft(quick.drafts.drafts(threadId: threadId, core: app.core), quick)
        let pending = cards.contains { Self.isPending($0.state) }
        VStack(spacing: WhooshSpacing.s12) {
            // The engine's state is read again every tick while a send waits or is on its way (the stream sends no tick when it turns refused).
            TimelineView(.animation(minimumInterval: 0.25, paused: !pending)) { ctx in
                VStack(spacing: WhooshSpacing.s12) {
                    ForEach(Array(ThreadCards.outgoing(threadId: threadId, core: app.core).enumerated()), id: \.element.id) { i, card in
                        ReplyPhoneOutgoingCard(card: card, index: i, messageId: messageId, now: ctx.date)
                    }
                }
            }
            .opacity(cards.isEmpty ? 0 : 1)
            if let d = draft {
                ReplyPhoneDraftCard(draft: d, messageId: messageId)
            } else if quick.showsDeletedLine(threadId: threadId) {
                ReplyPhoneDeletedLine()
            }
        }
        .padding(.horizontal, PhoneMetrics.gutter)
        .accessibilityElement(children: .contain)
        .whooshAx(ReplyPhoneIds.cards)
    }

    static func isPending(_ s: ThreadCards.OutState) -> Bool {
        switch s {
        case .waiting, .sending: true
        default: false
        }
    }
}

/// A card's frame: an opaque card on the paper (nothing shows through it), its caption line, its text, its acts. A card that is yours to change
/// (waiting, on its way, refused) carries a hairline; a sent one lies flat.
struct ReplyPhoneCardFrame<Caption: View, Acts: View>: View {
    let text: String
    let lifted: Bool
    /// The ax id the probe files this card's top and bottom under (nil: not measured).
    var measureAx: String?
    @ViewBuilder var caption: Caption
    @ViewBuilder var acts: Acts
    @Environment(\.colorScheme) private var scheme

    /// The board's `.lift` card (kit.css, `.lift`: radius 20, padding 13 15, body 15.5 on 1.42): lifted, with its ambient shadow and its outer hairline (the Lift tokens).
    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
            caption
            Text(text).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label).lineLimit(6)
                .frame(maxWidth: .infinity, alignment: .leading).textSelection(.enabled)
            acts
        }
        .padding(.vertical, WhooshSpacing.s12).padding(.horizontal, WhooshSpacing.s14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxX - WhooshSpacing.s14 } action: { ReplyPhoneState.shared.cardContentMaxX = $0 }   // the card's own horizontal padding (14), not the screen's gutter
        .onGeometryChange(for: CGPoint.self) { CGPoint(x: $0.frame(in: .global).minY, y: $0.frame(in: .global).maxY) } action: { p in
            if let ax = measureAx { ReplyPhoneState.shared.cardSpan[ax] = (p.x, p.y) }
        }
        .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: WhooshSpacing.s20, style: .continuous))
        .overlay {
            if lifted {
                RoundedRectangle(cornerRadius: WhooshSpacing.s20, style: .continuous)
                    .strokeBorder(WhooshGlass.Lift.hairline.color(scheme), lineWidth: WhooshGlass.Lift.hairlineWidth)
            }
        }
        .shadow(color: lifted ? WhooshGlass.Lift.shadow.color(scheme) : .clear, radius: swiftUIShadowRadius(cssBlur: WhooshGlass.Lift.shadowBlur(scheme)), y: WhooshGlass.Lift.shadowY)
    }
}

/// One act of a card: its word, blue (red when destructive), on a 32 pt target; no filled key (drawings 37 to 39 draw words).
struct ReplyPhonePill: View {
    let word: String
    let ax: String
    var accent = false
    var destructive = false
    var action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(word).phoneText(PhoneType.subhead, emphasized: true)
                .foregroundStyle(destructive ? AnyShapeStyle(WhooshPalette.factNo) : AnyShapeStyle(WhooshPalette.selection))   // drawings 37 to 39: words, blue, the destructive one red
                .fixedSize()
                .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxX } action: { ReplyPhoneState.shared.pillMaxX[ax] = $0 }   // the WORD's end, measured on the word itself
                .padding(.horizontal, WhooshSpacing.s4).frame(height: PhoneMetrics.roundButton)
                .contentShape(Rectangle())
        }
        .buttonStyle(PressStyle()).whooshAx(ax)
        .padding(.horizontal, -WhooshSpacing.s4)   // the key's side room hangs OUTSIDE the word: the word stands on the card's text edge (drawings 37 to 39), the tap area keeps its room
    }
}

/// The acts of a card: on one line when they fit the card, else the last act (Discard draft) goes under the others. The line never runs past its card.
struct ReplyPhoneActRow<First: View, Last: View>: View {
    @ViewBuilder var first: First
    @ViewBuilder var last: Last

    private var gap: CGFloat { WhooshSpacing.s10 + WhooshSpacing.s8 }   // `.lift .acts` gap 18 between the words (the keys' side room hangs outside them)

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: gap) { first; Spacer(minLength: 0); last }
            VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
                HStack(spacing: gap) { first; Spacer(minLength: 0) }
                last
            }
            // a narrow card (the closed Duo's page): the first acts do not fit side by side either, so every act stands on its own line
            VStack(alignment: .leading, spacing: WhooshSpacing.s2) { first; last }
        }
    }
}

/// "Draft deleted" with its Undo, where the kept draft's card was (the core's last undo entry is that delete).
struct ReplyPhoneDeletedLine: View {
    private let m = AppModel.shared

    var body: some View {
        HStack(spacing: WhooshSpacing.s8) {
            Text(Words.text("Draft deleted")).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
            Spacer(minLength: 0)
            Button { _ = QuickReplyModel.shared.undoDraftDelete(m) } label: {
                Text(ReplyPhoneWords.undo).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.selection)
                    .frame(minWidth: PhoneMetrics.roundButton, minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).whooshAx(ReplyPhoneIds.draftUndo)
        }
        .whooshAx(ReplyPhoneIds.draftDeleted)
    }
}
