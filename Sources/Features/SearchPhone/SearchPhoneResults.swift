import SwiftUI

/// The results region: what the list shows in place of the inbox rows while a search is open. Idle shows the recent searches, the smart folders and the
/// people (screen 18); the first answer shows quiet bars in the row's own anatomy; results show the count line, the commands, the matches, the related
/// mail and the closed line (screens 19 and 20); no result says so (screen 21). The rows already shown stay while a newer answer is on its way, so
/// typing never blanks the list.
struct SearchPhoneResults: View {
    let model: SearchPhoneModel
    /// The foot over the list's lower end: nothing stands over it (ruling R13: the chips strip is the bar's inset under the list); the foot's one edge is the list's end.
    private var foot: CGFloat { model.listCover }
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    var body: some View { let _ = PhoneBodies.ran(.results)   // unit R2.2: this body's runs in the turn (on the body's own line: the file stands at its 200)
        ScrollViewReader { proxy in
        ScrollView {
            SearchRestLayout(foot: foot) {
                searchProbe()
                content
                // the meaning model's card is the last row of the list's content: it scrolls with the results, never stands fixed over them; at rest it stands whole above the foot's edge or begins below it
                if model.meaningLineVisible { SearchPhoneMeaningCard(model: model).padding(.top, WhooshSpacing.s8).transition(.opacity).searchRest() }
            }
                .padding(.bottom, WhooshSpacing.s12).background { Color.clear.whooshAx("iphone-search.list.content") }      // the content's own box (its height and offset, read by the probe); the foot is the list's bottom inset (SearchPhoneScreen): the last line clears it by itself
                .animation(reduceMotion ? nil : WhooshMotion.newRow, value: model.phase)
        }
        .overlay(alignment: .bottom) { Color.clear.frame(height: max(foot, 1)).allowsHitTesting(false).whooshAx("iphone-search.edge") }   // the foot's one edge
        .scrollIndicators(.hidden).phoneDuoTopBand(SearchPhoneKeys.surface, ground: PhoneGround.list)   // E2.18: the Duo's top band while scrolled
        .searchNoBottomEdgeBlur()      // the chips line and the field stand on the page's own ground: no system edge blur band over the list's lower end (dark: a lighter strip)
        .scrollDismissesKeyboard(.interactively)
        .onChange(of: model.revealNonce) { _, _ in if let id = model.revealRow { proxy.scrollTo(id) } }      // no anchor: the least scroll that shows the row whole, none when it already is
        }
        .whooshAx("iphone-search.list")   // the phone's `measure` reads only frames .whooshAx publishes (phone round 6: 0 elements walked for this id)
        .accessibilityIdentifier("iphone-search.list")   // the same id, written where the static check of every control's id reads it
    }
    @ViewBuilder private var content: some View {
        switch model.phase {
        case .idle: SearchPhoneIdle(model: model)
        case .searching where model.results.isEmpty: if model.placeholderDue { SearchPhoneSkeleton() }   // Q2.2: only after the ledger's wait
        case .none: SearchPhoneNone(model: model)
        default: list
        }
    }

