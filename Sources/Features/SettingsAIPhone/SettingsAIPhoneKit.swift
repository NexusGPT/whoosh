import SwiftUI

/// The pieces of the AI pages, drawn as the phone board draws a grouped page (docs/design/boards/iphone-screens-s1/kit.css and brand.css, drawings
/// 56 to 62). The card, the row's pads and the signs are the frame's (PhoneGroupMetrics.swift); the numbers here are the ones only these pages draw,
/// each beside its css line. The way out is the frame's key (SettingsAIPhoneRegistration), so a page draws no Back of its own.

/// A text link at the top right of a page (Edit, Versions, Save).
struct SAILink: Identifiable {
    let ax: String
    let title: String
    var bold = false
    let action: () -> Void
    var id: String { ax }
}

/// A page: the ground, the title, its links at the top right, the content, room at the foot for the frame's bar. The drawn `.ttl` (52 high, 2 above
/// the title) sits right under the 44 point top line, and the first small title follows at its own 6 (`.sh`): no gap is added between the parts.
/// `small`: the prompt page's title (`.obh h4` at the drawing's 24, drawing 60). `plain`: the white ground of a page that is not a group (`.scr`).
struct SAIPage<Content: View>: View {
    let title: String
    let titleAx: String
    var links: [SAILink] = []
    var small = false
    var plain = false
    @ViewBuilder var content: Content

    var body: some View {
        ZStack(alignment: .top) {
            (plain ? PhoneGround.list : PhoneGround.grouped).ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    heading
                    content
                }
                .padding(.bottom, PhoneMetrics.listBottomRoom)
            }
            .scrollIndicators(.hidden)
            .phoneTopBandScroll(SettingsAIPhoneState.surface)   // E2.9: the band's edge follows this list's top (PhoneTopScrollWriter)
            .saiHardFootEdge()
        }
        .overlay(alignment: .top) {
            // The frame's top line: the parent's name with the chevron at the left, the page's acts as accent words at the right (same ids as before).
            PhoneTopLine(surface: SettingsAIPhoneState.surface, acts: links.map { l in PhoneTopAct(id: l.ax, word: l.title, action: { l.action() }) }).phoneTopBand(ground: plain ? PhoneGround.list : PhoneGround.grouped, scroll: SettingsAIPhoneState.surface)   // E1.3, E2.9
        }
        .phoneBarHidden()
    }

    /// The title carries the page's id on the words themselves, so a measure reads the drawn type, not its room.
    @ViewBuilder private var heading: some View {
        if small {
            Text(title).phoneText(SAIType.promptTitle).foregroundStyle(WhooshPalette.label).accessibilityAddTraits(.isHeader).whooshAx(titleAx)
                .padding(.horizontal, SAIMetrics.obhSide).padding(.top, PhoneMetrics.titleTop + SAIMetrics.obhTop).padding(.bottom, SAIMetrics.obhBottom)
        } else {
            Text(title).phoneText(PhoneType.largeTitle).foregroundStyle(WhooshPalette.label).accessibilityAddTraits(.isHeader).whooshAx(titleAx)
                .padding(.horizontal, PhoneMetrics.titleSide).padding(.top, PhoneMetrics.titleTop + PhoneMetrics.titleBlockTop)
                .frame(minHeight: PhoneMetrics.titleTop + PhoneMetrics.titleBlock, alignment: .topLeading)
        }
    }
}

/// The switch as the phone draws it (51 x 31, the system's size, kept: lead's register "the system's own control"): the accent when on. Drawn only;
/// the row around it is the control.
struct SAISwitch: View {
    let on: Bool
    var body: some View {
        ZStack(alignment: on ? .trailing : .leading) {
            if on { Capsule().fill(WhooshPalette.accent) } else { Capsule().fill(WhooshPalette.fill); Capsule().stroke(WhooshPalette.tertiaryLabel, lineWidth: 1) }
            Circle().fill(WhooshPalette.onAccent).padding(2)   // the knob: the palette's white (onAccent is white in both themes)
        }
        .frame(width: SAIMetrics.switchWidth, height: SAIMetrics.switchHeight)
        .accessibilityHidden(true)
    }
}

