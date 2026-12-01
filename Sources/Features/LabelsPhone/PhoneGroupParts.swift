import SwiftUI

/// The pieces every page of this screen shares, in the inbox's own metrics: a grouped card, a section title, a pressed row, Back.
enum LabelsPhoneMetrics {
    static let colourDot: CGFloat = WhooshSpacing.s12      // a label's colour as a dot, never an edge
    static let portrait: CGFloat = 72                       // the contact page's portrait circle (listed in docs/lanes/labelscontactsphone.md)
    // drawn values no token holds, each with its css line (docs/design/boards/iphone-screens-s1/kit.css)
    static let nest: CGFloat = 40 - PhoneMetrics.groupRowLead   // `.gr.ind{padding-left:40px}` against `.gr`'s 14 lead: one tree level
    static let pinGlyph: CGFloat = 17                           // `.pinm svg{width:17px}`
    static let handleGlyph: CGFloat = 20                        // `.hd svg{width:20px;height:20px}`
    static let stepPadLead: CGFloat = 14                        // `.stp{padding:13px 12px 13px 14px}`
    static let stepPadTrail: CGFloat = 12                       // `.stp{padding:13px 12px 13px 14px}`
    static let stepPadV: CGFloat = 13                           // `.stp{padding:13px 12px 13px 14px}`
    static let meanPadV: CGFloat = 12                           // `.meanc{padding:12px 14px}`
    static let meanPadH: CGFloat = 14                           // `.meanc{padding:12px 14px}`
    static let headDot: CGFloat = 22                            // `.ld.big{width:22px;height:22px}`
    static let tagBox: CGFloat = 17                             // `.lt svg{width:17px}` (brand.css `.lt{margin:0 1px 0 -1px}`: -1 and 1 cancel)
    static let dotLead: CGFloat = 3                             // `.ld{margin:0 5px 0 3px}`
    static let dotTrail: CGFloat = 5                            // `.ld{margin:0 5px 0 3px}`
    static let capInset: CGFloat = 30                           // `.sh{padding:6px 30px 7px}`
    static let capTop: CGFloat = 6                              // `.sh{padding:6px 30px 7px}`
    static let capBottom: CGFloat = 7                           // `.sh{padding:6px 30px 7px}`
    static let ruleRowPad: CGFloat = 5.25                          // `.rl{padding:5px 0}`
    static let headLines: CGFloat = 44.5                        // the drawn head card is 72.5 (the lead's reading): 14 and 14 around the two lines' 44.5
    static let stepsGap: CGFloat = 10                           // the lead's reading of the drawing: the first step's title stands 2 higher than 12 under the Meaning card gives; the steps' pitch is 73.75
    static let headToRules: CGFloat = 1                         // the first rule line stands 30.5 under the chain's caption (the lead's reading)
    static let pageGap: CGFloat = 12                            // `.lhead{margin:4px 16px 12px}`, `.meanc{margin:0 16px 12px}`: 12 between the page's cards
    static let chainPadH: CGFloat = 12                          // `.chn{padding:10px 12px 2px}`
    static let ruleChipPad: CGFloat = 10                        // `.rl span{padding:0 10px}`
    static let addPadTop: CGFloat = 8                           // `.addr{padding:8px 0 10px}`
    static let addPadBottom: CGFloat = 10                       // `.addr{padding:8px 0 10px}`
    static let minusInk: CGFloat = 22 * 15 / 24                 // the minus circle is r 7.5 of the 24 viewBox (k.mjs `minus`): 15 across in the 22 box
    static let minusBox: CGFloat = 22                           // `.rl i svg{width:22px;height:22px}`
    static let focusTries = 20                                  // the sheet's field asks for its focus up to 20 times ...
    static let focusEveryMs = 100                               // ... 100 ms apart, until it holds it (2 s)
    static let stepLineGap: CGFloat = 1.5                         // the lead's reading: the count stands 19.5 under the title (the two lines hold 22 + 2 + 13 = 37)
    static let chip: CGFloat = 34                               // `.chipw span{height:34px;border-radius:17px}`
    static let inputHeight: CGFloat = 50                        // `.inp{height:50px;border-radius:14px}`
    static let sheetInset: CGFloat = 22                         // `.sheet h5{margin:2px 22px 8px}` and `.inp{margin:0 22px 10px}`
    static let yesTint: Double = 0.13                           // brand.css `.yn.y{background:color-mix(in srgb,var(--yes) 13%,transparent)}`
    static let verdictWidth: CGFloat = 38                       // `.yn{width:38px;height:24px;border-radius:8px}`
    static let stepRadius: CGFloat = WhooshSpacing.s16      // the board's `.stp` and `.chn`: a step or a chain is a card rounded 16
    static let badge: CGFloat = 26                          // the step's number disc (board `.stp > b`)
    static let chipRadius: CGFloat = WhooshSpacing.s10      // a rule line's chips (board `.rl span`)
}

