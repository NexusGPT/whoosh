import SwiftUI

/// The Mailboxes screen (screens 16 and 17 of the accepted design, layout D, look S1): the stack's root. 16: the chips (All, the first accounts with
/// the Mac's emblems, "+N"), Outbox first, the standard mailboxes, the labels, the smart folders. 17 ("Several accounts at once") is the same
/// surface in place: tick accounts, "Show selected" opens the inbox over them, Back from the inbox lands on 16. The keys (Back, Edit, Go to…,
/// Settings) are the frame's (MailboxesKeys); the top "Edit" is drawn here only while the frame does not draw it in a column.
public struct MailboxesPhone: View {
    /// Kept for the root's call (`MailboxesPhone(waits: true) { router.showInbox() }`); every way into the inbox is `MailboxesPhoneState.open`.
    var onOpen: () -> Void = {}
    /// UNIT L2.1 (the lead's order of 29 Nov; the owner's phone: `mbrow 31` in the start's first turn, this screen built under the inbox, every
    /// line, with core calls in its body): THE STACK'S ROOT WAITS. It draws its ground alone while the path is not empty and it was never on top,
    /// and builds its lists at the first of: the path empty (Back), a back swipe's grant (PhoneBackSwipe), or one main-queue hop after the start
    /// line is written (PhoneActLog's notice), so it stands built before a person can reach it. Once built it stays built (MailboxesBuild). The
    /// opened Duo's list pane (DuoPanesView) does not wait.
    var waits = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private let st = MailboxesPhoneState.shared
    private let build = MailboxesBuild.shared

    public init(waits: Bool = false, onOpen: @escaping () -> Void = {}) { self.waits = waits; self.onOpen = onOpen }

    public var body: some View {
        let _ = PhoneBodies.ran(.mailboxes)   // unit R2.2: this body's runs in the turn
        let lists = !waits || build.built || PhoneRouter.shared.nav.path.isEmpty   // L2.1: `built` read first: a built screen observes nothing more
        ZStack {
            PhoneGround.grouped.ignoresSafeArea()
            if lists {
                if st.mode == .accounts { MailboxesAccounts().transition(.opacity) } else { MailboxesBoxes().transition(.opacity) }
            }
        }
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: st.mode)
        .onAppear { PhoneBodies.ran(.mbmade) }   // unit S13.2: a Mailboxes screen made (each new one appears once; its init runs at every parent's run)
        .onChange(of: lists, initial: true) { _, now in if now, waits { build.now() } }   // L2.1: seen once (Back, or the Duo's pane), built for good
        .onReceive(NotificationCenter.default.publisher(for: MailboxesBuild.startWritten)) { _ in if waits { DispatchQueue.main.async { build.now() } } }   // L2.1: one hop after the start line
        .whooshAx("iphone-mailboxes.page")       // the page's own box: the closed Duo's check reads the head's top against it
    }
}

/// UNIT L2.1: whether the stack's root Mailboxes has built its lists; once true, for the life of the process. Observed by MailboxesPhone's body
/// alone; written by that body's two hooks and by the back swipe's grant (PhoneBackSwipe.gestureRecognizerShouldBegin).
@MainActor @Observable
final class MailboxesBuild {
    static let shared = MailboxesBuild()
    /// The notice PhoneActLog posts when the start line is written (the frame names no part: the same name is written there).
    nonisolated static let startWritten = Notification.Name("whoosh.phone.start-written")
    private(set) var built = false
    /// The lists are built now; a second call writes nothing observed.
    func now() { if !built { built = true } }
}

/// Screen 16.
struct MailboxesBoxes: View {
    private let m = AppModel.shared
    private let st = MailboxesPhoneState.shared