/// The sizes private to these pages, named once, each with the board's css line it comes from (kit.css unless named).
enum SAIMetrics {
    static let switchWidth: CGFloat = 51
    static let switchHeight: CGFloat = 31
    static let previewRows = 5                // the preview's rows shown on screen 57
    static let capSide: CGFloat = 30          // `.sh{padding:6px 30px 7px}` and `.note{padding:0 30px 12px}`
    static let capTop: CGFloat = 6            // `.sh{padding:6px 30px 7px}`
    static let capBottom: CGFloat = 7         // `.sh{padding:6px 30px 7px}`
    static let noteBottom: CGFloat = 12       // `.note{padding:0 30px 12px}`
    static let meanPadV: CGFloat = 12         // `.meanc{padding:12px 14px}`
    static let meanPadH: CGFloat = 14         // `.meanc{padding:12px 14px}`
    static let meanRadius: CGFloat = 16       // `.meanc{border-radius:16px}`
    static let meanBottom: CGFloat = 12       // `.meanc{margin:0 16px 12px}`
    static let meanSmallGap: CGFloat = 4      // `.meanc>small{margin-bottom:4px}`
    static let disc: CGFloat = 22             // `.nb2{width:22px;height:22px;border-radius:50%}`
    static let kindHeight: CGFloat = 22       // `.kd{height:22px;border-radius:7px;padding:0 8px}`
    static let kindRadius: CGFloat = 7        // `.kd{border-radius:7px}`
    static let kindPad: CGFloat = 8           // `.kd{padding:0 8px}`
    static let grip: CGFloat = 20             // `.hd svg{width:20px;height:20px}`
    static let addBottom: CGFloat = 14        // check-settings.html drawing 57: `<div class="addr" style="padding:0 30px 14px">`
    static let addSign: CGFloat = 17          // `.addr svg{width:17px;height:17px}`
    static let addGap: CGFloat = 6            // `.addr{gap:6px}`
    static let bar: CGFloat = 6               // `.pbar{height:6px;border-radius:3px;margin:10px 0 8px}`
    static let barTop: CGFloat = 10           // `.pbar{margin:10px 0 8px}`
    static let barBottom: CGFloat = 8         // `.pbar{margin:10px 0 8px}`
    static let pedSide: CGFloat = 14          // `.ped{margin:0 14px;border-radius:16px;padding:14px}`
    static let pedRadius: CGFloat = 16        // `.ped{border-radius:16px}`
    static let pedPad: CGFloat = 14           // `.ped{padding:14px}`
    static let varRadius: CGFloat = 7         // `.var{border-radius:7px;padding:2px 7px}`
    static let varPadH: CGFloat = 7           // `.var{padding:2px 7px}`
    static let varPadV: CGFloat = 2           // `.var{padding:2px 7px}`
    static let tryTop: CGFloat = 12           // drawing 60: `<div class="gl" style="margin-top:12px">`
    static let wordGap: CGFloat = 4           // one space of `.ped`'s 15.5 point text between two words of the read prompt
    static let editorInsetH: CGFloat = 5      // the system text view's own inset (its line fragment padding, 5) taken back so typed text stands where it was read
    static let editorInsetV: CGFloat = 8      // the system text view's own inset above and below its text (8), taken back the same way
    static let obhSide: CGFloat = 22          // `.obh{padding:4px 22px 14px}`
    static let obhTop: CGFloat = 4            // `.obh{padding:4px 22px 14px}`
    static let obhBottom: CGFloat = 10        // drawing 60: `<div class="obh" style="padding-bottom:10px">`
    static let outline: CGFloat = 1           // `.scr:not(.grp) .gl{box-shadow:inset 0 0 0 1px var(--line)}`
    static let tileLine: CGFloat = 0.5        // brand.css `.gi.mono{box-shadow:inset 0 0 0 .5px var(--line)}`
    /// The second line of a two-line group line: the board renders such a line at PHONE_TWO_LINE_ROW_PT (57, the ledger); the pads 10 and 10 and
    /// the title's line (`.gr{font-size:16.5px}` on 1.3) leave this much (the Labels part's same sum, LabelAiPhone.swift).
    static var subLine: CGFloat { CGFloat(WhooshConstants.PHONE_TWO_LINE_ROW_PT) - 2 * PhoneMetrics.groupRowPadV - PhoneType.groupRow.lineHeight }
}