/// The board's group card (kit.css `.gl{margin:0 16px 14px;border-radius:14px;background:var(--card);overflow:hidden}`): rounded `groupRadius`, the card fill,
/// the gutter on both sides, `groupGap` under it. The frame's metrics own the numbers (PhoneMetrics.groupRadius, .groupGap); none is typed here.
struct PhoneGroupCard<C: View>: View {
    @ViewBuilder var content: C
    var body: some View {
        VStack(spacing: 0) { content }
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: PhoneMetrics.groupRadius, style: .continuous))
            .clipShape(RoundedRectangle(cornerRadius: PhoneMetrics.groupRadius, style: .continuous))
            .padding(.horizontal, PhoneMetrics.gutter)
            .padding(.bottom, PhoneMetrics.groupGap)
    }
}

extension View {
    /// The board's `.gr{display:flex;align-items:center;gap:12px;padding:10px 12px 10px 14px;min-height:46px;font-size:16.5px}`: content, then 10 above and below,
    /// 14 in front, 12 behind, never under 46. The `.ios .gr` rule (42 and 7) is scoped to the iOS Settings frame of the board (g5.mjs, screen 73), not to a group of this app.
    func phoneGroupRow() -> some View {
        self.padding(.leading, PhoneMetrics.groupRowLead).padding(.trailing, PhoneMetrics.groupRowTrail)
            .padding(.vertical, PhoneMetrics.groupRowPadV)
            .frame(maxWidth: .infinity, minHeight: PhoneMetrics.groupRowMin, alignment: .leading)
    }
}

/// A section title over a card (Mailboxes' `section`): footnote, emphasised, secondary.
struct PhoneSectionTitle: View {
    let title: String
    var trailing = ""
    /// The drawing's section caption (`.sh`): small capitals, no count. Off for the pages that show a count (the preview's groups).
    var caps = false
    init(_ title: String, trailing: String = "", caps: Bool = false) { self.title = title; self.trailing = trailing; self.caps = caps }
    var body: some View {
        HStack { Text(title).textCase(caps ? .uppercase : nil); Spacer(); Text(trailing).contentTransition(.numericText()) }
            .phoneText(caps ? LabelsPhoneType.caption : PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
            .padding(.horizontal, caps ? LabelsPhoneMetrics.capInset : PhoneMetrics.gutter * 2)      // `.sh{padding:6px 30px 7px}`: 30 from the screen's edge
            .padding(.top, caps ? LabelsPhoneMetrics.capTop : WhooshSpacing.s12)
            .padding(.bottom, caps ? LabelsPhoneMetrics.capBottom : 0)       // `.sh{padding:6px 30px 7px}` (kit.css), for the caption in capitals
            .accessibilityAddTraits(.isHeader)
    }
}

/// One plain grey line under a card.
struct PhoneNote: View {
    let words: String
    var tint: AnyShapeStyle = AnyShapeStyle(WhooshPalette.sidebarSecondaryLabel)
    var body: some View {
        Text(words).phoneText(PhoneType.footnote).foregroundStyle(tint)
            .fixedSize(horizontal: false, vertical: true)
            .padding(.horizontal, PhoneMetrics.gutter * 2)
    }
}

/// A row's press: the fill answers on the touch's own frame, no delay.
struct PhoneRowPress: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.background(configuration.isPressed ? PhoneGround.trackFill : Color.clear)
            .onChange(of: configuration.isPressed) { was, now in if was && !now { PhoneTouchRecord.acted() } }
    }
}

/// The hairline between two rows of a card: it runs the card's full width (kit.css `.gr+.gr{box-shadow:inset 0 1px 0 var(--line)}`).
struct PhoneHair: View {
    var inset: CGFloat = 0
    var body: some View { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2).padding(.leading, inset) }
}

/// The glass Back button over the paper, 44 pt (the inbox's `.rb`).
struct PhoneBackButton: View {
    var action: () -> Void
    var body: some View {
        HStack {
            GlassCircle(symbol: "chevron.left", side: PhoneMetrics.roundButton, label: Words.text("Back"), action: action)
                .accessibilityIdentifier("iphone-labels-contacts.back")
            Spacer()
        }
        .padding(.horizontal, PhoneMetrics.gutter)
    }
}

/// A page's large title with its optional leading colour dot.
struct PhoneLargeTitle: View {
    let text: String
    var dot: AnyShapeStyle?
    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s10) {
            if let dot {
                Circle().fill(dot).frame(width: LabelsPhoneMetrics.colourDot, height: LabelsPhoneMetrics.colourDot).accessibilityHidden(true)
            }
            Text(text).phoneText(PhoneType.largeTitle).foregroundStyle(WhooshPalette.label).lineLimit(2)
        }
        .padding(.horizontal, PhoneMetrics.gutter).padding(.top, PhoneMetrics.titleTop)
        .accessibilityElement(children: .combine).accessibilityAddTraits(.isHeader)
    }
}

