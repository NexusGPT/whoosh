import SwiftUI

/// M8's card (board `.jog`): while the thumb slides on the wheel, the mail under it, beside the column: the account's mark, its place in the
/// list ("7 of 23", in the accent), the sender, the subject on one line. Paper with the glass shadow, as the undo capsule floats. Drawn by the
/// frame beside the keys (PhoneFrameKeys.columnCard, outside-owns-frame.patch); nothing at rest.
struct DuoWheelCard: View {
    let m: AppModel
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        if let i = DuoWheel.shared.passing, let row = Self.row(i, m) {
            HStack(spacing: WhooshSpacing.s10) {
                DuoCardEmblem(account: InboxPhoneProbe.mark(row.accountId, m))
                VStack(alignment: .leading, spacing: 0) {
                    Text(ThreadPhoneWords.position(i + 1, InboxPhoneState.shared.rows(m).count)).phoneText(PhoneType.footnote, emphasized: true)
                        .foregroundStyle(WhooshPalette.accent)
                    Text(row.senderName).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label).lineLimit(1)
                    Text(row.subject).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                }
                Spacer(minLength: 0)
            }
            .padding(.horizontal, WhooshSpacing.s14).padding(.vertical, WhooshSpacing.s12)
            .frame(maxWidth: DuoColumnMetrics.cardWidth, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: WhooshRadius.window, style: .continuous).fill(WhooshPalette.background))
            .shadow(color: WhooshGlass.shadow.color(scheme), radius: WhooshGlass.blurRadius, y: WhooshSpacing.s10)
            .allowsHitTesting(false)
            .whooshAx("iphone-duo.card")
        }
    }

    /// The emblem's drawn box (global points), served `card_emblem` on `rows iphone-duo.state` while the card is drawn; a plain static.
    static var emblemBox: CGRect = .zero

    static func row(_ i: Int, _ m: AppModel) -> InboxRow? {
        let rows = InboxPhoneState.shared.rows(m)
        return rows.indices.contains(i) ? rows[i] : nil
    }
}

/// The mail's emblem as the inbox row draws it for that mail (PhoneAccountMark: AccountMark, the account's EmblemMark with its library glyph,
/// colour and sign-in state), at M8's size (DuoColumnMetrics.cardEmblem; the row's is the list size, 20).
struct DuoCardEmblem: View {
    let account: PhoneAccount

    var body: some View {
        let glyph: String? = { if case .library(let id) = account.icon { return id } else { return nil } }()
        EmblemMark(glyph: EmblemLibrary.resolve(glyph), colourHex: account.colour, size: .points(DuoColumnMetrics.cardEmblem),
                   state: account.needsAttention ? .needsSignIn : .live, name: account.name, address: account.address)
            .frame(width: DuoColumnMetrics.cardEmblem, height: DuoColumnMetrics.cardEmblem)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { DuoWheelCard.emblemBox = $0 }
            .onDisappear { DuoWheelCard.emblemBox = .zero }
    }
}