/// A group's small title over its card (`.sh`): small capitals in the second ink (brand: `--ink3` is secondaryLabel), 6 above, 7 below, 30 in.
struct SAISection: View {
    let title: String
    var body: some View {
        Text(title).textCase(.uppercase).phoneText(SAIType.caption).foregroundStyle(WhooshPalette.secondaryLabel)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, SAIMetrics.capSide).padding(.top, SAIMetrics.capTop).padding(.bottom, SAIMetrics.capBottom)
            .accessibilityAddTraits(.isHeader)
    }
}

/// A grey note (`.note`): 13 on 1.4 in the second ink, 30 in, 12 under it.
struct SAINote: View {
    let text: String
    var body: some View {
        Text(text).phoneText(SAIType.note).foregroundStyle(WhooshPalette.secondaryLabel).fixedSize(horizontal: false, vertical: true)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, SAIMetrics.capSide).padding(.bottom, SAIMetrics.noteBottom)
    }
}

/// A card with its small title inside (`.meanc`: Corrections, Preview, Index): the card ground, 16 round, 12 and 14 inside, 12 under it.
struct SAIMeanCard<Content: View>: View {
    let title: String
    @ViewBuilder var content: Content
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(title).textCase(.uppercase).phoneText(SAIType.caption).foregroundStyle(WhooshPalette.secondaryLabel)
                .padding(.bottom, SAIMetrics.meanSmallGap).accessibilityAddTraits(.isHeader)
            content
        }
        .padding(.vertical, SAIMetrics.meanPadV).padding(.horizontal, SAIMetrics.meanPadH)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: SAIMetrics.meanRadius, style: .continuous))
        .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, SAIMetrics.meanBottom)
    }
}

/// The thin bar of a count (`.pbar`): 6 high, the chip ground, the accent share.
struct SAIBar: View {
    let fraction: Double
    var body: some View {
        ZStack(alignment: .leading) {
            Capsule().fill(WhooshPalette.fill)
            Capsule().fill(WhooshPalette.accent).scaleEffect(x: max(0.02, min(1, fraction)), y: 1, anchor: .leading)
        }
        .frame(height: SAIMetrics.bar).clipShape(Capsule())
        .padding(.top, SAIMetrics.barTop).padding(.bottom, SAIMetrics.barBottom)
        .accessibilityHidden(true)
    }
}

/// A group line's tile (`.gi`): 29 round 8 on the chip ground with the frame's sign (brand.css `.s1 .gi[class*="t-"]{background:var(--chip)}`:
/// every coloured tile of look S1 is the neutral one).
struct SAITile: View {
    let symbol: String
    var body: some View {
        PhoneGroupSign(symbol: symbol)
            .frame(width: PhoneMetrics.groupTile, height: PhoneMetrics.groupTile)
            .background(WhooshPalette.fill, in: RoundedRectangle(cornerRadius: PhoneMetrics.groupTileRadius, style: .continuous))
            .accessibilityHidden(true)
    }
}

/// What stands at the right end of a line.
enum SAITrail: Equatable {
    case none
    case value(String)              // `.gv`: the second ink, 15.5
    case act(String)                // `.lk`: accent words, 15
    case danger(String)             // drawing 62: the remove word in `--red` (WhooshSystemHue.danger)
    case state(String, up: Bool)    // drawing 58: a green dot, then the state in the second ink
}

/// The inside of one group line (`.gr`): an optional leading piece, the title (16.5) with its second line (13, the second ink), the trailing part, an
/// optional end piece (a switch, an entry's kind and grip), the chevron. A two-line line is 57 (the second line takes the room the ledger leaves it);
/// `subLines` above 1 lets a long state wrap.
struct SAILineBody<Leading: View, End: View>: View {
    let title: String
    var sub = ""
    var subUp = false
    var subWarn = false
    var subLines = 1
    var strong = false
    var trail: SAITrail = .none
    var chevron = false
    var dot = false
    let leading: Leading
    let end: End

    init(title: String, sub: String = "", subUp: Bool = false, subWarn: Bool = false, subLines: Int = 1, strong: Bool = false, trail: SAITrail = .none,
         chevron: Bool = false, dot: Bool = false, @ViewBuilder leading: () -> Leading, @ViewBuilder end: () -> End) {
        self.title = title; self.sub = sub; self.subUp = subUp; self.subWarn = subWarn; self.subLines = subLines; self.strong = strong
        self.trail = trail; self.chevron = chevron; self.dot = dot; self.leading = leading(); self.end = end()
    }