enum LabelColourPhone {
    /// A label has a colour of its own when the Mac's field holds a well-formed "#RRGGBB".
    static func has(_ hex: String?) -> Bool {
        guard let hex, hex.hasPrefix("#"), hex.count == 7 else { return false }
        return UInt32(hex.dropFirst(), radix: 16) != nil
    }

    /// "#RRGGBB" (the core's `MailLabel.colour`, data) as a fill through the palette's `RGBA(hex:)`; nil or a malformed string is the quiet grey.
    static func style(_ hex: String?) -> AnyShapeStyle {
        guard let hex, hex.hasPrefix("#"), hex.count == 7, let v = UInt32(hex.dropFirst(), radix: 16) else { return AnyShapeStyle(WhooshPalette.tertiaryLabel) }
        return AnyShapeStyle(RGBA(hex: v).color)      // the label's colour is data from the Mac's field; the palette's own conversion (as AccountColour.ring), no channel typed here
    }
}

enum PhoneWords {
    static func count(_ n: Int) -> String { n == 1 ? LabelsWords.oneMessage : LabelsWords.messages(n) }
}

/// A step, a chain or a meaning: the board's `.stp`, `.chn` and `.meanc`, a card on the grouped ground.
struct PhoneStepCard<C: View>: View {
    @ViewBuilder var content: C
    var body: some View {
        content
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: LabelsPhoneMetrics.stepRadius, style: .continuous))
            .padding(.horizontal, PhoneMetrics.gutter)
    }
}

/// The board's `.stline`: a status line in a dashed box (the Mac sorts, the count of the rules, the Re-run's progress). Quiet, never a state colour.
struct PhoneDashedLine: View {
    let words: String
    /// The part of the line the drawing sets in bold and the full ink (`.stline b`): "48 mails".
    var bold: String?
    private var text: Text {
        guard let bold, let r = words.range(of: bold) else { return Text(words) }
        return Text(String(words[..<r.lowerBound])) + Text(bold).bold().foregroundStyle(WhooshPalette.label) + Text(String(words[r.upperBound...]))
    }
    var body: some View {
        text.phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
            .fixedSize(horizontal: false, vertical: true)
            .padding(.horizontal, WhooshSpacing.s12).padding(.vertical, WhooshSpacing.s10)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: LabelsPhoneMetrics.stepRadius, style: .continuous)
                .strokeBorder(WhooshPalette.tertiaryLabel, style: StrokeStyle(lineWidth: 1.5, dash: [5, 4])))
            .padding(.horizontal, PhoneMetrics.gutter)
    }
}

/// A chip: the rule line's field and condition, a choice among a few (the AI's reads, a fact's three states). 44 pt to tap, 36 pt drawn.
struct PhoneChip: View {
    let text: String
    var on = false
    /// The word's ink when the chip is not picked: the text colour; the condition chip passes the second ink (`.rl .c{color:var(--ink2)}`).
    var quiet = false
    var body: some View {
        Text(text).phoneText(LabelsPhoneType.rule, emphasized: on).lineLimit(1)
            .foregroundStyle(on ? AnyShapeStyle(WhooshPalette.onAccent) : AnyShapeStyle(quiet ? WhooshPalette.secondaryLabel : WhooshPalette.label))
            .padding(.horizontal, LabelsPhoneMetrics.ruleChipPad).frame(height: PhoneMetrics.segmentHeight)
            .background(on ? AnyShapeStyle(WhooshPalette.selection) : AnyShapeStyle(PhoneGround.trackFill),
                        in: RoundedRectangle(cornerRadius: LabelsPhoneMetrics.chipRadius, style: .continuous))
            .contentShape(Rectangle().inset(by: -WhooshSpacing.s6))      // 32 drawn and laid out (`.rl span{height:32px}`), 44 to press
    }
}

/// The top of a page: the frame's top line (PhoneTopLine: the chevron with the parent's name at the left, the page's acts as accent words at the
/// right). The acts are the frame's tools and act keys, so on the closed Duo, where the frame draws them in its column, this draws nothing.
/// Each act carries the key's own ax id.
struct LabelsTopBar: View {
    var left: PhoneTopAct?
    var note: PhoneTopNote?
    var acts: [PhoneTopAct] = []
    @Environment(\.phoneFrame) private var frame

    var body: some View {
        if frame.columnEdge != nil && frame.columnPlace == .own && PhoneFrameKeys.keys(for: LabelsContactsPhoneState.surface) != nil {
            Color.clear.frame(height: 0)
        } else {
            PhoneTopLine(surface: LabelsContactsPhoneState.surface, left: left, acts: acts, note: note)
        }
    }
}
