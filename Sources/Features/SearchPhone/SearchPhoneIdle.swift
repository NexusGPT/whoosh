import SwiftUI

/// Screen 18, the field tapped and nothing typed: the recent searches, the smart folders and the people, before any letter. Each line starts a
/// search on the same frame: a recent search fills the field, a smart folder runs its rule, a person makes the sender filter.
@MainActor
extension SearchPhoneModel {
    /// UNIT Q1.5: what the open's job read, landed after the first frame: the corpus (a page per tab), the labels, the smart folders as the core lists them
    /// and their counts, the recents, and the people of the mail on the phone, newest sender first, five at most.
    func openLanded(corpus c: [InboxRow], labels: [String], folders f: [SmartFolder], folderCounts: [String: Int], recents r: [String], people: [String]) {
        guard active else { return }
        PhoneActLog.mark(.landed)   // T6.1
        corpus = c; labelNames = labels; folders = f; recents = r
        SearchPhoneJob.keepFolderCounts(folderCounts)
        idlePeople = people   // T6.4: sorted by the job (idlePeople(of:)), never on the main thread
    }

    /// T6.4: the idle list's people, made off the main thread with the open's reads: the newest mail's sender first, each name once, at most
    /// SearchPhoneMetrics.idlePeople. The same expression the landing ran on the main thread before.
    nonisolated static func idlePeople(of corpus: [InboxRow]) -> [String] {
        var seen = Set<String>()
        return corpus.sorted { $0.receivedAtMs > $1.receivedAtMs }.map(\.senderName)
            .filter { !$0.isEmpty && seen.insert($0).inserted }.prefix(SearchPhoneMetrics.idlePeople).map { $0 }
    }

    /// A smart folder: its rule runs as the typed words.
    @discardableResult
    public func useFolder(_ index: Int) -> Bool {
        guard folders.indices.contains(index) else { return false }
        let f = folders[index]
        folderId = f.id; folderName = f.name; app.typed = ""; filters = SearchPhoneFilters(); menu = nil
        dirty = true; settle(); return true
    }

    /// A person: the sender filter is set to the name, the field stays empty.
    @discardableResult
    public func usePerson(_ index: Int) -> Bool {
        guard idlePeople.indices.contains(index) else { return false }
        filters.sender = idlePeople[index]
        filtersChanged(); return true
    }

    /// "LS" for "Linea Supply": the first letters of the first two words.
    static func initials(_ name: String) -> String {
        String(name.split(separator: " ").prefix(2).compactMap(\.first)).uppercased()
    }
}

struct SearchPhoneIdle: View {
    let model: SearchPhoneModel

    var body: some View {
        let _ = PhoneBodies.ran(.idle)   // unit R2.2: this body's runs in the turn
        SearchRestLayout(foot: model.listCover) {
            searchProbe()
            if !model.recents.isEmpty {
                header(Words.text("Recent"))
                ForEach(Array(model.recents.enumerated()), id: \.offset) { i, q in
                    line("clock.arrow.circlepath", q, "iphone-search.recent.\(i)", trailing: nil) { _ = model.useRecent(i) }
                }
            }
            if !model.folders.isEmpty {
                header(Words.text("Smart folders"))
                ForEach(Array(model.folders.enumerated()), id: \.element.id) { i, f in
                    line("magnifyingglass", f.name, "iphone-search.folder.\(i)", trailing: model.folderCount(f.id)) { _ = model.useFolder(i) }
                }
            }
            if !model.idlePeople.isEmpty {
                // the header and the faces row stand together: at rest they begin below the list's edge rather than pass behind the foot
                VStack(alignment: .leading, spacing: 0) {
                    header(Words.text("People"))
                    people
                }
                .searchRest()
                .background { Color.clear.whooshAx("iphone-search.idle.people.box") }
            }
        }
        .padding(.bottom, PhoneMetrics.edgeFade)      // nothing readable ends under the frame's fade above the raised field: the last line scrolls clear of it
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-search.idle")
    }

    private func header(_ title: String) -> some View {
        Text(title).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.tertiaryLabel).textCase(.uppercase)
            .padding(.horizontal, SearchPhoneMetrics.idleHeaderSide).padding(.top, WhooshSpacing.s6).padding(.bottom, SearchPhoneMetrics.idleHeaderBottom)   // kit.css `.sh`: 6 30 7
            .accessibilityAddTraits(.isHeader)
    }

    /// Frame 18's line (kit.css `.rec`): 12 between the sign and the words, 11 above and below, the words at the body size, the hairline across the foot of the line.
    private func line(_ symbol: String, _ text: String, _ id: String, trailing: String?, _ act: @escaping () -> Void) -> some View {
        Button(action: { if PhoneLinePress.allowed() { act() } }) {
            HStack(spacing: WhooshSpacing.s12) {
                // kit.css `.rec svg`: a 19 box holding a thin sign in the third ink (the sign itself about 13 pt, a firm stroke)
                Image(systemName: symbol).font(.system(size: SearchPhoneMetrics.idleSign, weight: .medium)).foregroundStyle(WhooshPalette.tertiaryLabel)
                    .frame(width: SearchPhoneMetrics.idleSignBox, height: SearchPhoneMetrics.idleSignBox)
                Text(text).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).lineLimit(1).frame(height: SearchPhoneMetrics.idleLineText)
                Spacer(minLength: 0)
                if let trailing { Text(trailing).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.tertiaryLabel) }      // kit.css `.rec small`: 13, the third ink, at the right
            }
            .padding(.horizontal, SearchPhoneMetrics.idleLineSide).padding(.vertical, SearchPhoneMetrics.idleLineVertical).frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())   // kit.css `.rec`: 11 18; the tap target is never under 44
            .overlay(alignment: .bottom) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2) }
        }
        .buttonStyle(SearchRowPressStyle()).accessibilityIdentifier(id)
    }

    /// The people as one line of initials and first names; a tap makes the sender filter.
    private var people: some View {
        ScrollView(.horizontal) {
            HStack(alignment: .top, spacing: WhooshSpacing.s16) {
                ForEach(Array(model.idlePeople.enumerated()), id: \.offset) { i, name in
                    Button { _ = model.usePerson(i) } label: {
                        VStack(spacing: WhooshSpacing.s4) {      // every cell the width of its circle (46), the name cut to it
                            // a person: the frame's round initials mark (PhonePersonMark)
                            PhonePersonMark(name: name, people: true)
                            Text(name.split(separator: " ").first.map(String.init) ?? name).whooshText(WhooshTypography.caption).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1).truncationMode(.tail).frame(width: PhoneMetrics.personMarkPeople)
                        }
                        .frame(minWidth: PhoneMetrics.roundButton, minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                    }
                    .buttonStyle(PressStyle()).accessibilityLabel(name).accessibilityIdentifier("iphone-search.person.\(i)")
                }
            }
            .padding(.horizontal, SearchPhoneMetrics.idleLineSide).padding(.top, WhooshSpacing.s8)      // kit.css `.ppl`: 8 18 4
        }
        .scrollIndicators(.hidden)
    }
}
