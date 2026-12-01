import SwiftUI

/// RULING E1.3 (the lead, 27 Nov; picture s409 e06 of build 04b100440: the opened Duo's list pane scrolled, its first line's words standing
/// under the top keys and the account emblems, words over words). The cause: the inbox's top keys are a bare overlay over the screen
/// (InboxPhoneScreen's `.overlay(alignment: .top) { InboxPhoneTop(...) }`), with no ground of their own, over a list that starts at the
/// pane's top; the list's lines scrolled up passed under the keys. The repair: a top line that floats over a scrolling page (an overlay or a
/// top safe-area inset) stands on THIS band, the page's own ground, OPAQUE, from the screen's top edge (the status area too) to the band's
/// foot, as the foot's ground stands under the foot keys (PhoneFootGround; the owner's rule of 8 Nov: no faded text, nothing read through a
/// key; the lead's ruling E1.3: no gradient). The list passes under it and no line is read through a key or an emblem. Takes no touch.
struct PhoneTopGround: View {
    let ground: Color

    var body: some View {
        ground
            .ignoresSafeArea(.container, edges: .top)
            .allowsHitTesting(false)
            .accessibilityHidden(true)
    }
}

extension View {
    /// The top line's band on its page's declared ground (PhoneFrameGrounds, the same source as the foot's ground), with its lower edge (E2.8).
    func phoneTopBand(surface: String) -> some View {
        background { PhoneTopGround(ground: PhoneFrameGrounds.ground(for: surface).color) }.overlay { PhoneTopEdge(scroll: surface) }
    }
    /// The same band on the ground the page draws itself (a page whose ground is its own, not its surface's: the person's page, the AI pages);
    /// `scroll`: the key its page's scroll view writes (phoneTopBandScroll), nil while the page writes none.
    func phoneTopBand(ground: Color, scroll: String? = nil) -> some View {
        background { PhoneTopGround(ground: ground) }.overlay { if let scroll { PhoneTopEdge(scroll: scroll) } }
    }
    /// E2.8: on a page's scroll view, the one Bool its band's edge follows: away from the top or not (PhoneTopScrollWriter).
    func phoneTopBandScroll(_ name: String) -> some View { modifier(PhoneTopScrollWriter(name: name)) }
    /// RULING E2.18 (E2.17): on a page's ScrollView, the Duo's top band of a page with no top line there: ONE line writes the page's Bool
    /// (PhoneTopScrollWriter) and lays PhoneDuoTopBand over the scroll's top.
    func phoneDuoTopBand(_ name: String, ground: Color) -> some View {
        phoneTopBandScroll(name).overlay(alignment: .top) { PhoneDuoTopBand(scroll: name, ground: ground) }
    }
    /// RULING E2.23 (the lead, 28 Nov): the same band on a page whose ground is a VIEW of layers (the quick start's step: its tint over the
    /// opaque stage), drawn by that very view, so the band shows what the page shows behind it. Generic, not AnyView: the ground keeps its
    /// type and identity (no erasure, no re-creation per pass).
    func phoneDuoTopBand<Ground: View>(_ name: String, @ViewBuilder ground: () -> Ground) -> some View {
        phoneTopBandScroll(name).overlay(alignment: .top) { PhoneDuoTopBand(scroll: name, ground: ground()) }
    }
}

/// RULING E2.18 (the lead, 28 Nov; s655 t1, the closed Duo's inbox after one drag: its lines ran to the screen's top edge, the first cut at
/// the glass). On the Duo (no top safe area, PhoneHead.topAir above 0), while its page stands away from its top, a band of the page's own
/// ground DUO_TOP_KEY_INK_PT tall with the foot's hairline at its foot; nothing at rest or while a pull to refresh holds the list below its
/// top (a negative offset: the Bool stays false), and nothing off the Duo. A leaf: it alone reads the Bool. It takes no touch.
struct PhoneDuoTopBand<Ground: View>: View {
    let scroll: String
    let ground: Ground
    @Environment(\.phoneFrame) private var frame
    @Environment(\.phonePane) private var pane
    @Environment(\.phoneStackToken) private var token
    var body: some View {
        if PhoneTopScroll.shared.isAway(PhoneTopScroll.key(scroll, pane: pane, token: token)) {
            if PhoneHead.topAir(frame) > 0 {
                ground.frame(maxWidth: .infinity).frame(height: CGFloat(WhooshConstants.DUO_TOP_KEY_INK_PT))
                    .overlay { PhoneFootEdge(edge: .bottom) }
                    .allowsHitTesting(false).accessibilityHidden(true)
            } else {
                // RULING E2.19 (the lead, 28 Nov; s678: the plain phone's scrolled Labels list faint behind the clock): the status bar's zone.
                // A line of no height at the scroll's top (the safe area's edge); its ground reaches the screen's top by layout (the foot band's
                // idiom upside down, PhoneFootBand.swift), the hairline at its foot. No inset read, no number.
                Color.clear.frame(height: 0).frame(maxWidth: .infinity)
                    .background(alignment: .bottom) { PhoneStatusBand(ground: ground) }
                    .allowsHitTesting(false).accessibilityHidden(true)
            }
        }
    }
}

