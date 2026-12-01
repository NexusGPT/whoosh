import SwiftUI

/// The palette folded into the field (layout D, "the field searches, asks and runs commands"): a command whose name holds the typed words is listed
/// first among the results, in the palette's own words (`PalettePhoneCatalog`), and a tap runs it with the palette's own act (`runOutside`). "Move to
/// another account" opens a card of accounts over the field; the other commands run at once and the search closes, so the result meets the inbox.
@MainActor
extension SearchPhoneModel {
    /// The commands the typed words name: a command's title holds them, accents and case ignored. Two letters at least.
    func readCommands() {
        let q = app.typed.trimmingCharacters(in: .whitespaces)
        guard q.count >= 2 else { commands = []; return }
        commands = commandPool.filter { $0.title.range(of: q, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
    }

    @discardableResult
    func runCommand(_ index: Int) -> Bool {
        settle()
        guard commands.indices.contains(index) else { return false }
        commandSays = ""
        switch PalettePhoneModel.shared.runOutside(commands[index]) {
        case .pickAccount: moving = true
        case .refused(let words): commandSays = words
        case .screen(let name):
            if name == "iphone-search" { keyboardUp = true } else { _ = close(); app.overlay = name }
        case .done: _ = close()
        }
        return true
    }

    /// A pick in the account card: the focused mail moves there and the search closes; a refusal is said in the card's line and the card stays.
    @discardableResult
    func moveTo(_ index: Int) -> Bool {
        let list = PhoneAccounts.all(app)
        guard moving, list.indices.contains(index), let id = app.focusedMessageId else { return false }
        guard app.perform(.moveToAccount(messageIds: [id], accountId: list[index].id)) else {
            commandSays = app.lastFailure?.reasonWords ?? PalettePhoneWords.noMail; return true
        }
        moving = false
        return close()
    }

    @discardableResult
    func closeMove() -> Bool { guard moving else { return false }; moving = false; commandSays = ""; return true }
}

/// "Commands": the lines the typed words name, above the results. Each is a 56 pt line: its sign, its name, where it leads (the palette's detail).
struct SearchPhoneCommandLines: View {
    let model: SearchPhoneModel

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(PaletteMacWords.commandsHeader).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.tertiaryLabel)
                .textCase(.uppercase)
                .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s8).padding(.bottom, WhooshSpacing.s6)
                .accessibilityAddTraits(.isHeader)
            ForEach(Array(model.commands.enumerated()), id: \.element.id) { i, c in
                Button { guard PhoneLinePress.allowed() else { return }; _ = model.runCommand(i) } label: {
                    HStack(spacing: WhooshSpacing.s12) {
                        Image(systemName: c.symbol).font(.system(size: PhoneMetrics.tileGlyphSmall, weight: .regular)).foregroundStyle(WhooshPalette.label)
                            .frame(width: PhoneMetrics.tileSmall, height: PhoneMetrics.tileSmall)
                            .background(RoundedRectangle(cornerRadius: PhoneMetrics.tileRadiusSmall, style: .continuous).fill(PhoneGround.trackFill))
                        VStack(alignment: .leading, spacing: 0) {
                            Text(c.title).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label).lineLimit(1)
                            if !c.detail.isEmpty, c.detail.trimmingCharacters(in: .whitespaces).caseInsensitiveCompare(c.title.trimmingCharacters(in: .whitespaces)) != .orderedSame { Text(c.detail).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1) }
                        }
                        Spacer(minLength: 0)
                    }
                    .padding(.horizontal, PhoneMetrics.gutter).frame(maxWidth: .infinity, minHeight: PhoneMetrics.accountRow, alignment: .leading).contentShape(Rectangle())
                }
                .buttonStyle(SearchRowPressStyle())
                .accessibilityIdentifier("iphone-search.commands.\(i)")
            }
            if !model.commandSays.isEmpty && !model.moving {
                Text(model.commandSays).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.warning)
                    .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s4)
                    .accessibilityIdentifier("iphone-search.commands.says")
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-search.commands")
    }
}

/// "Move to which account": a glass card over the field, one 44 pt line per account; a pick moves the focused mail. Escape and Close put it away.
struct SearchPhoneMoveCard: View {
    let model: SearchPhoneModel

    var body: some View {
        let accounts = PhoneAccounts.all(model.app)
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Text(PaletteMacWords.accountsPlaceholder).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                Spacer(minLength: WhooshSpacing.s8)
                Button { _ = model.closeMove() } label: {
                    Text(PalettePhoneWords.close).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.accent)
                        .frame(minWidth: PhoneMetrics.roundButton, minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-search.move.close")
            }
            .padding(.leading, PhoneMetrics.gutter).padding(.trailing, WhooshSpacing.s4)
            ScrollView {
                LazyVStack(spacing: 0) {
                    ForEach(Array(accounts.enumerated()), id: \.element.id) { i, a in
                        Button { guard PhoneLinePress.allowed() else { return }; _ = model.moveTo(i) } label: {
                            HStack(spacing: WhooshSpacing.s12) {
                                PhoneAccountMark(account: a)
                                Text(a.name).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).lineLimit(1)
                                Spacer(minLength: WhooshSpacing.s8)
                                Text(a.address).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                            }
                            .padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PhoneMetrics.mailboxRow).contentShape(Rectangle())
                        }
                        .buttonStyle(SearchRowPressStyle())
                        .accessibilityIdentifier("iphone-search.move.\(i)")
                    }
                }
            }
            .scrollIndicators(.hidden).frame(maxHeight: SearchPhoneMetrics.pickerMaxHeight)
            if !model.commandSays.isEmpty {
                Text(model.commandSays).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.warning)
                    .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s6)
                    .accessibilityIdentifier("iphone-search.move.says")
            }
        }
        .padding(.vertical, WhooshSpacing.s4)
        .whooshGlass(in: RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius, style: .continuous))
        .padding(.horizontal, PhoneMetrics.gutter)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-search.move")
    }
}