    /// The count line with Filter and Save, the commands the words name, the matches, "Related" and the related mail, the closed line "All other mail"
    /// (which opens the rest) and, while the index is being made, its quiet line (SPEC A150; screen 20). Three parts, in that order.
    private var list: some View {
        let rs = model.results
        let m = AppModel.shared
        let terms = model.rowTerms
        return VStack(alignment: .leading, spacing: 0) {
            SearchPhoneHeader(model: model, line: model.countLine)
            if !model.notes.isEmpty {
                Text(model.notes.joined(separator: " \u{B7} ")).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                    .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, WhooshSpacing.s8)
                    .accessibilityIdentifier("iphone-search.notes")
            }
            if !model.commands.isEmpty { SearchPhoneCommandLines(model: model) }
            let upper = min(rs.count, model.upperCount)           // the rows above the closed line: the matches, then the related mail
            if model.showsNoMatch && model.commands.isEmpty { SearchPhoneNoMatch(model: model) }       // no match and nothing related: the sentence, the closed line under it
            upperRows(upper, rs, m, terms)
            if model.showsMore {
                SearchPhoneMoreLine(model: model, framed: model.showsNoMatch).padding(.top, upper > 0 ? WhooshSpacing.s8 : 0)
                if model.restOpen { section(rs.indices.dropFirst(upper), rs, m, terms) }
            }
            SearchPhoneIndexLine()
        }
    }

    /// The matches, the section line "Related" and the related mail, in the engine's order: the line stands where the first related mail stands, or at
    /// the end when no related mail follows the matches.
    private func upperRows(_ upper: Int, _ rs: [SearchResult], _ m: AppModel, _ terms: [String]) -> some View {
        let matched = min(model.matchedCount, upper), divider = model.dividerTitle
        return LazyVStack(alignment: .leading, spacing: 0) {
            ForEach(0..<upper, id: \.self) { i in
                if i == matched, let divider { SearchPhoneDivider(title: divider) }
                resultRow(i, rs, m, terms)
            }
            if matched >= upper, !model.showsNoMatch, let divider { SearchPhoneDivider(title: divider) }      // frame 21: no caption over the closed line on the no-match page
        }
    }

    private func resultRow(_ i: Int, _ rs: [SearchResult], _ m: AppModel, _ terms: [String]) -> some View {
        // SB2.1: a touch that travelled beyond the tap's slack opens nothing (SearchResultTouch, SearchPhoneRows.swift); a tap, VoiceOver's
        // activation and the door (SearchPhoneFeature) open at once
        Button { if SearchResultTouch.travelled() { SearchResultTouch.dropped &+= 1 } else { SearchResultTouch.taps &+= 1; model.openResult(i) } } label: {
            SearchPhoneRow(result: rs[i], account: PhoneAccounts.of(rs[i].row.accountId, in: m), terms: terms)
        }
        .buttonStyle(SearchRowPressStyle())
        .transition(.opacity)
        .id(rs[i].row.messageId)
        .accessibilityIdentifier("iphone-search.results.\(i)")
        .onAppear { SearchResultTouch.install() }   // SB2.1: the window's touch watch, once
    }

    private func section(_ idx: some Sequence<Int>, _ rs: [SearchResult], _ m: AppModel, _ terms: [String]) -> some View {
        LazyVStack(alignment: .leading, spacing: 0) {
            ForEach(Array(idx), id: \.self) { i in resultRow(i, rs, m, terms) }
        }
    }
}

/// The count line of the board (`.cntrow`): "2 matches · 4 related" at the left, the Filter sign and Save at the right. On the closed Duo the frame
/// draws Filter and Save in its column, so only the count stands here.
struct SearchPhoneHeader: View {
    let model: SearchPhoneModel
    let line: String

    var body: some View {
        HStack(spacing: WhooshSpacing.s8) {
            Text(line).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)      // frames 19 to 21: 13 pt, the second ink (measured at local8)
                .accessibilityIdentifier("iphone-search.count")
            Spacer(minLength: WhooshSpacing.s8)
            if !SearchPhoneKeys.columnUp {
                Button { _ = model.toggleFilters() } label: {
                    Image(systemName: "line.3.horizontal.decrease").font(.system(size: PhoneType.headline.size, weight: .regular))
                        .foregroundStyle(model.filtersOpen ? WhooshPalette.selection : WhooshPalette.accent)
                        .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Filter")).accessibilityAddTraits(model.filtersOpen ? .isSelected : [])
                .accessibilityIdentifier("iphone-search.filter")
                if model.canSave {
                    Button { model.startSaving() } label: {
                        Text(Words.text("Save")).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.accent)
                            .padding(.horizontal, WhooshSpacing.s8).frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                    }
                    .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Save as smart folder")).accessibilityIdentifier("iphone-search.save")
                }
            }
        }
        .padding(.leading, PhoneMetrics.gutter).padding(.trailing, WhooshSpacing.s8)
        .frame(height: SearchPhoneMetrics.countBlock, alignment: .bottom).padding(.bottom, SearchPhoneMetrics.countBottom)
        .overlay(alignment: .bottom) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2) }      // the board's hairline under the count line
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-search.header")
    }
}

