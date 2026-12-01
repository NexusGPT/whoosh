import SwiftUI

/// What a screen hands the frame for a foot field that TAKES TYPING (lead's ruling, 20 Nov: the frame owns the one foot field, with a typing
/// mode): the words typed, and whether the field holds the keyboard. Both are the screen's own state (a find's query, its "finding" flag);
/// the frame only draws them. Given in the screen's key set (`PhoneKeySet.find`); without it the foot field is the button form.
struct PhoneFootFind {
    let text: Binding<String>
    let focused: Binding<Bool>
    /// The keyboard's Return (and Search) runs this: the screen's own submit (search: run the typed words). Nil: Return only ends nothing.
    var submit: (@MainActor () -> Void)?
    /// The pills the field holds before the typed words (frame 19, `.fld.up`: "From: Linea" with its cross), in the screen's order.
    var pills: [PhoneFootPill] = []
    /// The offer chips the raised field holds on its own line just above it (frame 19 `.sug`: "Label: Suppliers", "Has a file"...), in the screen's
    /// order; each a word and an act. Drawn only in the raised form.
    var offers: [PhoneFootOffer] = []
}

/// One offer chip above the raised field. `words` are the screen's own, in the chosen language; `id` is the chip's ax id.
struct PhoneFootOffer: Identifiable {
    let id: String
    let words: String
    let action: @MainActor () -> Void
}

/// One pill inside the field (drawn index.html:58 `.pill`: the `--tint` ground (the Mac's `mine`), the accent's words at 14 semibold, a cross of
/// 12; no `.s1` rule overrides it). `words` are the screen's own, already in the chosen language ("From: Linea" holds a name); `remove` is the
/// cross's act. Ids: `id` the pill, `id + ".remove"` its cross.
struct PhoneFootPill: Identifiable {
    let id: String
    let words: String
    let remove: @MainActor () -> Void
}

/// The foot field's typing form: the button form's capsule (PhoneFootField: same height, glass, side room; the frame's foot ground and fade
/// behind it), holding a real text field. At its right end: the microphone when the screen gives one; else, while text is held, a clear key
/// that empties it; else the magnifier (recipe point 2). Ids, the ones the contacts part serves today: `<surface>.foot.field` the tap target
/// (a tap gives the field the keyboard), `<surface>.find.field` the text field, `<surface>.find.clear` the clear key.
struct PhoneFootFindField: View {
    let surface: String
    let field: PhoneKey
    let find: PhoneFootFind
    var mic: PhoneKey?
    var sign: PhoneKey?
    /// The screen's way-out key: in the RAISED form it is drawn as the word at the field's far end ("Cancel"), its own id and act (lead's ruling,
    /// 20 Nov). Nil on the closed Duo, where the column draws it.
    var wayOut: PhoneKey?
    /// The phone's foot (look S1 `.fld`: 60 tall at rest, the foot's glass); false on the closed Duo's foot row (its own rule, unchanged).
    var foot = true
    /// A drawing's own resting height (the opened Duo's list pane, 54); nil: the frame's rule.
    var side: CGFloat? = nil
    @FocusState private var focus: Bool
    @State private var inner: CGFloat = 0
    @State private var served: CGRect = .zero   // the find field's box this field served last (it takes back only its own)
    @State private var pillsWide: CGFloat = 0
    private let router = PhoneRouter.shared

    /// The raised form (frames 18, 19 `.fld.up`): while the screen says "finding" (the keyboard is up). One field across the screen: the pills, the
    /// typed words, the way-out word; no side key, no sign, no microphone, no clear key.
    private var raised: Bool { find.focused.wrappedValue }
    private var restHeight: CGFloat { side ?? (foot ? PhoneMetrics.footKey : PhoneMetrics.duoFieldHeight) }

    var body: some View { let _ = PhoneBodies.ran(.findfield)   // unit S9.5 (on the body's line: the file is over 200)
        // drawn ONLY while its screen's key set gives it a field (dev-37177bd29: the save sheet's naming, keys [], a field still at 310): its count
        // and box go with it. The offers' line stands above the capsule (frame 19); the capsule keeps its place, so it keeps the keyboard
        if PhoneFrameKeys.keys(for: surface)?.find != nil { VStack(spacing: PhoneMetrics.offerGap) {
            if raised && !find.offers.isEmpty { offerLine }
            capsule
        } }
    }

