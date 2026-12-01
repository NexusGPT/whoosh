import SwiftUI

/// The pieces the people and notes screens share. Its drawn styles and metrics are in PeoplePhoneTokens.swift.
/// The large title of both lists, at the left as the board draws it (`.ttl`: 34 pt bold, 2 pt under the top line, 18 pt in). The frame's top line (44 pt)
/// already stands above it, so the title takes no top room of its own (PhoneLargeTitle's `titleTop` is for a screen with no top line).
struct PeopleTitle: View {
    let text: String
    var body: some View {
        Text(text).phoneText(PhoneType.largeTitle).foregroundStyle(WhooshPalette.label).lineLimit(2)
            .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s2)
            .frame(maxWidth: .infinity, minHeight: PeoplePhoneMetrics.titleHeight, alignment: .topLeading)
            .accessibilityAddTraits(.isHeader)
    }
}

/// The section eyebrow (`.sh`: small capitals, secondary ink, the count after a dot): "MAIL WITH LINEA SUPPLY \u{00B7} 48".
struct PeopleEyebrow: View {
    let title: String
    var count: Int?
    var body: some View {
        Text(count.map { title + " \u{00B7} \($0)" } ?? title).textCase(.uppercase)
            .phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, PhoneMetrics.gutter * 2).padding(.top, WhooshSpacing.s12)
            .accessibilityAddTraits(.isHeader)
    }
}

/// The person page's mark (`.chead i`): a round mark in the accent's tint with the initials in white. The tint is the design token's, never typed.
struct PeopleHeadMark: View {
    let name: String
    var body: some View {
        ZStack {
            // `.chead i{background:linear-gradient(160deg,#c9d8f5,#8fb0ea)}` (index.html:253): a soft pale-to-deeper gradient, drawn here from the accent token at two strengths
            Circle().fill(LinearGradient(colors: [WhooshPalette.accent.color(.light).opacity(PeoplePhoneMetrics.headGradientFrom), WhooshPalette.accent.color(.light).opacity(PeoplePhoneMetrics.headGradientTo)], startPoint: .topLeading, endPoint: .bottomTrailing))
            Text(PeopleReader.initials(name)).phoneText(PhoneType.title3, emphasized: true).foregroundStyle(WhooshPalette.onAccent)
        }
        .frame(width: PeoplePhoneMetrics.headMark, height: PeoplePhoneMetrics.headMark).accessibilityHidden(true)
    }
}

/// A card row's tile (`.gi`): a quiet square with a line icon, the row's sign.
struct PeopleActionTile: View {
    let symbol: String
    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: PeoplePhoneMetrics.actionTileRadius, style: .continuous).fill(PhoneGround.trackFill)
            PhoneGroupSign(symbol: symbol)      // the frame's shared sign (PhoneGroupMetrics.swift): no size typed here
        }
        .frame(width: PeoplePhoneMetrics.actionTile, height: PeoplePhoneMetrics.actionTile).accessibilityHidden(true)
    }
}

/// A person's mark: the frame's one person mark (PhonePersonMark: round initials, 38 on a list, 76 large on the person's page). A VIP's star stays after
/// the name, never on the mark. No logo, colour or glyph is drawn or typed here.
struct PeopleAvatar: View {
    let name: String
    var prominent = false

    var body: some View {
        PhonePersonMark(name: name, large: prominent).accessibilityHidden(true)
    }
}
