import SwiftUI

/// Screen 49: every person, most mail first, one row each: the circle with their initials, the name (a star for a VIP), the first address, the
/// count of their mail. A row opens that person's page; "VIPs only" narrows the list; the foot's field finds a person. The way out, the field and
/// Compose are the frame's keys (PeoplePhoneKeys), so the screen draws none of them. The Mac's name for the list is People.
struct PeopleListPhone: View {
    private let m = AppModel.shared
    private let ax = PeopleIds.people
    @Bindable private var state = PeoplePhoneState.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let _ = state.revision
        let _ = m.mailRevision
        let rows = PeopleReader.rows(m, query: state.query, vipsOnly: state.vipsOnly)
        ZStack(alignment: .top) {
            PhoneGround.list.ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    PeopleTitle(text: PeoplePhoneWords.people)
                    if rows.isEmpty { empty } else { list(rows) }
                }
                .padding(.bottom, PhoneMetrics.listBottomRoom)
            }
            .scrollIndicators(.hidden)
            .phoneTopBandScroll(PeopleIds.people + ".list")   // E2.9: the band's edge follows this list's top (PhoneTopScrollWriter)
        }
        .safeAreaInset(edge: .top, spacing: 0) {
            // the frame's top line: no Back here (Mailboxes is the stack's root); "VIPs only" is its one act, an accent word (drawing 49)
            PhoneTopLine(surface: PeopleIds.people, acts: [PhoneTopAct(id: PeopleIds.vips, word: "VIPs only") { state.toggleVips() }])
                .phoneTopBand(ground: PhoneGround.list, scroll: PeopleIds.people + ".list")   // E1.3, E2.9: the rows pass under its ground, never read through "VIPs only"
        }
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.finding)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: rows.map(\.id))
        .phoneBarHidden()
        .accessibilityIdentifier(PeopleIds.people)
    }

    private func list(_ rows: [PeopleRow]) -> some View {
        LazyVStack(spacing: 0) {
            // `.list{border-top:1px solid var(--line)}` (index.html:39): a hairline across the full width under the title
            Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2)
            ForEach(Array(rows.enumerated()), id: \.element.id) { i, p in
                Button { guard PhoneLinePress.allowed() else { return }; state.push(address: p.address) } label: { row(p) }
                    .buttonStyle(PhoneRowPress())
                    .whooshAx(PeopleIds.person(i))
                    .overlay(alignment: .bottom) {
                        // `.pp{border-bottom:1px solid var(--line)}` (index.html:175): the line runs the full width, not from the name
                        Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2)
                    }
            }
        }
    }

    private func row(_ p: PeopleRow) -> some View {
        HStack(spacing: WhooshSpacing.s12) {
            PeopleAvatar(name: p.name)
            VStack(alignment: .leading, spacing: 0) {
                HStack(spacing: WhooshSpacing.s4) {
                    Text(p.name).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).lineLimit(1)
                    if p.vip { Image(systemName: "star.fill").font(.system(size: PeoplePhoneMetrics.vipStar)).foregroundStyle(WhooshPalette.warning).accessibilityHidden(true) }
                }
                Text(p.address).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel).lineLimit(1)
            }
            Spacer(minLength: WhooshSpacing.s8)
            Text("\(p.mail)").phoneText(PeoplePhoneDrawn.count).foregroundStyle(WhooshPalette.secondaryLabel)
        }
        // `.pp{padding:9px 16px}` (index.html:175): the count ends 17 from the edge on the drawing; the built row ended 21 (pair 051: x 381 against 385), so the trailing room is the gutter less one step
        .padding(.leading, PhoneMetrics.gutter).padding(.trailing, PhoneMetrics.gutter - WhooshSpacing.s4)
        .frame(maxWidth: .infinity, minHeight: CGFloat(WhooshConstants.PHONE_TWO_LINE_ROW_PT), alignment: .leading).contentShape(Rectangle())
        .accessibilityElement(children: .combine)
    }

    /// The empty states say what is absent: no one yet, no match for the typed words, no VIP.
    @ViewBuilder private var empty: some View {
        if !state.query.trimmingCharacters(in: .whitespaces).isEmpty {
            PhoneEmpty(symbol: "magnifyingglass", title: PeoplePhoneWords.noMatch, line: "")
        } else if state.vipsOnly {
            PhoneEmpty(symbol: "star", title: PeoplePhoneWords.noVips, line: "")
        } else {
            PhoneEmpty(symbol: "person.2", title: PeoplePhoneWords.noPeople, line: PeoplePhoneWords.noPeopleLine)
        }
    }
}
