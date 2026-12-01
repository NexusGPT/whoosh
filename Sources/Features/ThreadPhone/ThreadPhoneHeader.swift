import SwiftUI

/// "Name" of the recipients without their addresses: `["Nina Okafor <nina@x>", "bob@y"]` is "Nina Okafor, bob@y".
func threadNames(_ list: [String]) -> String { list.map { $0.components(separatedBy: " <").first ?? $0 }.joined(separator: ", ") }

/// `.subj`: the subject (23 pt bold), then the mail's label as a chip and "Why here?" in the accent.
struct ThreadSubject: View {
    @Environment(\.threadPageBox) private var page
    let thread: ReaderThread
    let label: String?
    /// The room above the title: `.subj{padding:6px …}` on the phone, `.mailm .subj{padding-top:22px}` when the Duo's column draws the top
    /// (duo.css:15, C2 and the opened mail pane), `.dtp .mailm .subj{padding-top:4px}` in the upright split's top half (duo.css:65).
    var top: CGFloat = WhooshSpacing.s6
    /// The title's type: ThreadMetrics.subject on the phone, ThreadMetrics.subjectDuo on the Duo's mail (duo.css:15).
    var style: TextStyleToken = ThreadMetrics.subject
    let why: () -> Void

    /// Half the room between the words' line and Apple's 44 pt target: added for the touch, taken back for the layout.
    static var whyReach: CGFloat { reach(PhoneType.footnote.lineHeight) }
    /// The room each side that brings a line of `height` to Apple's 44 pt target, added for the touch and taken back for the layout.
    static func reach(_ height: CGFloat) -> CGFloat { max(0, (PhoneMetrics.roundButton - height) / 2) }

    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
            // Drawn `.subj h4` (iphone-screens-s1 index.html: 700 23px/1.2, letter-spacing -.012em, picked style S1): proportional figures.
            // whooshText sets tabular figures (monospacedDigit), wider than the drawing's, the one difference from the drawn rule (the title
            // broke after "print run:" where the drawing breaks after "12,000").
            Text(thread.subject).font(style.font(emphasized: false)).tracking(style.tracking)
                .lineSpacing(style.extraLeading)
                // the title's line box in global points, for the socket: the owner's Duo picture (16:47) had it 11 from the screen's top
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { guard page.shown else { return }; ThreadDrawn.titleY = $0.minY; ThreadDrawn.titleH = $0.height }
                .padding(.vertical, style.extraLeading / 2)
                .foregroundStyle(WhooshPalette.label)
                .fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
                .accessibilityAddTraits(.isHeader)
                // the title's box for the socket's `measure` (the frame's cases duopanes-top, duoupright read it by this id), in both forms
                .whooshAx("iphone-thread.title")
            HStack(spacing: WhooshSpacing.s10) {
                if let label {
                    Text(label).whooshText(ThreadMetrics.chip).foregroundStyle(WhooshPalette.secondaryLabel)
                        .padding(.horizontal, WhooshSpacing.s8).padding(.vertical, ThreadMetrics.chipPadV)
                        .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: WhooshRadius.control, style: .continuous))
                        .accessibilityIdentifier("iphone-thread.label-chip")
                }
                // Drawn `.subj h4{margin:0 0 8px}` then `.why{font-size:13px}` on the chip's line: the line is the words' own height, 8 under the
                // title (the lead's same-scale reading: "Why here?" stood about 35 under the title, drawn about 20). The 44 pt reach stays: the
                // padding that makes it is taken back from the layout (`whyReach`), so it reaches over the gap without pushing the line down.
                Button(action: why) {
                    Text(ThreadPhoneWords.whyHere).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.accent)
                        .padding(.vertical, Self.whyReach).contentShape(Rectangle()).padding(.vertical, -Self.whyReach)
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-thread.why")
            }
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { guard page.shown else { return }; ThreadDrawn.chips = $0 }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        // `.subj{padding:6px 18px 12px}` (iphone-screens-s1 index.html): 12 under the label line before the Summary card (the lead's same-scale
        // reading on f5d01f4c8: built 1.5, drawn 11.5)
        .padding(.horizontal, ThreadMetrics.side).padding(.top, top).padding(.bottom, ThreadMetrics.subjectBottom)
    }
}

/// `.mh`: the account's emblem, the sender's name and "to me · 09:12". The whole line is one control: a tap opens the header (screen 24).
struct ThreadSenderLine: View {
    @Environment(\.threadPageBox) private var page
    let thread: ReaderThread
    let account: PhoneAccount
    let unread: Bool
    let open: Bool
    let toggle: () -> Void

