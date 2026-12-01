import SwiftUI

/// One label of the list (screen 44, the board's `lrow`): its colour dot (or the tag for a built-in), its name, its unread, its pin, and in
/// Edit its handle. The name opens the label; the pin writes at once; the handle lifts the row for a drag (the gesture is the list's).
struct LabelListRowPhone<G: Gesture>: View {
    let label: MailLabel
    let depth: Int
    let lifted: Bool
    let drop: LabelDropZone?
    let drag: G
    var onOpen: () -> Void
    var onPin: () -> Void

    private var ax: String { "\(LabelsContactsPhoneState.surface).list" }

    var body: some View {
        HStack(spacing: PhoneMetrics.groupRowGap) {
            Button(action: { if PhoneLinePress.allowed() { onOpen() } }) {
                HStack(spacing: PhoneMetrics.groupRowGap) {
                    mark
                    Text(label.name).foregroundStyle(WhooshPalette.label).lineLimit(1)
                    Spacer(minLength: WhooshSpacing.s8)
                    if label.unread > 0 { PhoneGroupCount(words: "\(label.unread)") }
                }
                .phoneText(PhoneType.groupRow)
                .frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())
            }
            .buttonStyle(PhoneRowPress())
            .accessibilityIdentifier("\(ax).label.\(label.id)")
            Button(action: onPin) {
                Image(systemName: "pin")     // the drawn pin is an outline, the accent when pinned (`.pinm.on`), never a fill
                    .font(.system(size: PhoneType.footnote.size, weight: .light))        // `.pinm svg` 17 on a 24 grid: the glyph itself is about 13
                    .foregroundStyle(label.pinned ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.tertiaryLabel))
                    .frame(width: LabelsPhoneMetrics.pinGlyph).contentShape(Rectangle().inset(by: -WhooshSpacing.s14))   // 17 drawn, 45 to press
            }
            .buttonStyle(PressStyle())
            .accessibilityLabel(label.pinned ? LabelsPhoneWords.unpin : LabelsPhoneWords.pin)
            .accessibilityIdentifier("\(ax).pin.\(label.id)")
            handle
        }
        .phoneGroupRow()
        .onGeometryChange(for: Double.self, of: { Double($0.frame(in: .global).minY) }) { LabelsContactsPhoneState.shared.labelRowTops[label.id] = $0 }      // the row's top, served on the labels rows (no accessibility walk: the walk finds nothing on the home)
        .padding(.leading, CGFloat(max(0, depth - 1)) * LabelsPhoneMetrics.nest)
        .opacity(lifted ? 0.4 : 1)
        .overlay { LabelDropMark(zone: drop) }
        .overlay(alignment: .top) { Color.clear.frame(height: WhooshSpacing.s4).allowsHitTesting(false).accessibilityIdentifier("\(ax).label.\(label.id).drop-before") }
        .overlay(alignment: .bottom) { Color.clear.frame(height: WhooshSpacing.s4).allowsHitTesting(false).accessibilityIdentifier("\(ax).label.\(label.id).drop-after") }
        .overlay { Color.clear.frame(width: WhooshSpacing.s4, height: WhooshSpacing.s4).allowsHitTesting(false).accessibilityIdentifier("\(ax).label.\(label.id).drop-into") }
    }

    /// The drawing's `lrow`: a label with a colour of its own wears that colour as a dot (the Mac's field, `MailLabel.colour`, one of LabelPalette's
    /// swatches); a label with none, and a built-in category, wear the tag. Never an edge.
    @ViewBuilder private var mark: some View {
        if label.kind == .owner && LabelColourPhone.has(label.colour) {
            Circle().fill(LabelColourPhone.style(label.colour)).frame(width: LabelsPhoneMetrics.colourDot, height: LabelsPhoneMetrics.colourDot).accessibilityHidden(true)
                .padding(.leading, LabelsPhoneMetrics.dotLead).padding(.trailing, LabelsPhoneMetrics.dotTrail)      // `.ld{margin:0 5px 0 3px}`: the dot's box is 20
        } else {
            PhoneGroupSign(symbol: "tag")       // `.lt{color:var(--ink2)}`, the frame's sign style (the drawn `.lt svg` 17 is the same ink)
                .frame(width: LabelsPhoneMetrics.tagBox)      // `.lt svg{width:17px}` with its margins -1 and 1: the sign's box is 17, so the text starts where the drawing puts it
        }
    }

    /// The drag handle (on every line, at rest and in Edit), 44 pt to grab. The socket lifts it with a click on this id, then drops on a row's `drop-<zone>`.
    private var handle: some View {
        // every line has it, the tabs too: the Mac's list drags every row it lists (LabelsSidebar.swift:101)
            Image(systemName: "line.3.horizontal").font(.system(size: PhoneType.subhead.size, weight: .regular))      // `.hd svg` stroke 1.7 of 24 at 20: a 1.4 point line, regular
                .foregroundStyle(WhooshPalette.tertiaryLabel)       // `.s1 .hd`: the third glyph ink (brand.css:9)
                .frame(width: LabelsPhoneMetrics.handleGlyph).contentShape(Rectangle().inset(by: -WhooshSpacing.s12))   // 20 drawn, 44 to press
                .gesture(drag)
                .accessibilityLabel(LabelsPhoneWords.moveLabel)
                .accessibilityIdentifier("\(ax).handle.\(label.id)")
                .transition(.opacity)
    }
}
