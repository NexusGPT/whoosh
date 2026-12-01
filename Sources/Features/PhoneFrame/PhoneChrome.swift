import SwiftUI

/// The inbox's large title with its line on the same baseline ("All inboxes  23 unread", drawing `.ttl`), the sign-in warning under it while an
/// account needs one, and the split tabs as plain words with a line under the chosen one and small raised counts (drawing `.tabs`; the Mac's tabs,
/// in the Mac's order). The keys above the title are the inbox part's own (InboxPhoneTop).
struct PhoneHeader: View {
    let title: String
    let syncWords: String
    let failing: String?
    let tabs: [(id: String, title: String, unread: Int)]
    let current: String
    var onTab: (String) -> Void
    /// The upright split's list half (drawing O4 `.dbp`: the tabs, then the list): the tab strip alone, no title line and no sign-in line.
    var tabsOnly = false
    /// The trailing width the title line keeps free (PhoneTitleLine.reserve): the inbox's "+N" beside the title on the closed Duo; 0 elsewhere.
    var reserve: CGFloat = 0
    @Namespace private var thumb
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if !tabsOnly {
                PhoneTitleLine(title: title, line: (syncWords, "iphone-inbox.line"), reserve: reserve).equatable()   // I2.2: runs when its words change; the frame's one title line (PhoneTopLine.swift)
                status.padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s4)
            }
            // `.tabs{height:40px;gap:18px;padding:0 18px}`: 40 tall, the chosen tab's line laid on the list's hairline at its foot
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(alignment: .center, spacing: PhoneMetrics.tabsGap) {
                    // each drawn segment carries the id its door serves (`iphone-inbox.tabs.<i>`, InboxPhoneFeature), so a press is a press on what is drawn
                    ForEach(Array(tabs.enumerated()), id: \.element.id) { i, t in segment(t).whooshAx("iphone-inbox.tabs.\(i)") }
                }
                .padding(.horizontal, PhoneMetrics.titleSide)
            }
            .frame(height: PhoneMetrics.tabsHeight)
        }
    }

    /// The sign-in warning, only while an account needs a new sign-in, on its own line under the title's line (integration 14b: one line took
    /// the other's place). It carries its own id, as the title's line does, so the socket measures what is drawn.
    @ViewBuilder private var status: some View {
        if let failing {
            HStack(spacing: WhooshSpacing.s6) {
                Circle().fill(WhooshPalette.warning).frame(width: WhooshMetrics.unreadDot, height: WhooshMetrics.unreadDot)
                Text(failing).foregroundStyle(WhooshPalette.label).lineLimit(1)
                Spacer(minLength: WhooshSpacing.s6)
                Text(Words.text("Sign in")).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.selection)
            }
            .phoneText(PhoneType.subhead)
            .accessibilityElement(children: .combine)
            .whooshAx("iphone-inbox.signin")
        }
    }

    /// One tab: its word (the chosen one in the label ink and heavier, with a line under it that moves to the next chosen one), and its
    /// unread count small and raised when it is not the chosen one and has any (drawing `.tabs sup`).
    private func segment(_ t: (id: String, title: String, unread: Int)) -> some View {
        let on = t.id == current
        // THE TOUCH IS A KEY'S (the testers, 23 Nov: "Tout" 34 wide): the word is drawn as it is, the button over it reaches keyTarget wide and
        // roundButton tall, centred on the word (an overlay's child larger than its parent overflows round its centre)
        return HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s2) {
            Text(t.title).phoneText(PhoneType.subhead, emphasized: on)
                .foregroundStyle(on ? AnyShapeStyle(WhooshPalette.label) : AnyShapeStyle(WhooshPalette.secondaryLabel))
            if !on && t.unread > 0 {
                Text("\(t.unread)").whooshText(WhooshTypography.caption).foregroundStyle(WhooshPalette.tertiaryLabel)
                    .baselineOffset(WhooshTypography.caption.size / 2).contentTransition(.numericText())
            }
        }
        // drawn 40 tall, the line at its foot (`.tabs .on::after`, 2, on the hairline); touched 44 by the button over it
        .frame(height: PhoneMetrics.tabsHeight)
        .overlay(alignment: .bottom) {
            if on {
                Capsule().fill(WhooshPalette.label).frame(height: PhoneMetrics.tabLine)
                    .matchedGeometryEffect(id: "tab-line", in: thumb)
            }
        }
        .accessibilityHidden(true)
        .overlay {
            Button { PhoneTouchRecord.acted(); onTab(t.id) } label: { Color.clear.contentShape(Rectangle()) }
                .buttonStyle(.plain).frame(minWidth: PhoneMetrics.keyTarget, maxWidth: .infinity, minHeight: PhoneMetrics.roundButton)
                .accessibilityLabel(Words.text("%@, %lld unread", t.title, t.unread))   // the catalogue's own sentence (14 languages), never a typed word
                .accessibilityAddTraits(on ? [.isButton, .isSelected] : .isButton)
        }
        .animation(reduceMotion ? nil : WhooshMotion.tabThumb, value: current)
        .accessibilityElement(children: .combine)   // ONE element, the button's 44 box, carrying the caller's id (`iphone-inbox.tabs.N`)
    }
}

/// A round glass button (`.rb`): the press compresses it the same frame (Liquid Glass response).
struct GlassCircle: View {
    let symbol: String
    let side: CGFloat
    let label: String
    var action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: side * 0.42, weight: .semibold)).foregroundStyle(WhooshPalette.label)
                .frame(width: side, height: side).whooshGlass(in: Circle())
        }
        .buttonStyle(PressStyle()).accessibilityLabel(label)
    }
}

/// Feedback on the input frame: a press scales and brightens at once, no delay, no completion handler.
struct PressStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.scaleEffect(configuration.isPressed ? 0.94 : 1).brightness(configuration.isPressed ? 0.04 : 0)
            .onChange(of: configuration.isPressed) { was, now in if was && !now { PhoneTouchRecord.acted() } }
    }
}
