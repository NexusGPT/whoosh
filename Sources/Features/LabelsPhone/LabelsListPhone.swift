import SwiftUI

/// The first page (screen 44): the labels in two sections, Tabs (the built-in categories) and Yours (your labels in tree order, each with its
/// pin), the find field when the foot's field is pressed, Edit with its handles. The Mailboxes screen's Labels row opens it; a row pushes that label's page. Its way out, its Edit, its
/// field and its New label are the frame's keys (LabelsPhoneKeys); the Edit is drawn here on the phone, under the key's id.
struct LabelsListPhone: View {
    private let m = AppModel.shared
    private let state = LabelsContactsPhoneState.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let _ = state.revision
        let _ = m.mailRevision          // the unread figures are read from the core here: drawn again when the mail changes
        let rows = m.core.labels()
        let tree = LabelTree(rows: rows)
        let byId = Dictionary(rows.map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        let needle = state.find.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let tabs = rows.filter { $0.kind == .builtIn && Self.fits($0, needle) }
        let yours = tree.ordered().compactMap { byId[$0.id] }.filter { $0.kind == .owner && Self.fits($0, needle) }
        ZStack(alignment: .top) {
            PhoneGround.grouped.ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {       // the board stacks the top line, the title, the caption and the card with no gap of their own
                    topBar
                    PhoneTitleLine(title: LabelsWords.labels)
                    if !needle.isEmpty { newNamed(needle, rows) }
                    if let failure = state.pinFailure {
                        PhoneNote(words: failure, tint: AnyShapeStyle(WhooshPalette.warning)).accessibilityIdentifier("iphone-labels-contacts.list.failure")
                    }
                    if rows.isEmpty { PhoneNote(words: Words.text("No labels yet.")) }
                    if !tabs.isEmpty {
                        PhoneSectionTitle(LabelsPhoneWords.tabs, caps: true)
                        PhoneGroupCard { rowsOf(tabs, tree) }
                    }
                    if !yours.isEmpty {
                        PhoneSectionTitle(LabelsPhoneWords.yours, caps: true)
                        PhoneGroupCard { rowsOf(yours, tree) }
                    }
                }
                .coordinateSpace(name: LabelDrag.space)            // one space for the tabs and yours: a tab is dragged among the tabs
                .onPreferenceChange(LabelRowFrames.self) { state.frames = $0 }
                .padding(.bottom, PhoneMetrics.listBottomRoom)
                .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.editing)
            }
            .phoneDuoTopBand(LabelsContactsPhoneState.surface + ".list", ground: PhoneGround.grouped)   // E2.18: the Duo's top band while scrolled (PhoneDuoTopBand)
            .scrollIndicators(.hidden)
        }
        .onAppear { WelcomeSorting.refresh() }     // the engine tag reads the AI settings' store, read once from the core
        .phoneBarHidden()
        .labelsPageMark(LabelsContactsPhoneState.pageKey(nil))      // the list's rest facts (LabelsPhoneRest.swift)
    }

    // MARK: the top

    private var topBar: some View {
        LabelsTopBar(left: PhoneTopAct(id: LabelsPhoneKeys.id(.tools, 0), word: state.editing ? "Done" : "Edit") { state.toggleEditing() },
                     note: PhoneTopNote(id: "iphone-labels-contacts.list.engine", words: LabelsPhoneWords.sortedBy(LabelsPhoneWords.engine(m))))
    }

    /// The words typed in the foot's field (LabelsPhoneKeys, unit L1.2) filter the list; when no label is called so, this card offers one of
    /// that name. The list draws no field of its own: the foot's holds the caret and the keyboard.
    @ViewBuilder private func newNamed(_ needle: String, _ rows: [MailLabel]) -> some View {
        if !rows.contains(where: { $0.name.lowercased() == needle }) {
            PhoneGroupCard {
                Button { guard PhoneLinePress.allowed() else { return }; _ = state.newLabel(m, name: state.find) } label: {
                    HStack(spacing: WhooshSpacing.s12) {
                        Image(systemName: "plus").foregroundStyle(WhooshPalette.accent).frame(width: LabelsPhoneMetrics.colourDot)
                        Text(LabelsPhoneWords.createNamed(state.find.trimmingCharacters(in: .whitespacesAndNewlines)))
                            .foregroundStyle(WhooshPalette.label).lineLimit(1)
                        Spacer(minLength: 0)
                    }
                    .phoneText(PhoneType.body).phoneGroupRow().contentShape(Rectangle())
                }
                .buttonStyle(PhoneRowPress()).accessibilityIdentifier("iphone-labels-contacts.list.new")
            }
        }
    }

    // MARK: the rows

    private static func fits(_ l: MailLabel, _ needle: String) -> Bool { needle.isEmpty || l.name.lowercased().contains(needle) }

    @ViewBuilder private func rowsOf(_ labels: [MailLabel], _ tree: LabelTree) -> some View {
        ForEach(Array(labels.enumerated()), id: \.element.id) { i, l in
            LabelListRowPhone(label: l, depth: tree.depth(l.id), lifted: state.lifted == l.id,
                              drop: state.over?.rowId == l.id ? state.over?.zone : nil, drag: dragGesture(l),
                              onOpen: { state.push(.label(l.id)) }, onPin: { _ = state.setPinned(l.id, !l.pinned, m) })
                .overlay(alignment: .top) { if i > 0 { PhoneHair() } }      // drawn over the row's top edge, no height of its own (the pitch is the row's 46)
                .reportLabelFrame(l.id)
        }
    }

    private func dragGesture(_ l: MailLabel) -> some Gesture {
        DragGesture(minimumDistance: WhooshSpacing.s6, coordinateSpace: .named(LabelDrag.space))
            .onChanged { v in state.drag(l.id, at: v.location, frames: state.frames) }
            .onEnded { v in _ = state.drop(l.id, at: v.location, frames: state.frames, m) }
    }
}