/// Nothing found: the sign, "No match", its sentence and the closed line stand under the count (screen 21); the lines that explain a reading (a filter
/// word not understood) follow. A command the words name stands in place of the sentence: the field also runs commands.
struct SearchPhoneNone: View {
    let model: SearchPhoneModel
    var body: some View {
        VStack(spacing: 0) {
            SearchPhoneHeader(model: model, line: model.countLine)
            if !model.commands.isEmpty { SearchPhoneCommandLines(model: model) } else { SearchPhoneNoMatch(model: model) }
            if !model.notes.isEmpty {
                Text(model.notes.joined(separator: " \u{B7} ")).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                    .multilineTextAlignment(.center).padding(.horizontal, PhoneMetrics.gutter)
            }
            if model.showsMore { SearchPhoneMoreLine(model: model, framed: true) }
        }
        .frame(maxWidth: .infinity)
    }
}

/// The first answer is on its way: soft bars in the row's anatomy (tile, sender, time, subject), still, no loop.
struct SearchPhoneSkeleton: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: WhooshSpacing.s8) {
                Text(Words.text("Searching")).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                Text(Words.text("· All %lld accounts", PhoneAccounts.all(AppModel.shared).count))
                    .phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.tertiaryLabel)
            }
            .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, WhooshSpacing.s8)
            ForEach(0..<SearchPhoneMetrics.skeletonBars.count, id: \.self) { i in
                let w = SearchPhoneMetrics.skeletonBars[i]
                ZStack(alignment: .topLeading) {
                    VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
                        HStack { bar(w.sender); Spacer(); bar(w.time) }
                        bar(w.subject)
                        bar(w.subject * 0.7)
                    }
                    .padding(.leading, PhoneMetrics.rowLeading).padding(.trailing, PhoneMetrics.gutter)
                    .padding(.top, PhoneMetrics.rowTop + WhooshSpacing.s4).padding(.bottom, PhoneMetrics.rowBottom)
                    RoundedRectangle(cornerRadius: PhoneMetrics.tileRadius, style: .continuous).fill(WhooshPalette.fill)
                        .frame(width: PhoneMetrics.tile, height: PhoneMetrics.tile).offset(x: PhoneMetrics.tileX, y: PhoneMetrics.tileY)
                }
            }
        }
        .containerRelativeFrame(.vertical, alignment: .top)      // the skeleton fills the pane down to the list's bottom edge
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Words.text("Searching"))
        // the measured id (FrameProbe): on the phone the socket's `measure` reads only the frames these views publish, never the accessibility tree
        // (main phone round 5: "0 accessibility elements walked" for a plain accessibility id)
        .whooshAx("iphone-search.skeleton")
        .accessibilityIdentifier("iphone-search.skeleton")   // the same id, written where the static check of every control's id reads it
    }

    private func bar(_ w: CGFloat) -> some View {
        RoundedRectangle(cornerRadius: SearchPhoneMetrics.skeletonBarHeight / 2, style: .continuous).fill(WhooshPalette.fill)
            .frame(width: w, height: SearchPhoneMetrics.skeletonBarHeight)
    }
}

private extension View {
    /// The list's bottom edge effect is the system's soft blur over what lies under a bar; here the foot's own ground (the page's palette ground) is the only ground.
    @ViewBuilder func searchNoBottomEdgeBlur() -> some View {
        if #available(iOS 26.0, macOS 26.0, *) { scrollEdgeEffectHidden(true, for: .bottom) } else { self }
    }
}