    var body: some View {
        let hidden = st.hidden
        let labels = MailboxesModel.labels()
        let smart = MailboxesModel.smartFolders(m)
        ZStack(alignment: .topTrailing) {
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    PhoneTitleLine(title: Words.text("Mailboxes")).whooshAx("iphone-mailboxes.head").mailboxesTitleTop()   // the frame's title line (PhoneTopLine.swift)
                    MailboxesChips(chips: MailboxesModel.chips(m, picked: st.picked)) { st.chip($0) }
                    MailboxesCard(lines: MailboxesModel.mailboxes(m, hidden: hidden, editing: st.editing)) { r in
                        MailboxesLine(row: r, editing: st.editing, hidden: hidden.contains(r.key)).equatable()   // S9.3: runs when its row, Edit or tick changes
                    }
                    MailboxesCaption(title: Words.text("Labels"), ax: "iphone-mailboxes.labels") { PhoneRouter.shared.openLabelsContacts() }
                    if labels.isEmpty {
                        Text(Words.text("No labels yet.")).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
                            .padding(.horizontal, PhoneMetrics.gutter * 2)
                    } else {
                        MailboxesCard(lines: labels) { r in MailboxesLine(row: r).equatable() }
                    }
                    if !smart.isEmpty {
                        MailboxesCaption(title: Words.text("Smart folders"))
                        MailboxesCard(lines: smart) { r in MailboxesLine(row: r).equatable() }
                    }
                    MailboxesCaption(title: "")
                    MailboxesCard(lines: MailboxesModel.doors) { r in MailboxesLine(row: r).equatable() }
                }
                .padding(.bottom, PhoneMetrics.listBottomRoom)
            }
            .scrollIndicators(.hidden)
            .phoneDuoTopBand(MailboxesKeys.surface, ground: PhoneGround.grouped)   // E2.9, E2.18: the band's edge and the Duo's top band follow this list's top
            MailboxesTopLink(word: st.editing ? "Done" : "Edit", ax: "iphone-mailboxes.edit") { st.toggleEditing() }
        }
    }
}

/// The title's top room: on the closed Duo the keys stand in the side column, the top line holds nothing, and the frame's own head (`PhoneHead.closedDuo`, duo.css
/// `.dhead{padding:22px ...}`, 44 since E1.1) already keeps the air above the title, so this screen adds NONE there (a second 12 put the title 12 points low); elsewhere the
/// title stands under the top line's band (`titleTop`).
struct MailboxesTitleTop: ViewModifier {
    @Environment(\.phoneFrame) private var frame

    func body(content: Content) -> some View {
        let inColumn = frame.columnEdge != nil && frame.columnPlace == .own && PhoneFrameKeys.keys(for: MailboxesKeys.surface) != nil
        content.padding(.top, inColumn ? 0 : PhoneMetrics.titleTop)
    }
}

extension View {
    func mailboxesTitleTop() -> some View { modifier(MailboxesTitleTop()) }
}

/// The top line's act at the right ("Edit", "Done"): drawn on the phone; on the closed Duo the frame draws the same act in its column and this
/// one is not drawn (a key the frame draws is never drawn a second time by the screen, docs/IPHONE-CONTRACT.md section 3).
struct MailboxesTopLink: View {
    let word: String
    let ax: String
    var act: () -> Void
    @Environment(\.phoneFrame) private var frame

    private var inColumn: Bool {
        frame.columnEdge != nil && frame.columnPlace == .own && PhoneFrameKeys.keys(for: MailboxesKeys.surface) != nil
    }

    var body: some View {
        if inColumn {
            Color.clear.frame(width: 0, height: 0)
        } else {
            // The frame's top line: the act as a word in the accent, no glass; its id is the act's id (`iphone-mailboxes.edit`, `.done`).
            PhoneTopLine(surface: MailboxesKeys.surface, acts: [PhoneTopAct(id: ax, word: word, action: { act() })])
                .phoneTopBand(surface: MailboxesKeys.surface)   // E1.3: the line on the page's own ground; the cards pass under it, never read through Edit
        }
    }
}

/// The phone's inbox navigation: Mailboxes is the root; the inbox opens on top of it at launch (J4.10 lands on "All Inboxes"), and the
/// stack, its sheets and the in-place search are `PhoneRootStack` (Sources/App/PhoneRootStack.swift). The iPhone app root hosts this view.
public struct InboxPhoneRoot: View {
    public init() {}
    public var body: some View { PhoneRootStack() }
}

extension View {
    @ViewBuilder func phoneBarHidden() -> some View {
        #if os(iOS)
        self.toolbar(.hidden, for: .navigationBar)
        #else
        self
        #endif
    }
}