    private var capsule: some View {
        HStack(spacing: WhooshSpacing.s4) {   // E2.4 (28 Nov): 4, was 6, as the button form: the hint whole at 402 inside SIDE_AIR_PT
            // the TextField's hint in the field's ONE hint colour, the button form's (secondaryLabel): the system's placeholder grey drew "Find a
            // person" and "Find a note" paler than "Go to…" and "Find a setting" (the pairs 051 and 055 against 020 and 092)
            // the caret (pair 004, 20 Nov: it stood ON the hint's first letter): while the field has the caret and nothing is typed, the hint is
            // drawn by the frame CARET_ROOM after the text's start, as frame 18 draws it (looks.css `.car{width:2px;margin-left:1px}`, then
            // `.ph-t{margin-left:4px}`: 1 + 2 + 4); the system's own hint, which starts under the caret, is empty then
            if !find.pills.isEmpty { pills }
            TextField(text: find.text, prompt: Text(focus || !find.pills.isEmpty ? "" : Words.text(field.word)).foregroundStyle(WhooshPalette.secondaryLabel)) { Text(Words.text(field.word)) }
                .focused($focus).submitLabel(.search)
                .phoneFindTyping()   // a find takes the words as typed: no capitals, no correction (frame 18 draws lowercase keys)
                .onSubmit { find.submit?() }   // the keyboard's Return: the screen's own submit
                .phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.label)
                .overlay(alignment: .leading) {
                    if focus && find.text.wrappedValue.isEmpty && find.pills.isEmpty {   // beside a token, no hint: the cursor alone (s12)
                        Text(Words.text(field.word)).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                            .padding(.leading, PhoneMetrics.caretRoom).allowsHitTesting(false).accessibilityHidden(true)
                    }
                }
                .accessibilityLabel(Words.text(field.word)).whooshAx(surface + ".find.field")   // named while the caret empties the hint
                .frame(minWidth: inner * (1 - PhoneMetrics.pillShareMax))   // the typed words keep at least a third of the field (lead's ruling)
            if raised {
                if let wayOut {
                    Button(action: wayOut.action) {
                        Text(Words.text(wayOut.word)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.accent).fixedSize()
                            .frame(minHeight: PhoneMetrics.keyTarget).contentShape(Rectangle())
                    }
                    .buttonStyle(PressStyle()).whooshAx(wayOut.id)   // `.fld.up .lk`: the accent's word at 15, pushed to the far end
                }
            } else if let sign { PhoneFieldSign(key: sign) }   // the second sign, before the microphone, as in the button form
            if raised {
                EmptyView()
            } else if let mic {
                Button(action: mic.press) {
                    Image(systemName: mic.symbol).phoneSign(PhoneSign.fieldBox, fit: mic.symbol).phoneSignBox(mic.id).foregroundStyle(WhooshPalette.label)
                        .frame(width: PhoneMetrics.fieldMic + 2 * PhoneMetrics.micReach, height: restHeight).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text(mic.word)).whooshAx(mic.id).padding(.horizontal, -PhoneMetrics.micReach)
            } else if !find.text.wrappedValue.isEmpty {
                Button { find.text.wrappedValue = "" } label: {
                    Image(systemName: "xmark.circle.fill").phoneSign(PhoneSign.fieldBox, fit: "xmark.circle.fill")
                        .foregroundStyle(WhooshPalette.secondaryLabel)
                        .frame(width: PhoneMetrics.fieldMic + 2 * PhoneMetrics.micReach, height: restHeight).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Clear")).whooshAx(surface + ".find.clear").padding(.horizontal, -PhoneMetrics.micReach)
            } else {
                Image(systemName: "magnifyingglass").phoneSign(PhoneSign.fieldBox, fit: "magnifyingglass")   // the button form's sign
                    .foregroundStyle(WhooshPalette.label)
                    .frame(width: PhoneMetrics.fieldMic, height: restHeight)
                    .accessibilityHidden(true)
            }
        }
        .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { inner = $0 }
        .padding(.leading, raised || !find.pills.isEmpty ? PhoneMetrics.raisedLead : WhooshSpacing.s10)   // E2.4: 10, was 12
        .padding(.trailing, raised ? PhoneMetrics.raisedTrail : WhooshSpacing.s8)
        .frame(maxWidth: .infinity).frame(height: raised && foot && side == nil ? PhoneMetrics.raisedHeight : restHeight)   // the Duo's field stays 54 raised (`.kbup .fld.dfld`)
        .phoneKeyGlass(foot: foot, in: Capsule())
        .contentShape(Capsule())
        .onTapGesture { PhoneFindTaps.field &+= 1; focus = true }
        // where the DRAWN field stands (`find_field_y`, `find_field_h`; the panes' case, 23 Nov: 60 served for the drawn 54, the tap row's box)
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setFindField($0); served = $0 }
        .frame(minHeight: foot ? PhoneMetrics.keyTarget : nil)   // the closed Duo's field is its drawn 54 box, never centred in a taller row
        .padding(.horizontal, raised ? PhoneMetrics.raisedSide - PhoneMetrics.footInset : 0)   // `.fld.up`: 10 from each side of the screen
        .whooshAx(surface + ".foot.field")
        .onDisappear { PhoneFrameState.shared.clearFindField(if: served); PhoneFindDrawn.count -= 1 }   // no field drawn, no field served
        .onDisappear { if !find.focused.wrappedValue, let f = PhoneFrameState.shared.findFocus, f.surface == surface, f.focus || f.flag { PhoneFrameState.shared.setFindFocus(surface, focus: false, flag: false) } }   // N4.4: a field that leaves with the screen's flag down holds no keyboard; SC2d: only while the record still says focus or flag (no repeat at a close)
        // the screen's flag and the keyboard follow each other, both ways; the first open's focus is asked again once the field stands in its
        // window (the opened Duo's first open, 23 Nov: the assignment at the appearance, the list still fading in, was lost)
        .onAppear { SearchPhoneFocusWay.ask(surface) { focus = find.focused.wrappedValue } again: { if find.focused.wrappedValue, !focus { focus = true } }; PhoneFindDrawn.count += 1 }   // T6.2
        .onAppear { PhoneFieldTouch.install() }   // N2.4: a touch on the field's text is counted too (PhoneFootFindParts.swift)
        .task { await Task.yield(); if SearchPhoneFocusWay.sameTurn(surface), find.focused.wrappedValue, !focus { focus = true } }   // T6.2: not the search's open
        .onChange(of: find.focused.wrappedValue) { _, now in if focus != now { focus = now } }
        .onChange(of: focus) { _, now in if now { PhoneActLog.mark(.focusOn) }   // T6.1
            // the keyboard taken by what COVERS the field (a page pushed over the search: the new message since f7bac7d50; a sheet) is not the
            // person leaving the search: the screen keeps saying "finding", so the field asks again when it is on top again
            if !now && covered { PhoneFrameState.shared.setFindFocus(surface, focus: false, flag: find.focused.wrappedValue); return }
            if find.focused.wrappedValue != now { find.focused.wrappedValue = now }
            if now, !find.focused.wrappedValue { focus = false; return }   // N2: the screen refused the report (an echo after a Return): the field follows the flag
            PhoneFrameState.shared.setFindFocus(surface, focus: now, flag: find.focused.wrappedValue)
        }
        // What covered the field left (the palette's sheet closed; a page popped back to the search while this field stayed drawn): the field asks
        // for the keyboard again if the screen still says "finding". A field drawn anew (the frame's foot follows the top) asks on appear (above).
        // The trigger is the TOP, not `nav.sheet` alone: the new message is a page, its leaving changes no sheet (lead, 21 Nov).
        .onChange(of: covered) { was, now in
            guard was, !now, find.focused.wrappedValue else { return }
            focus = false
            DispatchQueue.main.async { focus = true }
            PhoneFrameState.shared.setFindFocus(surface, focus: true, flag: true)
        }
    }
}