/// RULING E2.22 (the lead, 28 Nov): the plain phone's band stretched to the screen's top by layout; its hairline ONLY where it has a height to
/// cover (the scroll's top is the safe area's top). Under a fixed top line (the open mail's ThreadTopLine stands above its conversation) the
/// stretch is 0: no second edge under the line's own (E2.8). One Bool, written when the stretch changes (a layout, never a frame).
struct PhoneStatusBand<Ground: View>: View {
    let ground: Ground
    @State private var reaches = false
    var body: some View {
        ground.overlay { if reaches { PhoneFootEdge(edge: .bottom) } }
            .ignoresSafeArea(.container, edges: .top)
            .onGeometryChange(for: Bool.self) { $0.size.height > 0.5 } action: { reaches = $0 }
    }
}

/// E2.8 and E2.9: the page's writer. `onScrollGeometryChange(for: Bool.self)` calls its action only when the Bool changes, so it writes at most
/// twice per scroll (leaving the top, coming back), never per frame. Its key is the page's name with the page's OWN place: its pane (the opened
/// Duo's list pane and the stack's half each name theirs, PhonePanes `.phonePane`) and its stack item's token (PhoneRootStack sets it per pushed
/// page), the same two the band's leaf reads, so two copies of one page (the opened Duo's two inboxes, a person's page over another) never share
/// a Bool. Leaving the screen it takes its own Bool back (false): nothing it wrote stays behind.
struct PhoneTopScrollWriter: ViewModifier {
    let name: String
    @Environment(\.phonePane) private var pane
    @Environment(\.phoneStackToken) private var token
    func body(content: Content) -> some View {
        let key = PhoneTopScroll.key(name, pane: pane, token: token)
        content
            .onScrollGeometryChange(for: Bool.self) { $0.contentOffset.y + $0.contentInsets.top > PhoneTopScroll.away } action: { _, now in
                PhoneTopScroll.shared.note(key, away: now)
            }
            .onDisappear { PhoneTopScroll.shared.note(key, away: false) }
    }
}

/// RULING E2.8 (the lead, 28 Nov; s434 e04 and e05: a list line cut through its letters at the band's lower edge): the band's lower edge, the
/// foot's hairline (PhoneFootEdge, the inbox rows' separator tokens) laid at its bottom, ONLY while its page stands scrolled away from its top;
/// at rest nothing stands between the top keys and the title. A leaf: it alone reads the page's Bool, so a change draws this view again,
/// never the frame's root.
struct PhoneTopEdge: View {
    let scroll: String
    @Environment(\.phonePane) private var pane
    @Environment(\.phoneStackToken) private var token
    var body: some View {
        if PhoneTopScroll.shared.isAway(PhoneTopScroll.key(scroll, pane: pane, token: token)) { PhoneFootEdge(edge: .bottom) }
    }
}

/// E2.8: which pages stand scrolled away from their top, by the key their scroll view writes (phoneTopBandScroll). Plain set of keys; a write
/// that changes nothing writes nothing (the Bool's own change is the only caller).
@MainActor @Observable
final class PhoneTopScroll {
    static let shared = PhoneTopScroll()
    /// How far past its top a page must stand to count as scrolled (half a point: the list's rest is 0).
    nonisolated static let away: CGFloat = 0.5
    private(set) var keys: Set<String> = []
    func isAway(_ key: String) -> Bool { keys.contains(key) }
    /// One page's own key: its name, its pane, its stack item (E2.9).
    nonisolated static func key(_ name: String, pane: String?, token: Int?) -> String { name + "|" + (pane ?? "") + "|" + (token.map { String($0) } ?? "") }
    func note(_ key: String, away now: Bool) {
        guard now != keys.contains(key) else { return }
        if now { keys.insert(key) } else { keys.remove(key) }
    }
}
