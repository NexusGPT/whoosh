import SwiftUI

/// The two marks every phone list draws, under look S1 (the lead's frame recipe, point 1; the drawings' kit `.em` and `.pp i`).
///
/// An ACCOUNT on a line (a mail line, From, a list of accounts, a suggestion): the account's emblem at the list size, the Mac's AccountMark at
/// `.sidebar` (ACCOUNT_RING_MIN_PX, the drawn row column of 20, as PhoneRow draws it). Never the large ring tile: PhoneTile stays only where a
/// drawing shows the large emblem (the account page's header).
struct PhoneAccountMark: View {
    let account: PhoneAccount

    var body: some View {
        AccountMark(name: account.name, address: account.address, colour: account.colour, icon: account.icon, size: PhoneMetrics.accountMarkLine,
                    needsAttention: account.needsAttention)
    }
}

/// A PERSON (the contacts list, search's people, a person's page, a suggestion's left mark): a ROUND initials mark. Drawn `.pp i`: a circle of
/// 38 on the quiet chip fill (`--chip`, the Mac's `fill`), one or two initials semibold in the second ink (`--ink2`, `secondaryLabel`); the
/// person's page shows the same mark larger (drawn 76). A VIP's star stands after the name in the amber token (`warning`), never on the mark.
/// The drawn 14 pt initials take the phone scale's nearest size (footnote, 13); the large mark takes title3.
/// A row of people (the idle search's people, kit.css `.ppl i{width:46px;height:46px;font:600 16px}`) takes the third form, `people: true`.
struct PhonePersonMark: View {
    let name: String
    var large = false
    var people = false

    private var side: CGFloat { large ? PhoneMetrics.personMarkLarge : (people ? PhoneMetrics.personMarkPeople : PhoneMetrics.personMark) }
    private var initials: TextStyleToken { large ? PhoneType.title3 : (people ? PhoneType.callout : PhoneType.footnote) }   // `.ppl i` 600 16: callout, emphasized

    var body: some View {
        ZStack {
            Circle().fill(WhooshPalette.fill)
            Text(RowFacts.initials(name)).phoneText(initials, emphasized: true)
                .foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
        }
        .frame(width: side, height: side)
        .accessibilityHidden(true)
    }
}

/// The account mark's size on a line, one named value (lead's ruling, 20 Nov: 20, as the drawing draws it; the recipe's 16 was wrong against it).
/// Drawn: docs/design/boards/iphone-screens-s1 k.mjs `em` (`emblem(account(k), 20, ...)`) and brand.css `.row` (its emblem column, 20px). It is
/// AccountMark's `.sidebar` size, ACCOUNT_RING_MIN_PX (20). Here and not in PhoneMetrics.swift, which is at its 120-line cap.
extension PhoneMetrics {
    static let accountMarkLine = AccountMarkSize.sidebar
    /// A person's mark in a row of people (the idle search list): kit.css `.ppl i`, 46 (the list form `.pp i` is 38, the page's 76).
    static let personMarkPeople: CGFloat = 46
}