extension PhoneFootFindField {
    /// Something stands over the field: a sheet, or a page pushed above the screen whose field this is (the stack's top is another surface).
    var covered: Bool { router.nav.sheet != nil || PhoneFrameKeys.topSurface != surface }

    /// The pills: whole while they fit in two thirds of the field's inner width; past that they scroll sideways inside their own area, the newest
    /// pill kept in view (lead's ruling, 20 Nov: no "+N" pill, it would open nothing).
    var pills: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: WhooshSpacing.s6) { ForEach(find.pills) { pill in PhoneFootPillView(pill: pill).id(pill.id) } }
                    .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { pillsWide = $0 }
            }
            .frame(width: min(pillsWide, inner * PhoneMetrics.pillShareMax))
            .onChange(of: find.pills.map(\.id)) { _, ids in if let last = ids.last { proxy.scrollTo(last, anchor: .trailing) } }
        }
    }
}

extension PhoneFootFindField {
    /// The offers' line (drawn index.html `.sug`: 56 tall from 12 above the chips, chips 8 apart, 12 from the screen's sides, its own ground from
    /// clear to the page's ground at 45 %, the field 4 below). The drawing clips the last chip at the edge (`overflow:hidden`); here the line scrolls
    /// sideways so a clipped chip can still be reached, and at rest it reads as drawn.
    var offerLine: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: PhoneMetrics.offerChipGap) { ForEach(find.offers) { offer in PhoneFootOfferChip(offer: offer) } }
                .padding(.horizontal, PhoneMetrics.offerSide - PhoneMetrics.footInset)
                .padding(.top, PhoneMetrics.offerTop)
        }
        .frame(height: PhoneMetrics.offerLine)
        // the line's ground is the page's own, OPAQUE (owner 20 Nov 13:19, no faded text; the foot's ground rule): the screen's registered ground,
        // never the palette's card grey (the dark closed Duo, 23 Nov: a lighter band edge to edge behind the chips on the black list)
        .background { Rectangle().fill(PhoneFrameGrounds.ground(for: surface).color).padding(.horizontal, -PhoneMetrics.footInset) }
        .whooshAx(surface + ".find.offers")
    }
}

extension PhoneMetrics {
    /// The hint's place after the caret while nothing is typed: looks.css `.car{width:2px;margin-left:1px}` and `.ph-t{margin-left:4px}` (g1.mjs
    /// frame 18 `<i class="car"></i><span class="ph-t" style="margin-left:4px">`): 1 + 2 + 4 from the text's start.
    static let caretRoom: CGFloat = 7
}