    var body: some View {
        HStack(spacing: PhoneMetrics.groupRowGap) {
            leading
            VStack(alignment: .leading, spacing: 0) {
                Text(title).phoneText(PhoneType.groupRow, emphasized: strong).foregroundStyle(WhooshPalette.label).lineLimit(1)
                if !sub.isEmpty {
                    HStack(alignment: .center, spacing: WhooshSpacing.s6) {
                        if subUp { SAIDot(up: true) }
                        if subWarn { SAIDot(up: false) }
                        Text(sub).phoneText(SAIType.small).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(subLines)
                            .fixedSize(horizontal: false, vertical: subLines > 1)
                    }
                    .frame(minHeight: SAIMetrics.subLine, alignment: .leading)
                }
            }
            .layoutPriority(1)
            Spacer(minLength: WhooshSpacing.s8)
            if dot { SAIDot(up: false) }
            trailing
            end
            if chevron { PhoneGroupChevron() }
        }
        .phoneGroupRow()
    }

    @ViewBuilder private var trailing: some View {
        switch trail {
        case .none: EmptyView()
        case .value(let w): if !w.isEmpty { PhoneGroupCount(words: w).fixedSize() }
        case .act(let w): Text(w).phoneText(SAIType.act).foregroundStyle(WhooshPalette.accent).lineLimit(1).fixedSize()
        case .danger(let w): Text(w).phoneText(SAIType.act).foregroundStyle(WhooshSystemHue.danger).lineLimit(1).fixedSize()
        case .state(let w, let up):
            HStack(spacing: WhooshSpacing.s6) {
                if up { SAIDot(up: true) }
                PhoneGroupCount(words: w).fixedSize()
            }
        }
    }
}

extension SAILineBody where End == EmptyView {
    init(title: String, sub: String = "", subUp: Bool = false, subWarn: Bool = false, subLines: Int = 1, strong: Bool = false, trail: SAITrail = .none,
         chevron: Bool = false, dot: Bool = false, @ViewBuilder leading: () -> Leading) {
        self.init(title: title, sub: sub, subUp: subUp, subWarn: subWarn, subLines: subLines, strong: strong, trail: trail, chevron: chevron, dot: dot, leading: leading) { EmptyView() }
    }
}

extension SAILineBody where Leading == EmptyView, End == EmptyView {
    init(title: String, sub: String = "", subUp: Bool = false, subWarn: Bool = false, subLines: Int = 1, strong: Bool = false, trail: SAITrail = .none,
         chevron: Bool = false, dot: Bool = false) {
        self.init(title: title, sub: sub, subUp: subUp, subWarn: subWarn, subLines: subLines, strong: strong, trail: trail, chevron: chevron, dot: dot, leading: { EmptyView() }) { EmptyView() }
    }
}

/// The green dot of a device that is up (`.dotg`, `--green`) or the amber dot of what is missing (`.dotw`, `--amber`): 8 in the drawing, the
/// phone's dot token (PhoneMetrics.unreadDot) as everywhere else.
struct SAIDot: View {
    let up: Bool
    var body: some View {
        Circle().fill(up ? AnyShapeStyle(WhooshSystemHue.green) : AnyShapeStyle(WhooshPalette.warning))
            .frame(width: PhoneMetrics.unreadDot, height: PhoneMetrics.unreadDot).accessibilityHidden(true)
    }
}

/// The hairline over a line that follows another in its card (`.gr+.gr{box-shadow:inset 0 1px 0 var(--line)}`): drawn over the top edge, it takes no height.
extension View {
    func saiHair(_ on: Bool) -> some View { overlay(alignment: .top) { if on { PhoneHair() } } }
}

/// One line that is a control: the whole line is the target.
struct SAIRow: View {
    let ax: String
    let title: String
    var sub = ""
    var value = ""
    var chevron = true
    var dot = false
    var strong = false
    var sign: String? = nil
    var trail: SAITrail? = nil
    var hair = false
    let action: () -> Void

