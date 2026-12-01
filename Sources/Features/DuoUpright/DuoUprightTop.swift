import SwiftUI

/// The mail half's top row in the upright split (drawing O4 `upTop`, duo.css `.htop{height:52px;gap:8px;padding:0 16px 0 14px;font-size:13px;
/// color:var(--ink2)}`, `.htop .ic{color:var(--accent)}`): up and down in the accent, the mail's place ("1 of 23", the down key's note), then the
/// sideways cap (`.hcap`) at the right with Done (accent), Snooze, Label and More. The keys are the open mail's own set as the duo-column part
/// lays it (DuoMailKeys.upright: the same ids and acts as the opened Duo's column, never a second copy); nothing is drawn while no mail is open.
struct DuoUprightTop: View {
    let keys: [PhoneKey]

    private var pair: [PhoneKey] { keys.filter { $0.cap == DuoUprightMetrics.pairCap } }
    private var capped: [PhoneKey] { keys.filter { $0.cap != DuoUprightMetrics.pairCap } }

    var body: some View {
        HStack(spacing: WhooshSpacing.s8) {
            ForEach(pair, id: \.id) { key in
                Button(action: key.press) {
                    Image(systemName: key.symbol).font(.system(size: PhoneMetrics.capRowSign, weight: .semibold)).foregroundStyle(WhooshPalette.accent)
                        .frame(width: PhoneMetrics.capCell, height: PhoneMetrics.capCell).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle())
                .accessibilityLabel(Words.text(key.word))
                .accessibilityValue(key.note ?? "")
                .whooshAx(key.id)
            }
            if let note = pair.last?.note {
                Text(note).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1).fixedSize()
            }
            Spacer(minLength: WhooshSpacing.s8)
            PhoneFrameKeyCapRow(keys: capped)
        }
        .padding(.leading, DuoUprightMetrics.topLead).padding(.trailing, DuoUprightMetrics.topTrail)
        .frame(height: DuoUprightMetrics.topHeight)
        .accessibilityElement(children: .contain)
        .whooshAx("iphone-duo-upright.top")
    }
}