    var body: some View {
        Button(action: toggle) {
            HStack(spacing: WhooshSpacing.s10) {
                // The emblem at its own size, the name 10 after it (drawing 23 `.mh{gap:10px}`; the lead's same-scale reading: emblem at x 28
                // and name at x 48 drawn, x 35 and x 62 built, when the mark stood centred in a 34 pt box).
                AccountMark(name: account.name, address: account.address, colour: account.colour, icon: account.icon, size: .compact,
                            needsAttention: account.needsAttention)
                VStack(alignment: .leading, spacing: 0) {
                    Text(thread.sender).whooshText(ThreadMetrics.sender).foregroundStyle(WhooshPalette.label).lineLimit(1)
                    Text(ThreadPhoneWords.toMe(thread.time)).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                }
                Spacer(minLength: WhooshSpacing.s6)
                if unread { Circle().fill(WhooshPalette.accent).frame(width: PhoneMetrics.unreadDot, height: PhoneMetrics.unreadDot).accessibilityHidden(true) }
            }
            // `.mh{display:flex;align-items:center}`: the row is its content's height (the C2 reading: a 44 floor put the name 2.5 low); the
            // 44 reach is added for the touch and taken back from the layout, as the Why line's
            .padding(.vertical, ThreadSubject.reach(ThreadMetrics.senderRow)).contentShape(Rectangle()).padding(.vertical, -ThreadSubject.reach(ThreadMetrics.senderRow))
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { guard page.shown else { return }; ThreadDrawn.head = $0 }
        }
        .buttonStyle(PressStyle())
        .accessibilityValue(open ? "open" : "folded")
        .accessibilityIdentifier("iphone-thread.sender")
    }
}

/// `.kv` (screen 24): From, To, Cc, Date and the account it came on, then "Copy the address". One row per key; a long value wraps (int19: every
/// value was cut with dots, the date inside its time).
struct ThreadHeaderCard: View {
    @Environment(\.threadPageBox) private var page
    let thread: ReaderThread
    let account: PhoneAccount
    let copied: Bool
    let copy: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            row(ThreadPhoneWords.from, thread.open.address.isEmpty ? thread.sender : "\(thread.sender) · \(thread.open.address)")
            if !thread.open.to.isEmpty { row(ThreadPhoneWords.toKey, threadNames(thread.open.to)) }
            if let cc = thread.open.cc, !cc.isEmpty { row(ThreadPhoneWords.cc, threadNames(cc)) }
            // the phone's one time rule (root/frame 7052f267e, PhoneTime.full: "Wed 18 Nov 2026, 09:12"), never the Mac's long form
            row(ThreadPhoneWords.date, PhoneTime.full(Date(timeIntervalSince1970: Double(thread.open.receivedAtMs) / 1000), locale: Locale(identifier: Words.current)))
            row(ThreadPhoneWords.on, account.address.isEmpty ? account.name : "\(account.name) · \(account.address)")
            // drawing 24 `.kv div` (padding 8 0, the hairline): "Copy the address" is one more 34 pt line (OM6 of local27: it stood 40 under
            // the last line and 24 over the card's end, drawn 34 and 20); its 44 pt reach is added for the touch and taken back from the layout
            Button(action: copy) {
                Text(copied ? ThreadPhoneWords.copied : ThreadPhoneWords.copyAddress).whooshText(ThreadMetrics.header).foregroundStyle(WhooshPalette.accent)
                    .frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, ThreadMetrics.headerRowPad)
                    .padding(.vertical, ThreadSubject.reach(ThreadMetrics.header.lineHeight + ThreadMetrics.headerRowPad * 2)).contentShape(Rectangle())
                    .padding(.vertical, -ThreadSubject.reach(ThreadMetrics.header.lineHeight + ThreadMetrics.headerRowPad * 2))
            }
            .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-thread.header.copy")
            .overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) }
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { guard page.shown else { return }; ThreadDrawn.headerCopy = $0 }
        }
        .padding(.horizontal, WhooshSpacing.s14).padding(.vertical, WhooshSpacing.s4)
        .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: PhoneMetrics.tileRadius, style: .continuous))
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { guard page.shown else { return }; ThreadDrawn.headerCard = $0 }
        .onDisappear { page.onScreen { ThreadDrawn.headerRows = [:]; ThreadDrawn.headerCopy = .null; ThreadDrawn.headerCard = .null } }
        .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-thread.header")
    }

    private func row(_ key: String, _ value: String) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s10) {
            Text(key).whooshText(ThreadMetrics.header).foregroundStyle(WhooshPalette.secondaryLabel).frame(width: ThreadMetrics.headerKey, alignment: .leading)
            // drawing 24 `.kv span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}`: one line per field, cut with "…" (the lead's
            // reading of 8359395b7, pair 036: every value wrapped, the card about 270 high for the drawn 212; the int19 wrap is withdrawn)
            Text(value).whooshText(ThreadMetrics.header).foregroundStyle(WhooshPalette.label).lineLimit(1).truncationMode(.tail).textSelection(.enabled)
            Spacer(minLength: 0)
        }
        .padding(.vertical, ThreadMetrics.headerRowPad)
        .overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator).opacity(key == ThreadPhoneWords.from ? 0 : 1) }
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { guard page.shown else { return }; ThreadDrawn.headerRows[key] = $0 }
    }
}