    var body: some View {
        Button(action: { if PhoneLinePress.allowed() { action() } }) {
            SAILineBody(title: title, sub: sub, strong: strong, trail: trail ?? .value(value), chevron: chevron, dot: dot) {
                if let sign { SAITile(symbol: sign) }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(SettingsRowPress())
        .saiHair(hair)
        .whooshAx(ax)
    }
}

/// A line with a switch at its right edge.
struct SAIToggleRow: View {
    let ax: String
    let title: String
    var sub = ""
    var sign: String? = nil
    let on: Bool
    var hair = false
    let action: () -> Void

    var body: some View {
        Button(action: { if PhoneLinePress.allowed() { action() } }) {
            SAILineBody(title: title, sub: sub, leading: { if let sign { SAITile(symbol: sign) } }) { SAISwitch(on: on) }
                .contentShape(Rectangle())
        }
        .buttonStyle(SettingsRowPress())
        .saiHair(hair)
        .accessibilityAddTraits(on ? .isSelected : [])
        .whooshAx(ax)
    }
}

/// An act under a card as accent words with a plus (`.addr`): "Add a rule" under the entries of a decision page.
struct SAIAddLine: View {
    let ax: String
    let title: String
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            HStack(spacing: SAIMetrics.addGap) {
                PhoneGroupSign(symbol: "plus", ink: WhooshPalette.accent).frame(width: SAIMetrics.addSign, height: SAIMetrics.addSign)
                Text(title).phoneText(SAIType.act).foregroundStyle(WhooshPalette.accent)
            }
            // a 44 point target over the drawn line: the frame takes the touch, the negative pad gives the layout back its drawn height
            .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
            .padding(.vertical, -(PhoneMetrics.roundButton - SAIType.act.lineHeight) / 2)
        }
        .buttonStyle(PressStyle())
        .padding(.horizontal, SAIMetrics.capSide).padding(.bottom, SAIMetrics.addBottom)
        .frame(maxWidth: .infinity, alignment: .leading)
        .whooshAx(ax)
    }
}

/// An act inside a card's sentence as accent words (`.lk`, drawings 56 and 57: "Run it", "Make a rule", "Refit").
struct SAIInlineAct: View {
    let ax: String
    let title: String
    let action: () -> Void
    var body: some View {
        // the drawn line's own height (a 44 point frame would open a gap in the sentence the drawing does not have)
        Button(action: action) { Text(title).phoneText(SAIType.mean).foregroundStyle(WhooshPalette.accent).contentShape(Rectangle()) }
            .buttonStyle(PressStyle())
            .whooshAx(ax)
    }
}

/// The missing-setup mark (design W1: one amber dot and one line) in the phone's words; `working` draws the figures and the bar.
struct SAIMarkLine: View {
    let line: SAIMissingLine
    let ax: String
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if line.working {
                Text(line.words).phoneText(SAIType.note).foregroundStyle(WhooshPalette.secondaryLabel).contentTransition(.numericText())
                SAIBar(fraction: line.fraction ?? 0)
            } else {
                HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s8) {
                    SAIDot(up: false)
                    Text(line.words).phoneText(SAIType.note).foregroundStyle(WhooshPalette.label).fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .padding(.horizontal, SAIMetrics.capSide).padding(.bottom, SAIMetrics.noteBottom).frame(maxWidth: .infinity, alignment: .leading)
        .animation(reduceMotion ? nil : .easeOut(duration: WhooshMotion.rowInsert), value: line)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier(ax)
    }
}

/// A small word chip (Coming soon on the welcome's scan line; the kind of an entry is `SAIKind`).
struct SAIChip: View {
    let text: String
    var accent = false
    var body: some View {
        Text(text).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(accent ? WhooshPalette.accent : WhooshPalette.secondaryLabel)
            .padding(.horizontal, WhooshSpacing.s8).padding(.vertical, WhooshSpacing.s2)
            .background(Capsule().fill(WhooshPalette.fill))
    }
}

extension View {
    /// Text that scrolls under the foot keys is cut at the bar, not faded into it (the owner's rule: no faded text). iOS 26 only; earlier systems draw no fade.
    @ViewBuilder
    func saiHardFootEdge() -> some View {
        if #available(iOS 26.0, macOS 26.0, *) { scrollEdgeEffectStyle(.hard, for: .bottom) } else { self }
    }
}

/// A refusal or a failure: the amber dot, then the words in the ink (the drawings and the inbox do the same; no amber words on these screens).
struct SAIWarnLine: View {
    let text: String
    let ax: String

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s8) {
            SAIDot(up: false)
            Text(text).phoneText(SAIType.note).foregroundStyle(WhooshPalette.label).fixedSize(horizontal: false, vertical: true).accessibilityIdentifier(ax)
        }
    }
}
